<p align="center">
  <img src="https://raw.githubusercontent.com/geertmeersman/mbrella/main/custom_components/mbrella/brand/logo.png" width="128">
</p>

<h1 align="center">mbrella-auth</h1>

<p align="center">
  <a href="https://github.com/geertmeersman/mbrella-auth"><img src="https://img.shields.io/badge/maintainer-Geert%20Meersman-green?style=for-the-badge&logo=github"></a>
  <a href="https://www.buymeacoffee.com/geertmeersman"><img src="https://img.shields.io/badge/Buy%20me%20an%20Omer-donate-yellow?style=for-the-badge&logo=buymeacoffee"></a>
</p>

A lightweight headless Chromium service that performs the full Auth0 login flow for the [Mbrella Home Assistant integration](https://github.com/geertmeersman/mbrella).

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
Returns `{"status": "ok"}`.

### `POST /login`

```bash
curl -X POST http://localhost:8099/login \
  -H "X-API-Key: your-secret-api-key" \
  -H "Content-Type: application/json" \
  -d '{"email": "user@example.com", "password": "yourpassword"}'
```

Returns `access_token`, `refresh_token`, `auth0_cookie`, `did_cookie`.

## Security

- Keep this service on your **internal network only**
- Use a strong random `API_KEY`
- Email/password are never stored

## Base image

`python:3.12-slim` — currently pinned to `3.12.16-slim`

## Source & docs

- GitHub: [geertmeersman/mbrella-auth](https://github.com/geertmeersman/mbrella-auth)
- License: GPL-3.0
