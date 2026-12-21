import sqlite3

from .config import DEFAULT_SETTINGS, get_db_path, now_iso

SCHEMA = """
CREATE TABLE IF NOT EXISTS feeds (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    url TEXT NOT NULL UNIQUE,
    title TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS articles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    feed_id INTEGER NOT NULL REFERENCES feeds(id) ON DELETE CASCADE,
    url TEXT NOT NULL UNIQUE,
    title TEXT,
    summary TEXT,
    published_at TEXT,
    fetched_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    status TEXT NOT NULL,
    model TEXT,
    style TEXT,
    length TEXT,
    language TEXT,
    instructions TEXT,
    article_count INTEGER DEFAULT 0,
    prompt_tokens INTEGER,
    completion_tokens INTEGER,
    error TEXT
);

CREATE TABLE IF NOT EXISTS summaries (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    content TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS run_articles (
    run_id INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    article_id INTEGER NOT NULL REFERENCES articles(id) ON DELETE CASCADE,
    PRIMARY KEY (run_id, article_id)
);

CREATE TABLE IF NOT EXISTS logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER REFERENCES runs(id) ON DELETE CASCADE,
    level TEXT NOT NULL,
    message TEXT NOT NULL,
    created_at TEXT NOT NULL
);
"""


def connect():
    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    return conn


def log(conn, message, level="INFO", run_id=None):
    conn.execute(
        "INSERT INTO logs (run_id, level, message, created_at) VALUES (?, ?, ?, ?)",
        (run_id, level, message, now_iso()),
    )
    conn.commit()


def get_settings(conn):
    settings = dict(DEFAULT_SETTINGS)
    for row in conn.execute("SELECT key, value FROM settings"):
        settings[row["key"]] = row["value"]
    return settings


def save_settings(conn, settings):
    conn.executemany(
        "INSERT INTO settings (key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        list(settings.items()),
    )
    conn.commit()


def get_feeds(conn):
    return conn.execute("SELECT * FROM feeds ORDER BY id").fetchall()


def find_feed(conn, target):
    if target.isdigit():
        return conn.execute("SELECT * FROM feeds WHERE id = ?", (int(target),)).fetchone()
    return conn.execute("SELECT * FROM feeds WHERE url = ?", (target,)).fetchone()


def find_feed_by_url(conn, url):
    return conn.execute("SELECT id FROM feeds WHERE url = ?", (url,)).fetchone()


def add_feed(conn, url, title):
    cur = conn.execute(
        "INSERT INTO feeds (url, title, created_at) VALUES (?, ?, ?)",
        (url, title, now_iso()),
    )
    conn.commit()
    return cur.lastrowid


def remove_feed(conn, feed_id):
    conn.execute("DELETE FROM feeds WHERE id = ?", (feed_id,))
    conn.commit()


def update_feed_title(conn, feed_id, title):
    conn.execute("UPDATE feeds SET title = ? WHERE id = ?", (title, feed_id))
    conn.commit()


def store_article(conn, feed_id, url, title, summary, published_at):
    conn.execute(
        "INSERT OR IGNORE INTO articles "
        "(feed_id, url, title, summary, published_at, fetched_at) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (feed_id, url, title, summary, published_at, now_iso()),
    )
    return conn.execute("SELECT id FROM articles WHERE url = ?", (url,)).fetchone()["id"]


def article_is_summarized(conn, article_id):
    row = conn.execute(
        "SELECT 1 FROM run_articles WHERE article_id = ?", (article_id,)
    ).fetchone()
    return row is not None


def start_run(conn, settings):
    cur = conn.execute(
        "INSERT INTO runs (started_at, status, style, length, language, instructions) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (
            now_iso(),
            "running",
            settings["style"],
            settings["length"],
            settings["language"],
            settings["instructions"],
        ),
    )
    conn.commit()
    return cur.lastrowid


def set_run_model(conn, run_id, model):
    conn.execute("UPDATE runs SET model = ? WHERE id = ?", (model, run_id))
    conn.commit()


def finish_run(
    conn,
    run_id,
    status,
    error=None,
    article_count=None,
    prompt_tokens=None,
    completion_tokens=None,
):
    conn.execute(
        "UPDATE runs SET finished_at = ?, status = ?, error = ?, "
        "article_count = COALESCE(?, article_count), "
        "prompt_tokens = COALESCE(?, prompt_tokens), "
        "completion_tokens = COALESCE(?, completion_tokens) WHERE id = ?",
        (now_iso(), status, error, article_count, prompt_tokens, completion_tokens, run_id),
    )
    conn.commit()


def save_summary(conn, run_id, content):
    conn.execute(
        "INSERT INTO summaries (run_id, content, created_at) VALUES (?, ?, ?)",
        (run_id, content, now_iso()),
    )
    conn.commit()


def link_run_articles(conn, run_id, article_ids):
    conn.executemany(
        "INSERT OR IGNORE INTO run_articles (run_id, article_id) VALUES (?, ?)",
        [(run_id, article_id) for article_id in article_ids],
    )
    conn.commit()
