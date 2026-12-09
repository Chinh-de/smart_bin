"""Từ xác suất 8 lớp -> thùng, theo config/bins.json.

Chọn LỚP có xác suất cao nhất (không cộng xác suất các lớp trong cùng thùng), thùng = thùng của lớp đó.
Xác suất của lớp đó < confident_threshold -> uncertain_bin. Lớp nào vào thùng nào do bins.json (chỉnh được trên web)."""
import logging
from dataclasses import dataclass, field

log = logging.getLogger(__name__)


def assign_class(bins, cls, bid):
    """Bỏ `cls` khỏi thùng đang giữ nó, thêm vào thùng `bid` (bins: danh sách thùng kiểu bins.json)."""
    for b in bins:
        if cls in b["classes"]:
            b["classes"].remove(cls)
    next(b for b in bins if b["id"] == bid)["classes"].append(cls)


@dataclass
class Decision:
    bin: dict                       # mục trong bins.json (id, name, pan, tilt_dir, classes)
    top_class: str
    top_prob: float
    top3: list = field(default_factory=list)
    bin_probs: dict = field(default_factory=dict)
    uncertain: bool = False
    message: str | None = None      # ghi chú lý do (ưu tiên / không chắc chắn)

    @property
    def bin_id(self):
        return self.bin["id"]

    @property
    def bin_name(self):
        return self.bin["name"]


class Decider:
    def __init__(self, cfg, classes):
        self.classes = list(classes)
        self.bins = {b["id"]: b for b in cfg["bins"]}
        if len(self.bins) != len(cfg["bins"]):
            raise ValueError("bins.json: id thùng bị trùng")
        self.conf_th = cfg["confident_threshold"]
        self.uncertain_bin = cfg["uncertain_bin"]

        if self.uncertain_bin not in self.bins:
            raise ValueError(f"bins.json: uncertain_bin={self.uncertain_bin} không có trong bins")
        self.class_bin = {}
        for b in cfg["bins"]:
            for c in b["classes"]:
                if c in self.class_bin:
                    raise ValueError(f"bins.json: lớp '{c}' nằm ở 2 thùng {self.class_bin[c]} và {b['id']}")
                self.class_bin[c] = b["id"]
        for c in set(self.class_bin) - set(self.classes):
            raise ValueError(f"bins.json có lớp '{c}' không có trong labels.json")
        for c in set(self.classes) - set(self.class_bin):
            log.warning("Lớp '%s' không thuộc thùng nào -> tính vào thùng %s", c, self.uncertain_bin)

    def decide(self, probs):
        p = dict(zip(self.classes, map(float, probs)))
        ranked = sorted(p.items(), key=lambda kv: -kv[1])
        base = dict(top_class=ranked[0][0], top_prob=round(ranked[0][1], 4),
                    top3=[[c, round(v, 4)] for c, v in ranked[:3]])

        top, top_p = ranked[0]
        bid = self.class_bin.get(top, self.uncertain_bin)
        base["bin_probs"] = {str(bid): round(top_p, 4)}      # xác suất của lớp thắng, ghi dưới thùng của nó
        if top_p < self.conf_th:
            return Decision(self.bins[self.uncertain_bin], **base, uncertain=True,
                            message=f"Không chắc chắn ({top} {top_p:.2f} < {self.conf_th}) -> thùng mặc định")
        return Decision(self.bins[bid], **base)

    def set_class_bin(self, cls, bid):
        """Chuyển lớp `cls` sang thùng `bid` (bins.json đang dùng cũng đổi theo)."""
        assign_class(list(self.bins.values()), cls, bid)
        self.class_bin[cls] = bid
