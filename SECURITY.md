# Security Policy

## Supported versions

Only the latest version on `main` is actively maintained.

## Reporting a vulnerability

Please **do not** open a public GitHub issue for security vulnerabilities.

Report them privately via [GitHub's private vulnerability reporting](../../security/advisories/new).

## Security considerations

- Run this service on your **internal network only** — never expose it publicly
- Use a strong random `API_KEY`
- Email and password are only used in-memory during the login flow and never stored
- The service returns tokens and cookies — treat them as secrets
