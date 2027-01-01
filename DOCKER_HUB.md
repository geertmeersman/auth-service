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

Supports the following Home Assistant integrations:

| Service | Integration | Flow |
| :--- | :--- | :--- |
| **Mbrella** | [geertmeersman/mbrella](https://github.com/geertmeersman/mbrella) | Auth0 Authorization Code + PKCE |
| **Decathlon** | [geertmeersman/decathlon](https://github.com/geertmeersman/decathlon) | OAuth 2.0 + OTP email verification |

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

```json
{
  "status": "ok",
  "providers": ["mbrella"],
  "endpoints": ["decathlon"]
}
```

## API

### `GET /health`

Returns service status, configured Auth0 providers and custom endpoints.

---

### Mbrella — `POST /mbrella/login`

**Body:** `{ "email": "...", "password": "..." }`

**Response:**
```json
{
  "access_token": "eyJ...",
  "refresh_token": "v1...",
  "auth0_cookie": "s%3A...",
  "did_cookie": "s%3Av0%3A..."
}
```

---

### Decathlon — two-step OTP flow

#### Step 1 — `POST /decathlon/login`

**Body:** `{ "email": "...", "password": "...", "language": "nl" }`

**Response:**
```json
{ "session_id": "4743fb72...", "status": "otp_required" }
```

Decathlon sends a 6-digit OTP code to the user's email.

#### Step 2 — `POST /decathlon/otp`

**Body:** `{ "session_id": "4743fb72...", "code": "358992" }`

**Response:**
```json
{
  "session_token": "rFEVJE6h...",
  "login_cookies": { "SESSION": "..." },
  "web_cookies": { "__Host-wnf.session": "..." },
  "membership_cookies": { "myaccount_session_id": "..." }
}
```

**Error responses (all endpoints):**

| Status | Description |
| :--- | :--- |
| `400` | Missing required fields |
| `401` | Missing or invalid `X-API-Key` |
| `404` | Unknown `session_id` |
| `500` | Login flow failed |

## Security

- **Internal network only:** Do not expose this service publicly.
- **Strong API key:** Always override the default `API_KEY=changeme` with a strong random secret.
- **Stateless:** Credentials are only used in-memory and never stored or logged.
- **`seccomp=unconfined`:** Required by Chromium inside Docker unless you supply a custom seccomp profile.

## Source & docs

- **GitHub:** [geertmeersman/auth-service](https://github.com/geertmeersman/auth-service)
- **License:** GPL-3.0
