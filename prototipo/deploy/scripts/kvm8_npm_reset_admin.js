/* Reset NPM admin → admin@example.com / changeme */
const fs = require("fs");
const path = "/data/database.sqlite";

function main() {
  let bcrypt;
  try {
    bcrypt = require("bcryptjs");
  } catch (e) {
    bcrypt = require("bcrypt");
  }
  const Database = require("better-sqlite3");
  const hash = bcrypt.hashSync("changeme", 13);
  const db = new Database(path);
  const rows = db.prepare("SELECT id, email FROM user").all();
  console.log("before", rows);
  if (rows.length) {
    db.prepare(
      "UPDATE user SET email = ?, name = ?, nickname = ?, password = ?, is_deleted = 0 WHERE id = ?"
    ).run("admin@example.com", "Administrator", "Admin", hash, rows[0].id);
    db.prepare("DELETE FROM user WHERE id != ?").run(rows[0].id);
  } else {
    db.prepare(
      "INSERT INTO user (email, name, nickname, password, is_deleted) VALUES (?, ?, ?, ?, 0)"
    ).run("admin@example.com", "Administrator", "Admin", hash);
  }
  console.log("after", db.prepare("SELECT id, email FROM user").all());
  console.log("RESET_OK");
}

try {
  main();
} catch (err) {
  // Fallback sin better-sqlite3: usar sqlite3 CLI + hash
  console.error("better-sqlite3 failed:", String(err));
  const bcrypt = require("bcryptjs");
  const hash = bcrypt.hashSync("changeme", 13);
  fs.writeFileSync("/tmp/npm_hash.txt", hash);
  console.log("HASH_ONLY", hash);
  process.exit(2);
}
