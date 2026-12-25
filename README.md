<p align="center">
  <img src="https://raw.githubusercontent.com/geertmeersman/auth-service/main/images/logo.png" width="128" alt="auth-service logo">
</p>

<h1 align="center">auth-service</h1>

<p align="center">
  A lightweight headless Chromium microservice for automated Auth0 login flows (Authorization Code + PKCE).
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

Some Auth0 clients (such as Mbrella) enforce the **Authorization Code + PKCE** flow through a real browser and disable password grants. This service bridges that gap by automating the browser login using **Playwright + headless Chromium**, returning fresh tokens and cookies for automatic re-authentication.

Currently pre-configured with:
- **`mbrella`** — for the [Mbrella Home Assistant integration](https://github.com/geertmeersman/mbrella)

## How it works

```mermaid
sequenceDiagram
    participant Client as Client (e.g. Home Assistant)
    participant API as auth-service
    participant Browser as Playwright / Chromium
    participant Auth0 as Auth0 Provider

    Client->>API: POST /{provider}/login (email, password)
    API->>Browser: Launch headless browser
    Browser->>Auth0: Navigate to Auth0 login URL
    Browser->>Auth0: Submit credentials
    Auth0-->>Browser: Redirect with auth code
    Browser->>API: Exchange code for tokens & cookies
    API-->>Client: 200 OK (access_token, refresh_token, cookies)
```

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

Check if the service is healthy:
```bash
curl http://localhost:8099/health
```

## API Reference

### `GET /health`

Returns the service status and a list of configured providers.

```json
{
  "status": "ok",
  "providers": ["mbrella"]
}
```

### `POST /<provider>/login`

Performs a full browser-based login for the specified provider (e.g., `POST /mbrella/login`).

**Headers:**
- `X-API-Key: <your-api-key>`
- `Content-Type: application/json`

**Request Body:**
```json
{
  "email": "user@example.com",
  "password": "yourpassword"
}
```

**Example Request:**
```bash
curl -X POST http://localhost:8099/mbrella/login \
  -H "X-API-Key: your-strong-random-api-key" \
  -H "Content-Type: application/json" \
  -d '{"email": "user@example.com", "password": "yourpassword"}'
```

**Success Response (`200 OK`):**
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

**Error Responses:**
| Status Code | Description |
| :--- | :--- |
| `400 Bad Request` | Missing `email` or `password` in the JSON body |
| `401 Unauthorized` | Missing or invalid `X-API-Key` header |
| `404 Not Found` | Unknown `<provider>` |
| `500 Internal Server Error` | Login flow failed (e.g., invalid credentials, timeout, or Auth0 UI change) |

## Home Assistant Integration

In the Mbrella Home Assistant integration config flow, configure:
- **Auth service URL**: `http://<your-server-ip>:8099` *(or `http://auth-service:8080` if on the same Docker network)*
- **Auth service API key**: your configured `API_KEY`

The integration automatically calls `POST {url}/mbrella/login` whenever both the refresh token and Auth0 cookies have expired.

## Adding a Provider

Providers are defined in the `PROVIDERS` dictionary inside `app.py`. To add another Auth0 service, append a new entry:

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

Once rebuilt/restarted, the new provider is automatically exposed at `POST /<provider>/login` and included in `GET /health`.

## Security Notes

- **Internal network only:** Do **not** expose this service directly to the internet.
- **Strong API key:** Always override the default `API_KEY=changeme` with a long, random string (e.g., generated via `openssl rand -hex 32`).
- **Stateless credentials:** Email addresses and passwords are only held in memory during the login flow and are never persisted to disk or logged.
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
