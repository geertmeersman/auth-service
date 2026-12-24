"""Mbrella Auth service — performs Auth0 login via headless Chromium and returns cookies + tokens."""

import base64
import hashlib
import logging
import os
import re

from flask import Flask, jsonify, request
from playwright.sync_api import sync_playwright

AUTH0_DOMAIN = "login.mbrella.io"
AUTH0_CLIENT_ID = "DDx8VggL0bAGOaIgvzuka2p17lnSu3Ai"
AUTH0_AUDIENCE = "https://api.mbrella.io"
AUTH0_ORG = "org_PsOtxZUWxdppNypC"
AUTH0_REDIRECT_URI = "https://app.mbrella.io/login"
AUTHORIZE_URL = f"https://{AUTH0_DOMAIN}/authorize"
TOKEN_URL = f"https://{AUTH0_DOMAIN}/oauth/token"

API_KEY = os.environ.get("API_KEY", "changeme")

logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)

app = Flask(__name__)


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _pkce() -> tuple[str, str]:
    cv = _b64url(os.urandom(96))
    cc = _b64url(hashlib.sha256(cv.encode()).digest())
    return cv, cc


def login(email: str, password: str) -> dict:
    """Perform full Auth0 login via headless Chromium, return tokens + cookies."""
    cv, cc = _pkce()

    authorize_params = {
        "response_type": "code",
        "client_id": AUTH0_CLIENT_ID,
        "redirect_uri": AUTH0_REDIRECT_URI,
        "audience": AUTH0_AUDIENCE,
        "scope": "openid profile email offline_access",
        "organization": AUTH0_ORG,
        "code_challenge": cc,
        "code_challenge_method": "S256",
        "state": "mbrella_ha",
        "prompt": "login",
    }
    url = AUTHORIZE_URL + "?" + "&".join(f"{k}={v}" for k, v in authorize_params.items())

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
            if req.url.startswith(AUTH0_REDIRECT_URI):
                match = re.search(r"code=([^&]+)", req.url)
                if match:
                    auth_code["code"] = match.group(1)
                route.abort()
            else:
                route.continue_()

        page = context.new_page()
        page.route(f"{AUTH0_REDIRECT_URI}**", handle_request)

        log.info("Navigating to Auth0 authorize URL")
        page.goto(url, wait_until="networkidle")

        # Fill in email
        log.info("Filling email")
        page.wait_for_selector('input[type="email"], input[name="username"], input[name="email"]', timeout=10000)
        page.fill('input[type="email"], input[name="username"], input[name="email"]', email)
        page.keyboard.press("Enter")

        # Fill in password
        log.info("Filling password")
        page.wait_for_selector('input[type="password"]', timeout=10000)
        page.fill('input[type="password"]', password)
        page.keyboard.press("Enter")

        # Wait for redirect to be intercepted or navigation to complete
        log.info("Waiting for redirect")
        try:
            page.wait_for_url(f"{AUTH0_REDIRECT_URI}**", timeout=10000)
        except Exception:
            pass
        page.wait_for_timeout(3000)

        log.info("Current URL after login: %s", page.url)
        page.screenshot(path="/tmp/after_login.png")

        # Also check URL directly for code
        if not auth_code.get("code"):
            match = re.search(r"code=([^&]+)", page.url)
            if match:
                auth_code["code"] = match.group(1)
                log.info("Got code from URL: %s", auth_code["code"][:20])

        # Capture Auth0 cookies
        cookies = context.cookies()
        auth0_cookie = next((c["value"] for c in cookies if c["name"] == "auth0"), None)
        did_cookie = next((c["value"] for c in cookies if c["name"] == "did"), None)

        browser.close()

    if not auth_code.get("code"):
        raise ValueError("No auth code received — login may have failed")

    log.info("Exchanging code for tokens")
    import urllib.parse
    import urllib.request

    data = urllib.parse.urlencode({
        "grant_type": "authorization_code",
        "client_id": AUTH0_CLIENT_ID,
        "code": auth_code["code"],
        "redirect_uri": AUTH0_REDIRECT_URI,
        "code_verifier": cv,
    }).encode()

    req = urllib.request.Request(
        TOKEN_URL,
        data=data,
        headers={
            "Content-Type": "application/x-www-form-urlencoded",
            "Origin": "https://app.mbrella.io",
        },
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        import json
        token_data = json.loads(resp.read())

    return {
        **token_data,
        "auth0_cookie": auth0_cookie,
        "did_cookie": did_cookie,
    }


@app.route("/health")
def health():
    """Health check endpoint."""
    return jsonify({"status": "ok"})


@app.route("/login", methods=["POST"])
def do_login():
    """POST /login — body: {email, password}. Returns tokens + cookies."""
    if request.headers.get("X-API-Key") != API_KEY:
        return jsonify({"error": "unauthorized"}), 401

    body = request.get_json()
    if not body or not body.get("email") or not body.get("password"):
        return jsonify({"error": "email and password required"}), 400

    try:
        result = login(body["email"], body["password"])
        log.info("Login successful for %s", body["email"])
        return jsonify(result)
    except Exception as e:
        log.error("Login failed: %s", e)
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
