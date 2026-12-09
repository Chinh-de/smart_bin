"""Web server thùng rác: nhận sự kiện + ảnh từ Pi, trang chủ xem video trực tiếp + số cân + số siêu âm
+ danh sách nhận diện mới nhất, lịch sử và thống kê, chỉnh thông số servo/cảm biến và chạy thử servo (/config).

    python server/app.py              # chạy ở 0.0.0.0:5000, xem từ điện thoại cùng WiFi
Biến môi trường: SMARTBIN_API_KEY (mặc định "change-me", phải khớp config/app.json), SMARTBIN_PORT,
SMARTBIN_DATA (thư mục chứa smartbin.db + uploads/, mặc định là thư mục server/; dùng với seed.py để thử).
"""
import json
import os
import re
import threading
import time
import uuid
from datetime import datetime, timedelta
from pathlib import Path

from flask import Flask, Response, abort, g, jsonify, redirect, render_template, request, send_from_directory

import db

BASE = Path(__file__).resolve().parent
DATA = Path(os.environ.get("SMARTBIN_DATA") or BASE).resolve()
UPLOADS = DATA / "uploads"
DB_PATH = DATA / "smartbin.db"
API_KEY = os.environ.get("SMARTBIN_API_KEY", "change-me")
OFFLINE_AFTER_S = 90          # 3 nhịp heartbeat
SAFE_ID = re.compile(r"^[A-Za-z0-9_.-]{1,64}$")
MAX_FRAME = 2 * 1024 * 1024
MAX_STREAMS = 8
STREAM_LIVE_S = 5             # quá ngần này giây không có khung mới thì coi là ngừng phát
TS_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}")

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024


def get_db():
    if "db" not in g:
        g.db = db.connect(DB_PATH)
    return g.db


@app.teardown_appcontext
def close_db(_):
    con = g.pop("db", None)
    if con:
        con.close()


def require_key():
    if request.headers.get("X-API-Key") != API_KEY:
        abort(401)


def now_iso():
    return datetime.now().astimezone().isoformat(timespec="seconds")


def touch_device(con, device_id, info=None):
    con.execute("""INSERT INTO devices(device_id, last_seen, info) VALUES (?, ?, ?)
                   ON CONFLICT(device_id) DO UPDATE SET last_seen = excluded.last_seen,
                   info = COALESCE(excluded.info, devices.info)""",
                (device_id, now_iso(), json.dumps(info) if info else None))


# ---------------- API ----------------
def event_age_s(ts):
    """Sự kiện cách bây giờ bao nhiêu giây (theo giờ ghi trên thiết bị); None nếu không đọc được."""
    try:
        t = datetime.fromisoformat(ts)
    except ValueError:
        return None
    return (datetime.now(t.tzinfo) - t).total_seconds()


def weight_for_event(device_id, ts):
    """Số cân (gram, nguyên) để ghi kèm sự kiện. Cân nằm trong một thùng nên chỉ đo được khi rác đã rơi vào; Pi chỉ
    gửi sự kiện SAU khi thả xong, nên lấy số cân hiện tại là đúng lúc. Bỏ qua (None) khi:
    - sự kiện cũ (Pi gửi bù sau khi mất mạng): số cân bây giờ không còn ứng với lúc đó;
    - cân không gửi số mới gần đây, lỗi, hoặc chưa hiệu chuẩn (số thô không phải gram)."""
    age = event_age_s(ts)
    if age is None or abs(age) > EVENT_WEIGHT_MAX_AGE_S:
        return None
    w = weight_of(device_id)
    if not w or not w.get("calibrated") or w.get("grams") is None:
        return None
    return round(w["grams"])


@app.post("/api/events")
def api_add_event():
    require_key()
    try:
        m = json.loads(request.form["meta"])
        event_id, device_id, ts = m["event_id"], m["device_id"], m["timestamp"]
    except (KeyError, ValueError, TypeError):
        return jsonify(error="thiếu hoặc sai trường meta"), 400
    # event_id và ts đi vào đường dẫn file nên phải kiểm tra chặt (chống ghi ra ngoài uploads/)
    if not (isinstance(event_id, str) and event_id.isalnum() and isinstance(device_id, str)):
        return jsonify(error="event_id không hợp lệ"), 400
    if not (isinstance(ts, str) and TS_RE.match(ts)):
        return jsonify(error="timestamp không hợp lệ"), 400

    con = get_db()
    if con.execute("SELECT 1 FROM events WHERE event_id = ?", (event_id,)).fetchone():
        return jsonify(status="duplicate"), 200   # Pi gửi lại sau khi mất mạng

    rel = None
    f = request.files.get("image")
    if f:
        day_dir = UPLOADS / ts[:10]
        day_dir.mkdir(parents=True, exist_ok=True)
        f.save(day_dir / f"{event_id}.jpg")
        rel = f"{ts[:10]}/{event_id}.jpg"

    w = weight_for_event(device_id, ts)
    con.execute("""INSERT INTO events (event_id, device_id, ts, result, bin_id, bin_name, message, top_class, top_prob,
                   top3, bin_probs, uncertain, distance_cm, inference_ms, total_ms, model, image_path, received_at,
                   weight_g)
                   VALUES (:event_id, :device_id, :ts, :result, :bin_id, :bin_name, :message,
                   :top_class, :top_prob, :top3, :bin_probs, :uncertain, :distance_cm, :inference_ms, :total_ms,
                   :model, :image_path, :received_at, :weight_g)""", {
        "event_id": event_id, "device_id": device_id, "ts": ts, "result": m.get("result", "BIN"),
        "bin_id": m.get("bin_id"), "bin_name": m.get("bin_name"), "message": m.get("message"),
        "top_class": m.get("top_class"), "top_prob": m.get("top_prob"),
        "top3": json.dumps(m.get("top3")), "bin_probs": json.dumps(m.get("bin_probs")),
        "uncertain": int(bool(m.get("uncertain"))), "distance_cm": m.get("distance_cm"),
        "inference_ms": m.get("inference_ms"), "total_ms": m.get("total_ms"), "model": m.get("model"),
        "image_path": rel, "received_at": now_iso(), "weight_g": w,
    })
    touch_device(con, device_id)
    con.commit()
    return jsonify(status="ok"), 201


SHA_SUBJECTS = {}      # mã commit (7 ký tự) -> mô tả, học từ heartbeat của thùng rác


@app.post("/api/heartbeat")
def api_heartbeat():
    require_key()
    info = request.get_json(silent=True) or {}
    if not info.get("device_id"):
        return jsonify(error="thiếu device_id"), 400
    con = get_db()
    touch_device(con, info["device_id"], info)
    con.commit()
    fw = info.get("firmware")
    if isinstance(fw, dict) and fw.get("sha") and fw.get("subject"):
        SHA_SUBJECTS[str(fw["sha"])[:7]] = str(fw["subject"])[:120]      # nhớ mô tả theo mã, để điền vào lịch sử
    return jsonify(status="ok")


def query_events(limit=50, bin_id=None, cls=None, date=None, result=None, device=None):
    sql, args = "SELECT * FROM events WHERE 1=1", []
    if device:
        sql += " AND device_id = ?"; args.append(device)
    if bin_id:
        sql += " AND bin_id = ?"; args.append(bin_id)
    if cls:
        sql += " AND top_class = ?"; args.append(cls)
    if date:
        sql += " AND substr(ts, 1, 10) = ?"; args.append(date)
    if result:
        sql += " AND result = ?"; args.append(result)
    sql += " ORDER BY ts DESC LIMIT ?"; args.append(limit)
    return [db.row_to_event(r) for r in get_db().execute(sql, args)]


def filters_from_request():
    a = request.args
    return dict(limit=max(1, min(a.get("limit", 100, type=int), 1000)), bin_id=a.get("bin", type=int),
                cls=a.get("class") or None, date=a.get("date") or None, result=a.get("result") or None,
                device=a.get("device") or None)


@app.get("/api/events")
def api_events():
    return jsonify(query_events(**filters_from_request()))


@app.get("/api/weights")
def api_weights():
    """Khối lượng ghi kèm mỗi sự kiện nhận diện (cũ -> mới), cho biểu đồ ở trang chủ."""
    a = request.args
    hours = max(0.1, min(a.get("hours", 24, type=float), 24 * 90))
    since = (datetime.now().astimezone() - timedelta(hours=hours)).isoformat(timespec="seconds")
    sql, args = ("""SELECT event_id, ts, weight_g AS grams, top_class AS cls, bin_id, bin_name, result FROM events
                    WHERE weight_g IS NOT NULL AND ts >= ?""", [since])
    if a.get("device"):
        sql += " AND device_id = ?"; args.append(a["device"])
    rows = get_db().execute(sql + " ORDER BY ts DESC LIMIT 2000", args).fetchall()
    return jsonify([dict(r) for r in reversed(rows)])


def count_by_bin(con, where, args):
    """Gộp theo SỐ thùng (đổi tên thùng không tách thành nhiều dòng); tên lấy theo cấu hình thùng rác đang gửi lên,
    chưa có thì theo sự kiện mới nhất của thùng đó."""
    names = {r["bin_id"]: r["bin_name"] for r in con.execute(
        "SELECT bin_id, bin_name FROM events WHERE bin_id IS NOT NULL ORDER BY ts")}
    with RT_LOCK:
        for rt in RT.values():
            names.update({b["id"]: b["name"] for b in rt.bins or []})
    rows = con.execute(f"""SELECT bin_id, CASE WHEN bin_id IS NULL THEN
            CASE result WHEN 'REJECT' THEN 'Từ chối' ELSE 'Lỗi' END END AS other, COUNT(*) AS n
        FROM events {where} GROUP BY bin_id, other ORDER BY n DESC""", args)
    return [{"k": r["other"] or names.get(r["bin_id"]) or f"Thùng {r['bin_id']}", "n": r["n"]} for r in rows]


def compute_stats(date=None):
    con = get_db()
    where, args = ("WHERE substr(ts, 1, 10) = ?", [date]) if date else ("", [])

    def group(col):
        return [dict(r) for r in con.execute(
            f"SELECT {col} AS k, COUNT(*) AS n FROM events {where} GROUP BY {col} ORDER BY n DESC", args)]

    tot = con.execute(f"""SELECT COUNT(*) AS n, AVG(inference_ms) AS inf, AVG(total_ms) AS total,
                          SUM(result = 'REJECT') AS rej, SUM(result = 'ERROR') AS err, SUM(uncertain) AS unc,
                          SUM(corrected_class IS NOT NULL AND corrected_class != top_class) AS wrong
                          FROM events {where}""", args).fetchone()
    return {
        "total": tot["n"], "wrong": tot["wrong"] or 0, "reject": tot["rej"] or 0, "error": tot["err"] or 0, "uncertain": tot["unc"] or 0,
        "avg_inference_ms": round(tot["inf"] or 0, 1), "avg_total_ms": round(tot["total"] or 0),
        "by_bin": count_by_bin(con, where, args),
        "bin_classes": [dict(r) for r in con.execute(
            f"""SELECT bin_id, top_class AS k, COUNT(*) AS n FROM events {where}
                {'AND' if where else 'WHERE'} bin_id IS NOT NULL AND top_class IS NOT NULL
                GROUP BY bin_id, k ORDER BY n DESC""", args)],
        "bin_empties": [dict(r) for r in con.execute(
            f"""SELECT bin_id, COUNT(*) AS n, SUM(CASE WHEN weight_g > 0 THEN weight_g END) AS grams
                FROM bin_empties {where} GROUP BY bin_id""", args)],
        "by_class": group("top_class"),
        "by_hour": group("substr(ts, 12, 2)"),
        "by_day": [dict(r) for r in con.execute(
            "SELECT substr(ts, 1, 10) AS k, COUNT(*) AS n FROM events GROUP BY k ORDER BY k DESC LIMIT 14")],
    }


@app.get("/api/stats")
def api_stats():
    return jsonify(compute_stats(request.args.get("date")))


@app.get("/uploads/<path:p>")
def uploads(p):
    return send_from_directory(UPLOADS, p)


# ---------------- video trực tiếp ----------------
# Pi đẩy từng khung JPEG lên; server giữ khung mới nhất của mỗi thiết bị trong RAM
# và phát lại cho trình duyệt dạng MJPEG. Không ghi đĩa.
class Stream:
    def __init__(self):
        self.cond = threading.Condition()
        self.frame, self.seq, self.ts, self.viewers = None, 0, 0.0, 0


STREAMS, STREAMS_LOCK = {}, threading.Lock()


def get_stream(device_id, create=False):
    with STREAMS_LOCK:
        s = STREAMS.get(device_id)
        if s is None and create and len(STREAMS) < MAX_STREAMS:
            s = STREAMS[device_id] = Stream()
        return s


@app.post("/api/stream/<device_id>/frame")
def api_stream_frame(device_id):
    require_key()
    data = request.get_data(cache=False)
    if not (SAFE_ID.match(device_id) and 2 < len(data) <= MAX_FRAME and data[:2] == b"\xff\xd8"):
        return jsonify(error="khung hình không hợp lệ"), 400
    s = get_stream(device_id, create=True)
    if s is None:
        return jsonify(error="quá nhiều luồng video"), 429
    with s.cond:
        s.frame, s.seq, s.ts = data, s.seq + 1, time.time()
        s.cond.notify_all()
        return jsonify(watch=s.viewers)        # Pi dùng số người xem để biết có nên tiếp tục gửi


@app.get("/api/stream/<device_id>/want")
def api_stream_want(device_id):
    require_key()
    s = get_stream(device_id)
    return jsonify(watch=s.viewers if s else 0)


# ---------------- cân (load cell) ----------------
# Pi đẩy số gram mới nhất mỗi giây; chỉ giữ trong RAM, hiện cạnh video.
WEIGHTS = {}            # device_id -> {"grams", "calibrated", "error", "ts"}
WEIGHT_STALE_S = 5
EVENT_WEIGHT_MAX_AGE_S = 60     # sự kiện cũ hơn ngần này giây thì không gắn số cân (xem weight_for_event)


@app.post("/api/weight/<device_id>")
def api_weight(device_id):
    require_key()
    d = request.get_json(silent=True) or {}
    g = d.get("grams")
    if not SAFE_ID.match(device_id) or not (g is None or isinstance(g, (int, float))):
        return jsonify(error="dữ liệu cân không hợp lệ"), 400
    if device_id in WEIGHTS or len(WEIGHTS) < MAX_STREAMS:
        WEIGHTS[device_id] = {"grams": g, "calibrated": bool(d.get("calibrated")), "stable": bool(d.get("stable")),
                              "live_grams": d["live_grams"] if isinstance(d.get("live_grams"), (int, float)) else None,
                              "error": str(d["error"])[:200] if d.get("error") else None, "ts": time.time(),
                              **{k: d[k] for k in ("raw", "offset", "scale") if isinstance(d.get(k), (int, float))},
                              "msg": _scale_msg(d.get("msg"))}
        rt = get_rt(device_id)
        minute = now_iso()[:16]
        if rt and g is not None and d.get("calibrated") and d.get("stable") and rt.last_weight_sample != minute:
            rt.last_weight_sample = minute
            con = get_db()
            con.execute("INSERT INTO weight_samples(device_id, ts, grams) VALUES (?, ?, ?)",
                        (device_id, now_iso(), g))
            con.commit()
    return jsonify(status="ok")


def _scale_msg(m):
    if isinstance(m, dict) and isinstance(m.get("ts"), (int, float)):
        return {"ok": bool(m.get("ok")), "text": str(m.get("text", ""))[:300], "ts": m["ts"]}
    return None


def weight_of(device_id):
    w = WEIGHTS.get(device_id)
    if not w or time.time() - w["ts"] > WEIGHT_STALE_S:
        return None
    return {k: w.get(k) for k in ("grams", "calibrated", "stable", "live_grams", "error", "raw", "offset", "scale",
                                  "msg")}


@app.get("/api/stream/state")
def api_stream_state():
    with STREAMS_LOCK:
        items = dict(STREAMS)
    out = {d: {"live": s.ts > 0 and time.time() - s.ts < STREAM_LIVE_S, "viewers": s.viewers}
           for d, s in items.items()}
    with RT_LOCK:
        rts = dict(RT)
    for d in set(out) | set(WEIGHTS) | set(rts):
        o = out.setdefault(d, {"live": False, "viewers": 0})
        o["weight"] = weight_of(d)
        o["distance"] = distance_of(rts.get(d))
    return jsonify(out)


@app.get("/stream/<device_id>.mjpg")
def stream_mjpg(device_id):
    if not SAFE_ID.match(device_id) or not get_db().execute(
            "SELECT 1 FROM devices WHERE device_id = ?", (device_id,)).fetchone():
        abort(404)
    s = get_stream(device_id, create=True)
    if s is None:
        abort(404)

    def gen():
        seq, last_new = 0, time.time()
        with s.cond:
            s.viewers += 1
        try:
            while time.time() - last_new < 30:      # 30 s không có hình: kết thúc, trang web sẽ tự nối lại
                with s.cond:
                    fresh = s.cond.wait_for(lambda: s.seq != seq, timeout=2)
                    frame, seq = s.frame, s.seq
                if fresh:
                    last_new = time.time()
                if frame is None:
                    continue
                # không có khung mới thì gửi lại khung cũ: làm "nhịp tim" để phát hiện trình duyệt đã đóng
                yield (b"--frame\r\nContent-Type: image/jpeg\r\nContent-Length: %d\r\n\r\n" % len(frame)
                       + frame + b"\r\n")
        finally:
            with s.cond:
                s.viewers -= 1

    return Response(gen(), mimetype="multipart/x-mixed-replace; boundary=frame",
                    headers={"Cache-Control": "no-store"})


# ---------------- cấu hình từ xa + số siêu âm ----------------
# Pi gọi POST /api/sync/<id> mỗi giây (smartbin/remote.py): báo khoảng cách siêu âm và thông số hiện tại, nhận
# cấu hình mới / lệnh thử servo. Chỉ giữ trong RAM: server khởi động lại thì Pi tự gửi lại thông số (need_config).
# Log của Pi không đẩy lên web nữa.
SYNC_ONLINE_S = 5
DISTANCE_STALE_S = 5


class DeviceRT:
    def __init__(self):
        self.lock = threading.Lock()
        self.distance_cm, self.distance_ts = None, 0.0     # số siêu âm mới nhất Pi báo
        self.fields, self.values, self.config_ts = None, None, 0.0
        self.pending = None          # {"id", "values", "ts"}: cấu hình web gửi, Pi chưa nhận kết quả
        self.result = None           # kết quả áp dụng gần nhất do Pi báo
        self.commands = []
        self.last_sync = 0.0
        self.bins, self.scale_bin = None, None      # danh sách thùng + thùng có cân/cảm biến (Pi báo)
        self.fill, self.fill_ts = None, 0.0         # độ đầy thùng giám sát (Pi báo)
        self.fill_reset = False                     # web bấm "Đã đổ thùng", báo Pi ở lần gửi sau
        self.last_fill_sample = self.last_weight_sample = ""   # phút đã lưu mẫu gần nhất
        self.firmware = None                        # tiến trình cập nhật firmware đang chạy


RT, RT_LOCK = {}, threading.Lock()


def get_rt(device_id, create=False):
    with RT_LOCK:
        rt = RT.get(device_id)
        if rt is None and create and SAFE_ID.match(device_id) and len(RT) < MAX_STREAMS:
            rt = RT[device_id] = DeviceRT()
        return rt


@app.post("/api/sync/<device_id>")
def api_sync(device_id):
    require_key()
    d = request.get_json(silent=True)
    rt = get_rt(device_id, create=True)
    if not isinstance(d, dict) or rt is None:
        return jsonify(error="dữ liệu không hợp lệ hoặc quá nhiều thiết bị"), 400
    with rt.lock:
        rt.last_sync = time.time()
        dist = d.get("distance_cm")
        if isinstance(dist, (int, float)) and not isinstance(dist, bool) and 0 <= dist < 1e5:
            rt.distance_cm, rt.distance_ts = dist, rt.last_sync
        elif "distance_cm" in d:                 # Pi báo chưa đo được (null)
            rt.distance_cm = None
        c = d.get("config")
        if isinstance(c, dict) and isinstance(c.get("fields"), list) and isinstance(c.get("values"), dict):
            rt.fields, rt.values, rt.config_ts = c["fields"], c["values"], time.time()
            if isinstance(c.get("bins"), list):
                rt.bins = [b for b in c["bins"] if isinstance(b, dict) and isinstance(b.get("id"), int)]
            rt.scale_bin = c.get("scale_bin") if isinstance(c.get("scale_bin"), int) else None
        r = d.get("result")
        if isinstance(r, dict):
            rt.result = {**r, "ts": time.time()}
            if rt.pending and r.get("id") == rt.pending["id"]:
                rt.pending = None
        commands, rt.commands = rt.commands, []
        return jsonify(need_config=rt.fields is None,
                       config={"id": rt.pending["id"], "values": rt.pending["values"]} if rt.pending else None,
                       commands=commands)


@app.get("/api/config/<device_id>")
def api_config_get(device_id):
    rt = get_rt(device_id)
    if rt is None:
        return jsonify(online=False, fields=None)
    with rt.lock:
        return jsonify(online=time.time() - rt.last_sync < SYNC_ONLINE_S, fields=rt.fields, values=rt.values,
                       pending=rt.pending, result=rt.result)


@app.post("/api/config/<device_id>")
def api_config_set(device_id):
    rt = get_rt(device_id)
    d = request.get_json(silent=True) or {}
    values = d.get("values")
    if rt is None or rt.fields is None:
        return jsonify(error="thiết bị chưa kết nối"), 404
    if not isinstance(values, dict) or not values:
        return jsonify(error="không có thông số nào"), 400
    keys = {f.get("key") for f in rt.fields}
    if set(values) - keys:
        return jsonify(error=f"thông số lạ: {', '.join(sorted(set(values) - keys))}"), 400
    with rt.lock:
        rt.pending = {"id": uuid.uuid4().hex[:12], "values": values, "ts": time.time()}
        return jsonify(id=rt.pending["id"])


@app.post("/api/command/<device_id>")
def api_command(device_id):
    rt = get_rt(device_id)
    d = request.get_json(silent=True) or {}
    if rt is None:
        return jsonify(error="thiết bị chưa kết nối"), 404
    if d.get("cmd") == "home":
        cmd = {"cmd": "home"}
    elif d.get("cmd") == "bin" and isinstance(d.get("bin"), int):
        cmd = {"cmd": "bin", "bin": d["bin"]}
    elif d.get("cmd") == "update" and isinstance(d.get("ref"), str) and re.match(r"^[A-Za-z0-9._/-]{1,100}$", d["ref"]):
        cmd = {"cmd": "update", "ref": d["ref"]}
        with rt.lock:
            rt.firmware = {"ref": d["ref"], "state": "queued", "steps": [], "ts": time.time()}
    elif d.get("cmd") == "fetch":                 # trang chủ vừa mở: Pi git fetch ngay để biết có bản mới
        with rt.lock:
            if any(c.get("cmd") == "fetch" for c in rt.commands):
                return jsonify(status="ok")
        cmd = {"cmd": "fetch"}
    elif d.get("cmd") == "scale_tare":
        cmd = {"cmd": "scale_tare"}
    elif d.get("cmd") == "scale_calib" and isinstance(d.get("grams"), (int, float)) \
            and not isinstance(d["grams"], bool) and 0 < d["grams"] <= 1e6:
        cmd = {"cmd": "scale_calib", "grams": d["grams"]}
    else:
        return jsonify(error="lệnh không hợp lệ"), 400
    with rt.lock:
        if len(rt.commands) >= 3:
            return jsonify(error="đang có lệnh chờ, thử lại sau"), 429
        rt.commands.append(cmd)
    return jsonify(status="ok")



# ---------------- độ đầy thùng + đổ thùng ----------------
FILL_STALE_S = 15


@app.post("/api/fill/<device_id>")
def api_fill(device_id):
    """Pi (smartbin/fill.py) báo độ đầy thùng giám sát mỗi vài giây. Trả reset=True nếu web vừa bấm "Đã đổ thùng"."""
    require_key()
    d = request.get_json(silent=True)
    rt = get_rt(device_id, create=True)
    if not isinstance(d, dict) or rt is None or not isinstance(d.get("bin_id"), int):
        return jsonify(error="dữ liệu không hợp lệ"), 400
    pct = d.get("pct") if isinstance(d.get("pct"), (int, float)) else None
    keep = ("bin_id", "pct", "level", "distance_cm", "live_cm", "empty_cm", "full_cm", "warn_pct", "full_pct")
    con = get_db()
    with rt.lock:
        rt.fill, rt.fill_ts = {k: d.get(k) for k in keep}, time.time()
        reset, rt.fill_reset = rt.fill_reset, False
        minute = now_iso()[:16]
        sample = pct is not None and rt.last_fill_sample != minute
        if sample:
            rt.last_fill_sample = minute
    if sample:
        con.execute("INSERT INTO fill_samples(device_id, bin_id, ts, pct, distance_cm) VALUES (?, ?, ?, ?, ?)",
                    (device_id, d["bin_id"], now_iso(), pct, d.get("distance_cm")))
    if d.get("emptied"):
        w = d.get("emptied_weight")
        record_empty(con, device_id, d["bin_id"], "auto", fill_pct=None,
                     weight_g=w if isinstance(w, (int, float)) else None)
    con.commit()
    return jsonify(status="ok", reset=reset)


def fill_of(rt):
    if rt is None:
        return None
    with rt.lock:
        if rt.fill is None:
            return None
        return {**rt.fill, "fresh": time.time() - rt.fill_ts < FILL_STALE_S}


def last_empty_ts(con, device_id, bin_id):
    r = con.execute("SELECT MAX(ts) FROM bin_empties WHERE device_id = ? AND bin_id = ?",
                    (device_id, bin_id)).fetchone()
    return r[0] or ""


def record_empty(con, device_id, bin_id, by, fill_pct=None, weight_g=None):
    """Ghi 1 lượt đổ thùng: số lượt + khối lượng từ lần đổ trước tới giờ."""
    since = last_empty_ts(con, device_id, bin_id)
    items = con.execute("SELECT COUNT(*) FROM events WHERE device_id = ? AND bin_id = ? AND result = 'BIN' "
                        "AND ts > ?", (device_id, bin_id, since)).fetchone()[0]
    rt = get_rt(device_id)
    w = weight_of(device_id) if rt and rt.scale_bin == bin_id else None
    con.execute("INSERT INTO bin_empties(device_id, bin_id, ts, weight_g, items, fill_pct, by) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (device_id, bin_id, now_iso(),
                 weight_g if weight_g is not None else w["grams"] if w else None, items, fill_pct, by))


@app.post("/api/bins/<device_id>/<int:bin_id>/empty")
def api_bin_empty(device_id, bin_id):
    """Người dùng bấm "Đã đổ thùng"."""
    rt = get_rt(device_id)
    f = fill_of(rt)
    con = get_db()
    record_empty(con, device_id, bin_id, "user", f["pct"] if f and f.get("bin_id") == bin_id else None)
    con.commit()
    if rt and f and f.get("bin_id") == bin_id:
        with rt.lock:
            rt.fill_reset = True
    return jsonify(status="ok")


@app.get("/api/bins/<device_id>/<int:bin_id>/empties")
def api_bin_empties(device_id, bin_id):
    rows = get_db().execute("SELECT * FROM bin_empties WHERE device_id = ? AND bin_id = ? ORDER BY ts DESC "
                            "LIMIT 50", (device_id, bin_id)).fetchall()
    return jsonify([dict(r) for r in rows])


def since_iso(hours):
    return (datetime.now().astimezone() - timedelta(hours=hours)).isoformat(timespec="seconds")


@app.get("/api/fill/history")
def api_fill_history():
    a = request.args
    hours = max(0.5, min(a.get("hours", 24, type=float), 24 * 30))
    rows = get_db().execute("SELECT ts, pct, distance_cm FROM fill_samples WHERE device_id = ? AND bin_id = ? "
                            "AND ts >= ? ORDER BY ts", (a.get("device", ""), a.get("bin", 0, type=int),
                                                         since_iso(hours))).fetchall()
    return jsonify([dict(r) for r in rows])


@app.get("/api/weights/series")
def api_weight_series():
    """Số cân của thùng có cân theo thời gian (mẫu ổn định 1 phút/lần) + lượt bỏ rác theo khung giờ/ngày."""
    a = request.args
    dev = a.get("device", "")
    hours = max(1, min(a.get("hours", 24, type=float), 24 * 90))
    bucket = 13 if a.get("bucket", "hour") == "hour" else 10        # độ dài tiền tố ts: giờ / ngày
    since = since_iso(hours)
    con = get_db()
    samples = [dict(r) for r in con.execute("SELECT ts, grams FROM weight_samples WHERE device_id = ? AND ts >= ? "
                                            "ORDER BY ts", (dev, since))]
    if len(samples) > 600:                                          # thưa bớt cho biểu đồ
        step = len(samples) / 600
        samples = [samples[int(i * step)] for i in range(600)]
    per = [dict(r) for r in con.execute(
        f"""SELECT substr(ts, 1, {bucket}) AS k, bin_id, COUNT(*) AS n FROM events
            WHERE device_id = ? AND ts >= ? AND result = 'BIN' GROUP BY k, bin_id ORDER BY k""", (dev, since))]
    return jsonify(samples=samples, per_bucket=per)


@app.get("/api/overview")
def api_overview():
    """Mọi thứ trang Tổng quan cần trong 1 lần gọi (web gọi mỗi giây)."""
    ids = device_ids()
    dev = request.args.get("device")
    dev = dev if dev in ids else (ids[0] if ids else None)
    if dev is None:
        return jsonify(device=None, devices=[])
    con = get_db()
    rt = get_rt(dev)
    info = next((d for d in devices() if d["id"] == dev), None)
    s = get_stream(dev)
    today = datetime.now().astimezone().date().isoformat()
    counts = {r["bin_id"]: r["n"] for r in con.execute(
        "SELECT bin_id, COUNT(*) AS n FROM events WHERE device_id = ? AND result = 'BIN' AND substr(ts, 1, 10) = ? "
        "GROUP BY bin_id", (dev, today))}
    tot = con.execute("SELECT COUNT(*) AS n, SUM(result = 'BIN') AS ok, SUM(result = 'ERROR') AS err "
                      "FROM events WHERE device_id = ? AND substr(ts, 1, 10) = ?", (dev, today)).fetchone()
    bins_cfg = (rt.bins if rt else None) or [dict(id=r["bin_id"], name=r["bin_name"], classes=[]) for r in con.execute(
        "SELECT DISTINCT bin_id, bin_name FROM events WHERE bin_id IS NOT NULL ORDER BY 1")]
    scale_bin = rt.scale_bin if rt else None
    fill = fill_of(rt)
    bins = []
    for b in bins_cfg:
        since = last_empty_ts(con, dev, b["id"])
        items_since = con.execute("SELECT COUNT(*) FROM events WHERE device_id = ? AND bin_id = ? AND result = 'BIN' "
                                  "AND ts > ?", (dev, b["id"], since)).fetchone()[0]
        bins.append({**b, "today": counts.get(b["id"], 0), "since_empty": items_since, "last_empty": since or None,
                     "monitored": b["id"] == scale_bin or (fill is not None and fill.get("bin_id") == b["id"])})
    latest = query_events(limit=1, device=dev)
    return jsonify(
        device=dev, devices=ids,
        online=bool(info and info["online"]) or bool(rt and time.time() - rt.last_sync < SYNC_ONLINE_S),
        last_seen=info["last_seen"] if info else None,
        firmware=(info or {}).get("info", {}).get("firmware"),
        live=bool(s and s.ts > 0 and time.time() - s.ts < STREAM_LIVE_S),
        weight=weight_of(dev), distance=distance_of(rt), fill=fill, scale_bin=scale_bin,
        bins=bins, today={"total": tot["n"], "ok": tot["ok"] or 0, "error": tot["err"] or 0},
        latest=latest[0] if latest else None)


# ---------------- sự kiện: chi tiết + "Sai loại" ----------------
@app.get("/api/events/<event_id>")
def api_event(event_id):
    r = get_db().execute("SELECT * FROM events WHERE event_id = ?", (event_id,)).fetchone()
    if not r:
        return jsonify(error="không có sự kiện"), 404
    return jsonify(db.row_to_event(r))


@app.post("/api/events/<event_id>/correct")
def api_event_correct(event_id):
    """Người dùng báo phân loại sai: lưu lớp đúng (class = null để bỏ đánh dấu)."""
    d = request.get_json(silent=True) or {}
    cls = d.get("class")
    if cls is not None and not (isinstance(cls, str) and SAFE_ID.match(cls)):
        return jsonify(error="lớp không hợp lệ"), 400
    con = get_db()
    n = con.execute("UPDATE events SET corrected_class = ?, corrected_at = ? WHERE event_id = ?",
                    (cls, now_iso() if cls else None, event_id)).rowcount
    con.commit()
    return (jsonify(status="ok"), 200) if n else (jsonify(error="không có sự kiện"), 404)


@app.get("/api/classes")
def api_classes():
    con = get_db()
    names = {r[0] for r in con.execute("SELECT DISTINCT top_class FROM events WHERE top_class IS NOT NULL")}
    with RT_LOCK:
        for rt in RT.values():
            for b in rt.bins or []:
                names |= set(b.get("classes") or [])
    return jsonify(sorted(names))


# ---------------- firmware ----------------
@app.post("/api/firmware/<device_id>/status")
def api_firmware_status(device_id):
    """Pi báo từng bước cập nhật (smartbin/firmware_report.py)."""
    require_key()
    d = request.get_json(silent=True) or {}
    rt = get_rt(device_id, create=True)
    if rt is None or not isinstance(d.get("step"), str):
        return jsonify(error="dữ liệu không hợp lệ"), 400
    step = {"step": d["step"][:20], "ok": d.get("ok") if d.get("ok") in (True, False, None) else None,
            "text": str(d.get("text", ""))[:500], "ts": time.time()}
    done = None
    with rt.lock:
        fw = rt.firmware or {"ref": None, "steps": [], "ts": time.time()}
        steps = list(fw["steps"])
        for i in range(len(steps) - 1, -1, -1):       # lần báo sau thay dòng "đang chạy" (ok=None) cùng tên bước
            if steps[i]["step"] == step["step"] and steps[i]["ok"] is None:
                steps[i] = step
                break
        else:
            steps.append(step)
        fw["steps"] = steps[-30:]
        fw["state"] = "running"
        if step["step"] == "restart":
            fw["state"] = "ok"
        elif step["step"] in ("rollback", "check") and step["ok"] is False:
            fw["state"] = "failed"
        rt.firmware = fw
        if fw["state"] in ("ok", "failed"):
            done = dict(fw)
    if done:
        con = get_db()
        con.execute("INSERT INTO firmware_log(device_id, ts, ref, from_sha, status, log) VALUES (?, ?, ?, ?, ?, ?)",
                    (device_id, now_iso(), done.get("ref"), None, done["state"], json.dumps(done["steps"])))
        con.commit()
    return jsonify(status="ok")


@app.get("/api/firmware/<device_id>")
def api_firmware(device_id):
    info = next((d for d in devices() if d["id"] == device_id), None)
    rt = get_rt(device_id)
    job = None
    if rt:
        with rt.lock:
            job = dict(rt.firmware) if rt.firmware else None
    history = [dict(r) for r in get_db().execute(
        "SELECT ts, ref, status, log FROM firmware_log WHERE device_id = ? ORDER BY id DESC LIMIT 10", (device_id,))]
    cur = (info or {}).get("info", {}).get("firmware") or {}
    if cur.get("sha") and cur.get("subject"):
        SHA_SUBJECTS.setdefault(str(cur["sha"])[:7], cur["subject"])
    for h in history:
        h["log"] = json.loads(h["log"]) if h["log"] else []
        for s in h["log"]:             # lần cập nhật cũ chưa ghi mô tả: điền từ mô tả đã biết theo mã commit
            m = re.search(r"\b([0-9a-f]{7})\s*$", s.get("text", "")) if s.get("step") == "checkout" else None
            if m and m.group(1) in SHA_SUBJECTS:
                s["text"] += f": {SHA_SUBJECTS[m.group(1)]}"
    return jsonify(version=(info or {}).get("info", {}).get("firmware"), online=bool(info and info["online"]),
                   job=job, history=history)


def distance_of(rt):
    """Số siêu âm + ngưỡng đang dùng (để web ghi chú có vật / khay trống); None nếu Pi không báo gần đây."""
    if rt is None:
        return None
    with rt.lock:
        if rt.distance_cm is None or time.time() - rt.distance_ts > DISTANCE_STALE_S:
            return None
        v = rt.values or {}
        return {"cm": rt.distance_cm, "trigger_cm": v.get("hw.trigger_cm"), "clear_cm": v.get("hw.clear_cm")}


# ---------------- trang web ----------------
def device_ids():
    """Thiết bị trong CSDL + thiết bị đang đồng bộ (có thể chưa gửi heartbeat)."""
    ids = {d["id"] for d in devices()}
    with RT_LOCK:
        ids |= set(RT)
    return sorted(ids)


SIDEBAR_EVENTS = 30


def pick_device():
    ids = device_ids()
    want = request.args.get("device")
    return (want if want in ids else (ids[0] if ids else None)), ids


@app.get("/config")
def page_config():
    dev, ids = pick_device()
    return render_template("config.html", device=dev, ids=ids)


def devices():
    out = []
    for r in get_db().execute("SELECT * FROM devices ORDER BY device_id"):
        last = datetime.fromisoformat(r["last_seen"])
        age = (datetime.now().astimezone() - last).total_seconds()
        out.append({"id": r["device_id"], "last_seen": r["last_seen"][11:19], "online": age < OFFLINE_AFTER_S,
                    "info": json.loads(r["info"]) if r["info"] else {}})
    return out


@app.get("/classic")
def page_index():
    dev, ids = pick_device()
    return render_template("index.html", device=dev, ids=ids, events=query_events(limit=SIDEBAR_EVENTS, device=dev))


@app.get("/events")
def page_events():
    f = filters_from_request()
    con = get_db()
    classes = [r[0] for r in con.execute("SELECT DISTINCT top_class FROM events ORDER BY 1")]
    bins = [dict(r) for r in con.execute(
        "SELECT DISTINCT bin_id, bin_name FROM events WHERE bin_id IS NOT NULL ORDER BY 1")]
    return render_template("events.html", events=query_events(**f), f=f, classes=classes, bins=bins)


@app.get("/events/<event_id>")
def page_event(event_id):
    r = get_db().execute("SELECT * FROM events WHERE event_id = ?", (event_id,)).fetchone()
    if not r:
        abort(404)
    return render_template("event.html", e=db.row_to_event(r))


@app.get("/stats")
def page_stats():
    date = request.args.get("date") or None
    return render_template("stats.html", s=compute_stats(date), date=date or "")


@app.template_filter("pct")
def pct(v):
    return f"{(v or 0) * 100:.0f}%"


@app.template_filter("hm")
def hm(ts):
    return ts[11:19] if ts else ""


# ---------------- giao diện React (web/ -> npm run build -> server/static/) ----------------
STATIC = BASE / "static"


@app.get("/")
@app.get("/thung/<path:_p>")
@app.get("/lich-su")
@app.get("/lich-su/<path:_p>")
@app.get("/thong-ke")
@app.get("/cai-dat")
@app.get("/cai-dat/<path:_p>")
def page_spa(_p=None):
    if not (STATIC / "index.html").exists():
        return redirect("/classic")        # chưa build giao diện mới: dùng trang cũ
    r = send_from_directory(STATIC, "index.html")
    r.headers["Cache-Control"] = "no-cache"
    return r


@app.get("/favicon.svg")
def favicon():
    return send_from_directory(STATIC, "favicon.svg") if (STATIC / "favicon.svg").exists() else abort(404)


@app.get("/assets/<path:p>")
def spa_assets(p):
    return send_from_directory(STATIC / "assets", p, max_age=31536000)     # tên file có mã băm: cache lâu


if __name__ == "__main__":
    UPLOADS.mkdir(exist_ok=True)
    db.connect(DB_PATH).close()
    app.run(host="0.0.0.0", port=int(os.environ.get("SMARTBIN_PORT", 5000)), threaded=True)
