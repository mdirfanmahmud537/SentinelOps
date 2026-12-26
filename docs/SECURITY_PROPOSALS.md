# Security proposals (awaiting decision, not implemented)

## 5. Registration email enumeration
Options:
A. Generic response always ("check your email to continue"), send verification
   mail for new accounts and "you already have an account" mail for existing
   ones. Best UX+privacy; needs working SMTP (currently unconfigured).
B. Keep current explicit error, rely on rate limiting (10/min/IP, now
   per-real-IP). Simplest; enumeration still possible slowly.
C. CAPTCHA (Turnstile) on register + generic error. No email needed for the
   error path, but new users still need verification flow design.
Recommendation: A once SMTP is set up; B until then.

## 6. HttpOnly cookie tokens
Plan: backend sets access (15m) + refresh (7d, rotating, hashed server-side)
as HttpOnly, Secure, SameSite=Lax cookies on the API domain; frontend drops
localStorage tokens, sends credentials:'include'. CSRF: SameSite=Lax plus
double-submit token header (X-CSRF-Token from a non-HttpOnly cookie) on all
mutating requests; CORS allowlist already concrete. Cross-site note:
pages.dev -> onrender.com is cross-site, so cookies need SameSite=None;Secure
which weakens CSRF defence and may be blocked as third-party — a custom
domain for both (e.g. app./api. same registrable domain) is strongly
recommended first. WebSocket then authenticates via cookie on upgrade
(keep first-message auth as fallback). Migration: dual-accept Bearer+cookie
for one release, then remove Bearer.
