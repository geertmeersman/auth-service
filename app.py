"""Auth service — headless Chromium Auth0 login for multiple providers."""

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

logging.basicConfig(level=logging.INFO)
log = logging.getLogger(__name__)

app = Flask(__name__)

# Provider configurations
PROVIDERS = {
    "mbrella": {
        "domain": "login.mbrella.io",
        "client_id": "DDx8VggL0bAGOaIgvzuka2p17lnSu3Ai",
        "audience": "https://api.mbrella.io",
        "redirect_uri": "https://app.mbrella.io/login",
        "organization": "org_PsOtxZUWxdppNypC",
        "scope": "openid profile email offline_access",
    },
    "luminus": {
        "domain": "login.luminus.be",
        "client_id": "IKPSr122AreYvrlNgRVE8o3vuscGETbe",
        "audience": "https://myluminus-api.luminus.be/",
        "redirect_uri": "https://www.luminus.be/callback",
        "organization": None,
        "scope": "openid offline_access",
    },
}


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _pkce() -> tuple[str, str]:
    cv = _b64url(os.urandom(96))
    cc = _b64url(hashlib.sha256(cv.encode()).digest())
    return cv, cc


def login(provider: str, email: str, password: str) -> dict:
    """Perform full Auth0 login via headless Chromium for the given provider."""
    cfg = PROVIDERS[provider]
    cv, cc = _pkce()

    params = {
        "response_type": "code",
        "client_id": cfg["client_id"],
        "redirect_uri": cfg["redirect_uri"],
        "audience": cfg["audience"],
        "scope": cfg["scope"],
        "code_challenge": cc,
        "code_challenge_method": "S256",
        "state": f"{provider}_auth",
        "prompt": "login",
    }
    if cfg["organization"]:
        params["organization"] = cfg["organization"]

    authorize_url = f"https://{cfg['domain']}/authorize?" + "&".join(f"{k}={v}" for k, v in params.items())

    with sync_playwright() as p:
        browser = p.chromium.launch(
            headless=True,
            executable_path="/usr/bin/chromium",
            args=["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"],
        )
        context = browser.new_context(
            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )

        auth_code = {}

        def handle_request(route, req):
            if req.url.startswith(cfg["redirect_uri"]):
                match = re.search(r"code=([^&]+)", req.url)
                if match:
                    auth_code["code"] = match.group(1)
                route.abort()
            else:
                route.continue_()

        page = context.new_page()
        page.route(f"{cfg['redirect_uri']}**", handle_request)

        log.info("[%s] Navigating to authorize URL", provider)
        page.goto(authorize_url, wait_until="networkidle")

        log.info("[%s] Filling email", provider)
        page.wait_for_selector('input[type="email"], input[name="username"], input[name="email"]', timeout=10000)
        page.fill('input[type="email"], input[name="username"], input[name="email"]', email)
        page.keyboard.press("Enter")

        log.info("[%s] Filling password", provider)
        page.wait_for_selector('input[type="password"]', timeout=10000)
        page.fill('input[type="password"]', password)
        page.keyboard.press("Enter")

        log.info("[%s] Waiting for redirect", provider)
        try:
            page.wait_for_url(f"{cfg['redirect_uri']}**", timeout=10000)
        except Exception:
            pass
        page.wait_for_timeout(3000)

        log.info("[%s] Current URL: %s", provider, page.url)

        if not auth_code.get("code"):
            match = re.search(r"code=([^&]+)", page.url)
            if match:
                auth_code["code"] = match.group(1)

        cookies = context.cookies()
        auth0_cookie = next((c["value"] for c in cookies if c["name"] == "auth0"), None)
        did_cookie = next((c["value"] for c in cookies if c["name"] == "did"), None)

        browser.close()

    if not auth_code.get("code"):
        raise ValueError("No auth code received — login may have failed")

    log.info("[%s] Exchanging code for tokens", provider)
    token_url = f"https://{cfg['domain']}/oauth/token"
    data = urllib.parse.urlencode({
        "grant_type": "authorization_code",
        "client_id": cfg["client_id"],
        "code": auth_code["code"],
        "redirect_uri": cfg["redirect_uri"],
        "code_verifier": cv,
    }).encode()

    req = urllib.request.Request(
        token_url,
        data=data,
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )
    with urllib.request.urlopen(req, timeout=20) as resp:
        token_data = json.loads(resp.read())

    result = {**token_data}
    if auth0_cookie:
        result["auth0_cookie"] = auth0_cookie
    if did_cookie:
        result["did_cookie"] = did_cookie

    return result


def _validate_request(provider: str) -> tuple[dict | None, int | None]:
    """Validate API key, provider and request body. Returns (body, None) or (error, status)."""
    if request.headers.get("X-API-Key") != API_KEY:
        return {"error": "unauthorized"}, 401
    if provider not in PROVIDERS:
        return {"error": f"unknown provider '{provider}'"}, 404
    body = request.get_json()
    if not body or not body.get("email") or not body.get("password"):
        return {"error": "email and password required"}, 400
    return body, None


@app.route("/health")
def health():
    """Health check endpoint."""
    return jsonify({"status": "ok"})


@app.route("/<provider>/login", methods=["POST"])
def do_login(provider: str):
    """POST /<provider>/login — body: {email, password}. Returns tokens + cookies."""
    body, err = _validate_request(provider)
    if err:
        return jsonify(body), err

    try:
        result = login(provider, body["email"], body["password"])
        log.info("[%s] Login successful", provider)
        return jsonify(result)
    except Exception as e:
        log.error("[%s] Login failed: %s", provider, e)
        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8080)
