# Tach nen mot dong tac: ve/dong/<ten>/*.jpg -> ve/dong_mask/<ten>/*.png
import os, sys
from rembg import new_session, remove
from PIL import Image
ten = sys.argv[1]
ss = new_session('birefnet-general')
os.makedirs('ve/dong_mask/' + ten, exist_ok=True)
for f in sorted(os.listdir('ve/dong/' + ten)):
    out = 've/dong_mask/%s/%s.png' % (ten, f[:-4])
    if not os.path.exists(out):
        remove(Image.open('ve/dong/%s/%s' % (ten, f)).convert('RGB'), session=ss, only_mask=True).save(out)
print('xong', ten)
