"""Đo độ đầy 1 thùng bằng HC-SR04 thứ 2 (dán trên trụ, chiếu xéo xuống lòng thùng), đẩy lên web server.

% đầy = (empty_cm - d) / (empty_cm - full_cm), kẹp 0..100. empty_cm: đo lúc thùng trống, full_cm: đo lúc rác tới
vạch đầy, cả hai đo ở ĐÚNG góc gắn (đo xéo nên d là đường chéo, không phải chiều cao rác). Hiệu chuẩn bằng
tools/calibrate.py (lệnh f).

Quy tắc (docs/NGHIEP_VU.md, R5-R9):
- chỉ đo khi máy rảnh (servo đứng yên, không có lượt bỏ rác) -> không đo trúng rác đang rơi;
- % tăng hay giảm đều chỉ đổi khi giá trị mới giữ rise_s giây (lọc tay che, rác đang rơi, đo nhiễu);
- % tụt từ > 50 xuống < 10 và giữ empty_s giây -> coi là vừa đổ thùng (báo "emptied" lên server), về 0;
- rút thùng ra đổ: % < 10 VÀ cân ổn định ở mức âm quá removed_g (cân đã tare cùng thùng) trong removed_s giây
  -> cũng là 1 lượt đổ; chỉ tính lại sau khi thùng đã được đặt vào (cân hết âm);
- không đo được lâu -> báo None (web hiện "Không rõ")."""
import logging
import statistics
import threading
import time

import requests

log = logging.getLogger(__name__)

DEFAULTS = {"bin_id": 2, "empty_cm": 40.0, "full_cm": 10.0, "warn_pct": 80, "full_pct": 95,
            "period_s": 2.0, "rise_s": 10.0, "empty_s": 30.0,
            "removed_g": 25.0, "removed_s": 10.0}


def to_pct(d, empty_cm, full_cm):
    if d is None or empty_cm <= full_cm:
        return None
    return max(0.0, min(100.0, (empty_cm - d) / (empty_cm - full_cm) * 100))


class FillTracker:
    """Phần tính toán, không đụng phần cứng (thử được trên laptop)."""

    def __init__(self, cfg):
        self.cfg = cfg                # dict dùng chung, web chỉnh được lúc chạy
        self.pct = None               # % đang báo
        self._cand, self._cand_since = None, None
        self.emptied = False          # vừa phát hiện đổ thùng (đọc rồi xoá ở lần gửi)
        self.removed = False          # thùng đang được rút ra
        self.emptied_weight = None    # khối lượng ngay trước khi rút thùng (lúc ghi lượt đổ cân đã âm)
        self._low, self._low_since, self._last_g = False, None, None

    def removal(self, pct, grams, stable, t=None):
        """Gọi mỗi lần đo, trước add(). Trả True khi thùng đang/đang nghi bị rút ra -> đừng tính % đầy."""
        t = time.monotonic() if t is None else t
        if grams is None:
            self._low_since = None
            return self.removed
        c = self.cfg
        self._low = grams <= -c.get("removed_g", DEFAULTS["removed_g"])
        if not self._low:
            self._low_since = None
            if stable:
                if self.removed:
                    log.info("Cân %.0f g: thùng đã được đặt lại", grams)
                    self.removed = False
                self._last_g = max(grams, 0)
            return self.removed
        if self.removed:
            return True
        if not stable or pct is None or pct >= 10:
            self._low_since = None
        elif self._low_since is None:
            self._low_since = t
        elif t - self._low_since >= c.get("removed_s", DEFAULTS["removed_s"]):
            log.info("Độ đầy %.0f%%, cân %.0f g: thùng được rút ra đổ, tính 1 lượt đổ", pct, grams)
            self.removed, self.emptied, self.emptied_weight = True, True, self._last_g
            self.pct, self._cand, self._cand_since = 0.0, None, None
        return True

    def add(self, pct, t=None):
        t = time.monotonic() if t is None else t
        if pct is None:
            return
        if self.pct is None:
            self.pct = pct
            return
        c = self.cfg
        if pct > self.pct + 2:                       # tăng: phải giữ rise_s giây
            key = "up"
            hold = c.get("rise_s", DEFAULTS["rise_s"])
        elif self.pct > 50 and pct < 10:             # tụt mạnh: nghi đổ thùng
            key = "empty"
            hold = c.get("empty_s", DEFAULTS["empty_s"])
        elif pct < self.pct - 2:                     # giảm: rác xẹp, lấy bớt, hoặc số cũ sai -> cũng phải giữ rise_s
            key = "down"
            hold = c.get("rise_s", DEFAULTS["rise_s"])
        else:                                        # đứng yên: giữ số cũ
            self._cand, self._cand_since = None, None
            return
        if self._cand != key:
            self._cand, self._cand_since = key, t
            return
        if t - self._cand_since >= hold:
            if key == "empty":
                self.emptied = True
                log.info("Độ đầy: %.0f%% -> %.0f%%, coi là vừa đổ thùng", self.pct, pct)
            self.pct = pct
            self._cand, self._cand_since = None, None

    def reset(self):
        """Người dùng bấm "Đã đổ thùng"."""
        self.pct, self._cand, self._cand_since = 0.0, None, None
        self.removed = self._low      # bấm nút lúc thùng đang rút ra: không tính thêm lượt tự động


class FillMonitor:
    def __init__(self, sensor, cfg, server_url=None, api_key=None, device_id=None, is_idle=None, log_s=None):
        """sensor: có .peek_cm() hoặc .distance_cm(); cfg: mục "fill" của hardware.json (dict dùng chung);
        is_idle(): True khi máy đang chờ vật (được đo); log_s(): > 0 thì in log mỗi lần đọc xong."""
        self.sensor, self.cfg = sensor, cfg
        self.tracker = FillTracker(cfg)
        self.is_idle = is_idle or (lambda: True)
        self.log_s = log_s or (lambda: 0)
        self.weight = lambda: (None, False)       # main.py gán khi có cân: (gram, ổn định)
        self.distance = None
        self.live = None
        self._vals = []
        self._last_ok = 0.0
        self._stop = threading.Event()
        self.url = f"{server_url.rstrip('/')}/api/fill/{device_id}" if server_url else None
        self.http = requests.Session()
        self.http.headers["X-API-Key"] = api_key or ""
        threading.Thread(target=self._loop, daemon=True, name="fill").start()

    def _read(self):
        try:
            read = getattr(self.sensor, "peek_cm", None) or self.sensor.distance_cm
            return read()
        except Exception:
            return None

    def state(self):
        c = self.cfg
        pct = self.tracker.pct if time.monotonic() - self._last_ok < 60 else None   # R9: lâu không đo được
        level = None
        if pct is not None:
            level = "full" if pct >= c.get("full_pct", 95) else "warn" if pct >= c.get("warn_pct", 80) else "ok"
        return {"bin_id": c.get("bin_id"), "pct": None if pct is None else round(pct, 1), "level": level,
                "distance_cm": None if self.distance is None else round(self.distance, 1),
                "live_cm": None if self.live is None else round(self.live, 1),
                "empty_cm": c.get("empty_cm"), "full_cm": c.get("full_cm"),
                "warn_pct": c.get("warn_pct"), "full_pct": c.get("full_pct")}

    def _loop(self):
        while not self._stop.wait(self.cfg.get("period_s", DEFAULTS["period_s"])):
            if self.is_idle():
                d = self._read()
                self._log(d)
                if d is not None and 2 <= d < 400:
                    self.live = d                   # số tức thời để web hiển thị (distance là trung vị, trễ)
                    self._vals = (self._vals + [d])[-5:]
                    self.distance = statistics.median(self._vals)
                    self._last_ok = time.monotonic()
                    pct = to_pct(self.distance, self.cfg["empty_cm"], self.cfg["full_cm"])
                    if not self.tracker.removal(pct, *self.weight()):
                        self.tracker.add(pct)
            if self.url:
                self._push()

    def _log(self, d):
        if self.log_s() <= 0:              # distance_log_s = 0: tắt log; còn lại in MỖI lần đọc xong (mỗi period_s)
            return
        if d is None:
            log.info("Siêu âm ĐỘ ĐẦY: không đo được")
        else:
            c = self.cfg
            pct = to_pct(d, c["empty_cm"], c["full_cm"])
            log.info("Siêu âm ĐỘ ĐẦY: %.1f cm (%s, trống %s cm, đầy %s cm)", d,
                     "?" if pct is None else f"{pct:.0f}% đầy", c["empty_cm"], c["full_cm"])

    def _push(self):
        body = self.state()
        body["emptied"] = self.tracker.emptied
        if self.tracker.emptied:
            body["emptied_weight"] = self.tracker.emptied_weight
        try:
            r = self.http.post(self.url, json=body, timeout=3)
            if r.ok:
                self.tracker.emptied, self.tracker.emptied_weight = False, None
                if (r.json() or {}).get("reset"):        # web bấm "Đã đổ thùng"
                    self.tracker.reset()
        except (requests.RequestException, ValueError):
            pass

    def close(self):
        self._stop.set()


class FakeFillSensor:
    """Giả lập (--mock): mỗi lần thả vào thùng được giám sát rác cao thêm một chút."""

    def __init__(self, cfg):
        self.cfg = cfg
        self.d = cfg["empty_cm"]

    def drop(self):
        self.d = max(self.cfg["full_cm"] - 2, self.d - (self.cfg["empty_cm"] - self.cfg["full_cm"]) * 0.08)

    def empty(self):
        self.d = self.cfg["empty_cm"]

    def peek_cm(self):
        import random
        return self.d + random.gauss(0, 0.3)

    def close(self):
        pass
