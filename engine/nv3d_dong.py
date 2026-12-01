# -*- coding: utf-8 -*-
"""Dựng thư viện động tác 2.5D từ các đoạn video AI (Gemini/CapCut) đã tách nền.
Vào: ve/dong/<nv>_<tên>/NNN.jpg (nhân vật quay sang phải, bắt đầu ở dáng đứng gốc), ve/dong_mask/<nv>_<tên>/NNN.png
Ra:  engine/nv3d/dong_<nv>_<tên>_NNN.webp + mục "dong" trong manifest.json.

Mọi đoạn được căn cùng cỡ (chiều cao người ở khung đầu = chiều cao chuẩn) và cùng điểm neo chân,
nên chuyển từ đoạn này sang đoạn khác không bị nhảy."""
import json, os, sys
import numpy as np
from PIL import Image

ROOT = sys.argv[1] if len(sys.argv) > 1 else 've'
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'nv3d')
RES = 1.25                     # độ phân giải lưu (so với chiều cao chuẩn), đủ nét cả khi quay cận
FPS = 12
# Đoạn kết thúc chưa về dáng gốc: phát tới giữa rồi tua ngược (pp = tỉ lệ điểm quay đầu)
PP = {'be_nghi': 0.55, 'be_buon': 0.5}

man = json.load(open(os.path.join(OUT, 'manifest.json'), encoding='utf-8'))
for f in os.listdir(OUT):
    if f.startswith('dong_'):
        os.remove(os.path.join(OUT, f))
man['dong'] = {}
for ten in sorted(os.listdir(os.path.join(ROOT, 'dong'))):
    md = os.path.join(ROOT, 'dong_mask', ten)
    if not os.path.isdir(md):
        print('chưa có mặt nạ', ten); continue
    nv = ten.split('_')[0]
    fs = sorted(f[:-4] for f in os.listdir(os.path.join(ROOT, 'dong', ten)) if f.endswith('.jpg'))
    fs = [f for f in fs if os.path.exists(os.path.join(md, f + '.png'))]
    ims, ms = [], []
    for f in fs:
        im = Image.open(os.path.join(ROOT, 'dong', ten, f + '.jpg')).convert('RGB')
        m = np.asarray(Image.open(os.path.join(md, f + '.png')).convert('L').resize(im.size), np.float32) / 255
        m = np.clip((m - 0.08) / 0.84, 0, 1)
        H, W = m.shape
        m[:int(H * 0.06), :int(W * 0.24)] = 0                 # chữ "CapCut AI" ở góc trên trái
        ims.append(im); ms.append(m)
    M = np.array(ms) > 0.5
    # chỉ giữ khối lớn nhất (bỏ đốm lẻ do nền đổi màu)
    ys, xs = np.where(M.any(0))
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    r0 = np.where(M[0].any(1))[0]
    hpx = r0.max() - r0.min()                                 # chiều cao người ở khung đầu (dáng gốc)
    foot = M[0][r0.max() - max(4, int(hpx * 0.04)):r0.max() + 1]
    fx = np.where(foot.any(0))[0].mean()
    k = man['h'][nv] * RES / hpx
    w, h = round((x1 - x0) * k), round((y1 - y0) * k)
    files = []
    for i, (im, m) in enumerate(zip(ims, ms)):
        rgba = im.copy(); rgba.putalpha(Image.fromarray((m * 255).astype(np.uint8)))
        rgba = rgba.crop((x0, y0, x1, y1)).resize((w, h), Image.LANCZOS)
        fn = 'dong_%s_%03d.webp' % (ten, i)
        rgba.save(os.path.join(OUT, fn), 'WEBP', quality=84, method=6)
        files.append(fn)
    n = len(files)
    seq = list(range(n))
    if ten in PP:
        p = int(n * PP[ten]); seq = list(range(p + 1)) + list(range(p - 1, -1, -1))
    man['dong'][ten] = {'files': files, 'seq': seq, 'fps': FPS, 'w': round(w / RES), 'h': round(h / RES),
                        'ax': round((fx - x0) * k / RES), 'by': round((r0.max() + 1 - y0) * k / RES)}
    print(ten, n, 'khung', round(len(seq) / FPS, 1), 'giây', w, h)
man['dong_res'] = RES
json.dump(man, open(os.path.join(OUT, 'manifest.json'), 'w'), indent=1, ensure_ascii=False)
