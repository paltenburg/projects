CREATE TABLE IF NOT EXISTS backlog (
 id INTEGER PRIMARY KEY CHECK(id=1),
 revision INTEGER NOT NULL DEFAULT 0,
 items TEXT NOT NULL DEFAULT '[]' CHECK(json_valid(items)),
 updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
);
INSERT OR IGNORE INTO backlog(id) VALUES(1);
