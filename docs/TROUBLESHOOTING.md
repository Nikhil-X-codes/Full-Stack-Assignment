# Troubleshooting

| Symptom | Check and resolution |
|---|---|
| Login disabled | Add both GitHub client ID and secret to .env, then recreate backend. No frontend secret is needed. |
| OAuth redirect mismatch | Use the exact callback in README, including port 8080 and trailing slash; choose an OAuth App. |
| Invalid OAuth state | Begin sign-in again from the same browser. State is one-use and expires after ten minutes. Avoid localhost/127.0.0.1 mixing. |
| Login redirects but cookies disappear | Use localhost:8080 consistently. Set COOKIE_SECURE=false only for local HTTP; true requires HTTPS. |
| CSRF 403 | Reload through the same origin so /auth/config/ sets the cookie. Do not disable CSRF. Use the CSRF cookie value in X-CSRFToken for manual API requests. |
| 429 while testing login | Wait one minute; the edge has a 15-request auth burst. Avoid aggressive auth polling. |
| Paid session says unavailable | Set both Razorpay values; the key ID must start with `rzp_test_`. Recreate backend after env changes. |
| Paid booking remains pending | Click Complete payment in My space, then Book now. A payment that already succeeded is found and confirmed. |
| Payment window does not open | Allow checkout.razorpay.com in ad blockers, and confirm the key ID and secret belong together. |
| Upload 413 or 400 | Use a genuine JPEG/PNG/WebP ≤5 MB and ≤20 megapixels. SVG and arbitrary files are intentionally unsupported. |
| Uploaded image 403 | S3_PUBLIC_ENDPOINT must match browser origin exactly and have no /storage suffix. Keep bucket ahoum-images or update proxy location. Preserve Host and request path. |
| MinIO startup error | Inspect backend/minio logs. Check MINIO_ROOT_PASSWORD length and persisted bucket credentials. init_storage retries startup for up to about 30 seconds. |
| Database password changed but volume already exists | Existing PostgreSQL credentials are not reset by changing .env. Update credentials deliberately or back up/reset your disposable local volume. |
| Sample sessions disappeared over time | Sample dates are only seeded once. Create new sessions as a real creator. Do not assume seed data refreshes dates. |
| Cannot edit booked price/time | Active bookings intentionally freeze starts_at, duration and price. Create a new session instead. |
| Cannot delete a session | Booking history is protected; unpublish instead. |
| Tests skip last-seat concurrency | SQLite cannot test select_for_update. Run the backend suite inside Compose against PostgreSQL or in GitHub Actions. |
| Port 8080 occupied | Stop the other service, or change proxy host port, APP_ORIGIN, S3_PUBLIC_ENDPOINT and OAuth callback together. |

For a public deployment use HTTPS and follow SECURITY.md. Neither deployment credentials nor provider secrets belong in an issue report or screenshot.
