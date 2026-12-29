# Ahoum · Sessions Marketplace

A client-rendered React marketplace with Django REST Framework, PostgreSQL, GitHub OAuth and backend-issued JWTs. Includes all three assignment bonuses: Stripe **test-mode** Checkout, private MinIO image storage and rate limiting.

## Start here

Prerequisites: Docker Desktop with Compose v2 (or Docker Engine + Compose), Git, and available port 8080. Enable Linux containers on Windows. The database, Redis and MinIO have no published host ports.

```bash
# After extracting the ZIP, open a terminal inside ahoum-marketplace.
cp .env.example .env
# Add GitHub credentials; see OAuth setup below. Stripe credentials are optional for free sessions.
docker compose up --build
```

PowerShell uses `Copy-Item .env.example .env` instead of `cp`. If your system provides the legacy command, `docker-compose up --build` reads the same compose.yaml; Compose v2 is the supported target configuration. Even without an .env, `docker compose up --build` has local-only defaults and starts the public sample catalog. OAuth and paid checkout intentionally stay disabled until configured. No fake login or payment bypass is included.

Open **http://localhost:8080**. First startup builds the client, applies committed migrations, initializes the private MinIO bucket and seeds four sample sessions. Later startups preserve data. Sample sessions belong to an inactive guide account; sign in and create your own to manage sessions. Sample dates are set once; disable seeds with `SEED_DEMO=false` for an empty marketplace.

```bash
docker compose ps
docker compose logs -f backend
docker compose down          # preserves named volumes
# DESTRUCTIVE local reset, only when you want to erase all application data:
# docker compose down -v
```

## GitHub OAuth setup

1. In GitHub Settings → Developer settings → OAuth Apps → New OAuth App, create an **OAuth App**, not a GitHub App.
2. Homepage URL: `http://localhost:8080`.
3. Authorization callback URL: `http://localhost:8080/api/auth/github/callback/` (include trailing slash).
4. Copy the client ID and generate a client secret. Put them in `.env` as `GITHUB_CLIENT_ID` and `GITHUB_CLIENT_SECRET`. Never put the secret in frontend variables.
5. Keep `GITHUB_REDIRECT_URI` exactly equal to the callback URL. Recreate the backend after changing environment variables:

```bash
docker compose up -d --force-recreate backend
```

Sign in with GitHub. The backend checks a ten-minute, one-use OAuth state tied to the browser session, exchanges the code server-side, and looks up the account by stable GitHub ID. It issues a 15-minute access JWT and seven-day rotating refresh JWT in HttpOnly cookies. The frontend sends cookies and a CSRF header, refreshing access automatically. GitHub tokens are discarded after reading identity. No email scope or email-based account merging is used.

## Roles and demo flow

This is an **open creator marketplace**: all OAuth accounts begin as users. A signed-in user explicitly opts in through **My space → Become a creator**. Creator status grants session publishing, never administrative access. General profile PATCH requests cannot change roles.

1. Sign in as account A. Update your name/avatar in **My space**.
2. Click **Become a creator**, then open **Creator studio → New session**.
3. Choose a future start time, capacity, duration and category. Set price to **0** for a free session. Optionally upload a JPEG/PNG/WebP cover. Save it as published.
4. Use a separate browser/private window with **another GitHub account B**. Creators cannot book their own sessions.
5. Find the session in the public catalog, open it and click **Book now**. The confirmed booking appears in My space. Repeating the request returns the existing active booking.
6. Account A sees the attendee in Creator studio. Editing and deleting another creator’s session is blocked by the backend.
7. Create a past session via a test fixture, or wait until a session starts, to verify past bookings. The UI shows dates in the browser’s local timezone; backend timestamps are UTC.
8. Try the paid flow below with a newly created paid session. Existing active bookings lock the time, duration and price. Capacity cannot drop below occupied seats.

Sessions with booking history can be unpublished but cannot be deleted. Unpublishing hides a session from the catalog and stops new bookings; it does not cancel existing bookings. Cancellation and customer-requested refunds are outside this assignment. A late paid event with no remaining seat is automatically refunded in test mode.

## Stripe test payments · bonus

1. Create/use a Stripe account in **test mode**. Add `STRIPE_SECRET_KEY=sk_test_...` to `.env`. Live keys are deliberately rejected.
2. Install the Stripe CLI, authenticate it and forward events:

```bash
stripe login
stripe listen --events checkout.session.completed,checkout.session.expired \
  --forward-to http://localhost:8080/api/payments/webhook/
```

3. Copy the printed `whsec_...` value into `STRIPE_WEBHOOK_SECRET`. Recreate backend with the command above; leave the CLI running.
4. As a creator, publish a new session with price **15.00** (USD). Prices are stored as integer cents; the minimum paid price is $0.50, which is Stripe's own minimum.
5. As a different user, click Book now. Complete hosted Checkout with Stripe test card **4242 4242 4242 4242**, a future expiry and any valid CVC. Do not use real card details.
6. Check the webhook delivery/CLI output. The dashboard polls for up to one minute. Only a verified `checkout.session.completed` event with `payment_status=paid`, matching checkout ID, amount and currency confirms the booking. The return URL alone never confirms it.
7. Close Checkout to test abandonment. A pending reservation holds a seat for 31 minutes; Stripe Checkout expires after 30 minutes, leaving a delivery grace period. Book again during the hold to resume the same Checkout. Holds expire logically without a scheduler; `cleanup` persists expired statuses.

Amounts are calculated from the session on the server, captured on the booking and denominated in **USD**. Fees, payouts, tax, discounts, creator connected accounts and live payments are not implemented. This is a test integration, not a production billing system.

## MinIO uploads · bonus

MinIO starts automatically. No extra cloud account is needed. The image comes from Chainguard's registry because the `minio/minio` images could no longer be pulled from Docker Hub or Quay when this was tested; it is pinned by digest. Uploads go through authenticated Django endpoints; the browser never receives S3 credentials. The backend validates actual image content, caps uploads at 5 MB and 20 megapixels, resizes to 1600×1600 and re-encodes JPEG to remove metadata. Private objects use account-specific UUID paths; profiles and sessions can reference only their owner’s paths. Views return one-hour presigned URLs.

The proxy forwards `/ahoum-images/` without rewriting the path and preserves Host for S3 signatures. `S3_PUBLIC_ENDPOINT` is the origin, **without a path prefix**. Keep `S3_BUCKET=ahoum-images` locally; if you rename the bucket, also change the Nginx location. For real S3, change the storage endpoint/configuration and CSP image policy as described in SECURITY.md. Object URLs are temporary bearer links: anyone holding one can view the image until expiry. Images are intended for public catalog/profile display.

## Rate limiting · bonus

Nginx applies per-IP limits: authentication 10 requests/minute (burst 15) and general API 10 requests/second (burst 30). The public `/api/auth/config/` read happens on every page load, so it uses the general limit. Django adds atomic Redis fixed-window limits per account/IP: auth 20/minute, bookings 20/minute, uploads 10/minute, session/profile writes 60/minute. All workers share Redis; no trusted client-supplied forwarding chain is used. Nginx overwrites `X-Real-IP`. Responses return HTTP 429; DRF also includes Retry-After. Limits are abuse protection for this assignment, not DDoS protection. Local tests use an in-memory cache.

## Commands and checks

```bash
# Full backend suite against Compose PostgreSQL, including the concurrent last-seat test:
docker compose exec -e TESTING=true backend pytest -q
# Migrations and Django configuration:
docker compose exec backend python manage.py check
docker compose exec backend python manage.py makemigrations --check --dry-run
# End-to-end check of the running stack through the proxy (Node 22+, no dependencies):
node scripts/e2e.mjs
# Housekeeping: schedule this daily in a deployed environment.
docker compose exec backend python manage.py cleanup
# Frontend checks locally (Node 22+):
cd frontend
npm ci
npm test
npm run build
```

To test without Docker:

```bash
python -m venv .venv
# Activate .venv using your OS-specific activation script.
pip install -r backend/requirements.txt
cd backend
# Linux/macOS. PowerShell: $env:TESTING='true'; pytest -q
TESTING=true pytest -q
```

`TESTING=true` with no `POSTGRES_HOST` uses SQLite solely for isolated tests. PostgreSQL is the application database. SQLite cannot verify row-lock concurrency and that test is skipped there. Local rendering can use `TESTING=true python manage.py migrate`, `TESTING=true python manage.py seed_demo`, `TESTING=true python manage.py runserver`, then `npm run dev` in frontend; Vite proxies /api to localhost:8000. OAuth is simplest through the Compose origin on port 8080. Never deploy with TESTING=true.

## Structure

```text
backend/config/              Settings, routing, WSGI
backend/market/               Models, serializers, API views, auth, storage, services
backend/market/migrations/    Committed initial database schema
backend/market/management/    Bucket initialization, seeds, housekeeping
backend/tests/                Functional, security, provider and concurrency tests
frontend/src/                 React pages, responsive styles, API client, tests
scripts/e2e.mjs               End-to-end check of the running stack, phases 1-8
nginx/                        Same-origin reverse proxy + request limits
compose.yaml                  Six services, volumes, dependencies and health checks
SECURITY.md                   Controls, threat model, limitations, deployment steps
docs/PHASES.md                Phase-by-phase implementation and learning guide
docs/API.md                   Endpoint reference and request examples
docs/ARCHITECTURE.md          Architecture, data model and design decisions
docs/REQUIREMENTS.md          Assignment requirements mapped to implementation
docs/TEST_REPORT.md           What was actually verified and what remains external
```

## Submission

Create your GitHub repository, commit the extracted source (excluding .env), and push it. No repository was created or published by this package. Include your repository URL, deployment URL if requested, README demo steps, and a short demo video/screenshots. Before submission, complete the provider and Docker acceptance checks in docs/PHASES.md. Review and understand the code so you can explain it.

See docs/TROUBLESHOOTING.md for common setup errors. This project is a completed assignment implementation with documented verification limits, not a claim of production certification.
