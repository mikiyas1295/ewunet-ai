# Phase 4: integration checklist

Status: **static contract check done; nothing below has been executed.** The sandbox had no network, so
the backend tests, `npm install`, the type-check and the browser flows could not be run.

## Done (static)
- Every path in `frontend/lib/api.ts` matches a backend route (checked against `backend/app/api/*.py`).
- Email links match frontend pages: `/verify-email?token=`, `/reset-password?token=`, `/verify/{token}`.
- Mid-session 401 now sends the user to `/login`.

## Setup for the first real run
1. Backend: `cd backend && pip install -r requirements.txt && python -m pytest -q` (record the real result).
2. `.env`: `EWUNET_ALLOWED_ORIGINS=["http://localhost:3000"]`. Open the site as **localhost**, not 127.0.0.1 (the API rejects other Origins).
3. API: `uvicorn app.main:get_app --factory --port 8000`. Frontend: `cd frontend && npm install && npm run lint && npm run dev`.
4. Put the model files in `model_artifacts/` and set `enabled: true` in `registry.json`. Without them analyses fail with a model-unavailable error (expected).
5. Create an admin: `python -m scripts.create_admin you@domain.com`.

## Workflows to run by hand (mark each pass/fail with the date)
| # | Flow | Expected |
|---|------|----------|
| 1 | Register, copy the verification link printed in the API window (development mode only), verify, sign in | lands on dashboard, zero stats |
| 2 | Upload a face photo on Deepfake > Image | status moves queued > completed, label + score + limits shown |
| 3 | Upload a photo with no face | "Inconclusive", note that the model was not run |
| 4 | Upload a short MP4 on Deepfake > Video | progress "n of m frames", then chart + timestamps |
| 5 | Receipt: choose CBE, upload; repeat with Telebirr | provider shown in history, no "genuine" wording anywhere |
| 6 | History: filter by type/date/search, open details, download PDF | PDF opens, contains no uploaded image |
| 7 | Share link in a private window | verdict only; revoke, then link shows "invalid or expired" |
| 8 | Delete an analysis | gone from history, file gone from the upload folder, details URL gives not-found |
| 9 | Second user opens the first user's `/history/{id}` | not-found (no data leak) |
| 10 | Wrong password x6, then forgot/reset | lockout message, reset signs out other sessions |
| 11 | Upload a .txt renamed .jpg, an oversized file, a 5-minute video | each rejected with a clear message, nothing stored |
| 13 | Settings > Two-factor: turn on with an authenticator app, sign out, sign in with the code; use a recovery code once; turn off | each step works, a used recovery code is refused |
| 12 | Admin tabs; deactivate a test user | user's next request is 401; admin cannot see files or file names |

## Known risks to watch
- A 100 MB video through the Next.js proxy is untested; if it fails, route `/api/v1` through Nginx directly (Phase 6).
- Jobs run in one local thread, so a long video blocks later uploads until it finishes.
- Rate-limit counters are per process and reset on restart.
