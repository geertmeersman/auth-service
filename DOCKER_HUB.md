<p align="center">
  <img src="https://raw.githubusercontent.com/geertmeersman/auth-service/main/images/logo.png" width="128">
</p>

<h1 align="center">auth-service</h1>

<p align="center">
  <a href="https://github.com/geertmeersman"><img src="https://img.shields.io/badge/maintainer-Geert%20Meersman-green?style=for-the-badge&logo=github"></a>
  <a href="https://www.buymeacoffee.com/geertmeersman"><img src="https://img.shields.io/badge/Buy%20me%20an%20Omer-donate-yellow?style=for-the-badge&logo=buymeacoffee"></a>
</p>

A lightweight headless Chromium service that performs full Auth0 login flows across configured providers. Currently configured with the `mbrella` provider for the [Mbrella Home Assistant integration](https://github.com/geertmeersman/mbrella).


## Tags

| Tag | Description |
|-----|-------------|
| `latest` | Latest stable release |
| `v1.2.3` | Specific release version |
| `main` | Latest commit on main branch (may be unstable) |

## Quick start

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

## Security

- Keep this service on your **internal network only**
- Use a strong random `API_KEY`
- Email/password are never stored

## Base image

`python:3.12-slim` — currently pinned to `3.12.16-slim`

## Source & docs

- GitHub: [geertmeersman/auth-service](https://github.com/geertmeersman/auth-service)
- License: GPL-3.0
