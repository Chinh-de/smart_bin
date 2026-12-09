# Nối dây Smartbin: không dùng nguồn riêng (mọi thứ lấy điện từ Pi)

## Chọn phương án

| Phương án | Dùng khi | Xem |
|---|---|---|
| **v1: dùng bản mạch chia nguồn** | Lắp thêm được 1 bản mạch, muốn dễ sửa, thay linh kiện | mục 6 và hình v1 |
| **v2: không dùng bản mạch**, nối thẳng dây đồng (xoắn + hàn hoặc cút Wago) | Muốn tiếp xúc chắc nhất, ít điểm nối | mục 2–5 và hình v2 |

Cả 2 phương án dùng **cùng chân Pi** và cùng cách nối linh kiện, chỉ khác cách gộp dây nguồn.

### Hình v1: dùng bản mạch chia nguồn

![Sơ đồ v1](so_do_noi_day_khong_nguon_rieng_v1.png)

Bản vẽ gốc: [so_do_noi_day_khong_nguon_rieng_v1.svg](so_do_noi_day_khong_nguon_rieng_v1.svg)

### Hình v2: không dùng bản mạch, nối thẳng dây đồng

![Sơ đồ v2](so_do_noi_day_khong_nguon_rieng.png)

Bản vẽ gốc: [so_do_noi_day_khong_nguon_rieng.svg](so_do_noi_day_khong_nguon_rieng.svg)

---

Dùng khi chưa có nguồn 5V riêng cho servo. Bản đầy đủ (có nguồn riêng, bản mạch) xem [NOI_DAY.md](NOI_DAY.md).
Chân GPIO theo `config/hardware.json` của nhánh final. Đèn buồng chụp đã bỏ, GPIO27 để trống.

"Chân" = số chân vật lý trên header 40 chân (1–40). "GPIO" = số BCM dùng trong code.

## 1. Nguồn

- Toàn bộ servo, cảm biến, quạt đều ăn từ cục sạc của Pi, nên **cục sạc phải tốt**: loại chính hãng 5,1V 3A, dây USB‑C ngắn.
  Sạc điện thoại thường hay sụt áp khi servo quay, làm Pi khởi động lại hoặc rớt Wi‑Fi.
- Pi 4 chỉ có 2 chân 5V (chân 2 và 4), cả hai cùng đường điện với cổng USB‑C:
  - Chân 4 (5V) + chân 6 (GND): quạt.
  - Chân 2 (5V): servo + 2 cảm biến siêu âm.
- Mỗi servo gắn 1 tụ 1000µF để đỡ dòng lúc servo giật, giảm sụt áp cho Pi.

## 2. v2: mối nối nguồn (nối thẳng dây đồng, không bản mạch)

Mỗi mối nối = các dây chụm lại, xoắn chặt, hàn thiếc, bọc co nhiệt (hoặc kẹp bằng cút Wago 221).

| Mối nối | Gồm các dây |
|---|---|
| **M: 5V** | Pi chân 2, Servo A đỏ, Servo B đỏ, SR04 khay VCC, SR04 độ đầy VCC |
| **G1: GND phía servo** | Servo A nâu, Servo B nâu, Pi chân 34, Pi chân 39 |
| **G2: GND phía cảm biến** | SR04 khay GND, SR04 độ đầy GND, Pi chân 14, Pi chân 20 |

```
 Pi chân 2 ──────┐               Servo A nâu ──┐
 Servo A đỏ ─────┤               Servo B nâu ──┼── G1
 Servo B đỏ ─────┼── M (5V)      Pi chân 34  ──┤
 SR04 khay VCC ──┤               Pi chân 39  ──┘
 SR04 đầy VCC ───┘
                                 SR04 khay GND ──┐
                                 SR04 đầy GND ───┼── G2
                                 Pi chân 14  ────┤
                                 Pi chân 20  ────┘
```

- Phía Pi không hàn thẳng vào chân header: cắt đôi dây jumper Dupont, giữ đầu cái cắm vào Pi, hàn phần dây vào mối nối.
- G1 và G2 thông nhau qua GND của Pi, không cần dây nối giữa hai mối.

## 3. Bảng nối từng linh kiện

### Servo (SG90)

| Dây | Servo A (xoay ngang) | Servo B (lật khay) |
|---|---|---|
| Đỏ (+) | mối M | mối M |
| Nâu (−) | mối G1 | mối G1 |
| Cam (tín hiệu) | Pi chân 32 · GPIO12 | Pi chân 33 · GPIO13 |

**Tụ 1000µF** (số volt in trên tụ ≥ 10V): hàn thẳng vào dây đỏ và nâu của mỗi servo, sát đầu cắm servo.
Chân dài/+ vào dây đỏ, vạch − vào dây nâu. **Cắm ngược cực có thể phồng hoặc nổ.** Bọc co nhiệt từng chân tụ.

### HC‑SR04

| Chân | SR04 khay | SR04 độ đầy |
|---|---|---|
| VCC | mối M | mối M |
| GND | mối G2 | mối G2 |
| TRIG | Pi chân 16 · GPIO23 | Pi chân 11 · GPIO17 |
| ECHO | qua cầu chia áp → Pi chân 18 · GPIO24 | qua cầu chia áp → Pi chân 15 · GPIO22 |

Cầu chia áp làm ngay ở đầu cảm biến (ECHO ra 5V, GPIO chỉ chịu 3.3V):

```
 ECHO ── 1kΩ ──┬──────── dây về GPIO
               │
              2kΩ
               │
 GND của chính cảm biến đó
```

### Nối thẳng vào Pi

| Linh kiện | Nối |
|---|---|
| HX711 VCC / GND | Pi chân 1 · **3V3** (không dùng 5V) / Pi chân 9 · GND |
| HX711 DT / SCK | Pi chân 38 · GPIO20 / Pi chân 40 · GPIO21 |
| Load cell đỏ / đen / trắng / xanh lá | HX711 E+ / E− / A− / A+ (B+, B− bỏ trống) |
| LED xanh | Pi chân 29 · GPIO5 → 330Ω → chân dài LED; chân ngắn → Pi chân 30 · GND |
| LED đỏ | Pi chân 31 · GPIO6 → 330Ω → chân dài LED; chân ngắn → Pi chân 30 · GND |
| Còi | Pi chân 37 · GPIO26 → còi (+); còi (−) → Pi chân 30 · GND |
| Quạt | Pi chân 4 (5V), Pi chân 6 (GND) |
| Webcam | cổng USB |
| Công tắc cửa (tùy chọn) | Pi chân 36 · GPIO16 ↔ GND chân 25; đặt `"door": 16` trong `hardware.json` |

## 4. Bảng tổng hợp chân Pi

| Chân | Nối tới | Chân | Nối tới |
|---|---|---|---|
| 1 · 3V3 | HX711 VCC | 2 · 5V | mối M (servo + siêu âm) |
| 9 · GND | HX711 GND | 4 · 5V | Quạt + |
| 11 · GPIO17 | SR04 độ đầy TRIG | 6 · GND | Quạt − |
| 15 · GPIO22 | SR04 độ đầy ECHO (qua cầu chia áp) | 14 · GND | mối G2 |
| 25 · GND | cửa (tùy chọn) | 16 · GPIO23 | SR04 khay TRIG |
| 29 · GPIO5 | LED xanh | 18 · GPIO24 | SR04 khay ECHO (qua cầu chia áp) |
| 31 · GPIO6 | LED đỏ | 20 · GND | mối G2 |
| 33 · GPIO13 | Servo B tín hiệu | 30 · GND | LED xanh, LED đỏ, còi (−) |
| 37 · GPIO26 | Còi + | 32 · GPIO12 | Servo A tín hiệu |
| 39 · GND | mối G1 | 34 · GND | mối G1 |
| | | 36 · GPIO16 | cửa (tùy chọn) |
| | | 38 · GPIO20 | HX711 DT |
| | | 40 · GPIO21 | HX711 SCK |

## 5. Lắp và kiểm tra

1. Tắt điện Pi. Làm các mối nối, gắn tụ, kiểm tra lại cực tụ.
2. Đồng hồ thang thông mạch, chưa cấp điện: giữa M và G1, M và G2 **không được kêu** (không chập 5V–GND).
3. Cắm hết dây vào Pi **trước**, sau đó mới cắm điện Pi. Không cắm, rút mối M khi Pi đang chạy:
   2 tụ hút dòng lớn lúc vừa nối, Pi có thể sụt áp và tự khởi động lại.
4. Bật Pi, thử từng phần: `tools/calibrate.py` (siêu âm), `tools/servo_test.py` (servo), `tools/loadcell_test.py` (cân).
5. Cho servo đổ rác vài lần rồi chạy:
   ```bash
   vcgencmd get_throttled
   ```
   - `throttled=0x0`: nguồn đủ.
   - Có chữ số `5` (ví dụ `0x50005`): đã sụt áp. Đổi sang cục sạc chính hãng 5,1V 3A với dây ngắn.
     Vẫn sụt thì phải thêm nguồn 5V riêng cho servo (xem [NOI_DAY.md](NOI_DAY.md), cách B).

## 6. v1: dùng bản mạch chia nguồn thay cho mối nối

Chân Pi và cách nối từng linh kiện (mục 3, 4) giữ nguyên, chỉ thay 3 mối nối bằng bản mạch có 3 thanh:

| Thanh | Nối vào |
|---|---|
| **5V SERVO** | Servo A đỏ, Servo B đỏ; nối **J1** sang thanh 5V CẢM BIẾN |
| **5V CẢM BIẾN** | Pi chân 2, SR04 khay VCC, SR04 độ đầy VCC |
| **GND CHUNG** | Pi chân 14, 20, 34, 39 (4 dây song song), Servo A nâu, Servo B nâu, SR04 khay GND, SR04 độ đầy GND |

- **J1 phải nối**: không có nguồn riêng nên 2 thanh 5V thành 1, cùng ăn từ chân 2 của Pi.
- Tụ 1000µF gắn sát đầu cắm servo trên bản mạch (+ vào thanh 5V, vạch − vào GND).
- Cầu chia áp ECHO: chân 2kΩ về thanh GND CHUNG.
- Dây từ chân 2 và các chân GND sang bản mạch ngắn, to (22AWG trở lên); Dupont 1 sợi chỉ chịu khoảng 1A nên GND dùng 4 dây.
- Kiểm tra và thứ tự lắp như mục 5: cắm bản mạch vào Pi trước rồi mới cấp điện, đo thông mạch thanh 5V – GND không được kêu.
