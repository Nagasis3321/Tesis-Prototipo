#!/bin/bash
# Copia .hf-cache del VPS viejo → KVM8 (tar por SSH; el viejo no tiene rsync).
set -euo pipefail
KEY="${KEY:-/home/isaac/.ssh/migrate_old_key}"
OLD="${OLD:-isaac@72.61.47.236}"
DEST="${DEST:-/home/isaac/Tesis-Prototipo/.hf-cache}"
LOG="${LOG:-/tmp/hf_rsync.log}"

mkdir -p "$(dirname "$DEST")"
# Extrae en el padre de .hf-cache (el tar incluye el directorio .hf-cache)
PARENT="$(dirname "$DEST")"
echo "=== migrate HF $(date -Is) → $DEST ===" | tee "$LOG"
ssh -i "$KEY" -o StrictHostKeyChecking=accept-new "$OLD" \
  "tar czf - -C /home/isaac/Tesis-Prototipo .hf-cache" \
  | tar xzf - -C "$PARENT"
du -sh "$DEST" | tee -a "$LOG"
echo "HF_MIGRATE_OK" | tee -a "$LOG"
