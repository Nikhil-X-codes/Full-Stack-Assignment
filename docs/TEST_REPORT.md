# Verification report

Checked 29 December 2026 on Windows 11 with Docker 29.9.3 and Compose 5.7.1. Only checks that were actually run are marked as passed.

| Check | Result |
|---|---|
| `docker compose` build and startup, six services | Passed |
| Django system check and migration drift check | Passed |
| Backend tests on Compose PostgreSQL, including the concurrent last-seat test | 50 passed |
| Frontend API-client tests | 6 passed |
| Frontend production build | Passed |
| `npm audit` | 0 vulnerabilities |
| `scripts/e2e.mjs` through the proxy, phases 1-8 | 48 passed |
| Browser walkthrough in Chrome/Edge, desktop and 390 px wide | 27 passed |
| MinIO upload, signed read through the proxy, unsigned read and listing denied | Passed (part of the end-to-end check) |
| Proxy and per-user rate limits | Passed (part of the end-to-end check) |
| Signed Stripe webhook handling | Passed with locally signed events |
| GitHub sign-in with a real account | **Not run**: needs OAuth App credentials |
| Stripe hosted Checkout with a test card | **Not run**: needs a Stripe test account |
| GitHub Actions workflow | **Not run**: needs the repository to be pushed |
| Public deployment | Not done |

The OAuth callback and Checkout creation are covered by tests that mock GitHub and Stripe. In the end-to-end and browser checks, test users received their JWTs from `manage.py` inside the container; the application has no login shortcut.

## Problems found and fixed

| Problem | Fix |
|---|---|
| Startup failed on a clean machine: the pinned `minio/minio` image could not be pulled | Chainguard's MinIO image, pinned by digest |
| Nginx kept the backend's old address after the container was recreated | Upstreams are re-resolved through Docker DNS |
| About 16 quick page loads used up the sign-in rate limit and showed signed-in users as signed out | `/auth/config/` uses the general limit; the profile loads independently |
| Creator studio showed an error once the 15-minute access token expired | The API answers 401, so the client refreshes and retries |
| An invalid access cookie hid the public catalog | Treated as signed out |
| Sessions that had started could not be edited or unpublished | The start time is validated only when it changes |
| Saving a booked session could fail because the browser drops seconds from the time | The same minute is not treated as a change |
| Attendees and owners got "not found" for unpublished sessions | Visible to the owner and to people who booked |
| A malformed OAuth state or webhook booking ID caused a server error | Rejected cleanly |
| Prices from 1 to 49 cents could be saved but never paid | Rejected; Stripe's minimum is 50 cents |
| Sign-in errors appeared below the fold; free bookings showed no confirmation; prices were entered in cents | Messages at the top of the page; prices entered in dollars |

## Reproduce

```bash
docker compose up --build -d
docker compose exec -e TESTING=true backend pytest -q
node scripts/e2e.mjs            # Node 22+
cd frontend && npm ci && npm test && npm run build
```

To include the four signed-webhook checks, give the backend and the script the same `STRIPE_WEBHOOK_SECRET`. Any value works locally.
