# -*- coding: utf-8 -*-
"""Video ĐIỂM TIN 15–60 giây (dọc 9:16) kiểu TIN NÓNG: ảnh minh họa full màn hình zoom chậm,
chữ to bật theo giọng đọc (nền đen / tô vàng), dải chữ chạy tiêu đề, nhạc nền dồn dập, luôn ghi NGUỒN ở góc phải dưới.

job = {
  "kind": "tin",
  "tin": {"nguon": "VnExpress", "link": "https://...", "tieu_de": "...", "kenh": "NÓNG 60S",
          "mo_dau": "câu mở gây chú ý", "cau": ["câu 1", ...], "nhan_xet": "", "ket": "câu kết",
          "anh": ["từ khoá ảnh tiếng Anh cho từng cảnh", ...]},
  "voice": "vieneu_nam" | "vieneu_nu" | "vieneu" (+ vieneu_voice) | "namminh" | "hoaimy",
  "rate": 12, "nen_am": true
}
Từ/cụm đặt trong *dấu sao* được tô vàng. Số liệu tự tô vàng.
"""
import json, os, re, subprocess, sys, tempfile, time, traceback, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import engine as E  # noqa: E402

W, H, FPS = 1080, 1920, 30
FONT = os.path.join(HERE, 'assets', 'fonts', 'Montserrat.ttf')
YELLOW = (255, 212, 0)
RED = (226, 35, 43)
WHITE = (255, 255, 255)
TEXT_X0, TEXT_MAXW = 50, 860    # chừa bên phải cho nút của TikTok
TEXT_MID = 1000            # giữa khối chữ (nửa dưới màn hình, trên phần TikTok che)
TEXT_MAXH = 470
TICK_Y = 1390             # dải chữ chạy: ngay trên phần chữ mô tả của TikTok
TOP = 150                  # đẩy phần đầu xuống dưới thanh menu của TikTok

_fc = {}


def F(size, weight='Black'):
    k = (int(size), weight)
    if k not in _fc:
        f = ImageFont.truetype(FONT, int(size))
        try:
            f.set_variation_by_name(weight)
        except Exception:
            pass
        _fc[k] = f
    return _fc[k]


# ------------------------------------------------------------------ chữ
NUM = re.compile(r'^[\d.,%+\-–/]*\d[\d.,%+\-–/]*(tr|triệu|tỷ|nghìn|k|đ|USD|km|m|mm|kg|ha)?[.,!?:;]*$', re.I)


UNIT = re.compile(r'^(triệu|tỷ|nghìn|ngàn|đồng|USD|km|mét|milimét|mm|kg|tấn|ha|người|hộ|xe|ca|lượng|chỉ|độ|%)[.,!?:;]*$', re.I)


def tokens(text):
    """'Giá vàng *tăng mạnh* 2 triệu' -> [(từ, tô_vàng)]"""
    out, hl = [], False
    for part in re.split(r'(\*)', text or ''):
        if part == '*':
            hl = not hl
            continue
        for w in part.split():
            if out and re.fullmatch(r'[.,!?:;…)"”]+', w):      # dấu câu dính vào từ trước
                out[-1] = (out[-1][0] + w, out[-1][1])
                continue
            if out and NUM.match(out[-1][0]) and UNIT.match(w):      # '2 triệu' không bị ngắt dòng
                out[-1] = (out[-1][0] + '\u00a0' + w, True)
                continue
            out.append((w, hl or bool(NUM.match(w))))
    return out


def plain(text):
    return re.sub(r'\s+', ' ', (text or '').replace('*', '')).strip()


def layout(toks, size, maxw):
    f = F(size)
    space = f.getlength(' ') + 8
    lines, cur, cw = [], [], 0
    for w, hl in toks:
        ww = f.getlength(w)
        if cur and cw + space + ww > maxw:
            lines.append(cur); cur, cw = [], 0
        cur.append((w, hl, ww)); cw += (space if len(cur) > 1 else 0) + ww
    if cur:
        lines.append(cur)
    lh = int(size * 1.34)
    return lines, lh, space


def fit_words(toks, maxw, maxh, big, small):
    for size in range(big, small - 1, -4):
        lines, lh, sp = layout(toks, size, maxw)
        if len(lines) * lh <= maxh:
            return size, lines, lh, sp
    lines, lh, sp = layout(toks, small, maxw)
    return small, lines, lh, sp


STYLE = {'kieu': 'vien'}    # kiểu chữ: vien (viền đen) | kinh (khung kính mờ) | the (thẻ trắng) | hop (hộp đen từng chữ)
KIEU_CHU = ('vien', 'kinh', 'the', 'hop')


def word_img(w, hl, size, space):
    """Ảnh một từ theo kiểu chữ đang chọn. Trả (ảnh, lề trái) để ghép các từ thành dòng."""
    f = F(size)
    b = f.getbbox(w)
    kieu = STYLE['kieu']
    hgt = int(size * 1.34)
    if kieu == 'hop':
        padx = int(space / 2) + 1
        im = Image.new('RGBA', (int(b[2] - b[0]) + padx * 2, hgt), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rectangle((0, 0, im.width - 1, hgt - 1), fill=YELLOW + (255,) if hl else (0, 0, 0, 205))
        d.text((padx - b[0], int(size * 0.16)), w, font=f, fill=(15, 15, 18) if hl else WHITE)
        return im, padx
    sw = max(4, int(size * 0.085)) if kieu == 'vien' else 0
    padx = sw + 8
    im = Image.new('RGBA', (int(b[2] - b[0]) + padx * 2, hgt + sw * 2), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x, y = padx - b[0], int(size * 0.16) + sw
    if kieu == 'vien':
        d.text((x, y + int(sw * 0.8)), w, font=f, fill=(0, 0, 0, 120), stroke_width=sw, stroke_fill=(0, 0, 0, 120))
        d.text((x, y), w, font=f, fill=YELLOW if hl else WHITE, stroke_width=sw, stroke_fill=(10, 10, 12))
    elif kieu == 'kinh':
        d.text((x + 2, y + 3), w, font=f, fill=(0, 0, 0, 110))
        d.text((x, y), w, font=f, fill=YELLOW if hl else WHITE)
    else:  # the
        d.text((x, y), w, font=f, fill=RED if hl else (22, 22, 28))
    return im, padx


def make_panel(words, kieu, padx=36, pady=26):
    """Khung nền chung cho cả khối chữ (kiểu kính mờ / thẻ trắng). Trả dict hoặc None."""
    if kieu not in ('kinh', 'the') or not words:
        return None
    x0 = min(w['x'] for w in words) - padx
    y0 = min(w['y'] for w in words) - pady
    x1 = max(w['x'] + w['img'].width for w in words) + padx
    y1 = max(w['y'] + w['img'].height for w in words) + pady
    box = (int(x0), int(y0), int(x1), int(y1))
    mask = Image.new('L', (box[2] - box[0], box[3] - box[1]), 0)
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, mask.width - 1, mask.height - 1), radius=28, fill=255)
    if kieu == 'the':
        im = Image.new('RGBA', mask.size, (255, 255, 255, 240))
        bar = ImageDraw.Draw(im)
        bar.rectangle((0, 0, 12, im.height), fill=RED + (255,))
        im.putalpha(Image.composite(im.getchannel('A'), Image.new('L', mask.size, 0), mask))
        return {'box': box, 'img': im}
    return {'box': box, 'mask': mask}


def draw_panel(base, pn):
    if not pn:
        return
    x0, y0, x1, y1 = pn['box']
    x0c, y0c = max(0, x0), max(0, y0)
    if 'img' in pn:
        base.alpha_composite(pn['img'], (x0, y0))
        return
    reg = base.crop((x0c, y0c, x1, y1)).filter(ImageFilter.GaussianBlur(16))
    dark = Image.new('RGBA', reg.size, (8, 10, 22, 150))
    reg.alpha_composite(dark)
    m = pn['mask'].crop((x0c - x0, y0c - y0, x0c - x0 + reg.width, y0c - y0 + reg.height))
    base.paste(reg, (x0c, y0c), m)
    ImageDraw.Draw(base).rounded_rectangle((x0, y0, x1 - 1, y1 - 1), radius=28, outline=(255, 255, 255, 70), width=2)


def pill(text, size, fg, bg, padx=26, pady=12, weight='ExtraBold', radius=None):
    f = F(size, weight)
    b = f.getbbox(text)
    w, h = int(b[2] - b[0]) + padx * 2, int(size * 1.15) + pady * 2
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=radius if radius is not None else h // 2, fill=bg)
    d.text((padx - b[0], pady + int(size * 0.07)), text, font=f, fill=fg)
    return im


# ------------------------------------------------------------------ nền & khung cố định
def make_bg():
    """Nền dự phòng khi không có ảnh: đỏ thẫm - đen, vệt sáng chéo trôi chậm."""
    P = 240
    xx, yy = np.meshgrid(np.arange(W + P, dtype=np.float32), np.arange(H, dtype=np.float32))
    t = yy / H
    g = np.stack([70 * (1 - t) + 12 * t, 8 * (1 - t) + 8 * t, 14 * (1 - t) + 20 * t], -1)
    band = ((xx + yy) % P) / P
    g += (np.exp(-((band - 0.5) ** 2) / 0.01) * 14)[..., None]
    d = np.sqrt((xx - (W + P) * 0.5) ** 2 + (yy - H * 0.45) ** 2)
    g[..., 0] += np.clip(110 * (1 - d / 900), 0, None)
    g[..., 1] += np.clip(25 * (1 - d / 900), 0, None)
    return np.clip(g, 0, 255).astype(np.uint8), P


def overlay_layer(tin, date_txt, stock):
    """Lớp phủ cố định: dải tối trên/dưới, nhãn, tên kênh, ngày."""
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    a = np.zeros((H, W, 4), np.uint8)
    yy = np.arange(H, dtype=np.float32)
    top = np.clip(1 - yy / (520 + TOP), 0, 1) ** 1.3 * 200
    bot = np.clip((yy - 1350) / 570, 0, 1) ** 1.5 * 190
    a[..., 3] = np.maximum(top, bot).astype(np.uint8)[:, None]
    im = Image.fromarray(a, 'RGBA')
    d = ImageDraw.Draw(im)
    kenh = (tin.get('kenh') or 'ĐIỂM TIN').upper()[:28]
    fk = F(54, 'Black')
    d.text((60, 218 + TOP), kenh, font=fk, fill=YELLOW, stroke_width=2, stroke_fill=(0, 0, 0))
    fd = F(34, 'Bold')
    d.text((W - 60 - fd.getlength(date_txt), 132 + TOP), date_txt, font=fd, fill=WHITE, stroke_width=2, stroke_fill=(0, 0, 0))
    if stock:
        fm = F(26, 'SemiBold')
        lab = stock
        d.text((W - 60 - fm.getlength(lab), 182 + TOP), lab, font=fm, fill=(235, 235, 240), stroke_width=2, stroke_fill=(0, 0, 0))
    return im


def ticker_bar(texts, w, h, label='ĐIỂM TIN'):
    """Dải chữ chạy kiểu truyền hình: ô đỏ cố định bên trái + chữ vàng chạy trên nền đen."""
    f = F(int(h * .56), 'ExtraBold')
    text = '   •   '.join(plain(x).upper() for x in texts if plain(x)) + '   •   '
    tw = max(1, int(f.getlength(text)))
    strip = Image.new('RGBA', (tw * 2 + w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(strip)
    x = 0
    while x < strip.width:
        d.text((x, int(h * .17)), text, font=f, fill=YELLOW)
        x += tw
    fl = F(int(h * .5), 'Black')
    lw = int(fl.getlength(label)) + 44
    lab = Image.new('RGBA', (lw + 22, h), (0, 0, 0, 0))
    dl = ImageDraw.Draw(lab)
    dl.polygon([(0, 0), (lw + 22, 0), (lw, h), (0, h)], fill=RED + (255,))
    dl.text((20, int(h * .2)), label, font=fl, fill=WHITE)
    return {'strip': strip, 'tw': tw, 'label': lab, 'h': h, 'w': w}


def draw_ticker(base, tk, t, y, speed=140):
    """Thanh mở dần từ giữa ra hai bên trong 0,6 giây đầu, rồi chữ chạy."""
    w, h = tk['w'], tk['h']
    k = min(1.0, max(0.0, t / 0.6))
    k = k * k * (3 - 2 * k)
    bw = int(w * k)
    if bw < 4:
        return
    x0 = (w - bw) // 2
    d = ImageDraw.Draw(base)
    d.rectangle((x0, y, x0 + bw, y + h), fill=(0, 0, 0, 225))
    d.rectangle((x0, y - 4, x0 + bw, y), fill=YELLOW + (255,))
    if k < 1:
        return
    lw = tk['label'].width
    tx = int(max(0, t - 0.6) * speed) % tk['tw']
    base.alpha_composite(tk['strip'].crop((tx, 0, tx + w - lw + 22, h)), (lw - 22, y))
    base.alpha_composite(tk['label'], (0, y))


def source_badge(nguon):
    """Nguồn luôn hiện ở góc phải dưới."""
    nguon = plain(nguon)[:40] or 'Đang cập nhật'
    return pill('Nguồn: ' + nguon, 40, WHITE, (0, 0, 0, 215), padx=26, pady=14, weight='Bold', radius=16)


# ------------------------------------------------------------------ ảnh minh họa Pixabay / Pexels (miễn phí bản quyền)
PW, PH = 1188, 2112        # ảnh to hơn khung 10% để zoom chậm


STOCK = {'name': ''}     # tên kho ảnh đã dùng (ghi trên video theo yêu cầu của kho ảnh)


def _get_json(url, headers=None):
    import urllib.request
    req = urllib.request.Request(url, headers=dict({'User-Agent': 'hdvideos'}, **(headers or {})))
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode('utf-8'))


def _search(q):
    """Trả list (id, url_ảnh) từ Pixabay (ưu tiên) hoặc Pexels."""
    import urllib.parse
    pb, px = (os.environ.get('PIXABAY_KEY') or '').strip(), (os.environ.get('PEXELS_KEY') or '').strip()
    if pb:
        d = _get_json('https://pixabay.com/api/?' + urllib.parse.urlencode(
            {'key': pb, 'q': q[:100], 'image_type': 'photo', 'orientation': 'vertical', 'per_page': 12, 'safesearch': 'true'}))
        hits = [('pb%s' % h['id'], h.get('largeImageURL')) for h in d.get('hits') or [] if h.get('largeImageURL')]
        if not hits:     # ảnh dọc ít thì lấy cả ảnh ngang (sẽ được cắt giữa)
            d = _get_json('https://pixabay.com/api/?' + urllib.parse.urlencode(
                {'key': pb, 'q': q[:100], 'image_type': 'photo', 'per_page': 12, 'safesearch': 'true'}))
            hits = [('pb%s' % h['id'], h.get('largeImageURL')) for h in d.get('hits') or [] if h.get('largeImageURL')]
        if hits:
            STOCK['name'] = 'Pixabay'
            return hits
    if px:
        d = _get_json('https://api.pexels.com/v1/search?' + urllib.parse.urlencode({'query': q, 'orientation': 'portrait', 'per_page': 10}),
                      {'Authorization': px})
        hits = [('px%s' % h['id'], h['src'].get('original', '').split('?')[0] + '?auto=compress&cs=tinysrgb&fit=crop&w=%d&h=%d' % (PW, PH))
                for h in d.get('photos') or []]
        if hits:
            STOCK['name'] = STOCK['name'] or 'Pexels'
        return hits
    return []


def user_photos(urls, tmp, log):
    """Tải ảnh người dùng đưa (link hoặc ảnh đã tải lên). Bỏ qua ảnh lỗi."""
    import urllib.request, urllib.parse
    out = []
    for i, u in enumerate(urls[:14]):
        u = str(u or '').strip()
        if not re.match(r'^https?://', u, re.I):
            continue
        try:
            pu = urllib.parse.urlsplit(u)
            req = urllib.request.Request(u, headers={'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/124 Safari/537.36',
                                                     'Referer': '%s://%s/' % (pu.scheme, pu.netloc), 'Accept': 'image/*,*/*'})
            path = os.path.join(tmp, 'u%d.img' % i)
            with urllib.request.urlopen(req, timeout=40) as r, open(path, 'wb') as fh:
                fh.write(r.read(25_000_000))
            Image.open(path).convert('RGB').save(path + '.jpg', quality=92)    # kiểm tra đúng là ảnh (cả webp)
            out.append(path + '.jpg')
        except Exception as e:
            log('Không tải được ảnh %d (%s): %s' % (i + 1, u[:80], e))
    return out


def stock_photos(queries, tmp, log):
    """queries: từ khoá tiếng Anh cho từng cảnh. Trả list đường dẫn ảnh (None nếu không có)."""
    import urllib.request
    if not (os.environ.get('PIXABAY_KEY') or os.environ.get('PEXELS_KEY')):
        log('Chưa có mã PIXABAY_KEY: video dùng nền tối, không có ảnh.')
        return [None] * len(queries)
    used, cache, out = set(), {}, []
    for i, q in enumerate(queries):
        q = (q or '').strip()
        path = None
        if q:
            try:
                if q not in cache:
                    cache[q] = _search(q)
                    if not cache[q] and len(q.split()) > 2:          # từ khoá dài quá thì rút ngắn
                        cache[q] = _search(' '.join(q.split()[:2]))
                ph = next((x for x in cache[q] if x[0] not in used), None)
                if ph:
                    used.add(ph[0])
                    path = os.path.join(tmp, 'p%d.jpg' % i)
                    with urllib.request.urlopen(urllib.request.Request(ph[1], headers={'User-Agent': 'hdvideos'}), timeout=40) as r, open(path, 'wb') as fh:
                        fh.write(r.read())
            except Exception as e:
                log('Không lấy được ảnh "%s": %s' % (q, e))
                path = None
        out.append(path)
    # cảnh không có ảnh thì mượn ảnh cảnh gần nhất
    for i in range(len(out)):
        if out[i] is None:
            near = [out[j] for j in sorted(range(len(out)), key=lambda j: abs(j - i)) if out[j]]
            out[i] = near[0] if near else None
    return out


def prep_photo(path):
    """Cắt vừa khung (to hơn 10% để zoom), tăng tương phản nhẹ. Trả ảnh PIL RGB (PW x PH)."""
    im = Image.open(path).convert('RGB')
    sc = max(PW / im.width, PH / im.height)
    im = im.resize((max(PW, int(im.width * sc + 0.5)), max(PH, int(im.height * sc + 0.5))), Image.LANCZOS)
    x, y = (im.width - PW) // 2, (im.height - PH) // 2
    im = im.crop((x, y, x + PW, y + PH))
    a = np.asarray(im, dtype=np.float32)
    a = (a - 128) * 1.08 + 128 - 6                     # đậm màu, hơi tối để chữ nổi
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), 'RGB')


def photo_frame(ph, k, flip):
    """Zoom chậm (Ken Burns): k 0→1 trong suốt cảnh."""
    z = 1.0 + 0.09 * (k if not flip else 1 - k)
    cw, ch = PW / z, PH / z
    cx = PW / 2 + (k - 0.5) * (PW - cw) * (0.8 if flip else -0.8)
    cy = PH / 2
    box = (cx - cw / 2, cy - ch / 2, cx + cw / 2, cy + ch / 2)
    return ph.resize((W, H), Image.BILINEAR, box=box)


# ------------------------------------------------------------------ cảnh
class Scene:
    def __init__(self, kind, text, dur, voice_dur):
        self.kind, self.text, self.dur, self.vdur = kind, text, dur, voice_dur
        self.photo = None
        toks = tokens(text)
        big, small = (90, 62) if kind == 'hook' else (74, 52)
        size, lines, lh, sp = fit_words(toks, TEXT_MAXW, TEXT_MAXH, big, small)
        total_h = len(lines) * lh
        y0 = TEXT_MID - total_h // 2
        self.words = []
        chars = sum(len(w) + 1 for w, _ in toks) or 1
        acc = 0
        for li, ln in enumerate(lines):
            lw = sum(x[2] for x in ln) + sp * (len(ln) - 1)
            x = TEXT_X0 + (TEXT_MAXW - lw) / 2                      # canh giữa
            for w, hl, ww in ln:
                img, pad = word_img(w, hl, size, sp)
                frac = acc / chars
                acc += len(w) + 1
                self.words.append({'img': img, 'x': int(x - pad), 'y': int(y0 + li * lh), 'frac': frac, 'hl': hl})
                x += ww + sp
        self.label = None
        lab_y = y0 - 96
        if kind == 'hook':
            self.label = pill('NÓNG', 46, WHITE, RED + (255,), padx=34, weight='Black', radius=10)
        elif kind == 'nhanxet':
            self.label = pill('GÓC NHÌN', 40, (15, 15, 18), YELLOW + (255,), weight='Black', radius=10)
        elif kind == 'ket':
            self.label = pill('THEO DÕI KÊNH', 40, WHITE, RED + (255,), weight='Black', radius=10)
        self.lab_xy = (int(TEXT_X0 + (TEXT_MAXW - self.label.width) / 2), int(lab_y)) if self.label is not None else None
        self.panel = make_panel(self.words, STYLE['kieu'])


def draw_scene(base, sc, t, full=False):
    """t: giây tính từ đầu cảnh."""
    draw_panel(base, sc.panel)
    if sc.label is not None:
        k = 1.0 if full else min(1.0, t / 0.15)
        if k < 1:
            s = 1.6 - 0.6 * k
            im = sc.label.resize((int(sc.label.width * s), int(sc.label.height * s)), Image.BILINEAR)
            base.alpha_composite(im, (sc.lab_xy[0] - (im.width - sc.label.width) // 2, sc.lab_xy[1] - (im.height - sc.label.height) // 2))
        else:
            base.alpha_composite(sc.label, sc.lab_xy)
    span = max(0.4, sc.vdur * 0.92) if sc.vdur else max(0.6, sc.dur * 0.6)
    lead = 0.05
    shake = sc.kind == 'hook' and t < 0.5 and not full
    for wd in sc.words:
        ta = lead + wd['frac'] * span
        if not full and t < ta:
            break
        k = 1.0 if full else min(1.0, (t - ta) / 0.1)
        dx = dy = 0
        if shake:
            dx = int(np.sin(t * 95 + wd['x']) * 6)
            dy = int(np.cos(t * 75 + wd['y']) * 5)
        if k < 1:                                   # từ mới bật to rồi thu lại
            s = 1 + (0.35 if wd['hl'] else 0.18) * (1 - k)
            im = wd['img'].resize((int(wd['img'].width * s), int(wd['img'].height * s)), Image.BILINEAR)
            base.alpha_composite(im, (max(0, wd['x'] - (im.width - wd['img'].width) // 2 + dx),
                                      max(0, wd['y'] - (im.height - wd['img'].height) // 2 + dy)))
        else:
            base.alpha_composite(wd['img'], (max(0, wd['x'] + dx), max(0, wd['y'] + dy)))


# ------------------------------------------------------------------ âm thanh (tự tổng hợp, không vướng bản quyền)
SR = 44100
BPM = 136


def read_wav(p):
    with wave.open(p) as w:
        n, ch = w.getnframes(), w.getnchannels()
        a = np.frombuffer(w.readframes(n), dtype=np.int16).astype(np.float32)
    a = a.reshape(-1, ch)
    return a.mean(axis=1) if ch > 1 else a[:, 0]


def _env(n, attack, decay):
    t = np.arange(n) / SR
    return np.minimum(1, t / max(attack, 1e-4)) * np.exp(-t / decay)


def bed(n, seed=3):
    """Nhạc nền kiểu bản tin / podcast thời sự (tự sáng tác bằng code, không vướng bản quyền):
    136 BPM, giọng Si thứ: bass trầm ngân dài (Bm - G - A - F#), hi-hat móc đều, kick thưa,
    tiếng 'pluck' rải hợp âm dồn dập ở quãng cao tạo cảm giác căng, khẩn trương."""
    rng = np.random.default_rng(seed)
    out = np.zeros(n + 2 * SR, np.float32)
    beat = 60.0 / BPM
    nb = int(n / SR / beat) + 2
    kl = int(SR * 0.3); tk = np.arange(kl) / SR
    kick = np.sin(2 * np.pi * (45 * tk + 80 * (1 - np.exp(-tk * 28)) / 28)) * np.exp(-tk * 9)
    hl = int(SR * 0.045)
    hat = rng.standard_normal(hl).astype(np.float32)
    hat = (hat - np.convolve(hat, np.ones(5) / 5, 'same')) * _env(hl, 0.001, 0.010)
    roots = [61.74, 49.0, 55.0, 46.25]                                   # B1 G1 A1 F#1
    chords = [(246.9, 293.7, 370.0), (196.0, 246.9, 293.7), (220.0, 277.2, 329.6), (185.0, 233.1, 277.2)]
    bar_len = int(beat * 4 * SR)
    for b in range(nb):
        s = int(b * beat * SR)
        if s >= n:
            break
        bar = (b // 8) % 4                                                # mỗi hợp âm 2 ô nhịp
        if b % 4 in (0, 2):
            out[s:s + kl] += kick[:len(out[s:s + kl])] * (6500 if b % 4 == 0 else 4200)
        for q in (0, 0.5):
            s2 = int((b + q) * beat * SR)
            out[s2:s2 + hl] += hat[:len(out[s2:s2 + hl])] * (2400 if q else 1300)
        if b % 2 == 1:                                                    # tiếng vỗ nhẹ phách 2, 4
            cl = int(SR * 0.12)
            clap = rng.standard_normal(cl).astype(np.float32)
            clap = np.convolve(clap, np.ones(3) / 3, 'same') * _env(cl, 0.002, 0.035)
            out[s:s + cl] += clap[:len(out[s:s + cl])] * 2600
        # pluck rải hợp âm 16 nốt / ô nhịp
        ch = chords[bar]
        seq = [ch[0] * 2, ch[1] * 2, ch[2] * 2, ch[1] * 2]
        for k16 in range(4):
            s4 = int((b + k16 / 4) * beat * SR)
            ln = int(beat / 4 * SR * 1.6)
            tt = np.arange(ln) / SR
            f0 = seq[k16]
            pl = (np.sin(2 * np.pi * f0 * tt) + 0.4 * np.sin(2 * np.pi * f0 * 2 * tt) + 0.15 * np.sign(np.sin(2 * np.pi * f0 * tt))) * _env(ln, 0.002, 0.07)
            out[s4:s4 + ln] += pl[:len(out[s4:s4 + ln])].astype(np.float32) * (900 if k16 == 0 else 600)
        if b % 8 == 0:                                                    # bass ngân + pad tối
            ln = bar_len * 2
            tt = np.arange(ln) / SR
            r = roots[bar]
            bass = (np.sin(2 * np.pi * r * tt) + 0.5 * np.sin(2 * np.pi * r * 2 * tt) + 0.25 * np.sin(2 * np.pi * r * 3 * tt))
            bass *= (0.75 + 0.25 * np.sin(2 * np.pi * (BPM / 60) * tt - np.pi / 2)) * np.minimum(1, tt / 0.05) * np.minimum(1, tt[::-1] / 0.1)
            pad = sum(np.sin(2 * np.pi * f * tt) + 0.25 * np.sin(2 * np.pi * f * 1.003 * tt) for f in chords[bar])
            pad *= np.minimum(1, tt / 0.6) * np.minimum(1, tt[::-1] / 0.4)
            seg = (bass * 3800 + pad * 260).astype(np.float32)
            out[s:s + ln] += seg[:len(out[s:s + ln])]
    return out[:n]


def sting():
    """Tiếng mở đầu 'TIN NÓNG': vút lên + nện mạnh."""
    ln = int(SR * 1.1)
    t = np.arange(ln) / SR
    rise_n = int(SR * 0.35)
    rng = np.random.default_rng(1)
    noise = rng.standard_normal(rise_n).astype(np.float32)
    rise = np.convolve(noise, np.ones(6) / 6, 'same') * np.linspace(0, 1, rise_n) ** 2 * 7000
    out = np.zeros(ln, np.float32)
    out[:rise_n] += rise
    s = rise_n
    tb = t[:ln - s]
    boom = (np.sin(2 * np.pi * (60 * tb + 120 * (1 - np.exp(-tb * 18)) / 18)) * np.exp(-tb * 4.5) * 14000
            + rng.standard_normal(ln - s) * np.exp(-tb * 25) * 5000)
    brass = sum(np.sign(np.sin(2 * np.pi * f * tb)) for f in (110, 164.8, 220)) * np.exp(-tb * 3.2) * 1400
    out[s:] += (boom + brass).astype(np.float32)
    return out, rise_n / SR


def whoosh(seed=0):
    rng = np.random.default_rng(seed)
    n = int(SR * 0.3)
    x = rng.standard_normal(n).astype(np.float32)
    x = np.convolve(x, np.ones(14) / 14, mode='same')
    env = np.sin(np.linspace(0, np.pi, n)) ** 2
    return x * env * 10000


def hit(seed=0):
    """Tiếng 'bụp' nhỏ khi từ khoá tô vàng bật lên."""
    ln = int(SR * 0.12); t = np.arange(ln) / SR
    return (np.sin(2 * np.pi * (180 * t + 300 * (1 - np.exp(-t * 60)) / 60)) * np.exp(-t * 30) * 4200).astype(np.float32)


def tts_all(texts, job, tmp, log):
    """Trả (danh sách wav, tên giọng). VieNeu trước, lỗi thì dùng Microsoft."""
    voice = job.get('voice') or 'vieneu_nam'
    rate = int(job.get('rate') or 0)
    say = [E.clean_say(plain(t)) for t in texts]
    if voice == '_test':                       # chạy thử không cần mạng: im lặng dài theo số chữ
        outs = []
        for i, s in enumerate(say):
            o = os.path.join(tmp, 'v%d.wav' % i)
            E.run_ff(['-f', 'lavfi', '-i', 'anullsrc=r=44100:cl=stereo', '-t', '%.2f' % (len(s.split()) * 0.27), '-sample_fmt', 's16', o])
            outs.append(o)
        return outs, 'thử', ''
    if voice.startswith('vieneu'):
        try:
            raws = [os.path.join(tmp, 'r%d.wav' % i) for i in range(len(say))]
            vv = job.get('vieneu_voice') or ('auto:nu' if voice == 'vieneu_nu' else 'auto:nam')
            E.vieneu_run({'texts': say, 'outs': raws, 'voice': vv},
                         lambda m, f: log(m))
            outs = []
            for i, r in enumerate(raws):
                o = os.path.join(tmp, 'v%d.wav' % i)
                E.to_wav(r, o, 1 + rate / 100.0)
                outs.append(o)
            return outs, 'VieNeu: ' + (E.LAST_VIENEU.get('picked') or vv), ''
        except Exception as e:
            fb = 'VieNeu lỗi, đã dùng giọng Microsoft: %s' % str(e)[-200:]
            log(fb)
            voice = 'hoaimy' if voice == 'vieneu_nu' else 'namminh'
            return tts_edge_all(say, voice, rate, tmp) + (fb,)
    return tts_edge_all(say, voice if voice in E.VOICES else 'namminh', rate, tmp) + ('',)


def tts_edge_all(say, voice, rate, tmp):
    outs = []
    for i, s in enumerate(say):
        mp3 = os.path.join(tmp, 'e%d.mp3' % i)
        E.tts_edge(s, E.VOICES[voice], rate, mp3)
        o = os.path.join(tmp, 'v%d.wav' % i)
        E.to_wav(mp3, o)
        outs.append(o)
        time.sleep(0.5)
    return outs, {'namminh': 'Microsoft Nam Minh', 'hoaimy': 'Microsoft Hoài My'}[voice]


# ------------------------------------------------------------------ bài đăng
def make_posts(tin, hook, body, cta):
    nguon, link = plain(tin.get('nguon')), (tin.get('link') or '').strip()
    src = 'Nguồn: %s%s' % (nguon or 'đang cập nhật', (' – ' + link) if link else '')
    tags = ' '.join(t if t.startswith('#') else '#' + t for t in (tin.get('hashtag') or [])[:6]) or '#tintuc #tinnong'
    pts = '\n'.join('• ' + plain(c) for c in body if plain(c))
    title = plain(tin.get('tieu_de') or hook)
    if len(title) > 90:
        title = title[:87].rsplit(' ', 1)[0] + '…'
    fb = '🔥 %s\n\n%s\n\n%s\n📰 %s\n\n%s' % (plain(hook), pts, ('👉 ' + plain(cta)) if cta else '', src, tags)
    tt = '%s 👇\n📰 %s\n%s #xuhuong' % (plain(hook), src, tags)
    yt = '%s\n\n%s\n\n📰 %s\n\n%s #shorts' % (plain(hook), pts, src, tags)
    return {'facebook': fb.replace('\n\n\n', '\n\n'), 'tiktok': tt, 'youtube_title': title + ' #shorts', 'youtube': yt}


# ------------------------------------------------------------------ dựng

# ------------------------------------------------------------------ dựng
INTRO = 0.55          # giây mở đầu 'TIN NÓNG' trước khi đọc


def build(job, out_dir, log=print):
    tin = job.get('tin') or {}
    STYLE['kieu'] = job.get('kieu_chu') if job.get('kieu_chu') in KIEU_CHU else 'vien'
    hook = (tin.get('mo_dau') or '').strip()
    body = [c.strip() for c in (tin.get('cau') or []) if c and c.strip()]
    nx = (tin.get('nhan_xet') or '').strip()
    cta = (tin.get('ket') or '').strip()
    if not hook and body:
        hook = body.pop(0)
    if not hook:
        raise E.VideoError('Chưa có nội dung tin.')
    if not plain(tin.get('nguon')):
        raise E.VideoError('Thiếu nguồn tin. Video điểm tin luôn phải ghi nguồn.')
    items = [('hook', hook)] + [('cau', c) for c in body] + ([('nhanxet', nx)] if nx else []) + ([('ket', cta)] if cta else [])
    tmp = tempfile.mkdtemp(prefix='tin_')
    log('Đang tạo giọng đọc %d câu...' % len(items))
    wavs, voice_name, fallback = tts_all([t for _, t in items], job, tmp, log)

    # ---- tiếng: giọng nối liền, nghỉ rất ngắn cho nhịp nhanh
    pad = {'hook': 0.22, 'cau': 0.12, 'nhanxet': 0.3, 'ket': 0.5}
    tracks, scenes = [], []
    for (kind, text), wv in zip(items, wavs):
        a = read_wav(wv)
        nz = np.nonzero(np.abs(a) > 300)[0]           # cắt bớt khoảng lặng đầu/cuối của giọng
        if len(nz):
            a = a[max(0, nz[0] - int(0.03 * SR)):nz[-1] + int(0.06 * SR)]
        vd = len(a) / SR
        dur = vd + pad[kind] + (INTRO if kind == 'hook' else 0)
        if kind == 'ket':
            dur = max(dur, 2.0)
        sc = Scene(kind, text, dur, vd)
        sc.vstart = INTRO if kind == 'hook' else 0.0
        scenes.append(sc)
        seg = np.zeros(int(round(dur * SR)), np.float32)
        s0 = int(sc.vstart * SR)
        seg[s0:s0 + len(a)] = a[:len(seg) - s0]
        tracks.append(seg)
    voice = np.concatenate(tracks)
    total = len(voice) / SR
    mix = voice * 1.15
    if job.get('nen_am', True) is not False:
        m = bed(len(mix))
        # hạ nhạc khi có giọng (ducking) để lời đọc rõ
        env = np.convolve(np.abs(voice), np.ones(2048) / 2048, 'same')
        duck = 1 - 0.45 * np.clip(env / 1500, 0, 1)
        mix += m * duck * 0.62
    st, st_hit = sting()
    mix[:len(st)] += st[:len(mix)] * 0.9
    off = 0
    for i, sc in enumerate(scenes):
        if i:
            w = whoosh(i)
            s = max(0, off - int(0.1 * SR)); e = min(len(mix), s + len(w))
            mix[s:e] += w[:e - s] * 0.55
        span = max(0.4, sc.vdur * 0.92)
        for wd in sc.words:                       # tiếng 'bụp' khi từ khoá vàng bật lên
            if wd['hl'] and (wd['frac'] == 0 or not sc.words[max(0, sc.words.index(wd) - 1)]['hl']):
                s = off + int((sc.vstart + 0.05 + wd['frac'] * span) * SR)
                h_ = hit(); e = min(len(mix), s + len(h_))
                if s < e:
                    mix[s:e] += h_[:e - s] * 0.5
        off += int(round(sc.dur * SR))
    peak = float(np.abs(mix).max()) or 1.0
    mix *= min(1.0, 31000 / peak)
    audio = os.path.join(tmp, 'mix.wav')
    with wave.open(audio, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(mix.astype(np.int16).tobytes())

    # ---- ảnh minh họa: ưu tiên ảnh người dùng thêm (link / tải lên), không có thì tìm Pixabay
    user_imgs = user_photos(tin.get('hinh') or [], tmp, log)
    qs = [] if user_imgs else [str(x or '').strip() for x in (tin.get('anh') or [])]
    if not any(qs):
        qs = []
    if qs:
        qs = [qs[min(k, len(qs) - 1)] for k in range(len(scenes))]
        log('Đang tìm ảnh minh họa...')
    if user_imgs:          # ảnh 1 cho câu mở đầu, các ảnh còn lại chia đều cho các câu sau
        m, nsc = len(user_imgs), len(scenes)
        photos = [user_imgs[0]] + [user_imgs[min(m - 1, 1 + (k * (m - 1)) // max(1, nsc - 1))] if m > 1 else user_imgs[0] for k in range(nsc - 1)]
    else:
        photos = stock_photos(qs, tmp, log) if qs else [None] * len(scenes)
    pcache = {}
    for sc, ph in zip(scenes, photos):
        if ph:
            try:
                if ph not in pcache:
                    pcache[ph] = prep_photo(ph)
                sc.photo = pcache[ph]
            except Exception as e:
                log('Ảnh lỗi: %s' % e)
    has_photo = any(sc.photo is not None for sc in scenes)

    # ---- hình
    log('Đang dựng hình (%.0f giây)...' % total)
    bgarr, P = make_bg()
    date_txt = time.strftime('%d/%m/%Y', time.gmtime(time.time() + 7 * 3600))
    over = overlay_layer(tin, date_txt, ('Ảnh minh họa' + ((': ' + STOCK['name']) if STOCK['name'] and not user_imgs else '')) if has_photo else '')
    badge = source_badge(tin.get('nguon'))
    bx, by = W - 40 - badge.width, TICK_Y - 18 - badge.height     # nguồn: góc phải dưới, ngay trên dải chữ chạy
    tag_on = pill('TIN NÓNG', 40, WHITE, RED + (255,), padx=62, weight='Black')
    big_tag = pill('TIN NÓNG', 120, WHITE, RED + (255,), padx=60, pady=26, weight='Black', radius=24)
    tk = ticker_bar([tin.get('tieu_de') or hook], W, 64)
    starts, acc = [], 0.0
    for sc in scenes:
        starts.append(acc); acc += sc.dur
    nseg = len(scenes)

    def frame(t, full_idx=None):
        if full_idx is not None:
            i = full_idx
        else:
            i = max(k for k in range(nseg) if starts[k] <= t + 1e-6)
        sc = scenes[i]
        st = t - starts[i]
        if sc.photo is not None:
            k = 0.5 if full_idx is not None else min(1.0, st / sc.dur)
            base = photo_frame(sc.photo, k, i % 2 == 1).convert('RGBA')
        else:
            o = int(t * 60) % P
            base = Image.fromarray(bgarr[:, o:o + W], 'RGB').convert('RGBA')
        base.alpha_composite(over)
        d = ImageDraw.Draw(base)
        # nhãn TIN NÓNG + chấm nhấp nháy
        base.alpha_composite(tag_on, (60, 118 + TOP))
        on = (int(t * 3) % 2 == 0)
        cy = 118 + TOP + tag_on.height // 2
        d.ellipse((60 + 26, cy - 11, 60 + 48, cy + 11), fill=WHITE if on else (255, 150, 150))
        # dải chữ chạy tiêu đề
        draw_ticker(base, tk, t, TICK_Y)
        # thanh tiến độ kiểu story
        gap, x0, x1 = 10, 60, W - 60
        sw = (x1 - x0 - gap * (nseg - 1)) / nseg
        for k in range(nseg):
            a = x0 + k * (sw + gap)
            d.rounded_rectangle((a, 56, a + sw, 64), radius=4, fill=(255, 255, 255, 80))
            fr = 1.0 if (k < i or (full_idx is not None and k == i)) else (0 if k > i else min(1.0, (t - starts[k]) / scenes[k].dur))
            if fr > 0:
                d.rounded_rectangle((a, 56, a + max(8, sw * fr), 64), radius=4, fill=WHITE)
        if full_idx is None and i == 0 and st < INTRO:
            # mở đầu: chớp trắng + chữ TIN NÓNG đóng dấu giữa màn hình
            k = st / INTRO
            if k < 0.25:
                fl = Image.new('RGBA', (W, H), (255, 255, 255, int(255 * (1 - k / 0.25))))
                base.alpha_composite(fl)
            s = 2.2 - 1.2 * min(1, k / 0.3)
            im = big_tag.resize((int(big_tag.width * s), int(big_tag.height * s)), Image.BILINEAR)
            base.alpha_composite(im, ((W - im.width) // 2, TEXT_MID - im.height // 2))
        else:
            draw_scene(base, sc, st - sc.vstart, full=full_idx is not None)
        # khung đỏ nháy ở câu mở đầu
        if sc.kind == 'hook' and full_idx is None and int(t * 4) % 2 == 0:
            d.rectangle((0, 0, W - 1, H - 1), outline=RED, width=14)
        # vệt đỏ quét khi chuyển cảnh
        if full_idx is None and i > 0 and st < 0.14:
            k = st / 0.14
            xa = int(-W * 0.3 + k * 1.6 * W)
            d.polygon([(xa, TEXT_MID - 330), (xa + W * 0.22, TEXT_MID - 330), (xa + W * 0.12, TEXT_MID + 330), (xa - W * 0.1, TEXT_MID + 330)], fill=RED + (235,))
        base.alpha_composite(badge, (bx, by))
        return base.convert('RGB')

    try:
        frame(0, full_idx=0).save(os.path.join(out_dir, 'bia.jpg'), quality=88)
    except Exception as e:
        print('Không tạo được ảnh bìa:', e)

    ff = E.ffmpeg_exe()
    silent = os.path.join(tmp, 'v.mp4')
    p = subprocess.Popen([ff, '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H),
                          '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '20',
                          '-pix_fmt', 'yuv420p', silent], stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    n = int(total * FPS)
    for f in range(n):
        p.stdin.write(frame(f / FPS).tobytes())
        if f % (FPS * 5) == 0:
            log('Đang dựng hình', f / n)
    p.stdin.close()
    if p.wait() != 0:
        raise E.VideoError('ffmpeg lỗi: ' + p.stderr.read().decode('utf-8', 'ignore')[-500:])
    out = os.path.join(out_dir, 'video.mp4')
    E.run_ff(['-i', silent, '-i', audio, '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-shortest', '-movflags', '+faststart', out])
    return {'voice': voice_name, 'fallback': fallback, 'seconds_video': round(total, 1),
            'posts': make_posts(tin, hook, body, cta)}


def main(job, out_dir, slug):
    os.makedirs(out_dir, exist_ok=True)
    tin = job.get('tin') or {}
    name = (job.get('name') or plain(tin.get('tieu_de')) or 'Điểm tin %s' % time.strftime('%d-%m %H:%M'))[:80]
    lines = [tin.get('mo_dau', '')] + list(tin.get('cau') or []) + [tin.get('nhan_xet', ''), tin.get('ket', '')]
    info = {'ok': False, 'kind': 'tin', 'name': name, 'file': slug(name) + '.mp4', 'created': int(time.time()),
            'by': job.get('by', ''), 'script': '\n'.join(plain(l) for l in lines if plain(l))[:3000],
            'nguon': plain(tin.get('nguon')), 'link': (tin.get('link') or '')[:400], 'fmt': 'doc', 'lv': job.get('lv', '')}
    t0 = time.time()
    try:
        r = build(job, out_dir, lambda m, f=None: print('>>', m, '' if f is None else '(%d%%)' % int(f * 100), flush=True))
        info.update(ok=True, voice=r['voice'], posts=r['posts'], seconds=int(time.time() - t0),
                    size=os.path.getsize(os.path.join(out_dir, 'video.mp4')))
        if r['fallback']:
            info['fallback'] = r['fallback']
        if STOCK['name']:
            info['credit'] = 'Ảnh minh họa: ' + STOCK['name']
    except E.VideoError as e:
        info['error'] = str(e)
    except Exception as e:
        info['error'] = 'Lỗi khi dựng video tin: %s' % e
        traceback.print_exc()
    if E.LAST_VIENEU.get('voices'):
        info['voices'] = E.LAST_VIENEU['voices']
    with open(os.path.join(out_dir, 'info.json'), 'w', encoding='utf-8') as fh:
        json.dump(info, fh, ensure_ascii=False)
    print(json.dumps({k: v for k, v in info.items() if k not in ('script', 'voices', 'posts')}, ensure_ascii=False))
