"""Auth service — performs Auth0 login via headless Chromium across configured providers."""

import base64
import hashlib
import json
import logging
import os
import re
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


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _pkce() -> tuple[str, str]:
    cv = _b64url(os.urandom(96))
    cc = _b64url(hashlib.sha256(cv.encode()).digest())
    return cv, cc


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
        page.wait_for_selector(
            'input[type="email"], input[name="username"], input[name="email"]', timeout=10000
        )
        page.fill('input[type="email"], input[name="username"], input[name="email"]', email)
        page.keyboard.press("Enter")

        # Fill in password
        log.info("[%s] Filling password", provider_name)
        page.wait_for_selector('input[type="password"]', timeout=10000)
        page.fill('input[type="password"]', password)
        page.keyboard.press("Enter")

        # Wait for redirect to be intercepted or navigation to complete
        log.info("[%s] Waiting for redirect", provider_name)
        try:
            page.wait_for_url(f"{redirect_uri}**", timeout=10000)
        except Exception:
            pass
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


@app.route("/health")
def health():
    """Health check endpoint."""
    return jsonify({"status": "ok", "providers": sorted(PROVIDERS.keys())})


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