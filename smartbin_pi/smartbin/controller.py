"""Máy trạng thái: phát hiện vật -> chụp -> phân loại -> xoay + lật khay vào thùng -> kiểm tra khay trống
-> ghi log + gửi server.

    IDLE ──(vật < trigger_cm, yên stable_ms | phím Enter)──> SETTLE ─> CAPTURE ─> CLASSIFY ─> DROP ─> CHECK
      ^                                                                                               │
      └──────────────── COOLDOWN <── LOG <── (khay trống: BIN | còn vật sau 2 lần lật: ERROR) <────────┘
    Cửa hông mở (nếu có công tắc): DOOR, bỏ qua trigger, servo ngắt xung, chờ đóng cửa."""
import csv
import json
import logging
import queue
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path

import cv2

from smartbin.background import crop_box, find_object
from smartbin.servo import RESEAT_DEG

log = logging.getLogger(__name__)

CSV_FIELDS = ["timestamp", "event_id", "result", "bin_id", "bin_name", "top_class", "top_prob",
              "top3", "uncertain", "distance_cm", "inference_ms", "total_ms", "image"]
DROP_ATTEMPTS = 2       # rác chưa rơi hết thì lật lại 1 lần, vẫn còn -> báo lỗi kẹt
BG_CYCLE_S = 30         # khay trống liên tục ngần này giây thì thay ảnh nền (lấy khung ở giữa chu kỳ)
BG_AFTER_MOVE_S = 5     # khay vừa chuyển động: chờ hết lắc rồi mới chụp lại nền


class Controller:
    def __init__(self, app_cfg, hw, sensor, camera, classifier, decider, servos, ind, uploader, data_dir,
                 door=None):
        self.app, self.hw = app_cfg, hw
        self.sensor, self.camera, self.clf, self.decider = sensor, camera, classifier, decider
        self.servos, self.ind, self.up, self.door = servos, ind, uploader, door
        self.data = Path(data_dir)
        self.csv_path = self.data / "logs" / "events.csv"
        self.csv_path.parent.mkdir(parents=True, exist_ok=True)
        self.model_name = Path(app_cfg["model"]).name
        self.state = "IDLE"
        self._distance_log_s = None       # --show-distance ghi đè; không thì đọc hw (web chỉnh được lúc chạy)
        self.manual = threading.Event()   # phím Enter (main.py --keyboard): chạy như khi siêu âm phát hiện vật
        self.commands = queue.Queue()     # lệnh thử servo từ web (smartbin/remote.py), chạy lúc đang chờ vật
        self.bg, self.bg_t = None, 0.0    # ảnh nền khay trống (_grab_bg) và lúc chụp
        self.bg_due = 0.0                 # != 0: khay vừa chuyển động, tới lúc này thì chụp lại nền
        self._bg_since, self._bg_seen, self._bg_mid = 0.0, 0.0, None
        self.hand_s = None                # lượt này tay ở trong khay bao lâu (chỉ chế độ tay)
        self.on_update = None             # lệnh cập nhật firmware từ web: main.py gán (smartbin/firmware.py)

    # ---------- tiện ích ----------
    @property
    def distance_log_s(self):
        """In giá trị siêu âm định kỳ khi chờ vật (0 = tắt); --show-distance in mỗi lần đọc."""
        return self._distance_log_s if self._distance_log_s is not None else self.hw.get("distance_log_s", 1.0)

    @distance_log_s.setter
    def distance_log_s(self, v):
        self._distance_log_s = v

    def _grab_bg(self):
        """Gọi mỗi vòng chờ khi khay trống. Chưa có nền, hoặc khay vừa chuyển động xong BG_AFTER_MOVE_S: chụp luôn.
        Còn lại: trống liên tục BG_CYCLE_S thì lấy khung chụp GIỮA chu kỳ làm nền, hai đầu không dính tay."""
        now = time.time()
        if now - self._bg_seen > 1.0:          # vừa bị ngắt (tay vào, chạy servo...): đếm lại chu kỳ
            self._bg_since, self._bg_mid = now, None
        self._bg_seen = now
        if now < self.bg_due:
            return
        age = now - self._bg_since
        first = self.bg is None or self.bg_due > 0
        if not first and (self._bg_mid is not None or age < BG_CYCLE_S / 2) and age < BG_CYCLE_S:
            return
        got = getattr(self.camera, "latest", lambda: None)()
        if got is None:
            return
        if first:
            self.bg, self.bg_t, self.bg_due = got[1], now, 0.0
        elif age >= BG_CYCLE_S:
            if self._bg_mid is not None:
                self.bg, self.bg_t = self._bg_mid
        else:
            self._bg_mid = (got[1], now)
            return
        self._bg_since, self._bg_mid = now, None

    def _bg_moved(self):
        """Khay vừa chuyển động: về nghỉ lệch góc đôi chút nên chụp lại nền sau khi hết lắc."""
        self.bg_due = time.time() + BG_AFTER_MOVE_S

    def _set(self, state):
        self.state = state
        log.debug("-> %s", state)

    def _sleep_ms(self, key):
        time.sleep(self.hw[key] / 1000)

    def _occupied(self):
        return self.sensor.distance_cm() < self.hw["trigger_cm"]

    def _clear(self):
        return self.sensor.distance_cm() > self.hw["clear_cm"]

    def _sensor_detail(self, window_s=1.0):
        """Các lần ping thô gần đây (chỉ cảm biến thật có), để log thấy cả lần đo hỏng."""
        f = getattr(self.sensor, "detail", None)
        return f" | {f(window_s)}" if f else ""

    def _door_open(self):
        return self.door is not None and self.door.is_open()

    def _wait(self, cond, hold_s):
        """Chờ cond() đúng liên tục hold_s giây."""
        since = None
        while True:
            if cond():
                since = since or time.time()
                if time.time() - since >= hold_s:
                    return
            else:
                since = None
            self._sleep_ms("poll_ms")

    def _wait_door_closed(self):
        if not self._door_open():
            return
        prev = self.state
        self._set("DOOR")
        log.warning("Cửa hông đang mở -> tạm dừng, chờ đóng cửa")
        self.ind.door_open(True)
        try:
            self._wait(lambda: not self._door_open(), 1.0)
        finally:
            self.ind.door_open(False)
        log.info("Đã đóng cửa, chạy tiếp")
        self._set(prev)

    def _wait_trigger(self):
        """Chờ có rác trên khay (theo trigger_mode), hoặc có phím bấm. Cửa mở thì không nhận."""
        if self.hw.get("trigger_mode", "hand") == "hand":
            return self._wait_hand()
        return self._wait_object()

    COMMAND_MAX_AGE_S = 15

    def command(self, cmd):
        """Nhận lệnh từ web (luồng khác): {"cmd": "bin", "bin": 2} hoặc {"cmd": "home"}."""
        self.commands.put((time.time(), cmd))

    def _run_commands(self):
        """Chạy lệnh thử servo đang chờ. Chỉ gọi lúc đang chờ vật (khay trống, servo đứng yên).
        Trả True nếu có chạy lệnh (vòng chờ nên bắt đầu đếm lại)."""
        ran = False
        while True:
            try:
                t, cmd = self.commands.get_nowait()
            except queue.Empty:
                return ran
            if time.time() - t > self.COMMAND_MAX_AGE_S:
                log.warning("Bỏ lệnh từ web quá cũ: %s", cmd)
                continue
            if self._door_open():
                log.warning("Cửa hông đang mở, bỏ lệnh từ web: %s", cmd)
                continue
            prev = self.state
            self._set("TEST")
            try:
                if cmd.get("cmd") == "bin" and cmd.get("bin") in self.decider.bins:
                    b = self.decider.bins[cmd["bin"]]
                    log.info("Web: thử thả vào thùng %s %s (ngang %s°, lật %+d)", b["id"], b["name"], b["pan"],
                             b["tilt_dir"])
                    self.servos.dump(b["pan"], b["tilt_dir"])
                elif cmd.get("cmd") == "update" and self.on_update:
                    log.info("Web: cập nhật firmware -> %s", cmd.get("ref"))
                    self.on_update(cmd)          # thành công thì raise RestartRequested (đi thẳng ra main.py)
                elif cmd.get("cmd") == "home":
                    log.info("Web: về vị trí nghỉ (lùi ra %s° rồi quay mượt về từng servo)", RESEAT_DEG)
                    self.servos.home(reseat=True)
                else:
                    log.warning("Lệnh từ web không hợp lệ: %s", cmd)
                    continue
                self._bg_moved()
                log.info("Web: xong lệnh")
                ran = True
            except Exception:
                log.exception("Lỗi khi chạy lệnh từ web %s", cmd)
            finally:
                self._set(prev)

    def _poll_common(self, state):
        """Phần chung mỗi vòng chờ: cửa mở / phím bấm. Trả True nếu phím bấm (bắt đầu nhận diện ngay)."""
        if self._door_open():
            self._wait_door_closed()
            self.manual.clear()
            state.clear()
            return False
        if "hand_since" not in state and self._run_commands():   # tay đang trong khay thì không chạy servo
            state.clear()          # số đo lúc servo chạy thử không tính, đếm lại từ đầu
            return False
        if self.manual.is_set():
            self.manual.clear()
            log.info("Kích hoạt bằng phím bấm")
            return True
        return False

    def _log_distance(self, d, label, state):
        now = time.time()
        if self.distance_log_s > 0 and now - state.get("last_print", 0.0) >= self.distance_log_s:
            log.info("Siêu âm KHAY: %.1f cm (%s)%s", d, label, self._sensor_detail(max(self.distance_log_s, 0.5)))
            state["last_print"] = now

    def _wait_hand(self):
        """trigger_mode "hand": vật nhỏ, siêu âm không thấy vật mà chỉ thấy TAY lúc đặt vật vào.

            chờ tay ──(< trigger_cm)──> tay trong khay ──(> clear_cm liên tục stable_ms)──> NHẬN DIỆN
                                              └──(sau near_hold_ms vẫn chưa > clear_cm: vật đủ to, siêu âm thấy)──┘
        Khi tay ở trong: các lần đọc xa ngắn hơn stable_ms (tay di chuyển, đọc hụt) không tính là đã rút tay.
        Đọc trong khoảng trigger_cm..clear_cm: chưa chắc tay đã ra, chưa tính."""
        trig, clear = self.hw["trigger_cm"], self.hw["clear_cm"]
        release = self.hw["stable_ms"] / 1000
        near_hold = self.hw.get("near_hold_ms", 3000) / 1000
        log.info("Chờ tay đặt vật: siêu âm < %s cm, rồi rút tay ra (> %s cm liên tục %.1fs) -> nhận diện "
                 "(đang đo %.1f cm%s)", trig, clear, release, self.sensor.distance_cm(), self._sensor_detail())
        st = {}       # hand_since: lúc thấy tay; far_since: lúc bắt đầu đọc xa (tay rút ra)
        while True:
            if self._poll_common(st):
                return
            d = self.sensor.distance_cm()
            count = getattr(self.sensor, "near_pings", None)        # cảm biến giả không có: dùng trung vị
            k = self.hw.get("hand_pings", 3)
            near, far = count(trig) >= k if count and k else d < trig, d > clear
            now = time.time()
            if "hand_since" not in st:
                if far and not near:
                    self._grab_bg()
                self._log_distance(d, "chờ tay" + (", GẦN" if near else ""), st)
                if near:
                    st["hand_since"] = now
                    st.pop("far_since", None)
                    log.info("Siêu âm KHAY: %.1f cm -> có tay/vật trong khay, chờ rút tay ra%s", d, self._sensor_detail())
            else:
                self._log_distance(d, "tay trong khay" if not far else "tay đã ra?", st)
                if far:
                    st.setdefault("far_since", now)
                    if now - st["far_since"] >= release:
                        log.info("Siêu âm KHAY: %.1f cm liên tục %.1fs -> đã rút tay (tay ở trong %.1fs) -> bắt đầu "
                                 "nhận diện%s", d, release, st["far_since"] - st["hand_since"], self._sensor_detail())
                        self.hand_s = st["far_since"] - st["hand_since"]
                        return
                else:
                    if "far_since" in st:
                        log.debug("Siêu âm KHAY: %.1f cm -> tay vẫn còn (đọc xa %.2fs, chưa đủ)", d, now - st.pop("far_since"))
                    if near_hold > 0 and now - st["hand_since"] >= near_hold:
                        log.info("Siêu âm KHAY: vẫn %.1f cm (chưa > %s cm) sau %.1fs -> có vật nằm trên khay -> bắt đầu "
                                 "nhận diện%s", d, clear, near_hold, self._sensor_detail())
                        return
            self._sleep_ms("poll_ms")

    def _wait_object(self):
        """trigger_mode "object": chờ vật nằm yên stable_ms trước siêu âm (vật đủ to để siêu âm thấy).

        HC-SR04 hay mất tiếng vang (vật nhỏ, mặt nghiêng, vật mềm) và đọc vọt lên vài chục cm dù vật vẫn
        nằm đó: các lần đọc xa ngắn hơn miss_ms được bỏ qua, không làm đếm lại thời gian ổn định."""
        hold, miss = self.hw["stable_ms"] / 1000, self.hw.get("miss_ms", 400) / 1000
        since, last_near, was_near, last_print = None, 0.0, False, 0.0
        trigger = self.hw["trigger_cm"]
        log.info("Chờ vật: siêu âm < %s cm, yên %.1fs (đang đo %.1f cm%s)", trigger, hold,
                 self.sensor.distance_cm(), self._sensor_detail())
        while True:
            if self._door_open():
                self._wait_door_closed()
                self.manual.clear()
                since, was_near = None, False
                continue
            if since is None and self._run_commands():         # có vật trên khay thì không chạy servo
                since, was_near = None, False
                continue
            if self.manual.is_set():
                self.manual.clear()
                log.info("Kích hoạt bằng phím bấm")
                return
            d = self.sensor.distance_cm()
            near = d < trigger
            now = time.time()
            if since is None and d > self.hw["clear_cm"]:
                self._grab_bg()
            if self.distance_log_s > 0 and now - last_print >= self.distance_log_s:
                log.info("Siêu âm KHAY: %.1f cm (%s, ngưỡng < %s)%s", d, "GẦN" if near else "xa", trigger,
                         self._sensor_detail(max(self.distance_log_s, 0.5)))
                last_print = now
            if near:
                last_near = now
                if since is None:
                    since = now
                    log.info("Siêu âm KHAY: %.1f cm -> có vật (< %s cm), chờ ổn định %.1fs%s", d, trigger, hold,
                             self._sensor_detail())
                if now - since >= hold:
                    log.info("Siêu âm KHAY: vật ổn định ở %.1f cm -> bắt đầu nhận diện", d)
                    return
            elif since is not None:
                if now - last_near > miss:     # xa liên tục quá miss_ms: vật thật sự đã rời đi
                    log.info("Siêu âm KHAY: %.1f cm -> vật rời đi trước khi ổn định%s", d, self._sensor_detail())
                    since = None
                elif was_near:
                    log.debug("Siêu âm KHAY: %.1f cm (đọc hụt, bỏ qua)", d)
            was_near = near
            self._sleep_ms("poll_ms")

    # ---------- vòng chính ----------
    def run(self):
        if not self.servos.ready:       # main.py đã đưa servo về nghỉ trước khi mở webcam
            self.servos.startup()
        log.info("Sẵn sàng. Ngưỡng phát hiện < %s cm", self.hw["trigger_cm"])
        while True:
            self._set("IDLE")
            self.manual.clear()          # phím bấm lúc đang xử lý bị bỏ, không dồn thành lượt sau
            self.hand_s = None
            self._wait_trigger()
            try:
                self.process_one()
            except Exception:
                log.exception("Lỗi khi xử lý vật")
                try:
                    self.servos.home()          # không để khay kẹt giữa chừng
                except Exception:
                    log.exception("Không đưa được servo về vị trí nghỉ")
                self._error_until_clear()
            self._set("COOLDOWN")
            self._sleep_ms("cooldown_ms")

    def process_one(self):
        t0 = time.time()
        self._set("SETTLE")
        self._sleep_ms("settle_ms")

        self._set("CAPTURE")
        frames = self.camera.capture(self.app["n_frames"], self.app["frame_interval_ms"])
        distance = round(self.sensor.distance_cm(), 1)
        log.info("Khoảng cách lúc chụp: %s cm%s", distance, self._sensor_detail())
        self._save_bg_pair(frames[len(frames) // 2])
        frames = self._use_bg(frames)
        if frames is None:
            return

        self._set("CLASSIFY")
        probs, inf_ms = self.clf.predict(frames)
        d = self.decider.decide(probs)
        log.info("Nhận diện: %s", ", ".join(f"{c} {p:.2f}" for c, p in d.top3))

        result, message = self._drop(d), d.message
        self._bg_moved()
        if result == "ERROR":
            message = f"Rác kẹt trên khay sau {DROP_ATTEMPTS} lần lật (định thả vào thùng {d.bin_id})"

        self._set("LOG")
        try:
            self._log_event(d, result, message, frames[len(frames) // 2], distance, inf_ms,
                            (time.time() - t0) * 1000)
        except Exception:
            # vật đã xử lý xong; lỗi ghi log (đầy thẻ nhớ...) không phải lỗi cơ khí nên không bật báo lỗi
            log.exception("Không ghi được sự kiện")

        if result == "BIN":
            self.ind.ok_blink()
        else:
            log.error(message)
            self._error_until_clear()

    def _use_bg(self, frames):
        """Dùng ảnh nền: hw.bg_skip bỏ lượt nghi báo nhầm (trả None), hw.bg_crop cắt quanh vật nhỏ.
        Lỗi ở đây không được làm hỏng việc nhận diện."""
        skip, crop = self.hw.get("bg_skip", 0), self.hw.get("bg_crop", 1)
        if self.bg is None or not (skip or crop):
            return frames
        try:
            mid = frames[len(frames) // 2]
            box = find_object(self.bg, mid)
            if box is None:
                short = self.hand_s is not None and self.hand_s < self.hw.get("bg_hand_ms", 400) / 1000
                if skip and short:
                    log.info("Khay trống theo ảnh nền, tay chỉ chớp %.1fs -> coi là siêu âm báo nhầm, bỏ qua", self.hand_s)
                    return None
                return frames
            c = crop_box(mid.shape, box) if crop else None
            if c is None:
                return frames
            x, y, side = c
            log.info("Vật nhỏ -> cắt ô %dx%d tại (%d, %d) để nhận diện", side, side, x, y)
            return [f[y:y + side, x:x + side] for f in frames]
        except Exception:
            log.exception("Lỗi so ảnh nền, nhận diện cả khung")
            return frames

    def _save_bg_pair(self, obj):
        """Lưu cặp ảnh nền (khay trống ngay trước) + ảnh có vật, đủ độ phân giải, vào bg_pairs/ để thử các cách
        tách nền. Tên: <ngày_giờ>_<tuổi nền, giây>s_bg.jpg / _obj.jpg. Lỗi ghi ảnh không ảnh hưởng lượt chạy."""
        bg, t = self.bg, self.bg_t
        if bg is None:
            log.info("Chưa có ảnh nền khay trống (bỏ qua lưu cặp ảnh)")
            return
        try:
            d = self.data / "bg_pairs"
            d.mkdir(parents=True, exist_ok=True)
            stem = f"{datetime.now():%Y%m%d_%H%M%S}_{time.time() - t:.0f}s"
            for name, img in (("bg", bg), ("obj", obj)):
                ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 92])
                if ok:
                    buf.tofile(str(d / f"{stem}_{name}.jpg"))
            log.info("Đã lưu cặp ảnh nền/vật: bg_pairs/%s", stem)
        except Exception:
            log.exception("Không lưu được cặp ảnh nền")

    def _drop(self, d):
        b = d.bin
        for attempt in range(1, DROP_ATTEMPTS + 1):
            self._wait_door_closed()     # không lật khay khi tay đang ở trong thùng
            self._set("DROP")
            log.info("-> thùng %s %s (ngang %s°, lật %+d)%s%s", b["id"], b["name"], b["pan"], b["tilt_dir"],
                     f" [{d.message}]" if d.message else "", f" (lần {attempt})" if attempt > 1 else "")
            self.servos.dump(b["pan"], b["tilt_dir"])

            self._set("CHECK")
            self._sleep_ms("check_ms")   # chờ siêu âm có số đo mới sau khi khay về nghỉ
            dist = self.sensor.distance_cm()
            if dist >= self.hw["trigger_cm"]:
                log.info("Kiểm tra khay: %.1f cm -> trống%s", dist, self._sensor_detail())
                return "BIN"
            log.warning("Sau khi lật vẫn còn vật trên khay (%.1f cm%s)", dist, self._sensor_detail())
        return "ERROR"

    def _error_until_clear(self):
        """Báo lỗi tới khi khay trống liên tục error_clear_s (người lấy vật ra)."""
        self._set("ERROR")
        self.ind.error(True)
        try:
            self._wait(self._clear, self.hw["error_clear_s"])
        finally:
            self.ind.error(False)

    # ---------- log ----------
    def _log_event(self, d, result, message, frame, distance, inf_ms, total_ms):
        event_id = uuid.uuid4().hex
        ts = datetime.now().astimezone().isoformat(timespec="seconds")

        img_dir = self.data / "captures" / d.top_class
        img_dir.mkdir(parents=True, exist_ok=True)
        img_path = img_dir / f"{event_id}.jpg"
        w = self.app["save_image_width"]
        if frame.shape[1] > w:
            frame = cv2.resize(frame, (w, round(frame.shape[0] * w / frame.shape[1])), interpolation=cv2.INTER_AREA)
        ok, buf = cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, 90])
        if ok:
            buf.tofile(str(img_path))

        dropped = result == "BIN"
        meta = {
            "event_id": event_id, "device_id": self.app["device_id"], "timestamp": ts,
            "result": result, "bin_id": d.bin_id if dropped else None,
            "bin_name": d.bin_name if dropped else None, "message": message,
            "top_class": d.top_class, "top_prob": d.top_prob, "top3": d.top3,
            "bin_probs": d.bin_probs, "uncertain": d.uncertain,
            "distance_cm": distance, "inference_ms": round(inf_ms, 1), "total_ms": round(total_ms),
            "model": self.model_name,
        }

        new = not self.csv_path.exists()
        with open(self.csv_path, "a", newline="", encoding="utf-8") as f:
            wr = csv.DictWriter(f, CSV_FIELDS, extrasaction="ignore")
            if new:
                wr.writeheader()
            wr.writerow({**meta, "top3": json.dumps(d.top3), "image": str(img_path)})

        if self.up:
            self.up.submit(meta, img_path)
        log.info("Đã ghi sự kiện %s (%s, %.0f ms)", event_id[:8], result, total_ms)
