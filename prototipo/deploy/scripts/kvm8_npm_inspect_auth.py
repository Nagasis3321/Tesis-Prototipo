import sqlite3, json, os
con = sqlite3.connect("/data/database.sqlite")
print("TABLES", [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table' ORDER BY 1")])
for t in [r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'")]:
    cols = [r[1] for r in con.execute(f"PRAGMA table_info({t})")]
    if any(c for c in cols if "pass" in c.lower() or "secret" in c.lower() or "hash" in c.lower() or "auth" in c.lower()):
        print("AUTHISH", t, cols)
        try:
            print(" sample", con.execute(f"SELECT * FROM {t} LIMIT 3").fetchall())
        except Exception as e:
            print(" err", e)
print("USER", con.execute("PRAGMA table_info(user)").fetchall())
print("USER_ROWS", con.execute("SELECT * FROM user").fetchall())
# keys.json
try:
    print("KEYS", open("/data/keys.json").read()[:500])
except Exception as e:
    print("keys", e)
