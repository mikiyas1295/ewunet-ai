# Ewunet AI
AI-assisted authenticity checks: deepfake (image/video), fake-type (images judged fake), receipt tampering indicators.
Status: Phase 2e backend + **Phase 3 frontend written; Phase 5 review in docs/SECURITY.md; Phase 4 checklist in docs/INTEGRATION.md (nothing run yet)**. See `docs/ARCHITECTURE.md`.

## Run the backend tests (no Docker, no model files needed)
    cd backend && python -m venv .venv && . .venv/bin/activate && pip install -r requirements.txt && python -m pytest -q

## Model files (not in git)
Put Model 1 bundle in `model_artifacts/deepfake/`, Model 2 files (`tamper_docs_best.pt`, `tamper_docs_thresholds.json`) in `model_artifacts/receipt/`,
then set `"enabled": true` in `model_artifacts/registry.json`. Install `torch timm segmentation-models-pytorch` (CPU build) in the worker environment.

## Run the frontend (needs the API on :8000)
    cd frontend && npm install && npm run dev      # http://localhost:3000
`/api/v1/*` is proxied to `EWUNET_API_URL` (default http://localhost:8000), so the session cookie stays same-origin.
Backend must allow `http://localhost:3000` in `EWUNET_ALLOWED_ORIGINS`.
Amharic strings are machine drafts: have a native speaker review them. Privacy, Terms and Contact pages are placeholders for the operator to finish.

## Deploy
See `docs/DEPLOYMENT.md` (Docker Compose, written but untested) and `.env.example`.
