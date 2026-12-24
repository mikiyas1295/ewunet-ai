#!/usr/bin/env sh
# Usage: ./scripts/backup.sh   (run from the project folder). Writes ./backups/<timestamp>/
set -eu
d="backups/$(date +%Y%m%d-%H%M%S)"; mkdir -p "$d"
docker compose exec -T db pg_dump -U ewunet -Fc ewunet > "$d/db.dump"
docker compose run --rm --no-deps -T -v "$(pwd)/$d":/out api tar czf /out/uploads.tgz -C /data/uploads .
echo "Backup written to $d (copy it OFF this machine; uploads are sensitive, encrypt before storing elsewhere)"
