# mbrella-auth

A lightweight headless Chromium service that performs the full Auth0 login flow for the [Mbrella Home Assistant integration](https://github.com/geertmeersman/mbrella).

## Why?

The Mbrella Auth0 client only supports the **Authorization Code + PKCE** flow via a real browser. Password grants are disabled. This service automates the browser login using Playwright + Chromium headless, returning tokens and cookies that the HA integration can use.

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
    image: ghcr.io/geertmeersman/mbrella-auth:latest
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

### Security note

- Keep this service on your **internal network only** — do not expose it publicly via nginx or a reverse proxy.
- Use a strong random `API_KEY`.
- The service stores no credentials — email/password are only used in-memory during the login flow.

## Home Assistant integration

In the Mbrella HA integration config flow, set the **Auth service URL** to:
```
http://<your-server-ip>:8099
```
And the **Auth service API key** to your configured `API_KEY`.

The integration will automatically call this service when both the refresh token and Auth0 cookies have expired, instead of requiring manual reauth.

## Build locally

```bash
docker build -t mbrella-auth .
docker run -d -p 8099:8080 -e API_KEY=changeme --security-opt seccomp=unconfined mbrella-auth
```
