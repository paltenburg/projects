CREATE TABLE IF NOT EXISTS subscriptions (
  id TEXT PRIMARY KEY,
  email TEXT NOT NULL,
  token_hash TEXT NOT NULL UNIQUE,
  config TEXT NOT NULL,
  status TEXT NOT NULL CHECK(status IN ('pending','active')),
  created INTEGER NOT NULL,
  updated INTEGER NOT NULL,
  expires INTEGER NOT NULL,
  revision INTEGER NOT NULL DEFAULT 1,
  seen TEXT NOT NULL DEFAULT '[]',
  lease TEXT,
  lease_until INTEGER NOT NULL DEFAULT 0
);
CREATE INDEX IF NOT EXISTS subscriptions_status_id ON subscriptions(status,id);
CREATE INDEX IF NOT EXISTS subscriptions_email ON subscriptions(email);
CREATE TABLE IF NOT EXISTS rate_limits (
  key TEXT PRIMARY KEY,
  count INTEGER NOT NULL,
  expires INTEGER NOT NULL
);
