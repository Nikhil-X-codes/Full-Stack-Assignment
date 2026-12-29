# API reference

Base: `/api`. JSON requests except image upload (multipart) and Razorpay webhook (raw signed body). Auth is backend JWT cookies; first GET `/auth/config/` obtains a `csrftoken` cookie, then supply its value in `X-CSRFToken` for cookie-authenticated POST/PATCH/DELETE and refresh/logout. No Bearer-token login endpoint is exposed. List responses: `{count,next,previous,results}`, page size 12; `?page=2` paginates.

| Method | Path | Access | Purpose |
|---|---|---|---|
| GET | /health/ | Public | Database connectivity |
| GET | /auth/config/ | Public | Feature flags and CSRF cookie |
| GET | /auth/github/start/ | Public | Begin OAuth, redirect to GitHub |
| GET | /auth/github/callback/ | OAuth state | Exchange code, issue JWT cookies, redirect |
| POST | /auth/refresh/ | Refresh cookie + CSRF | Rotate refresh/access cookies |
| POST | /auth/logout/ | CSRF | Revoke refresh, clear cookies |
| GET, PATCH | /profile/ | Signed in | Name and avatar; role read only |
| POST | /profile/become-creator/ | Signed in | Explicit open-marketplace creator opt-in |
| GET | /sessions/ | Public | Published future catalog |
| GET | /sessions/?search=calm&category=meditation | Public | Search/filter catalog |
| GET | /sessions/?mine=true | Creator | Own sessions, including drafts/past |
| POST | /sessions/ | Creator | Create session |
| GET | /sessions/{uuid}/ | Public | Published detail; drafts and unpublished sessions only for their owner or attendees |
| PATCH, DELETE | /sessions/{uuid}/ | Owning creator | Update/delete subject to booking rules |
| POST | /sessions/{uuid}/book/ | Signed in | Free confirmation, or a held place with Razorpay checkout details |
| GET | /bookings/?period=active | Signed in | Own future, confirmed or unexpired pending bookings |
| GET | /bookings/?period=past | Signed in | Own past, cancelled or expired bookings |
| GET | /bookings/ | Signed in | All own bookings |
| GET | /creator/bookings/ | Creator | Attendees/statuses for own sessions only |
| POST | /uploads/ | Signed in | File field `file`, image up to 5 MB |
| POST | /payments/verify/ | Buyer | Confirm a payment: `razorpay_order_id`, `razorpay_payment_id`, `razorpay_signature` |
| POST | /payments/webhook/ | Valid X-Razorpay-Signature | `payment.captured` and `order.paid`; CSRF exempt |

## Session creation

```json
{
  "title": "Evening Stillness",
  "description": "A gentle guided pause at the end of your day.",
  "category": "meditation",
  "starts_at": "2027-02-20T12:00:00Z",
  "duration_minutes": 45,
  "capacity": 12,
  "price_paise": 0,
  "image_key": "",
  "published": true
}
```

Always choose a start time at least five minutes into the future. Supported categories: meditation, yoga, breathwork, wellness. Duration: 5–480 minutes; capacity: 1–1000; price: 0 (free) or 100–10,000,000 paise (₹1 to ₹1,00,000). Ownership is assigned by the backend, never accepted from the client. `seats_left`, `image_url`, `creator_name` and IDs are read only.

## Booking response

```json
{
  "booking": {
    "id": "<uuid>",
    "session": {"title": "Evening Stillness", "...": "remaining session fields"},
    "status": "confirmed",
    "amount_paise": 0,
    "hold_until": null,
    "created_at": "<ISO timestamp>"
  },
  "checkout": null
}
```

For paid sessions, status is pending and `checkout` holds `key`, `order_id`, `amount`, `currency`, `name`, `description` and `expires_at` for Razorpay Checkout. Repeated requests for the same active booking reuse the order, and confirm it if it was already paid. No user-facing cancellation endpoint is implemented. Paid holds are released automatically after expiration.

## Common errors

| Status | Meaning |
|---|---|
| 400 | Validation error, unavailable/full session, invalid webhook signature |
| 401 | Missing/expired access or refresh; frontend attempts one refresh |
| 403 | Role, own-session booking, owner-prefix or CSRF failure |
| 404 | Unknown or inaccessible session |
| 413 | Proxy upload body too large |
| 429 | Rate limit; wait before retrying |
| 503 | Missing Razorpay test configuration or unavailable storage/payment provider |
| 500 | Unexpected failure; API exposes a generic message |

DRF returns `detail` or field-specific validation arrays. The API client renders errors as text, not HTML. On deployment configure your monitoring for non-2xx errors without recording cookie/token contents.
