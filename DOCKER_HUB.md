<p align="center">
  <img src="https://raw.githubusercontent.com/geertmeersman/auth-service/main/images/logo.png" width="128" alt="auth-service logo">
</p>

<h1 align="center">auth-service</h1>

<p align="center">
  A lightweight headless Chromium microservice that performs full Auth0 login flows (Authorization Code + PKCE) across configured providers.
</p>

<p align="center">
  <a href="https://github.com/geertmeersman"><img src="https://img.shields.io/badge/maintainer-Geert%20Meersman-green?style=for-the-badge&logo=github" alt="Maintainer Geert Meersman"></a>
  <a href="https://www.buymeacoffee.com/geertmeersman"><img src="https://img.shields.io/badge/Buy%20me%20an%20Omer-donate-yellow?style=for-the-badge&logo=buymeacoffee" alt="Buy me an Omer"></a>
</p>

Currently pre-configured with the **`mbrella`** provider for the [Mbrella Home Assistant integration](https://github.com/geertmeersman/mbrella).

## Tags

| Tag | Description |
| :--- | :--- |
| `latest` | Latest stable release |
| `v1.2.3` | Specific release version |
| `main` | Latest commit on main branch (may be unstable) |

## Quick start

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

### Health check

```bash
curl http://localhost:8099/health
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
| Status | Description |
| :--- | :--- |
| `400 Bad Request` | Missing `email` or `password` in JSON body |
| `401 Unauthorized` | Missing or invalid `X-API-Key` header |
| `404 Not Found` | Unknown `<provider>` |
| `500 Internal Server Error` | Login flow failed |

## Security

- **Internal network only:** Do not expose this service publicly.
- **Strong API key:** Always override the default `API_KEY=changeme` with a strong random secret.
- **Stateless:** Email and password are only used in-memory and never stored or logged.
- **`seccomp=unconfined`:** Required by Chromium inside Docker unless you supply a custom seccomp profile.

## Base image

`python:3.12-slim` — currently pinned to `3.12.16-slim`

## Source & docs

- **GitHub:** [geertmeersman/auth-service](https://github.com/geertmeersman/auth-service)
- **License:** GPL-3.0
