"""Tính sẵn bản đồ độ sâu cho ảnh nền Video Ngẫm (chạy một lần trên máy có mô hình độ sâu).
Ra: engine/nv3d/sau_doc_<cảnh>.png (xám 8 bit, nửa kích thước ảnh nền; trắng = gần)."""
import glob, os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'engine'))
import numpy as np, cv2
import chieusau as C

D = os.path.join(os.path.dirname(__file__), '..', 'engine', 'nv3d')
if not C.co_mo_hinh():
    sys.exit('Chưa có mô hình độ sâu (engine/models/depth_small.onnx)')
for f in sorted(glob.glob(os.path.join(D, 'nen_doc_*.jpg'))):
    k = os.path.basename(f)[len('nen_doc_'):-4]
    rgb = cv2.cvtColor(cv2.imread(f), cv2.COLOR_BGR2RGB)
    d, ai = C.do_sau_anh(rgb)
    h, w = rgb.shape[:2]
    out = cv2.resize((d * 255).astype(np.uint8), (w // 2, h // 2), interpolation=cv2.INTER_AREA)
    cv2.imwrite(os.path.join(D, 'sau_doc_%s.png' % k), out)
    print(k, rgb.shape, 'AI' if ai else 'uoc luong')
