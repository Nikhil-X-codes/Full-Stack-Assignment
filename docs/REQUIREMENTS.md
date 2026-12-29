# Assignment coverage

Source: user-provided FullStack Assignment.pdf, Ahoum SpiritualTech Full-Stack Developer Intern Assignment.

| Requirement | Implementation | Verification |
|---|---|---|
| React/Next client-only frontend | React + Vite + React Router | Build and browser walkthrough passed |
| Django + DRF | backend/config, market | Django checks + API tests |
| PostgreSQL | Compose db + Django settings | Full suite passed on Compose PostgreSQL, including concurrency |
| Separate frontend/backend/db/proxy | compose.yaml + Dockerfiles + nginx | All services started and healthy |
| One-command startup | docker compose up --build | Started from defaults with no credentials |
| OAuth + backend JWT | GitHub code flow + SimpleJWT | JWT cookies, CSRF and refresh checked end to end; GitHub mocked, live account check pending |
| User and creator roles | Explicit opt-in + creator/owner checks | Role/ownership tests |
| Profile name/avatar | Profile API + dashboard + MinIO | Profile authorization/upload tests |
| Public catalog and detail | Catalog filtering + detail route | API tests and browser walkthrough passed |
| Book sessions | Transactional capacity and active-booking uniqueness | Booking and expiry tests; PostgreSQL concurrency test |
| Active/past bookings | Server-side period filter + dashboard | Period test, end-to-end and browser checks passed |
| Creator session CRUD | Creator studio + owner-scoped backend | CRUD/ownership tests |
| Creator booking overview | Paginated owner-only attendee list | Cross-account visibility tests |
| Responsive/error UX | Responsive CSS, forms, loading/empty/error views | Browser walkthrough passed at desktop and 390 px widths |
| Stripe/Razorpay bonus | Razorpay test Checkout + server verification + optional webhook | Mocked API tests; webhook checked end to end; a real test payment needs your test keys |
| MinIO/S3 bonus | Private MinIO, validated upload, signed GET | Upload, signed read and access denial checked against running MinIO |
| Rate limiting bonus | Nginx + atomic shared Redis windows | Per-user and proxy limits checked on the running stack |
| README/.env.example | Root setup and provider instructions | Included |
| Security/phase guide | SECURITY.md, docs/PHASES.md | Included |
| GitHub repository deliverable | Source and CI workflow ready to push | User must create/push repository; no fabricated URL |

This table maps implementation, not awarded marks. GitHub sign-in and a Razorpay test payment must still be tested with your accounts before you describe the project as fully integration-tested. See TEST_REPORT.md.
