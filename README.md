<p align="center">
  <img src="https://raw.githubusercontent.com/geertmeersman/auth-service/main/images/logo.png" width="128" alt="auth-service logo">
</p>

<h1 align="center">auth-service</h1>

<p align="center">
  A lightweight headless Chromium microservice for automated login flows using Playwright.
</p>

<p align="center">
  <a href="https://github.com/geertmeersman"><img src="https://img.shields.io/badge/maintainer-Geert%20Meersman-green?style=for-the-badge&logo=github" alt="Maintainer Geert Meersman"></a>
  <a href="https://www.buymeacoffee.com/geertmeersman"><img src="https://img.shields.io/badge/Buy%20me%20an%20Omer-donate-yellow?style=for-the-badge&logo=buymeacoffee" alt="Buy me an Omer"></a>
</p>

<p align="center">
  <img src="https://img.shields.io/docker/pulls/geertmeersman/auth-service" alt="Docker Pulls">
  <img src="https://img.shields.io/docker/v/geertmeersman/auth-service?label=docker%20image%20version" alt="Docker Image Version">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-GPLv3-blue.svg" alt="License GPLv3"></a>
</p>

---

## Why?

Some services enforce login flows that require a real browser — either through Auth0 PKCE, Cloudflare bot protection, or OTP verification. This service bridges that gap by automating the browser login using **Playwright + headless Chromium**, returning fresh tokens and cookies for automatic re-authentication.

## Supported services

| Service | HA Integration | Flow |
| :--- | :--- | :--- |
| **Mbrella** | [geertmeersman/mbrella](https://github.com/geertmeersman/mbrella) | Auth0 Authorization Code + PKCE |
| **Decathlon** | [geertmeersman/decathlon](https://github.com/geertmeersman/decathlon) | OAuth 2.0 + OTP email verification |

## Quick Start

### Docker Compose

```yaml
services:
  auth-service:
    image: geertmeersman/auth-service:latest
    container_name: auth-service
    restart: unless-stopped
    ports:
      - "8099:8080"
    environment:
      - API_KEY=your-strong-random-api-key
    security_opt:
      - seccomp=unconfined # Required for headless Chromium sandboxing
```

### Environment Variables

| Variable | Default | Description |
| :--- | :--- | :--- |
| `API_KEY` | `changeme` | Secret key required in the `X-API-Key` header |

### Quick Test

```bash
curl http://localhost:8099/health
```

```json
{
  "status": "ok",
  "providers": ["mbrella"],
  "endpoints": ["decathlon"]
}
```

---

## API Reference

### `GET /health`

Returns the service status, configured Auth0 providers and custom endpoints.

---

### Mbrella — `POST /mbrella/login`

Performs a full browser-based Auth0 login (Authorization Code + PKCE).

**Headers:** `X-API-Key`, `Content-Type: application/json`

**Request:**
```json
{ "email": "user@example.com", "password": "yourpassword" }
```

**Response (`200 OK`):**
```json
{
  "access_token": "eyJ...",
  "refresh_token": "v1...",
  "id_token": "eyJ...",
  "auth0_cookie": "s%3A...",
  "did_cookie": "s%3Av0%3A...",
  "expires_in": 3600,
  "token_type": "Bearer"
}
```

---

### Decathlon — two-step OTP flow

Decathlon requires an OTP code sent to the user's email. The flow is split into two calls.

#### Step 1 — `POST /decathlon/login`

Starts the browser login. Decathlon sends an OTP code to the user's email.

**Headers:** `X-API-Key`, `Content-Type: application/json`

**Request:**
```json
{
  "email": "user@example.com",
  "password": "yourpassword",
  "language": "nl"
}
```

**Response (`200 OK`):**
```json
{
  "session_id": "4743fb72991a81253e1c85edb157b3ef",
  "status": "otp_required"
}
```

#### Step 2 — `POST /decathlon/otp`

Submits the OTP code received by email to complete the login.

**Headers:** `X-API-Key`, `Content-Type: application/json`

**Request:**
```json
{
  "session_id": "4743fb72991a81253e1c85edb157b3ef",
  "code": "358992"
}
```

**Response (`200 OK`):**
```json
{
  "session_token": "rFEVJE6h0Zhfr0dAn9Ds...",
  "login_cookies": {
    "SESSION": "...",
    "NEXT_STICKY_SESSION": "..."
  },
  "web_cookies": {
    "__Host-wnf.session": "...",
    "wnf.has-auth-session": "true"
  },
  "membership_cookies": {
    "myaccount_session_id": "...",
    "csrf_token": "..."
  }
}
```

The `membership_cookies` contain `myaccount_session_id` which is required for the loyalty points API on `accounts.decathlon.com`.

**Error Responses (both endpoints):**

| Status | Description |
| :--- | :--- |
| `400` | Missing required fields |
| `401` | Missing or invalid `X-API-Key` |
| `404` | Unknown `session_id` (expired or already used) |
| `500` | Login failed (wrong credentials, timeout, OTP expired) |

---

## Home Assistant integrations

### Mbrella

In the config flow, configure:
- **Auth service URL**: `http://<your-server-ip>:8099`
- **Auth service API key**: your configured `API_KEY`

### Decathlon

In the config flow, configure:
- **Auth service URL**: `http://<your-server-ip>:8099`
- **Auth service API key**: your configured `API_KEY`
- **Email + password**: your Decathlon account credentials
- **OTP code**: enter the code received by email when prompted

---

## Security Notes

- **Internal network only:** Do **not** expose this service directly to the internet.
- **Strong API key:** Always override the default `API_KEY=changeme` with a long, random string (e.g., `openssl rand -hex 32`).
- **Stateless credentials:** Credentials are only held in memory during the login flow and are never persisted to disk or logged.
- **`seccomp=unconfined`:** Required by Chromium inside Docker unless you supply a custom seccomp profile.

## Build Locally

```bash
docker build -t auth-service .
docker run -d \
  -p 8099:8080 \
  -e API_KEY=changeme \
  --security-opt seccomp=unconfined \
  auth-service
```

### Base Image & Stack

| Component | Version |
| :--- | :--- |
| Python | `3.12.16-slim` |
| Playwright | `1.49.0` |
| Chromium | system |
