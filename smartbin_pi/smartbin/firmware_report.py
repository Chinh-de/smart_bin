"""Gửi tiến trình cập nhật firmware lên web server (POST /api/firmware/<device_id>/status)."""
import logging
import time

import requests

log = logging.getLogger(__name__)


class FirmwareReporter:
    def __init__(self, server_url, api_key, device_id):
        self.url = f"{server_url.rstrip('/')}/api/firmware/{device_id}/status"
        self.headers = {"X-API-Key": api_key}

    def report(self, step, ok, text):
        """ok: True xong bước, False lỗi, None đang chạy."""
        (log.info if ok is not False else log.warning)("Firmware [%s] %s", step, text)
        try:
            requests.post(self.url, headers=self.headers, timeout=5,
                          json={"step": step, "ok": ok, "text": text, "ts": time.time()})
        except requests.RequestException:
            pass          # mất mạng giữa lúc cập nhật: vẫn cập nhật tiếp, log trên Pi còn đủ
