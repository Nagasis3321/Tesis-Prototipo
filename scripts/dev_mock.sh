#!/usr/bin/env bash
# Levanta el frontend (prototipo/web :4300) con el backend mockeado (:8000).
# Uso: ./scripts/dev_mock.sh [--local | --docker | --down]

set -euo pipefail

REPO_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
COMPOSE_FILE="$REPO_ROOT/prototipo/deploy/docker-compose.mock.yml"
WEB_DIR="$REPO_ROOT/prototipo/web"

MODE="auto"
ACTION="up"
DELAY_MS=""

while [[ $# -gt 0 ]]; do
  case "$1" in
    --local) MODE="local"; shift ;;
    --docker) MODE="docker"; shift ;;
    --down) ACTION="down"; shift ;;
    --delay-ms) DELAY_MS="${2:-0}"; shift 2 ;;
    *) echo "Opción desconocida: $1" >&2; exit 1 ;;
  esac
done

if [[ "$ACTION" == "down" ]]; then
  docker compose -f "$COMPOSE_FILE" down
  exit 0
fi

if [[ -z "$DELAY_MS" ]]; then
  echo ""
  echo "=================================================="
  echo "  Entorno local con backend mockeado (:8000)"
  echo "=================================================="
  echo "Ingresá el tiempo de carga simulado en ms para ver las animaciones:"
  echo "  - 0   = sin tiempo de carga (instantáneo)"
  echo "  - Ej. 400, 1000, 2000"
  while true; do
    read -r -p "Tiempo de carga (ms) [0]: " raw_delay
    raw_delay="${raw_delay:-0}"
    if [[ "$raw_delay" =~ ^[0-9]+$ ]]; then
      DELAY_MS="$raw_delay"
      break
    fi
    echo "Valor inválido. Ingresá un entero >= 0."
  done
fi

export MOCK_DELAY_MS="$DELAY_MS"
if [[ "$DELAY_MS" -eq 0 ]]; then
  echo "[dev-mock] Tiempo de carga: 0 ms (sin espera)"
else
  echo "[dev-mock] Tiempo de carga simulado: ${DELAY_MS} ms"
fi

if [[ "$MODE" == "auto" ]]; then
  if command -v npm >/dev/null 2>&1 && command -v python3 >/dev/null 2>&1; then
    MODE="local"
  elif command -v docker >/dev/null 2>&1; then
    MODE="docker"
  else
    echo "Se requiere python3+npm o docker." >&2
    exit 1
  fi
fi

echo "[dev-mock] Modo: $MODE"
echo "[dev-mock] Mock API : http://localhost:8000/v1/health"
echo "[dev-mock] Frontend : http://localhost:4300"

if [[ "$MODE" == "docker" ]]; then
  docker compose -f "$COMPOSE_FILE" up
  exit 0
fi

cd "$REPO_ROOT"
python3 -m prototipo.mock_api &
API_PID=$!
trap 'kill "$API_PID" 2>/dev/null || true' EXIT

cd "$WEB_DIR"
if [[ ! -d node_modules ]]; then
  npm install
fi
npm start
