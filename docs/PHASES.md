# Phase-by-phase work guide

The code for every phase is already included. Follow these phases to understand it, configure your accounts and verify the final submission. Suggested commit messages are for your own implementation history; the archive does not fabricate Git commits.

## Phase 1 · Workspace and infrastructure

**Goal:** understand the containers and start the catalog.

Read compose.yaml, .env.example, nginx/default.conf and the two Dockerfiles. Install Docker Desktop, extract the project, copy .env.example to .env, and run `docker compose up --build`. Open http://localhost:8080. Watch `docker compose ps` and `docker compose logs backend`. Explain why only the reverse proxy publishes a port and why the frontend has a separate Nginx container.

**Acceptance:** all six services are running; backend is healthy; /api/health/ returns 200; catalog shows four samples; refreshing a client route loads the SPA. No GitHub/Stripe keys are needed yet.

**Suggested commit:** `chore: bootstrap React Django PostgreSQL and Compose`

## Phase 2 · Database and public catalog

Read backend/market/models.py, migrations/0001_initial.py, serializers.py and SessionViewSet. Trace User → Session → Booking relationships. Open the catalog, filter a category, search a title, open session details and resize the browser to mobile width. Run `docker compose exec backend python manage.py makemigrations --check --dry-run`.

**Acceptance:** catalog returns only published future sessions; detail displays time, category, creator, price and available seats; searching empty results shows helpful text; database state survives compose down/up.

**Suggested commit:** `feat: add session schema catalog and detail pages`

## Phase 3 · OAuth, JWT and profile

Create the GitHub OAuth App using the README instructions. Add its client ID and secret; recreate backend. Read GithubStart, GithubCallback, auth.py and frontend/src/api.js. Sign in, update display name, upload a profile image after Phase 7, and sign out. Inspect the browser’s cookie storage: tokens should be HttpOnly. Observe that the network returns no JWT in JavaScript-readable login responses.

**Acceptance:** invalid/missing state is rejected; successful login reaches My space; profile is private; general profile PATCH cannot change role; sign-out revokes refresh. Test an expired access token through the backend test suite and confirm automatic refresh behavior.

**Suggested commit:** `feat: implement GitHub OAuth JWT cookies and profile`

## Phase 4 · Creator studio and permissions

Sign in as account A, opt in to creator status, and create a future free session. Publish/unpublish it, change its description, then create a throwaway session and delete it. Use another GitHub account to check that session ownership cannot be bypassed by changing the URL/UUID. Read require_creator, the ownership queryset, serializer allowlists and CreatorBookings.

**Acceptance:** users cannot create sessions until opting in; creators can manage only their own sessions; drafts stay out of the public catalog; validation rejects negative price, zero capacity and past start time.

**Suggested commit:** `feat: add owner-scoped creator session management`

## Phase 5 · Free booking and dashboards

Use account B to book account A’s free session. Click Book now again: there should still be one active booking. Book all seats from different users; another booking must fail. Compare account B’s My space with account A’s creator booking overview. Review transaction.atomic, select_for_update and the active-booking unique constraint.

Run `docker compose exec -e TESTING=true backend pytest -q`. This runs against Compose PostgreSQL and includes two concurrent attempts for the last available seat. The SQLite-only local suite skips that test deliberately.

**Acceptance:** no overbooking; no self-booking; no duplicate active booking; private booking visibility; time/price locked while seats are reserved; capacity cannot drop below occupied seats; sessions with history cannot be deleted.

**Suggested commit:** `feat: add atomic booking and role-specific dashboards`

## Phase 6 · Stripe test Checkout bonus

Configure the Stripe test key and CLI webhook as shown in README. Publish a new paid session, then book it using a different account. Complete Stripe-hosted test Checkout. Inspect a pending booking before payment and confirmed booking after the signed webhook. Retry the event delivery to verify deduplication. Try an abandoned Checkout and wait for expiry. Review services.py, StripeWebhook and the payment tests.

**Acceptance:** client cannot set price; return URL never confirms by itself; bad signatures rejected; unpaid/mismatched events cannot confirm; duplicate paid event has one effect; expired holds release inventory; late paid event with no seat requests a test refund.

**Suggested commit:** `feat: integrate Stripe test Checkout and signed webhooks`

## Phase 7 · Private MinIO uploads bonus

Upload a JPEG, PNG or WebP image through profile and session forms. Inspect that stored names are UUIDs rather than original filenames. Verify the returned presigned URL displays through Nginx. Try a text file renamed to .jpg, an oversized image and an image key from another user. Review storage.py, Upload, init_storage.py and the proxy bucket location.

**Acceptance:** valid uploads display; credentials never appear in frontend; invalid content fails; image references are owner-scoped; objects are not anonymously listed/read without a signature; proxy path and Host preservation allow signature validation.

**Suggested commit:** `feat: add validated private MinIO image uploads`

## Phase 8 · Rate limits, security, verification and delivery

Review SECURITY.md, throttle.py and proxy limits. Run tests and frontend build. Confirm the 429 test passes. Complete keyboard navigation and a 390px mobile check, including create/edit forms and dashboard. Run Django deployment checks in your actual HTTPS environment if deploying publicly. Read the limitations in SECURITY.md and TEST_REPORT.md before describing the project.

```bash
docker compose exec -e TESTING=true backend pytest -q
docker compose exec backend python manage.py check
cd frontend
npm ci
npm test
npm run build
```

Create a GitHub repository; commit source, migrations, requirements.txt, package-lock.json, Compose, .env.example, README, docs and tests. Do not commit .env, virtualenvs, node_modules, database files or real credentials. If deploying, configure DNS/TLS and provider callbacks first, then run the full demo on the deployed URL. Deployment itself needs your account/target.

**Acceptance:** requirements checklist completed, real provider checks recorded, repository link ready, setup works from a clean clone, demo video shows both accounts and all bonuses.

**Suggested commit:** `test: document security and verify complete marketplace`

## Suggested 3–5 minute demonstration

- 30 seconds: catalog, responsive layout, filtering and detail.
- 45 seconds: GitHub login, profile, creator opt-in.
- 60 seconds: publish a session with an image, then book as the second account.
- 45 seconds: user/creator dashboards and owner-only editing.
- 60 seconds: Stripe test Checkout, webhook confirmation, security and Docker structure.

Mark configuration/integration checks honestly. A mock test passing does not mean a real provider account is configured.
