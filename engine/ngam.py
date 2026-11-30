# -*- coding: utf-8 -*-
"""VIDEO NGẪM (dọc 9:16, 25–45 giây) cho ngam.vn: nhân vật "Cậu Ngẫm" vẽ hoàn toàn bằng code
(đầu bong bóng lời thoại, kính tròn, áo xanh ngọc) – chớp mắt, mấp máy miệng theo giọng, đổi tư thế, đi bộ.

job = {
  "kind": "ngam",
  "ngam": {"tieu_de": "Túi có tiền|Đời mới tự tin", "cau_goc": "câu trích", "tac_gia": "...", "link": "https://www.ngam.blog/quote/...",
           "canh": [{"loi": "lời thoại", "tu_the": "suy_nghi|vui|buon|di_bo|ngo_ra|chi|noi", "boi_canh": "pho|phong|cafe|duong|san_khau|thien_nhien",
                     "do_vat": "tien|vi|dien_thoai|sach|tim|dong_ho|can|khong"}],
           "ket": "lời đọc kết (thường là câu gốc)"},
  "voice": "...", "vieneu_voice": "...", "rate": 0, "nen_am": true
}
"""
import json, math, os, re, subprocess, sys, tempfile, time, traceback, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import engine as E  # noqa: E402
import tintuc as T  # noqa: E402
import bantin as B  # noqa: E402
from tintuc import F, plain, SR  # noqa: E402

W, H, FPS = 1080, 1920, 30
BG = (35, 39, 46)
INK = (34, 49, 63)
HEAD = (255, 248, 231)
SHIRT = (46, 139, 122)
PANTS = (34, 49, 63)
SKIN = (242, 201, 160)
YEL = (255, 212, 0)
ORG = (255, 84, 46)
PX0, PY0, PW, PH = 0, 600, 1080, 860          # khung cảnh giữa màn hình
S = 3                                          # vẽ to gấp 3 rồi thu nhỏ cho mịn nét
CW, CH = 420, 720                              # khung vẽ nhân vật (điểm gốc: giữa, đỉnh)
POSES = ('noi', 'suy_nghi', 'vui', 'buon', 'di_bo', 'ngo_ra', 'chi')
SCENES = ('pho', 'phong', 'cafe', 'duong', 'san_khau', 'thien_nhien')
PROPS = ('tien', 'vi', 'dien_thoai', 'sach', 'tim', 'dong_ho', 'can')


# ------------------------------------------------------------------ vẽ cơ bản (toạ độ đã nhân S)
class Pen:
    def __init__(self, w, h, ox=0, oy=0):
        self.im = Image.new('RGBA', (w * S, h * S), (0, 0, 0, 0))
        self.d = ImageDraw.Draw(self.im)
        self.ox, self.oy = ox, oy

    def p(self, x, y):
        return ((x + self.ox) * S, (y + self.oy) * S)

    def line(self, pts, col, w, outline=INK, ow=5):
        P = [self.p(*q) for q in pts]
        if outline:
            self._thick(P, outline, (w + ow * 2) * S)
        self._thick(P, col, w * S)

    def _thick(self, P, col, wd):
        self.d.line(P, fill=col, width=int(wd), joint='curve')
        r = wd / 2
        for x, y in (P[0], P[-1]):
            self.d.ellipse((x - r, y - r, x + r, y + r), fill=col)

    def circle(self, x, y, r, fill, outline=INK, ow=5):
        X, Y = self.p(x, y)
        self.d.ellipse((X - r * S, Y - r * S, X + r * S, Y + r * S), fill=fill, outline=outline, width=int(ow * S) if outline else 0)

    def ellipse(self, x, y, rx, ry, fill, outline=INK, ow=5):
        X, Y = self.p(x, y)
        self.d.ellipse((X - rx * S, Y - ry * S, X + rx * S, Y + ry * S), fill=fill, outline=outline, width=int(ow * S) if outline else 0)

    def poly(self, pts, fill, outline=INK, ow=5):
        P = [self.p(*q) for q in pts]
        self.d.polygon(P, fill=fill)
        if outline:
            self.d.line(P + [P[0]], fill=outline, width=int(ow * S), joint='curve')

    def arc(self, x, y, rx, ry, a0, a1, col=INK, w=5):
        X, Y = self.p(x, y)
        self.d.arc((X - rx * S, Y - ry * S, X + rx * S, Y + ry * S), a0, a1, fill=col, width=int(w * S))

    def rect(self, x0, y0, x1, y1, fill, outline=INK, ow=5, r=0):
        a, b = self.p(x0, y0); c, e = self.p(x1, y1)
        self.d.rounded_rectangle((a, b, c, e), radius=r * S, fill=fill, outline=outline, width=int(ow * S) if outline else 0)

    def glow(self, pts, rgba):
        """Vùng sáng trong suốt (đèn chiếu) – vẽ lớp riêng rồi phủ lên cho đúng độ trong."""
        ov = Image.new('RGBA', self.im.size, (0, 0, 0, 0))
        ImageDraw.Draw(ov).polygon([self.p(*q) for q in pts], fill=rgba)
        self.im.alpha_composite(ov)

    def done(self):
        im = self.im
        return im.resize((im.width // S, im.height // S), Image.LANCZOS)


def bubble(cx, cy, a, b, n=2.6, k=72):
    pts = []
    for i in range(k):
        t = 2 * math.pi * i / k
        c, s = math.cos(t), math.sin(t)
        x = cx + a * math.copysign(abs(c) ** (2 / n), c)
        y = cy + b * math.copysign(abs(s) ** (2 / n), s)
        pts.append((x, y))
    return pts


# ------------------------------------------------------------------ nhân vật
HX, HY = 0, 170          # tâm đầu
def head_img(eyes, mouth, brow, tilt=0, extra=None):
    pen = Pen(CW, 330, ox=CW // 2, oy=0)
    pts = bubble(HX, HY, 118, 104)
    # đuôi bong bóng (cằm) phía dưới bên trái
    tail = [(-62, 250), (-92, 300), (-28, 262)]
    pen.poly(tail, HEAD, ow=6)
    pen.poly(pts, HEAD, ow=6)
    pen.d.polygon([pen.p(-58, 246), pen.p(-84, 290), pen.p(-32, 258)], fill=HEAD)
    # kính
    for ex in (-44, 44):
        pen.circle(ex, HY, 38, (255, 255, 255), ow=6)
    pen.line([(-6, HY), (6, HY)], INK, 5, outline=None)
    pen.line([(-82, HY - 4), (-112, HY - 12)], INK, 5, outline=None)
    pen.line([(82, HY - 4), (112, HY - 12)], INK, 5, outline=None)
    # mắt
    for ex in (-44, 44):
        if eyes == 'nham':
            pen.arc(ex, HY + 2, 14, 8, 20, 160, w=6)
        elif eyes == 'cuoi':
            pen.arc(ex, HY + 10, 15, 13, 200, 340, w=6)
        elif eyes == 'len':
            pen.circle(ex + 6, HY - 10, 11, INK, outline=None)
            pen.circle(ex + 10, HY - 14, 3.5, (255, 255, 255), outline=None)
        else:
            pen.circle(ex, HY + 2, 11, INK, outline=None)
            pen.circle(ex + 4, HY - 2, 3.5, (255, 255, 255), outline=None)
    # lông mày
    if brow == 'buon':
        pen.line([(-70, HY - 50), (-24, HY - 60)], INK, 7, outline=None)
        pen.line([(24, HY - 60), (70, HY - 50)], INK, 7, outline=None)
    elif brow == 'nghi':
        pen.line([(-70, HY - 56), (-22, HY - 56)], INK, 7, outline=None)
        pen.line([(22, HY - 64), (70, HY - 54)], INK, 7, outline=None)
    elif brow == 'vui':
        pen.arc(-46, HY - 52, 22, 10, 200, 340, w=7)
        pen.arc(46, HY - 52, 22, 10, 200, 340, w=7)
    else:
        pen.line([(-68, HY - 54), (-24, HY - 56)], INK, 7, outline=None)
        pen.line([(24, HY - 56), (68, HY - 54)], INK, 7, outline=None)
    # miệng
    my = HY + 62
    if mouth == 'mo':
        pen.ellipse(4, my + 4, 17, 13, (180, 52, 52), ow=5)
        pen.ellipse(4, my + 10, 9, 5, (240, 128, 128), outline=None)
    elif mouth == 'cuoi':
        pen.d.chord((pen.p(-22, my - 18)[0], pen.p(-22, my - 18)[1], pen.p(30, my + 22)[0], pen.p(30, my + 22)[1]), 0, 180,
                    fill=(180, 52, 52), outline=INK, width=5 * S)
    elif mouth == 'buon':
        pen.arc(4, my + 14, 16, 10, 200, 340, w=6)
    else:
        pen.line([(-8, my), (16, my - 2)], INK, 6, outline=None)
    if extra == 'ma_hong':
        for ex in (-80, 80):
            pen.ellipse(ex, HY + 44, 14, 8, (244, 163, 163), outline=None)
    if extra == 'nuoc_mat':
        pen.poly([(66, HY + 34), (58, HY + 58), (74, HY + 58)], (111, 168, 220), outline=None)
        pen.circle(66, HY + 60, 8, (111, 168, 220), outline=None)
    im = pen.done()
    if tilt:
        im = im.rotate(tilt, resample=Image.BICUBIC, center=(CW // 2, HY + 100))
    return im


def body_img(pose, ph=0.0):
    """Thân, tay, chân theo tư thế; ph: nhịp bước (radian) khi đi bộ."""
    pen = Pen(CW, CH, ox=CW // 2, oy=0)
    sw = math.sin(ph)
    # chân
    if pose == 'di_bo':
        lf, rf = (-28 - 46 * sw, 668), (28 + 46 * sw, 668)
    else:
        lf, rf = (-32, 668), (32, 668)
    for hip, foot in (((-28, 470), lf), ((28, 470), rf)):
        pen.line([hip, foot], PANTS, 34)
        pen.ellipse(foot[0] + (6 if foot[0] > 0 else -6), foot[1] + 8, 26, 13, INK, outline=None)
    # thân áo
    pen.poly([(-62, 300), (62, 300), (76, 486), (-76, 486)], SHIRT, ow=6)
    pen.poly([(-20, 300), (0, 334), (20, 300)], HEAD, ow=4)
    pen.line([(0, 336), (0, 470)], (36, 112, 98), 4, outline=None)
    for by in (370, 420):
        pen.circle(0, by, 4, (255, 255, 255), outline=None)
    # tay: (vai, khuỷu, bàn tay)
    L, R = (-58, 318), (58, 318)
    if pose == 'suy_nghi':
        arms = [(L, (-78, 400), (-72, 470)), (R, (96, 400), (34, 268))]
    elif pose == 'vui':
        arms = [(L, (-118, 270), (-128, 196)), (R, (118, 270), (128, 196))]
    elif pose == 'buon':
        arms = [(L, (-66, 400), (-50, 474)), (R, (66, 400), (50, 474))]
    elif pose == 'ngo_ra':
        arms = [(L, (-78, 400), (-72, 470)), (R, (110, 260), (116, 176))]
    elif pose == 'chi':
        arms = [(L, (-78, 400), (-72, 470)), (R, (132, 330), (204, 300))]
    elif pose == 'di_bo':
        arms = [(L, (-80 + 26 * sw, 398), (-74 + 52 * sw, 468)), (R, (80 - 26 * sw, 398), (74 - 52 * sw, 468))]
    else:  # noi: tay mở ra phía trước như đang giảng giải
        arms = [(L, (-92, 392), (-120, 350)), (R, (86, 400), (78, 472))]
    for sh, el, hd in arms:
        pen.line([sh, el, hd], SHIRT, 28)
        pen.circle(hd[0], hd[1], 17, SKIN, ow=5)
    return pen.done(), {'tay_phai': arms[1][2], 'tay_trai': arms[0][2]}


_CACHE = {}


def character(pose, eyes, mouth, ph=0.0):
    """Ảnh nhân vật hoàn chỉnh (RGBA CW x CH) + vị trí bàn tay."""
    step = round((ph % (2 * math.pi)) / (2 * math.pi) * 12) % 12 if pose == 'di_bo' else 0
    key = (pose, eyes, mouth, step)
    if key in _CACHE:
        return _CACHE[key]
    body, hands = body_img(pose, step / 12 * 2 * math.pi)
    brow = {'buon': 'buon', 'suy_nghi': 'nghi', 'vui': 'vui', 'ngo_ra': 'vui'}.get(pose, 'thuong')
    if eyes == 'mo':
        eyes2 = {'vui': 'cuoi', 'suy_nghi': 'len', 'ngo_ra': 'mo'}.get(pose, 'mo')
    else:
        eyes2 = 'nham'
    mouth2 = mouth if mouth == 'mo' else {'vui': 'cuoi', 'ngo_ra': 'cuoi', 'buon': 'buon'}.get(pose, 'thuong')
    extra = {'vui': 'ma_hong', 'buon': 'nuoc_mat', 'ngo_ra': 'ma_hong'}.get(pose)
    head = head_img(eyes2, mouth2, brow, tilt=-8 if pose == 'buon' else (5 if pose == 'suy_nghi' else 0), extra=extra)
    im = Image.new('RGBA', (CW, CH), (0, 0, 0, 0))
    im.alpha_composite(body)
    im.alpha_composite(head, (0, 0))
    if pose == 'suy_nghi':                                  # bàn tay chống cằm vẽ đè lên đầu
        pen = Pen(CW, CH, ox=CW // 2)
        pen.circle(34, 268, 17, SKIN, ow=5)
        for i, (dx, dy, r) in enumerate(((92, 54, 9), (116, 24, 13), (146, -10, 18))):
            pen.circle(dx, dy + 20, r, (255, 255, 255, 230), ow=4)
        im.alpha_composite(pen.done())
    if pose == 'ngo_ra':                                    # bóng đèn sáng
        pen = Pen(CW, CH + 200, ox=CW // 2, oy=200)
        bx, by = 0, -90
        for a in range(0, 360, 40):
            c, s_ = math.cos(math.radians(a)), math.sin(math.radians(a))
            pen.line([(bx + 58 * c, by + 58 * s_), (bx + 84 * c, by + 84 * s_)], YEL, 8, outline=None)
        pen.circle(bx, by, 42, (255, 228, 92), ow=6)
        pen.rect(bx - 18, by + 38, bx + 18, by + 62, (160, 160, 170), ow=5, r=4)
        big = pen.done()
        im2 = Image.new('RGBA', (CW, CH + 200), (0, 0, 0, 0))
        im2.alpha_composite(im, (0, 200))
        im2.alpha_composite(big)
        im = im2
    _CACHE[key] = (im, hands)
    return _CACHE[key]


# ------------------------------------------------------------------ đồ vật
def prop_img(kind):
    pen = Pen(200, 200, ox=100, oy=100)
    if kind == 'tien':
        for i in range(5):
            pen.ellipse(-30, 50 - i * 16, 40, 14, (255, 200, 40), ow=5)
        pen.rect(0, -40, 86, 8, (120, 190, 110), ow=5, r=6)
        pen.circle(43, -16, 14, (90, 160, 90), ow=4)
    elif kind == 'vi':
        pen.rect(-70, -40, 70, 50, (140, 90, 50), ow=6, r=14)
        pen.rect(10, -10, 76, 24, (110, 70, 40), ow=5, r=8)
        pen.circle(48, 7, 6, YEL, ow=3)
    elif kind == 'dien_thoai':
        pen.rect(-38, -70, 38, 70, (40, 44, 52), ow=6, r=12)
        pen.rect(-28, -56, 28, 50, (120, 200, 230), outline=None, r=4)
        pen.circle(0, 60, 5, (200, 200, 200), outline=None)
    elif kind == 'sach':
        for i, c in enumerate(((200, 70, 60), (46, 139, 122), (232, 163, 61))):
            pen.rect(-70 + i * 6, 30 - i * 30, 70 + i * 6, 56 - i * 30, c, ow=5, r=4)
    elif kind == 'tim':
        pts = []
        for i in range(60):
            t = 2 * math.pi * i / 60
            pts.append((3.6 * 16 * math.sin(t) ** 3, -3.6 * (13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))))
        pen.poly(pts, (226, 60, 70), ow=6)
    elif kind == 'dong_ho':
        pen.circle(0, 0, 64, (255, 255, 255), ow=7)
        pen.line([(0, 0), (0, -40)], INK, 7, outline=None)
        pen.line([(0, 0), (28, 14)], INK, 7, outline=None)
        pen.circle(0, 0, 6, INK, outline=None)
    elif kind == 'can':
        pen.line([(0, 70), (0, -50)], (120, 120, 130), 8)
        pen.line([(-70, -40), (70, -40)], (120, 120, 130), 7)
        for sx in (-70, 70):
            pen.line([(sx, -40), (sx - 22, 10)], (150, 150, 160), 3, outline=None)
            pen.line([(sx, -40), (sx + 22, 10)], (150, 150, 160), 3, outline=None)
            pen.d.chord((*pen.p(sx - 32, -6), *pen.p(sx + 32, 26)), 0, 180, fill=(200, 200, 210), outline=INK, width=4 * S)
        pen.ellipse(70, 0, 14, 8, (255, 200, 40), ow=3)
        pen.rect(-30, 66, 30, 80, (120, 120, 130), ow=5, r=4)
    else:
        return None
    return pen.done()


# ------------------------------------------------------------------ bối cảnh (khung PW x PH)
def scene_img(kind, seed=0):
    rng = np.random.default_rng(seed + hash(kind) % 1000)
    pen = Pen(PW, PH)
    d, p = pen.d, pen.p

    def R(x0, y0, x1, y1, c):
        d.rectangle((*p(x0, y0), *p(x1, y1)), fill=c)
    if kind == 'pho':
        R(0, 0, PW, PH, (28, 40, 70))
        for i in range(30):
            x, y = rng.uniform(0, PW), rng.uniform(0, 300)
            pen.circle(x, y, rng.uniform(1.5, 3), (230, 230, 255), outline=None)
        x = -20
        while x < PW:
            w, h = rng.uniform(110, 190), rng.uniform(260, 560)
            R(x, PH - 160 - h, x + w, PH - 160, tuple(int(c) for c in rng.choice([(44, 58, 96), (52, 66, 104), (38, 50, 86)])))
            for wy in np.arange(PH - 140 - h, PH - 190, 46):
                for wx in np.arange(x + 16, x + w - 30, 36):
                    if rng.random() < 0.55:
                        R(wx, wy, wx + 18, wy + 24, (255, 214, 110))
            x += w + rng.uniform(4, 20)
        R(0, PH - 160, PW, PH, (60, 64, 74))
        for x in range(0, PW, 140):
            R(x, PH - 84, x + 70, PH - 76, (220, 220, 220))
    elif kind == 'phong':
        R(0, 0, PW, PH, (232, 222, 204))
        R(0, PH - 170, PW, PH, (168, 124, 88))
        pen.rect(640, 120, 960, 420, (170, 215, 240), ow=10, r=6)
        pen.line([(800, 120), (800, 420)], INK, 6, outline=None)
        pen.line([(640, 270), (960, 270)], INK, 6, outline=None)
        pen.rect(110, 160, 300, 320, (240, 200, 120), ow=8, r=4)
        pen.circle(205, 240, 40, (232, 120, 90), outline=None)
        pen.rect(700, PH - 320, 1040, PH - 290, (130, 90, 60), ow=6, r=4)
        pen.rect(720, PH - 290, 740, PH - 170, (110, 74, 48), outline=None)
        pen.rect(1000, PH - 290, 1020, PH - 170, (110, 74, 48), outline=None)
        pen.ellipse(830, PH - 340, 40, 22, (60, 130, 80), ow=5)
    elif kind == 'cafe':
        R(0, 0, PW, PH, (92, 62, 46))
        for x in range(0, PW, 60):
            R(x, 0, x + 4, PH - 170, (80, 52, 38))
        R(0, PH - 170, PW, PH, (60, 40, 30))
        for x in (220, 540, 860):
            pen.line([(x, 0), (x, 110)], (40, 30, 24), 4, outline=None)
            pen.d.chord((*p(x - 70, 80), *p(x + 70, 200)), 180, 360, fill=(40, 30, 24))
            pen.ellipse(x, 150, 34, 18, (255, 220, 140), outline=None)
            pen.glow([(x - 60, 150), (x + 60, 150), (x + 160, PH - 170), (x - 160, PH - 170)], (255, 220, 140, 40))
        pen.rect(700, PH - 300, 1000, PH - 276, (150, 100, 70), ow=6, r=6)
        pen.rect(838, PH - 276, 862, PH - 170, (120, 80, 56), outline=None)
        pen.rect(760, PH - 352, 806, PH - 300, (255, 255, 255), ow=5, r=6)
        pen.arc(816, PH - 328, 14, 14, 270, 90, w=5)
    elif kind == 'duong':
        R(0, 0, PW, PH, (150, 196, 230))
        pen.circle(860, 150, 70, (255, 226, 130), outline=None)
        pen.ellipse(200, PH - 300, 420, 160, (120, 176, 120), outline=None)
        pen.ellipse(880, PH - 280, 460, 170, (98, 160, 104), outline=None)
        R(0, PH - 240, PW, PH, (110, 170, 100))
        d.polygon([p(PW / 2 - 40, PH - 320), p(PW / 2 + 40, PH - 320), p(PW / 2 + 380, PH), p(PW / 2 - 380, PH)], fill=(150, 150, 156))
        for y, w in ((PH - 290, 8), (PH - 220, 14), (PH - 120, 22)):
            R(PW / 2 - w / 2, y, PW / 2 + w / 2, y + w * 2.4, (250, 250, 250))
    elif kind == 'san_khau':
        R(0, 0, PW, PH, (24, 26, 32))
        pen.glow([(PW / 2 - 90, 0), (PW / 2 + 90, 0), (PW / 2 + 360, PH - 120), (PW / 2 - 360, PH - 120)], (255, 245, 210, 46))
        pen.ellipse(PW / 2, PH - 120, 380, 60, (80, 80, 90), outline=None)
        pen.ellipse(PW / 2, PH - 120, 300, 44, (120, 118, 110), outline=None)
    else:  # thien_nhien
        R(0, 0, PW, PH, (255, 226, 190))
        pen.circle(PW / 2, 300, 120, (255, 160, 90), outline=None)
        pen.ellipse(260, PH - 220, 480, 200, (230, 150, 110), outline=None)
        pen.ellipse(840, PH - 200, 480, 190, (210, 120, 96), outline=None)
        R(0, PH - 160, PW, PH, (170, 96, 80))
        pen.rect(110, PH - 360, 130, PH - 160, (100, 60, 46), outline=None)
        pen.circle(120, PH - 380, 80, (120, 150, 90), outline=None)
    return pen.done().convert('RGB')


# ------------------------------------------------------------------ chữ
def stroke_text(text, size, fill, sw, maxw, weight='Black'):
    f = F(size, weight)
    lines = B.T_wrap(text, f, maxw, 3)
    lh = int(size * 1.18)
    im = Image.new('RGBA', (W, lh * len(lines) + sw * 4), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for i, ln in enumerate(lines):
        x = (W - f.getlength(ln)) / 2
        d.text((x, i * lh + sw), ln, font=f, fill=fill, stroke_width=sw, stroke_fill=(16, 16, 20))
    return im


def chunks(text, n=7):
    words = plain(text).split()
    out, cur = [], []
    for w in words:
        cur.append(w)
        if len(cur) >= n or (len(cur) >= 3 and re.search(r'[,.;:!?…]$', w)):
            out.append(' '.join(cur)); cur = []
    if cur:
        if out and len(cur) <= 2:
            out[-1] += ' ' + ' '.join(cur)
        else:
            out.append(' '.join(cur))
    return out or ['']


# ------------------------------------------------------------------ nhạc nền nhẹ nhàng
def calm_bed(n, seed=5):
    out = np.zeros(n + SR, np.float32)
    bpm = 72
    beat = 60 / bpm
    chords = [(220.0, 261.6, 329.6), (174.6, 220.0, 261.6), (261.6, 329.6, 392.0), (196.0, 246.9, 293.7)]
    k = 0
    while True:
        s = int(k * beat * SR)
        if s >= n:
            break
        ch = chords[(k // 4) % 4]
        f0 = ch[k % 3] * (2 if k % 2 else 1)
        ln = int(beat * 2.2 * SR)
        t = np.arange(ln) / SR
        note = (np.sin(2 * np.pi * f0 * t) + 0.3 * np.sin(2 * np.pi * f0 * 2 * t)) * np.exp(-t * 2.2)
        out[s:s + ln] += note[:len(out[s:s + ln])].astype(np.float32) * 1500
        if k % 4 == 0:
            ln2 = int(beat * 4 * SR)
            t2 = np.arange(ln2) / SR
            pad = sum(np.sin(2 * np.pi * f / 2 * t2) for f in ch) * np.minimum(1, t2 / 0.8) * np.minimum(1, t2[::-1] / 0.8)
            out[s:s + ln2] += pad[:len(out[s:s + ln2])].astype(np.float32) * 420
        k += 1
    # vang nhẹ
    dly = int(0.28 * SR)
    out[dly:] += out[:-dly] * 0.3
    return out[:n]


# ------------------------------------------------------------------ dựng
def build(job, out_dir, log=print):
    ng = job.get('ngam') or {}
    canh = [c for c in (ng.get('canh') or []) if plain(c.get('loi'))][:14]
    if not canh:
        raise E.VideoError('Chưa có lời thoại.')
    ket = plain(ng.get('ket') or ng.get('cau_goc') or '')
    items = [dict(c) for c in canh]
    if ket:
        items.append({'loi': ket, 'tu_the': 'chi', 'boi_canh': 'san_khau', 'do_vat': 'khong', 'ket': True})
    for it in items:
        it['tu_the'] = it.get('tu_the') if it.get('tu_the') in POSES else 'noi'
        it['boi_canh'] = it.get('boi_canh') if it.get('boi_canh') in SCENES else 'phong'
        it['do_vat'] = it.get('do_vat') if it.get('do_vat') in PROPS else ''
    tmp = tempfile.mkdtemp(prefix='ngam_')
    log('Đang tạo giọng đọc %d câu...' % len(items))
    wavs, voice_name, fallback = T.tts_all([it['loi'] for it in items], job, tmp, log)

    tracks, starts, acc = [], [], 0.0
    for it, wv in zip(items, wavs):
        a = T.read_wav(wv)
        nz = np.nonzero(np.abs(a) > 300)[0]
        if len(nz):
            a = a[max(0, nz[0] - int(.03 * SR)):nz[-1] + int(.08 * SR)]
        lead = 0.15
        dur = lead + len(a) / SR + (1.6 if it.get('ket') else 0.4)
        seg = np.zeros(int(round(dur * SR)), np.float32)
        seg[int(lead * SR):int(lead * SR) + len(a)] = a
        it.update(dur=dur, vd=len(a) / SR, lead=lead)
        tracks.append(seg); starts.append(acc); acc += dur
    total = acc
    voice = np.concatenate(tracks)
    mix = voice * 1.1
    if job.get('nen_am', True) is not False:
        mix += calm_bed(len(mix)) * 0.5
    for st in starts[1:]:
        s = int(st * SR); h = T.hit() * 0.35; e = min(len(mix), s + len(h))
        mix[s:e] += h[:e - s]
    mix *= min(1.0, 30000 / (float(np.abs(mix).max()) or 1))
    audio = os.path.join(tmp, 'mix.wav')
    with wave.open(audio, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(mix.astype(np.int16).tobytes())
    # độ to giọng theo từng khung hình -> mở miệng
    hop = SR // FPS
    nfr = int(total * FPS)
    env = np.array([np.sqrt(np.mean(voice[i * hop:(i + 1) * hop] ** 2)) if (i + 1) * hop <= len(voice) else 0 for i in range(nfr)])
    thr = max(300.0, np.percentile(env[env > 0], 40) * 0.6 if np.any(env > 0) else 300.0)

    # ---- lớp cố định
    log('Đang vẽ bối cảnh...')
    scenes = {k: scene_img(k, i) for i, k in enumerate(SCENES) if any(it['boi_canh'] == k for it in items)}
    props = {k: prop_img(k) for k in set(it['do_vat'] for it in items) if k}
    tt = [x.strip() for x in re.split(r'[|\n]', ng.get('tieu_de') or '') if x.strip()][:2] or ['Ngẫm']
    title = Image.new('RGBA', (W, 400), (0, 0, 0, 0))
    y = 0
    for i, ln in enumerate(tt):
        im = stroke_text(ln.upper(), 92 if len(ln) < 18 else 74, YEL if i == 0 else ORG, 8, W - 80)
        title.alpha_composite(im, (0, y)); y += im.height - 10
    title_y = PY0 - y - 30
    mark = T.pill('ngam.vn', 34, (255, 255, 255), (0, 0, 0, 150), padx=20, pady=8, weight='ExtraBold', radius=12)
    sub_cache = {}

    def sub_img(txt):
        if txt not in sub_cache:
            sub_cache[txt] = stroke_text(txt, 66, YEL, 6, W - 120, 'Black')
        return sub_cache[txt]
    for it in items:
        it['chunks'] = chunks(it['loi'])
    quote_card = None
    if ket:
        f = F(50, 'Bold')
        lines = B.T_wrap('“' + ket + '”', f, 760, 6)
        hh = 60 + len(lines) * 66 + (70 if ng.get('tac_gia') else 0)
        quote_card = Image.new('RGBA', (860, hh), (0, 0, 0, 0))
        dq = ImageDraw.Draw(quote_card)
        dq.rounded_rectangle((0, 0, 859, hh - 1), radius=28, fill=(255, 252, 244, 245), outline=YEL, width=5)
        for i, ln in enumerate(lines):
            dq.text(((860 - f.getlength(ln)) / 2, 34 + i * 66), ln, font=f, fill=INK)
        if ng.get('tac_gia'):
            fa = F(36, 'SemiBold')
            a = '— ' + plain(ng['tac_gia'])
            dq.text(((860 - fa.getlength(a)) / 2, 40 + len(lines) * 66), a, font=fa, fill=(120, 120, 130))
    cta = stroke_text('Đọc thêm tại NGAM.VN', 58, (255, 255, 255), 6, W - 100)
    rng = np.random.default_rng(7)
    blinks = set()
    tb = 1.2
    while tb < total:
        for k in range(4):
            blinks.add(int(tb * FPS) + k)
        tb += rng.uniform(2.4, 4.2)

    def frame(fi):
        t = fi / FPS
        i = max(j for j in range(len(items)) if starts[j] <= t + 1e-6)
        it = items[i]
        st = t - starts[i]
        base = Image.new('RGBA', (W, H), BG + (255,))
        base.alpha_composite(title, (0, title_y))
        panel = scenes[it['boi_canh']].copy().convert('RGBA')
        pose = it['tu_the']
        talking = env[fi] > thr if fi < len(env) else False
        mouth = 'mo' if talking and (fi // 3) % 2 == 0 else 'dong'
        eyes = 'nham' if fi in blinks else 'mo'
        ph = st * 2 * math.pi * 1.6
        ch, hands = character(pose, eyes, mouth, ph)
        sc = 0.92 if not it.get('ket') else 0.62
        cimg = ch.resize((int(ch.width * sc), int(ch.height * sc)), Image.BILINEAR)
        bob = int(4 * math.sin(t * 2 * math.pi * 0.8)) if pose != 'di_bo' else int(6 * abs(math.sin(ph)))
        if pose == 'di_bo':
            k = min(1.0, st / max(1.0, it['dur']))
            cx = int(PW * (0.28 + 0.44 * k))
        elif it.get('ket'):
            cx = int(PW * 0.16)
        else:
            cx = int(PW * (0.42 if it['do_vat'] else 0.5))
        cy = PH - 40 - cimg.height + bob
        panel.alpha_composite(cimg, (cx - cimg.width // 2, max(0, cy)))
        pr = props.get(it['do_vat'])
        if pr is not None:
            fl = int(10 * math.sin(t * 2 * math.pi * 0.6))
            k = min(1.0, st / 0.3)
            prs = pr.resize((int(pr.width * 1.5 * k) or 1, int(pr.height * 1.5 * k) or 1), Image.BILINEAR)
            panel.alpha_composite(prs, (int(cx + CW * sc * 0.42), int(PH - 40 - CH * sc * 0.55 - prs.height / 2 + fl)))
        if it.get('ket') and quote_card is not None:
            k = min(1.0, st / 0.4)
            qc = quote_card.resize((int(quote_card.width * (0.9 + 0.1 * k)), int(quote_card.height * (0.9 + 0.1 * k))), Image.BILINEAR)
            qx, qy = int(PW * 0.6 - qc.width / 2), int(PH * 0.42 - qc.height / 2)
            panel.alpha_composite(qc, (max(10, min(PW - qc.width - 10, qx)), max(10, qy)))
        panel.alpha_composite(mark, (24, 24))
        if st < 0.18:                                          # chuyển cảnh: tối dần rồi sáng lên
            panel.alpha_composite(Image.new('RGBA', panel.size, (0, 0, 0, int(255 * (1 - st / 0.18)))))
        base.alpha_composite(panel, (PX0, PY0))
        # phụ đề: từng cụm chữ theo giọng
        if it.get('ket'):
            base.alpha_composite(cta, (0, PY0 + PH + 60))
        else:
            cks = it['chunks']
            tot = sum(len(c) for c in cks) or 1
            pos = max(0.0, (st - it['lead']) / max(0.4, it['vd'])) * tot
            acc_ = 0
            cur = cks[-1]
            for c in cks:
                acc_ += len(c)
                if pos <= acc_:
                    cur = c; break
            sim = sub_img(cur)
            base.alpha_composite(sim, (0, PY0 + PH + 50))
        return base.convert('RGB')

    try:
        frame(int(starts[min(1, len(items) - 1)] * FPS + FPS)).save(os.path.join(out_dir, 'bia.jpg'), quality=88)
    except Exception as e:
        print('Không tạo được ảnh bìa:', e)
    log('Đang dựng hình (%.0f giây)...' % total)
    silent = os.path.join(tmp, 'v.mp4')
    p = subprocess.Popen([E.ffmpeg_exe(), '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H),
                          '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '21', '-pix_fmt', 'yuv420p', silent],
                         stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    for fi in range(nfr):
        p.stdin.write(frame(fi).tobytes())
        if fi % (FPS * 10) == 0:
            log('Đang dựng hình', fi / nfr)
    p.stdin.close()
    if p.wait() != 0:
        raise E.VideoError('ffmpeg lỗi: ' + p.stderr.read().decode('utf-8', 'ignore')[-500:])
    out = os.path.join(out_dir, 'video.mp4')
    E.run_ff(['-i', silent, '-i', audio, '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-shortest', '-movflags', '+faststart', out])
    link = ng.get('link') or 'https://www.ngam.blog'
    tit = ' '.join(tt)
    hook = plain(items[0]['loi'])
    tags = '#ngam #ngamvn #caunoihay #suydiem #baihoccuocsong'
    posts = {'facebook': '💭 %s\n\n%s\n\n👉 Đọc thêm những câu hay tại ngam.vn (link ở bình luận đầu tiên)\n%s' % (tit, hook, tags),
             'tiktok': '💭 %s – %s\n%s #xuhuong' % (tit, hook[:80], tags),
             'youtube_title': (tit + ' | Ngẫm')[:90] + ' #shorts',
             'youtube': '%s\n\n“%s”\n\n📖 Đọc thêm: %s\n\n%s #shorts' % (hook, ket, link, tags),
             'binh_luan': '📖 Đọc trọn câu và hàng trăm câu hay khác tại đây: %s' % link}
    return {'voice': voice_name, 'fallback': fallback, 'posts': posts, 'seconds_video': round(total, 1)}


def main(job, out_dir, slug):
    os.makedirs(out_dir, exist_ok=True)
    ng = job.get('ngam') or {}
    name = (job.get('name') or ('Ngẫm: ' + ' '.join(x.strip() for x in re.split(r'[|\n]', ng.get('tieu_de') or '') if x.strip())))[:80]
    info = {'ok': False, 'kind': 'ngam', 'name': name, 'file': slug(name) + '.mp4', 'created': int(time.time()),
            'by': job.get('by', ''), 'fmt': 'doc', 'lv': job.get('lv', ''), 'link': ng.get('link', ''),
            'script': '\n'.join(plain(c.get('loi')) for c in (ng.get('canh') or []))[:3000]}
    t0 = time.time()
    try:
        r = build(job, out_dir, lambda m, f=None: print('>>', m, '' if f is None else '(%d%%)' % int(f * 100), flush=True))
        info.update(ok=True, voice=r['voice'], posts=r['posts'], seconds=int(time.time() - t0), seconds_video=r['seconds_video'],
                    size=os.path.getsize(os.path.join(out_dir, 'video.mp4')))
        if r['fallback']:
            info['fallback'] = r['fallback']
    except E.VideoError as e:
        info['error'] = str(e)
    except Exception as e:
        info['error'] = 'Lỗi khi dựng video ngẫm: %s' % e
        traceback.print_exc()
    if E.LAST_VIENEU.get('voices'):
        info['voices'] = E.LAST_VIENEU['voices']
    with open(os.path.join(out_dir, 'info.json'), 'w', encoding='utf-8') as fh:
        json.dump(info, fh, ensure_ascii=False)
    print(json.dumps({k: v for k, v in info.items() if k not in ('script', 'voices', 'posts')}, ensure_ascii=False))
