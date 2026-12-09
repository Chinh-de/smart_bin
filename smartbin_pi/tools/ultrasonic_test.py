"""Kiểm tra 2 cảm biến siêu âm HC-SR04 (chân lấy từ config/hardware.json, giống main.py).

    python tools/ultrasonic_test.py        # menu: 1 = khay, 2 = độ đầy
    python tools/ultrasonic_test.py 1      # đo thẳng cảm biến 1
    python tools/ultrasonic_test.py 2      # đo thẳng cảm biến 2

Lựa chọn:
    1  cảm biến KHAY      TRIG = pins.trig      (GPIO23, chân 16)  ECHO = pins.echo      (GPIO24, chân 18)
    2  cảm biến ĐỘ ĐẦY    TRIG = pins.fill_trig (GPIO17, chân 11)  ECHO = pins.fill_echo (GPIO22, chân 15)

Nguồn cả 2: VCC -> chân 2 (5V), GND -> chân 6 (GND). Ctrl+C để dừng.
"""
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SENSORS = {"1": ("KHAY", "trig", "echo"), "2": ("ĐỘ ĐẦY", "fill_trig", "fill_echo")}


def measure(choice, pins):
    from gpiozero import DistanceSensor, Device
    from gpiozero.exc import DistanceSensorNoEcho
    from gpiozero.pins.lgpio import LGPIOFactory
    import warnings

    name, kt, ke = SENSORS[choice]
    trig, echo = pins[kt], pins[ke]
    warnings.simplefilter("ignore", DistanceSensorNoEcho)
    Device.pin_factory = LGPIOFactory()
    s = DistanceSensor(echo=echo, trigger=trig, max_distance=2.0, queue_len=5, partial=True)
    print(f"Cảm biến {choice} ({name}): TRIG GPIO{trig}, ECHO GPIO{echo}. Ctrl+C để dừng.\n")
    try:
        while True:
            time.sleep(0.3)
            d = s.distance
            if d is None:
                print("  không có vang (kiểm tra dây / nguồn 5V)")
            else:
                cm = d * 100
                bar = "#" * min(60, int(cm / 2))
                print(f"  {cm:6.1f} cm  {bar}")
    except KeyboardInterrupt:
        print("\nDừng.")
    finally:
        s.close()


def main():
    hw = json.loads((ROOT / "config" / "hardware.json").read_text(encoding="utf-8"))
    pins = hw["pins"]
    choice = sys.argv[1] if len(sys.argv) > 1 else ""
    while choice not in SENSORS:
        choice = input("Chọn cảm biến  1 = khay  2 = độ đầy  (q = thoát): ").strip()
        if choice == "q":
            return
    measure(choice, pins)


if __name__ == "__main__":
    main()
