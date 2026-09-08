#!/bin/bash
set -e

# Determinar entorno desde la variable de CI, default dev
ENV="${ENV:-prod}"

echo "Ejecutando CI con entorno: $ENV"

# Solo debug: mostrar que no usamos virtualenv
echo "Usando dependencias globales para entorno '$ENV'."

# Cargar .env correspondiente
DOTENV_FILE=".env.$ENV"

if [ ! -f "$DOTENV_FILE" ]; then
    echo "Archivo $DOTENV_FILE no encontrado."
    exit 1
fi

# Cargar variables sin intentar ejecutar comandos (evita errores con espacios)
export $(grep -v '^#' "$DOTENV_FILE" | xargs)

# Verificar variables críticas
: "${GROQ_API_KEY:?Falta GROQ_API_KEY}"
: "${DB_USER:?Falta DB_USER}"
: "${PRIVATE_KEY_PATH:?Falta PRIVATE_KEY_PATH}"
: "${CONECTION_FRONT:?Falta CONECTION_FRONT}"
: "${CONECTION_FRONT_PORT:?Falta CONECTION_FRONT_PORT}"
: "${CONECTION_BACK:?Falta CONECTION_BACK}"
: "${CONECTION_BACK_PORT:?Falta CONECTION_BACK_PORT}"
: "${YOU_USE:?Falta YOU_USE}"

echo "Variables críticas detectadas:"
echo "GROQ_API_KEY: ${GROQ_API_KEY:0:6}******"
echo "DB_USER: $DB_USER"
echo "PRIVATE_KEY_PATH: $PRIVATE_KEY_PATH"
echo "CONECTION_FRONT: $CONECTION_FRONT"
echo "CONECTION_BACK: $CONECTION_BACK"
echo "CONECTION_FRONT_PORT: $CONECTION_FRONT_PORT"
echo "CONECTION_BACK_PORT: $CONECTION_BACK_PORT"
echo "YOU_USE: $YOU_USE"

# HOST y PORT para uvicorn
BACK_HOST=$(echo "$CONECTION_BACK" | sed -E 's|https?://||')
BACK_PORT="${CONECTION_BACK_PORT:-8000}"

echo "Iniciando servidor en $BACK_HOST:$BACK_PORT..."
python -m uvicorn main:app --host "$BACK_HOST" --port "$BACK_PORT"