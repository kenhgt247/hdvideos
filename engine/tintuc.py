# -*- coding: utf-8 -*-
"""Video ĐIỂM TIN 15–60 giây (dọc 9:16): chữ to bật theo giọng đọc, luôn ghi NGUỒN ở góc phải dưới.

job = {
  "kind": "tin",
  "tin": {"nguon": "VnExpress", "link": "https://...", "tieu_de": "...", "kenh": "ĐIỂM TIN 24H",
          "mo_dau": "câu mở gây chú ý", "cau": ["câu 1", "câu 2", ...], "nhan_xet": "", "ket": "câu kết",
          "anh": ["từ khoá ảnh tiếng Anh cho từng cảnh", ...]},
  "voice": "vieneu_nam" | "vieneu_nu" | "vieneu" (+ vieneu_voice) | "namminh" | "hoaimy",
  "nen_am": true
}
Từ/cụm đặt trong *dấu sao* được tô vàng. Số liệu tự tô vàng.
"""
import json, os, re, subprocess, sys, tempfile, time, traceback, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import engine as E  # noqa: E402

W, H, FPS = 1080, 1920, 30
FONT = os.path.join(HERE, 'assets', 'fonts', 'Montserrat.ttf')
YELLOW = (255, 212, 0)
RED = (226, 35, 43)
WHITE = (255, 255, 255)
CARD_X0, CARD_X1, CARD_Y0, CARD_Y1 = 60, 1020, 540, 1400
TEXT_X0, TEXT_MAXW = 120, 850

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
NUM = re.compile(r'^[\d.,%+\-–/]*\d[\d.,%+\-–/]*(tr|triệu|tỷ|nghìn|k|đ|USD|km|m|kg|ha)?[.,!?:;]*$', re.I)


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
            out.append((w, hl or bool(NUM.match(w))))
    return out


def plain(text):
    return re.sub(r'\s+', ' ', (text or '').replace('*', '')).strip()


def layout(toks, size, maxw):
    f = F(size)
    space = f.getlength(' ')
    lines, cur, cw = [], [], 0
    for w, hl in toks:
        ww = f.getlength(w)
        if cur and cw + space + ww > maxw:
            lines.append(cur); cur, cw = [], 0
        cur.append((w, hl, ww)); cw += (space if len(cur) > 1 else 0) + ww
    if cur:
        lines.append(cur)
    lh = int(size * 1.22)
    return lines, lh, space


def fit_words(toks, maxw, maxh, big, small):
    for size in range(big, small - 1, -4):
        lines, lh, sp = layout(toks, size, maxw)
        if len(lines) * lh <= maxh and all(sum(x[2] for x in ln) + sp * (len(ln) - 1) <= maxw for ln in lines):
            return size, lines, lh, sp
    lines, lh, sp = layout(toks, small, maxw)
    return small, lines, lh, sp


def word_img(w, hl, size):
    f = F(size)
    b = f.getbbox(w, stroke_width=3)
    pad = 14 if hl else 6
    im = Image.new('RGBA', (int(b[2] - b[0]) + pad * 2, int(size * 1.3) + pad), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    x, y = pad - b[0], pad // 2 + int(size * 0.05)
    if hl:
        d.rounded_rectangle((0, int(size * 0.12), im.width - 1, int(size * 1.22)), radius=12, fill=YELLOW + (255,))
        d.text((x, y), w, font=f, fill=(18, 18, 22))
    else:
        d.text((x + 3, y + 4), w, font=f, fill=(0, 0, 0, 150))
        d.text((x, y), w, font=f, fill=WHITE)
    return im, pad


def pill(text, size, fg, bg, padx=26, pady=12, weight='ExtraBold', radius=None):
    f = F(size, weight)
    b = f.getbbox(text)
    w, h = int(b[2] - b[0]) + padx * 2, int(size * 1.15) + pady * 2
    im = Image.new('RGBA', (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=radius if radius is not None else h // 2, fill=bg)
    d.text((padx - b[0], pady + int(size * 0.07)), text, font=f, fill=fg)
    return im


def wrap(text, f, maxw, maxlines):
    words, lines, cur = text.split(), [], ''
    for w in words:
        t = (cur + ' ' + w).strip()
        if f.getlength(t) <= maxw or not cur:
            cur = t
        else:
            lines.append(cur); cur = w
    if cur:
        lines.append(cur)
    if len(lines) > maxlines:
        lines = lines[:maxlines]
        lines[-1] = lines[-1].rstrip('.,;:') + '…'
    return lines


# ------------------------------------------------------------------ nền & khung cố định
def make_bg():
    """Nền tối có vệt chéo trôi chậm (mảng rộng hơn để cắt trượt mỗi khung hình)."""
    P = 160
    y = np.linspace(0, 1, H, dtype=np.float32)[:, None]
    top, bot = np.array([14, 18, 38], np.float32), np.array([30, 10, 18], np.float32)
    g = top * (1 - y[..., None]) + bot * y[..., None]
    g = np.repeat(g, W + P, axis=1)
    xx, yy = np.meshgrid(np.arange(W + P), np.arange(H))
    stripe = ((xx + yy) % P) < P // 2
    g[stripe] += 6
    # quầng đỏ phía trên
    cy, cx = 120, (W + P) * 0.25
    d = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    g[..., 0] += np.clip(70 * (1 - d / 700), 0, None)
    return np.clip(g, 0, 255).astype(np.uint8), P


def static_layer(tin, date_txt, photo=False):
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    # tên kênh
    kenh = (tin.get('kenh') or 'ĐIỂM TIN').upper()[:28]
    fk = F(48, 'Black')
    d.text((60, 222), kenh, font=fk, fill=YELLOW)
    d.rectangle((60, 290, 60 + min(900, int(fk.getlength(kenh))), 296), fill=YELLOW)
    # ngày
    fd = F(34, 'Bold')
    d.text((W - 60 - fd.getlength(date_txt), 132), date_txt, font=fd, fill=(220, 224, 235))
    if photo:
        fm = F(26, 'SemiBold')
        lab = 'Ảnh minh họa' + ((': ' + STOCK['name']) if STOCK['name'] else '')
        d.text((W - 60 - fm.getlength(lab), 182), lab, font=fm, fill=(220, 224, 235))
    # tiêu đề bài
    tt = plain(tin.get('tieu_de') or '')
    if tt:
        ft = F(38, 'SemiBold')
        for i, ln in enumerate(wrap(tt, ft, W - 120, 2)):
            d.text((60, 330 + i * 50), ln, font=ft, fill=(205, 210, 225))
    # thẻ nội dung
    card = Image.new('RGBA', (CARD_X1 - CARD_X0, CARD_Y1 - CARD_Y0), (0, 0, 0, 0))
    cd = ImageDraw.Draw(card)
    cd.rounded_rectangle((0, 0, card.width - 1, card.height - 1), radius=34, fill=(8, 10, 20, 165) if photo else (255, 255, 255, 18), outline=(255, 255, 255, 40), width=2)
    cd.rounded_rectangle((0, 40, 12, card.height - 40), radius=6, fill=RED + (255,))
    im.alpha_composite(card, (CARD_X0, CARD_Y0))
    return im


def source_badge(nguon):
    """Nguồn luôn hiện ở góc phải dưới."""
    nguon = plain(nguon)[:40] or 'Đang cập nhật'
    return pill('Nguồn: ' + nguon, 40, WHITE, (0, 0, 0, 200), padx=26, pady=14, weight='Bold', radius=16)



# ------------------------------------------------------------------ ảnh minh họa Pixabay / Pexels (miễn phí bản quyền)
PW, PH = 1200, 2080        # ảnh to hơn khung một chút để trượt chậm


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
    """Cắt vừa khung, làm tối để chữ trắng nổi rõ. Trả mảng uint8 (PH, PW, 3)."""
    im = Image.open(path).convert('RGB')
    sc = max(PW / im.width, PH / im.height)
    im = im.resize((max(PW, int(im.width * sc + 0.5)), max(PH, int(im.height * sc + 0.5))), Image.LANCZOS)
    x, y = (im.width - PW) // 2, (im.height - PH) // 2
    a = np.asarray(im.crop((x, y, x + PW, y + PH)), dtype=np.float32)
    yy = np.linspace(0, 1, PH, dtype=np.float32)[:, None, None]
    shade = 0.55 - 0.25 * np.clip(1 - np.abs(yy - 0.5) * 2.2, 0, 1)      # giữa sáng hơn, trên/dưới tối hơn
    a = a * (1 - shade) + np.array([10, 12, 24], np.float32) * shade
    return np.clip(a * 0.78, 0, 255).astype(np.uint8)


# ------------------------------------------------------------------ cảnh
class Scene:
    def __init__(self, kind, text, dur, voice_dur):
        self.kind, self.text, self.dur, self.vdur = kind, text, dur, voice_dur
        toks = tokens(text)
        big, small = (108, 64) if kind == 'hook' else (88, 54)
        maxh = (CARD_Y1 - CARD_Y0) - 200 if kind in ('nhanxet', 'ket') else (CARD_Y1 - CARD_Y0) - 120
        size, lines, lh, sp = fit_words(toks, TEXT_MAXW, maxh, big, small)
        total_h = len(lines) * lh
        y0 = CARD_Y0 + ((CARD_Y1 - CARD_Y0) - total_h) // 2 + (45 if kind in ('nhanxet', 'ket') else 0)
        self.words = []
        chars = sum(len(w) + 1 for w, _ in toks) or 1
        acc = 0
        for li, ln in enumerate(lines):
            x = TEXT_X0
            for w, hl, ww in ln:
                img, pad = word_img(w, hl, size)
                frac = acc / chars
                acc += len(w) + 1
                self.words.append({'img': img, 'x': int(x - pad), 'y': int(y0 + li * lh - pad // 2), 'frac': frac, 'hl': hl})
                x += ww + sp
        self.label = None
        if kind == 'nhanxet':
            self.label = pill('GÓC NHÌN', 34, (18, 18, 22), YELLOW + (255,), weight='Black')
        elif kind == 'ket':
            self.label = pill('THEO DÕI KÊNH', 34, WHITE, RED + (255,), weight='Black')


def draw_scene(base, sc, t, full=False):
    """t: giây tính từ đầu cảnh."""
    if sc.label is not None:
        base.alpha_composite(sc.label, (TEXT_X0, CARD_Y0 + 60))
    span = max(0.4, sc.vdur * 0.92) if sc.vdur else max(0.6, sc.dur * 0.6)
    lead = 0.08
    shake = sc.kind == 'hook' and t < 0.45 and not full
    for wd in sc.words:
        ta = lead + wd['frac'] * span
        if not full and t < ta:
            break
        k = 1.0 if full else min(1.0, (t - ta) / 0.12)
        dy = int((1 - k) * 26)
        dx = 0
        if shake:
            dx = int(np.sin(t * 90 + wd['x']) * 5)
            dy += int(np.cos(t * 70 + wd['y']) * 4)
        if k < 1 and wd['hl']:                 # từ tô vàng bật to rồi thu lại
            s = 1 + 0.18 * (1 - k)
            im = wd['img'].resize((int(wd['img'].width * s), int(wd['img'].height * s)), Image.BILINEAR)
            base.alpha_composite(im, (max(0, wd['x'] - (im.width - wd['img'].width) // 2 + dx),
                                      max(0, wd['y'] - (im.height - wd['img'].height) // 2 + dy)))
        else:
            base.alpha_composite(wd['img'], (max(0, wd['x'] + dx), max(0, wd['y'] + dy)))


# ------------------------------------------------------------------ âm thanh
SR = 44100


def read_wav(p):
    with wave.open(p) as w:
        n, ch = w.getnframes(), w.getnchannels()
        a = np.frombuffer(w.readframes(n), dtype=np.int16).astype(np.float32)
    a = a.reshape(-1, ch)
    return a.mean(axis=1) if ch > 1 else a[:, 0]


def bed(n, seed=3):
    """Nhạc nền tin tức tự tổng hợp: tiếng tích tắc + nhịp trầm (miễn phí bản quyền)."""
    rng = np.random.default_rng(seed)
    out = np.zeros(n, np.float32)
    beat = int(SR * 0.5)
    click = (rng.standard_normal(int(SR * 0.012)).astype(np.float32) * np.exp(-np.linspace(0, 6, int(SR * 0.012))))
    tt = np.arange(int(SR * 0.35)) / SR
    thump = np.sin(2 * np.pi * 58 * tt) * np.exp(-tt * 9)
    for i, s in enumerate(range(0, n, beat)):
        e = min(n, s + len(click))
        out[s:e] += click[:e - s] * (900 if i % 2 == 0 else 600)
        if i % 2 == 0:
            e2 = min(n, s + len(thump))
            out[s:e2] += thump[:e2 - s].astype(np.float32) * 2600
    # nốt pad trầm rất nhỏ
    t = np.arange(n) / SR
    out += (np.sin(2 * np.pi * 110 * t) + 0.5 * np.sin(2 * np.pi * 164.8 * t)).astype(np.float32) * 260 * (0.6 + 0.4 * np.sin(2 * np.pi * 0.25 * t)).astype(np.float32)
    return out


def whoosh(seed=0):
    rng = np.random.default_rng(seed)
    n = int(SR * 0.32)
    x = rng.standard_normal(n).astype(np.float32)
    x = np.convolve(x, np.ones(18) / 18, mode='same')
    env = np.sin(np.linspace(0, np.pi, n)) ** 2
    return x * env * 9000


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
def build(job, out_dir, log=print):
    tin = job.get('tin') or {}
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

    # ghép tiếng
    pad = {'hook': 0.35, 'cau': 0.28, 'nhanxet': 0.4, 'ket': 0.6}
    tracks, scenes = [], []
    for (kind, text), wv in zip(items, wavs):
        a = read_wav(wv)
        vd = len(a) / SR
        dur = vd + pad[kind]
        if kind == 'ket':
            dur = max(dur, 2.2)
        scenes.append(Scene(kind, text, dur, vd))
        seg = np.zeros(int(round(dur * SR)), np.float32)
        lead = int(0.06 * SR)
        seg[lead:lead + len(a)] = a[:len(seg) - lead]
        tracks.append(seg)
    voice = np.concatenate(tracks)
    total = len(voice) / SR
    mix = voice.copy()
    if job.get('nen_am', True) is not False:
        mix += bed(len(mix)) * 0.55
    off = 0
    for i, sc in enumerate(scenes):
        if i:
            w = whoosh(i)
            s = max(0, off - int(0.12 * SR)); e = min(len(mix), s + len(w))
            mix[s:e] += w[:e - s] * 0.6
        off += int(round(sc.dur * SR))
    peak = float(np.abs(mix).max()) or 1.0
    if peak > 30000:
        mix *= 30000 / peak
    audio = os.path.join(tmp, 'mix.wav')
    with wave.open(audio, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(mix.astype(np.int16).tobytes())

    # ảnh minh họa
    qs = [str(x or '') for x in (tin.get('anh') or [])]
    if qs:
        qs = [qs[min(k, len(qs) - 1)] for k in range(len(scenes))]
        log('Đang tìm ảnh minh họa...')
    photos = stock_photos(qs, tmp, log) if qs else [None] * len(scenes)
    pcache = {}
    for sc, ph in zip(scenes, photos):
        sc.photo = None
        if ph:
            try:
                if ph not in pcache:
                    pcache[ph] = prep_photo(ph)
                sc.photo = pcache[ph]
            except Exception as e:
                log('Ảnh lỗi: %s' % e)
    has_photo = any(sc.photo is not None for sc in scenes)

    # hình
    log('Đang dựng hình (%.0f giây)...' % total)
    bgarr, P = make_bg()
    date_txt = time.strftime('%d/%m/%Y', time.gmtime(time.time() + 7 * 3600))
    stat = static_layer(tin, date_txt, has_photo)
    badge = source_badge(tin.get('nguon'))
    bx, by = W - 40 - badge.width, H - 70 - badge.height
    tag_on = pill('TIN NÓNG', 40, WHITE, RED + (255,), padx=62, weight='Black')
    starts, acc = [], 0.0
    for sc in scenes:
        starts.append(acc); acc += sc.dur
    nseg = len(scenes)

    def frame(t, full_idx=None):
        if full_idx is not None:
            i = full_idx
        else:
            i = max(k for k in range(nseg) if starts[k] <= t + 1e-6)
        ph = scenes[i].photo
        if ph is not None:                       # ảnh trượt chậm chéo trong suốt cảnh
            k = 0.5 if full_idx is not None else min(1.0, (t - starts[i]) / scenes[i].dur)
            k = k if i % 2 == 0 else 1 - k
            ox, oy = int((PW - W) * k), int((PH - H) * (1 - k))
            base = Image.fromarray(np.ascontiguousarray(ph[oy:oy + H, ox:ox + W]), 'RGB').convert('RGBA')
        else:
            o = int(t * 40) % P
            base = Image.fromarray(bgarr[:, o:o + W], 'RGB').convert('RGBA')
        base.alpha_composite(stat)
        # nhãn TIN NÓNG + chấm nhấp nháy
        base.alpha_composite(tag_on, (60, 118))
        d = ImageDraw.Draw(base)
        on = (int(t * 2.4) % 2 == 0)
        cy = 118 + tag_on.height // 2
        d.ellipse((60 + 26, cy - 11, 60 + 48, cy + 11), fill=WHITE if on else (255, 160, 160))
        # thanh tiến độ kiểu story
        gap, x0, x1 = 10, 60, W - 60
        sw = (x1 - x0 - gap * (nseg - 1)) / nseg
        for k in range(nseg):
            a = x0 + k * (sw + gap)
            d.rounded_rectangle((a, 56, a + sw, 64), radius=4, fill=(255, 255, 255, 70))
            fr = 1.0 if k < i else (0 if k > i else min(1.0, (t - starts[k]) / scenes[k].dur))
            if full_idx is not None and k == i:
                fr = 1.0
            if fr > 0:
                d.rounded_rectangle((a, 56, a + max(8, sw * fr), 64), radius=4, fill=WHITE)
        sc = scenes[i]
        st = t - starts[i]
        draw_scene(base, sc, st, full=full_idx is not None)
        # vệt đỏ quét khi chuyển cảnh
        if full_idx is None and i > 0 and st < 0.14:
            k = st / 0.14
            xa = int(-W + k * 2 * W)
            d.polygon([(xa, CARD_Y0 - 20), (xa + W * 0.22, CARD_Y0 - 20), (xa + W * 0.12, CARD_Y1 + 20), (xa - W * 0.1, CARD_Y1 + 20)], fill=RED + (230,))
        base.alpha_composite(badge, (bx, by))
        return base.convert('RGB')

    try:
        frame(0, full_idx=0).save(os.path.join(out_dir, 'bia.jpg'), quality=88)
    except Exception as e:
        print('Không tạo được ảnh bìa:', e)

    ff = E.ffmpeg_exe()
    silent = os.path.join(tmp, 'v.mp4')
    p = subprocess.Popen([ff, '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H),
                          '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '21',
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
