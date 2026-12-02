"""Không khí cho Video Ngẫm (học từ các mẫu LumReels: "khung hình không bao giờ đứng im").

- Hạt theo cảnh: bụi nắng, lá rơi, đom đóm / hạt sáng — mỗi hạt có độ sâu riêng nên trôi lệch
  nhau khi máy quay di chuyển (parallax); vài chiếc lá to, mờ bay ngang trước mặt nhân vật (tiền cảnh).
- Tia nắng chéo lung linh chậm cho cảnh có nắng.
- Lớp "chất phim": hạt nhiễu rất nhẹ, góc tối (vignette), đèn chập chờn ±2–3% cho cảnh đêm/sân khấu.
Mọi thứ là hàm thuần của thời gian t (cùng t ra cùng khung), không cần ảnh ngoài.
"""
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

# cảnh -> (các loại hạt, tia nắng (gốc x, gốc y theo tỉ lệ khung, màu, độ mạnh) hoặc None, chập chờn)
CANH = {
    'san_vuon':    (('bui', 'la'), (-0.15, 0.30, (255, 214, 150), 0.42), 0.0),
    'hien_nha':    (('la', 'bui'), (1.05, -0.05, (255, 236, 190), 0.36), 0.0),
    'thien_nhien': (('bui', 'la'), (0.30, 0.42, (255, 196, 140), 0.34), 0.0),
    'duong':       (('la', 'bui'), (1.10, 0.02, (255, 240, 205), 0.30), 0.0),
    'cafe':        (('la', 'bui'), (1.10, 0.48, (255, 206, 140), 0.42), 0.0),
    'phong':       (('bui',), (-0.05, 0.12, (255, 232, 190), 0.40), 0.0),
    'pho':         (('dom',), None, 0.025),
    'san_khau':    (('bui_den',), None, 0.03),
}

LA_MAU = [(196, 140, 52), (168, 120, 40), (120, 140, 52), (210, 160, 70), (150, 96, 40)]


def _soft_dot(r, rgb, core=0.35):
    S = int(r * 4) + 4
    y, x = np.mgrid[0:S, 0:S].astype(np.float32)
    d = np.hypot(x - S / 2 + 0.5, y - S / 2 + 0.5) / r
    a = np.clip(np.exp(-d * d * 1.6) + core * np.exp(-d * d * 9), 0, 1)
    im = np.zeros((S, S, 4), np.uint8)
    im[..., :3] = rgb
    im[..., 3] = (a * 255).astype(np.uint8)
    return Image.fromarray(im, 'RGBA')


def _leaf(L, rgb):
    W_ = int(L * 1.2) + 6
    im = Image.new('RGBA', (W_, W_), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = W_ / 2
    pts = []
    for k in range(25):
        u = k / 24
        pts.append((c - L / 2 + L * u, c - L * 0.22 * math.sin(math.pi * u) ** 0.8))
    for k in range(24, -1, -1):
        u = k / 24
        pts.append((c - L / 2 + L * u, c + L * 0.22 * math.sin(math.pi * u) ** 0.8))
    d.polygon(pts, fill=rgb + (235,))
    dk = tuple(max(0, v - 45) for v in rgb)
    d.line([(c - L / 2, c), (c + L / 2, c)], fill=dk + (200,), width=max(1, int(L / 18)))
    d.line([(c - L / 2 - L * 0.12, c + L * 0.03), (c - L / 2, c)], fill=dk + (230,), width=max(1, int(L / 14)))
    return im


class KhongKhi:
    def __init__(self, scene, W, H, seed=11):
        self.W, self.H = W, H
        cfg = CANH.get(scene, (('bui',), None, 0.0))
        kinds, ray, self.flick = cfg
        rng = np.random.default_rng(seed)
        self.parts = []                                      # mỗi hạt: dict tham số
        self.spr = {}
        for kind in kinds:
            if kind in ('bui', 'bui_den'):
                n = 34 if kind == 'bui' else 40
                for _ in range(n):
                    dep = rng.uniform(0.5, 1.3)
                    r = rng.uniform(2.0, 5.5) * dep
                    self.parts.append(dict(k='dot', x=rng.uniform(0, 1), y=rng.uniform(0.05, 0.9) if kind == 'bui' else rng.uniform(0.15, 0.75),
                                           vx=rng.uniform(-6, 10), vy=rng.uniform(-14, -3), dep=dep, r=r, ph=rng.uniform(0, 6.3),
                                           tw=rng.uniform(0.25, 0.7), a=rng.uniform(0.35, 0.8) * (1.0 if kind == 'bui' else 0.85),
                                           rgb=(255, 236, 196) if kind == 'bui' else (255, 246, 222),
                                           cx=(0.5 if kind == 'bui_den' else None)))
            elif kind == 'dom':
                for _ in range(26):
                    dep = rng.uniform(0.5, 1.4)
                    self.parts.append(dict(k='dot', x=rng.uniform(0, 1), y=rng.uniform(0.15, 0.95), vx=rng.uniform(-5, 5), vy=rng.uniform(-22, -8),
                                           dep=dep, r=rng.uniform(5, 13) * dep, ph=rng.uniform(0, 6.3), tw=rng.uniform(0.4, 0.9),
                                           a=rng.uniform(0.35, 0.75), rgb=(255, 200, 110), cx=None))
            elif kind == 'la':
                for j in range(9):
                    near = j < 2                                   # 2 chiếc lá tiền cảnh: to, mờ, bay nhanh trước mặt nhân vật
                    dep = rng.uniform(1.9, 2.4) if near else rng.uniform(0.6, 1.2)
                    self.parts.append(dict(k='la', x=rng.uniform(0, 1), y=rng.uniform(0, 1), vx=rng.uniform(25, 60) * dep, vy=rng.uniform(45, 80) * dep,
                                           dep=dep, L=rng.uniform(22, 34) * dep, ph=rng.uniform(0, 6.3), sw=rng.uniform(0.6, 1.1),
                                           rot=rng.uniform(40, 120) * rng.choice([-1, 1]), a=0.75 if near else 0.95,
                                           rgb=LA_MAU[int(rng.integers(len(LA_MAU)))], near=near, cy=rng.uniform(0, 1)))
        # tia nắng: 2 lớp tia lệch pha, trộn lung linh theo t (tính ở 1/4 độ phân giải rồi phóng to 1 lần)
        self.ray = None
        if ray:
            ox, oy, rgb, k = ray
            w4, h4 = W // 4, H // 4
            y, x = np.mgrid[0:h4, 0:w4].astype(np.float32)
            dx, dy = x - ox * w4, y - oy * h4
            ang = np.arctan2(dy, dx)
            dist = np.hypot(dx, dy) / h4
            fall = np.exp(-dist * 1.25) * np.clip(dist * 6, 0, 1)
            lays = []
            for f, ph in ((9.0, 0.0), (13.0, 1.7)):
                b = np.abs(np.sin(ang * f + ph + 0.6 * np.sin(ang * 3.1))) ** 10
                b2 = Image.fromarray((np.clip(b * fall, 0, 1) * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3))
                lays.append(np.asarray(b2.resize((W, H), Image.BILINEAR), np.uint16))
            self.ray = (lays, np.array(rgb, np.uint16), k)
        # góc tối + hạt phim
        yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
        d = np.hypot((xx - W / 2) / (W * 0.62), (yy - H * 0.46) / (H * 0.62))
        self.vig = (256 * (1 - 0.32 * np.clip((d - 0.55) / 0.6, 0, 1) ** 1.6)).astype(np.uint16)[..., None]   # góc tối tối đa ~32%
        g = np.random.default_rng(3)
        # hạt mềm (tính ở 1/3 độ phân giải), đổi 3 lần/giây: đủ thấy "chất phim" mà file không phình to
        self.grain = [g.normal(0, 1.8, (H // 3, W // 3)).astype(np.float32) for _ in range(4)]
        self.grain = [np.round(np.asarray(Image.fromarray(x).resize((W, H), Image.BILINEAR), np.float32)).astype(np.int16)[..., None] for x in self.grain]

    # ---------------------------------------------------------------- hạt
    def _dot(self, r, rgb):
        key = ('d', int(r * 2), rgb)
        if key not in self.spr:
            self.spr[key] = _soft_dot(max(1.0, int(r * 2) / 2), rgb)
        return self.spr[key]

    def _la(self, p, ang):
        key = ('l', int(p['L']), p['rgb'], int(ang) // 15 % 24, p['near'])
        if key not in self.spr:
            im = _leaf(int(p['L']), p['rgb']).rotate((int(ang) // 15 % 24) * 15, resample=Image.BICUBIC, expand=True)
            if p['near']:
                im = im.filter(ImageFilter.GaussianBlur(p['L'] * 0.09))
            self.spr[key] = im
        return self.spr[key]

    def hat(self, panel, t, cam=(1.0, 0.0, 0.0), alpha=1.0, chi_tien_canh=None):
        """Vẽ hạt lên panel (RGBA W×H). cam = (z, x0, y0) thế giới của máy quay để lệch theo độ sâu.
        chi_tien_canh: None = vẽ hết; False = chỉ lớp sau; True = chỉ lá tiền cảnh."""
        if alpha <= 0.02:
            return
        W, H = self.W, self.H
        z, cx0, cy0 = cam
        zz = z ** 0.5
        for p in self.parts:
            near = p.get('near', False)
            if chi_tien_canh is not None and near != chi_tien_canh:
                continue
            dep = p['dep']
            if p['k'] == 'dot':
                x = p['x'] * W + p['vx'] * t + 14 * math.sin(t * 0.5 + p['ph']) - cx0 * z * dep * 0.6
                y = p['y'] * H + p['vy'] * t + 10 * math.sin(t * 0.37 + p['ph'] * 1.3) - cy0 * z * dep * 0.6
                x %= (W + 60); y %= (H + 60)
                x -= 30; y -= 30
                if p.get('cx') is not None:                    # bụi trong luồng đèn sân khấu: dồn về giữa
                    x = W * 0.5 + (x - W * 0.5) * 0.45
                tw = 0.5 + 0.5 * math.sin(t * 2 * math.pi * p['tw'] + p['ph'])
                a = p['a'] * (0.35 + 0.65 * tw) * alpha
                im = self._dot(p['r'] * zz, p['rgb'])
                if a < 0.98:
                    im = im.copy(); im.putalpha(im.getchannel('A').point(lambda v, a=a: int(v * a)))
                _put(panel, im, int(x - im.width / 2), int(y - im.height / 2))
            else:
                per = (H + 300) / p['vy']                       # mỗi chiếc lá rơi hết khung rồi quay lại từ trên
                u = (t / per + p['cy']) % 1.0
                n = int(t / per + p['cy'])
                x = (p['x'] + 0.37 * n) % 1.0 * W + p['vx'] * u * per + 60 * p['sw'] * math.sin(u * per * 1.7 + p['ph']) - cx0 * z * dep * 0.5
                y = -150 + u * (H + 300) - cy0 * z * dep * 0.3
                x = (x + 200) % (W + 400) - 200
                ang = p['rot'] * u * per + 35 * math.sin(u * per * 1.7 + p['ph'])
                im = self._la(p, ang)
                if p['near']:
                    im = im.resize((max(1, int(im.width * zz)), max(1, int(im.height * zz))), Image.BILINEAR)
                a = p['a'] * alpha
                if a < 0.98:
                    im = im.copy(); im.putalpha(im.getchannel('A').point(lambda v, a=a: int(v * a)))
                _put(panel, im, int(x - im.width / 2), int(y - im.height / 2))

    # ---------------------------------------------------------------- tia nắng + chất phim
    def phim(self, img, t, tia=1.0):
        """img: PIL RGB/RGBA W×H -> PIL RGB đã có tia nắng, chập chờn, góc tối, hạt phim."""
        a = np.asarray(img.convert('RGB'), np.uint16)
        if self.ray is not None and tia > 0.02:
            (l1, l2), rgb, k = self.ray
            w1 = int(256 * k * tia * (0.55 + 0.45 * math.sin(t * 0.55)))
            w2 = int(256 * k * tia * (0.55 + 0.45 * math.sin(t * 0.41 + 2.1)))
            li = (l1 * w1 + l2 * w2) >> 8                       # 0..255 (đơn kênh)
            # pha kiểu "screen": a + (255 - a) * li * màu / 255²
            a = a + (((255 - a) * ((li[..., None] * rgb) >> 8)) >> 8)
        m = self.vig
        if self.flick:
            f = 1 + self.flick * (0.6 * math.sin(t * 7.3) + 0.4 * math.sin(t * 12.9 + 1.3)) * (0.5 + 0.5 * math.sin(t * 1.1))
            m = (m * f).astype(np.uint16)
        a = (a.astype(np.uint32) * m) >> 8                      # uint32: đèn chập chờn sáng >100% không bị tràn số
        out = np.minimum(a, 255).astype(np.int16) + self.grain[int(t * 3) % len(self.grain)]
        return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8), 'RGB')


def _put(dst, im, x, y):
    W, H = dst.size
    if x >= W or y >= H or x + im.width <= 0 or y + im.height <= 0:
        return
    x0, y0 = max(0, -x), max(0, -y)
    x1, y1 = min(im.width, W - x), min(im.height, H - y)
    dst.alpha_composite(im.crop((x0, y0, x1, y1)), (x + x0, y + y0))
