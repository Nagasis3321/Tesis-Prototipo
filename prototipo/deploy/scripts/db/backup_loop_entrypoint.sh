#!/usr/bin/env bash
# Espera hasta 00:05 America/Sao_Paulo y ejecuta backup_decide.sh (cada 4d o por tráfico).
set -euo pipefail
export TZ=America/Sao_Paulo
SCRIPT=/scripts/backup_decide.sh
while true; do
  NOW=$(date +%s)
  TARGET=$(date -d 'today 00:05' +%s)
  if [[ "$NOW" -ge "$TARGET" ]]; then
    TARGET=$(date -d 'tomorrow 00:05' +%s)
  fi
  SLEEP=$((TARGET - NOW))
  echo "[$(date -u +%FT%TZ)] local=$(date +%FT%T%z) next backup_decide in ${SLEEP}s (00:05 America/Sao_Paulo)"
  sleep "$SLEEP"
  bash "$SCRIPT" || echo "[$(date -u +%FT%TZ)] backup_decide falló (código $?)"
done
