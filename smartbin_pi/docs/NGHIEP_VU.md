# Phân tích nghiệp vụ SmartBin

Tài liệu đi kèm [PLAN_web_react.md](PLAN_web_react.md): kế hoạch trả lời "làm gì", tài liệu này trả lời
"vì sao, cho ai, theo quy tắc nào".

---

## 1. Bài toán

Người dùng không biết hoặc lười phân loại rác -> rác tái chế lẫn rác thường -> không tái chế được.
SmartBin tự nhận diện và thả rác vào đúng thùng, đồng thời ghi lại dữ liệu để **người vận hành** biết khi nào
cần đổ thùng và **người quản lý** biết lượng rác, loại rác theo thời gian.

Giá trị chính, xếp theo mức quan trọng khi demo / chấm:
1. **Phân loại đúng, an toàn** (pin không lẫn vào rác tái chế).
2. **Biết thùng sắp đầy** để đổ kịp, không tràn.
3. **Số liệu đáng tin** (khối lượng, số lượt, tỷ lệ đúng) để báo cáo.
4. **Vận hành từ xa** (xem trực tiếp, chỉnh thông số, cập nhật phần mềm) không cần cắm màn hình vào Pi.

## 2. Tác nhân

| Tác nhân | Là ai | Cần gì | Dùng ở đâu |
|---|---|---|---|
| **Người bỏ rác** | Bất kỳ ai | Đặt rác lên khay, biết rác đã vào thùng nào, biết khi bị từ chối / lỗi | Tại máy: đèn LED, còi (không dùng web) |
| **Người vận hành** | Lao công, nhóm em | Biết thùng nào sắp đầy, đổ thùng, xử lý kẹt khay, thử servo, hiệu chuẩn cân/cảm biến | Web trên điện thoại, tại chỗ |
| **Người quản lý** | Giảng viên, ban quản lý | Thống kê lượng rác, loại rác, độ chính xác, xu hướng theo ngày | Web trên laptop, xem báo cáo |
| **Kỹ thuật / dev** | Nhóm em | Cập nhật firmware, xem log, đổi cấu hình, quay lại bản cũ khi lỗi | Web trang Thiết bị / Firmware |
| **Hệ thống** | Pi (`main.py`) | Gửi sự kiện, số đo, nhận lệnh | API |

Trong demo, 1 người đóng nhiều vai, nhưng tách vai giúp quyết định **trang nào cho ai** và **ai được bấm gì**.

## 3. Quy trình nghiệp vụ

### 3.1 Bỏ rác (đã có, `controller.py`)

```
chờ vật ─> có vật, nằm yên ─> chụp 5 khung + cân ─> phân loại ─> quyết định thùng
   ▲                                                                  │
   │                       ┌─────────── pin / ưu tiên ────────────────┤
   │                       ▼                                          ▼
cooldown <─ ghi sự kiện <─ kiểm tra khay trống <─ thả (xoay + lật) <──┘
                              │ còn vật -> thả lại 1 lần -> vẫn còn -> LỖI KẸT (báo, chờ người lấy)
```

Kết quả mỗi lượt (`events.result`): **BIN** (đã vào thùng), **REJECT** (từ chối, không thả),
**ERROR** (kẹt / lỗi).

### 3.2 Giám sát độ đầy (mới, 1 thùng)

```
đo định kỳ (servo đứng yên) ─> lọc ─> % đầy ─> mức: Bình thường / Sắp đầy / Đầy
                                                   │
                     Sắp đầy (≥ 80 %) -> cảnh báo trên web (badge vàng)
                     Đầy (≥ 95 %)     -> cảnh báo đỏ; tuỳ chọn: thùng này không nhận rác
                                         (rác thuộc thùng này -> từ chối, báo "thùng đầy")
```

### 3.3 Đổ thùng (mới)

Người vận hành đổ rác -> bấm **"Đã đổ thùng"** trên web (hoặc hệ thống tự nhận: % đầy tụt từ > 50 % xuống
< 10 % và giữ ổn định 30 s) -> ghi một **lượt đổ** gồm: thời điểm, khối lượng tích luỹ từ lần đổ trước,
số lượt rác, % đầy lúc đổ. Kg tích luỹ và số lượt của thùng về 0.

### 3.4 Cập nhật firmware (mới)

```
chọn nhánh/phiên bản ─> xác nhận ─> Pi chỉ cập nhật khi RẢNH (đang chờ vật, khay trống)
   ─> fetch ─> checkout ─> cài thư viện ─> tự kiểm tra ─> chạy lại ─> báo phiên bản mới
                                       └─ lỗi bất kỳ bước nào -> quay về bản cũ, báo lỗi
```

### 3.5 Hiệu chuẩn (đã có một phần)

Cân: tare + vật mẫu. Siêu âm khay: đo khay trống -> đặt `trigger_cm`. Siêu âm thùng (mới): đo lúc thùng
trống và lúc rác tới vạch đầy -> `empty_cm`, `full_cm`. Mỗi lần hiệu chuẩn **ghi lại thời điểm + giá trị**
để biết số liệu trước/sau hiệu chuẩn.

## 4. Quy tắc nghiệp vụ

**Phân loại** (đã có, `decider.py` + `bins.json`):
- R1. Cộng xác suất các lớp theo thùng, chọn thùng có tổng lớn nhất.
- R2. Tổng < `confident_threshold` (0,6) -> thùng mặc định `uncertain_bin` (thùng 4 "Khác"), đánh dấu *không chắc*.
- R3. Lớp ưu tiên (`priority`, vd pin) vượt ngưỡng thấp -> vào thẳng thùng chỉ định, ưu tiên an toàn hơn độ chính xác.
- R4. Khay không trống sau 2 lần lật -> LỖI KẸT, không nhận rác mới tới khi khay trống liên tục `error_clear_s`.

**Độ đầy** (mới):
- R5. Chỉ đo khi servo đứng yên và không có lượt bỏ rác đang chạy (tránh đo trúng rác đang rơi, khay che).
- R6. % đầy = trung vị nhiều lần đo, chỉ **tăng** khi giá trị mới ổn định ≥ 10 s; **giảm** mạnh chỉ chấp nhận khi
  nghi là đổ thùng (R8). Rác không tự biến mất, nên % giảm nhỏ lẻ là nhiễu (rác lún, đo dội thành) -> bỏ qua.
- R7. Ngưỡng: Sắp đầy 80 %, Đầy 95 % (chỉnh được). Có trễ (hysteresis) 5 % để cảnh báo không bật/tắt liên tục.
- R8. Tự nhận đổ thùng: % tụt từ > 50 % xuống < 10 %, ổn định 30 s.
- R9. Mất số đo > 60 s -> trạng thái "Không rõ", không hiển thị % cũ như số mới.

**Cân** (mới):
- R10. Số hiển thị chỉ đổi khi lệch > 2 g so với số đang hiện **và** đã ổn định; nhãn *Đang đo* khi đang dao động.
- R11. Khối lượng ghi vào sự kiện là **số ổn định trước khi lật**, không phải số tức thời.
- R12. Khay trống mà cân lệch < 5 g kéo dài -> tự chỉnh điểm 0 từ từ (chống trôi), ghi log.
- R13. Khối lượng âm hoặc > tải tối đa load cell -> coi là lỗi đo, sự kiện ghi `weight_g = NULL`.

**Vận hành / quyền:**
- R14. Lệnh servo, hiệu chuẩn, cập nhật firmware chỉ chạy khi máy rảnh; lệnh quá cũ (> `COMMAND_MAX_AGE_S`) bị bỏ.
- R15. Thao tác thay đổi máy cần API key; trang xem số liệu có thể mở công khai (chế độ trình chiếu).
- R16. Cập nhật firmware không được ghi đè cấu hình riêng của máy (`app.json`, `local.json`, `loadcell.json`).

## 5. Dữ liệu

Đã có: `events` (mỗi lượt bỏ rác), `devices` (heartbeat).

Thêm:

| Bảng | Cột chính | Dùng cho |
|---|---|---|
| `fill_samples` | device_id, bin_id, ts, distance_cm, fill_pct | Biểu đồ % đầy (gộp 1 mẫu/phút, giữ 30 ngày) |
| `bin_empties` | device_id, bin_id, ts, weight_g, items, fill_pct_before, by (người/tự động) | Lượt đổ thùng, kg mỗi lượt đổ |
| `calibrations` | device_id, kind (scale/tray/fill), ts, values JSON | Biết số liệu đổi do hiệu chuẩn |
| `firmware_log` | device_id, ts, from_ref, to_ref, status, log | Lịch sử cập nhật, quay lại |

Khối lượng mỗi thùng **không đo trực tiếp** (cân nằm ở khay, không ở thùng) mà **cộng dồn từ sự kiện**
`result = BIN` -> sai số = tổng sai số các lần cân + rác bị từ chối không tính. Ghi rõ điều này trên web
("ước tính từ các lượt bỏ rác").

## 6. Chỉ số (KPI) hiển thị

| Chỉ số | Công thức | Ai xem |
|---|---|---|
| Lượt / kg hôm nay | đếm / cộng `events` BIN hôm nay | Mọi người (trang chủ) |
| % đầy thùng giám sát, dự kiến đầy | % hiện tại; tốc độ tăng % / giờ 24 h gần nhất -> "đầy sau ~x giờ" | Vận hành |
| Tỷ lệ không chắc | `uncertain` / tổng | Quản lý, dev (đánh giá model) |
| Tỷ lệ lỗi kẹt / từ chối | ERROR, REJECT / tổng | Vận hành, dev |
| Phân bố theo loại rác, theo giờ | group by `top_class`, giờ | Quản lý |
| Thời gian xử lý trung bình | `total_ms`, `inference_ms` | Dev |
| Kg mỗi lượt đổ, khoảng cách giữa 2 lần đổ | `bin_empties` | Quản lý (lên lịch đổ rác) |
| Máy online, phiên bản firmware | heartbeat | Dev |

**Độ chính xác thật** chưa đo được vì không biết nhãn đúng. Thêm nút **"Sai loại"** ở chi tiết sự kiện
(người xem đánh dấu lớp đúng) -> có tỷ lệ đúng thực tế + dữ liệu để huấn luyện lại model.

## 7. Tình huống ngoại lệ

| Tình huống | Hệ thống xử lý | Web hiển thị |
|---|---|---|
| Pi mất mạng | Sự kiện xếp hàng trên Pi, gửi lại khi có mạng (`uploader.py` đã làm) | Banner "Mất kết nối từ hh:mm", số liệu xám |
| Siêu âm khay lỗi (như hiện tại) | Không kích hoạt nhận diện; vẫn cho kích hoạt bằng nút/phím | Thẻ cảm biến đỏ "Không đo được", gợi ý kiểm tra dây |
| Siêu âm thùng lỗi | % đầy "Không rõ", không chặn bỏ rác | Badge xám |
| Thùng đầy | Tuỳ chọn: từ chối rác thuộc thùng đó, báo LED | Đỏ, nút "Đã đổ thùng" |
| Khay kẹt | Lật lại 1 lần, rồi LỖI KẸT, chờ người lấy | Cảnh báo đỏ + ảnh lúc kẹt |
| Cân chưa hiệu chuẩn / lỗi | Sự kiện ghi `weight_g = NULL` | "Chưa hiệu chuẩn" + link tới hiệu chuẩn |
| Cập nhật firmware lỗi | Quay về bản cũ | Báo bước lỗi + log |
| Bấm lệnh khi máy đang bận | Lệnh chờ, quá cũ thì bỏ | Nút khoá, "đang chạy..." |
| Người đặt nhiều vật cùng lúc | Phân loại theo vật nổi bật nhất (giới hạn đã biết) | Ghi chú trong hướng dẫn sử dụng |

## 8. Phạm vi demo

- 4 thùng trên giao diện, **1 thùng có cảm biến độ đầy thật**; 3 thùng còn lại chỉ có số liệu từ sự kiện,
  thẻ ghi "Mô phỏng", không mở trang chi tiết.
- Kg từng thùng là ước tính từ cân khay (mục 5).
- Một thiết bị (`smartbin-01`); dữ liệu và API vẫn giữ `device_id` để mở rộng nhiều máy.

## 9. Câu hỏi cần chốt

1. Thùng đầy thì **từ chối** rác thuộc thùng đó hay **vẫn thả** (chỉ cảnh báo)? Đề xuất: vẫn thả + cảnh báo
   (demo không bị kẹt), tuỳ chọn bật từ chối.
2. Thùng nào gắn cảm biến độ đầy? (cấu hình `fill.bin_id`, chọn lúc lắp)
3. Trang xem số liệu có cần đăng nhập không? Đề xuất: xem tự do, thao tác cần mã (API key) nhập 1 lần.
4. Có làm nút "Sai loại" để đo độ chính xác thực tế không? Đề xuất: có, chi phí nhỏ, rất có giá trị khi báo cáo.
5. Giữ dữ liệu bao lâu? Đề xuất: sự kiện giữ hết, `fill_samples` 30 ngày.
