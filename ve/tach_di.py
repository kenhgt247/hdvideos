# Tach nen cac khung di bo: ve/di/<nv>/*.jpg -> ve/di_mask/<nv>/*.png
import os, sys
from rembg import new_session, remove
from PIL import Image
ss = new_session('birefnet-general')
import glob
for goc in ('di', 'dong'):
  if not os.path.isdir('ve/' + goc): continue
  for nv in sorted(os.listdir('ve/' + goc)):
    os.makedirs('ve/%s_mask/%s' % (goc, nv), exist_ok=True)
    for f in sorted(os.listdir('ve/%s/%s' % (goc, nv))):
        out = 've/%s_mask/%s/%s.png' % (goc, nv, f[:-4])
        if os.path.exists(out): continue
        remove(Image.open('ve/%s/%s/%s' % (goc, nv, f)).convert('RGB'), session=ss, only_mask=True).save(out)
    print('xong', goc, nv, flush=True)

