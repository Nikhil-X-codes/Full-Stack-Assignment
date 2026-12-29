# Verification report

Checked 29 December 2026 on Windows 11 with Docker 29.9.3 and Compose 5.7.1. Only checks that were actually run are marked as passed.

| Check | Result |
|---|---|
| `docker compose` build and startup, six services | Passed |
| Django system check and migration drift check | Passed |
| Backend tests on Compose PostgreSQL, including the concurrent last-seat test | 66 passed |
| Frontend API-client tests | 6 passed |
| Frontend production build | Passed |
| `npm audit` | 0 vulnerabilities |
| `scripts/e2e.mjs` through the proxy, phases 1-8 | 49 passed |
| Browser walkthrough in Chrome/Edge, desktop and 390 px wide | 30 passed |
| MinIO upload, signed read through the proxy, unsigned read and listing denied | Passed (part of the end-to-end check) |
| Proxy and per-user rate limits | Passed (part of the end-to-end check) |
| Razorpay webhook handling | Passed with locally signed events |
| Razorpay's real payment window loads under the site's security policy | Passed with a placeholder key; no payment made |
| GitHub sign-in and sign-out with a real account | Passed; login tokens are not readable by page scripts |
| Razorpay accepts the configured test keys | Passed |
| Complete Razorpay test payment | **Not run yet** |
| GitHub Actions workflow | **Not run yet**: runs on the first push |
| Public deployment | Not done |

The OAuth callback and Razorpay API calls are covered by tests that mock GitHub and Razorpay. In the end-to-end and browser checks, test users received their JWTs from `manage.py` inside the container; the application has no login shortcut.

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
| Prices below the payment provider's minimum could be saved but never paid | Rejected; Razorpay's minimum is ₹1 |
| Sign-in errors appeared below the fold; free bookings showed no confirmation; prices were entered in the smallest currency unit | Messages at the top of the page; prices entered in rupees |

## Reproduce

```bash
docker compose up --build -d
docker compose exec -e TESTING=true backend pytest -q
node scripts/e2e.mjs            # Node 22+
cd frontend && npm ci && npm test && npm run build
```

To include the four signed-webhook checks, give the backend and the script the same `RAZORPAY_WEBHOOK_SECRET`. Any value works locally.
