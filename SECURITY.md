# Security Policy

## Supported versions

The project is in early development. Only the latest commit on the `main` branch receives security fixes.

## Reporting a vulnerability

Please do not open a public issue for security problems.

Report vulnerabilities privately through GitHub: go to the **Security** tab of this repository and click **Report a vulnerability**. Include a description of the issue, steps to reproduce it and the affected files or endpoints.

You should get a first response within 7 days. Once the issue is confirmed, a fix will be prepared and you will be credited in the release notes unless you prefer otherwise.

## Scope and known limitations

The server is intended for local development. API-key authentication and
per-key rate limiting are available but disabled unless `RAZIEL_API_KEYS`
is configured. The default limit is 60 requests per rolling minute per key
(shared by `/ask` and `/status`); configure it with
`RAZIEL_RATE_LIMIT_PER_MINUTE`. The health endpoint and web shell remain public.

Same-origin browser requests work by default; other origins must be
explicitly allowed in `RAZIEL_CORS_ORIGINS`. CORS is not authentication.
The in-memory rate limiter is per process and resets on restart, so it does
not provide distributed denial-of-service protection.

Use HTTPS, network restrictions, reverse-proxy limits and a production
security review before exposing the server publicly. See the
[Security note in the README](README.md#security-note) for configuration details.

Never commit API keys, the `.env` file or the `keys/` folder. If you find exposed credentials in this repository, report them privately as described above.
