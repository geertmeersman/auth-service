<p align="center">
  <img src="https://raw.githubusercontent.com/geertmeersman/mbrella/main/custom_components/mbrella/brand/logo.png" width="128">
</p>

<h1 align="center">mbrella-auth</h1>

<p align="center">
  <a href="https://github.com/geertmeersman"><img src="https://img.shields.io/badge/maintainer-Geert%20Meersman-green?style=for-the-badge&logo=github"></a>
  <a href="https://www.buymeacoffee.com/geertmeersman"><img src="https://img.shields.io/badge/Buy%20me%20an%20Omer-donate-yellow?style=for-the-badge&logo=buymeacoffee"></a>
</p>

<p align="center">
  <img src="https://img.shields.io/docker/pulls/geertmeersman/mbrella-auth">
  <img src="https://img.shields.io/docker/v/geertmeersman/mbrella-auth?label=docker%20image%20version">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-GPLv3-blue.svg"></a>
</p>

A lightweight headless Chromium service that performs the full Auth0 login flow for the [Mbrella Home Assistant integration](https://github.com/geertmeersman/mbrella).

## Why?

The Mbrella Auth0 client only supports the **Authorization Code + PKCE** flow via a real browser. Password grants are disabled. This service automates the browser login using Playwright + Chromium headless, returning tokens and cookies that the HA integration can use for fully automatic re-authentication.

## How it works

```
HA integration  →  POST /login  →  mbrella-auth
                                        ↓
                               Playwright opens Chromium
                                        ↓
                               Navigates to login.mbrella.io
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
Returns `{"status": "ok"}`.

### `POST /login`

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

**Response:**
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

## Setup

### Docker Compose

```yaml
services:
  mbrella-auth:
    image: geertmeersman/mbrella-auth:latest
    container_name: mbrella-auth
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

## Home Assistant integration

In the Mbrella HA integration config flow, set:
- **Auth service URL**: `http://<your-server-ip>:8099`
- **Auth service API key**: your configured `API_KEY`

The integration will automatically call this service when both the refresh token and Auth0 cookies have expired, instead of requiring manual reauth.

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
docker build -t mbrella-auth .
docker run -d -p 8099:8080 -e API_KEY=changeme --security-opt seccomp=unconfined mbrella-auth
```
