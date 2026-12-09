"""Gửi sự kiện lên web server qua hàng đợi trên đĩa.
Sự kiện được ghi vào queue/ trước, luồng nền gửi dần; mất mạng thì thử lại, có mạng gửi bù.
Server chống trùng bằng event_id nên gửi lại nhiều lần không sao."""
import json
import logging
import os
import shutil
import threading
import time
from pathlib import Path

import requests

from smartbin import firmware

log = logging.getLogger(__name__)
BACKOFF_S = [5, 10, 30, 60, 120, 300]


class Uploader:
    def __init__(self, server_url, api_key, device_id, queue_dir, heartbeat_s=30):
        self.url = server_url.rstrip("/")
        self.headers = {"X-API-Key": api_key}
        self.device_id = device_id
        self.queue = Path(queue_dir)
        self.failed = self.queue / "failed"
        self.failed.mkdir(parents=True, exist_ok=True)
        self.heartbeat_s = heartbeat_s
        self.started = time.time()
        self._wake = threading.Event()
        self._hb = threading.Event()          # nudge_heartbeat(): gửi heartbeat ngay, không chờ heartbeat_s
        self._stop = threading.Event()
        threading.Thread(target=self._send_loop, daemon=True, name="uploader").start()
        threading.Thread(target=self._heartbeat_loop, daemon=True, name="heartbeat").start()

    def submit(self, meta, image_path):
        item = self.queue / f"{meta['timestamp'].replace(':', '')}_{meta['event_id']}.json"
        tmp = item.with_suffix(".tmp")
        tmp.write_text(json.dumps({"meta": meta, "image": str(image_path)}, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, item)    # ghi nguyên tử: luồng gửi không đọc phải file dở
        self._wake.set()

    def pending(self):
        return len(list(self.queue.glob("*.json")))

    def _post(self, item):
        try:
            data = json.loads(item.read_text(encoding="utf-8"))
            meta, image = data["meta"], data.get("image")
        except (ValueError, KeyError, TypeError):
            # file hỏng: nếu cứ thử lại sẽ chặn mọi sự kiện phía sau
            log.error("Sự kiện hỏng %s -> failed/", item.name)
            shutil.move(str(item), self.failed / item.name)
            return True
        img = open(image, "rb") if image and os.path.exists(image) else None
        if img is None:
            log.warning("Không thấy ảnh của %s, gửi sự kiện không kèm ảnh", item.name)
        try:
            r = requests.post(f"{self.url}/api/events", headers=self.headers, timeout=10,
                              data={"meta": json.dumps(meta, ensure_ascii=False)},
                              files={"image": ("image.jpg", img, "image/jpeg")} if img else None)
        finally:
            if img:
                img.close()
        if r.ok:
            return True
        if 400 <= r.status_code < 500:
            # lỗi dữ liệu/khoá API: gửi lại cũng vô ích -> cất sang failed/ để xem sau
            log.error("Server từ chối %s: %s %s", item.name, r.status_code, r.text[:200])
            shutil.move(str(item), self.failed / item.name)
            return True
        raise requests.HTTPError(f"{r.status_code}")

    def _send_loop(self):
        fails = 0
        while not self._stop.is_set():
            items = sorted(self.queue.glob("*.json"))
            if not items:
                self._wake.wait(timeout=10)
                self._wake.clear()
                continue
            try:
                if self._post(items[0]):
                    items[0].unlink(missing_ok=True)
                fails = 0
            except Exception as e:          # luồng gửi không được chết vì bất kỳ lỗi nào
                wait = BACKOFF_S[min(fails, len(BACKOFF_S) - 1)]
                fails += 1
                log.warning("Gửi thất bại (%s), còn %d sự kiện chờ, thử lại sau %ds", e, len(items), wait)
                self._stop.wait(wait)

    def _heartbeat_loop(self):
        ok_before = None                    # chỉ log khi trạng thái đổi, tránh spam mỗi 30 s
        while True:                         # gửi ngay khi khởi động rồi mới chờ heartbeat_s
            try:
                r = requests.post(f"{self.url}/api/heartbeat", headers=self.headers, timeout=5, json={
                    "device_id": self.device_id,
                    "uptime_s": int(time.time() - self.started),
                    "cpu_temp_c": _cpu_temp(),
                    "pending": self.pending(),
                    "firmware": firmware.version(),
                })
                ok, why = r.ok, f"HTTP {r.status_code}" + (" (sai api_key?)" if r.status_code == 401 else "")
            except requests.RequestException as e:
                ok, why = False, type(e).__name__
            if ok != ok_before:
                if ok:
                    log.info("Đã kết nối server %s", self.url)
                else:
                    log.warning("Không gửi được heartbeat tới %s: %s", self.url, why)
                ok_before = ok
            self._hb.wait(self.heartbeat_s)
            self._hb.clear()
            if self._stop.is_set():
                return

    def nudge_heartbeat(self):
        self._hb.set()

    def close(self):
        self._stop.set()
        self._wake.set()
        self._hb.set()


def _cpu_temp():
    try:
        return int(Path("/sys/class/thermal/thermal_zone0/temp").read_text()) / 1000
    except (OSError, ValueError):
        return None
