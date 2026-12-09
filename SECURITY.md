# Security Policy

## Supported versions

The project is in early development. Only the latest commit on the `main` branch receives security fixes.

## Reporting a vulnerability

Please do not open a public issue for security problems.

Report vulnerabilities privately through GitHub: go to the **Security** tab of this repository and click **Report a vulnerability**. Include a description of the issue, steps to reproduce it and the affected files or endpoints.

You should get a first response within 7 days. Once the issue is confirmed, a fix will be prepared and you will be credited in the release notes unless you prefer otherwise.

## Scope and known limitations

The server is intended for local development. It currently has no authentication, no rate limiting and CORS allows any origin (see issue #9). Reports about these known limitations are welcome but are already tracked.

Never commit API keys, the `.env` file or the `keys/` folder. If you find exposed credentials in this repository, report them privately as described above.
