import json
import sqlite3

SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    event_id     TEXT PRIMARY KEY,
    device_id    TEXT NOT NULL,
    ts           TEXT NOT NULL,          -- giờ trên thiết bị, ISO 8601
    result       TEXT NOT NULL,          -- BIN | REJECT | ERROR
    bin_id       INTEGER,
    bin_name     TEXT,
    message      TEXT,
    top_class    TEXT,
    top_prob     REAL,
    top3         TEXT,                   -- JSON
    bin_probs    TEXT,                   -- JSON
    uncertain    INTEGER,
    distance_cm  REAL,
    inference_ms REAL,
    total_ms     REAL,
    model        TEXT,
    image_path   TEXT,
    received_at  TEXT NOT NULL,
    weight_g     REAL,                   -- số cân của thùng có cân sau lượt này (gram), NULL nếu cân lỗi/chưa hiệu chuẩn
    corrected_class TEXT,                -- người dùng bấm "Sai loại" và chọn lớp đúng
    corrected_at TEXT
);
CREATE INDEX IF NOT EXISTS idx_events_ts ON events(ts);
CREATE TABLE IF NOT EXISTS fill_samples (    -- độ đầy thùng có cảm biến, 1 mẫu/phút
    device_id TEXT NOT NULL, bin_id INTEGER NOT NULL, ts TEXT NOT NULL, pct REAL, distance_cm REAL
);
CREATE INDEX IF NOT EXISTS idx_fill_ts ON fill_samples(device_id, bin_id, ts);
CREATE TABLE IF NOT EXISTS weight_samples (  -- số cân (thùng có cân) khi ổn định, 1 mẫu/phút
    device_id TEXT NOT NULL, ts TEXT NOT NULL, grams REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_weight_ts ON weight_samples(device_id, ts);
CREATE TABLE IF NOT EXISTS bin_empties (     -- các lượt đổ thùng
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    device_id TEXT NOT NULL, bin_id INTEGER NOT NULL, ts TEXT NOT NULL,
    weight_g REAL, items INTEGER, fill_pct REAL, by TEXT NOT NULL      -- by: user | auto
);
CREATE TABLE IF NOT EXISTS firmware_log (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    device_id TEXT NOT NULL, ts TEXT NOT NULL, ref TEXT, from_sha TEXT, status TEXT, log TEXT   -- log: JSON
);
CREATE TABLE IF NOT EXISTS devices (
    device_id  TEXT PRIMARY KEY,
    last_seen  TEXT NOT NULL,
    info       TEXT                      -- JSON heartbeat gần nhất
);
"""


def connect(path):
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    cols = {r["name"] for r in con.execute("PRAGMA table_info(events)")}
    for col, typ in (("weight_g", "REAL"), ("corrected_class", "TEXT"), ("corrected_at", "TEXT")):
        if col not in cols:                      # CSDL tạo trước khi có cột này
            con.execute(f"ALTER TABLE events ADD COLUMN {col} {typ}")
    con.commit()
    return con


def row_to_event(r):
    e = dict(r)
    for k in ("top3", "bin_probs"):
        e[k] = json.loads(e[k]) if e[k] else None
    e["uncertain"] = bool(e["uncertain"])
    return e
