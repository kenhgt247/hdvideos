# -*- coding: utf-8 -*-
"""VIDEO NGẪM (dọc 9:16) cho ngam.vn: Ông Tư và cậu bé Bin (vẽ bằng code SVG) trò chuyện về một câu triết lý.

job = {
  "kind": "ngam",
  "ngam": {"tieu_de": "dòng 1|dòng 2", "cau": "câu triết lý (để đăng lên ngam)", "boi_canh": "thien_nhien|phong|pho|cafe|duong|san_khau",
           "thoai": [{"ai": "ong|be", "loi": "...", "cam_xuc": "binh_thuong|vui_ve|...", "tu_the": "dung|vay_tay|...", "nghe": "biểu cảm người nghe"}],
           "ket": "câu kết ông đọc (thường là câu triết lý)"},
  "voice": "vieneu_nam", "voice_be": "vieneu_nu", "nen_am": true
}
"""
import json, math, os, re, subprocess, sys, tempfile, time, traceback, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import engine as E  # noqa: E402
import tintuc as T
import amthanh as A
import khongkhi as KK  # noqa: E402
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
PX0, PY0, PW, PH = 0, 560, 1080, 1000          # khung cảnh; đáy 1560 để chừa chỗ tên trang/chú thích của Facebook, TikTok
S = 3                                          # vẽ to gấp 3 rồi thu nhỏ cho mịn nét
CW, CH = 420, 720                              # khung vẽ nhân vật (điểm gốc: giữa, đỉnh)
SCENES = ('san_vuon', 'hien_nha', 'pho', 'phong', 'cafe', 'duong', 'san_khau', 'thien_nhien')
SVG_SCENES = ('san_vuon', 'hien_nha')
# Mặt đất của từng nền 3D: (vị trí chân tính từ đỉnh khung PH, tỉ lệ người). Nền có mặt đường lùi xa thì đặt chân
# cao hơn và người nhỏ lại cho đúng xa gần (đỉnh đầu giữ nguyên chỗ cũ).
GROUND = {'duong': (930, 0.96)}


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


# ------------------------------------------------------------------ nhân vật (vẽ bằng code SVG: engine/nhanvat/nv.js)
# Ông Tư (ông nội, kính tròn, chống gậy) và cậu bé Bin. Node dựng SVG, rsvg-convert đổi ra ảnh.
NV_DIR = os.path.join(HERE, 'nhanvat')
EXPRS = ('binh_thuong', 'vui_ve', 'cuoi_lon', 'buon_ba', 'khoc', 'tuc_gian', 'ngac_nhien', 'so_hai', 'suy_nghi', 'dang_noi')
BOY_POSES = ('dung', 'vay_tay', 'khoanh_tay', 'gai_dau', 'om_sach', 'chong_hong')
TEN = {'ong': 'Ông', 'be': 'Bin'}
MAU = {'ong': (255, 214, 150), 'be': (255, 212, 0)}


class Painter:
    """Giữ một tiến trình node để dựng SVG nhanh; lưu ảnh đã dựng để dùng lại."""
    def __init__(self):
        self.p = subprocess.Popen(['node', os.path.join(NV_DIR, 'serve.js')], stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                  text=True, encoding='utf-8', bufsize=1)
        self.cache = {}
        self.n = 0

    def svg(self, cid, view, expr, opts, nen=None):
        self.p.stdin.write(json.dumps({'cid': cid, 'view': view, 'expr': expr, 'opts': opts, 'nen': nen}) + '\n')
        self.p.stdin.flush()
        out = json.loads(self.p.stdout.readline())
        if out.startswith('ERR'):
            raise E.VideoError('Lỗi vẽ nhân vật: ' + out)
        return out

    def img(self, cid, view, expr, h, opts):
        key = (cid, view, expr, h, json.dumps(opts, sort_keys=True))
        if key not in self.cache:
            sv = self.svg(cid, view, expr, opts)
            r = subprocess.run(['rsvg-convert', '-h', str(h)], input=sv.encode('utf-8'), capture_output=True)
            if r.returncode != 0:
                raise E.VideoError('rsvg-convert lỗi: ' + r.stderr.decode('utf-8', 'ignore')[-300:])
            import io
            self.cache[key] = Image.open(io.BytesIO(r.stdout)).convert('RGBA')
            self.n += 1
        return self.cache[key]

    def scene(self, kind):
        import io
        sv = self.svg('', '', '', {}, nen=kind)
        r = subprocess.run(['rsvg-convert', '-w', str(PW)], input=sv.encode('utf-8'), capture_output=True)
        if r.returncode != 0:
            raise E.VideoError('rsvg-convert lỗi khi vẽ nền: ' + r.stderr.decode('utf-8', 'ignore')[-300:])
        im = Image.open(io.BytesIO(r.stdout)).convert('RGB')
        top = max(0, (im.height - PH) // 2)                       # cắt bớt trên dưới cho vừa khung, không bóp méo
        return im.crop((0, top, PW, top + PH))

    def close(self):
        try:
            self.p.stdin.close(); self.p.wait(5)
        except Exception:
            pass


class Puppet:
    """Nhân vật 3D dạng rối 2.5D: mỗi dáng là ảnh đã tách nền + các biến thể miệng/mắt (engine/nv3d, dựng bằng nv3d_lam.py).
    Ảnh lưu ở độ phân giải cao (res lần chiều cao chuẩn) để quay cận vẫn nét."""
    DIR = os.path.join(HERE, 'nv3d')
    MOUTH = ('he', 'a', 'o')

    def __init__(self):
        self.man = json.load(open(os.path.join(self.DIR, 'manifest.json'), encoding='utf-8'))
        self.raw, self.cache = {}, {}

    @classmethod
    def can_walk(cls):
        try:
            return len(json.load(open(os.path.join(cls.DIR, 'manifest.json'), encoding='utf-8')).get('di', {})) == 2
        except Exception:
            return False

    @classmethod
    def ok(cls):
        return os.path.exists(os.path.join(cls.DIR, 'manifest.json'))

    def has(self, cid, pose, v='goc'):
        p = self.man['poses'].get(cid + '_' + pose)
        return bool(p) and v in p['files']

    def walks(self, cid):
        return cid in self.man.get('di', {})

    def walk(self, cid, idx, k, flip=False):
        """Khung đi bộ thứ idx (ảnh quay sang phải; flip = quay sang trái) và điểm neo x."""
        q = self.man['di'][cid]
        fn = q['files'][idx % len(q['files'])]
        w, h = max(1, round(q['w'] * k)), max(1, round(q['h'] * k))
        key = (fn, w, flip)
        if key not in self.cache:
            if fn not in self.raw:
                self.raw[fn] = self._load(fn)
            if len(self.cache) > 160:
                self.cache.pop(next(iter(self.cache)))
            im = self.raw[fn].resize((w, h), Image.LANCZOS)
            self.cache[key] = ImageOps.mirror(im) if flip else im
        ax = q['ax'] * k
        return self.cache[key], (w - ax if flip else ax)

    def dong_ok(self, ten):
        return ten in self.man.get('dong', {})

    def dong_len(self, ten):
        q = self.man['dong'][ten]
        return len(q['seq']) / q['fps']

    def dong(self, ten, t, k, flip=False):
        """Khung của động tác ten ở giây t (kẹp trong đoạn), tỉ lệ k: (ảnh, neo x, neo chân y)."""
        q = self.man['dong'][ten]
        seq = q['seq']
        fn = q['files'][seq[max(0, min(len(seq) - 1, int(t * q['fps'])))]]
        w, h = max(1, round(q['w'] * k)), max(1, round(q['h'] * k))
        key = (fn, w, flip)
        if key not in self.cache:
            if fn not in self.raw:
                if len(self.raw) > 400:
                    self.raw.pop(next(iter(self.raw)))
                self.raw[fn] = self._load(fn)
            if len(self.cache) > 260:
                self.cache.pop(next(iter(self.cache)))
            im = self.raw[fn].resize((w, h), Image.BILINEAR)
            self.cache[key] = ImageOps.mirror(im) if flip else im
        ax = q['ax'] * k
        return self.cache[key], (w - ax if flip else ax), q['by'] * k

    def talks(self, cid, pose):
        return all(self.has(cid, pose, v) for v in self.MOUTH)

    def size(self, cid, pose):
        p = self.man['poses'][cid + '_' + pose]
        return p['w'], p['h'], p['ax']

    def img(self, cid, pose, v, k):
        """Ảnh RGBA của dáng ở tỉ lệ k (1 = chiều cao chuẩn) và điểm neo chân x."""
        p = self.man['poses'][cid + '_' + pose]
        v = v if v in p['files'] else 'goc'
        w, h = max(1, round(p['w'] * k)), max(1, round(p['h'] * k))
        key = (p['files'][v], w)
        if key not in self.cache:
            fn = p['files'][v]
            if fn not in self.raw:
                self.raw[fn] = self._load(fn)
            if len(self.cache) > 160:                       # giới hạn bộ nhớ
                self.cache.pop(next(iter(self.cache)))
            im = self.raw[fn]
            self.cache[key] = im.resize((w, h), Image.LANCZOS if w < im.width * 0.7 else Image.BICUBIC) if (w, h) != im.size else im
        return self.cache[key], p['ax'] * k

    def scene(self, kind):
        f = os.path.join(self.DIR, 'nen_%s.jpg' % kind)
        if not os.path.exists(f):
            return None
        return Image.open(f).convert('RGB')                     # khổ rộng hơn khung để quay cận vẫn nét

    def world(self, kind):
        """Cảnh khổ dọc tràn màn hình: (ảnh, s, xo, yo). Toạ độ sân khấu cũ (PW x PH) -> thế giới rộng W:
        X = xo + s*x, Y = yo + s*y. Thiếu ảnh khổ dọc thì ghép tạm: sân khấu ở dưới, phía trên kéo dài từ mép trên (làm mờ)."""
        f = os.path.join(self.DIR, 'nen_doc_%s.jpg' % kind)
        m = self.man.get('doc', {}).get(kind)
        if os.path.exists(f) and m:
            return Image.open(f).convert('RGB'), m['s'], m['xo'], m['gp']   # gp: mặt đất (toạ độ thế giới)
        st = self.scene(kind)
        if st is None:
            return None
        k = st.width / W
        hw = round(H * k)
        cv = Image.new('RGB', (st.width, hw))
        sh = st.height
        top = st.crop((0, 0, st.width, max(2, sh // 5))).resize((st.width, hw - sh + 2), Image.BILINEAR).filter(ImageFilter.GaussianBlur(12))
        cv.paste(top, (0, 0)); cv.paste(st, (0, hw - sh))
        return cv, 1.0, 0.0, (hw - sh) / k + (PH - 36)

    def set_tint(self, rgb, a=0.14):
        """Hoà màu nhân vật vào ánh sáng cảnh (nhân 1 lớp màu nền rất nhẹ)."""
        m = max(1, max(rgb))
        self.tint = tuple(1 - a + a * min(1.25, c / m * 1.1) for c in rgb)

    def _load(self, fn):
        im = Image.open(os.path.join(self.DIR, fn)).convert('RGBA')
        t = getattr(self, 'tint', None)
        if t:
            r, g, b, al = im.split()
            im = Image.merge('RGBA', (r.point(lambda v: min(255, int(v * t[0]))), g.point(lambda v: min(255, int(v * t[1]))),
                                      b.point(lambda v: min(255, int(v * t[2]))), al))
        return im


# Dáng 3D có trong bộ ảnh (Gemini chỉ được chọn trong danh sách này; worker.js dùng cùng danh mục)
DANG = {'ong': ('dung', 'noi', 'giang', 'nghe', 'chi', 'xoa'),
        'be': ('vui', 'noi', 'nghe', 'nghi', 'chi', 'buon')}
# Thiếu ảnh/khẩu hình -> dùng dáng gần nhất
DANG_THAY = {'ong': {'chi': 'giang', 'xoa': 'giang', 'dung': 'noi', 'nghe': 'noi', 'giang': 'noi'},
             'be': {'nghi': 'noi', 'buon': 'noi', 'chi': 'vui', 'nghe': 'noi', 'vui': 'noi'}}


def put(dst, im, x, y):
    """Dán ảnh RGBA lên dst kể cả khi tràn ra ngoài mép (quay cận)."""
    l, t = max(0, -x), max(0, -y)
    r, b = min(im.width, dst.width - x), min(im.height, dst.height - y)
    if r > l and b > t:
        dst.alpha_composite(im.crop((l, t, r, b)) if (l, t, r, b) != (0, 0, im.width, im.height) else im, (x + l, y + t))


def pup_pose(ai, speaking, it, pup):
    """Dáng 3D cho nhân vật ai ở câu it: ưu tiên dáng kịch bản chọn, không có thì suy từ cảm xúc."""
    want = (it.get('dang') if speaking else it.get('dang_nghe')) or ''
    e = (it.get('cam_xuc') if speaking else it.get('nghe')) or ''
    if want not in DANG[ai] or not pup.has(ai, want):
        if ai == 'ong':
            if speaking:
                want = 'noi' if it.get('ket') or e in ('binh_thuong', 'dang_noi', 'suy_nghi') else 'giang'
            else:
                want = 'nghe' if e in ('suy_nghi', 'binh_thuong', 'buon_ba') else 'dung'
        elif e in ('buon_ba', 'khoc', 'so_hai'):
            want = 'buon'
        elif e == 'suy_nghi':
            want = 'nghi'
        elif e in ('vui_ve', 'cuoi_lon', 'ngac_nhien'):
            want = 'vui'
        else:
            want = 'noi' if speaking else 'nghe'
    if speaking and not pup.talks(ai, want):                  # dáng không có khẩu hình -> dáng nói gần nhất
        seen = set()
        while not pup.talks(ai, want) and want not in seen:
            seen.add(want); want = DANG_THAY[ai].get(want, 'noi')
    return want if pup.has(ai, want) else ('noi' if speaking or ai == 'be' else 'dung')


POSE_LIB = {
    'dung': {'L': {'d': 9, 'k': 6, 'w': 0, 'h': 'mo'}, 'R': {'d': 9, 'k': 6, 'w': 0, 'h': 'mo'}},
    'vay_tay': {'L': {'d': 9, 'k': 6, 'w': 0, 'h': 'mo'}, 'R': {'d': 104, 'k': -62, 'w': -6, 'h': 'vay'}},
    'khoanh_tay': {'L': {'d': 2, 'k': 100, 'w': 20, 'h': 'nam'}, 'R': {'d': 0, 'k': 118, 'w': 24, 'h': 'nam'}},
    'gai_dau': {'L': {'d': 9, 'k': 6, 'w': 0, 'h': 'mo'}, 'R': {'d': 158, 'k': -34, 'w': 14, 'h': 'mo'}},
    'om_sach': {'L': {'d': 9, 'k': 6, 'w': 0, 'h': 'mo'}, 'R': {'d': 10, 'k': 98, 'w': 10, 'h': 'nam'}, 'obj': 'sach'},
    'chong_hong': {'L': {'d': 38, 'k': 108, 'w': 20, 'h': 'nam'}, 'R': {'d': 38, 'k': 108, 'w': 20, 'h': 'nam'}},
}


def pose_mix(a, b, t):
    """Chuyển tư thế mềm: vai đi trước, khuỷu theo sau, cổ tay sau cùng (làm tròn để dùng lại ảnh)."""
    def ez(x):
        x = max(0.0, min(1.0, x)); return x * x * (3 - 2 * x)
    out = {}
    for s in ('L', 'R'):
        A, B = a[s], b[s]
        t1, t2, t3 = ez(t * 1.25), ez(t * 1.25 - .12), ez(t * 1.25 - .25)
        out[s] = {'d': round(A['d'] + (B['d'] - A['d']) * t1), 'k': round(A['k'] + (B['k'] - A['k']) * t2),
                  'w': round(A.get('w', 0) + (B.get('w', 0) - A.get('w', 0)) * t3), 'h': A['h'] if t < .55 else B['h']}
    o = (a if t < .6 else b).get('obj')
    if o:
        out['obj'] = o
    return out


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
        if len(cur) >= n or (len(cur) >= min(3, n - 1) and re.search(r'[,.;:!?…]$', w)):
            out.append(' '.join(cur)); cur = []
    if cur:
        if out and len(cur) <= (1 if n <= 4 else 2):
            out[-1] += ' ' + ' '.join(cur)
        else:
            out.append(' '.join(cur))
    return out or ['']


# ------------------------------------------------------------------ nhạc nền nhẹ nhàng
# Hiệu ứng biểu cảm kiểu hoạt hình theo cảm xúc: ? suy nghĩ, ! ngạc nhiên, giọt mồ hôi bối rối/buồn, lấp lánh khi vui
FX_MAP = {'suy_nghi': 'hoi', 'ngac_nhien': 'cham', 'so_hai': 'giot', 'buon_ba': 'giot', 'khoc': 'giot', 'cuoi_lon': 'sao', 'vui_ve': 'sao'}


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
def norm_items(ng):
    """Lời thoại ông – cháu. Hỗ trợ cả kiểu cũ (canh: một người nói)."""
    th = ng.get('thoai')
    if not th:
        th = [{'ai': 'ong', 'loi': c.get('loi'), 'cam_xuc': 'dang_noi'} for c in (ng.get('canh') or [])]
    items = []
    for c in th[:24]:
        loi = plain(c.get('loi'))
        if not loi:
            continue
        ai = c.get('ai') if c.get('ai') in ('ong', 'be') else 'ong'
        cx = c.get('cam_xuc') if c.get('cam_xuc') in EXPRS else 'dang_noi'
        tt = c.get('tu_the') if c.get('tu_the') in BOY_POSES else ''
        try:
            lang = max(0.0, min(3.0, float(c.get('lang') or 0)))
        except (TypeError, ValueError):
            lang = 0.0
        items.append({'ai': ai, 'loi': loi, 'cam_xuc': cx, 'tu_the': tt,
                      'nghe': c.get('nghe') if c.get('nghe') in EXPRS else '',
                      'dang': c.get('dang') if c.get('dang') in DANG[ai] else '',
                      'dang_nghe': c.get('dang_nghe') if c.get('dang_nghe') in DANG['be' if ai == 'ong' else 'ong'] else '',
                      'goc_may': c.get('goc_may') if c.get('goc_may') in ('toan', 'trung', 'can') else '', 'lang': lang})
    return items


def pitch(src, dst, k):
    """Đổi cao độ giọng (k>1: trẻ hơn, k<1: trầm hơn), giữ nguyên tốc độ."""
    E.run_ff(['-i', src, '-af', 'asetrate=%d,aresample=%d,atempo=%.4f' % (int(SR * k), SR, 1 / k), '-ac', '1', dst])


def voices_for(items, job, tmp, log):
    """Ông: giọng nam trầm; Bin: giọng nữ nâng cao độ thành giọng trẻ con."""
    idx = {'ong': [i for i, it in enumerate(items) if it['ai'] == 'ong'], 'be': [i for i, it in enumerate(items) if it['ai'] == 'be']}
    wavs = [None] * len(items)
    names, fbs = [], []
    for ai, k in (('ong', 0.94), ('be', 1.13)):
        if not idx[ai]:
            continue
        j = dict(job)
        if ai == 'be':
            j['voice'] = job.get('voice_be') or ('_test' if job.get('voice') == '_test' else 'vieneu_nu')
            j['vieneu_voice'] = job.get('vieneu_voice_be') or ''
        sub = os.path.join(tmp, ai)
        os.makedirs(sub, exist_ok=True)
        ws, name, fb = T.tts_all([items[i]['loi'] for i in idx[ai]], j, sub, log)
        names.append('%s: %s' % (TEN[ai], name))
        if fb:
            fbs.append(fb)
        for n, (i, w) in enumerate(zip(idx[ai], ws)):
            o = os.path.join(sub, 'p%d.wav' % n)
            try:
                pitch(w, o, k)
            except Exception:
                o = w
            wavs[i] = o
    return wavs, ' · '.join(names), ' | '.join(fbs)


def kiem_tra(items, starts, total, sfx_ev, QA, tu_doi):
    """Bảng tự soát sau khi dựng (học bảng kiểm của celshorts, chỉnh cho video ông cháu nhịp chậm).
    Mỗi dòng: {m: mục, ok: đạt?, v: số đo, g: gợi ý sửa}."""
    out = []

    def add(m, ok, v, g=''):
        out.append({'m': m, 'ok': bool(ok), 'v': v, 'g': '' if ok else g})
    noi = [it for it in items if not it.get('im') and not it.get('intro')]
    chu = sum(len(plain(it['loi']).split()) for it in noi)
    tg = sum(it['vd'] for it in noi) or 1
    v = chu / tg
    add('Tốc độ nói', 2.6 <= v <= 4.3, ('%.1f chữ/giây' % v).replace('.', ','), 'Lời thoại quá dày hoặc quá thưa so với giọng đọc')
    runs, cur = [], None
    for it, st0 in zip(items, starts):
        if cur and cur[0] == it['cam']:
            cur[1] += it['dur']
        else:
            cur = [it['cam'], it['dur']]; runs.append(cur)
    avg = sum(r[1] for r in runs) / max(1, len(runs))
    mx = max(r[1] for r in runs) if runs else 0
    add('Nhịp đổi cảnh', avg <= 7.5 and mx <= 11, ('TB %.1f giây/cảnh, dài nhất %.1f giây' % (avg, mx)).replace('.', ',') + ((', máy tự đổi góc %d lần' % tu_doi) if tu_doi else ''),
        'Có đoạn giữ một góc máy quá lâu, nên xen trung/cận')
    add('Chuyển cảnh lia máy', True, '%d lần (không cắt cứng)' % QA['lia'])
    n_sfx = len(sfx_ev) / max(1.0, total) * 10
    add('Tiếng động', 1.0 <= n_sfx <= 6, ('%.1f tiếng / 10 giây' % n_sfx).replace('.', ','), 'Quá ít hoặc quá nhiều tiếng động')
    if QA['mau']:
        pc = 100 * QA['dong'] / QA['mau']
        add('Khung hình luôn chuyển động', pc >= 95, '%.0f%% khung' % pc, 'Có đoạn hình gần như đứng im')
    add('Phụ đề không che mặt', True, ('tự dời %d khung' % QA['doi_pd']) if QA['doi_pd'] else 'không lần nào chạm mặt')
    ket = [(it, st0) for it, st0 in zip(items, starts) if it.get('ket')]
    if ket:
        it, st0 = ket[0]
        con = total - (st0 + it['lead'] + it['vd'])
        add('Đọc hết câu ngẫm trước khi hết video', con >= 1.5, ('còn %.1f giây sau khi đọc xong' % con).replace('.', ','), 'Câu ngẫm bị cắt')
    add('Độ dài', total <= 90.5, '%.0f giây' % total, 'Dài quá 90 giây')
    return out


def build(job, out_dir, log=print):
    ng = job.get('ngam') or {}
    items = norm_items(ng)
    if not items:
        raise E.VideoError('Chưa có lời thoại.')
    ket = plain(ng.get('ket') or ng.get('cau') or '')
    if ket:
        im_lang = ng.get('ket_kieu') == 'khung_lang'           # kết bằng khoảng lặng + khung chữ, không ai đọc
        items.append({'ai': 'ong', 'loi': ket, 'cam_xuc': 'vui_ve', 'tu_the': 'dung', 'nghe': 'vui_ve', 'ket': True, 'im': im_lang,
                      'dang': ng.get('ket_dang_ong') if ng.get('ket_dang_ong') in DANG['ong'] else ('xoa' if im_lang else 'noi'),
                      'dang_nghe': ng.get('ket_dang_be') if ng.get('ket_dang_be') in DANG['be'] else ('vui' if im_lang else 'nghe'),
                      'goc_may': 'toan'})
    # Đi bộ (chu kỳ bước dựng từ video Veo): hai ông cháu đi vào lúc mở đầu / cùng đi xa lúc kết
    can_walk = Puppet.ok() and not job.get('nv_cu') and Puppet.can_walk()
    if can_walk and ket and ng.get('ket_di'):
        items[-1]['di'] = True
        items[-1]['dang'], items[-1]['dang_nghe'] = ('dung' if items[-1]['im'] else items[-1]['dang']), 'vui'
        if items[-1]['im']:
            items[-1]['dur_im'] = 5.4
    if can_walk and ng.get('mo_dau') == 'di_vao':
        items.insert(0, {'ai': 'ong', 'loi': '', 'cam_xuc': 'binh_thuong', 'tu_the': '', 'nghe': '', 'im': True, 'intro': True,
                         'dur_im': 2.8, 'goc_may': 'toan'})
    scene = ng.get('boi_canh') if ng.get('boi_canh') in SCENES else 'san_vuon'
    tmp = tempfile.mkdtemp(prefix='ngam_')
    log('Đang tạo giọng đọc %d câu...' % len(items))
    spoken = [it for it in items if not it.get('im')]
    ws, voice_name, fallback = voices_for(spoken, job, tmp, log)
    wmap = {id(it): w for it, w in zip(spoken, ws)}
    wavs = [wmap.get(id(it)) for it in items]

    tracks, starts, acc = [], [], 0.0
    for it, wv in zip(items, wavs):
        if it.get('im'):                                       # khoảng lặng cuối: chỉ có hình và khung chữ
            dur = it.get('dur_im', 4.2)
            it.update(dur=dur, vd=0.0, lead=0.0)
            tracks.append(np.zeros(int(round(dur * SR)), np.float32)); starts.append(acc); acc += dur
            continue
        a = T.read_wav(wv)
        nz = np.nonzero(np.abs(a) > 300)[0]
        if len(nz):
            a = a[max(0, nz[0] - int(.03 * SR)):nz[-1] + int(.08 * SR)]
        lead = 0.2
        dur = lead + len(a) / SR + ((3.6 if it.get('di') else 2.8) if it.get('ket') else 0.45) + it.get('lang', 0.0)   # đọc xong câu ngẫm còn lặng ~3 giây
        seg = np.zeros(int(round(dur * SR)), np.float32)
        seg[int(lead * SR):int(lead * SR) + len(a)] = a
        it.update(dur=dur, vd=len(a) / SR, lead=lead)
        tracks.append(seg); starts.append(acc); acc += dur
    total = acc
    voice = np.concatenate(tracks)
    audio = os.path.join(tmp, 'mix.wav')
    sfx_ev = []                                              # (giây, tên tiếng động, độ to) — điền khi biết góc máy, hiệu ứng

    def write_mix():
        """Giọng + nhạc piano tự hạ khi có giọng + tiếng động nhẹ → mix.wav (chuẩn âm lượng làm ở bước ghép)."""
        mix = voice.astype(np.float32) * 1.0
        if job.get('nen_am', True) is not False:
            if pup:
                bed = A.piano_bed(len(mix), SR) * A.duck(voice, SR) * 2600
            else:
                bed = calm_bed(len(mix)) * 0.45
            mix += bed
        for t_, nm, g in sfx_ev:
            A.place(mix, A.sfx(nm, SR) * 12000, t_, SR, g)
        mix *= min(1.0, 30000 / (float(np.abs(mix).max()) or 1))
        with wave.open(audio, 'wb') as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
            w.writeframes(mix.astype(np.int16).tobytes())
    hop = SR // FPS
    nfr = int(total * FPS)
    env = np.array([np.sqrt(np.mean(voice[i * hop:(i + 1) * hop] ** 2)) if (i + 1) * hop <= len(voice) else 0 for i in range(nfr)])
    thr = max(300.0, np.percentile(env[env > 0], 35) * 0.6 if np.any(env > 0) else 300.0)

    # ---- tư thế cậu bé theo từng câu (giữ tư thế khi ông nói, trừ khi câu chỉ định)
    cur = 'dung'
    for it in items:
        it['pose_from'] = cur
        if it['ai'] == 'be' and it['tu_the']:
            cur = it['tu_the']
        elif it.get('ket'):
            cur = 'dung'
        it['pose_to'] = cur

    # ---- lớp cố định
    log('Đang vẽ bối cảnh...')
    pup = Puppet() if Puppet.ok() and not job.get('nv_cu') else None
    painter = Painter()
    bg = (pup.scene(scene) if pup else None) or (painter.scene(scene) if scene in SVG_SCENES else scene_img(scene, 3))
    if pup:                                                  # dáng 3D cho từng câu
        for it in items:
            for ai in ('ong', 'be'):
                sp = it['ai'] == ai
                it['p3_' + ai] = pup_pose(ai, sp and not it.get('im'), it, pup)
        if items[0].get('intro') and len(items) > 1:                 # đi vào rồi đứng đúng dáng của câu đầu
            for ai in ('ong', 'be'):
                items[0]['p3_' + ai] = items[1]['p3_' + ai]
        # ---- Thư viện động tác (video AI): mỗi nhân vật có lịch phát các đoạn, đoạn nào cũng bắt đầu/kết thúc ở dáng gốc
        dong_lich = {}
        if pup.man.get('dong') and not job.get('khong_dong'):
            def chon(ai, sp, it):
                e = (it.get('cam_xuc') if sp else it.get('nghe')) or ''
                d = (it.get('dang') if sp else it.get('dang_nghe')) or ''
                if ai == 'ong':
                    if sp:
                        c = ('chi' if d == 'chi' else 'cuoi' if e == 'cuoi_lon' else 'buon' if e in ('buon_ba', 'khoc') and len(it['loi'].split()) < 8
                             else 'noi' if d in ('giang', 'noi') else 'noinhe')
                    else:
                        c = 'vuot' if e == 'suy_nghi' else 'buon' if e in ('buon_ba', 'khoc') else 'cuoi' if e == 'cuoi_lon' else 'gat'
                else:
                    if sp:
                        c = 'cuoi' if e == 'cuoi_lon' else 'nghi' if d == 'nghi' else 'buon' if d == 'buon' else 'hoi'
                    else:
                        c = ('nghi' if e == 'suy_nghi' or d == 'nghi' else 'buon' if e in ('buon_ba', 'khoc') or d == 'buon'
                             else 'cuoi' if e == 'cuoi_lon' else 'gai' if e in ('ngac_nhien', 'so_hai') else 'gat')
                ten = ai + '_' + c
                for t_ in (ten, ai + ('_noinhe' if ai == 'ong' else '_hoi') if sp else ai + '_gat'):
                    if pup.dong_ok(t_):
                        return t_
                return ten
            for ai in ('ong', 'be'):
                L, het = [], 0.0                                          # (bắt đầu, kết thúc, tên đoạn)
                for j, it in enumerate(items):
                    if it.get('intro'):
                        continue
                    sp = it['ai'] == ai and not it.get('im')
                    ten = chon(ai, sp, it)
                    if not pup.dong_ok(ten):
                        continue
                    # cửa sổ của câu: người nói từ lúc cất tiếng tới khi dứt lời; người nghe phản ứng chậm 0,35s, xong trước câu sau
                    t0 = starts[j] + (it['lead'] if sp else 0.35)
                    t_end = (starts[j] + it['lead'] + it['vd'] + 0.25) if sp else (starts[j] + it['dur'] - 0.1)
                    t_end = min(t_end, starts[j] + it['dur'] - 0.05)
                    if it.get('di'):                                     # cảnh kết đi bộ: chỉ phát tới lúc quay đi
                        t_end = min(t_end, starts[j] + (0.6 if it.get('im') else it['lead'] + it['vd'] + 0.8))
                    t0 = max(t0, het)
                    n_ = 0
                    while t_end - t0 > 0.6 and n_ < 4:
                        Lc = pup.dong_len(ten)
                        con = t_end - t0
                        if con >= Lc:
                            seg = (t0, t0 + Lc, ten, 1.0, 0.0)           # phát trọn, tốc độ thường
                        elif con >= Lc / 1.7:
                            seg = (t0, t_end, ten, Lc / con, 0.0)        # phát nhanh hơn cho vừa câu
                        else:
                            seg = (t0, t_end, ten, 1.25, con / 2)        # làm nửa động tác rồi tua ngược về dáng gốc
                        L.append(seg)
                        het = t0 = seg[1]; n_ += 1
                        if not sp or t_end - t0 < 1.8:
                            break                                        # người nghe phản ứng một lần; người nói còn dài thì nói tiếp
                dong_lich[ai] = L
        wv = pup.man.get('di', {})
        walk_v = wv['ong']['v'] * wv['ong']['fps'] if wv else 0        # tốc độ đi (px/giây ở tỉ lệ chuẩn), Bin đi theo nhịp ông
        walk_rate = {a_: (wv['ong']['v'] / wv[a_]['v'] if wv else 1) for a_ in wv}
        # góc máy: câu nào không ghi thì giữ góc câu trước; câu đầu và câu kết luôn toàn cảnh
        # Học LumReels: 0–1 giây đầu phải giữ người xem -> câu đầu (không có cảnh đi vào) mặc định cận mặt người nói,
        # câu sau mặc định về toàn cảnh cho thấy khung cảnh.
        cur_cam = 'toan'
        for k_, it in enumerate(items):
            if k_ == 0 and not it.get('intro') and not it.get('ket'):
                cur_cam = it.get('goc_may') or 'can'
            elif k_ == 1 and not items[0].get('intro') and not items[0].get('goc_may'):
                cur_cam = it.get('goc_may') or 'toan'
            else:
                cur_cam = it.get('goc_may') or cur_cam
            it['cam'] = 'toan' if it.get('ket') else cur_cam
        # Học celshorts: hình phải đổi đều (không giữ một góc máy quá ~7 giây, không lặp một khung mãi) -> tự đổi góc
        giu, tu_doi = 0.0, 0
        for k_, it in enumerate(items):
            if k_ and not it.get('ket') and not it.get('intro') and it['cam'] == items[k_ - 1]['cam'] and giu + it['dur'] > 7.0:
                c0 = it['cam']
                it['cam'] = 'trung' if c0 == 'toan' else ('toan' if c0 == 'can' else ('can' if it['ai'] != items[k_ - 1]['ai'] else 'toan'))
                tu_doi += 1
            giu = (giu + it['dur']) if k_ and it['cam'] == items[k_ - 1]['cam'] else it['dur']
        # tiếng động: vút nhẹ khi đổi góc máy, pốp/giọt/lấp lánh theo hiệu ứng biểu cảm, dâng + chuông ở câu ngẫm
        for k_, it in enumerate(items):
            if k_ and it['cam'] != items[k_ - 1]['cam'] and not it.get('ket'):
                sfx_ev.append((starts[k_] - 0.12, 'whoosh', 0.22))
            if it.get('intro') or it.get('ket'):
                continue
            for ai in ('ong', 'be'):
                sp_ = it['ai'] == ai and not it.get('im')
                kind = FX_MAP.get((it['cam_xuc'] if sp_ else it.get('nghe')) or '')
                if kind:
                    sfx_ev.append((starts[k_] + (0.15 if it['ai'] == ai else 0.6), {'hoi': 'pop', 'cham': 'pop', 'giot': 'giot', 'sao': 'sao'}[kind], 0.3))
        for k_, it in enumerate(items):
            if it.get('ket'):
                if starts[k_] > 2:
                    sfx_ev.append((starts[k_] - 1.5, 'riser', 0.3))
                sfx_ev.append((starts[k_] + (0.35 if it.get('im') else it['lead']), 'chime', 0.4))
        shadow = Image.new('RGBA', (400, 70), (0, 0, 0, 0))
        ImageDraw.Draw(shadow).ellipse((20, 15, 380, 55), fill=(0, 0, 0, 90))
        shadow = shadow.filter(ImageFilter.GaussianBlur(9))
    tt = [x.strip() for x in re.split(r'[|\n]', ng.get('tieu_de') or '') if x.strip()][:2] or ['Ngẫm']
    title = Image.new('RGBA', (W, 400), (0, 0, 0, 0))
    y = 0
    for i, ln in enumerate(tt):
        im = stroke_text(ln.upper(), 92 if len(ln) < 18 else 74, YEL if i == 0 else ORG, 8, W - 80)
        title.alpha_composite(im, (0, y)); y += im.height - 10
    # Vùng an toàn: Facebook/TikTok che ~230px phía trên (nút quay lại, tìm kiếm), ~360px phía dưới (tên trang, chú thích)
    # và cột nút bên phải. Tiêu đề + tên miền ở dải trên, phụ đề nằm trên phần trời/tường của khung cảnh, giữa màn hình.
    brand = stroke_text('ngam.blog', 40, (255, 236, 179), 4, W - 100, 'ExtraBold')
    title_y = max(200, PY0 - y - brand.height - 10)
    brand_y = title_y + y - 6
    cta = stroke_text('Đọc thêm tại NGAM.BLOG', 50, YEL, 5, W - 100)
    sub_cache = {}
    SF = F(60, 'Black')
    SMAX = W - 240                                              # chừa 120px mỗi bên (cột nút của Facebook/TikTok ở bên phải)

    def sub_img(words, k):
        """Phụ đề theo lời nói: tối đa 2 dòng, chữ đang đọc tô vàng."""
        key = (tuple(words), k)
        if key in sub_cache:
            return sub_cache[key]
        lines, cur = [], []
        for wi, w_ in enumerate(words):
            if cur and SF.getlength(' '.join(x for _, x in cur + [(wi, w_)])) > SMAX:
                lines.append(cur); cur = []
            cur.append((wi, w_))
        if cur:
            lines.append(cur)
        lh = 74
        im = Image.new('RGBA', (W, lh * len(lines) + 24), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        sp = SF.getlength(' ')
        for li, ln in enumerate(lines):
            x = (W - SF.getlength(' '.join(x for _, x in ln))) / 2
            for wi, w_ in ln:
                d.text((x, li * lh + 8), w_, font=SF, fill=YEL if wi == k else (255, 255, 255), stroke_width=7, stroke_fill=(12, 14, 18))
                x += SF.getlength(w_) + sp
        sub_cache[key] = im
        return im
    for it in items:
        it['chunks'] = chunks(it['loi'], 4 if pup else 7)          # tràn màn hình: 3–4 chữ một lần, hợp nhịp lướt điện thoại
    # ---- Câu ngẫm kiểu trích dẫn: chữ có chân nghiêng to giữa khung, ngoặc vàng đồng, từng chữ hiện theo lời ông đọc
    QF = None
    if pup and ket:
        try:
            QF = ImageFont.truetype(os.path.join(HERE, 'assets', 'fonts', 'Lora-Italic-Variable.ttf'), 78)
            try:
                QF.set_variation_by_axes([600])
            except Exception:
                pass
        except Exception as e:
            print('Không nạp được font trích dẫn:', e)
    q_words = []                                               # (ảnh chữ, x, y)
    q_box = (0, 0)
    if QF is not None:
        lines = B.T_wrap(ket, QF, 860, 8)
        lh = 104
        y0q = 0
        for li, ln in enumerate(lines):
            ws = ln.split()
            lw = QF.getlength(ln)
            x = (W - lw) / 2
            for w_ in ws:
                ww = int(QF.getlength(w_)) + 30
                im = Image.new('RGBA', (ww, lh + 30), (0, 0, 0, 0))
                ImageDraw.Draw(im).text((10, 8), w_, font=QF, fill=(245, 241, 232), stroke_width=2, stroke_fill=(30, 24, 16))
                q_words.append((im, int(x) - 10, y0q + li * lh))
                x += QF.getlength(w_ + ' ')
        q_box = (len(lines) * lh, lines)
        # từ vàng: cụm AI chọn ("tu_vang"); không có thì lấy chữ cuối câu
        allw = [w_ for ln in lines for w_ in ln.split()]
        def _n(x):
            return re.sub(r'[^\w]', '', x.lower())
        tv = [_n(x) for x in (ng.get('tu_vang') or '').split() if _n(x)]
        q_gold = set()
        if tv:
            for a0 in range(len(allw) - len(tv), -1, -1):
                if [_n(x) for x in allw[a0:a0 + len(tv)]] == tv:
                    q_gold = set(range(a0, a0 + len(tv))); break
        if not q_gold and allw:
            q_gold = {len(allw) - 1}
        q_gim = {}
        for j_ in q_gold:
            im_, x_, y_ = q_words[j_]
            w_ = allw[j_]
            g = Image.new('RGBA', im_.size, (0, 0, 0, 0))
            ImageDraw.Draw(g).text((10, 8), w_, font=QF, fill=(240, 196, 76), stroke_width=2, stroke_fill=(40, 28, 8))
            q_gim[j_] = g
        q_vcache = {}

        def q_ver(j_, im_, blur, g_):
            g_ = round(g_ * 6) / 6
            key = (j_, blur, g_)
            if key not in q_vcache:
                v_ = im_
                if g_ > 0:
                    v_ = Image.blend(im_, q_gim[j_], g_)
                if blur:
                    v_ = v_.filter(ImageFilter.GaussianBlur(blur * 2.2))
                q_vcache[key] = v_
            return q_vcache[key]
        QM = ImageFont.truetype(os.path.join(HERE, 'assets', 'fonts', 'Lora-Italic-Variable.ttf'), 170)
        q_marks = []
        for ch_ in ('“', '”'):
            im = Image.new('RGBA', (140, 170), (0, 0, 0, 0))
            ImageDraw.Draw(im).text((8, -20), ch_, font=QM, fill=(212, 175, 55))
            q_marks.append(im)
    quote_card = None
    if ket:
        f = F(52, 'Bold')
        lines = B.T_wrap('“' + ket + '”', f, 780, 7)
        hh = 70 + len(lines) * 70
        quote_card = Image.new('RGBA', (880, hh), (0, 0, 0, 0))
        dq = ImageDraw.Draw(quote_card)
        dq.rounded_rectangle((0, 0, 879, hh - 1), radius=30, fill=(255, 252, 244, 246), outline=YEL, width=6)
        for i, ln in enumerate(lines):
            dq.text(((880 - f.getlength(ln)) / 2, 36 + i * 70), ln, font=f, fill=INK)
    # nền sàn kéo dài xuống dưới khung cảnh (vùng bị chú thích Facebook che) cho khỏi trống
    floor = bg.crop((0, PH - 24, PW, PH)).resize((1, 1), Image.BOX).resize((PW, H - PY0 - PH)).convert('RGBA')
    fo = Image.new('RGBA', floor.size, (0, 0, 0, 0))
    fd = ImageDraw.Draw(fo)
    for yy in range(floor.height):
        fd.line([(0, yy), (PW, yy)], fill=BG + (int(255 * min(1, 0.15 + 0.85 * yy / floor.height)),))
    floor.alpha_composite(fo)
    shade = Image.new('RGBA', (PW, 260), (0, 0, 0, 0))
    for yy in range(260):
        ImageDraw.Draw(shade).line([(0, yy), (PW, yy)], fill=(0, 0, 0, int(120 * (1 - yy / 260))))
    rng = np.random.default_rng(7)
    blinks = {'ong': set(), 'be': set()}
    for ai, (lo, hi) in (('ong', (2.8, 4.8)), ('be', (2.0, 3.6))):
        tb = rng.uniform(0.6, 1.6)
        while tb < total:
            for k in range(3):
                blinks[ai].add(int(tb * FPS) + k)
            tb += rng.uniform(lo, hi)
    H_ONG, H_BE = 840, 672

    # ---- Khổ dọc tràn màn hình: thế giới = cảnh khổ dọc rộng W; sân khấu cũ (PW x PH) nằm trong đó
    if pup:
        wimg, WS, WXO, WGP = pup.world(scene)
        GY, GK = GROUND.get(scene, (PH - 36, 1.0))
        WYO = WGP - WS * GY                                         # chân nhân vật (GY sân khấu) đặt đúng mặt đất cảnh dọc
        WK = wimg.width / W                                         # điểm ảnh nền / 1 đơn vị thế giới
        WH = wimg.height / WK
        wsoft = wimg.filter(ImageFilter.GaussianBlur(2.2 * WK))     # phông mờ cho trung cảnh, cận cảnh
        lo = np.asarray(wimg.crop((0, int(wimg.height * 0.55), wimg.width, wimg.height)).resize((32, 32)), np.float32).reshape(-1, 3).mean(0)
        pup.set_tint(tuple(lo))
        pup.cache.clear(); pup.raw.clear()
        khk = KK.KhongKhi(scene, W, H)
        # ---- Nền 3D: bản đồ độ sâu tính sẵn (engine/nv3d/sau_doc_<cảnh>.png). Phần gần dịch nhiều, phần xa dịch ít;
        # mặt phẳng đứng yên đặt ở mặt đường chỗ hai nhân vật đứng, nên chân nhân vật không bị trượt trên nền.
        wdep = None
        fdep = os.path.join(pup.DIR, 'sau_doc_%s.png' % scene)
        if not job.get('phang') and os.path.exists(fdep) and wimg.size[0] > 0:
            try:
                import cv2
                dd_ = cv2.imread(fdep, cv2.IMREAD_GRAYSCALE)
                dd_ = cv2.resize(dd_, wimg.size, interpolation=cv2.INTER_CUBIC).astype(np.float32) / 255.0
                dd_ = cv2.GaussianBlur(dd_, (0, 0), max(2.0, wimg.width / 220))
                dd_ = cv2.dilate(dd_, cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9)))
                wdep = cv2.GaussianBlur(dd_, (0, 0), max(1.5, wimg.width / 400))
                gy0 = int(min(wimg.height - 2, WGP * WK))
                band = wdep[max(0, gy0 - int(0.03 * wimg.height)):gy0 + 2, int(wimg.width * 0.25):int(wimg.width * 0.75)]
                wdm = float(np.median(band)) if band.size else float(np.median(wdep))
                wimg_np = np.ascontiguousarray(np.asarray(wimg))
                wsoft_np = np.ascontiguousarray(np.asarray(wsoft))
                QW, QH = W // 4, H // 4                                 # tính phép dịch trên lưới nhỏ rồi phóng lên (độ sâu mượt nên không mất nét)
                gyy, gxx = np.mgrid[0:QH, 0:QW].astype(np.float32)
                gxx = (gxx + 0.5) * (W / QW) - 0.5; gyy = (gyy + 0.5) * (H / QH) - 0.5
                log('Nền chuyển động 3D (độ sâu tính sẵn)')
            except Exception as e:
                log('Bỏ nền 3D: %s' % e)
                wdep = None

    def wpt(x, y):
        return WXO + WS * x, WYO + WS * y

    UW = W - 140                                                    # bề ngang không bị cột nút like/bình luận (Facebook, TikTok) che

    def xpos(ai, it):
        """Chỗ đứng (tỉ lệ bề ngang sân khấu): hai ông cháu đứng gần như đang nói chuyện thật."""
        if it.get('ket'):
            return 0.31 if ai == 'ong' else 0.69
        return 0.35 if ai == 'ong' else 0.67

    def cam_of(it, sc):
        """(độ phóng z, x0, y0) của khung nhìn W/z x H/z trong toạ độ thế giới; máy bám người nói."""
        c = it['cam']
        fx = {a_: wpt(PW * xpos(a_, it), GY) for a_ in ('ong', 'be')}
        hh = {a_: pup.size(a_, it['p3_' + a_])[1] * sc * WS for a_ in ('ong', 'be')}
        # bề ngang hai người (kể cả gậy, tay đưa ra) và phần màn hình không bị cột nút bên phải che
        left, right = fx['ong'][0] - 175 * sc * WS, fx['be'][0] + 150 * sc * WS
        mid = (left + right) / 2
        if c == 'can':
            z = 1.9
            sp = it['ai']
            hx, hy = fx[sp][0] + (0.12 if sp == 'ong' else -0.12) * W / z, fx[sp][1] - hh[sp] * 0.86
            x0, y0 = hx - UW / z / 2, hy - H / z * 0.42
        elif c == 'trung':
            z = max(1.15, min(1.45, 0.88 * UW / (right - left)))
            top = min(fx[a_][1] - hh[a_] for a_ in ('ong', 'be'))
            x0, y0 = mid - UW / z / 2, top - H / z * 0.24
        else:
            z = 1.12                                                  # toàn cảnh: thấy cả hai người và khung cảnh
            x0 = mid - UW / z / 2
            y0 = max(fx['ong'][1], fx['be'][1]) + 80 - H / z
        return z, min(max(0.0, x0), W - W / z), min(max(0.0, y0), WH - H / z)

    GY, GK = GROUND.get(scene, (PH - 36, 1.0))

    def dong_frame(ai, t, k):
        """Ảnh động tác của nhân vật ai ở giây t: (ảnh RGBA, neo x, neo chân y). Bin quay về phía ông (lật)."""
        L = dong_lich.get(ai) or []
        flip = ai == 'be'
        cur = None
        for seg in L:
            if seg[0] <= t:
                cur = seg
            else:
                break
        if cur is None:
            ten = L[0][2] if L else (ai + '_gat')
            return pup.dong(ten, 0, k, flip)
        st_, en_, ten, spd, half = cur
        if t >= en_:
            tc = 0.0                                                # hết đoạn: đứng ở dáng gốc (khung đầu)
        elif half:
            u = t - st_
            tc = max(0.0, (u if u < half else (en_ - st_) - u)) * spd
        else:
            tc = (t - st_) * spd
        return pup.dong(ten, tc, k, flip)

    # ---- Hiệu ứng biểu cảm (kiểu hoạt hình): ? suy nghĩ, ! ngạc nhiên, giọt mồ hôi bối rối/buồn, lấp lánh khi vui
    FX_OF = FX_MAP
    fx_cache = {}

    def fx_img(kind, size):
        key = (kind, int(size))
        if key in fx_cache:
            return fx_cache[key]
        S = int(size)
        im = Image.new('RGBA', (S * 3, S * 2), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        if kind in ('hoi', 'cham'):
            ch = '?' if kind == 'hoi' else '!'
            for j, (dx, dy, kk) in enumerate(((0.2, 0.55, 0.8), (1.05, 0.15, 1.0), (1.95, 0.6, 0.75)) if kind == 'hoi' else ((0.9, 0.2, 1.1),)):
                f_ = F(int(S * kk), 'Black')
                d.text((dx * S, dy * S), ch, font=f_, fill=YEL, stroke_width=max(3, S // 12), stroke_fill=(40, 30, 10))
        elif kind == 'giot':
            r_ = S * 0.32
            cx_, cy_ = S * 1.5, S * 1.1
            d.polygon([(cx_, cy_ - r_ * 2.2), (cx_ - r_ * 0.95, cy_ - r_ * 0.2), (cx_ + r_ * 0.95, cy_ - r_ * 0.2)], fill=(120, 190, 255, 235))
            d.ellipse((cx_ - r_, cy_ - r_, cx_ + r_, cy_ + r_), fill=(120, 190, 255, 235), outline=(40, 90, 160, 255), width=max(2, S // 25))
            d.ellipse((cx_ - r_ * 0.45, cy_ - r_ * 0.55, cx_ - r_ * 0.1, cy_ - r_ * 0.1), fill=(255, 255, 255, 220))
        else:
            for dx, dy, kk in ((0.5, 0.6, 0.55), (1.5, 0.25, 0.8), (2.3, 0.9, 0.45)):
                cx_, cy_, r_ = dx * S, dy * S + S * 0.3, S * 0.4 * kk
                d.polygon([(cx_, cy_ - r_), (cx_ + r_ * 0.25, cy_ - r_ * 0.25), (cx_ + r_, cy_), (cx_ + r_ * 0.25, cy_ + r_ * 0.25),
                           (cx_, cy_ + r_), (cx_ - r_ * 0.25, cy_ + r_ * 0.25), (cx_ - r_, cy_), (cx_ - r_ * 0.25, cy_ - r_ * 0.25)],
                          fill=(255, 226, 90, 245), outline=(150, 100, 0, 255))
        fx_cache[key] = im
        return im

    def draw_fx(panel, it, st, heads, z):
        if it.get('intro') or it.get('ket'):
            return
        for ai, (hx, hy) in heads.items():
            e = it['cam_xuc'] if it['ai'] == ai and not it.get('im') else it.get('nghe')
            kind = FX_OF.get(e or '')
            t0 = 0.15 if it['ai'] == ai else 0.6
            if not kind or not (t0 < st < t0 + 1.6):
                continue
            u = st - t0
            pop = min(1.0, u / 0.18) * (1 + 0.15 * math.sin(min(1.0, u / 0.3) * math.pi))
            a_ = min(1.0, (t0 + 1.6 - st) / 0.3)
            S = 95 * z / WS * pop
            if S < 8:
                continue
            im = fx_img(kind, S)
            if a_ < 1:
                im = im.copy(); im.putalpha(im.getchannel('A').point(lambda v: int(v * a_)))
            side = -1 if ai == 'ong' else 1
            px = int(hx + side * 40 * z / WS - im.width / 2)
            put(panel, im, min(max(10, px), W - im.width - 10), max(240, int(hy - im.height * 0.95)))

    # ---- Phụ đề khung trắng nhỏ, một ý một lần (như phim hoạt hình đăng TikTok)
    SB = F(54, 'Bold')
    box_cache = {}

    def sub_box(text):
        if text in box_cache:
            return box_cache[text]
        lines = B.T_wrap(text, SB, 800, 3)
        lh = 68
        w_ = int(max(SB.getlength(l_) for l_ in lines)) + 64
        h_ = lh * len(lines) + 34
        im = Image.new('RGBA', (w_ + 12, h_ + 12), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((6, 10, w_ + 6, h_ + 10), radius=24, fill=(0, 0, 0, 60))
        d.rounded_rectangle((4, 4, w_ + 4, h_ + 4), radius=24, fill=(255, 255, 255, 238))
        for li, l_ in enumerate(lines):
            d.text(((w_ + 8 - SB.getlength(l_)) / 2, 18 + li * lh), l_, font=SB, fill=INK)
        box_cache[text] = im
        return im

    mat_now = {}                                                      # (x giữa, đỉnh đầu, chiều cao) trên màn hình của khung đang dựng
    QA = {'doi_pd': 0, 'dong': 0, 'mau': 0, 'lia': 0}

    def pup_frame(fi, t, i, it, st, talk):
        mat_now.clear()
        sc = (0.8 if it.get('ket') else 1.0) * GK
        z, vx0, vy0 = cam_of(it, sc)
        z_b = z                                                        # góc máy gốc của câu (trước khi đẩy chậm)
        if it['cam'] == 'toan':                                       # đẩy máy rất chậm trong cảnh toàn; câu ngẫm đẩy rõ hơn (1,10×)
            zz = z * (1.0 + (0.10 * min(1.0, st / 6.0) + 0.012 * max(0.0, st - 6.0) if it.get('ket') else 0.03 * min(1.0, st / max(1.0, it['dur']))))
            vx0 += (W / z - W / zz) / 2; vy0 += (H / z - H / zz)
            z = zz
        else:                                                         # trung, cận: máy vẫn trôi vào chậm (không bao giờ đứng im)
            zz = z * (1.0 + 0.035 * min(1.0, st / max(2.0, it['dur'])))
            vx0 += (W / z - W / zz) / 2; vy0 += (H / z - H / zz) * 0.45
            z = zz
        cam_now = (z, vx0, vy0)
        if wdep is not None:
            import cv2
            srcn = wsoft_np if z > 1.3 else wimg_np
            X = (vx0 + gxx / z) * WK
            Y = (vy0 + gyy / z) * WK
            par = 2.2 * (z / z_b - 1.0)                                # máy đẩy vào bao nhiêu thì vật gần phóng nhanh hơn bấy nhiêu
            sway = 0.018 * W * WK * math.sin(2 * math.pi * t / 14.0)   # đung đưa rất chậm: cảnh luôn có chiều sâu
            Fx, Fy = (vx0 + W / (2 * z)) * WK, WGP * WK               # điểm lấy nét: mặt đường giữa khung
            Xs, Ys = X, Y
            for _ in range(2):
                dd = cv2.remap(wdep, Xs.astype(np.float32), Ys.astype(np.float32), cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE) - wdm
                Xs = Fx + (X - Fx) * (1 - par * dd) - sway * dd
                Ys = Fy + (Y - Fy) * (1 - par * dd)
            Xf = cv2.resize(Xs.astype(np.float32), (W, H), interpolation=cv2.INTER_LINEAR)
            Yf = cv2.resize(Ys.astype(np.float32), (W, H), interpolation=cv2.INTER_LINEAR)
            panel = Image.fromarray(cv2.remap(srcn, Xf, Yf, cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT), 'RGB').convert('RGBA')
        else:
            src = wsoft if z > 1.3 else wimg
            panel = src.crop((round(vx0 * WK), round(vy0 * WK), round((vx0 + W / z) * WK), round((vy0 + H / z) * WK))).resize((W, H), Image.BILINEAR).convert('RGBA')
        x0, y0 = (vx0 - WXO) / WS, (vy0 - WYO) / WS                   # góc khung nhìn quy về toạ độ sân khấu
        khk.hat(panel, t, cam_now, chi_tien_canh=False)                # bụi nắng, đom đóm, lá xa: sau lưng nhân vật
        z = z * WS                                                    # 1 đơn vị sân khấu = z điểm ảnh trên màn hình
        heads = {}
        for ai in ('ong', 'be'):
            speaking = it['ai'] == ai and not it.get('im')
            pose = it['p3_' + ai]
            v = 'nham' if fi in blinks[ai] else 'goc'
            if speaking and talk:
                f2 = fi - fi % 2                                      # giữ mỗi khẩu hình ít nhất 2 khung
                lv = (env[f2] if f2 < len(env) else 0) / thr
                v = 'he' if lv < 1.9 else ('o' if (f2 // 2) % 4 == 3 else 'a')
            ph = 0.0 if ai == 'ong' else 1.7
            k = sc * z * (1 + round(0.006 * math.sin(t * 2 * math.pi / 3.4 + ph) / 0.003) * 0.003)   # thở
            bob = 2.5 * z * math.sin(t * 2 * math.pi * 1.6) if speaking and talk else 0
            wx = PW * xpos(ai, it)
            sx, sy = (wx - x0) * z, (GY - y0) * z                      # chân nhân vật trên màn hình
            # --- đi bộ: (hệ số hiện dáng đứng, khung đi, vị trí x thế giới, quay trái?)
            wk = None
            if it.get('intro') or it.get('di'):
                q = pup.man['di'][ai]
                dirn = 1 if ai == 'ong' else -1                         # ông vào từ trái, Bin vào từ phải
                if it.get('intro'):
                    tw = it['dur'] - 0.1
                    kk = min(st, tw)
                    idx = int(kk * q['fps'] * walk_rate[ai])
                    wk = (max(0.0, (st - tw) / 0.1), idx, wx - dirn * walk_v * sc * (tw - kk), dirn < 0)
                else:
                    ts = 0.6 if it.get('im') else it['lead'] + it['vd'] + 0.8    # đọc xong câu ngẫm, lặng một nhịp rồi mới quay đi
                    if st > ts:
                        kk = st - ts
                        wk = (max(0.0, 1 - kk / 0.1), int(kk * q['fps'] * walk_rate[ai]), wx + walk_v * sc * kk, False)
            if wk:
                a_st, idx, wxx, flip = wk
                wsx = (wxx - x0) * z
                imw, axw = pup.walk(ai, idx, sc * z, flip)
                sw = int(imw.width * 0.5)
                if sw > 10:
                    put(panel, shadow.resize((sw, max(8, int(46 * z)))), int(wsx - sw / 2), int(sy - 26 * z))
                if a_st <= 0:
                    put(panel, imw, int(wsx - axw), int(sy - imw.height))
                    continue
                if dong_lich:
                    im, ax, by = dong_frame(ai, t, sc * z)
                else:
                    im, ax = pup.img(ai, pose, 'goc', k); by = im.height
                if a_st < 1:                                         # chuyển dáng đi <-> đứng: hình cũ đặc, hình mới hiện dần đè lên
                    im = im.copy(); im.putalpha(im.getchannel('A').point(lambda a_: int(a_ * a_st)))
                    put(panel, imw, int(wsx - axw), int(sy - imw.height))
                put(panel, im, int(sx - ax), int(sy - by))
                continue
            heads[ai] = (sx, sy - pup.size(ai, pose)[1] * sc * z)
            mat_now[ai] = (sx, sy - pup.size(ai, pose)[1] * sc * z, pup.size(ai, pose)[1] * sc * z)
            if dong_lich:                                             # nhân vật cử động bằng đoạn video AI
                im, ax, by = dong_frame(ai, t, sc * z)
                sw = int((290 if ai == 'ong' else 240) * sc * z)
                put(panel, shadow.resize((max(10, sw), max(8, int(46 * z)))), int(sx - sw / 2), int(sy - 26 * z))
                put(panel, im, int(sx - ax), int(sy - by))
                continue
            prev = items[i - 1]['p3_' + ai] if i > 0 else pose
            fade = min(1.0, st / 0.2) if i > 0 and prev != pose and items[i - 1]['cam'] == it['cam'] else 1.0
            sw = int(pup.size(ai, pose)[0] * sc * z * 0.62)
            if sw > 10:
                put(panel, shadow.resize((sw, max(8, int(46 * z)))), int(sx - sw / 2), int(sy - 26 * z))
            if fade < 1:
                im0, ax0 = pup.img(ai, prev, 'goc', k)
                im0 = im0.copy(); im0.putalpha(im0.getchannel('A').point(lambda a_: int(a_ * (1 - fade))))
                put(panel, im0, int(sx - ax0), int(sy - im0.height))
            im, ax = pup.img(ai, pose, v, k)
            if fade < 1:
                im = im.copy(); im.putalpha(im.getchannel('A').point(lambda a_: int(a_ * fade)))
            put(panel, im, int(sx - ax), int(sy - im.height + bob))
        draw_fx(panel, it, st, heads, z)
        khk.hat(panel, t, cam_now, chi_tien_canh=True)                 # lá to, mờ bay ngang trước mặt (tiền cảnh)
        return panel

    topshade = Image.new('RGBA', (W, 520), (0, 0, 0, 0))
    for yy in range(520):
        ImageDraw.Draw(topshade).line([(0, yy), (W, yy)], fill=(0, 0, 0, int(110 * (1 - yy / 520) ** 1.6)))
    brand_s = stroke_text('ngam.blog', 36, (255, 240, 200), 4, 400, 'ExtraBold')

    WHIP = 0.17                                                       # lia máy 5 khung khi đổi góc (không cắt cứng)

    def whip(img, u, dirn):
        """u: 0 (vừa đổi cảnh) -> 1 (đứng yên). Hình trượt vào kèm nhoè chuyển động ngang."""
        e = (1 - u) ** 2
        off, L = int(dirn * 150 * e), int(110 * e)
        a = np.asarray(img.convert('RGB'), np.float32)
        if L >= 4:
            pad = np.pad(a, ((0, 0), (L, L), (0, 0)), mode='edge')
            acc = np.zeros_like(a)
            n = max(8, min(16, L // 6))                                 # đủ lớp để vệt nhoè liền, không thành bóng rời
            for j in range(n):
                d = int(L * (j / (n - 1) - 0.5) * 2)
                acc += pad[:, L + d:L + d + W]
            a = acc / n
        if off:
            a = np.roll(a, off, axis=1)
            if off > 0:
                a[:, :off] = a[:, off:off + 1]
            else:
                a[:, off:] = a[:, off - 1:off]
        return Image.fromarray(a.astype(np.uint8), 'RGB').convert('RGBA')

    def full_frame(fi, t, i, it, st, talk):
        base = pup_frame(fi, t, i, it, st, talk)
        if i > 0 and st < WHIP and it['cam'] != items[i - 1]['cam'] and not items[i - 1].get('intro'):
            base = whip(base, st / WHIP, -1 if it['ai'] == 'be' else 1)
            if st < 1 / FPS:
                QA['lia'] += 1
        if i == 0 and st < 0.12:                                       # vào hình gần như ngay (giây đầu là để móc người xem)
            base.alpha_composite(Image.new('RGBA', base.size, (0, 0, 0, int(255 * (1 - st / 0.12)))))
        tia = 1.0
        base.alpha_composite(topshade, (0, 0))
        base.alpha_composite(brand_s, ((W - brand_s.width) // 2, 250))
        if t < 3.0:                                                    # tiêu đề chỉ hiện 3 giây đầu
            a_ = min(1.0, (3.0 - t) / 0.4) * min(1.0, t / 0.25 + 0.2)
            ti = title
            if a_ < 1:
                ti = title.copy(); ti.putalpha(ti.getchannel('A').point(lambda v: int(v * a_)))
            base.alpha_composite(ti, (0, 330))
        if it.get('ket') and q_words:
            q0 = 0.25 if it.get('im') else max(0.0, it['lead'] - 0.2)          # cảnh sau tối và mờ dần
            k = min(1.0, max(0.0, (st - q0) / 0.8))
            tia = 1 - k
            if k > 0:
                base = base.filter(ImageFilter.GaussianBlur(8 * k)) if k > 0.05 else base
                base.alpha_composite(Image.new('RGBA', base.size, (8, 6, 4, int(255 * 0.62 * k))))
                khk.hat(base, t, (1.0, 0.0, 0.0), alpha=0.55 * k, chi_tien_canh=False)   # bụi sáng vẫn trôi trên nền tối
                hq = q_box[0]
                top = int(H * 0.40 - hq / 2)
                # từng chữ hiện theo lời đọc (khung lặng: hiện dần trong 2,5 giây)
                if it.get('im'):
                    p_ = (st - q0 - 0.3) / 2.5
                else:
                    p_ = (st - it['lead']) / max(0.5, it['vd'])
                n_ = len(q_words)
                for j_, (im_, x_, y_) in enumerate(q_words):
                    a_ = min(1.0, max(0.0, (p_ * n_ - j_ + 0.6) / 1.2))
                    if a_ <= 0:
                        break
                    # chữ hiện từ nhoè sang rõ (như mẫu thuỷ mặc); từ vàng sáng lên sau cùng, khi ông đọc xong
                    g_ = min(1.0, max(0.0, (p_ - 1.0) * 2.5)) if j_ in q_gold else 0.0
                    wim = q_ver(j_, im_, round((1 - a_) * 3), g_)
                    if a_ < 1:
                        wim = wim.copy(); wim.putalpha(wim.getchannel('A').point(lambda v, a_=a_: int(v * a_)))
                    base.alpha_composite(wim, (x_, top + y_ + int(14 * (1 - a_))))
                mk = q_marks[0].copy(); mk.putalpha(mk.getchannel('A').point(lambda v: int(v * k)))
                base.alpha_composite(mk, (70, top - 120))
                if p_ >= 1:
                    mk2 = q_marks[1].copy(); a2 = min(1.0, (p_ - 1) * 3 + 0.3)
                    mk2.putalpha(mk2.getchannel('A').point(lambda v: int(v * a2)))
                    base.alpha_composite(mk2, (W - 210, top + hq - 40))
                    ca = min(1.0, (p_ - 1) * 2 + 0.2)
                    cc = cta.copy(); cc.putalpha(cc.getchannel('A').point(lambda v: int(v * ca)))
                    base.alpha_composite(cc, (0, top + hq + 90))
        elif it.get('ket'):
            if quote_card is not None:
                k = min(1.0, st / 0.45)
                qc = quote_card.resize((max(1, int(quote_card.width * (0.9 + 0.1 * k))), max(1, int(quote_card.height * (0.9 + 0.1 * k)))), Image.BILINEAR)
                if k < 1:
                    qc.putalpha(qc.getchannel('A').point(lambda v: int(v * k)))
                base.alpha_composite(qc, ((W - qc.width) // 2, 360))
                base.alpha_composite(cta, (0, 380 + quote_card.height))
        elif not it.get('intro') and st >= it['lead'] - 0.05:
            cks = it['chunks']
            tot = sum(len(c) for c in cks) or 1
            pos = max(0.0, (st - it['lead']) / max(0.4, it['vd'])) * tot
            acc_, curc = 0, cks[-1]
            for c in cks:
                if pos <= acc_ + len(c):
                    curc = c; break
                acc_ += len(c)
            sb = sub_box(curc)
            yb = 1330
            for (mx, mtop, mh) in mat_now.values():                    # phụ đề không được che mặt (vùng mặt ~ 1/4 trên của người)
                if mtop - 20 < yb + sb.height / 2 and mtop + mh * 0.26 > yb - sb.height / 2 and abs(mx - W / 2) < sb.width / 2 + 120:
                    yb = 1500 if mtop + mh * 0.26 < 1500 - sb.height / 2 - 10 else max(560, int(mtop - sb.height / 2 - 30))
                    QA['doi_pd'] += 1
                    break
            base.alpha_composite(sb, ((W - sb.width) // 2 - 20, int(yb - sb.height // 2)))
        return khk.phim(base, t, tia)                                   # tia nắng, chập chờn, góc tối, hạt phim

    def frame(fi):
        t = fi / FPS
        i = max(j for j in range(len(items)) if starts[j] <= t + 1e-6)
        it = items[i]
        st = t - starts[i]
        talk = (env[fi] > thr if fi < len(env) else False) and st > it['lead'] and not it.get('im')
        if pup:
            return full_frame(fi, t, i, it, st, talk)
        base = Image.new('RGBA', (W, H), BG + (255,))
        base.alpha_composite(title, (0, title_y))
        if pup:
            panel = pup_frame(fi, t, i, it, st, talk)
        else:
            panel = bg.copy().convert('RGBA')
        sc = 0.8 if it.get('ket') else 1.0
        for ai in (() if pup else ('ong', 'be')):
            speaking = it['ai'] == ai
            if speaking:
                expr = it['cam_xuc']
            else:
                expr = it['nghe'] or ('vui_ve' if it.get('ket') else 'binh_thuong')
            opts = {'blink': fi in blinks[ai]}
            if speaking and talk:
                opts['mouth'] = 'noi' if (fi // 3) % 2 == 0 else 'o'
            if ai == 'be':
                k = min(1.0, st / 0.5)
                pz = pose_mix(POSE_LIB[it['pose_from']], POSE_LIB[it['pose_to']], round(k * 8) / 8)
                opts['pose'] = pz
                h = int(H_BE * sc)
                im = painter.img('be', 'nghieng_trai', expr, h, opts)
                cx = int(PW * (0.72 if not it.get('ket') else 0.76))
            else:
                h = int(H_ONG * sc)
                im = painter.img('ong', 'nghieng_phai', expr, h, opts)
                cx = int(PW * (0.27 if not it.get('ket') else 0.24))
            bob = int(round(3 * math.sin(t * 2 * math.pi * 1.3))) if speaking and talk else 0
            feet = int(h * (688 - 40) / 670)
            panel.alpha_composite(im, (cx - im.width // 2, PH - 28 - feet + bob - (0 if ai == 'be' else 0)))
        if it.get('ket') and quote_card is not None:
            k = min(1.0, st / 0.45)
            qc = quote_card.resize((max(1, int(quote_card.width * (0.9 + 0.1 * k))), max(1, int(quote_card.height * (0.9 + 0.1 * k)))), Image.BILINEAR)
            if k < 1:
                qc.putalpha(qc.getchannel('A').point(lambda v: int(v * k)))
            panel.alpha_composite(qc, ((PW - qc.width) // 2, 24))
        if i == 0 and st < 0.3:
            panel.alpha_composite(Image.new('RGBA', panel.size, (0, 0, 0, int(255 * (1 - st / 0.3)))))
        if not it.get('ket'):
            panel.alpha_composite(shade, (0, 0))
        base.alpha_composite(panel, (PX0, PY0))
        base.alpha_composite(floor, (0, PY0 + PH))
        if it.get('ket'):
            base.alpha_composite(cta, (0, brand_y))
        elif it.get('intro'):
            base.alpha_composite(brand, (0, brand_y))
        else:
            base.alpha_composite(brand, (0, brand_y))
            cks = it['chunks']
            tot = sum(len(c) for c in cks) or 1
            pos = max(0.0, (st - it['lead']) / max(0.4, it['vd'])) * tot
            acc_, curc, off = 0, cks[-1], len(cks[-1])
            for c in cks:
                if pos <= acc_ + len(c):
                    curc, off = c, pos - acc_; break
                acc_ += len(c)
            words = curc.split()
            k, a2 = len(words) - 1, 0
            for wi, w_ in enumerate(words):
                a2 += len(w_) + 1
                if off <= a2:
                    k = wi; break
            if st < it['lead']:
                k = -1
            base.alpha_composite(sub_img(words, k), (0, PY0 + 22))
        return base.convert('RGB')

    try:
        bi = min(1, len(items) - 1)
        frame(int(starts[bi] * FPS + FPS)).save(os.path.join(out_dir, 'bia.jpg'), quality=88)
    except Exception as e:
        print('Không tạo được ảnh bìa:', e)
    log('Đang dựng hình (%.0f giây)...' % total)
    silent = os.path.join(tmp, 'v.mp4')
    p = subprocess.Popen([E.ffmpeg_exe(), '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H),
                          '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '21', '-maxrate', '3600k', '-bufsize', '7200k', '-pix_fmt', 'yuv420p', silent],
                         stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    prev_small = None
    for fi in range(nfr):
        fr_ = frame(fi)
        p.stdin.write(fr_.tobytes())
        if pup and fi % 3 == 0:                                       # tự soát: khung hình có chuyển động không
            sm = np.asarray(fr_.resize((54, 96), Image.BILINEAR), np.float32)
            if prev_small is not None:
                QA['mau'] += 1
                QA['dong'] += float(np.abs(sm - prev_small).mean()) > 0.12   # đứng im thật ~0; cảnh kết êm vẫn ~0,3–0,7
            prev_small = sm
        if fi % (FPS * 10) == 0:
            log('Đang dựng hình', fi / nfr)
    p.stdin.close()
    painter.close()
    log('Đã vẽ %d dáng nhân vật' % painter.n)
    if p.wait() != 0:
        raise E.VideoError('ffmpeg lỗi: ' + p.stderr.read().decode('utf-8', 'ignore')[-500:])
    out = os.path.join(out_dir, 'video.mp4')
    write_mix()
    chuan = os.path.join(tmp, 'mix_chuan.wav')
    if A.loudnorm(E.ffmpeg_exe(), audio, chuan):              # âm lượng chuẩn −14 LUFS như Facebook/TikTok
        audio = chuan
    E.run_ff(['-i', silent, '-i', audio, '-c:v', 'copy', '-c:a', 'aac', '-b:a', '192k', '-shortest', '-movflags', '+faststart', out])
    link = ng.get('link') or 'https://www.ngam.blog'
    tit = ' '.join(tt)
    cau = plain(ng.get('cau') or ket)
    hook = plain(items[0]['loi'])
    hashtags = '#ngam #ngamvn #caunoihay #triet ly #baihoccuocsong'.replace('#triet ly', '#trietly')
    posts = {'facebook': '💭 %s\n\n“%s”\n\n👉 Thêm nhiều câu hay mỗi ngày tại ngam.blog (link ở bình luận đầu tiên)\n%s' % (tit, cau, hashtags),
             'tiktok': '💭 %s – %s\n%s #xuhuong' % (tit, hook[:80], hashtags),
             'youtube_title': (tit + ' | Ngẫm')[:90] + ' #shorts',
             'youtube': '“%s”\n\n📖 Đọc thêm: %s\n\n%s #shorts' % (cau, link, hashtags),
             'binh_luan': '📖 Đọc thêm hàng trăm câu hay tại đây: %s' % link,
             'ngam': cau}
    kt = []
    if pup:
        try:
            kt = kiem_tra(items, starts, total, sfx_ev, QA, tu_doi)
        except Exception as e:
            print('Tự soát lỗi:', e)
    return {'voice': voice_name, 'fallback': fallback, 'posts': posts, 'seconds_video': round(total, 1), 'kiem_tra': kt}


def main(job, out_dir, slug):
    os.makedirs(out_dir, exist_ok=True)
    ng = job.get('ngam') or {}
    name = (job.get('name') or ('Ngẫm: ' + ' '.join(x.strip() for x in re.split(r'[|\n]', ng.get('tieu_de') or '') if x.strip())))[:80]
    info = {'ok': False, 'kind': 'ngam', 'name': name, 'file': slug(name) + '.mp4', 'created': int(time.time()),
            'by': job.get('by', ''), 'fmt': 'doc', 'lv': job.get('lv', ''), 'link': ng.get('link', ''),
            'script': '\n'.join(('%s: ' % TEN.get(c.get('ai'), 'Ông')) + plain(c.get('loi')) for c in (ng.get('thoai') or ng.get('canh') or []))[:3000]}
    t0 = time.time()
    try:
        r = build(job, out_dir, lambda m, f=None: print('>>', m, '' if f is None else '(%d%%)' % int(f * 100), flush=True))
        if r.get('kiem_tra'):
            info['kiem_tra'] = r['kiem_tra']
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
