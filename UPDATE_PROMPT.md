# SentinelOps update prompt (audit 2026-12-25)

> Written after auditing the live site (https://sentinelops-e4b.pages.dev),
> the frontend code, README and Portfolio state. Use this prompt as-is for
> the next implementation round; it is also the spec the 2026-12-25 local
> round was built from.

## Prompt

You are improving SentinelOps, a live full-stack infrastructure monitoring
platform (React+TS frontend on Cloudflare Pages, FastAPI backend on Render
free tier, Neon Postgres). It is a flagship portfolio project, so a visitor
arriving from the Portfolio/GitHub must understand it in 10 seconds.

Rules: no fake data, buttons, stats or demo credentials; honest empty
states and honest free-tier limits; keep the current dark emerald design;
small reviewable changes; tests must pass; do not push/deploy without the
owner's approval of the specific batch.

### Audit findings to fix, in priority order

1. **No public landing page (biggest portfolio leak).** `/` redirects
   straight to a bare login form. A recruiter sees nothing about the
   product. Add a public landing page at `/`: what it is, feature grid
   (website/API/TCP/DNS checks, server agent, incidents, alerts, AI
   insights, status pages), tech stack, "Create free account" / "Sign in"
   CTAs, GitHub repo link, and an honest note that the free backend may
   take ~1 minute to wake. Signed-in users go to `/dashboard`.
2. **No page metadata.** `index.html` has only `<title>SentinelOps</title>`:
   no description, Open Graph, theme-color or favicon — shared links look
   broken. Add all of them (favicon as a real SVG file).
3. **Auth UX rough edges.** No `autocomplete` attributes (password managers
   struggle), no show/hide password, buttons stay enabled while submitting
   (double-submit), and no hint that the first sign-in can be slow while
   the free server wakes. `Invite` misuses `useState` as an effect;
   `Forgot` swallows errors silently. Fix all.
4. **Generic GitHub link.** Sidebar "GitHub" points to `https://github.com`
   instead of the project repo. Point it to
   `https://github.com/mdirfanmahmud537/SentinelOps`.
5. **Dashboard clarity.** Response-time chart Y axis has no unit; no
   "last updated" indication. Add `ms` unit and an updated-at time.
6. **Stale README/CHANGELOG.** README still says "v0.1.0 in development",
   has no live-demo link, and 3 of 5 screenshots are "to be added".
   Add the live URL + honest free-tier note; keep screenshot gaps honest.
7. **Portfolio out of date.** Portfolio still describes SentinelOps as
   "MVP verified locally / not yet publicly deployed". Update it to the
   live link (standing update-on-build rule) — prepare the exact
   `portfolio-data.js` change; push only with approval.
8. **404 page** is unstyled plain text. Make it match the app shell and
   link to both the landing page and the Command Center.

### Known limitations to state, not hide

- Render free tier sleeps after ~15 min idle: scheduler pauses while
  asleep, first request ~50s+. True 24/7 needs always-on (~$7/mo) or an
  external keep-alive ping. Do not claim 24/7 monitoring.
- Email/password reset needs SMTP, which is not configured in production;
  in-app alerts work, email alerts are best-effort.
- Screenshots: service detail, servers, public status page still missing.
- E2E test workspaces ("E2E Test (automated)") exist on the live DB.

### Verify

Frontend unit tests + production build with `VITE_API_URL` set; new landing
page covered by a test; report passed / failed / could-not-test honestly,
including anything only verifiable after deploy.
