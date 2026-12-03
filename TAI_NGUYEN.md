# Tài nguyên: phần nào được dùng, phần nào không

Mã nguồn của dự án dùng giấy phép **MIT** (xem `LICENSE`): ai cũng được dùng, sửa, chia sẻ, kể cả làm thương mại, miễn là giữ dòng ghi tên tác giả.

## ✅ Được dùng theo giấy phép MIT

| Mục | Ghi chú |
|---|---|
| Toàn bộ mã nguồn (`engine/*.py`, `render.py`, `web/`, `.github/workflows/`, …) | |
| `engine/assets/kho/`, `kho_moi/`, `nhanvat/`, `nhanvat_moi/` | Hình minh hoạ vẽ bằng AI cho video vẽ tay |
| `engine/assets/nen/`, `hand*.png`, `hand*.json` | Nền giấy, bàn tay cầm bút |

## ⛔ KHÔNG được dùng (không thuộc giấy phép MIT)

| Mục | Lý do |
|---|---|
| `engine/assets/nhanvat_rieng/` | Ảnh người thật, chỉ dùng cho video của chính họ |
| `engine/assets/truong/` | Ảnh các trường học, bản quyền thuộc các trường |
| `engine/assets/logo.png`, `engine/assets/kho_ngoi/`, `engine/assets/lv/` | Thương hiệu Du Học Hải Dương, Ngói màu Nano One |
| `engine/nv3d/` (ông Tư, bé Bin) và logo NGẪM | Nhân vật và thương hiệu của kênh NGẪM / ngam.blog |

Bạn muốn làm video kiểu ông cháu hay video thương hiệu thì hãy tạo nhân vật và logo của riêng bạn. Mã nguồn dùng được với bất kỳ bộ nhân vật nào có cùng cấu trúc thư mục.

## Thành phần của bên thứ ba (giữ giấy phép gốc)

| Thành phần | Giấy phép |
|---|---|
| Phông chữ Patrick Hand, Montserrat, Lora | SIL Open Font License (file `OFL*.txt` đi kèm) |
| Giọng đọc [VieNeu-TTS](https://github.com/pnnbao97/VieNeu-TTS) v3 Turbo (cài khi chạy) | Apache 2.0 |
| Giọng dự phòng Microsoft (thư viện `edge-tts`) | Dịch vụ của Microsoft, theo điều khoản của Microsoft |
| Ảnh minh hoạ tải từ Pixabay / Pexels khi dựng bản tin | Giấy phép Pixabay / Pexels |

## Học hỏi từ các dự án mã nguồn mở (cảm ơn)

- [lumtekvn/lumreels](https://github.com/lumtekvn/lumreels) (MIT): âm thanh (nhạc nền, nhỏ nhạc khi có lời, chuẩn âm lượng), không khí khung hình.
- [letuandat131/whiteboard-animation-vi](https://github.com/letuandat131/whiteboard-animation-vi) (CC0): tô màu theo từng vùng, tay nhấc bút.
- [BaselAshraf81/celshorts](https://github.com/BaselAshraf81/celshorts) (MIT): lia máy, bảng tự soát lỗi sau khi dựng.
- [Cuongyd196/auto-video-gen](https://github.com/Cuongyd196/auto-video-gen) (MIT): bố cục thẻ con số lớn, so sánh, danh sách cho bản tin.
