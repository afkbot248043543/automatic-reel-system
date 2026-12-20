"""SQLite storage."""
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"
DB_PATH = DATA_DIR / "automatic.db"


def now_iso():
    return datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds")


def connect(db_path=None):
    path = Path(db_path) if db_path else DB_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path))
    conn.row_factory = sqlite3.Row
    return conn


SCHEMA = """
CREATE TABLE IF NOT EXISTS channels (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT NOT NULL,
  niche TEXT DEFAULT '',
  brain TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS reels (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  channel_id INTEGER REFERENCES channels(id),
  url TEXT DEFAULT '',
  creator TEXT DEFAULT '',
  title TEXT DEFAULT '',
  views INTEGER DEFAULT 0,
  creator_avg_views INTEGER DEFAULT 0,
  likes INTEGER DEFAULT 0,
  comments INTEGER DEFAULT 0,
  transcript TEXT DEFAULT '',
  is_demo INTEGER DEFAULT 0,
  created_at TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS breakdowns (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  reel_id INTEGER UNIQUE REFERENCES reels(id),
  hook TEXT DEFAULT '',
  beats TEXT DEFAULT '[]',
  scenes TEXT DEFAULT '[]',
  cta TEXT DEFAULT '',
  updated_at TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS drafts (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  channel_id INTEGER REFERENCES channels(id),
  reel_id INTEGER REFERENCES reels(id),
  parent_id INTEGER,
  topic TEXT DEFAULT '',
  title TEXT DEFAULT '',
  script TEXT DEFAULT '',
  status TEXT DEFAULT 'draft',
  scheduled_at TEXT DEFAULT '',
  video_path TEXT DEFAULT '',
  audio_path TEXT DEFAULT '',
  caption TEXT DEFAULT '',
  is_demo INTEGER DEFAULT 0,
  is_trial INTEGER DEFAULT 0,
  created_at TEXT DEFAULT '',
  updated_at TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS runs (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  started_at TEXT DEFAULT '',
  log TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS settings (
  key TEXT PRIMARY KEY,
  value TEXT DEFAULT ''
);
CREATE TABLE IF NOT EXISTS publish_log (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  draft_id INTEGER,
  event TEXT DEFAULT '',
  detail TEXT DEFAULT '',
  created_at TEXT DEFAULT ''
);
"""

# drafts table mein baad mein jode gaye columns (purani DB par migration)
_DRAFT_COLUMNS = {
    # render DEMO/silent hai ya asli voiceover wala — default 1 (safe: publish blocked)
    "render_is_demo": "INTEGER DEFAULT 1",
    "publish_state": "TEXT DEFAULT ''",
    "publish_error": "TEXT DEFAULT ''",
    "publish_updated_at": "TEXT DEFAULT ''",
    "instagram_media_id": "TEXT DEFAULT ''",
    "cover_path": "TEXT DEFAULT ''",
}


def init_db(db_path=None):
    conn = connect(db_path)
    conn.executescript(SCHEMA)
    existing = {r["name"] for r in conn.execute("PRAGMA table_info(drafts)")}
    for col, decl in _DRAFT_COLUMNS.items():
        if col not in existing:
            conn.execute(f"ALTER TABLE drafts ADD COLUMN {col} {decl}")
    # Auto-publish default ON hai (user ne khud on kiya tha 2026-12-20)
    conn.execute("INSERT OR IGNORE INTO settings (key, value) "
                 "VALUES ('auto_publish', '1')")
    conn.commit()
    return conn


def get_setting(conn, key, default=""):
    row = conn.execute("SELECT value FROM settings WHERE key=?", (key,)).fetchone()
    return row["value"] if row else default


def set_setting(conn, key, value):
    conn.execute("INSERT INTO settings (key, value) VALUES (?,?) "
                 "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                 (key, str(value)))
    conn.commit()


def auto_publish_enabled(conn):
    return get_setting(conn, "auto_publish", "1") == "1"


def log_publish(conn, draft_id, event, detail=""):
    conn.execute("INSERT INTO publish_log (draft_id, event, detail, created_at) "
                 "VALUES (?,?,?,?)", (draft_id, event, detail, now_iso()))
    conn.commit()


def row_to_dict(row):
    return dict(row) if row is not None else None


def get_breakdown(conn, reel_id):
    row = conn.execute("SELECT * FROM breakdowns WHERE reel_id=?", (reel_id,)).fetchone()
    if not row:
        return None
    d = dict(row)
    d["beats"] = json.loads(d["beats"] or "[]")
    d["scenes"] = json.loads(d["scenes"] or "[]")
    return d


def save_breakdown(conn, reel_id, breakdown):
    conn.execute(
        """INSERT INTO breakdowns (reel_id, hook, beats, scenes, cta, updated_at)
           VALUES (?,?,?,?,?,?)
           ON CONFLICT(reel_id) DO UPDATE SET hook=excluded.hook,
             beats=excluded.beats, scenes=excluded.scenes, cta=excluded.cta,
             updated_at=excluded.updated_at""",
        (reel_id, breakdown.get("hook", ""),
         json.dumps(breakdown.get("beats", []), ensure_ascii=False),
         json.dumps(breakdown.get("scenes", []), ensure_ascii=False),
         breakdown.get("cta", ""), now_iso()))
    conn.commit()
    return get_breakdown(conn, reel_id)
