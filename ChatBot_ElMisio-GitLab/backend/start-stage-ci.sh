#!/bin/bash
set -e

ENV="${ENV:-stage}"

echo "Ejecutando CI con entorno: $ENV"

echo "Usando dependencias globales para entorno '$ENV'."

# Cargar .env correspondiente
DOTENV_FILE=".env.$ENV"

if [ ! -f "$DOTENV_FILE" ]; then
    echo "Archivo $DOTENV_FILE no encontrado."
    exit 1
fi

# Cargar variables del archivo .env
export $(grep -v '^#' "$DOTENV_FILE" | xargs)

# Verificar variables críticas
: "${GROQ_API_KEY:?Falta GROQ_API_KEY}"
: "${DB_USER:?Falta DB_USER}"
: "${PRIVATE_KEY_PATH:?Falta PRIVATE_KEY_PATH}"
: "${CONECTION_FRONT:?Falta CONECTION_FRONT}"
: "${CONECTION_BACK:?Falta CONECTION_BACK}"
: "${YOU_USE:?Falta YOU_USE}"

echo "Variables críticas detectadas:"
echo "GROQ_API_KEY: ${GROQ_API_KEY:0:6}******"
echo "DB_USER: $DB_USER"
echo "PRIVATE_KEY_PATH: $PRIVATE_KEY_PATH"
echo "CONECTION_FRONT: $CONECTION_FRONT"
echo "CONECTION_BACK: $CONECTION_BACK"
echo "YOU_USE: $YOU_USE"

echo "Backend remoto detectado: $CONECTION_BACK"
echo "Iniciando servidor sin puerto explícito..."
python -m uvicorn main:app --host 0.0.0.0