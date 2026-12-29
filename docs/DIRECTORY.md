# Directories and file names

All paths are relative to the repository root.

| File | Purpose |
|---|---|
| `.env.example` | Environment variable template |
| `.gitattributes` | Keeps Linux line endings on Windows clones |
| `.github/workflows/ci.yml` | Continuous integration workflow |
| `.gitignore` | Repository exclusions |
| `README.md` | Start here: setup and demo instructions |
| `SECURITY.md` | Security controls, deployment hardening and limitations |
| `SHA256SUMS.txt` | File integrity manifest |
| `backend/.dockerignore` | Build, dependencies or infrastructure configuration |
| `backend/Dockerfile` | Build, dependencies or infrastructure configuration |
| `backend/config/__init__.py` | Django configuration |
| `backend/config/settings.py` | Django configuration |
| `backend/config/urls.py` | Django configuration |
| `backend/config/wsgi.py` | Django configuration |
| `backend/entrypoint.sh` | Build, dependencies or infrastructure configuration |
| `backend/manage.py` | Build, dependencies or infrastructure configuration |
| `backend/market/__init__.py` | Backend application source |
| `backend/market/auth.py` | Backend application source |
| `backend/market/errors.py` | Backend application source |
| `backend/market/management/__init__.py` | Management command / package |
| `backend/market/management/commands/__init__.py` | Management command / package |
| `backend/market/management/commands/cleanup.py` | Management command / package |
| `backend/market/management/commands/init_storage.py` | Management command / package |
| `backend/market/management/commands/seed_demo.py` | Management command / package |
| `backend/market/migrations/0001_initial.py` | Committed database migration |
| `backend/market/migrations/0002_razorpay_inr.py` | Committed database migration |
| `backend/market/migrations/__init__.py` | Committed database migration |
| `backend/market/models.py` | Backend application source |
| `backend/market/payments.py` | Razorpay client and signature checks |
| `backend/market/serializers.py` | Backend application source |
| `backend/market/services.py` | Backend application source |
| `backend/market/storage.py` | Backend application source |
| `backend/market/throttle.py` | Backend application source |
| `backend/market/views.py` | Backend application source |
| `backend/pytest.ini` | Build, dependencies or infrastructure configuration |
| `backend/requirements.txt` | Build, dependencies or infrastructure configuration |
| `backend/tests/conftest.py` | Backend test suite / fixtures |
| `backend/tests/test_market.py` | Backend test suite / fixtures |
| `backend/tests/test_payments.py` | Razorpay payment tests |
| `backend/tests/test_regressions.py` | Edge cases found while running the full stack |
| `compose.yaml` | Multi-container infrastructure |
| `docs/API.md` | Documentation / original assignment |
| `docs/ARCHITECTURE.md` | Documentation / original assignment |
| `docs/DIRECTORY.md` | Documentation / original assignment |
| `docs/FullStack-Assignment.pdf` | Documentation / original assignment |
| `docs/screenshots/` | Screenshots used in the README |
| `docs/PHASES.md` | Documentation / original assignment |
| `docs/REFERENCES.md` | Documentation / original assignment |
| `docs/REQUIREMENTS.md` | Documentation / original assignment |
| `docs/TEST_REPORT.md` | Documentation / original assignment |
| `docs/TROUBLESHOOTING.md` | Documentation / original assignment |
| `frontend/.dockerignore` | Build, dependencies or infrastructure configuration |
| `frontend/Dockerfile` | Build, dependencies or infrastructure configuration |
| `frontend/default.conf` | Build, dependencies or infrastructure configuration |
| `frontend/index.html` | Build, dependencies or infrastructure configuration |
| `frontend/package-lock.json` | Build, dependencies or infrastructure configuration |
| `frontend/package.json` | Build, dependencies or infrastructure configuration |
| `frontend/src/api.js` | Frontend application, styles or tests |
| `frontend/src/api.test.js` | Frontend application, styles or tests |
| `frontend/src/main.jsx` | Frontend application, styles or tests |
| `frontend/src/razorpay.js` | Opens Razorpay Checkout and confirms the result |
| `frontend/src/styles.css` | Frontend application, styles or tests |
| `frontend/src/test-setup.js` | Frontend application, styles or tests |
| `frontend/vite.config.js` | Build, dependencies or infrastructure configuration |
| `nginx/default.conf` | Build, dependencies or infrastructure configuration |
| `scripts/e2e.mjs` | End-to-end check of the running stack |
