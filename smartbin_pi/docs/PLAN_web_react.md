# Kế hoạch nhánh `web-react`

Mục tiêu: làm lại giao diện web bằng React, thêm cảm biến siêu âm đo độ đầy cho 1 thùng, thống kê cân nặng
theo thời gian, cân ít nhảy khi đứng yên, cập nhật firmware Pi từ xa.

Giữ nguyên: Flask `server/app.py` + SQLite làm backend (API JSON đã có), `main.py` trên Pi.
Web chạy trên laptop, `main.py` chạy trên Pi (như hiện tại).

---

## 1. Frontend React

**Công nghệ:** Vite + React + TypeScript + Tailwind CSS, biểu đồ Recharts, icon lucide-react,
gọi API bằng TanStack Query (tự poll 1 s cho số liệu trực tiếp, cache, trạng thái loading/lỗi).

**Cấu trúc:**
```
smartbin_pi/web/            mã React (npm run dev: chạy ở :5173, proxy /api /stream /uploads sang Flask :5000)
smartbin_pi/server/static/  bản build (npm run build) -> Flask phục vụ ở "/", không cần Node khi chạy
```
Trang Jinja cũ giữ ở `/classic` tới khi bản mới đủ chức năng, rồi xoá.

**Phong cách:** hướng 2 "xanh eco, ấm" (kem + xanh rêu, tiêu đề serif, nhiều khoảng trắng); chốt sau khi xem trang tham khảo. Dùng skill frontend
(`ui-ux-pro-max`, `high-end-visual-design`, `minimalist-ui`, `motion-design`) khi dựng.

## 2. Thông tin trang (UI/UX)

| Trang | Nội dung |
|---|---|
| **Tổng quan** | Video trực tiếp + kết quả nhận diện mới nhất; ô cân (số gram lớn, nhãn *Ổn định* / *Đang đo*); 4 thẻ thùng: thanh % đầy, kg đã nhận hôm nay; trạng thái kết nối Pi |
| **Thùng** (bấm thẻ thùng) | Chỉ **thùng có cảm biến** mở được; 3 thùng còn lại hiện nhãn "Mô phỏng", mờ, không bấm. Chi tiết: biểu đồ % đầy theo thời gian, biểu đồ cân nặng tích luỹ (ngày/tuần), danh sách rác vừa thả, cảnh báo khi > 80 % |
| **Lịch sử** | Danh sách sự kiện có ảnh, lọc theo thùng/lớp/kết quả, xem chi tiết |
| **Thống kê** | Số lượt, kg theo thùng/lớp/giờ/ngày, tỷ lệ từ chối, thời gian xử lý |
| **Thiết bị** | Cấu hình (servo, siêu âm, cân) theo nhóm, mỗi ô có giá trị gốc + nút "về mặc định"; nút thử thả thùng / về nghỉ / tare / hiệu chuẩn |
| **Firmware** | Phiên bản đang chạy, chọn nhánh/commit, nút cập nhật, nhật ký cập nhật, nút quay lại bản trước |

**Nguyên tắc UX:**
- Thông tin quan trọng nhất (máy có đang chạy không, thùng nào sắp đầy, vừa nhận diện gì) nằm trên cùng, đọc được trong 3 giây.
- Trạng thái luôn rõ: mất kết nối Pi -> banner vàng + số liệu xám kèm "cập nhật x giây trước", không hiện số cũ như số mới.
- Thao tác nguy hiểm (cập nhật firmware, quay servo, hiệu chuẩn) có hộp xác nhận, có phản hồi (toast) và không bấm lặp được khi đang chạy.
- Giao diện chạy tốt trên điện thoại (demo cầm điện thoại), chữ tiếng Việt, số theo kiểu VN (1.234,5 g).
- Trạng thái rỗng (chưa có dữ liệu), skeleton khi đang tải, thông báo lỗi nói rõ cần làm gì.
- Tôn trọng `prefers-reduced-motion`, tương phản đạt WCAG AA, có chế độ sáng/tối.

## 3. Cảm biến siêu âm đo độ đầy (1 thùng)

- **Phần cứng:** HC-SR04 thứ 2, TRIG **GPIO17**, ECHO **GPIO22** (qua cầu chia áp 1k/2k). Hai chân đang trống.
- **Vị trí gắn (đã chọn):** dán vào **trụ, phía trên, chiếu xéo xuống lòng thùng**, không che đường rác rơi.
  Đo xéo nên khoảng cách đo được là đường chéo, không phải chiều cao rác; không sao vì % đầy tính theo 2 mốc
  hiệu chuẩn thực tế (đo lúc thùng trống và lúc rác tới vạch đầy) ở đúng góc gắn. Lưu ý: chùm siêu âm ~15°,
  góc xéo lớn dễ dội vào thành thùng carton -> chỉnh góc sao cho lúc thùng trống vẫn đo ra đáy thùng ổn định
  (thử bằng lệnh in realtime của `tools/calibrate.py`). Thùng được giám sát chọn bằng `fill.bin_id`.
- **Tính % đầy:** `đầy = (d_trống - d) / (d_trống - d_đầy)`, kẹp 0..100 %. `d_trống`, `d_đầy` hiệu chuẩn bằng
  `tools/calibrate.py` (thêm lệnh đo cảm biến thùng). Lọc: trung vị 5 lần đo, bỏ số ngoài dải, chỉ cập nhật khi
  servo đứng yên (tránh đo trúng lúc rác đang rơi).
- **Mã:** `hardware.json -> pins.fill_trig/fill_echo`, mục `fill: {bin_id, empty_cm, full_cm, warn_pct}`;
  luồng nền đọc 1 lần/2 s, gửi `POST /api/fill/<device>`; server lưu bảng `fill_samples` (gộp 1 mẫu/phút).
- **Bin khác:** 3 thùng mô phỏng không có cảm biến -> web chỉ hiện tổng kg tính từ sự kiện, thẻ khoá.

## 4. Thống kê cân nặng theo thời gian

- Mỗi sự kiện đã có `weight_g` + `bin_id` -> API mới `GET /api/weights/series?bin=&bucket=hour|day&days=`
  trả tổng gram, số lượt theo khung thời gian.
- Thẻ thùng hiện kg hôm nay; trang thùng có biểu đồ cột (theo giờ/ngày) + đường tích luỹ.
- Nút "Đã đổ thùng" trên trang thùng: ghi mốc làm rỗng, kg tích luỹ tính từ mốc đó.

## 5. Cân ít nhảy khi đứng yên

Hiện tại: trung vị 3 mẫu rồi đẩy thẳng lên web, nên nhiễu ±vài gram hiện ra hết.
Thêm bộ lọc trong `smartbin/scale.py` (chạy trên Pi, web chỉ hiển thị):
1. **Trung vị trượt** 5 mẫu: bỏ mẫu hỏng HX711.
2. **Phát hiện ổn định:** cửa sổ 1,5 s, nếu max − min < `stable_band_g` (mặc định 3 g) -> *ổn định*.
3. **Khoá số khi ổn định:** đang ổn định thì hiện trung bình cửa sổ, **chỉ đổi** khi lệch so với số đang hiện
   > `hold_band_g` (mặc định 2 g) -> số đứng im, không nhảy 1–2 g.
4. **Bám điểm 0:** khi trống (|g| < 5 g) và ổn định lâu > 5 s, chỉnh offset từ từ cho về 0 (chống trôi nhiệt).
5. **Làm tròn hiển thị** theo `display_step_g` (1 g hoặc 5 g).
6. Gửi thêm cờ `stable` -> web hiện nhãn *Ổn định* / *Đang đo*; ghi `weight_g` của sự kiện bằng số ổn định.
Thử bằng `tools/loadcell_test.py` (thêm lệnh xem số thô và số đã lọc song song).

## 6. Cập nhật firmware từ xa (Pi lấy code mới qua git)

- **Luồng:** web (trang Firmware) -> `POST /api/command/<device> {"cmd":"update","ref":"origin/<nhánh>"}`
  -> Pi nhận qua kênh lệnh đã có (`remote.py`) -> chạy script `tools/update.sh`:
  1. `git fetch origin`; ghi commit hiện tại làm điểm quay lại;
  2. `git checkout <ref>` (chỉ nhận nhánh/tag có trên origin, chặn chuỗi lạ);
  3. nếu `requirements.txt` đổi thì `pip install -r`;
  4. kiểm tra nhanh `python -m py_compile` + `main.py --selftest` (khởi tạo cấu hình, không chạy phần cứng);
  5. lỗi ở bước nào -> checkout lại commit cũ;
  6. khởi động lại: `systemctl restart smartbin` nếu chạy bằng systemd, không thì `main.py` tự `os.execv` chạy lại.
- Pi báo trạng thái từng bước + log lên server; web hiện thanh tiến trình, phiên bản trước/sau.
- Heartbeat gửi thêm `git rev-parse --short HEAD`, nhánh, thời gian commit -> web hiện "đang chạy phiên bản nào".
- File cấu hình riêng của máy (`config/app.json`, `config/local.json`, `loadcell.json`) không bị ghi đè
  (thêm vào `.gitignore` hoặc dùng `git stash` quanh lần cập nhật).
- Bảo mật: yêu cầu API key, chỉ cho phép ref trong danh sách nhánh origin.

## 7. Thứ tự làm

1. Dựng khung React + Vite + Tailwind, proxy sang Flask, layout + điều hướng + chế độ sáng/tối.
2. Trang Tổng quan + Lịch sử + Thống kê dùng API có sẵn (đạt ngang bản cũ).
3. Bộ lọc cân (Pi) + cờ ổn định + hiển thị.
4. Cảm biến độ đầy: phần cứng + `hardware.py` + API + thẻ thùng + trang thùng.
5. API thống kê kg theo thời gian + biểu đồ.
6. Trang Thiết bị (cấu hình) chuyển sang React.
7. Firmware: `update.sh`, lệnh `update`, heartbeat phiên bản, trang Firmware.
8. Build vào `server/static`, bỏ trang Jinja cũ, cập nhật README.

Mỗi bước thử được bằng `--mock` trên laptop (thêm cảm biến độ đầy giả và cân giả có nhiễu).
