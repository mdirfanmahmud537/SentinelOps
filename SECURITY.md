# SentinelOps — Security Policy

## Responsible disclosure

If you find a security vulnerability in SentinelOps, please report it
privately — **do not open a public GitHub issue**.

- Email the maintainer (see `README.md` / GitHub profile for contact) with:
  a description, steps to reproduce, and the impact you believe it has.
- Please allow a reasonable time for a fix before any public disclosure.
- Do not access, modify, or delete other users' data while investigating,
  and do not perform denial-of-service testing against shared instances.

We will acknowledge receipt, confirm the issue, and credit you in the
CHANGELOG unless you ask not to be.

## Security controls implemented

### Authentication & sessions

- Passwords are hashed (never stored in plain text); minimum length 8.
- Access tokens expire after 60 minutes; refresh tokens (7 days) rotate on
  use and the old token is revoked. Logout revokes the refresh token.
- `POST /auth/forgot-password` always returns `{"ok": true}` — it never
  reveals whether an account exists. Reset tokens are emailed if SMTP is
  configured, otherwise written to the backend log (dev only) — never
  returned in the response.
- Email verification sets `users.email_verified=true`.

### Authorization (RBAC)

- Workspace-scoped roles: `owner`, `admin`, `engineer`, `viewer`.
- The **backend enforces** the minimum role per endpoint (contract,
  `docs/API_CONTRACT.md`); the frontend only hides UI affordances.
- Viewer is read-only; destructive/admin actions require admin+; workspace
  deletion and owner-role changes require owner.

### SSRF protection (service checks)

- URLs must be `http`/`https`; the host must resolve to a **public** IP.
  Loopback, RFC1918, link-local, multicast, reserved ranges, and the cloud
  metadata address `169.254.169.254` are blocked.
- At most 3 redirects, each re-validated; 5 MB response cap; per-service
  timeout (max 30 s). Stored auth headers are never sent to a redirected host.
- API check write methods (POST/PUT/PATCH) require `allow_write_methods=true`
  **and** admin+; DELETE is never an allowed check method.

### Secrets at rest

- Service `headers` / `auth_header` and Telegram bot tokens are encrypted
  at rest (Fernet, `ENCRYPTION_KEY`) and never returned by the API.
- API keys and agent keys are shown **only once**, at creation; listings are
  masked. Keys are stored hashed.
- `.env` files, `.dbpass.local`, keystores, and `*.pem`/`*.key` files are
  gitignored — never commit them. Rotate any secret that is ever committed.

### Agent ingest

- Agents authenticate with `X-Agent-Key` (no JWT). Unknown hostname → 401.
- Ingest is rate-limited to max 1 request / 5 s per key.
- An agent key can only submit metrics for its own host; deleting the agent
  revokes the key.

### Recovery actions

- **Allowlist only:** `recheck-service` (low risk) and
  `restart-agent-collection` (medium risk). There is no endpoint that runs
  arbitrary shell commands, and none will be added.
- Executing an action requires admin+, and `confirm=true` unless it is a
  dry run. Every execution is logged.

### Audit & data exposure

- Every write creates an `audit_logs` row (actor, workspace, action,
  resource, details); audit logs are admin+ only.
- Public status pages never include hostnames, IPs, URLs, or internal details.
- API list endpoints are paginated (max 100/page) to limit data exposure.

### Transport & deployment

- Run behind HTTPS in production; the compose setup is for local/dev use.
  Set strong `SECRET_KEY`, `ENCRYPTION_KEY`, and `POSTGRES_PASSWORD` in
  `.env` (see `.env.example`) — never use the placeholder values.
- Containers run unprivileged (no `privileged: true` anywhere); the backend
  and agent images run as a non-root user.
- The demo service (`demo/`) binds `127.0.0.1` only and its
  `/admin/toggle-down` endpoint has no auth by design — never expose it
  publicly.

## Known limitations (security)

- MVP may store the access token in `localStorage` (documented in the
  contract); the ideal is access token in memory + refresh in an httpOnly
  cookie. Passwords are never stored client-side.
- Email sending is best-effort; if SMTP is not configured, the email
  channel reports `not_configured` instead of silently dropping alerts.
- Dependency audits (`pip-audit`, `npm audit`) run weekly in CI as
  non-blocking warnings — findings are triaged, not auto-merged.

## Reporting scope

In scope: the backend API, the frontend, the agent, the demo service, and
the Docker/CI configuration in this repository. Out of scope: third-party
services SentinelOps monitors, and the user's own infrastructure.
