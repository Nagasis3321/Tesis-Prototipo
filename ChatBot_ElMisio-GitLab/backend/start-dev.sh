#!/bin/bash

# Menú interactivo
echo "Seleccioná el entorno:"
echo "1) stage"
echo "2) prod"
echo "3) dev"
echo "4) cancelar"
read -p "Ingresá el número de la opción: " choice

case $choice in
    1) ENV="stage" ;;
    2) ENV="prod" ;;
    3) ENV="dev" ;;
    4) echo "Lanzamiento cancelado."; exit 0 ;;
    *) echo "Opción inválida."; exit 1 ;;
esac

#Activación condicional del entorno virtual
if [[ "$ENTORNO" == "dev" ]]; then
    echo "Activando entorno virtual 'Dependencies' para desarrollo..."
    if [ -f "Dependencies/Scripts/activate" ]; then
        source Dependencies/Scripts/activate
    elif [ -f "Dependencies/bin/activate" ]; then
        source Dependencies/bin/activate
    else
        echo "No se encontró el entorno virtual 'Dependencies'."
        exit 1
    fi
else
    echo "Usando dependencias globales para entorno '$ENTORNO'."
fi

# Carga las variables del .env
DOTENV_FILE=".env.$ENV"

if [ ! -f "$DOTENV_FILE" ]; then
    echo "Archivo $DOTENV_FILE no encontrado."
    exit 1
fi

# Valida el formato del .env antes de cargar
if grep -qE '^\s*[A-Za-z_][A-Za-z0-9_]*\s*=\s*[^ ]' "$DOTENV_FILE"; then
    echo "Formato del .env parece correcto."
else
    echo "Posible error de formato en $DOTENV_FILE (espacios indebidos)."
    exit 1
fi

# Cargar variables al entorno seleccionado
set -a
source "$DOTENV_FILE"
set +a

# Verifica si aplica la variable de entorno
if [ -z "$GROQ_API_KEY" ]; then
    echo "GROQ_API_KEY no está en el entorno."
    exit 1
fi
if [ -z "$DB_USER" ]; then
    echo "DB_USER no está en el entorno."
    exit 1
fi
if [ -z "$PRIVATE_KEY_PATH" ]; then
    echo "PRIVATE_KEY_PATH no está en el entorno."
    exit 1
fi
if [ -z "$CONECTION_FRONT" ]; then
    echo "CONECTION_FRONT no está en el entorno."
    exit 1
fi
if [ -z "$CONECTION_FRONT_PORT" ]; then
    echo "CONECTION_FRONT_PORT no está en el entorno."
    exit 1
fi
if [ -z "$CONECTION_BACK" ]; then
    echo "CONECTION_BACK no está en el entorno."
    exit 1
fi
if [ -z "$CONECTION_BACK_PORT" ]; then
    echo "CONECTION_BACK_PORT no está en el entorno."
    exit 1
fi
if [ -z "$YOU_USE" ]; then
    echo "YOU_USE no está en el entorno."
    exit 1
fi

echo "Variables críticas detectadas:"
echo "GROQ_API_KEY: ${GROQ_API_KEY:0:6}******"
echo "DB_USER: $DB_USER"
echo "PRIVATE_KEY_PATH: $PRIVATE_KEY_PATH"
echo "CONECTION_FRONT: $CONECTION_FRONT"
echo "CONECTION_BACK: $CONECTION_BACK"
echo "CONECTION_FRONT_PORT: $CONECTION_FRONT_PORT"
echo "CONECTION_BACK_PORT: $CONECTION_BACK_PORT"
echo "YOU_USE: $YOU_USE"

# Lanzar servidor
# HOST y PORT para uvicorn
BACK_HOST=$(echo "$CONECTION_BACK" | sed -E 's|https?://||')
BACK_PORT="${CONECTION_BACK_PORT:-8000}"

echo "Iniciando servidor en $BACK_HOST:$BACK_PORT..."
python -m uvicorn main:app --host "$BACK_HOST" --port "$BACK_PORT"