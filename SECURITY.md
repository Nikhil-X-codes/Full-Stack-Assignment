# Security

## Trust boundaries and controls

| Area | Implemented protection |
|---|---|
| Identity | GitHub OAuth App code flow; random, browser-session-bound, one-use state; ten-minute expiry; bounded provider timeouts; stable GitHub ID accounts; no email-based merging |
| Tokens | Signed backend JWT; fixed algorithm and issuer; 15-minute access; seven-day rotating refresh; blacklist; HttpOnly SameSite=Lax cookies; no tokens in localStorage, JavaScript responses or redirect query strings |
| CSRF | Django CSRF checks explicitly enforced for cookie-authenticated mutations and refresh/logout; frontend sends X-CSRFToken; OAuth callback is protected by state |
| Authorization | Private endpoints require authentication; creator checks on writes; ownership-filtered querysets; creator bookings scoped to owned sessions; role/profile allowlist; no administrative endpoints |
| Browser | React text escaping; no raw HTML injection; same-origin API; CSP, frame denial, content type and referrer headers; hosted Stripe redirect origin checked |
| Uploads | 5 MB file limit, 6 MB request cap, real-image parsing, 20 MP cap, resized and re-encoded JPEG, metadata removal, UUID filenames and private bucket; owner prefixes on image references |
| Booking | PostgreSQL row lock on session; database uniqueness for active user/session booking; capacity checked under lock; server-owned amounts; explicit hold expiry; booking history protected from deletion |
| Payments | Test keys only; Stripe-hosted card entry; signed webhook; checkout/amount/currency/payment-status validation; event deduplication; idempotency keys; automatic test refund for late paid events when capacity is unavailable |
| Abuse | Shared atomic Redis counters plus edge IP limits; per-user booking/upload limits; upstream request timeouts |
| Infrastructure | Separate containers, unprivileged Python process, no host ports for backend/database/Redis/MinIO, persistent volumes, health checks and committed migrations |

## Local development vs public deployment

The checked-in fallback credentials are **local-only examples**. They let the catalog boot without interactive setup. OAuth/Stripe have no fallback credentials and cannot be used until configured. The application intentionally has no password or demo-login endpoint.

Before exposing the app publicly:

1. Generate a unique Django secret and strong database/MinIO credentials; store them in a secret manager or private environment. Exclude .env from Git and CI logs. Rotate any exposed credentials.
2. Set a single HTTPS APP_ORIGIN, exact GITHUB_REDIRECT_URI and explicit DJANGO_ALLOWED_HOSTS. Update the GitHub OAuth App callback.
3. Add TLS at the public reverse proxy and redirect all HTTP to HTTPS. Set COOKIE_SECURE=true. Keep DJANGO_DEBUG=false and TESTING unset. Enable HSTS only after HTTPS is confirmed.
4. If TLS terminates before this Nginx, configure the trusted proxy chain deliberately. The supplied local proxy overwrites X-Forwarded-Proto with its own scheme; do not trust arbitrary client headers or enable Django SECURE_PROXY_SSL_HEADER without a controlled boundary.
5. Use the actual public S3/MinIO origin for presigning. If objects move to another origin, update Nginx CSP img-src with that exact storage origin. Never make the entire bucket public or put S3 credentials in frontend code. Replace MinIO root credentials with a bucket-scoped service account for deployments.
6. Keep private services on an isolated network. Add backups, monitoring, log rotation, alerting and a tested restoration procedure. Restrict allowed host names at the public edge as well as Django.
7. Run Django `check --deploy` and resolve deployment-specific warnings. Scan the dependency lockfiles and pin image digests after validating the release. The supplied image tags are reproducible configuration, not immutable digests.
8. Register an HTTPS Stripe **test** webhook and verify duplicate, failed, delayed and expired deliveries. Do not remove the live-payment guard without a separate production payments review.
9. Schedule `python manage.py cleanup` daily for expired token/session rows and payment holds. Add lifecycle handling for unreferenced uploads; objects are currently retained indefinitely.
10. Configure log retention and redact request bodies and secrets at your infrastructure layer. Django API errors return generic unexpected-error responses; provider secrets and tokens must never be added to logs.

## Explicit limitations

- Access JWTs already issued remain valid until their 15-minute expiry after logout; refresh is revoked. For immediate access revocation use a token version or denylist checked on each request.
- Sequential refresh replay is blocked. Fully atomic rotation against simultaneous refresh requests across multiple browser tabs is not guaranteed by SimpleJWT’s blacklist flow. The client coalesces refresh requests within one tab; stronger distributed refresh-session locking is a future hardening item.
- Creator opt-in is a product choice. If vetted creators are required, replace it with an admin approval workflow; never treat creator status as an administrative role.
- Rate limits use fixed windows, allowing bursts across boundaries. Redis failure fails sensitive requests closed with a server error. In multi-proxy/cloud deployment, revisit IP identity and distributed edge limits.
- Only image uploads are supported. No antivirus service or general-file upload pipeline is included. Re-encoding reduces image risks; it is not a replacement for dependency patching. An uploaded object can be orphaned if a subsequent profile/session save fails.
- MinIO uses root credentials on the private Docker network for straightforward assignment setup. A shared Compose network is not equivalent to strict service-level network isolation. Use least-privilege service credentials and network controls in production.
- PostgreSQL and Stripe do not share a transaction. The implementation holds the session lock during Checkout creation with an idempotency key. A process/database failure after Stripe accepted a request but before the database commit can leave an orphan Checkout. Production would persist a payment attempt before remote calls and run a reconciliation worker/outbox. The project does not claim financially exact-once behavior.
- Duplicate valid webhook fulfillment is serialized by the session lock and deduplicated in the database. Refund requests use stable Stripe idempotency keys; operators must still reconcile provider/DB state after extended outages.
- Stripe calls use a ten-second request timeout and one network retry. Calls occur while holding the inventory lock, so a slow provider can delay other reservations for that session. GitHub calls have explicit ten-second timeouts.
- No customer cancellation/refund UI, creator payout flow, attendance links, notifications, taxes, fraud controls, multi-currency support, or automatic rescheduling exists. The assignment did not require these.
- Infrastructure has no production TLS, high availability, backup scheduler or deployment target configured. GitHub and Stripe tests use mocks; real sign-in and Checkout still need the acceptance checks in docs/PHASES.md.

## Reporting a vulnerability

Send a private report to the repository owner through their configured private security reporting channel. Include reproduction steps, affected version and impact. Do not include secrets, live card data, or other users’ personal information in public issues. No invented contact address is provided.
