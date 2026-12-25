<p align="center">
  <img src="https://raw.githubusercontent.com/geertmeersman/mbrella/main/custom_components/mbrella/brand/logo.png" width="128">
</p>

<h1 align="center">auth-service</h1>

<p align="center">
  <a href="https://github.com/geertmeersman"><img src="https://img.shields.io/badge/maintainer-Geert%20Meersman-green?style=for-the-badge&logo=github"></a>
  <a href="https://www.buymeacoffee.com/geertmeersman"><img src="https://img.shields.io/badge/Buy%20me%20an%20Omer-donate-yellow?style=for-the-badge&logo=buymeacoffee"></a>
</p>

<p align="center">
  <img src="https://img.shields.io/docker/pulls/geertmeersman/auth-service">
  <img src="https://img.shields.io/docker/v/geertmeersman/auth-service?label=docker%20image%20version">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-GPLv3-blue.svg"></a>
</p>

A lightweight headless Chromium service that performs full Auth0 login flows across configured providers. Currently configured with the `mbrella` provider for the [Mbrella Home Assistant integration](https://github.com/geertmeersman/mbrella).

## Why?

The Mbrella Auth0 client only supports the **Authorization Code + PKCE** flow via a real browser. Password grants are disabled. This service automates the browser login using Playwright + Chromium headless, returning tokens and cookies that the HA integration can use for fully automatic re-authentication.

## How it works

```
HA integration  →  POST /mbrella/login  →  auth-service
                                                ↓
                                       Playwright opens Chromium
                                                ↓
                                       Navigates to provider Auth0 URL
                                                ↓
                                       Fills email + password
                                                ↓
                                       Intercepts auth code redirect
                                                ↓
                                       Exchanges code for tokens
                                                ↓
                   ←  access_token, refresh_token, cookies
```

## API

### `GET /health`

Returns service status and the list of configured providers:

```json
{
  "status": "ok",
  "providers": ["mbrella"]
}
```

### `POST /<provider>/login`

Currently available provider: `mbrella` (`POST /mbrella/login`).

**Headers:**
- `X-API-Key: <your-api-key>`
- `Content-Type: application/json`

**Body:**
```json
{
  "email": "user@example.com",
  "password": "yourpassword"
}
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
  "token_type": "Bearer",
  "scope": "openid profile email offline_access"
}
```

**Error responses:**
- `401 Unauthorized` — missing or invalid `X-API-Key` header
- `404 Not Found` — unknown `<provider>`
- `400 Bad Request` — missing `email` or `password` in JSON body
- `500 Internal Server Error` — login flow failed

## Setup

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
      - API_KEY=your-secret-api-key
    security_opt:
      - seccomp=unconfined
```

### Environment variables

| Variable | Default | Description |
|---|---|---|
| `API_KEY` | `changeme` | Secret key for the `X-API-Key` header |

## Adding a provider

Providers are defined in the `PROVIDERS` dictionary in `app.py`. To add another Auth0 service, add a new entry with its configuration:

```python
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
    # "another_service": { ... },
}
```

The new provider will automatically be available at `POST /<provider>/login` and listed by `GET /health`.

## Home Assistant integration

In the Mbrella HA integration config flow, set:
- **Auth service URL**: `http://<your-server-ip>:8099`
- **Auth service API key**: your configured `API_KEY`

The integration calls `POST {url}/mbrella/login` automatically when both the refresh token and Auth0 cookies have expired, instead of requiring manual reauth.

## Security

- Keep this service on your **internal network only** — do not expose it publicly
- Use a strong random `API_KEY`
- Email/password are only used in-memory during the login flow and never stored

## Base image

| Component | Version |
|---|---|
| Python | `3.12.16-slim` |
| Playwright | `1.49.0` |
| Chromium | system |

`python:3.12-slim` — currently pinned to `3.12.16-slim`

## Build locally

```bash
docker build -t auth-service .
docker run -d -p 8099:8080 -e API_KEY=changeme --security-opt seccomp=unconfined auth-service
```