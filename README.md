# Ahoum Sessions Marketplace

A web application where people sign in with GitHub, browse wellness sessions and book them, and where creators publish and manage their own sessions. Built for the Ahoum SpiritualTech Full-Stack Developer Intern assignment.

| | |
|---|---|
| **Frontend** | React 19, Vite, React Router (client-side only) |
| **Backend** | Django 5.2, Django REST Framework |
| **Database** | PostgreSQL 17 |
| **Authentication** | GitHub OAuth, with JWTs issued by the backend |
| **Infrastructure** | Docker Compose: frontend, backend, database, Nginx reverse proxy, Redis, MinIO |
| **Bonus features** | Razorpay payments (test mode), MinIO image uploads, rate limiting |

![Session catalog](docs/screenshots/catalog.png)

## Contents

- [Quick start](#quick-start)
- [Environment variables](#environment-variables)
- [GitHub OAuth setup](#github-oauth-setup)
- [Razorpay setup (optional)](#razorpay-setup-optional)
- [Demo flow](#demo-flow)
- [Features](#features)
- [Architecture](#architecture)
- [Tests](#tests)
- [Project structure](#project-structure)
- [Limitations](#limitations)
- [More documentation](#more-documentation)

## Quick start

You need Git and Docker with Compose v2 (Docker Desktop on Windows or macOS), and port 8080 free.

```bash
git clone https://github.com/Nikhil-X-codes/ahoum-sessions-marketplace.git
cd ahoum-sessions-marketplace
cp .env.example .env          # PowerShell: Copy-Item .env.example .env
docker compose up --build
```

Open **http://localhost:8080**.

The first start builds the images, applies the database migrations, creates the private image bucket and adds four sample sessions. The catalog works straight away. Sign-in needs [GitHub credentials](#github-oauth-setup), and paid bookings need [Razorpay test keys](#razorpay-setup-optional).

Useful commands:

```bash
docker compose ps                  # service status
docker compose logs -f backend     # backend logs
docker compose down                # stop, keeping all data
docker compose down -v             # stop and DELETE all data
```

After changing `.env`, recreate the backend:

```bash
docker compose up -d --force-recreate backend
```

## Environment variables

[.env.example](.env.example) lists every variable with working local defaults. Only the credentials below need to be filled in.

| Variable | Needed for | Description |
|---|---|---|
| `GITHUB_CLIENT_ID` | Sign-in | From your GitHub OAuth App |
| `GITHUB_CLIENT_SECRET` | Sign-in | From your GitHub OAuth App |
| `RAZORPAY_KEY_ID` | Paid bookings | Must start with `rzp_test_`; live keys are rejected |
| `RAZORPAY_KEY_SECRET` | Paid bookings | Shown once when the key is generated |
| `RAZORPAY_WEBHOOK_SECRET` | Deployed sites only | Leave empty locally |

These already have local defaults. Change them before deploying anywhere public:

| Variable | Description |
|---|---|
| `APP_ORIGIN` | Public address of the site |
| `GITHUB_REDIRECT_URI` | Must match the callback URL in the GitHub OAuth App exactly |
| `DJANGO_SECRET_KEY` | Signs JWTs and sessions; use a long random value |
| `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS` | Django debug mode and accepted host names |
| `COOKIE_SECURE` | Set to `true` when the site uses HTTPS |
| `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD` | Database name and credentials |
| `MINIO_ROOT_USER`, `MINIO_ROOT_PASSWORD` | Image storage credentials |
| `S3_BUCKET`, `S3_PUBLIC_ENDPOINT` | Image bucket name and the public address used in signed image links |
| `SEED_DEMO` | Set to `false` to start with an empty catalog |

`.env` is ignored by Git. Never commit real credentials.

## GitHub OAuth setup

1. Open [GitHub → Settings → Developer settings → OAuth Apps](https://github.com/settings/developers) and choose **New OAuth App** (not a GitHub App).
2. Fill in:

   | Field | Value |
   |---|---|
   | Homepage URL | `http://localhost:8080` |
   | Authorization callback / redirect URL | `http://localhost:8080/api/auth/github/callback/` (keep the final slash) |

3. Register the app, then click **Generate a new client secret**.
4. Put the client ID and secret in `.env`, and recreate the backend.

## Razorpay setup (optional)

Free sessions work without this.

1. Sign up at [dashboard.razorpay.com](https://dashboard.razorpay.com/signup) and switch to **Test mode**.
2. Go to **Account & Settings → API keys → Generate Key**.
3. Put the key ID and secret in `.env`, and recreate the backend.

No tunnel or webhook is needed locally, because the backend confirms each payment directly with Razorpay.

To pay in test mode, use one of Razorpay's [test methods](https://razorpay.com/docs/payments/payments/test-card-details/):

| Method | Details |
|---|---|
| Visa card | `4100 2800 0000 1007`, any CVV, any future expiry; enter any 4 to 10 digit OTP |
| UPI | `success@razorpay` |

## Demo flow

You need two GitHub accounts, because creators cannot book their own sessions. Use a private window for the second one.

**Log in and create a session (account A)**

1. Click **Sign in** and approve access on GitHub. You arrive at **My space**.
2. Update your display name or upload a profile image.
3. Click **Become a creator**, then open **Creator studio → New session**.
4. Enter a title, description, category, future start time, duration and capacity. Set the price to `0` for a free session, and add a cover image if you like.
5. Save it. The session appears in the public catalog.

**Book the session (account B)**

6. Sign in, open the session from the catalog and click **Book now**.
7. The booking appears as **Confirmed** under **My space → Upcoming**.

**Check the creator's view (account A)**

8. Open **Creator studio**. The attendee is listed under **Booking overview**.
9. Edit or unpublish the session. Its time and price are now locked because someone has booked it.

**Pay for a session (optional)**

10. Create a session priced at ₹499, or use the sample session **The Breath Reset**. Book it as another user and pay with a test method.

With a single account you can still sign in, book the sample sessions and create your own.

| Creator studio | User dashboard |
|---|---|
| ![Creator studio](docs/screenshots/creator-studio.png) | ![User dashboard](docs/screenshots/user-dashboard.png) |

More screenshots: [session editor](docs/screenshots/session-editor.png), [mobile dashboard](docs/screenshots/mobile-dashboard.png).

## Features

**Authentication and roles**

- GitHub OAuth with a one-time state value that expires after ten minutes.
- The backend issues a 15-minute access JWT and a 7-day rotating refresh JWT. Both are in HttpOnly cookies, so page scripts cannot read them, and the frontend refreshes access automatically.
- Everyone starts as a **User**. Choosing **Become a creator** adds the **Creator** role. The role cannot be changed through the profile API.
- Every creator action is checked on the server, and creators can only see and change their own sessions and bookings.

**Sessions and bookings**

- Public catalog with search, category filters and pagination, plus a detail page with **Book now**.
- Creators can create, edit, publish, unpublish and delete sessions. A session with bookings can be unpublished but not deleted.
- Bookings lock the session row in PostgreSQL, so two people cannot take the last place. A user cannot hold two active bookings for one session.
- Upcoming and past bookings are listed separately.

**Bonus: payments**

- Razorpay Checkout in test mode, priced in INR.
- The amount always comes from the server. A booking is confirmed only after the backend checks Razorpay's signature and reads the payment back from Razorpay.
- A place is held for 30 minutes while the user pays. A payment that arrives after the place is gone is refunded.

**Bonus: image uploads**

- Profile and cover images are stored in a private MinIO bucket and shown through signed links that expire after an hour.
- Files are checked by content, limited to 5 MB, resized, and re-encoded to remove metadata.

**Bonus: rate limiting**

| Where | Limit |
|---|---|
| Nginx, sign-in endpoints | 10 per minute per IP, burst of 15 |
| Nginx, all other API calls | 10 per second per IP, burst of 30 |
| Django, sign-in | 20 per minute per IP |
| Django, bookings | 20 per minute per user |
| Django, uploads | 10 per minute per user |
| Django, profile and session requests | 60 per minute per user or IP |

Requests over a limit receive HTTP 429.

## Architecture

```mermaid
flowchart LR
    B[Browser] --> P["Nginx proxy :8080"]
    P --> F["Frontend<br/>React build"]
    P -->|/api| A["Backend<br/>Django + DRF"]
    P -->|signed image links| M["MinIO"]
    A --> D[("PostgreSQL")]
    A --> R["Redis<br/>rate limits"]
    A --> M
    A --> G["GitHub OAuth"]
    A --> Z["Razorpay test mode"]
```

Only the proxy publishes a port. The browser talks to a single address, so no cross-origin setup is needed. The data model and design decisions are in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

Main API endpoints (full list in [docs/API.md](docs/API.md)):

| Method | Path | Access |
|---|---|---|
| GET | `/api/sessions/` | Public |
| POST | `/api/sessions/` | Creator |
| PATCH, DELETE | `/api/sessions/{id}/` | Session owner |
| POST | `/api/sessions/{id}/book/` | Signed in |
| POST | `/api/payments/verify/` | Buyer |
| GET | `/api/bookings/?period=active` | Signed in |
| GET | `/api/creator/bookings/` | Creator |
| GET, PATCH | `/api/profile/` | Signed in |

## Tests

```bash
# Backend, on PostgreSQL, with the stack running
docker compose exec -e TESTING=true backend pytest -q

# Whole stack through the proxy (Node 22+, nothing to install)
node scripts/e2e.mjs

# Frontend
cd frontend
npm ci
npm test
npm run build
```

The backend suite has 66 tests, covering permissions, simultaneous bookings, payments, uploads, token refresh and rate limits. [docs/TEST_REPORT.md](docs/TEST_REPORT.md) lists what has been checked and what has not. GitHub Actions is configured to run the same checks on every push.

## Project structure

```text
backend/
  config/              Django settings and routes
  market/              Models, API views, auth, bookings, payments, storage
  tests/               Backend tests
frontend/
  src/                 React pages, API client, payment window, styles
nginx/default.conf     Reverse proxy, rate limits, security headers
scripts/e2e.mjs        End-to-end check
docs/                  Architecture, API, test report and more
compose.yaml           All six services
.env.example           Every environment variable
```

## Limitations

- Payments work in test mode only.
- Users cannot cancel bookings or request refunds themselves.
- The Compose setup is for local evaluation. [SECURITY.md](SECURITY.md) lists what to change before a public deployment, starting with HTTPS and new secrets.

## More documentation

| Document | Contents |
|---|---|
| [Requirements](docs/REQUIREMENTS.md) | Each assignment requirement, where it is implemented and how it was checked |
| [Architecture](docs/ARCHITECTURE.md) | Data model, booking states and design decisions |
| [API reference](docs/API.md) | Endpoints, examples and error codes |
| [Build phases](docs/PHASES.md) | How the project is divided, with acceptance checks |
| [Test report](docs/TEST_REPORT.md) | Verification results and problems fixed |
| [Security](SECURITY.md) | Protections, deployment steps and known limits |
| [Troubleshooting](docs/TROUBLESHOOTING.md) | Common setup problems |
