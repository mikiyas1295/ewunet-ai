# Ewunet AI

A web-based platform for detecting deepfake face images and videos, with experimental payment-receipt tamper detection.

Final-year project, Department of Data Science, Debre Berhan University.

## Features
- Real or fake check for face images, and for videos using sampled frames
- Suggested manipulation type for images judged fake
- Experimental tamper indicators for payment-receipt images
- History, PDF reports, share links and an admin dashboard

## Status
Demonstrated locally with Docker Compose. Not deployed for public use.

Results are indicators, not proof of authenticity, identity or payment.
The receipt component is an academic experiment. Authorisation and approval for it have not yet been obtained.

## Model files (not in git)
Put the deepfake model bundle in `model_artifacts/deepfake/` and the receipt files
(`tamper_docs_best.pt`, `tamper_docs_thresholds.json`) in `model_artifacts/receipt/`,
then set `"enabled": true` in `model_artifacts/registry.json`.

## Run with Docker
Copy `.env.example` to `.env` and fill in the values. For local use:

    PUBLIC_URL=http://localhost
    COOKIE_SECURE=false

Then run:

    docker compose up -d --build

Open http://localhost

## Run the backend tests
    cd backend
    python -m venv .venv
    . .venv/bin/activate      # Windows: .venv\Scripts\activate
    pip install -r requirements.txt
    python -m pytest -q

## Notes
- Amharic text is a machine draft and needs review by a native speaker.
- Privacy, Terms and Contact pages are placeholders.

See `docs/` for architecture, security and deployment details.
