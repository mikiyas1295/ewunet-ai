# Ewunet AI — Phase 1: Architecture, Models, Schema, API

Status: Phase 1 (planning). Weights were NOT supplied; everything about the models below
comes from the notebooks/code you sent. Items marked **OPEN** need your answer.

## 1. What the three models actually are (from your files)

| | Model 1 – Deepfake | Model 2 – Receipt tamper | Model 3 – Fake type |
|---|---|---|---|
| Source | `deepfake-detection-model-eda_11.ipynb` | `inference.py`, `tiling.py`, `tamper_docs_thresholds.json` | **nothing received yet** |
| Architecture | timm `vit_base_patch14_reg4_dinov2.lvd142m` + LoRA + LN/Linear head (E1: LoRA r=8 on qkv; E2: r=32 on qkv, proj, fc1, fc2) | `segmentation_models_pytorch` U-Net, `resnet50` encoder, 1 class | unknown |
| Framework | PyTorch + timm | PyTorch + smp + OpenCV | unknown |
| Input | 224x224 RGB; trained after `resize((224,224), BICUBIC)` and a JPEG q90 re-encode; 0-1 tensor (mean/std normalisation is inside the model) | full image, shrunk only if longest side > 1280 (INTER_AREA), sliding 512 tiles, stride 384, ImageNet mean/std | unknown |
| Output | one logit -> sigmoid = P(fake) (1 = fake) | per-pixel tamper map -> image score = mean of top-k pixels; verdicts `suspicious indicators detected` / `inconclusive` / `no strong indicators detected` | 3 classes: fully generated, face swap, partially generated (order **OPEN**) |
| Thresholds | bundle holds `threshold_balanced` and `threshold_95real` | image 0.3497, pixel 0.2, inconclusive band +-15% | unknown |
| Provider (CBE/Telebirr) detection | n/a | **No.** It is a generic tamper detector -> provider selector in UI | n/a |
| Video | via frames | n/a | **No** (images only, only on images judged fake) |

Developer-reported numbers (not re-measured by me; we will show them only as "reported by the model developer"):
- Model 1 (E1/E2 comparison in notebook): AUC 0.97-0.98 on known/unseen generators, ~0.88 on "wild" Reddit images; accuracy ~92% known, ~79-80% wild. Weak on some generators (qwenimage 48%, localsd15 58%, sd21 65% for E2).
- Model 2 (`thresholds.json`): on held-out real-receipt test (77 source receipts, 1804 images) recall 0.86, FPR 0.023; on the full test set AUC 0.87, recall 0.68, FPR 0.038.

### Consequences for the product (important)
1. **Model 1 was trained on human faces** (non-human images were filtered out of its data). It must not be sold as a general "is this image AI" detector. The UI will say "designed for photos of people". **OPEN:** do you want an OpenCV face-detection gate (no new model weights; warns "no face found") before running it? I recommend yes, especially for video frames.
2. **Model 1 is not calibrated.** The sigmoid is a score, not a probability. Labels come only from your two stored thresholds: `>= threshold_95real` Likely Manipulated; `< threshold_balanced` Likely Authentic; between = Suspicious. "Inconclusive" is used for unreadable/no-face/low-quality input. The notebook saved the **E1** bundle; E2 was selected. **OPEN:** which bundle will you send?
3. **Model 2 returns "indicators", not real/fake.** Wording will follow its own verdicts and show the heatmap/regions it already produces. Never "genuine receipt".
4. Model 2 thresholds file says `v6`; the training notebook describes a v7 warm start. **OPEN:** which version is current?
5. **Model 3** cannot be designed until I know class order, input size, and preprocessing. The adapter and registry slot exist, disabled until its files arrive.

## 2. Architecture decisions

```
Browser -> Nginx -> Next.js (frontend)
                 -> FastAPI (api)  -> PostgreSQL
                                   -> Redis (queue, rate limits)
                                   -> Celery worker(s) -> inference adapters (3 models)
                       Private upload volume (never web-served)
```
- **Python/FastAPI/SQLAlchemy/Alembic/PostgreSQL, Celery+Redis, Next.js+TS+Tailwind+shadcn**, as you preferred. All three models are PyTorch, so one worker image (CPU torch) is enough. No GPU: CPU torch only.
- **Workers hold the models.** API never runs inference. Worker concurrency = 1 process per model-heavy queue to protect RAM; separate `video` queue.
- **Adapter interface** (`load/validate/preprocess/predict/interpret`), one config entry per model in `model_artifacts/registry.json`; swapping a version = new entry.
- **Local PC first:** Docker Compose (Postgres, Redis, API, worker, frontend). Tests use SQLite + in-process job runner, so they run without Docker.
- **Auth:** Argon2id, server-side sessions in HTTP-only SameSite=Lax cookies, CSRF token header (double submit), login rate limit + lockout, generic errors (no enumeration), hashed single-use reset/verify tokens. Optional TOTP later.
- **Storage:** `StorageBackend` interface; local private dir now, S3-compatible later. Random server names, magic-byte checks, Pillow pixel cap, EXIF stripped.
- **Result wording** lives in one `interpretation` module so text and thresholds can't drift per page.

### Video limits (my standard, adjustable in config)
MP4/MOV/WebM, max **100 MB**, max **60 s**, max **1280 px** long side, sampled **1 frame/s capped at 60 frames**, processing timeout 10 min. CPU ViT-B/14 at 224px should be about a fraction of a second per frame; I will measure on your PC rather than promise.
Aggregation (documented, not a bare mean): % of frames above the threshold, max and 90th-percentile score, longest consecutive run of flagged frames, frames analysed vs skipped (no face). Verdict needs both a minimum flagged share AND a run; otherwise Inconclusive/Suspicious. Always labelled a sampled, frame-level assessment.

### Image limits
JPEG/PNG/WebP, max 10 MB, max 25 megapixels, min 64 px side.

## 3. Database (PostgreSQL, Alembic)
`users`(id uuid, email unique citext, password_hash, role, is_active, email_verified_at, locale, created_at, deleted_at) ·
`sessions`(id, user_id, token_hash, expires_at, ip_hash, ua, revoked_at) ·
`auth_tokens`(id, user_id, purpose[verify|reset], token_hash, expires_at, used_at) ·
`user_preferences`(user_id pk, notify_email, retention_days, share_default, locale) ·
`model_versions`(id, key, name, version, framework, thresholds jsonb, artifact_sha256, active) ·
`uploaded_files`(id, user_id, storage_key, sha256, mime, size, width, height, duration_s, created_at, deleted_at) ·
`analyses`(id, user_id, kind[image|video|receipt], status[uploaded|queued|processing|completed|failed], file_id, provider[cbe|telebirr|null], model_version_id, created_at, completed_at, error_code, deleted_at) ·
`predictions`(analysis_id pk, score, threshold, verdict, label, fake_type, fake_type_scores jsonb, details jsonb) ·
`video_jobs`(analysis_id pk, frames_total, frames_done, progress, summary jsonb) ·
`video_frame_results`(id, analysis_id, idx, timestamp_s, score, face_found, flagged) ·
`reports`(id, analysis_id, storage_key, share_token_hash, share_expires_at, created_at) ·
`feedback`(id, analysis_id, user_id, says_incorrect bool, comment, created_at; never used as training labels) ·
`audit_logs`(id, actor_id, action, target, ip_hash, created_at, meta jsonb) · `notifications`(id, user_id, kind, read_at, ...)
Indexes: `analyses(user_id, created_at desc)`, `analyses(status)`, `video_frame_results(analysis_id, idx)`, `audit_logs(created_at)`.

## 4. API (`/api/v1`, OpenAPI at `/docs`)
Auth: `POST auth/register|login|logout|forgot-password|reset-password|verify-email`, `GET auth/csrf`
Detect: `POST deepfake/image` (202 + analysis id; sync-ish poll), `POST deepfake/video`, `GET deepfake/video/{id}` (progress) · `POST receipts/analyze` (file + provider)
Analyses: `GET analyses` (page, type, status, q, from, to), `GET|DELETE analyses/{id}`, `POST analyses/{id}/feedback`
Reports: `POST analyses/{id}/report`, `GET reports/{id}` (PDF), `POST reports/{id}/share`, `GET public/reports/{token}` (verdict only; never the file)
Users: `GET|PATCH|DELETE users/me`, `PUT users/me/password`, `GET|PUT users/me/preferences`
Admin: `GET admin/dashboard|users|system-health|logs|rate-limits`, `PATCH admin/users/{id}`
Errors: `{ "error": {"code","message"} }`; 401/403/404 (404 for other users' resources)/413/415/422/429.

## 5. Risks
Security: IDOR (every query filtered by owner), upload bombs, receipt images are financial data (no content in logs, retention job, deletion removes file), share links expose verdict only, CSRF with cookie auth, reset-token leakage in logs.
Product: a "suspicious" label on a genuine receipt can accuse someone -> wording + disclaimer + no "genuine/fake" claims; Model 1 face-only scope; wild-image accuracy ~80%.
Ops: CPU latency, RAM (ViT + ResNet50-UNet both loaded), email deliverability for a professional sender (needs your domain, SPF/DKIM).

## 6. Roadmap
P2a foundation/auth -> P2b adapters -> P2c uploads+image+receipt endpoints -> P2d video -> P2e history/reports/admin -> P3 frontend -> P4 integration -> P5 tests/hardening -> P6 Docker/deploy.

## 7. Implementation notes (updated through Phase 2e)
- Reports: `GET /analyses/{id}/report` (PDF generated on demand, owner only, no uploaded file inside). Share: `POST|DELETE /analyses/{id}/share`, public verdict-only page `GET /public/reports/{token}`. QR codes are rendered by the frontend from the share URL. PDF is English only until an Ethiopic font is bundled.
- Video: `POST /deepfake/video`, poll `GET /deepfake/video/{id}`. Aggregation cut-offs are unvalidated design choices (see `services/video_agg.py`).
- Admin: `/admin/{dashboard,users,system-health,logs,rate-limits,failures}`; no endpoint returns uploads or file names. Create the first admin with `python -m scripts.create_admin you@domain.com`.
- Retention: `python -m scripts.purge_expired` (schedule daily). Deletes stored uploads after the user's retention_days; results remain.
- Jobs run in one local thread; Celery + Redis arrives in Phase 6. Rate-limit counters are per process (Redis in Phase 6).
