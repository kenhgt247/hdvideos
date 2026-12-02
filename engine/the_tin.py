# -*- coding: utf-8 -*-
"""Thẻ đồ hoạ cho bản tin (học bố cục các mẫu của auto-video-gen, MIT): máy tự đọc câu tin, không cần AI.

- so_lon   : câu có con số đáng chú ý -> con số thật to, đếm tăng dần, đơn vị bên dưới.
- so_sanh  : câu kiểu "tăng từ X lên Y", "giảm từ X xuống/còn Y" -> 2 ô TRƯỚC / NAY, mũi tên, % thay đổi.
- danh_sach: lời chào đầu bản tin -> các tiêu đề tin hiện lần lượt theo số thứ tự.
"""
import math
import re

from PIL import Image, ImageDraw

import tintuc as T
from tintuc import F, plain

YEL = (255, 212, 0)
RED = (226, 35, 43)
GRN = (40, 190, 100)
INK = (15, 15, 18)

DV = (r'%|phần trăm|triệu|tỷ|tỉ|nghìn tỷ|nghìn|ngàn|USD|đô la|đồng|km|mét|m2|m²|ha|tấn|kg|người|ca|hộ|xe|căn|lượt|'
      r'trường|học sinh|sinh viên|lao động|doanh nghiệp|điểm|độ|năm|tháng|ngày|giờ|phút|lần|vụ')
NUM = r'(\d{1,3}(?:\.\d{3})+(?:,\d+)?|\d+(?:,\d+)?)'
RX_SO = re.compile(NUM + r'(?:\s*(' + DV + r'))?(?:\s+(' + DV + r'))?', re.I)
RX_SS = re.compile(r'từ\s+' + NUM + r'\s*(' + DV + r')?(?:\s+(?:' + DV + r'))?\s+(?:lên|xuống|còn|tới|đến|thành)(?:\s+(?:còn|mức|tới|đến))?\s+(?:mức\s+)?'
                   + NUM + r'\s*(' + DV + r')?(?:\s+(' + DV + r'))?', re.I)


def so(txt):
    """'1.200' -> 1200; '2,5' -> 2.5"""
    return float(txt.replace('.', '').replace(',', '.'))


def viet_so(v, mau):
    """Viết v theo đúng kiểu của chuỗi mẫu (dấu chấm nghìn, dấu phẩy thập phân)."""
    dec = len(mau.split(',')[1]) if ',' in mau else 0
    s = ('%.' + str(dec) + 'f') % v
    nguyen, _, le = s.partition('.')
    if '.' in mau or len(nguyen) > 4:
        nguyen = '{:,}'.format(int(nguyen)).replace(',', '.')
    return nguyen + (',' + le if le else '')


def phan_tich(cau):
    """Trả về thẻ hợp với câu (dict) hoặc None."""
    t = plain(cau)
    m = RX_SS.search(t)
    if m:
        a, u1, b, u2, u3 = m.group(1), m.group(2), m.group(3), m.group(4), m.group(5)
        try:
            va, vb = so(a), so(b)
        except ValueError:
            va = vb = 0
        u = (u2 or u1 or '').strip()
        if va > 0 and vb != va and (not u1 or not u2 or u1.lower() == u2.lower()):
            return {'kieu': 'so_sanh', 'a': a, 'b': b, 'va': va, 'vb': vb, 'dv': (u + (' ' + u3 if u3 else '')).strip(),
                    'pct': (vb - va) / va * 100, 'pct_ok': u != '%'}
    best = None
    for m in RX_SO.finditer(t):
        n, u, u2 = m.group(1), (m.group(2) or ''), (m.group(3) or '')
        try:
            v = so(n)
        except ValueError:
            continue
        pre = t[max(0, m.start() - 6):m.start()]
        post = t[m.end():m.end() + 2]
        if re.search(r'\d[/\-]$', pre) or post.startswith(('/', '-')):     # ngày tháng 12/3, 2024-2025
            continue
        if not u and (1900 <= v <= 2100 or v < 10):                    # năm, số nhỏ không đơn vị
            continue
        if u.lower() in ('năm', 'tháng', 'ngày', 'giờ', 'phút') and v < 100:
            continue
        diem = (3 if u else 0) + (2 if u.lower() in ('%', 'phần trăm', 'tỷ', 'tỉ', 'triệu', 'nghìn tỷ') else 0) + min(3, math.log10(max(v, 1)))
        if best is None or diem > best[0]:
            best = (diem, n, u, u2, v)
    if best and best[0] >= 3.5:
        _, n, u, u2, v = best
        dv = (u + (' ' + u2 if u2 and u2.lower() != u.lower() else '')).strip()
        return {'kieu': 'so_lon', 'so': n, 'v': v, 'dv': 'phần trăm' if dv == '%' else dv, 'pct': u == '%'}
    return None


def _ease(x):
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def _card(w, h, fill=(0, 0, 0, 205), r=28, edge=None):
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=r, fill=fill, outline=edge, width=6 if edge else 0)
    return im


def _fit(txt, w, size, weight='Black'):
    while size > 30 and F(size, weight).getlength(txt) > w:
        size -= 4
    return F(size, weight)


class TheSoLon:
    """Con số lớn đếm tăng dần (0,7 giây), đơn vị và nhãn vàng phía dưới."""

    def __init__(self, info, W, cy):
        self.i, self.W, self.cy = info, W, cy
        self.cw, self.ch = min(900, W - 120), 290
        self.bg = _card(self.cw, self.ch, edge=YEL)

    def draw(self, base, t):
        if t < 0:
            return
        a = _ease(t / 0.25)
        k = _ease((t - 0.1) / 0.7)
        dv_on = not self.i.get('pct') and bool(self.i['dv'])
        txt = viet_so(self.i['v'] * k, self.i['so']) + ('%' if self.i.get('pct') else '')
        im = self.bg.copy()
        d = ImageDraw.Draw(im)
        f = _fit(viet_so(self.i['v'], self.i['so']) + ('%' if self.i.get('pct') else ''), self.cw - 80, 160)
        d.text(((self.cw - f.getlength(txt)) / 2, 12 if dv_on else 50), txt, font=f, fill=YEL, stroke_width=4, stroke_fill=INK)
        dv = '' if self.i.get('pct') else self.i['dv'].upper()
        if dv:
            fu = _fit(dv, self.cw - 80, 58, 'ExtraBold')
            d.text(((self.cw - fu.getlength(dv)) / 2, self.ch - 92), dv, font=fu, fill=(255, 255, 255))
        s = 0.85 + 0.15 * _ease(t / 0.3) + 0.05 * math.sin(min(1.0, t / 0.35) * math.pi)
        if s != 1 or a < 1:
            im = im.resize((max(1, int(im.width * s)), max(1, int(im.height * s))), Image.BILINEAR)
            if a < 1:
                im.putalpha(im.getchannel('A').point(lambda v: int(v * a)))
        base.alpha_composite(im, ((self.W - im.width) // 2, int(self.cy - im.height / 2)))


class TheSoSanh:
    """Hai ô TRƯỚC (xám) / NAY (vàng), mũi tên lên xanh / xuống đỏ, % thay đổi."""

    def __init__(self, info, W, cy):
        self.i, self.W, self.cy = info, W, cy - 18
        self.bw, self.bh = (W - 200) // 2, 250
        up = info['vb'] > info['va']
        self.col = GRN if up else RED
        self.up = up

    def _box(self, nhan, so_txt, dv, nen, chu, t):
        im = _card(self.bw, self.bh, fill=nen + (235,))
        d = ImageDraw.Draw(im)
        fl = F(40, 'ExtraBold')
        d.text(((self.bw - fl.getlength(nhan)) / 2, 22), nhan, font=fl, fill=chu)
        f = _fit(so_txt, self.bw - 40, 104)
        d.text(((self.bw - f.getlength(so_txt)) / 2, 66), so_txt, font=f, fill=chu)
        if dv:
            fu = _fit(dv, self.bw - 40, 40, 'Bold')
            d.text(((self.bw - fu.getlength(dv)) / 2, self.bh - 58), dv, font=fu, fill=chu)
        return im

    def draw(self, base, t):
        if t < 0:
            return
        i = self.i
        x1, x2 = 60, self.W - 60 - self.bw
        y = int(self.cy - self.bh / 2)
        a1 = _ease(t / 0.3)
        L = self._box('TRƯỚC', i['a'], i['dv'], (60, 62, 70), (235, 235, 240), t)
        L.putalpha(L.getchannel('A').point(lambda v: int(v * a1)))
        base.alpha_composite(L, (int(x1 - 80 * (1 - a1)), y))
        if t > 0.35:
            k = _ease((t - 0.35) / 0.7)
            v = i['va'] + (i['vb'] - i['va']) * k
            R = self._box('NAY', viet_so(v, i['b']), i['dv'], YEL, INK, t)
            a2 = _ease((t - 0.35) / 0.3)
            R.putalpha(R.getchannel('A').point(lambda q: int(q * a2)))
            base.alpha_composite(R, (int(x2 + 80 * (1 - a2)), y))
        # mũi tên giữa + % thay đổi
        if t > 0.3:
            k = _ease((t - 0.3) / 0.4)
            d = ImageDraw.Draw(base)
            cx, cy = self.W // 2, int(self.cy)
            r = int(58 * k)
            if r > 4:
                d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=self.col + (255,), outline=(255, 255, 255), width=5)
                s = r * 0.55
                if self.up:
                    d.polygon([(cx, cy - s), (cx + s, cy + s * 0.5), (cx - s, cy + s * 0.5)], fill=(255, 255, 255))
                else:
                    d.polygon([(cx, cy + s), (cx + s, cy - s * 0.5), (cx - s, cy - s * 0.5)], fill=(255, 255, 255))
            if i.get('pct_ok') and t > 1.0:
                p = i['pct']
                txt = ('+' if p > 0 else '−') + viet_so(abs(p), '1,0' if abs(p) < 10 else '1') + '%'
                pi = T.pill(txt, 58, (255, 255, 255), self.col + (255,), padx=26, pady=10, weight='Black', radius=16)
                ap = _ease((t - 1.0) / 0.3)
                pi.putalpha(pi.getchannel('A').point(lambda q: int(q * ap)))
                base.alpha_composite(pi, ((self.W - pi.width) // 2, y + self.bh - pi.height // 2))   # đè lên mép dưới, giữa 2 ô


class TheDanhSach:
    """Mục lục đầu bản tin: '1  Tiêu đề tin', từng dòng trượt vào theo lời chào."""

    def __init__(self, titles, W, y0, maxh):
        self.W = W
        n = len(titles)
        self.rows = []
        rh = min(130, max(84, maxh // max(1, n)))
        fs = 44 if rh >= 110 else 38
        f = F(fs, 'ExtraBold')
        for k, tt in enumerate(titles):
            tt = plain(tt)
            while f.getlength(tt) > W - 260 and len(tt) > 8:
                tt = tt[:-2].rstrip() + '…' if not tt.endswith('…') else tt[:-3].rstrip() + '…'
            im = _card(W - 100, rh - 14, fill=(0, 0, 0, 200), r=20)
            d = ImageDraw.Draw(im)
            nr = (rh - 14) // 2
            d.ellipse((14, 7, 14 + 2 * nr - 14, 7 + 2 * nr - 14), fill=YEL)
            fn = F(int(nr * 0.95), 'Black')
            sn = str(k + 1)
            d.text((14 + nr - 7 - fn.getlength(sn) / 2, (rh - 14) / 2 - nr * 0.62), sn, font=fn, fill=INK)
            d.text((2 * nr + 28, (rh - 14) / 2 - fs * 0.62), tt, font=f, fill=(255, 255, 255))
            self.rows.append((im, y0 + k * rh))

    def draw(self, base, t, span):
        n = len(self.rows)
        for k, (im, y) in enumerate(self.rows):
            ta = 0.2 + span * k / max(1, n)
            if t < ta:
                break
            a = _ease((t - ta) / 0.3)
            if a < 1:
                im = im.copy(); im.putalpha(im.getchannel('A').point(lambda q: int(q * a)))
            base.alpha_composite(im, (int(50 + 120 * (1 - a)), int(y)))
