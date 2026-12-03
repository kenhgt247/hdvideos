# -*- coding: utf-8 -*-
"""BẢN TIN nhiều tin (3–5 phút, 10–15 tin), khung NGANG 16:9 hoặc DỌC 9:16.

job = {
  "kind": "bantin", "fmt": "ngang" | "doc",
  "kenh": "NÓNG 60S", "chao": "câu chào mở đầu", "ket": "câu kết",
  "items": [{"tieu_de": "...", "noi_dung": "2–4 câu", "nguon": "VnExpress", "link": "https://...",
             "hinh": ["link ảnh của mình"], "anh": ["từ khoá Pixabay"]}, ...],
  "voice": "...", "vieneu_voice": "...", "rate": 12, "nen_am": true
}
Mỗi tin: thẻ "TIN 3/12" + đọc tiêu đề, rồi đọc nội dung từng câu (chữ bật theo giọng).
Nguồn của tin đang đọc luôn ở góc phải dưới.
"""
import json, os, re, subprocess, sys, tempfile, time, traceback, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import engine as E  # noqa: E402
import tintuc as T
import the_tin as TT
import chieusau as CS  # noqa: E402
from tintuc import F, plain, tokens, pill, YELLOW, RED, WHITE, SR  # noqa: E402

FPS = 30
LAYOUT = {
    # ngang 1920x1080: chữ nội dung giữa-dưới, thanh tiêu đề (lower-third) phía dưới, dải chữ chạy đáy
    'ngang': dict(W=1920, H=1080, text_mid=600, text_maxw=1500, text_maxh=330, big=(84, 56), body=(60, 42),
                  title_mid=540, title_maxw=1600, title_maxh=420, title_size=(92, 58),
                  lt_y=820, lt_x=60, lt_w=1420, tick_y=1018, tick_h=62, top_y=40, num_size=150),
    # dọc 1080x1920: giống video điểm tin một tin
    'doc': dict(W=1080, H=1920, text_mid=1060, text_maxw=860, text_maxh=440, big=(80, 56), body=(66, 48),
                title_mid=1000, title_maxw=860, title_maxh=560, title_size=(84, 58), text_x0=50,
                lt_y=470, lt_x=40, lt_w=1000, tick_y=1390, tick_h=64, top_y=210, num_size=170),
}


def sentences(text):
    t = re.sub(r'\s+', ' ', (text or '').strip())
    if not t:
        return []
    parts = re.split(r'(?<=[.!?…])\s+(?=[A-ZÀ-Ỹ0-9"“*])', t)
    out = []
    for p in parts:
        if out and len(plain(p).split()) < 4:
            out[-1] += ' ' + p
        else:
            out.append(p)
    return out


class Words:
    """Khối chữ bật dần theo giọng (nền đen / tô vàng), canh giữa."""

    def __init__(self, text, maxw, maxh, big, small, mid, x0):
        toks = tokens(text)
        size, lines, lh, sp = T.fit_words(toks, maxw, maxh, big, small)
        y0 = mid - len(lines) * lh // 2
        self.top = y0
        self.words = []
        self.panel = None
        chars = sum(len(w) + 1 for w, _ in toks) or 1
        acc = 0
        for li, ln in enumerate(lines):
            lw = sum(x[2] for x in ln) + sp * (len(ln) - 1)
            x = x0 + (maxw - lw) / 2
            for w, hl, ww in ln:
                img, pad = T.word_img(w, hl, size, sp)
                self.words.append({'img': img, 'x': int(x - pad), 'y': int(y0 + li * lh), 'frac': acc / chars, 'hl': hl})
                acc += len(w) + 1
                x += ww + sp
        self.panel = T.make_panel(self.words, T.STYLE['kieu'])

    def draw(self, base, t, span, full=False):
        T.draw_panel(base, self.panel)
        for wd in self.words:
            ta = 0.05 + wd['frac'] * span
            if not full and t < ta:
                break
            k = 1.0 if full else min(1.0, (t - ta) / 0.1)
            if k < 1:
                s = 1 + (0.3 if wd['hl'] else 0.15) * (1 - k)
                im = wd['img'].resize((int(wd['img'].width * s), int(wd['img'].height * s)), Image.BILINEAR)
                base.alpha_composite(im, (max(0, wd['x'] - (im.width - wd['img'].width) // 2), max(0, wd['y'] - (im.height - wd['img'].height) // 2)))
            else:
                base.alpha_composite(wd['img'], (max(0, wd['x']), max(0, wd['y'])))


def prep(path, W, H):
    PW, PH = int(W * 1.1), int(H * 1.1)
    im = Image.open(path).convert('RGB')
    sc = max(PW / im.width, PH / im.height)
    im = im.resize((max(PW, int(im.width * sc + .5)), max(PH, int(im.height * sc + .5))), Image.LANCZOS)
    x, y = (im.width - PW) // 2, (im.height - PH) // 2
    a = np.asarray(im.crop((x, y, x + PW, y + PH)), dtype=np.float32)
    a = (a - 128) * 1.06 + 122
    return Image.fromarray(np.clip(a, 0, 255).astype(np.uint8), 'RGB')


def kb(ph, W, H, k, flip):
    PW, PH = ph.size
    z = 1.0 + 0.09 * (k if not flip else 1 - k)
    cw, ch = PW / z, PH / z
    cx = PW / 2 + (k - 0.5) * (PW - cw) * (0.8 if flip else -0.8)
    return ph.resize((W, H), Image.BILINEAR, box=(cx - cw / 2, PH / 2 - ch / 2, cx + cw / 2, PH / 2 + ch / 2))


def fallback_bg(W, H):
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    t = yy / H
    g = np.stack([70 * (1 - t) + 12 * t, 8 + 0 * t, 14 * (1 - t) + 22 * t], -1)
    d = np.sqrt((xx - W * .5) ** 2 + (yy - H * .45) ** 2)
    g[..., 0] += np.clip(110 * (1 - d / (max(W, H) * .6)), 0, None)
    return Image.fromarray(np.clip(g, 0, 255).astype(np.uint8), 'RGB')


def shade_layer(W, H):
    a = np.zeros((H, W, 4), np.uint8)
    yy = np.arange(H, dtype=np.float32)
    top = np.clip(1 - yy / (H * .27), 0, 1) ** 1.3 * 190
    bot = np.clip((yy - H * .55) / (H * .45), 0, 1) ** 1.3 * 200
    a[..., 3] = np.maximum(top, bot).astype(np.uint8)[:, None]
    return Image.fromarray(a, 'RGBA')


def ticker(texts, w, h):
    f = F(int(h * .58), 'ExtraBold')
    text = '   •   '.join(plain(x).upper() for x in texts if plain(x)) + '   •   '
    tw = max(1, int(f.getlength(text)))
    im = Image.new('RGBA', (tw * 2 + w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, im.width, h), fill=(0, 0, 0, 220))
    x = 0
    while x < im.width:
        d.text((x, int(h * .16)), text, font=f, fill=YELLOW)
        x += tw
    return im, tw


def lower_third(num, total, title, L):
    """Thanh tiêu đề tin đang đọc: nền trắng, viền đỏ bên trái, chữ đen (không ghi số tin)."""
    w = L['lt_w']
    f = F(44 if L['W'] > L['H'] else 46, 'ExtraBold')
    lines = T_wrap(plain(title), f, w - 48, 2)
    h = 26 + len(lines) * 58
    tw = min(w, int(max(f.getlength(x) for x in lines)) + 60)
    im = Image.new('RGBA', (tw, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, tw, h), fill=(255, 255, 255, 240))
    d.rectangle((0, 0, 12, h), fill=RED)
    for i, ln in enumerate(lines):
        d.text((30, 12 + i * 58), ln, font=f, fill=(15, 15, 20))
    return im


def T_wrap(text, f, maxw, maxlines):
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


def trans_sting(seed=0):
    """Nhạc chuyển tin ~1 giây: tiếng vút lên, nện trống, hợp âm kèn ngắn, đuôi vang."""
    rng = np.random.default_rng(100 + seed)
    ln = int(SR * 1.3)
    out = np.zeros(ln, np.float32)
    rn = int(SR * 0.4)
    noise = rng.standard_normal(rn).astype(np.float32)
    hp = noise - np.convolve(noise, np.ones(8) / 8, 'same')
    out[:rn] += hp * np.linspace(0, 1, rn) ** 2.5 * 9000
    t = np.arange(ln - rn) / SR
    boom = np.sin(2 * np.pi * (55 * t + 110 * (1 - np.exp(-t * 20)) / 20)) * np.exp(-t * 6) * 15000
    crash = rng.standard_normal(ln - rn).astype(np.float32)
    crash = (crash - np.convolve(crash, np.ones(3) / 3, 'same')) * np.exp(-t * 5) * 3500
    stab = sum(np.sign(np.sin(2 * np.pi * f * t)) * 0.5 + np.sin(2 * np.pi * f * t) for f in (246.9, 293.7, 370.0)) * np.exp(-t * 7) * 1300
    out[rn:] += (boom + crash + stab).astype(np.float32)
    return out


END_T = {'pop': (0.15, 0.35, 0.55), 'like': 0.95, 'bell': 1.35}


def _heart(r):
    t = np.linspace(0, 2 * np.pi, 120)
    x = 16 * np.sin(t) ** 3
    y = 13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t)
    k = r / 17.0
    return [(float(a * k), float(-b * k)) for a, b in zip(x, y)]


def icon_img(kind, R, on):
    """Nút tròn có biểu tượng: tim (thích), mũi tên (chia sẻ), chuông (theo dõi)."""
    S = R * 2 + 8
    im = Image.new('RGBA', (S, S), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = S / 2
    bg = RED + (255,) if on else (255, 255, 255, 235)
    fg = WHITE if on else (25, 25, 30)
    d.ellipse((4, 4, S - 4, S - 4), fill=bg)
    if kind == 'like':
        d.polygon([(c + x, c + y + R * .06) for x, y in _heart(R * .5)], fill=fg)
    elif kind == 'share':
        u = R / 50
        pts = [(-26, 18), (-26, 4), (-14, -10), (8, -12), (8, -26), (32, -2), (8, 22), (8, 8), (-8, 8), (-20, 14)]
        d.polygon([(c + x * u, c + y * u) for x, y in pts], fill=fg)
    else:
        u = R / 50
        d.pieslice((c - 24 * u, c - 30 * u, c + 24 * u, c + 18 * u), 180, 360, fill=fg)
        d.rectangle((c - 24 * u, c - 6 * u, c + 24 * u, c + 14 * u), fill=fg)
        d.polygon([(c - 24 * u, c + 14 * u), (c - 32 * u, c + 22 * u), (c + 32 * u, c + 22 * u), (c + 24 * u, c + 14 * u)], fill=fg)
        d.ellipse((c - 8 * u, c + 22 * u, c + 8 * u, c + 34 * u), fill=fg)
        d.ellipse((c - 5 * u, c - 38 * u, c + 5 * u, c - 28 * u), fill=fg)
    return im


_EC = {}


def draw_endcard(base, st, kenh):
    """Màn kết không lời: 'Đừng bỏ lỡ tin nóng!', 3 nút bật lên, chạm tim, chạm chuông (chuông rung, nút đổi màu)."""
    W, H = base.size
    ngang = W > H
    R = 78 if ngang else 92
    gap = 300 if ngang else 300
    key = (W, H, kenh)
    if key not in _EC:
        _EC[key] = {
            'h1': pill('ĐỪNG BỎ LỠ TIN NÓNG!', 64 if ngang else 58, WHITE, RED + (255,), padx=40, pady=18, weight='Black', radius=16),
            'kenh': F(56, 'Black'),
            'ic': {(k, on): icon_img(k, R, on) for k in ('like', 'share', 'bell') for on in (0, 1)},
            'lab': F(38, 'Black'),
        }
    ec = _EC[key]
    d = ImageDraw.Draw(base)
    cy = int(H * (0.5 if ngang else 0.47))
    # tiêu đề
    k = min(1.0, st / 0.25)
    h1 = ec['h1']
    if k > 0:
        s = 1.4 - 0.4 * k
        im = h1.resize((int(h1.width * s), int(h1.height * s)), Image.BILINEAR)
        base.alpha_composite(im, ((W - im.width) // 2, cy - R - 230 - (im.height - h1.height) // 2))
        kn = kenh.upper()[:24]
        d.text(((W - ec['kenh'].getlength(kn)) / 2, cy - R - 120), kn, font=ec['kenh'], fill=YELLOW, stroke_width=3, stroke_fill=(0, 0, 0))
    labels = [('like', 'THÍCH'), ('share', 'CHIA SẺ'), ('bell', 'THEO DÕI')]
    for j, (kind, lab) in enumerate(labels):
        t0 = END_T['pop'][j]
        if st < t0:
            continue
        p = min(1.0, (st - t0) / 0.25)
        s = 1 + 0.35 * np.sin(p * np.pi) * (1 - p * 0.5) if p < 1 else 1.0
        on = (kind == 'like' and st >= END_T['like']) or (kind == 'bell' and st >= END_T['bell'])
        ic = ec['ic'][(kind, int(on))]
        if kind == 'bell' and st >= END_T['bell']:
            a = (st - END_T['bell'])
            ang = 22 * np.sin(a * 28) * np.exp(-a * 3.5)
            ic = ic.rotate(ang, resample=Image.BICUBIC)
        if s != 1.0:
            ic = ic.resize((int(ic.width * s), int(ic.height * s)), Image.BILINEAR)
        cx = W // 2 + (j - 1) * gap
        base.alpha_composite(ic, (int(cx - ic.width / 2), int(cy - ic.height / 2)))
        if kind == 'bell' and on:
            lab = 'ĐÃ THEO DÕI'
        f = ec['lab']
        d.text((cx - f.getlength(lab) / 2, cy + R + 22), lab, font=f, fill=YELLOW if on else WHITE, stroke_width=3, stroke_fill=(0, 0, 0))
        # vòng sóng khi chạm
        for tap, kk in ((END_T['like'], 'like'), (END_T['bell'], 'bell')):
            if kind == kk and tap <= st < tap + 0.45:
                q = (st - tap) / 0.45
                rr = R * (0.6 + 1.0 * q)
                d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), outline=(255, 255, 255, int(255 * (1 - q))), width=8)


def click():
    n = int(SR * 0.03); t = np.arange(n) / SR
    return (np.sin(2 * np.pi * 2200 * t) * np.exp(-t * 180) * 9000).astype(np.float32)


def ding():
    n = int(SR * 1.2); t = np.arange(n) / SR
    x = sum(a * np.sin(2 * np.pi * f * t) * np.exp(-t * dcy) for f, a, dcy in ((1318.5, 1.0, 3.0), (1975.5, 0.55, 4.0), (2637, 0.3, 6.0), (659.3, 0.25, 2.5)))
    return (x * 6500).astype(np.float32)


def stretch(a, f, tmp):
    """Đọc nhanh hơn f lần, giữ nguyên cao độ giọng (ffmpeg atempo)."""
    if abs(f - 1) <= 0.005:
        return a
    i = os.path.join(tmp, 'st_in.wav'); o = os.path.join(tmp, 'st_out.wav')
    with wave.open(i, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(np.clip(a, -32768, 32767).astype(np.int16).tobytes())
    E.run_ff(['-i', i, '-filter:a', 'atempo=%.4f' % f, '-ar', str(SR), '-ac', '1', o])
    return T.read_wav(o)


def fmt_ts(s):
    s = int(s)
    return '%d:%02d' % (s // 60, s % 60)


# ------------------------------------------------------------------ dựng
def build(job, out_dir, log=print):
    fmt = 'doc' if job.get('fmt') == 'doc' else 'ngang'
    T.STYLE['kieu'] = job.get('kieu_chu') if job.get('kieu_chu') in T.KIEU_CHU else 'vien'
    L = LAYOUT[fmt]
    W, H = L['W'], L['H']
    kenh = (job.get('kenh') or 'BẢN TIN').strip()
    items = [it for it in (job.get('items') or []) if plain(it.get('tieu_de')) or plain(it.get('noi_dung'))][:20]
    if not items:
        raise E.VideoError('Bản tin chưa có tin nào.')
    for k, it in enumerate(items):
        if not plain(it.get('nguon')):
            raise E.VideoError('Tin số %d chưa có nguồn. Bản tin luôn phải ghi nguồn từng tin.' % (k + 1))
    n_it = len(items)
    date_txt = time.strftime('%d/%m/%Y', time.gmtime(time.time() + 7 * 3600))
    m60 = job.get('che_do') == '60s'
    BUOI = {'sang': 'SÁNG', 'trua': 'TRƯA', 'toi': 'TỐI'}.get(job.get('buoi') or '', '')
    chao = (job.get('chao') or '').strip() or ('60 giây, tin nóng nhất!' if m60 else None) or 'Chào mừng bạn đến với bản tin %s ngày %s. Dưới đây là %d tin đáng chú ý.' % (kenh, date_txt[:5], n_it)
    ket = (job.get('ket') or '').strip() or ('Theo dõi %s để cập nhật tin nóng!' % kenh if m60 else None) or 'Cảm ơn bạn đã theo dõi. Hãy theo dõi kênh để cập nhật tin nóng mỗi ngày!'

    # danh sách cảnh: (loại, chữ, chỉ số tin)
    plan = [('intro', chao, -1)]
    for k, it in enumerate(items):
        plan.append(('trans', '', k))                 # chuyển cảnh + nhạc chuyển, không đọc "tin thứ..."
        plan.append(('title', plain(it.get('tieu_de')) or 'Tin tiếp theo', k))
        for sct in sentences(it.get('noi_dung')):
            plan.append(('body', sct, k))
    plan.append(('end', '', -1))           # màn kết: thích - chia sẻ - chuông theo dõi, không đọc

    tmp = tempfile.mkdtemp(prefix='bantin_')
    log('Đang tạo giọng đọc %d đoạn...' % len(plan))
    say = [text for kind, text, k in plan if kind not in ('trans', 'end')]
    wl, voice_name, fallback = T.tts_all(say, job, tmp, log)
    wl = iter(wl)
    wavs = [None if kind in ('trans', 'end') else next(wl) for kind, text, k in plan]
    END = 2.8

    if m60:       # đúng 60 giây: mở đầu, chuyển cảnh, nghỉ đều rút ngắn
        INTRO_PAD, TRANS, OUT_MIN = 0.6, 0.55, 1.6
        pad = {'intro': 0.2, 'title': 0.12, 'body': 0.08, 'outro': 0.4}
    else:
        INTRO_PAD, TRANS, OUT_MIN = 1.2, 0.9, 3.0
        pad = {'intro': 0.5, 'title': 0.3, 'body': 0.15, 'outro': 0.8}
    voices = []
    for (kind, text, k), wv in zip(plan, wavs):
        if wv is None:
            voices.append(None); continue
        a = T.read_wav(wv)
        nz = np.nonzero(np.abs(a) > 300)[0]
        if len(nz):
            a = a[max(0, nz[0] - int(.03 * SR)):nz[-1] + int(.06 * SR)]
        voices.append(a)
    canh_bao = ''
    extra = {}                       # giây thêm cho từng cảnh để tròn đúng 60 giây
    if m60:
        LIMIT = 60.0
        fixed = sum((END if kind == 'end' else TRANS) if v is None else pad[kind] + (INTRO_PAD if kind == 'intro' else 0) + (0.05 if kind == 'title' else 0)
                    for (kind, _, _), v in zip(plan, voices))
        vsum = sum(len(v) / SR for v in voices if v is not None)
        if fixed + vsum > LIMIT:
            f = min(1.3, vsum / max(1.0, LIMIT - fixed))
            log('Dài %.1f giây, đọc nhanh thêm %d%% cho vừa 60 giây' % (fixed + vsum, round((f - 1) * 100)))
            voices = [None if v is None else stretch(v, f, tmp) for v in voices]
            vsum = sum(len(v) / SR for v in voices if v is not None)
            if fixed + vsum > 60.5:
                canh_bao = 'Video dài %d giây (quá 60 giây). Hãy bớt chữ hoặc bớt tin.' % round(fixed + vsum)
        slack = LIMIT - (fixed + vsum)
        if slack > 0.3:
            # ngắn hơn 60 giây: (1) đọc chậm lại một chút (tối đa 10%), (2) phần còn lại chia vào khoảng nghỉ giữa câu
            # (tối đa +0,6 giây mỗi câu, để chữ và ảnh ở lâu hơn), (3) còn dư nữa thì kéo dài màn kết
            f = max(0.9, vsum / (vsum + slack * 0.6))
            if f < 0.995:
                log('Ngắn %.1f giây, đọc chậm lại %d%% cho đủ 60 giây' % (fixed + vsum, round((1 - f) * 100)))
                voices = [None if v is None else stretch(v, f, tmp) for v in voices]
                vsum = sum(len(v) / SR for v in voices if v is not None)
            slack = LIMIT - (fixed + vsum)
            idx = [i for i, (kind, _, _) in enumerate(plan) if kind in ('title', 'body')]
            if idx and slack > 0:
                per = min(0.9, slack * 0.85 / len(idx))
                for i in idx:
                    extra[i] = per
                slack -= per * len(idx)
            if slack > 0:
                ie = next(i for i, (kind, _, _) in enumerate(plan) if kind == 'end')
                extra[ie] = slack
    scenes, tracks = [], []
    for pi, ((kind, text, k), a) in enumerate(zip(plan, voices)):
        if kind in ('trans', 'end'):
            dd_ = (TRANS if kind == 'trans' else END) + extra.get(pi, 0)
            tracks.append(np.zeros(int(round(dd_ * SR)), np.float32))
            scenes.append({'kind': kind, 'text': '', 'k': k, 'dur': dd_, 'vd': 0, 'vstart': 0})
            continue
        vd = len(a) / SR
        vstart = INTRO_PAD if kind == 'intro' else (0.05 if kind == 'title' else 0.0)
        dur = vstart + vd + pad[kind] + extra.get(pi, 0)
        if kind == 'outro':
            dur = max(dur, OUT_MIN)
        seg = np.zeros(int(round(dur * SR)), np.float32)
        s0 = int(vstart * SR)
        seg[s0:s0 + len(a)] = a[:len(seg) - s0]
        tracks.append(seg)
        sc = {'kind': kind, 'text': text, 'k': k, 'dur': dur, 'vd': vd, 'vstart': vstart}
        if kind == 'title':
            # chữ hiện là tiêu đề (không có "Tin thứ ..."), thời gian đọc phần tiêu đề ~ phần sau của câu
            sc['w'] = Words(text, L['title_maxw'], L['title_maxh'], *L['title_size'], L['title_mid'], L.get('text_x0', (W - L['title_maxw']) // 2))
            sc['lead'] = 0
        elif kind == 'body':
            sc['w'] = Words(text, L['text_maxw'], L['text_maxh'], *L['body'], L['text_mid'], L.get('text_x0', (W - L['text_maxw']) // 2))
            sc['lead'] = 0
        else:
            sc['w'] = Words(text, L['text_maxw'], L['text_maxh'], *L['body'], L['text_mid'] + (60 if fmt == 'ngang' else 120), L.get('text_x0', (W - L['text_maxw']) // 2))
            sc['lead'] = 0
        scenes.append(sc)
    starts, acc = [], 0.0
    for sc in scenes:
        starts.append(acc); acc += sc['dur']
    total = acc
    if m60 and not canh_bao and abs(total - 60.0) < 2.0:      # khớp tuyệt đối 60,0 giây (1800 khung hình)
        diff = 60.0 - total
        scenes[-1]['dur'] += diff
        n_last = max(1, int(round(scenes[-1]['dur'] * SR)))
        tracks[-1] = np.pad(tracks[-1], (0, max(0, n_last - len(tracks[-1]))))[:n_last]
        total = 60.0
        tracks_len = sum(len(x) for x in tracks)
        if tracks_len != int(60 * SR):
            tracks[-1] = np.pad(tracks[-1], (0, max(0, int(60 * SR) - tracks_len)))[:len(tracks[-1]) + int(60 * SR) - tracks_len]

    # ---- tiếng
    voice = np.concatenate(tracks)
    mix = voice * 1.15
    if job.get('nen_am', True) is not False:
        m = T.bed(len(mix))
        env = np.convolve(np.abs(voice), np.ones(2048) / 2048, 'same')
        mix += m * (1 - 0.5 * np.clip(env / 1500, 0, 1)) * 0.55
    st, _ = T.sting()
    mix[:len(st)] += st[:len(mix)] * 0.9
    for i, sc in enumerate(scenes):
        if sc['kind'] == 'trans':                 # nhạc chuyển tin: vút lên - nện - kèn ngắn
            snd = trans_sting(i)
            s = max(0, int((starts[i] + TRANS * 0.5) * SR) - int(0.4 * SR))
            e = min(len(mix), s + len(snd))
            mix[s:e] += snd[:e - s]
        elif sc['kind'] == 'end':
            s0 = int(starts[i] * SR)
            for at, snd, g in [(0, T.whoosh(i), .6)] + [(END_T['pop'][j], T.hit(), .8) for j in range(3)] + \
                    [(END_T['like'], click(), 1.0), (END_T['bell'], click(), 1.0), (END_T['bell'] + 0.05, ding(), 1.0)]:
                s = s0 + int(at * SR)
                e = min(len(mix), s + len(snd))
                if s < e:
                    mix[s:e] += snd[:e - s] * g
    mix *= min(1.0, 31000 / (float(np.abs(mix).max()) or 1))
    audio = os.path.join(tmp, 'mix.wav')
    with wave.open(audio, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(mix.astype(np.int16).tobytes())

    # ---- ảnh: mỗi tin dùng ảnh của mình (link/tải lên), không có thì tìm Pixabay
    log('Đang lấy ảnh minh họa...')
    item_ph = []
    used_stock = False
    for k, it in enumerate(items):
        dk = os.path.join(tmp, 'tin%d' % k)
        os.makedirs(dk, exist_ok=True)
        ps = T.user_photos(it.get('hinh') or [], dk, log) if it.get('hinh') else []
        if not ps:
            qs = [str(x).strip() for x in (it.get('anh') or []) if str(x).strip()][:2]
            if qs:
                got = [p for p in T.stock_photos(qs, dk, log) if p]
                ps = list(dict.fromkeys(got))
                used_stock = used_stock or bool(ps)
        imgs = []
        for p in ps[:4]:
            try:
                imgs.append(prep(p, W, H))
            except Exception as e:
                log('Ảnh lỗi: %s' % e)
        item_ph.append(imgs)
    if any(item_ph) and not job.get('phang'):
        log('Ảnh chuyển động 3D: ' + ('độ sâu bằng AI' if CS.co_mo_hinh() else 'độ sâu ước lượng (chưa có mô hình)'))
    for i, sc in enumerate(scenes):
        k = sc['k']
        if k >= 0 and item_ph[k]:
            idx = [j for j in range(len(scenes)) if scenes[j]['k'] == k]
            pos = idx.index(i)
            sc['photo'] = item_ph[k][min(len(item_ph[k]) - 1, pos * len(item_ph[k]) // len(idx))]
        else:
            sc['photo'] = None
    first = next((x[0] for x in item_ph if x), None)
    if first is not None:
        first_blur = first.filter(ImageFilter.GaussianBlur(14))
        for sc in scenes:
            if sc['kind'] in ('intro', 'outro', 'end'):
                sc['photo'] = first_blur

    # ---- lớp cố định
    shade = shade_layer(W, H)
    bg = fallback_bg(W, H)
    head = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(head)
    tag_on = pill('TIN NÓNG', 38, WHITE, RED + (255,), padx=58, weight='Black')
    head.alpha_composite(tag_on, (60, L['top_y'] + 40))
    fk = F(50, 'Black')
    d.text((60 + tag_on.width + 24, L['top_y'] + 44), kenh.upper()[:24], font=fk, fill=YELLOW, stroke_width=2, stroke_fill=(0, 0, 0))
    fd = F(34, 'Bold')
    d.text((W - 60 - fd.getlength(date_txt), L['top_y'] + 50), date_txt, font=fd, fill=WHITE, stroke_width=2, stroke_fill=(0, 0, 0))
    lab = ''
    if used_stock and T.STOCK['name']:
        lab = 'Ảnh minh họa: ' + T.STOCK['name']
    elif any(item_ph):
        lab = 'Ảnh minh họa'
    if lab:
        fm = F(24, 'SemiBold')
        d.text((W - 60 - fm.getlength(lab), L['top_y'] + 96), lab, font=fm, fill=(230, 230, 235), stroke_width=2, stroke_fill=(0, 0, 0))
    tk = T.ticker_bar([it.get('tieu_de') for it in items], W, L['tick_h'])
    badges = [T.pill('Nguồn: ' + plain(it.get('nguon'))[:40], 36, WHITE, (0, 0, 0, 215), padx=24, pady=12, weight='Bold', radius=14) for it in items]
    lts = [lower_third(k + 1, n_it, it.get('tieu_de'), L) for k, it in enumerate(items)]
    trans_tag = pill(kenh.upper()[:24], 96 if fmt == 'ngang' else 84, (15, 15, 18), YELLOW + (255,), padx=50, pady=22, weight='Black', radius=18)
    big_tag = pill('60S • TIN NÓNG NHẤT' if m60 else 'BẢN TIN NÓNG', 110 if fmt == 'ngang' else (76 if m60 else 96), WHITE, RED + (255,), padx=50, pady=26, weight='Black', radius=22)
    date_big = pill(('BẢN TIN %s • ' % BUOI if BUOI else '') + date_txt[:5 if BUOI else 10], 54, (15, 15, 18), YELLOW + (255,), padx=30, pady=12, weight='Black', radius=12)
    follow = pill('THEO DÕI KÊNH', 54, WHITE, RED + (255,), padx=40, pady=16, weight='Black', radius=14)

    # ---- thẻ đồ hoạ (khổ dọc): mục lục đầu bản tin, con số lớn, so sánh trước/nay — máy tự đọc câu, không cần AI
    n_the = 0
    if fmt == 'doc' and not job.get('khong_the'):
        if n_it >= 2:
            for sc in scenes:
                if sc['kind'] == 'intro':
                    sc['ds'] = TT.TheDanhSach([it.get('tieu_de') for it in items], W, 940, 420)
        da = set()
        for sc in scenes:
            if sc['kind'] != 'body' or sc['k'] in da:
                continue
            info = TT.phan_tich(sc['text'])
            if not info:
                continue
            lt_bot = L['lt_y'] + lts[sc['k']].height
            hc = 300
            if sc['w'].top - lt_bot < hc + 30:
                continue
            cy = (lt_bot + sc['w'].top) / 2
            sc['the'] = (TT.TheSoLon if info['kieu'] == 'so_lon' else TT.TheSoSanh)(info, W, cy)
            da.add(sc['k']); n_the += 1                         # mỗi tin tối đa 1 thẻ, khỏi rối mắt

    def frame(t, cover=False):
        i = 0 if cover else max(j for j in range(len(scenes)) if starts[j] <= t + 1e-6)
        sc = scenes[i]
        st = 1.0 if cover else t - starts[i]
        if sc['kind'] == 'trans':
            return trans_frame(i, st / sc['dur'])
        if sc['photo'] is not None:
            k = 0.5 if cover else min(1.0, st / sc['dur'])
            a3 = None if job.get('phang') else CS.anh3d(sc['photo'], W, H)   # ảnh chuyển động 3D (đoán độ sâu)
            base = (a3.frame(k, i) if a3 is not None else kb(sc['photo'], W, H, k, i % 2 == 1)).convert('RGBA')
        else:
            base = bg.convert('RGBA')
        base.alpha_composite(shade)
        base.alpha_composite(head)
        dd = ImageDraw.Draw(base)
        on = int(t * 3) % 2 == 0
        cy = L['top_y'] + 40 + tag_on.height // 2
        dd.ellipse((60 + 24, cy - 10, 60 + 44, cy + 10), fill=WHITE if on else (255, 150, 150))
        # thanh tiến độ cả bản tin
        dd.rectangle((0, 0, W, 8), fill=(255, 255, 255, 60))
        dd.rectangle((0, 0, int(W * min(1, t / total)), 8), fill=RED)
        # dải chữ chạy các tiêu đề
        T.draw_ticker(base, tk, t, L['tick_y'])
        if m60 and not cover:            # đồng hồ đếm ngược 60 -> 0
            r = 50
            cx, cyy = W - 60 - r, L['top_y'] + 130 + r
            left = max(0, total - t)
            dd.ellipse((cx - r, cyy - r, cx + r, cyy + r), fill=(0, 0, 0, 190))
            dd.arc((cx - r + 4, cyy - r + 4, cx + r - 4, cyy + r - 4), -90, -90 + 360 * left / total, fill=RED + (255,), width=9)
            ftx = F(44, 'Black')
            sv = '%d' % int(np.ceil(left))
            dd.text((cx - ftx.getlength(sv) / 2, cyy - 30), sv, font=ftx, fill=YELLOW if left > 10 else WHITE)
        kind, k = sc['kind'], sc['k']
        if kind == 'intro':
            kk = 1 if cover else min(1, st / 0.35)
            s = 1.9 - 0.9 * kk
            im = big_tag.resize((int(big_tag.width * s), int(big_tag.height * s)), Image.BILINEAR)
            yb = (L['title_mid'] - 170) if fmt == 'ngang' else (L['title_mid'] - 260)
            base.alpha_composite(im, ((W - im.width) // 2, yb - im.height // 2))
            if cover or st > 0.4:
                base.alpha_composite(date_big, ((W - date_big.width) // 2, yb + big_tag.height // 2 + 24))
            if sc.get('ds'):                                 # mục lục: các tin hôm nay hiện lần lượt theo lời chào
                sc['ds'].draw(base, 99 if cover else st - sc['vstart'] * 0.5, max(.6, sc['vd'] * .8))
            elif cover or st > sc['vstart']:
                sc['w'].draw(base, st - sc['vstart'], max(.4, sc['vd'] * .92), full=cover)
            if not cover and st < 0.12:
                base.alpha_composite(Image.new('RGBA', (W, H), (255, 255, 255, int(255 * (1 - st / .12)))))
        elif kind == 'end':
            draw_endcard(base, st, kenh)
        elif kind == 'outro':
            yb = L['text_mid'] - (200 if fmt == 'ngang' else 300)
            base.alpha_composite(follow, ((W - follow.width) // 2, yb))
            sc['w'].draw(base, st - sc['vstart'], max(.4, sc['vd'] * .92), full=cover)
        elif kind == 'title':
            sc['w'].draw(base, st - sc['vstart'], max(.4, sc['vd'] * .92), full=cover)
        else:
            base.alpha_composite(lts[k], (L['lt_x'], L['lt_y']))
            if sc.get('the'):
                sc['the'].draw(base, 5.0 if cover else st - 0.1)
            sc['w'].draw(base, st, max(.4, sc['vd'] * .92), full=cover)
        if k >= 0:
            b = badges[k]
            base.alpha_composite(b, (W - 40 - b.width, L['tick_y'] - 18 - b.height))
        return base.convert('RGB')

    def trans_frame(i, p):
        """Chuyển tin: 2 dải chéo đỏ - vàng quét qua, giữa có tên kênh, rồi mở ra tin mới."""
        e = lambda x: x * x * (3 - 2 * x)
        if p < 0.5:
            base = Image.fromarray(np.asarray(frame(starts[i] - 1e-3)), 'RGB').convert('RGBA')
            lead = -0.3 * W + e(p / 0.5) * 1.75 * W
            poly = [(-W, 0), (lead + 0.18 * W, 0), (lead, H), (-W, H)]
        else:
            base = Image.fromarray(np.asarray(frame(starts[i + 1] + 1e-3)), 'RGB').convert('RGBA')
            tr = -0.3 * W + e((p - 0.5) / 0.5) * 1.75 * W
            poly = [(tr + 0.18 * W, 0), (2 * W, 0), (2 * W, H), (tr, H)]
        lay = Image.new('RGBA', (W, H), (0, 0, 0, 0))
        dl = ImageDraw.Draw(lay)
        dl.polygon(poly, fill=RED + (255,))
        # sọc vàng + đen dọc mép dải
        edge = poly[1][0] if p < 0.5 else poly[0][0]
        sg = 1 if p < 0.5 else -1
        for off, col, wd in ((0, YELLOW, 0.035), (0.035, (15, 15, 18), 0.05)):
            x0 = edge - sg * off * W
            x1 = x0 - sg * wd * W
            dl.polygon([(x0, 0), (x1, 0), (x1 - 0.18 * W, H), (x0 - 0.18 * W, H)], fill=col + (255,))
        base.alpha_composite(lay)
        if 0.32 < p < 0.68:
            a = 1 - abs(p - 0.5) / 0.18
            im = trans_tag.copy()
            im.putalpha(im.getchannel('A').point(lambda v: int(v * a)))
            base.alpha_composite(im, ((W - im.width) // 2, (H - im.height) // 2))
        return base.convert('RGB')

    try:
        frame(0, cover=True).save(os.path.join(out_dir, 'bia.jpg'), quality=88)
    except Exception as e:
        print('Không tạo được ảnh bìa:', e)

    log('Đang dựng hình (%.0f giây)...' % total)
    silent = os.path.join(tmp, 'v.mp4')
    p = subprocess.Popen([E.ffmpeg_exe(), '-y', '-loglevel', 'error', '-f', 'rawvideo', '-pix_fmt', 'rgb24', '-s', '%dx%d' % (W, H),
                          '-r', str(FPS), '-i', '-', '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '21',
                          '-pix_fmt', 'yuv420p', silent], stdin=subprocess.PIPE, stderr=subprocess.PIPE)
    n = int(total * FPS)
    for f in range(n):
        p.stdin.write(frame(f / FPS).tobytes())
        if f % (FPS * 15) == 0:
            log('Đang dựng hình', f / n)
    p.stdin.close()
    if p.wait() != 0:
        raise E.VideoError('ffmpeg lỗi: ' + p.stderr.read().decode('utf-8', 'ignore')[-500:])
    out = os.path.join(out_dir, 'video.mp4')
    E.run_ff(['-i', silent, '-i', audio, '-c:v', 'copy', '-c:a', 'aac', '-b:a', '160k', '-shortest', '-movflags', '+faststart', out])

    # ---- bài đăng có mốc thời gian từng tin
    marks = []
    for i, sc in enumerate(scenes):
        if sc['kind'] == 'title':
            marks.append('%s Tin %d: %s' % (fmt_ts(starts[i]), sc['k'] + 1, plain(items[sc['k']].get('tieu_de'))))
    srcs = []
    for k, it in enumerate(items):
        srcs.append('%d. %s – %s%s' % (k + 1, plain(it.get('tieu_de'))[:80], plain(it.get('nguon')), (' ' + it['link']) if it.get('link') else ''))
    title = 'Bản tin %s ngày %s: %s' % (kenh, date_txt, plain(items[0].get('tieu_de'))[:60])
    if m60:
        title = '%d tin nóng trong 60 giây (%s): %s' % (n_it, date_txt[:5], plain(items[0].get('tieu_de'))[:50]) + ' #shorts'
    yt = '%s\n\n⏱ Nội dung:\n0:00 Mở đầu\n%s\n\n📰 Nguồn tin:\n%s\n\n#tintuc #bantin #tinnong' % (chao, '\n'.join(marks), '\n'.join(srcs))
    fb = '🔥 BẢN TIN %s – %s\n\n%s\n\n📰 Nguồn: %s\n#tintuc #tinnong' % (kenh.upper(), date_txt, '\n'.join('▪️ ' + plain(it.get('tieu_de')) for it in items),
                                                              ', '.join(dict.fromkeys(plain(it.get('nguon')) for it in items)))
    tt = '🔥 %d tin nóng %s 👇\n📰 Nguồn: %s\n#tintuc #tinnong #xuhuong' % (n_it, ('bản tin ' + BUOI.lower() + ' ' + date_txt[:5]) if BUOI else date_txt, ', '.join(dict.fromkeys(plain(it.get('nguon')) for it in items)))
    posts = {'facebook': fb, 'tiktok': tt, 'youtube_title': title[:95], 'youtube': yt}
    return {'voice': voice_name, 'fallback': fallback, 'posts': posts, 'seconds_video': round(total, 1), 'canh_bao': canh_bao}


def main(job, out_dir, slug):
    os.makedirs(out_dir, exist_ok=True)
    date_txt = time.strftime('%d-%m-%Y', time.gmtime(time.time() + 7 * 3600))
    name = (job.get('name') or 'Bản tin %s' % date_txt)[:80]
    items = job.get('items') or []
    info = {'ok': False, 'kind': 'bantin', 'name': name, 'file': slug(name) + '.mp4', 'created': int(time.time()),
            'by': job.get('by', ''), 'fmt': 'doc' if job.get('fmt') == 'doc' else 'ngang', 'lv': job.get('lv', ''),
            'script': '\n'.join('%d. %s' % (k + 1, plain(it.get('tieu_de'))) for k, it in enumerate(items))[:3000],
            'nguon': ', '.join(dict.fromkeys(plain(it.get('nguon')) for it in items if plain(it.get('nguon'))))[:300]}
    t0 = time.time()
    try:
        r = build(job, out_dir, lambda m, f=None: print('>>', m, '' if f is None else '(%d%%)' % int(f * 100), flush=True))
        info.update(ok=True, voice=r['voice'], posts=r['posts'], seconds=int(time.time() - t0),
                    size=os.path.getsize(os.path.join(out_dir, 'video.mp4')))
        if r['fallback']:
            info['fallback'] = r['fallback']
        info['seconds_video'] = r['seconds_video']
        if r.get('canh_bao'):
            info['fallback'] = (info.get('fallback', '') + ' ' + r['canh_bao']).strip()
    except E.VideoError as e:
        info['error'] = str(e)
    except Exception as e:
        info['error'] = 'Lỗi khi dựng bản tin: %s' % e
        traceback.print_exc()
    if E.LAST_VIENEU.get('voices'):
        info['voices'] = E.LAST_VIENEU['voices']
    with open(os.path.join(out_dir, 'info.json'), 'w', encoding='utf-8') as fh:
        json.dump(info, fh, ensure_ascii=False)
    print(json.dumps({k: v for k, v in info.items() if k not in ('script', 'voices', 'posts')}, ensure_ascii=False))
