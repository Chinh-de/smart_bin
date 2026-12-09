"""So khung hiện tại với ảnh nền khay trống: có vật không, vật nằm đâu (để cắt khi vật nhỏ nền nhiều).

Ngưỡng chọn theo ảnh thật trong bg_pairs/: vật có màu/đục bắt được, khay trống ra "không có gì".
Vật TRONG SUỐT (chai, lọ) gần như không thấy, nên việc bỏ qua lượt còn phải xét thêm thời gian tay ở trong."""
import cv2
import numpy as np

SIZE = (320, 240)
ROI = (0.12, 0.02, 0.90, 0.86)   # lòng khay (trái, trên, phải, dưới): bỏ thành khay, tường, nền ngoài
COLOR_THR, EDGE_THR = 30, 60
MIN_AREA = 0.012                 # mảng nhỏ hơn tỉ lệ này của lòng khay coi là nhiễu
EDGE_MIN_AREA = 0.04             # mảng chạm mép phải to hơn mức này: góc khay/vệt nắng hay đổi, không phải vật


def _lab(img):
    return cv2.cvtColor(cv2.resize(img, SIZE, interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2LAB).astype(np.float32)


def _edges(gray):
    return cv2.magnitude(cv2.Sobel(gray, cv2.CV_32F, 1, 0), cv2.Sobel(gray, cv2.CV_32F, 0, 1))


def find_object(bg, img):
    """Trả (x0, y0, x1, y1) theo pixel của img, hoặc None nếu không thấy gì khác nền."""
    a, b = _lab(bg), _lab(img)
    (dx, dy), _ = cv2.phaseCorrelate(a[..., 0], b[..., 0])       # khay về nghỉ lệch vài pixel: căn lại
    if abs(dx) < 25 and abs(dy) < 25:
        a = cv2.warpAffine(a, np.float32([[1, 0, dx], [0, 1, dy]]), SIZE, borderMode=cv2.BORDER_REPLICATE)
    a, b = cv2.GaussianBlur(a, (5, 5), 0), cv2.GaussianBlur(b, (5, 5), 0)
    x0, y0, x1, y1 = (int(ROI[0] * SIZE[0]), int(ROI[1] * SIZE[1]), int(ROI[2] * SIZE[0]), int(ROI[3] * SIZE[1]))
    a, b = a[y0:y1, x0:x1], b[y0:y1, x0:x1]
    d = b - a
    d -= np.median(d.reshape(-1, 3), axis=0)                     # bù đổi độ sáng/màu toàn khung
    # độ sáng tính nhẹ (0.4) để bóng đổ ít bị coi là vật
    color = np.sqrt((0.4 * d[..., 0]) ** 2 + (2 * d[..., 1]) ** 2 + (2 * d[..., 2]) ** 2) > COLOR_THR
    edge = (_edges(b[..., 0]) - cv2.dilate(_edges(a[..., 0]), np.ones((7, 7), np.uint8))) > EDGE_THR
    m = (color | edge).astype(np.uint8)
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((7, 7), np.uint8))
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    n, _, st, _ = cv2.connectedComponentsWithStats(m)
    keep = []
    for x, y, w, h, area in st[1:n]:
        at_edge = x == 0 or y == 0 or x + w == m.shape[1] or y + h == m.shape[0]
        if area >= (EDGE_MIN_AREA if at_edge else MIN_AREA) * m.size:
            keep.append((x, y, x + w, y + h))
    if not keep:
        return None
    sx, sy = img.shape[1] / SIZE[0], img.shape[0] / SIZE[1]
    return (int((x0 + min(k[0] for k in keep)) * sx), int((y0 + min(k[1] for k in keep)) * sy),
            int((x0 + max(k[2] for k in keep)) * sx), int((y0 + max(k[3] for k in keep)) * sy))


def crop_box(shape, box):
    """Ô vuông (x, y, cạnh) quanh vật: chừa lề 40%, tối thiểu 50% cạnh ngắn. Vật to thì giữ cỡ cạnh ngắn nhưng
    dời theo vật (ô chính giữa mà model tự cắt có thể mất một đầu của vật nằm lệch)."""
    h, w = shape[:2]
    x0, y0, x1, y1 = box
    side = min(int(max(1.4 * max(x1 - x0, y1 - y0), 0.5 * min(h, w))), h, w)
    x = min(max((x0 + x1 - side) // 2, 0), w - side)
    y = min(max((y0 + y1 - side) // 2, 0), h - side)
    return x, y, side
