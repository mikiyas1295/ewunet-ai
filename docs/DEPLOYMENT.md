# Deployment guide (single machine, Docker Compose)

**Status: written, NOT tested.** Nothing here has been run yet. Treat the first deployment as a test and
fix what breaks before real users depend on it.

## What it runs
`nginx` (only public port) -> `web` (Next.js) and `api` (FastAPI, ONE worker) -> `db` (PostgreSQL).
Uploads live in a Docker volume, outside the web root. Model files are mounted read-only from `./model_artifacts`.
Redis/Celery are NOT used: jobs run in a thread inside the API container. That is fine for one small machine
and means a long video delays other uploads. Scaling beyond that needs a real queue (not built yet).

## Machine
Linux VM, 8 GB RAM minimum (both models are loaded in the API process), 4 vCPU, 40 GB disk. CPU-only.
Not suitable for shared hosting.

## Steps
1. Install Docker + Docker Compose on the VM. Copy the project there.
2. Copy `.env.example` to `.env` and fill every value (generate secrets with the command in the file).
3. Put the model files in `model_artifacts/deepfake` and `model_artifacts/receipt` and set `"enabled": true` in `registry.json`.
4. `docker compose up -d --build`   (first build downloads PyTorch; it is large).
5. `docker compose ps` -> all services `healthy`/running. `docker compose logs api` if not.
6. Create the first admin: `docker compose exec api python -m scripts.create_admin you@domain.com`
7. Schedule file retention daily (host cron): `docker compose exec -T api python -m scripts.purge_expired`
8. Schedule backups (host cron): `./scripts/backup.sh`, and copy them off the machine.

## HTTPS (required before real users)
Cookies are marked Secure, so login will NOT work over plain http from another computer.
Simplest route: put a TLS terminator in front (Caddy, or certbot with nginx) for your domain, publish 443,
redirect 80 to 443, and keep `PUBLIC_URL=https://your-domain`. Do not expose ports 3000, 8000 or 5432.
Plain-http test on a private network only: set `COOKIE_SECURE=false` and `PUBLIC_URL=http://<address>`.

## Restore
`docker compose exec -T db pg_restore -U ewunet -d ewunet --clean < backups/<stamp>/db.dump`
and untar `uploads.tgz` into the uploads volume. Test a restore once before you need it.

## Known gaps
- Email: use a real SMTP provider and set SPF/DKIM on your domain, or reset/verify emails go to spam.
- Rate limits are per process and reset on restart (nginx adds an IP limit on top).
- No Redis, no Celery, no monitoring stack, no automatic TLS, migrations untested on PostgreSQL.
- Privacy and Terms pages are placeholders. No legal/compliance review has been done.
