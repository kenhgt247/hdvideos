# -*- coding: utf-8 -*-
"""Ảnh tĩnh chuyển động 3D (kiểu "Depthflow"), miễn phí, chạy trên CPU.

1) Đoán độ sâu: mô hình Depth Anything V2 Small (Apache-2.0) dạng ONNX, nếu có file mô hình
   (biến môi trường DEPTH_MODEL hoặc engine/models/depth_small.onnx). Không có thì dùng độ sâu
   ước lượng (dưới gần, trên xa) với chuyển động nhẹ hơn — video không bao giờ hỏng vì thiếu mô hình.
2) Mỗi khung: phần gần dịch nhiều, phần xa dịch ít -> máy như đang đẩy vào / lia ngang / xoay quanh.
   Biên độ nhỏ để mép vật thể (tóc, lá) không bị kéo dãn.
"""
import math
import os

import numpy as np
from PIL import Image

try:
    import cv2
except Exception:                                   # không có OpenCV: dùng lại Ken Burns phẳng
    cv2 = None

HERE = os.path.dirname(os.path.abspath(__file__))
_SESS = None
_SESS_TRIED = False


def _model_path():
    for p in (os.environ.get('DEPTH_MODEL', ''), os.path.join(HERE, 'models', 'depth_small.onnx')):
        if p and os.path.isfile(p):
            return p
    return ''


def co_mo_hinh():
    return bool(_model_path()) and _sess() is not None


def _sess():
    global _SESS, _SESS_TRIED
    if _SESS_TRIED:
        return _SESS
    _SESS_TRIED = True
    p = _model_path()
    if not p:
        return None
    try:
        import onnxruntime as ort
        o = ort.SessionOptions()
        o.intra_op_num_threads = max(1, (os.cpu_count() or 2))
        _SESS = ort.InferenceSession(p, sess_options=o, providers=['CPUExecutionProvider'])
    except Exception as e:
        print('Không nạp được mô hình độ sâu:', e)
        _SESS = None
    return _SESS


def _do_sau_ai(rgb):
    """rgb: HxWx3 uint8 -> độ sâu HxW float32, 1 = gần, 0 = xa (hoặc None)."""
    s = _sess()
    if s is None:
        return None
    H, W = rgb.shape[:2]
    inp = s.get_inputs()[0]
    # cạnh ngắn 518 (kích thước mô hình được huấn luyện), giữ tỉ lệ ảnh, làm tròn bội của 14; lỗi thì ép vuông
    r = max(W, H) / min(W, H)
    L = int(min(1036, round(518 * r / 14) * 14))
    sizes = [((518, L) if W < H else (L, 518)), (518, 518)]
    out = None
    for (nw, nh) in sizes:
        x = cv2.resize(rgb, (nw, nh), interpolation=cv2.INTER_AREA).astype(np.float32) / 255.0
        x = (x - np.array([0.485, 0.456, 0.406], np.float32)) / np.array([0.229, 0.224, 0.225], np.float32)
        x = x.transpose(2, 0, 1)[None].astype(np.float32)
        if 'float16' in (inp.type or ''):
            x = x.astype(np.float16)
        try:
            out = s.run(None, {inp.name: x})[0]
            break
        except Exception as e:
            print('Kích thước %dx%d không chạy được, thử cách khác:' % (nw, nh), str(e)[:120])
    if out is None:
        return None
    d = np.squeeze(np.asarray(out, np.float32))
    if d.ndim != 2:
        return None
    d = cv2.resize(d, (W, H), interpolation=cv2.INTER_CUBIC)
    lo, hi = np.percentile(d, 2), np.percentile(d, 98)        # mô hình trả "nghịch đảo độ sâu": lớn = gần
    if hi - lo < 1e-6:
        return None
    return np.clip((d - lo) / (hi - lo), 0, 1).astype(np.float32)


def _do_sau_uoc_luong(rgb):
    """Không có mô hình: dưới gần, trên xa, vùng giữa-dưới nhiều chi tiết hơi gần hơn."""
    H, W = rgb.shape[:2]
    yy = np.linspace(0, 1, H, dtype=np.float32)[:, None]
    d = 0.15 + 0.7 * yy ** 1.3 + np.zeros((H, W), np.float32)
    g = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY).astype(np.float32)
    det = cv2.GaussianBlur(np.abs(cv2.Laplacian(g, cv2.CV_32F)), (0, 0), max(4, W / 60))
    det = det / (np.percentile(det, 98) + 1e-6)
    return np.clip(d + 0.15 * np.clip(det, 0, 1), 0, 1)


class Anh3D:
    """Một ảnh đã đoán độ sâu; frame(k, kieu) trả khung W×H (PIL RGB) ở tiến độ k ∈ [0,1]."""

    def __init__(self, photo, W, H):
        self.W, self.H = W, H
        self.src = np.ascontiguousarray(np.asarray(photo.convert('RGB')))
        PH, PW = self.src.shape[:2]
        d = None
        try:
            d = _do_sau_ai(self.src)
        except Exception as e:
            print('Đoán độ sâu lỗi, dùng ước lượng:', e)
        self.ai = d is not None
        if d is None:
            d = _do_sau_uoc_luong(self.src)
        # làm mượt + nở vùng gần một chút để mép vật thể gần không bị "rách"
        d = cv2.GaussianBlur(d, (0, 0), max(2.0, PW / 220))
        d = cv2.dilate(d, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
        self.d = cv2.GaussianBlur(d, (0, 0), max(1.5, PW / 400)).astype(np.float32)
        self.dm = float(np.median(self.d))                    # mặt phẳng lấy nét: phần ở độ sâu này đứng yên
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        self.ox, self.oy = xx - W / 2, yy - H / 2             # toạ độ khung ra, gốc ở giữa
        self.cx, self.cy = PW / 2, PH / 2
        self.base_s = min(PW / W, PH / H)                     # ảnh nguồn lớn hơn khung ~10%

    def frame(self, k, kieu=0):
        k = max(0.0, min(1.0, k))
        e = 0.5 - 0.5 * math.cos(math.pi * k)                 # vào/ra êm
        amp = 1.0 if self.ai else 0.6                         # độ sâu ước lượng: chuyển động nhẹ hơn
        W, H = self.W, self.H
        # tham số máy quay theo kiểu chuyển động
        if kieu % 3 == 0:                                     # đẩy máy vào: gần phóng nhanh hơn xa
            zoom, par, px, py = 1.0 + 0.06 * e, 0.075 * e * amp, 0.0, 0.0
        elif kieu % 3 == 1:                                   # lia ngang: gần trượt nhiều hơn xa
            zoom, par, px, py = 1.03, 0.0, (e - 0.5) * 0.055 * W * amp, 0.0
        else:                                                 # xoay quanh nhẹ (vòng cung) + đẩy vào chút
            a = math.pi * (0.25 + 1.0 * e)
            zoom, par, px, py = 1.02 + 0.03 * e, 0.03 * e * amp, math.cos(a) * 0.035 * W * amp, math.sin(a) * 0.02 * H * amp
        s = self.base_s / zoom
        mx = self.cx + self.ox * s
        my = self.cy + self.oy * s
        # lấy độ sâu ở vị trí nguồn (ước lượng), rồi dịch theo độ sâu: gần (d lớn) dịch nhiều
        for _ in range(2):
            dd = cv2.remap(self.d, mx, my, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE) - self.dm
            f = 1.0 / (1.0 + par * dd)
            mx = self.cx + self.ox * s * f - px * dd * self.base_s
            my = self.cy + self.oy * s * f - py * dd * self.base_s
        out = cv2.remap(self.src, mx.astype(np.float32), my.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)
        return Image.fromarray(out, 'RGB')


_CACHE = {}


def anh3d(photo, W, H):
    """Ảnh 3D cho một ảnh (nhớ lại theo id để mỗi ảnh chỉ đoán độ sâu một lần). None nếu thiếu OpenCV."""
    if cv2 is None:
        return None
    key = (id(photo), W, H)
    if key not in _CACHE:
        _CACHE[key] = Anh3D(photo, W, H)
    return _CACHE[key]


def do_sau_anh(rgb):
    """Độ sâu thô (1 = gần) cho ảnh bất kỳ: AI nếu có mô hình, không thì ước lượng. Trả (độ sâu, có_AI)."""
    d = None
    try:
        d = _do_sau_ai(rgb)
    except Exception as e:
        print('Đoán độ sâu lỗi:', e)
    return (d, True) if d is not None else (_do_sau_uoc_luong(rgb), False)
