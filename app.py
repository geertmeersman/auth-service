"""Auth service — performs Auth0 login via headless Chromium across configured providers."""

import base64
import contextlib
import hashlib
import json
import logging
import os
import re
import threading
import urllib.parse
import urllib.request

from flask import Flask, jsonify, request
from playwright.sync_api import sync_playwright

API_KEY = os.environ.get("API_KEY", "changeme")

PROVIDERS = {
    "mbrella": {
        "auth0_domain": "login.mbrella.io",
        "client_id": "DDx8VggL0bAGOaIgvzuka2p17lnSu3Ai",
        "audience": "https://api.mbrella.io",
        "organization": "org_PsOtxZUWxdppNypC",
        "redirect_uri": "https://app.mbrella.io/login",
        "scope": "openid profile email offline_access",
        "state": "mbrella_ha",
        "origin": "https://app.mbrella.io",
    },
    # Add future providers here:
    # "another_service": { ... },
}
logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)

app = Flask(__name__)

# Pending Decathlon sessions waiting for OTP: session_id -> {page, context, browser, playwright}
_pending_sessions: dict = {}
_pending_lock = threading.Lock()


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _pkce() -> tuple[str, str]:
    cv = _b64url(os.urandom(96))
    cc = _b64url(hashlib.sha256(cv.encode()).digest())
    return cv, cc


def decathlon_start_login(email: str, password: str, language: str = "nl") -> str:
    """Start Decathlon login, fill email+password, return session_id to await OTP."""
    signin_url = (
        f"https://www.decathlon.be/api/auth/signin/dkt-login"
        f"?locale={language}-BE&callbackUrl=%2F{language}%2Faccount%2Fdashboard"
    )
    session_id = os.urandom(16).hex()

    pw = sync_playwright().start()
    browser = pw.chromium.launch(
        headless=True,
        executable_path="/usr/bin/chromium",
        args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"],
    )
    context = browser.new_context(
        user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36",
        locale=f"{language}-BE",
    )
    page = context.new_page()

    log.info("[decathlon:%s] Navigating to signin", session_id[:8])
    page.goto(signin_url, wait_until="networkidle")

    log.info("[decathlon:%s] Filling email", session_id[:8])
    page.wait_for_selector('input[type="email"], input[name="email"]', timeout=15000)
    page.fill('input[type="email"], input[name="email"]', email)
    with contextlib.suppress(Exception):
        page.click('button[type="submit"]', timeout=3000)
    page.keyboard.press("Enter")

    log.info("[decathlon:%s] Filling password", session_id[:8])
    page.wait_for_selector('input[type="password"]', timeout=10000)
    page.fill('input[type="password"]', password)
    with contextlib.suppress(Exception):
        page.click('button[type="submit"]', timeout=3000)
    page.keyboard.press("Enter")

    # Wait for OTP input or dashboard
    log.info("[decathlon:%s] Waiting for OTP screen or dashboard", session_id[:8])
    page.wait_for_timeout(4000)
    page.screenshot(path=f"/tmp/decathlon_{session_id[:8]}_after_password.png")
    # Dump page HTML for debugging OTP selector
    with open(f"/tmp/decathlon_{session_id[:8]}_otp.html", "w") as f:
        f.write(page.content())
    log.info("[decathlon:%s] URL after password: %s", session_id[:8], page.url)

    with _pending_lock:
        _pending_sessions[session_id] = {
            "page": page,
            "context": context,
            "browser": browser,
            "playwright": pw,
        }

    return session_id


def decathlon_submit_otp(session_id: str, otp_code: str) -> dict:
    """Submit OTP code for a pending Decathlon session, return cookies."""
    with _pending_lock:
        session = _pending_sessions.pop(session_id, None)
    if not session:
        raise KeyError(f"No pending session: {session_id}")

    page = session["page"]
    context = session["context"]
    browser = session["browser"]
    pw = session["playwright"]

    try:
        log.info("[decathlon:%s] Filling OTP code", session_id[:8])
        # Wait for OTP inputs to become enabled (server sends code after ~8s)
        page.wait_for_selector("input.otp-input:not([disabled])", timeout=30000)
        # Type each digit into successive inputs
        for i, digit in enumerate(otp_code.strip()):
            page.fill(f"#input-{i}", digit)
        with contextlib.suppress(Exception):
            page.click('button[type="submit"]', timeout=3000)
        page.keyboard.press("Enter")

        log.info("[decathlon:%s] Waiting for dashboard", session_id[:8])
        with contextlib.suppress(Exception):
            page.wait_for_url("**/account/dashboard**", timeout=20000)
        page.wait_for_timeout(2000)
        page.screenshot(path=f"/tmp/decathlon_{session_id[:8]}_after_otp.png")
        log.info("[decathlon:%s] URL after OTP: %s", session_id[:8], page.url)

        # Also visit membership.decathlon.com to get myaccount_session_id
        log.info("[decathlon:%s] Visiting membership portal for loyalty cookies", session_id[:8])
        try:
            page.goto("https://membership.decathlon.com/nl-BE/home", wait_until="networkidle", timeout=15000)
            page.wait_for_timeout(2000)
        except Exception as e:
            log.warning("[decathlon:%s] Membership visit failed (non-critical): %s", session_id[:8], e)

        all_cookies = context.cookies()
    finally:
        browser.close()
        pw.stop()

    login_cookies = {c["name"]: c["value"] for c in all_cookies if "decathlon.net" in c["domain"]}
    web_cookies = {c["name"]: c["value"] for c in all_cookies if "decathlon.be" in c["domain"]}
    membership_cookies = {
        c["name"]: c["value"]
        for c in all_cookies
        if "decathlon.com" in c["domain"] and "decathlon.be" not in c["domain"] and "decathlon.net" not in c["domain"]
    }

    session_token = login_cookies.get("session_token")
    if not session_token:
        raise ValueError("OTP login failed: session_token not found")

    return {
        "session_token": session_token,
        "login_cookies": login_cookies,
        "web_cookies": web_cookies,
        "membership_cookies": membership_cookies,
    }


def login(provider_name: str, email: str, password: str) -> dict:
    """Perform full Auth0 login via headless Chromium, return tokens + cookies."""
    provider = PROVIDERS.get(provider_name)
    if not provider:
        raise KeyError(f"Unknown provider: {provider_name}")

    auth0_domain = provider["auth0_domain"]
    authorize_url = f"https://{auth0_domain}/authorize"
    token_url = f"https://{auth0_domain}/oauth/token"
    redirect_uri = provider["redirect_uri"]

    cv, cc = _pkce()

    authorize_params = {
        "response_type": "code",
        "client_id": provider["client_id"],
        "redirect_uri": redirect_uri,
        "audience": provider["audience"],
        "scope": provider["scope"],
        "organization": provider["organization"],
        "code_challenge": cc,
        "code_challenge_method": "S256",
        "state": provider["state"],
        "prompt": "login",
    }
    url = authorize_url + "?" + "&".join(f"{k}={v}" for k, v in authorize_params.items())

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            executable_path="/usr/bin/chromium",
            args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"],
        )
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )

        # Intercept the final redirect to capture the auth code
        auth_code = {}

        def handle_request(route, req):
            if req.url.startswith(redirect_uri):
                match = re.search(r"code=([^&]+)", req.url)
                if match:
                    auth_code["code"] = match.group(1)
                route.abort()
            else:
                route.continue_()

        page = context.new_page()
        page.route(f"{redirect_uri}**", handle_request)

        log.info("[%s] Navigating to Auth0 authorize URL", provider_name)
        page.goto(url, wait_until="networkidle")

        # Fill in email
        log.info("[%s] Filling email", provider_name)
        page.wait_for_selector('input[type="email"], input[name="username"], input[name="email"]', timeout=10000)
        page.fill('input[type="email"], input[name="username"], input[name="email"]', email)
        page.keyboard.press("Enter")

        # Fill in password
        log.info("[%s] Filling password", provider_name)
        page.wait_for_selector('input[type="password"]', timeout=10000)
        page.fill('input[type="password"]', password)
        page.keyboard.press("Enter")

        # Wait for redirect to be intercepted or navigation to complete
        log.info("[%s] Waiting for redirect", provider_name)
        with contextlib.suppress(Exception):
            page.wait_for_url(f"{redirect_uri}**", timeout=10000)
        page.wait_for_timeout(3000)

        log.info("[%s] Current URL after login: %s", provider_name, page.url)
        page.screenshot(path=f"/tmp/after_login_{provider_name}.png")

        # Also check URL directly for code
        if not auth_code.get("code"):
            match = re.search(r"code=([^&]+)", page.url)
            if match:
                auth_code["code"] = match.group(1)
                log.info("[%s] Got code from URL: %s", provider_name, auth_code["code"][:20])

        # Capture Auth0 cookies
        cookies = context.cookies()
        auth0_cookie = next((c["value"] for c in cookies if c["name"] == "auth0"), None)
        did_cookie = next((c["value"] for c in cookies if c["name"] == "did"), None)

        browser.close()

    if not auth_code.get("code"):
        raise ValueError("No auth code received — login may have failed")

    log.info("[%s] Exchanging code for tokens", provider_name)
    data = urllib.parse.urlencode(
        {
            "grant_type": "authorization_code",
            "client_id": provider["client_id"],
            "code": auth_code["code"],
            "redirect_uri": redirect_uri,
            "code_verifier": cv,
        }
    ).encode()

    req = urllib.request.Request(
        token_url,
        data=data,
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "Origin": provider["origin"],
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        token_data = json.loads(resp.read())

    return {
        **token_data,
        "auth0_cookie": auth0_cookie,
        "did_cookie": did_cookie,
    }


@app.route("/decathlon/login", methods=["POST"])
def do_decathlon_login():
    """POST /decathlon/login — body: {email, password, language}. Returns session_id for OTP."""
    if request.headers.get("X-API-Key") != API_KEY:
        return jsonify({"error": "unauthorized"}), 401
    body = request.get_json(silent=True)
    if not body or not body.get("email") or not body.get("password"):
        return jsonify({"error": "email and password required"}), 400
    try:
        session_id = decathlon_start_login(body["email"], body["password"], body.get("language", "nl"))
        log.info("[decathlon] Session started: %s", session_id[:8])
        return jsonify({"session_id": session_id, "status": "otp_required"})
    except Exception as e:
        log.error("[decathlon] Login start failed: %s", e)
        return jsonify({"error": str(e)}), 500


@app.route("/decathlon/otp", methods=["POST"])
def do_decathlon_otp():
    """POST /decathlon/otp — body: {session_id, code}. Returns session cookies."""
    if request.headers.get("X-API-Key") != API_KEY:
        return jsonify({"error": "unauthorized"}), 401
    body = request.get_json(silent=True)
    if not body or not body.get("session_id") or not body.get("code"):
        return jsonify({"error": "session_id and code required"}), 400
    try:
        result = decathlon_submit_otp(body["session_id"], body["code"])
        log.info("[decathlon] OTP login successful")
        return jsonify(result)
    except KeyError as e:
        return jsonify({"error": str(e)}), 404
    except Exception as e:
        log.error("[decathlon] OTP failed: %s", e)
        return jsonify({"error": str(e)}), 500


@app.route("/health")
def health():
    """Health check endpoint."""
    return jsonify({"status": "ok", "providers": sorted(PROVIDERS.keys()), "endpoints": ["decathlon"]})


@app.route("/<provider>/login", methods=["POST"])
def do_login(provider: str):
    """POST /<provider>/login — body: {email, password}. Returns tokens + cookies."""
    if request.headers.get("X-API-Key") != API_KEY:
        return jsonify({"error": "unauthorized"}), 401

    if provider not in PROVIDERS:
        return jsonify({"error": f"unknown provider '{provider}'"}), 404

    body = request.get_json(silent=True)
    if not body or not body.get("email") or not body.get("password"):
        return jsonify({"error": "email and password required"}), 400

    try:
        result = login(provider, body["email"], body["password"])
        log.info("[%s] Login successful for %s", provider, body["email"])
        return jsonify(result)
    except Exception as e:
        log.error("[%s] Login failed: %s", provider, e)
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
