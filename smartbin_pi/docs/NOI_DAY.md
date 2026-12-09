# Nối dây Smartbin (nhánh final)

## Chọn phương án

| Phương án | Dùng khi | Xem |
|---|---|---|
| **v1: dùng bản mạch chia nguồn** | Có thể lắp thêm 1 bản mạch, muốn dễ sửa, thay linh kiện | mục 2–6 và hình bên dưới |
| **v2: không dùng bản mạch**, nối thẳng dây đồng (xoắn + hàn hoặc cút Wago) | Muốn tiếp xúc chắc nhất, ít điểm nối | mục 7 |
| **Không có nguồn riêng** (mọi thứ ăn từ Pi) | Chưa có nguồn 5V riêng cho servo | [NOI_DAY_KHONG_NGUON_RIENG.md](NOI_DAY_KHONG_NGUON_RIENG.md) |

Cả 3 phương án dùng **cùng chân Pi**, chỉ khác cách gộp dây nguồn.

### Hình v1: dùng bản mạch chia nguồn

![Sơ đồ nối dây v1](so_do_noi_day.png)

Bản vẽ gốc (phóng to vẫn nét): [so_do_noi_day.svg](so_do_noi_day.svg). Hình cho phương án không nguồn riêng: [so_do_noi_day_khong_nguon_rieng.svg](so_do_noi_day_khong_nguon_rieng.svg).

---

Chân GPIO theo `config/hardware.json`. Đèn buồng chụp đã bỏ, GPIO27 để trống.

"Chân" = số chân vật lý trên header 40 chân (1–40). "GPIO" = số BCM dùng trong code.

## 1. Chọn cách cấp nguồn cho servo

| | Cách A | Cách B (nên dùng) |
|---|---|---|
| Nguồn servo | Chung chân 2 (5V) của Pi | Nguồn 5V riêng ≥ 2A (cục sạc 5V 2A cắt dây USB, hoặc mạch hạ áp LM2596) |
| Cầu J1 trên bản mạch | **Nối** | **Không nối** |
| Ưu điểm | Không cần mua thêm | Servo giật không làm Pi sụt áp, Wi‑Fi/webcam ổn định |

Pi 4 chỉ có 2 chân 5V (chân 2, 4), cả hai cùng đường điện với cổng USB‑C. Nối thêm chân không có thêm dòng;
tổng dòng vẫn bị giới hạn bởi cục sạc của Pi.

## 2. v1: Bản mạch chia nguồn (đặt sau thùng)

Chia bản mạch thành 3 thanh:

| Thanh | Nối vào |
|---|---|
| **5V SERVO** | Cách B: dây + của nguồn riêng. Cách A: nối J1 sang thanh 5V CẢM BIẾN |
| **5V CẢM BIẾN** | Pi chân 2 (5V) |
| **GND CHUNG** | Pi chân 14, 20, 34, 39 (4 dây song song) + dây − của nguồn riêng (cách B) |

- Thanh 5V SERVO và 5V CẢM BIẾN **tách rời nhau** (trừ khi nối J1 ở cách A).
- GND phải chung cho tất cả: GND nguồn riêng, GND Pi, GND mọi linh kiện. Thiếu GND chung thì servo không hiểu tín hiệu.
- **Không bao giờ** nối 5V của nguồn riêng vào 5V của Pi.
- Dây từ chân 2 và các chân GND sang bản mạch nên ngắn và to (22AWG trở lên). Dây Dupont chỉ chịu khoảng 1A,
  vì vậy GND dùng 4 dây.

## 3. Linh kiện nối qua bản mạch

### Servo A (xoay ngang) và Servo B (lật khay), SG90

| Dây servo | Servo A | Servo B |
|---|---|---|
| Đỏ (+) | thanh 5V SERVO | thanh 5V SERVO |
| Nâu (−) | thanh GND CHUNG | thanh GND CHUNG |
| Cam (tín hiệu) | Pi chân 32 · GPIO12 | Pi chân 33 · GPIO13 |

Tụ 1000µF, mỗi servo 1 tụ, gắn ngay chỗ đầu cắm servo trên bản mạch:
- Số volt in trên tụ ≥ 10V (6,3V chạy được nhưng sát giới hạn).
- Chân dài (+) vào dây đỏ / 5V; phía có vạch "−" vào dây nâu / GND. **Cắm ngược có thể phồng hoặc nổ.**

### HC‑SR04 khay (phát hiện rác) và HC‑SR04 độ đầy (trên trụ, chiếu xéo xuống thùng có cân)

| Chân cảm biến | SR04 khay | SR04 độ đầy |
|---|---|---|
| VCC | thanh 5V CẢM BIẾN | thanh 5V CẢM BIẾN |
| GND | thanh GND CHUNG | thanh GND CHUNG |
| TRIG | Pi chân 16 · GPIO23 | Pi chân 11 · GPIO17 |
| ECHO | qua cầu chia áp → Pi chân 18 · GPIO24 | qua cầu chia áp → Pi chân 15 · GPIO22 |

Cầu chia áp (mỗi cảm biến 1 bộ), vì ECHO ra 5V mà GPIO chỉ chịu 3.3V:

```
ECHO ── 1kΩ ──┬── GPIO
              │
             2kΩ
              │
         GND CHUNG
```

## 4. Linh kiện nối thẳng vào Pi

### HX711 + load cell

| Từ | Tới |
|---|---|
| HX711 VCC | Pi chân 1 · **3V3** (không dùng 5V: chân DT nối thẳng GPIO) |
| HX711 GND | Pi chân 9 · GND (README cũ ghi chân 6, chân 6 giờ dành cho quạt) |
| HX711 DT | Pi chân 38 · GPIO20 |
| HX711 SCK | Pi chân 40 · GPIO21 |
| Load cell đỏ / đen / trắng / xanh lá | E+ / E− / A− / A+ (B+, B− bỏ trống) |

Đi dây HX711 riêng, tránh chạy sát dây servo để số cân ít nhiễu.

### LED và còi

| Linh kiện | Nối |
|---|---|
| LED xanh | Pi chân 29 · GPIO5 → điện trở 330Ω → chân dài LED; chân ngắn → Pi chân 30 · GND |
| LED đỏ | Pi chân 31 · GPIO6 → điện trở 330Ω → chân dài LED; chân ngắn → Pi chân 30 · GND |
| Còi | Pi chân 37 · GPIO26 → còi (+); còi (−) → Pi chân 30 · GND |

3 dây GND của LED xanh, LED đỏ và còi gộp chung rồi vào chân 30.

### Quạt, webcam, công tắc cửa

| Linh kiện | Nối |
|---|---|
| Quạt | + → Pi chân 4 (5V), − → Pi chân 6 (GND) |
| Webcam | cổng USB của Pi |
| Công tắc cửa (tùy chọn) | Pi chân 36 · GPIO16 ↔ GND chân 25; đặt `"door": 16` trong `hardware.json` |

## 5. Bảng tổng hợp chân Pi

| Chân | Tên | Nối tới |
|---|---|---|
| 1 | 3V3 | HX711 VCC |
| 2 | 5V | bản mạch, thanh 5V CẢM BIẾN |
| 4 | 5V | Quạt + |
| 6 | GND | Quạt − |
| 9 | GND | HX711 GND |
| 11 | GPIO17 | SR04 độ đầy TRIG |
| 14 | GND | bản mạch, thanh GND CHUNG |
| 15 | GPIO22 | SR04 độ đầy ECHO (qua cầu chia áp) |
| 16 | GPIO23 | SR04 khay TRIG |
| 18 | GPIO24 | SR04 khay ECHO (qua cầu chia áp) |
| 20 | GND | bản mạch, thanh GND CHUNG |
| 25 | GND | công tắc cửa (tùy chọn) |
| 29 | GPIO5 | LED xanh (qua 330Ω) |
| 30 | GND | GND chung của LED xanh, LED đỏ, còi |
| 31 | GPIO6 | LED đỏ (qua 330Ω) |
| 32 | GPIO12 | Servo A tín hiệu |
| 33 | GPIO13 | Servo B tín hiệu |
| 34 | GND | bản mạch, thanh GND CHUNG |
| 36 | GPIO16 | công tắc cửa (tùy chọn) |
| 37 | GPIO26 | Còi + |
| 38 | GPIO20 | HX711 DT |
| 39 | GND | bản mạch, thanh GND CHUNG |
| 40 | GPIO21 | HX711 SCK |

Còn trống: 3V3 chân 17, GPIO27 chân 13 (đèn cũ) và các GPIO khác.

## 6. Thứ tự lắp và kiểm tra

1. Tắt điện Pi. Lắp và kiểm tra bản mạch: đo thông mạch để chắc thanh 5V và GND không chạm nhau.
2. Gắn tụ, kiểm tra lại cực.
3. Nối linh kiện vào bản mạch, sau đó nối bản mạch vào Pi.
4. Cách A: cắm dây bản mạch vào Pi **trước** rồi mới cắm điện Pi (2 tụ hút dòng lớn lúc mới cấp điện).
   Cách B: cắm nguồn riêng sau khi Pi đã có GND chung với bản mạch.
5. Bật Pi, chạy thử `tools/calibrate.py` (siêu âm), `tools/servo_test.py` (servo), `tools/loadcell_test.py` (cân).
6. Cho servo đổ rác vài lần rồi chạy:
   ```bash
   vcgencmd get_throttled
   ```
   `throttled=0x0` là nguồn ổn. Có chữ số `5` (ví dụ `0x50005`) là đã từng sụt áp: chuyển sang cách B,
   hoặc dùng cục sạc chính hãng 5,1V 3A với dây ngắn.

## 7. v2: không dùng bản mạch, nối thẳng dây đồng

Thay mỗi thanh của bản mạch bằng **một mối nối chụm**: tất cả dây cùng loại xoắn vào một điểm rồi hàn (hoặc kẹp
bằng cút Wago). Ít điểm tiếp xúc hơn bản mạch/breadboard nên ổn định hơn, không lỏng chân khi thùng rung lúc servo lật.
Chân Pi và cách A/B giữ nguyên như mục 1 và mục 5.

### Các mối nối

| Mối nối | Gồm các dây | Ghi chú |
|---|---|---|
| **M1: 5V SERVO** | Servo A đỏ, Servo B đỏ, + nguồn riêng | Cách A: không có nguồn riêng, gộp M1 với M2 thành 1 mối |
| **M2: 5V CẢM BIẾN** | Pi chân 2, SR04 khay VCC, SR04 độ đầy VCC | |
| **G1: GND phía servo** | Servo A nâu, Servo B nâu, − nguồn riêng, Pi chân 34, Pi chân 39 | Dòng servo chạy qua mối này, dùng dây to |
| **G2: GND phía cảm biến** | SR04 khay GND, SR04 độ đầy GND, Pi chân 14, Pi chân 20 | |

- G1 và G2 đã thông nhau qua các chân GND của Pi, không cần dây nối thêm giữa hai mối.
- Mỗi mối tối đa khoảng 5–6 dây. Nhiều hơn thì mối nối to, khó hàn ngấm và khó co nhiệt.
- **Cách B: M1 và M2 tuyệt đối không được chạm nhau** (chạm = 5V nguồn riêng nối vào 5V Pi).
- Các dây nối thẳng vào Pi (HX711, LED, còi, quạt, webcam, cửa) giữ nguyên như mục 4.

```
 Cách B:
   + nguồn riêng ──┐                       − nguồn riêng ──┐
   Servo A đỏ  ────┼── M1                  Servo A nâu ────┤
   Servo B đỏ  ────┘                       Servo B nâu ────┼── G1
                                           Pi chân 34  ────┤
   Pi chân 2   ────┐                       Pi chân 39  ────┘
   SR04 khay VCC ──┼── M2
   SR04 đầy VCC ───┘                       SR04 khay GND ──┐
                                           SR04 đầy GND ───┼── G2
                                           Pi chân 14  ────┤
                                           Pi chân 20  ────┘
```

### Tụ và cầu chia áp: hàn ngay tại linh kiện

- **Tụ 1000µF:** hàn thẳng vào 2 dây đỏ (+) và nâu (−) của mỗi servo, sát đầu cắm servo. Chân dài/+ vào dây đỏ,
  vạch − vào dây nâu. Bọc co nhiệt từng chân để không chạm nhau.
- **Cầu chia áp ECHO:** làm ở đầu cảm biến, khỏi phải kéo thêm dây GND về mối nối:

```
 ECHO ── 1kΩ (hàn nối tiếp trên dây) ──┬──────── dây dài về GPIO (lúc này chỉ còn 3.3V)
                                       │
                                      2kΩ
                                       │
 GND của chính cảm biến đó ────────────┘
```

### Cách làm một mối nối

1. Tước vỏ mỗi dây 1–1,5 cm. Luồn ống co nhiệt vào trước.
2. Chụm các đầu đồng song song rồi xoắn chặt với nhau (kiểu "đuôi heo"). Gập phần đầu xoắn lại cho gọn.
3. Hàn thiếc cho ngấm hết vào sợi đồng (mối hàn bóng, không vón cục), để nguội.
4. Kéo nhẹ từng dây xem có tuột không, rồi kéo ống co nhiệt trùm lên và hơ.
5. Không có mỏ hàn: dùng **cút nối Wago 221** (loại 3 hoặc 5 lỗ), tước 11 mm, đẩy dây vào rồi gập cần.
   Tiếp xúc chắc, tháo ra lắp lại được. Không dùng băng keo quấn dây xoắn trần: lâu ngày bị lỏng và oxy hoá.

Phía Pi **không hàn thẳng vào chân header**. Cắt đôi dây jumper Dupont, giữ lại đầu cái cắm vào Pi, rồi hàn phần dây đó
vào mối nối. Có thể nhỏ một chút keo nến giữ các đầu cái trên header cho khỏi tuột khi thùng rung.

### Cỡ dây

| Đoạn | Cỡ dây |
|---|---|
| Nguồn riêng → M1, G1 → nguồn riêng | 0,5 mm² (20AWG) trở lên |
| M1 → servo, servo → G1 | dây sẵn của servo, đừng nối dài quá 30–40 cm |
| Pi → M2, Pi → G1/G2 | 22AWG (cỡ dây jumper) là đủ |
| Tín hiệu (TRIG, ECHO, servo, HX711, LED) | dây nhỏ bất kỳ |

### So sánh với v1

| | v1 bản mạch | v2 nối thẳng |
|---|---|---|
| Độ chắc tiếp xúc | Tốt nếu hàn lên bản mạch; kém nếu dùng breadboard cắm chân | Tốt nhất (hàn) / tốt (Wago) |
| Sửa, thay linh kiện | Dễ: rút ra cắm lại | Phải cắt và nối lại (Wago thì dễ) |
| Gọn | Có 1 bản mạch cần gắn cố định | Chỉ có các mối nối bọc co nhiệt |
| Cần mua thêm | Bản mạch, header | Ống co nhiệt, thiếc / cút Wago |

### Kiểm tra sau khi nối (v2)

1. Chưa cấp điện: đo thông mạch giữa M1/M2 và G1/G2, **không được kêu** (không chập 5V–GND).
2. Cách B: đo giữa M1 và M2, **không được kêu**.
3. Đo từ G1 sang G2 phải kêu (thông qua GND của Pi).
4. Sau đó làm tiếp bước 5–6 của mục 6.
