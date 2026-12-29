# Architecture and decisions

```mermaid
flowchart TD
    B["Browser · React SPA"] --> P["Nginx reverse proxy · :8080"]
    P -->|"HTML and assets"| F["Frontend Nginx container"]
    P -->|"/api/"| A["Django + DRF + Gunicorn"]
    P -->|"Signed /ahoum-images/ reads"| M["Private MinIO"]
    A --> D["PostgreSQL · users, sessions, bookings"]
    A --> R["Redis · shared request counters"]
    A -->|"Validated image upload"| M
    A --> G["GitHub OAuth"]
    A -->|"Orders, payments, refunds"| S["Razorpay test mode"]
    B -->|"Payment window"| S
    S -.->|"Optional signed webhook"| P
```

## Data model

| Model | Relationships and important fields |
|---|---|
| User | Django AbstractUser; stable unique github_id; display_name; avatar_key; role |
| Session | UUID PK; creator FK; title/description/category; UTC starts_at; duration; capacity; price_paise; published; image_key |
| Booking | UUID PK; user/session FK; status; amount snapshot; hold_until; order_id; payment_id |
| PaymentEvent | Unique Razorpay event ID; processed timestamp |

Users and sessions referenced by bookings use PROTECT deletion. An active user/session booking is unique at the database level. Session and booking UUIDs are identifiers, never authorization controls.

## Core choices

- **Same origin:** browser calls /api on the reverse proxy, avoiding broad CORS configuration. React is entirely client-rendered.
- **JWT cookies:** HttpOnly cookies reduce JavaScript token exposure. CSRF checks are required because browsers send these cookies automatically.
- **Open creator opt-in:** explicit user action grants publishing; creator queries still enforce ownership.
- **Server-owned booking amount:** the client supplies only the session ID. Prices are integers, avoiding floating-point money calculations.
- **Capacity lock:** each reservation locks its Session row inside a PostgreSQL transaction, expires old holds, checks capacity and inserts the booking. Edits and webhook confirmation take the same session lock.
- **Hold accounting:** only confirmed or unexpired pending bookings occupy seats. Expired pending statuses are represented as expired even before housekeeping persists them.
- **Payments:** Razorpay Checkout in test mode, in INR. The browser result is confirmed only after a server-side signature check and a fresh read of the payment. An optional webhook uses the same settlement code, so whichever arrives first wins and the other has no effect. Late payments check capacity and are refunded if necessary.
- **Storage:** actual image bytes validated/re-encoded; object credentials remain in backend; URLs are short-lived signatures with matching proxy path/Host.
- **Rate limits:** atomic Redis counter per time window shared across workers, plus Nginx limits before Django work.
- **Seed data:** inactive placeholder creator with unusable password, no authentication shortcut. Real users sign in through GitHub.

## Booking states

```mermaid
stateDiagram-v2
    [*] --> confirmed: Free reservation
    [*] --> pending: Paid reservation
    pending --> confirmed: Verified paid event with capacity
    pending --> expired: Hold expiry
    expired --> confirmed: Late paid event with capacity
    expired --> cancelled: Late paid event without capacity, refunded
    pending --> cancelled: Late paid event without capacity, refunded
```

Past/upcoming is a time-based dashboard grouping, not a booking status. A confirmed booking remains confirmed after the session date. Account bookings remain accessible even if a creator unpublishes a session.

## Operational scope

The Compose topology targets local evaluation. Production requires HTTPS, real secrets, backups, stronger isolation and provider/DB reconciliation. See SECURITY.md. A hosted deployment and repository publication are account-specific steps, not performed by generating this archive.
