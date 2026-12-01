# -*- coding: utf-8 -*-
"""Dựng bộ rối 2.5D cho Video Ngẫm từ ảnh 3D (chạy một lần khi thêm/đổi ảnh, không chạy lúc render).

Vào:  ve/ref/<dáng>.png         ảnh gốc từng dáng (O01.., B01..; Bin quay sang phải)
      ve/mask/<dáng>.png        mặt nạ tách nền của ảnh gốc (rembg)
      ve/ra/<dáng>_<kiểu>.png   biến thể Gemini vẽ: nham (chớp mắt), ngam, he, a, o (miệng)
Ra:   engine/nv3d/<nv>_<dáng>_<kiểu>.webp + manifest.json

Mỗi biến thể chỉ lấy VÙNG ĐẦU đổi khác (đã căn khớp) dán lên ảnh gốc, rồi dùng chung mặt nạ của ảnh gốc,
nên thân người không rung khi nhép miệng hay chớp mắt.
"""
import json, os, sys
import numpy as np
from PIL import Image, ImageFilter, ImageOps

ROOT = sys.argv[1] if len(sys.argv) > 1 else 've'
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'nv3d')
SZ = (1024, 1536)
H_CHAR = {'ong': 840, 'be': 672}
RES = 1.7                           # lưu ảnh lớn hơn chiều cao chuẩn để quay cận (phóng tới 1.7 lần) vẫn nét
POSES = {   # (nhân vật, dáng): ảnh gốc
    ('ong', 'dung'): 'O01', ('ong', 'noi'): 'O02', ('ong', 'nghe'): 'O03', ('ong', 'xoa'): 'O04',
    ('ong', 'chi'): 'O08', ('ong', 'giang'): 'O09',
    ('be', 'vui'): 'B01', ('be', 'noi'): 'B02', ('be', 'nghe'): 'B03', ('be', 'nghi'): 'B04',
    ('be', 'chi'): 'B08', ('be', 'buon'): 'B09',
}
KIEU = ('ngam', 'he', 'a', 'o', 'nham')
REF = {'ong': 'O01', 'be': 'B03'}
FLIP = {'be'}                       # ảnh Bin vẽ quay sang phải -> lật để nhìn về phía ông


def rgb(p):
    im = Image.open(p).convert('RGB')
    return im.resize(SZ, Image.LANCZOS) if im.size != SZ else im


def mask(ten):
    m = Image.open(os.path.join(ROOT, 'mask', ten + '.png')).convert('L')
    m = m.resize(SZ, Image.LANCZOS) if m.size != SZ else m
    a = np.asarray(m, np.float32) / 255
    a = np.clip((a - 0.08) / 0.84, 0, 1)                   # mép gọn, bỏ quầng mờ
    return Image.fromarray((a * 255).astype(np.uint8))


def bbox(m, thr=60):
    ys, xs = np.where(np.asarray(m) > thr)
    return xs.min(), ys.min(), xs.max() + 1, ys.max() + 1


def shift_of(a, b):
    """Độ lệch (dy, dx) để b khớp a (tương quan pha)."""
    a = a - a.mean(); b = b - b.mean()
    r = np.fft.ifft2(np.fft.fft2(a) * np.conj(np.fft.fft2(b)))
    dy, dx = np.unravel_index(np.argmax(np.abs(r)), r.shape)
    if dy > a.shape[0] // 2: dy -= a.shape[0]
    if dx > a.shape[1] // 2: dx -= a.shape[1]
    return int(dy), int(dx)


def head_patch(base, var, m):
    x0, y0, x1, y1 = bbox(m)
    lim = y0 + int((y1 - y0) * 0.34)                        # chỉ xét vùng đầu
    g = lambda im: np.asarray(im.convert('L'), np.float32)[y0:lim, x0:x1]
    dy, dx = shift_of(g(base), g(var))
    if abs(dy) > 40 or abs(dx) > 40:
        dy = dx = 0
    var = var.transform(var.size, Image.AFFINE, (1, 0, -dx, 0, 1, -dy), Image.BICUBIC)
    d = np.abs(np.asarray(base, np.int16) - np.asarray(var, np.int16)).max(axis=2)
    d = np.asarray(Image.fromarray((d > 34).astype(np.uint8) * 255).filter(ImageFilter.MedianFilter(7))) > 0
    d[:y0] = False; d[lim:] = False
    d &= np.asarray(m) > 128
    ys, xs = np.where(d)
    if len(ys) < 60:
        return base, 0
    pad = 22
    mm = np.zeros(d.shape, np.uint8)
    mm[max(0, ys.min() - pad):min(lim + 20, ys.max() + pad), max(0, xs.min() - pad):xs.max() + pad] = 255
    soft = Image.fromarray(mm).filter(ImageFilter.GaussianBlur(9))
    out = base.copy()
    out.paste(var, (0, 0), soft)
    return out, (dy, dx)


def main():
    os.makedirs(OUT, exist_ok=True)
    man = {'h': H_CHAR, 'res': RES, 'poses': {}}
    scale = {c: H_CHAR[c] / (bbox(mask(t))[3] - bbox(mask(t))[1]) for c, t in REF.items()}
    for (c, pose), src in POSES.items():
        if not os.path.exists(os.path.join(ROOT, 'mask', src + '.png')):
            print('thiếu mặt nạ', src); continue
        base, m = rgb(os.path.join(ROOT, 'ref', src + '.png')), mask(src)
        imgs = {'goc': base}
        for v in KIEU:
            p = os.path.join(ROOT, 'ra', '%s_%s.png' % (src, v))
            if os.path.exists(p):
                imgs[v], sh = head_patch(base, rgb(p), m)
                print(' ', src, v, 'lệch', sh)
        if 'ngam' in imgs:
            imgs['goc'] = imgs['ngam']
        x0, y0, x1, y1 = bbox(m)
        x0, y0, x1, y1 = max(0, x0 - 6), max(0, y0 - 6), min(SZ[0], x1 + 6), min(SZ[1], y1 + 2)
        a = np.asarray(m)[y1 - 50:y1] > 128                    # tâm chân làm điểm neo
        fx = (np.where(a)[1].mean() if a.any() else (x0 + x1) / 2) - x0
        k = scale[c]
        w, h = round((x1 - x0) * k), round((y1 - y0) * k)
        ws, hs = round(w * RES), round(h * RES)
        names = {}
        for v, im in imgs.items():
            if v == 'ngam':
                continue
            rgba = im.copy(); rgba.putalpha(m)
            rgba = rgba.crop((x0, y0, x1, y1)).resize((ws, hs), Image.LANCZOS)
            if c in FLIP:
                rgba = ImageOps.mirror(rgba)
            fn = '%s_%s_%s.webp' % (c, pose, v)
            rgba.save(os.path.join(OUT, fn), 'WEBP', quality=90, method=6)
            names[v] = fn
        ax = (w - fx * k) if c in FLIP else fx * k
        man['poses']['%s_%s' % (c, pose)] = {'files': names, 'w': w, 'h': h, 'ax': round(ax)}
        print(c, pose, w, h, sorted(names))
    json.dump(man, open(os.path.join(OUT, 'manifest.json'), 'w'), indent=1, ensure_ascii=False)


CAT_TREN = {'phong': 0.22}           # nền Gemini vẽ dính dải ghép phía trên -> cắt bỏ


def nen():
    """Cảnh nền: lưu khổ 1.7 lần khung (1836x1700) để quay cận vẫn nét, giữ phần đất phía dưới."""
    W_, H_ = round(1080 * RES), round(1000 * RES)
    d = os.path.join(ROOT, 'ra')
    for f in sorted(os.listdir(d)):
        if not f.startswith('nen_'):
            continue
        n = f[4:-4]
        im = Image.open(os.path.join(d, f)).convert('RGB')
        if n in CAT_TREN:
            im = im.crop((0, int(im.height * CAT_TREN[n]), im.width, im.height))
        k = max(W_ / im.width, H_ / im.height)
        im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS)
        x, y = (im.width - W_) // 2, im.height - H_ - max(0, (im.height - H_) // 3)
        im.crop((x, y, x + W_, y + H_)).save(os.path.join(OUT, 'nen_%s.jpg' % n), quality=86)
        print('nền', n)


if __name__ == '__main__':
    main()
    nen()
