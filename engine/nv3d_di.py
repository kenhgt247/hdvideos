# -*- coding: utf-8 -*-
"""Dựng chu kỳ đi bộ 2.5D từ video Veo (Gemini) đã tách nền.
Vào: ve/di/<nv>/NN.jpg (khung đã cắt, nhân vật quay sang phải), ve/di_mask/<nv>/NN.png
Ra:  engine/nv3d/di_<nv>_NN.webp + mục "di" trong manifest.json (số khung, điểm neo, tốc độ bước)."""
import json, os, sys
import numpy as np
from PIL import Image

ROOT = sys.argv[1] if len(sys.argv) > 1 else 've'
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'nv3d')
man = json.load(open(os.path.join(OUT, 'manifest.json'), encoding='utf-8'))
RES = man.get('res', 1.0)
man.setdefault('di', {})
for nv in ('ong', 'be'):
    d = os.path.join(ROOT, 'di', nv)
    if not os.path.isdir(os.path.join(ROOT, 'di_mask', nv)):
        print('chưa có mặt nạ', nv); continue
    fs = sorted(f[:-4] for f in os.listdir(d) if f.endswith('.jpg'))
    ims, ms = [], []
    for f in fs:
        ims.append(Image.open(os.path.join(d, f + '.jpg')).convert('RGB'))
        m = np.asarray(Image.open(os.path.join(ROOT, 'di_mask', nv, f + '.png')).convert('L'), np.float32) / 255
        ms.append(np.clip((m - 0.08) / 0.84, 0, 1))
    M = np.array(ms)
    on = M > 0.5
    ys, xs = np.where(on.any(0))
    x0, x1, y0, y1 = xs.min(), xs.max() + 1, ys.min(), ys.max() + 1
    hs = [np.where(o.any(1))[0] for o in on]
    hpx = np.median([h.max() - h.min() for h in hs])                     # chiều cao người (đỉnh đầu -> chân)
    # bước chân: độ dãn hai bàn chân ở dải đáy; quãng đường mỗi chu kỳ = 2 bước
    ext = []
    for o in on:
        b = o[y1 - 28:y1]
        c = np.where(b.any(0))[0]
        ext.append(c.max() - c.min() if len(c) else 0)
    step = max(ext) - min(ext)
    cxs = [np.where(o[y0:y1].any(0))[0].mean() for o in on]
    k = man['h'][nv] * RES / hpx
    w, h = round((x1 - x0) * k), round((y1 - y0) * k)
    files = []
    for i, (im, m) in enumerate(zip(ims, ms)):
        rgba = im.copy(); rgba.putalpha(Image.fromarray((m * 255).astype(np.uint8)))
        rgba = rgba.crop((x0, y0, x1, y1)).resize((w, h), Image.LANCZOS)
        fn = 'di_%s_%02d.webp' % (nv, i)
        rgba.save(os.path.join(OUT, fn), 'WEBP', quality=88, method=6)
        files.append(fn)
    ax = (np.median(cxs) - x0) * k
    # tốc độ (px ở tỉ lệ chuẩn, k=1) cho mỗi khung: 2 bước / số khung
    man['di'][nv] = {'files': files, 'w': round(w / RES), 'h': round(h / RES), 'ax': round(ax / RES), 'fps': 24,
                     'v': round(2 * step * k / RES / len(files), 3)}
    print(nv, len(files), 'khung', w, h, 'bước', step, 'tốc độ/khung', man['di'][nv]['v'])
json.dump(man, open(os.path.join(OUT, 'manifest.json'), 'w'), indent=1, ensure_ascii=False)
