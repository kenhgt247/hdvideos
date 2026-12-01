# Tach nen cac khung di bo: ve/di/<nv>/*.jpg -> ve/di_mask/<nv>/*.png
import os, sys
from rembg import new_session, remove
from PIL import Image
ss = new_session('birefnet-general')
for nv in sorted(os.listdir('ve/di')):
    os.makedirs('ve/di_mask/' + nv, exist_ok=True)
    for f in sorted(os.listdir('ve/di/' + nv)):
        out = 've/di_mask/%s/%s.png' % (nv, f[:-4])
        if os.path.exists(out): continue
        remove(Image.open('ve/di/%s/%s' % (nv, f)).convert('RGB'), session=ss, only_mask=True).save(out)
    print('xong', nv, flush=True)

