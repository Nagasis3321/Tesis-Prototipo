# Checklist VPS — prototipo V1 (3 testers)

Complemento de la skill `orquestador-v1`. No pegar secretos reales aquí.

## Obligatorio en `.env` (no versionar)

- `TESIS_ADMIN_USER` / `TESIS_ADMIN_PASSWORD` (fuertes)
- `TESIS_JWT_SECRET` (≥16 chars, único por entorno)
- `TESIS_DATABASE_URL` (Postgres del compose o gestionado)
- `TESIS_REDIS_URL`
- `ANTHROPIC_API_KEY` si querés respuestas reales (sin clave → Echo)

## Compose producción

1. `restart: unless-stopped` en api/web/postgres/redis.
2. Quitar el bind `../../prototipo:/app/prototipo` (la imagen ya trae el código).
3. No exponer Postgres/Redis a `0.0.0.0` en VPS (solo red interna compose), o firewall.
4. Cambiar `POSTGRES_PASSWORD` y alinear `TESIS_DATABASE_URL`.
5. Front detrás de HTTPS (Caddy/nginx) → proxy a `web:80` / `api:8000`.

## Seed

- **No** uses `TESIS_LAB_SEED=demo` en VPS (ya no está hardcodeado en compose).
- Solo para demos locales: `TESIS_LAB_SEED=demo` en `prototipo/.env`.


```bash
git clone <repo> && cd <repo>
cp prototipo/.env.example prototipo/.env   # editar secretos
docker compose -f prototipo/deploy/docker-compose.yml up --build -d
curl -s https://tu-dominio/api/v1/health
py -3 prototipo/deploy/scripts/orquestador_v1_campaign.py --base https://tu-dominio/api
```

## 3 testers (manual UI o script)

Admin login → `POST /v1/lab/participants` ×3 → cada uno: consent → profile → assign → chat/compare + likert.

O: `orquestador_v1_campaign.py` (15 preguntas automatizadas).

## Preflight antes de GitHub

```bash
py -3 prototipo/deploy/scripts/preflight_github.py
```

VPS (sin bind mount, API/DB solo localhost, web en :80):

```bash
docker compose -f prototipo/deploy/docker-compose.yml \
  -f prototipo/deploy/docker-compose.vps.yml up -d --build
```

Logs de contenedores (opcional): `TESIS_COMPOSE_OBS=1` en el host / `.vps_profile` para que `vps_update.sh` incluya `docker-compose.observability.yml` (Alloy→Loki, Grafana en `127.0.0.1:3000`). Seteá `TESIS_LOKI_URL=http://loki:3100` en `.env`.
