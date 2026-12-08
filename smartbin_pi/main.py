"""Thùng rác phân loại 4 ngăn — chương trình chính trên Raspberry Pi.

    python main.py                      # chạy thật (webcam USB + HC-SR04 + 2 servo PWM phần mềm (lgpio))
    python main.py --keyboard           # như trên, thêm Enter = kích hoạt nhận diện
    python main.py --bench              # chỉ webcam + model, không cần GPIO
    python main.py --mock --images DIR  # giả lập trên laptop: Enter = đặt/lấy vật, ảnh lấy từ DIR
"""
import argparse
import logging
import logging.handlers
import os
import signal
import sys
import threading
from pathlib import Path

from smartbin import ROOT, load_config, load_json
from smartbin.controller import Controller
from smartbin.decider import Decider
from smartbin.servo import PanTilt
from smartbin.servo import validate as validate_servo
from smartbin.uploader import Uploader


def setup_logging(data_dir, verbose):
    (data_dir / "logs").mkdir(parents=True, exist_ok=True)
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
        handlers=[logging.StreamHandler(sys.stdout),
                  # xoay vòng: app.log không phình mãi trên thẻ nhớ
                  logging.handlers.RotatingFileHandler(data_dir / "logs" / "app.log", maxBytes=2_000_000,
                                                       backupCount=3, encoding="utf-8")],
    )


def _on_sigterm(*_):
    signal.signal(signal.SIGTERM, signal.SIG_IGN)   # SIGTERM lần 2 không được cắt ngang lúc đưa servo về nghỉ
    raise KeyboardInterrupt        # systemctl stop gửi SIGTERM: đi qua khối finally để tắt đèn, đưa servo về nghỉ


def _keyboard_trigger(event):
    print(">>> Nhấn Enter để chụp + nhận diện ngay (như khi siêu âm phát hiện vật)")
    while True:
        try:
            input()
        except EOFError:
            return
        event.set()


def selftest(cfg):
    """Kiểm tra bản code mới chạy được trước khi chuyển hẳn sang (smartbin/firmware.py)."""
    from smartbin import controller, decider, fill, remote, scale, servo, uploader  # noqa: F401
    labels = ROOT / cfg["app"]["labels"]
    classes = load_json(cfg["app"]["labels"])["classes"] if labels.exists() else \
        sorted({c for b in cfg["bins"]["bins"] for c in b["classes"]})
    Decider(cfg["bins"], classes)
    validate_servo(cfg["hw"]["servo"], cfg["bins"]["bins"])
    print("selftest OK")


def start_fill(args, app, hw, ctl, servos, decider, fake_hx, uploader, log):
    """Cảm biến độ đầy thùng (HC-SR04 thứ 2). Không có pins.fill_trig thì bỏ qua."""
    fc = hw.get("fill")
    if not fc or hw["pins"].get("fill_trig") is None:
        return None
    from smartbin.fill import FakeFillSensor, FillMonitor
    fake = args.mock or args.bench
    try:
        if fake:
            sensor = FakeFillSensor(fc)
            b = decider.bins.get(fc["bin_id"])
            orig = servos.dump

            def dump(pan, tilt_dir):              # giả lập: thả vào thùng được giám sát thì rác cao thêm, nặng thêm
                orig(pan, tilt_dir)
                if b and (pan, tilt_dir) == (b["pan"], b["tilt_dir"]):
                    sensor.drop()
                    if fake_hx is not None:
                        import random
                        fake_hx.grams += random.choice([28, 35, 90, 120, 180, 260])
            servos.dump = dump
        else:
            from smartbin.hardware import UltrasonicSensor
            sensor = UltrasonicSensor(hw["pins"]["fill_trig"], hw["pins"]["fill_echo"], 1000)
        mon = FillMonitor(sensor, fc, *((app["server_url"], app["api_key"], app["device_id"]) if uploader else ()),
                          is_idle=lambda: ctl.state == "IDLE")
        if fake:
            r = mon.tracker.reset

            def reset():                          # giả lập: bấm "Đã đổ thùng" thì thùng giả cũng trống, cân về 0
                r()
                sensor.empty()
                if fake_hx is not None:
                    fake_hx.grams = 0
            mon.tracker.reset = reset
        log.info("Cảm biến độ đầy thùng %s: TRIG GPIO%s, ECHO GPIO%s", fc["bin_id"], hw["pins"]["fill_trig"],
                 hw["pins"]["fill_echo"])
        return mon
    except Exception as e:              # phụ: lỗi không được làm dừng thùng rác
        log.error("Không mở được cảm biến độ đầy, chạy tiếp không có: %s", e)
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--mock", action="store_true", help="giả lập cảm biến/servo/camera")
    ap.add_argument("--images", help="(mock) thư mục ảnh thay cho camera")
    ap.add_argument("--no-upload", action="store_true", help="không gửi lên web server")
    ap.add_argument("--keyboard", action="store_true", help="nhấn Enter để kích hoạt nhận diện (test, ngoài siêu âm)")
    ap.add_argument("--bench", action="store_true",
                    help="chỉ test nhận diện: webcam + model thật, KHÔNG cần siêu âm/servo/GPIO; nhấn Enter để chụp")
    ap.add_argument("--show-distance", action="store_true",
                    help="in khoảng cách siêu âm mỗi lần đọc (mặc định ~1 s/lần, hardware.json -> distance_log_s)")
    ap.add_argument("--no-scale", action="store_true", help="không đọc cân load cell")
    ap.add_argument("--no-remote", action="store_true",
                    help="không báo siêu âm lên web / không nhận cấu hình, lệnh thử servo từ web")
    ap.add_argument("--selftest", action="store_true",
                    help="chỉ nạp cấu hình + import module rồi thoát (dùng khi cập nhật firmware từ xa)")
    ap.add_argument("--config", default="config")
    ap.add_argument("-v", "--verbose", action="store_true")
    args = ap.parse_args()

    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")   # in tiếng Việt trên console Windows
    cfg = load_config(args.config)
    app, hw = cfg["app"], cfg["hw"]
    if args.selftest:
        return selftest(cfg)
    setup_logging(ROOT, args.verbose)
    log = logging.getLogger("main")

    model, labels = ROOT / app["model"], ROOT / app["labels"]
    remote_infer = app.get("inference", "local") == "server" and not args.mock
    clf = None
    if model.exists():
        try:
            from smartbin.classifier import Classifier
            clf = Classifier(model, labels, app["num_threads"])
            log.info("Model: %s", model.name)
        except Exception as e:
            if not remote_infer:
                raise
            log.warning("Không nạp được model trên Pi (%s): chỉ dùng server để nhận diện", e)
    if remote_infer:
        if not labels.exists():
            sys.exit(f"Thiếu {labels}: Pi vẫn cần labels.json để biết tên lớp")
        from smartbin.classifier import RemoteClassifier
        clf = RemoteClassifier(app["server_url"], app["api_key"], load_json(app["labels"])["classes"], fallback=clf)
        log.info("Nhận diện trên server %s%s", app["server_url"],
                 " (dự phòng: model trên Pi)" if clf.fallback else " (không có model dự phòng trên Pi)")
    elif clf is None and args.mock:
        from smartbin.classifier import RandomClassifier
        classes = load_json(app["labels"])["classes"] if labels.exists() else \
            ["battery", "biological", "cardboard", "clothes", "glass", "metal", "paper", "plastic", "shoes", "trash"]
        clf = RandomClassifier(classes)
        log.warning("Chưa có %s -> dùng bộ phân loại NGẪU NHIÊN để thử luồng", model)
    elif clf is None:
        sys.exit(f"Không thấy model {model}. Chép model_int8.tflite + labels.json từ Kaggle vào models/")

    if cfg["local"]:
        log.info("Dùng %d thông số chỉnh từ web (config/local.json, xoá file để về cấu hình gốc)",
                 len(cfg["local"]) - len(cfg["local_skipped"]))
    if cfg["local_skipped"]:
        log.warning("config/local.json: bỏ qua khoá không còn trong cấu hình gốc: %s", ", ".join(cfg["local_skipped"]))
    decider = Decider(cfg["bins"], clf.classes)
    try:
        validate_servo(hw["servo"], cfg["bins"]["bins"])
    except SystemExit as e:
        if cfg["local"]:
            raise SystemExit(f"{e}\n(có thể do config/local.json: sửa hoặc xoá file này)") from None
        raise

    fake_io = args.mock or args.bench
    if fake_io:
        hw = {**hw, **{k: min(v, 300) for k, v in hw.items() if k.endswith("_ms")}}   # chạy nhanh hơn khi giả lập
    servos = PanTilt(hw["pins"], hw["servo"], mock=fake_io)
    sc = hw["servo"]
    # chu trình khởi động thả vào thùng 1 (lỡ trên khay còn vật thì vào đó)
    warm = decider.bins[1]
    log.info("Servo khởi động: về nghỉ (ngang %s°, dọc %s°), chạy thử 1 lượt vào thùng %s rồi về nghỉ",
             sc["pan_rest"], sc["tilt_rest"], warm["id"])
    servos.startup(warm["pan"], warm["tilt_dir"])   # trước khi mở webcam: servo không phải chia nguồn với webcam
    door = None
    if args.mock:
        from smartbin.mock import MockCamera, MockIndicators, MockSensor, attach_mock_servo
        sensor = MockSensor(hw["trigger_cm"])
        camera = MockCamera(args.images)
        ind = MockIndicators()
        attach_mock_servo(servos, sensor)
    elif args.bench:
        from smartbin.camera import UsbCamera
        from smartbin.mock import MockIndicators, NullSensor, attach_mock_servo
        sensor = NullSensor()
        camera = UsbCamera(app["camera_index"], app["camera_width"], app["camera_height"])
        ind = MockIndicators()       # servo/đèn/còi chỉ in ra màn hình
        attach_mock_servo(servos, sensor)
        log.warning("Chế độ --bench: không dùng siêu âm/servo, chỉ nhận diện bằng webcam")
    else:
        from smartbin.camera import UsbCamera
        from smartbin.hardware import DoorSwitch, Indicators, UltrasonicSensor
        sensor = UltrasonicSensor(hw["pins"]["trig"], hw["pins"]["echo"], hw.get("distance_window_ms"),
                                  hw.get("lost_as_object", False))
        camera = UsbCamera(app["camera_index"], app["camera_width"], app["camera_height"])
        ind = Indicators(hw["pins"])
        if hw["pins"].get("door") is not None:
            door = DoorSwitch(hw["pins"]["door"])
            log.info("Công tắc cửa hông: GPIO%s", hw["pins"]["door"])

    uploader = None if args.no_upload else \
        Uploader(app["server_url"], app["api_key"], app["device_id"], ROOT / "queue", app["heartbeat_s"])

    streamer = None
    sc = app.get("stream", {})
    if uploader and sc.get("enabled", True) and hasattr(camera, "latest"):
        from smartbin.streamer import Streamer
        streamer = Streamer(app["server_url"], app["api_key"], app["device_id"], camera,
                            sc.get("fps", 5), sc.get("width", 480), sc.get("quality", 70))

    scale = hx = None
    if hw["pins"].get("hx711_dt") is not None and not args.no_scale:
        from smartbin.scale import FakeHx711, Hx711, Scale
        try:
            hx = FakeHx711() if fake_io else Hx711(hw["pins"]["hx711_dt"], hw["pins"]["hx711_sck"])
            scale = Scale(hx, *((app["server_url"], app["api_key"], app["device_id"]) if uploader else ()),
                          filt=hw.get("scale_filter"))
            log.info("Cân HX711: DT GPIO%s, SCK GPIO%s", hw["pins"]["hx711_dt"], hw["pins"]["hx711_sck"])
        except SystemExit as e:          # cân là phụ: lỗi cân không được làm dừng thùng rác
            log.error("Không mở được cân, chạy tiếp không có cân: %s", e)

    ctl = Controller(app, hw, sensor, camera, clf, decider, servos, ind, uploader, ROOT, door)
    fill = start_fill(args, app, hw, ctl, servos, decider, hx if fake_io else None, uploader, log)
    if uploader:
        from smartbin import firmware
        from smartbin.firmware_report import FirmwareReporter
        reporter = FirmwareReporter(app["server_url"], app["api_key"], app["device_id"])
        ctl.on_update = lambda c: firmware.update(c.get("ref"), reporter.report)
    if args.show_distance:
        ctl.distance_log_s = hw["poll_ms"] / 1000
    remote = None
    if not (args.no_upload or args.no_remote):
        from smartbin.remote import Remote
        remote = Remote(app["server_url"], app["api_key"], app["device_id"], sensor, hw["servo"], ctl.hw,
                        decider, args.config,
                        on_command=lambda c: scale.command(c) if scale and str(c.get("cmd", "")).startswith("scale_")
                        else ctl.command(c))
    if (args.keyboard or args.bench) and not args.mock:   # --mock đã dùng Enter để đặt/lấy vật
        threading.Thread(target=_keyboard_trigger, args=(ctl.manual,), daemon=True, name="keys").start()
    signal.signal(signal.SIGTERM, _on_sigterm)
    from smartbin.firmware import RestartRequested
    restart = False
    try:
        ctl.run()
    except KeyboardInterrupt:
        log.info("Dừng.")
    except RestartRequested:
        log.info("Cập nhật firmware xong, khởi động lại chương trình")
        restart = True
    finally:
        # servo đóng trước: về vị trí nghỉ rồi ngắt xung
        for x in (servos, remote, streamer, scale, fill, uploader, camera, ind, door, sensor):
            if x:
                try:
                    x.close()
                except Exception:       # một thiết bị lỗi khi đóng không được làm bỏ qua các thiết bị còn lại
                    log.exception("Lỗi khi đóng %s", type(x).__name__)
    if restart:
        logging.shutdown()
        os.execv(sys.executable, [sys.executable, *sys.argv])     # cùng PID: systemd vẫn coi là đang chạy


if __name__ == "__main__":
    main()
