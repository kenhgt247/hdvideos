# Tach nen: tao mat na (alpha) cho moi anh trong ve/ref -> ve/mask
import os, sys
from rembg import new_session, remove
from PIL import Image
os.makedirs('ve/mask', exist_ok=True)
ss = new_session(sys.argv[1] if len(sys.argv) > 1 else 'birefnet-general')
for f in sorted(os.listdir('ve/ref')):
    out = 've/mask/' + f
    if os.path.exists(out): continue
    m = remove(Image.open('ve/ref/' + f).convert('RGB'), session=ss, only_mask=True)
    m.save(out); print('mask', f, flush=True)
