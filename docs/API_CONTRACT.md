# SentinelOps — API Contract (LOCKED)

All teams (backend, frontend, agent, tests) must follow this contract exactly.
Base URL: `http://localhost:8000` (backend), frontend dev server `http://localhost:5173`
proxies `/api` → `http://localhost:8000`. API prefix: `/api/v1`.
Health: `GET /health` → `{"status":"ok","db":"ok","version":"0.1.0"}`.

## Conventions
- Auth: `Authorization: Bearer <access JWT>` (15-min expiry... use 60 min; refresh 7 days).
  Agent ingest: `X-Agent-Key: <agent key>`. API-key reads: `X-API-Key: <key>`.
- Errors: standard FastAPI — `{"detail": "..."}`; validation → 422.
- Pagination: `GET` list endpoints accept `page` (default 1), `page_size` (default 20, max 100)
  and return `{"items": [...], "total": N, "page": P, "page_size": S, "pages": K}`.
- Timestamps: ISO-8601 UTC (`2026-12-05T12:00:00Z`). Money/ids: UUID strings.
- IDs are UUIDs. `workspace_id` is a path param on workspace-scoped routes.
- Roles (workspace-scoped): `owner`, `admin`, `engineer`, `viewer`.
  Minimum role per endpoint is listed; the backend MUST enforce it, not just the UI.
  Viewer = read-only. Engineer = read + create/update services, checks, incidents,
  comments, acknowledge. Admin = engineer + manage members (not owner role changes),
  alert rules, API keys, recovery actions, settings. Owner = admin + workspace delete,
  owner transfer, member role changes to owner.
- Every write creates an `audit_logs` row (actor, workspace_id, action, resource, details).

## Auth — /api/v1/auth
- `POST /auth/register` {email, password>=8, full_name} → 201
  `{user:{id,email,full_name,created_at}, access_token, refresh_token, workspace:{id,name}}`
  Creates the user AND a personal workspace ("<Name>'s Workspace") where they are owner.
- `POST /auth/login` {email, password} → `{access_token, refresh_token, user}`
- `POST /auth/refresh` {refresh_token} → `{access_token, refresh_token}` (rotates; old revoked)
- `POST /auth/logout` {refresh_token} → `{"ok": true}` (revokes)
- `POST /auth/forgot-password` {email} → `{"ok": true}` ALWAYS (no account enumeration).
  Token is emailed if SMTP is configured; otherwise written to the backend log
  (dev only) — never returned in the response.
- `POST /auth/reset-password` {token, new_password} → `{"ok": true}`
- `POST /auth/verify-email` {token} → `{"ok": true}` (sets users.email_verified=true)
- `GET /auth/me` → `{user, workspaces:[{id,name,role}]}` (auth required)
- `PATCH /auth/me` {full_name?, timezone?, language?} → user (auth required)
- `POST /auth/change-password` {current_password, new_password} → `{"ok": true}`

## Workspaces — /api/v1/workspaces
- `GET /workspaces` → list of memberships `{id, name, role, created_at}` (auth)
- `POST /workspaces` {name} → 201 workspace, requester = owner
- `GET /workspaces/{wid}` (member) · `PATCH /workspaces/{wid}` {name?} (admin+)
- `DELETE /workspaces/{wid}` (owner only)
- `GET /workspaces/{wid}/members` (member) → `[{user_id, email, full_name, role, joined_at}]`
- `POST /workspaces/{wid}/invites` {email, role} (admin+) → 201 `{id, email, role, token, expires_at}`
  (token is returned once; invite link is `/invite/{token}`)
- `GET /invites/{token}` (public) → `{email, workspace_name, role, expires_at}`
- `POST /invites/{token}/accept` (auth) → joins workspace with the invited role
- `PATCH /workspaces/{wid}/members/{user_id}` {role} (owner; admin may change engineer/viewer only)
- `DELETE /workspaces/{wid}/members/{user_id}` (admin+; owner cannot remove self if sole owner)

## Services — /api/v1/workspaces/{wid}/services
Service: `{id, workspace_id, name, type, url?, host?, port?, interval_seconds (30–3600, default 60),
timeout_seconds (default 10, max 30), expected_status (default 200), headers? (object, values encrypted at rest),
auth_header? (encrypted, never returned), check_ssl (bool), is_public (bool, status page),
status: up|down|degraded|unknown, last_checked_at, uptime_30d, avg_response_ms, created_at}`.
- `allow_private` (bool, default false, admin/owner only): explicit opt-in to monitor a
  private/loopback target (controlled local monitoring, e.g. the demo service). Default
  SSRF behavior blocks all private/reserved IPs; with `allow_private` the scheme/host/
  resolution checks still apply and the cloud metadata IP 169.254.169.254 stays blocked.
  Redirect targets are re-validated with the service's own flag.
- Check semantics: transport error or HTTP 5xx → `down` (severity critical);
  other unexpected status / JSON mismatch / SSL < 14 days → `degraded` (severity high).
- `GET /services?type=website|api|tcp|dns&status=&search=` (member; paginated)
- `POST /services` (engineer+) — SSRF validation: URL must be http/https, host must resolve to a
  PUBLIC IP (block loopback, RFC1918, link-local, multicast, reserved, metadata 169.254.169.254);
  validate redirects (follow max 3, each re-validated); timeout + 5 MB response cap.
  `type=api` additionally accepts `method` (GET/HEAD/POST/PUT/PATCH only; destructive methods
  POST/PUT/PATCH/DELETE require `allow_write_methods=true` AND admin+), `expected_json_path?`,
  `expected_json_value?`.
- `GET /services/{sid}` (member) · `PATCH /services/{sid}` (engineer+) · `DELETE /services/{sid}` (admin+)
- `POST /services/{sid}/check` (engineer+) → runs one immediate check, returns the check record
- `GET /services/{sid}/checks?from=&to=` (member; paginated, newest first)
  Check: `{id, service_id, status: up|down|degraded, status_code?, response_time_ms?,
  error?, dns_ms?, ssl_days_left?, checked_at}`
- `GET /services/{sid}/metrics?range=24h|7d|30d` (member) →
  `{points:[{t, response_time_ms, up}], uptime_pct, avg_ms, p95_ms, checks_total, checks_failed}`
- `GET /services/{sid}/uptime?days=30` (member) → `{days:[{date, uptime_pct, checks, failed}]}`

## Agents / Servers — /api/v1/workspaces/{wid}/agents
Agent: `{id, workspace_id, name, hostname, os_info, status: online|offline|unknown,
last_heartbeat_at, created_at}` (api_key shown ONLY at creation).
- `POST /agents` {name} (admin+) → 201 `{agent, api_key}`
- `GET /agents` (member) · `GET /agents/{aid}` (member) · `DELETE /agents/{aid}` (admin+, revokes key)
- `GET /agents/{aid}/metrics?range=24h|7d` (member) →
  `{points:[{t, cpu_percent, memory_percent, disk_percent, net_rx_bps, net_tx_bps}], latest:{...}}`
- `GET /servers` (member) → agents with latest metrics flattened for the Servers page
- `POST /agents/ingest` (X-Agent-Key, NO JWT) — body:
  `{hostname, os_info, cpu_percent, cpu_count, memory_percent, memory_used_bytes,
  memory_total_bytes, disk_percent, disk_used_bytes, disk_total_bytes,
  disk_read_bps, disk_write_bps, net_rx_bps, net_tx_bps, uptime_seconds,
  load_avg?, cpu_temp_c?}` → `{"ok": true}`. Unknown hostname → 401. Updates
  heartbeat + stores one `metric_records` row. Rate-limited per key (max 1/5s).

## Dashboard — /api/v1/workspaces/{wid}/dashboard
- `GET /dashboard` (member) →
  `{services_total, services_up, services_down, services_degraded,
   incidents_active, incidents_resolved_30d, uptime_30d_pct, avg_response_ms,
   hosts: {online, total, cpu_avg, memory_avg, disk_max},
   recent_alerts: [notification...], recent_activity: [audit...], recent_incidents: [...]}`.
  All values computed from real data; zeros/empty when no data (never invented).
- `GET /dashboard/timeseries?metric=response_time|cpu|memory&range=24h|7d` (member) →
  `{points:[{t, value}]}` (workspace-wide averages from real records)
- WebSocket `GET /api/v1/ws?token=<JWT>&workspace_id=<uuid>` — server pushes JSON events:
  `{"type":"service_status"|"metric"|"incident"|"alert","workspace_id","payload":{...},"ts"}`.
  Client must reconnect with backoff. No WS auth other than the JWT query param.

## Incidents — /api/v1/workspaces/{wid}/incidents
Incident: `{id, workspace_id, service_id?, agent_id?, title, description, severity:
critical|high|medium|low|informational, status: detected|acknowledged|investigating|resolved,
detected_at, acknowledged_at?, resolved_at?, duration_seconds?, assigned_to?,
root_cause?, resolution_notes?, created_by: system|user}`.
- `GET /incidents?status=&severity=&service_id=` (member; paginated)
- `GET /incidents/{iid}` (member) → incident + `timeline:[incident_events]` + `comments:[...]`
  Timeline event: `{id, event_type: detected|acknowledged|investigating|resolved|recovered|comment|assigned, message, created_at}`.
- `POST /incidents/{iid}/acknowledge` (engineer+) · `POST /incidents/{iid}/investigate` (engineer+)
- `POST /incidents/{iid}/resolve` {resolution_notes?, root_cause?} (engineer+)
- `POST /incidents/{iid}/reopen` (engineer+)
- `POST /incidents/{iid}/assign` {user_id} (engineer+)
- `POST /incidents/{iid}/comments` {body} (engineer+)
- `GET /incidents/{iid}/analysis` (member) → latest `ai_analysis` for the incident (or 404)
- Auto-creation (backend): a failed check creates an incident (severity: down=critical,
  degraded=high, ssl_expiry<14d=medium, threshold breach per alert rule severity) ONLY if
  no open incident exists for the same service + same reason (deduplication).
  Recovery (check passes after failure) auto-resolves with event "recovered".

## Alerts & notifications — /api/v1/workspaces/{wid}/...
- Alert rule: `{id, name, metric: cpu|memory|disk|response_time|error_rate|downtime|ssl_expiry,
  operator: gt|lt, threshold, duration_seconds, severity, service_id?, enabled, cooldown_seconds}`.
- `GET /alert-rules` · `POST /alert-rules` (admin+) · `PATCH /alert-rules/{rid}` (admin+) ·
  `DELETE /alert-rules/{rid}` (admin+)
  NOTE (verified 2026-12-05): `GET /alert-rules`, `GET /agents`, `GET /servers`,
  `GET /status-pages`, `GET /recovery-actions/executions` return BARE JSON arrays, not the
  paginated `{items,…}` envelope. Clients must handle both shapes.
- Notification: `{id, title, body, severity, channel: in_app|email|telegram, read, created_at,
  incident_id?, service_id?}`.
- `GET /notifications?unread_only=&page=` (member) · `POST /notifications/{nid}/read` (member) ·
  `POST /notifications/read-all` (member)
- `GET /notification-channels` (admin+) · `POST /notification-channels` {type: email|telegram, config}
  (admin+) — SMTP comes from env vars; Telegram needs bot token (stored encrypted, never returned).
  Email sending is best-effort; if SMTP is not configured, email channel reports `not_configured`.

## AI insights — /api/v1/workspaces/{wid}/...
- `GET /insights?service_id=&type=` (member; paginated) → `ai_analysis` rows:
  `{id, service_id?, agent_id?, incident_id?, type: anomaly|diagnosis|forecast,
   title, summary, observed: {...facts}, inferred_causes: [...], suggested_actions: [...],
   confidence: 0..1, data_sufficient: bool, model: statistical|isolation_forest|rule_based,
   created_at}`. Observed facts and inferred causes are SEPARATE fields — never merge them.
- `POST /services/{sid}/analyze` (engineer+) → runs analysis now, returns the analysis record.
  Statistical z-score always available; Isolation Forest only when >= 50 samples for that
  series (otherwise `data_sufficient=false` + warning text).
- `GET /insights/{iid}` (member)

## Analytics & reports — /api/v1/workspaces/{wid}/...
- `GET /analytics/overview?from=&to=` (member) →
  `{mttd_seconds, mttr_seconds, incidents_total, incidents_by_severity:{...},
   uptime_pct, avg_response_ms, error_rate_pct}` (nulls when no data; formulas documented in docs)
- `GET /analytics/uptime?from=&to=` (member) → per-service daily uptime
- `GET /reports/export.csv?type=uptime|incidents|checks&from=&to=` (member) → CSV download
- `GET /reports/export.pdf?type=uptime|incidents&from=&to=` (member) → PDF download

## Status pages (public) — /api/v1/...
- `GET /workspaces/{wid}/status-pages` (member) · `POST /workspaces/{wid}/status-pages`
  {slug, title, service_ids[]} (admin+) · `PATCH /workspaces/{wid}/status-pages/{id}` (admin+)
- `GET /public/status/{slug}` (NO auth) → `{title, overall: operational|degraded|partial_outage|
  major_outage|maintenance, services:[{name, status, uptime_30d}], incidents:[public updates],
  maintenance:[...], updated_at}` — NEVER include hostnames, IPs, URLs, or internal details.
- `POST /workspaces/{wid}/status-pages/{id}/maintenance` {title, message, starts_at, ends_at} (admin+)
- `GET /workspaces/{wid}/status-pages/{id}/maintenance` (member)

## Team, audit, settings, API keys, recovery — /api/v1/workspaces/{wid}/...
- `GET /audit-logs?from=&to=&actor=&action=&page=` (admin+)
- `GET /settings` (member) · `PATCH /settings` (admin+) — `{monitoring_defaults, thresholds,
  retention_days, timezone, language, notification_prefs}`
- `GET /api-keys` (admin+) → masked keys · `POST /api-keys` {name, scopes:[read]} (admin+) →
  `{id, name, key}` (key shown ONCE) · `DELETE /api-keys/{kid}` (admin+)
- `GET /recovery-actions` (admin+) → allowlisted actions:
  `[{id:"recheck-service", label, description, risk:"low"},
    {id:"restart-agent-collection", label, description, risk:"medium"}]`
  (NO arbitrary shell commands. Ever.)
- `POST /recovery-actions/{aid}/execute` {dry_run: bool, confirm: bool, service_id?|agent_id?}
  (admin+, requires confirm=true unless dry_run) → `{execution_id, dry_run, result}`.
- `GET /recovery-actions/executions` (admin+)

## Frontend routes (React Router)
`/login` `/register` `/forgot-password` `/reset-password/:token` `/invite/:token`
`/dashboard` (Command Center) `/health` `/websites` `/websites/:id` `/apis` `/apis/:id`
`/servers` `/servers/:id` `/network` `/agents` `/incidents` `/incidents/:id` `/alerts`
`/insights` `/recovery` `/analytics/performance` `/analytics/uptime` `/analytics/reports`
`/team` `/status` `/status/:slug` (public, no auth layout) `/audit` `/settings`
`/docs` `/api-reference`. Sidebar exactly as in the spec section 6.
Auth state: access token in memory + refresh in httpOnly cookie is ideal; MVP may use
localStorage for the access token with a documented note — never store passwords.
API client: TanStack Query, base `/api/v1`, 401 → refresh once → retry, else redirect /login.
All pages must show honest empty/offline states when the backend has no data.

## Design tokens (frontend)
- bg #090B0F, secondary bg #10141C, card #151A23, accent emerald #10B981,
  secondary accent #3B82F6, critical #EF4444, warning #F59E0B,
  text #F1F5F9, muted #94A3B8. Dark default + working light mode.
- Fonts: Inter (UI) + JetBrains Mono (metrics/code) via @fontsource packages (bundled, no CDN).
- Tailwind v3, Recharts, lucide-react, framer-motion (sparingly), react-router-dom v6,
  @tanstack/react-query v5. i18n: `src/i18n/en.json` + `bn.json`, language switcher in Settings.
