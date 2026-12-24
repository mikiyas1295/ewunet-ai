# Daily clean-up of expired files, then a backup. Needs Docker Desktop and the app running.
$ErrorActionPreference = "Stop"
Set-Location $PSScriptRoot
function Check { if ($LASTEXITCODE -ne 0) { throw "A docker command failed" } }
docker compose exec -T api python -m scripts.purge_expired; Check
$d = "backups\" + (Get-Date -Format "yyyyMMdd-HHmmss")
New-Item -ItemType Directory -Force $d | Out-Null
docker compose exec -T db pg_dump -U ewunet -Fc -f /tmp/db.dump ewunet; Check
docker compose cp db:/tmp/db.dump "$d\db.dump"; Check
docker compose cp api:/data/uploads "$d\uploads"; Check
Write-Host "Backup written to $d"
