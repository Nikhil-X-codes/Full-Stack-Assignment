# Build phases

The project is divided into eight phases. Each one lists what it delivers, where the code is and how to check it. Setup steps are in the [README](../README.md).

| Phase | Delivers | Main code |
|---|---|---|
| 1. Infrastructure | Six services started with one command | `compose.yaml`, Dockerfiles, `nginx/default.conf` |
| 2. Catalog | Database schema, public catalog, search, session detail | `backend/market/models.py`, `serializers.py`, `views.py` |
| 3. Authentication and profile | GitHub OAuth, JWT cookies, refresh, logout, profile | `backend/market/auth.py`, `views.py`, `frontend/src/api.js` |
| 4. Creator studio | Creator role and session management | `backend/market/views.py`, `frontend/src/main.jsx` |
| 5. Booking and dashboards | Safe booking, user and creator dashboards | `backend/market/services.py` |
| 6. Payments (bonus) | Razorpay test payments | `backend/market/payments.py`, `services.py`, `frontend/src/razorpay.js` |
| 7. Image uploads (bonus) | Private MinIO storage with signed links | `backend/market/storage.py`, `views.py` |
| 8. Security and testing | Rate limits, tests, CI, documentation | `backend/market/throttle.py`, `backend/tests/`, `scripts/e2e.mjs` |

## Acceptance checks

**1. Infrastructure**
- `docker compose up --build` starts all six services, and `/api/health/` returns 200.
- Refreshing a page such as `/dashboard` loads the app.
- Data survives `docker compose down` followed by `docker compose up`.

**2. Catalog**
- Only published, future sessions are listed.
- Search and category filters work, and an empty result explains itself.
- The detail page shows time, creator, price and remaining places.

**3. Authentication and profile**
- Sign-in ends at My space; a missing or reused OAuth state is rejected.
- Tokens are not readable by page scripts, and an expired access token is refreshed without signing in again.
- Users can change their name and avatar but not their role.

**4. Creator studio**
- A user cannot publish before becoming a creator.
- A creator cannot see, edit or delete another creator's sessions through the management API.
- Drafts stay out of the catalog. Negative prices, zero capacity and past start times are rejected.

**5. Booking and dashboards**
- Two people booking the last place at the same moment produce one booking.
- Booking twice returns the same booking, and creators cannot book their own sessions.
- Time and price are locked once a session is booked.

**6. Payments**
- The browser cannot set the price.
- A forged, unpaid or mismatched payment never confirms a booking, and repeated confirmations have one effect.
- Unpaid places are released after 30 minutes. Late payments are refunded if the place is gone.

**7. Image uploads**
- Valid JPEG, PNG and WebP files are accepted; renamed or oversized files are rejected.
- Images cannot be opened without a signed link, and users cannot attach another account's image.

**8. Security and testing**
- Requests over a rate limit receive HTTP 429.
- The backend, frontend and end-to-end checks pass.

`node scripts/e2e.mjs` runs most of these against the running stack. [TEST_REPORT.md](TEST_REPORT.md) records the results.
