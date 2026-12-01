# -*- coding: utf-8 -*-
"""Dựng bộ rối 2.5D cho Video Ngẫm từ ảnh 3D (chạy một lần khi thêm/đổi ảnh, không chạy lúc render).

Vào:  ve/ra/<tên>.png   ảnh gốc Gemini vẽ (để so khác biệt mắt/miệng)
      ve/cat/<tên>.png  ảnh đã tách nền (rembg)
Ra:   engine/nv3d/<char>_<pose>_<v>.webp + manifest.json

Mỗi biến thể (miệng/mắt) chỉ lấy VÙNG ĐẦU đổi khác rồi dán lên ảnh gốc của dáng đó,
nên thân người không rung khi nhép miệng hay chớp mắt.
"""
import json, os, sys
import numpy as np
from PIL import Image, ImageFilter, ImageOps

ROOT = sys.argv[1] if len(sys.argv) > 1 else 've'
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'nv3d')
SZ = (1024, 1536)
H_CHAR = {'ong': 840, 'be': 672}
# dáng -> (nhân vật, tên ảnh gốc, các biến thể có sẵn, ảnh chuẩn đo chiều cao)
POSES = {
    ('ong', 'noi'): ('O02', ['m1', 'm2', 'm3', 'e']),
    ('ong', 'nghe'): ('O03', ['e']),
    ('ong', 'dung'): ('O01', ['e']),
    ('be', 'noi'): ('B02', ['m1', 'm2', 'm3', 'e']),
    ('be', 'nghe'): ('B03', ['e']),
    ('be', 'nghi'): ('B04', ['e']),
    ('be', 'vui'): ('B01', None),
    ('be', 'buon'): ('B09', None),
}
REF = {'ong': 'O01', 'be': 'B03'}
FLIP = {'be'}                       # ảnh Bin vẽ quay sang phải -> lật để nhìn về phía ông


def load(kind, ten):
    p = os.path.join(ROOT, kind, ten + '.png')
    if not os.path.exists(p) and kind == 'ra':
        p = os.path.join(ROOT, 'ref', ten + '.png')
    im = Image.open(p)
    im = im.convert('RGBA' if kind == 'cat' else 'RGB')
    return im.resize(SZ, Image.LANCZOS) if im.size != SZ else im


def bbox(a, thr=40):
    ys, xs = np.where(np.array(a.getchannel('A')) > thr)
    return xs.min(), ys.min(), xs.max() + 1, ys.max() + 1


def head_patch(base_raw, var_raw, base_cut, var_cut):
    """Dán phần đầu đổi khác của biến thể lên ảnh gốc (mặt nạ mềm)."""
    d = np.abs(np.asarray(base_raw, np.int16) - np.asarray(var_raw, np.int16)).max(axis=2) > 28
    x0, y0, x1, y1 = bbox(base_cut)
    lim = y0 + int((y1 - y0) * 0.32)                     # chỉ xét vùng đầu
    d[lim:] = False
    ys, xs = np.where(d)
    if len(ys) < 50:
        return base_cut
    # vùng chữ nhật quanh chỗ khác biệt, nới rộng rồi làm mềm mép
    pad = 26
    m = np.zeros(d.shape, np.uint8)
    m[max(0, ys.min() - pad):min(lim, ys.max() + pad), max(0, xs.min() - pad):xs.max() + pad] = 255
    mask = Image.fromarray(m).filter(ImageFilter.GaussianBlur(10))
    out = base_cut.copy()
    out.paste(var_cut, (0, 0), mask)
    return out


def main():
    os.makedirs(OUT, exist_ok=True)
    man = {'h': H_CHAR, 'poses': {}}
    scale = {}
    for c, ten in REF.items():
        x0, y0, x1, y1 = bbox(load('cat', ten))
        scale[c] = H_CHAR[c] / (y1 - y0)
    for (c, pose), (src, vars_) in POSES.items():
        if vars_ is None:
            imgs = {'m0': load('cat', src)}
        else:
            b_raw, b_cut = load('ra', src + '_m0'), load('cat', src + '_m0')
            imgs = {'m0': b_cut}
            for v in vars_:
                imgs[v] = head_patch(b_raw, load('ra', '%s_%s' % (src, v)), b_cut, load('cat', '%s_%s' % (src, v)))
        x0, y0, x1, y1 = bbox(imgs['m0'])
        x0, y0, x1, y1 = max(0, x0 - 8), max(0, y0 - 8), min(SZ[0], x1 + 8), y1
        a = np.array(imgs['m0'].getchannel('A'))[y1 - 60:y1] > 100   # tâm bàn chân làm điểm neo
        fx = (np.where(a)[1].mean() if a.any() else (x0 + x1) / 2) - x0
        k = scale[c]
        w, h = round((x1 - x0) * k), round((y1 - y0) * k)
        names = {}
        for v, im in imgs.items():
            im = im.crop((x0, y0, x1, y1)).resize((w, h), Image.LANCZOS)
            if c in FLIP:
                im = ImageOps.mirror(im)
            fn = '%s_%s_%s.webp' % (c, pose, v)
            im.save(os.path.join(OUT, fn), 'WEBP', quality=92, method=6)
            names[v] = fn
        ax = (w - fx * k) if c in FLIP else fx * k
        man['poses']['%s_%s' % (c, pose)] = {'files': names, 'w': w, 'h': h, 'ax': round(ax)}
        print(c, pose, w, h, sorted(names))
    json.dump(man, open(os.path.join(OUT, 'manifest.json'), 'w'), indent=1)


if __name__ == '__main__':
    main()
