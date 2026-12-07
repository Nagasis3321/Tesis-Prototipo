#!/bin/bash
# Reset login NPM a known + crea Proxy Host para ElMisio.
set -euo pipefail

EMAIL="${NPM_EMAIL:-admin@example.com}"
PASS="${NPM_PASS:-changeme}"
export NPM_EMAIL="$EMAIL" NPM_PASS="$PASS"
export NPM_DOMAINS="${NPM_DOMAINS:-tesis.ibstudiosoluciones.cloud,ibstudiosoluciones.cloud,tesis.ibstudio.tech,ibstudio.tech}"

echo "=== bcrypt hash ==="
docker run --rm python:3.11-alpine sh -c \
  'pip install -q bcrypt >/dev/null && python -c "import bcrypt; print(bcrypt.hashpw(b\"'"$PASS"'\", bcrypt.gensalt(rounds=13)).decode())"' \
  > /tmp/npm_hash.txt
HASH_LEN=$(wc -c < /tmp/npm_hash.txt | tr -d ' ')
echo "hash_ok bytes=$HASH_LEN"
docker cp /tmp/npm_hash.txt nginx-proxy-manager:/tmp/npm_hash.txt

echo "=== reset user admin ==="
docker exec -e EMAIL="$EMAIL" nginx-proxy-manager python3 - <<'PY'
import os, sqlite3
hash_ = open("/tmp/npm_hash.txt").read().strip()
email = os.environ["EMAIL"]
con = sqlite3.connect("/data/database.sqlite")
cols = {r[1] for r in con.execute("PRAGMA table_info(user)")}
rows = con.execute("SELECT id, email FROM user").fetchall()
print("users_before", rows)
sets = ["email=?", "password=?", "is_deleted=0"]
vals = [email, hash_]
if "nickname" in cols:
    sets.append("nickname=?"); vals.append("Administrator")
if "name" in cols:
    sets.append("name=?"); vals.append("Administrator")
if "is_disabled" in cols:
    sets.append("is_disabled=0")
if rows:
    vals.append(rows[0][0])
    con.execute(f"UPDATE user SET {', '.join(sets)} WHERE id=?", vals)
else:
    fields = ["email", "password", "is_deleted"]
    ivals = [email, hash_, 0]
    if "nickname" in cols:
        fields.append("nickname"); ivals.append("Administrator")
    if "name" in cols:
        fields.append("name"); ivals.append("Administrator")
    con.execute(
        f"INSERT INTO user ({','.join(fields)}) VALUES ({','.join('?'*len(fields))})",
        ivals,
    )
con.commit()
print("users_after", con.execute("SELECT id,email FROM user").fetchall())
PY

docker restart nginx-proxy-manager
sleep 5

echo "=== create proxy host ==="
python3 /tmp/kvm8_npm_create_host.py

echo "=== smoke ==="
curl -fsS -o /dev/null -w "by_host_tesis_cloud=%{http_code}\n" -H 'Host: tesis.ibstudiosoluciones.cloud' http://127.0.0.1/ || true
curl -fsS -o /dev/null -w "health=%{http_code}\n" -H 'Host: tesis.ibstudiosoluciones.cloud' http://127.0.0.1/v1/health || true
echo "LOGIN_NOW: $EMAIL / $PASS"
echo "SETUP_OK"
