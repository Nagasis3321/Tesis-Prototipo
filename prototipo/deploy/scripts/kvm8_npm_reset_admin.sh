#!/bin/bash
set -euo pipefail

echo "=== hash changeme ==="
HASH=$(docker exec -w /app nginx-proxy-manager node -e 'console.log(require("bcryptjs").hashSync("changeme",13))')
echo "hash_len=${#HASH}"

echo "=== schema user ==="
docker exec nginx-proxy-manager python3 - <<'PY'
import sqlite3
con=sqlite3.connect("/data/database.sqlite")
print(con.execute("PRAGMA table_info(user)").fetchall())
print(con.execute("SELECT id,email FROM user").fetchall())
PY

echo "=== update admin ==="
docker exec -e HASH="$HASH" nginx-proxy-manager python3 - <<'PY'
import os, sqlite3
hash_=os.environ["HASH"]
con=sqlite3.connect("/data/database.sqlite")
cols={r[1] for r in con.execute("PRAGMA table_info(user)")}
rows=con.execute("SELECT id,email FROM user").fetchall()
print("before", rows)
# Campos típicos NPM 2.x
sets=["email=?","password=?","is_deleted=0"]
vals=["admin@example.com", hash_]
if "nickname" in cols:
    sets.append("nickname=?"); vals.append("Administrator")
if "name" in cols:
    sets.append("name=?"); vals.append("Administrator")
if "is_disabled" in cols:
    sets.append("is_disabled=0")
if rows:
    vals.append(rows[0][0])
    sql=f"UPDATE user SET {', '.join(sets)} WHERE id=?"
    con.execute(sql, vals)
    con.execute("DELETE FROM user WHERE id!=?", (rows[0][0],))
else:
    fields=["email","password","is_deleted"]
    insert_vals=["admin@example.com", hash_, 0]
    if "nickname" in cols:
        fields.append("nickname"); insert_vals.append("Administrator")
    if "name" in cols:
        fields.append("name"); insert_vals.append("Administrator")
    q=",".join("?"*len(fields))
    con.execute(f"INSERT INTO user ({','.join(fields)}) VALUES ({q})", insert_vals)
con.commit()
print("after", con.execute("SELECT id,email,is_deleted FROM user").fetchall())
print("RESET_OK")
PY

docker restart nginx-proxy-manager
sleep 4
curl -fsS -o /dev/null -w "npm81=%{http_code}\n" http://127.0.0.1:81/ || true
echo "Login: admin@example.com / changeme"
