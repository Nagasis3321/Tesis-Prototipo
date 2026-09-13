#!/usr/bin/env bash
set -euo pipefail
source /home/isaac/.config/tesis-lab/db.env
echo "=== db-backup logs ==="
docker logs tesis-db-backup --tail 8
echo "=== RO select ==="
docker exec -e PGPASSWORD="$PG_RO_PASSWORD" tesis-postgres \
  psql -U tesis_ro -d tesis_lab -c "SELECT COUNT(*) AS participants FROM lab_participants;"
echo "=== RO write (must fail) ==="
set +e
docker exec -e PGPASSWORD="$PG_RO_PASSWORD" tesis-postgres \
  psql -U tesis_ro -d tesis_lab -c "INSERT INTO lab_protocol(id, version) VALUES (99, 'x');"
echo "exit=$?"
set -e
echo "=== backup_decide ==="
bash /home/isaac/Tesis-Prototipo/prototipo/deploy/scripts/db/backup_decide.sh
echo "=== files ==="
ls -lh /home/isaac/backups/tesis-lab/
