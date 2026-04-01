-- minimal.db
-- Bare-minimum skill schema.

CREATE TABLE IF NOT EXISTS data (
  id          INTEGER PRIMARY KEY AUTOINCREMENT,
  value       TEXT,
  created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);
