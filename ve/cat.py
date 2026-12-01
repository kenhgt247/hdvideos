# Tách nền mọi ảnh nhân vật trong ve/ra và ve/ref -> ve/cat/<ten>.png (giữ nguyên khổ để còn chồng khít)
import os, glob
from rembg import remove, new_session
from PIL import Image
s = new_session('isnet-general-use')
os.makedirs('ve/cat', exist_ok=True)
for f in sorted(glob.glob('ve/ra/*.png') + glob.glob('ve/ref/*.png')):
    ten = os.path.basename(f)[:-4]
    if ten.startswith('N_'): continue
    out = 've/cat/%s.png' % ten
    if os.path.exists(out): continue
    im = Image.open(f).convert('RGB')
    if im.height > 1536: im = im.resize((1024, 1536), Image.LANCZOS)
    remove(im, session=s, alpha_matting=True, alpha_matting_foreground_threshold=235, alpha_matting_background_threshold=20).save(out, optimize=True)
    print('cat', ten)
