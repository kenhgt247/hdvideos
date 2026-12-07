# HDVideos: làm video vẽ tay, bản tin, video "ngẫm" bằng điện thoại, miễn phí

> ⭐ **Thấy hữu ích? Tặng dự án một ngôi sao nhé!** Bấm nút **Star** ở góc trên bên phải trang này. Chỉ mất 2 giây, giúp nhiều người biết đến công cụ hơn và là động lực để mình làm tiếp tính năng mới. Cảm ơn bạn! 🙏

Mở một trang web trên điện thoại, dán kịch bản, bấm **Tạo video**, vài phút sau nhận video dọc 9:16 (hoặc ngang 16:9) có giọng đọc tiếng Việt, nhạc nền, phụ đề. Không cần máy tính mạnh, không cần biết dựng phim.

Dự án do một người không phải lập trình viên làm cùng AI cho trung tâm du học của mình, nay chia sẻ **mã nguồn mở theo giấy phép MIT** để ai cũng dùng được.

## Làm được những video gì

**1. Video vẽ tay (whiteboard)**
- Bàn tay cầm bút vẽ từng nét hình minh hoạ theo lời đọc, rồi tô màu từng vùng như người thật (nhân vật trước, nền sau; tay nhấc bút khi chuyển vùng).
- Tự chọn hình trong kho theo nội dung câu; tải thêm hình của bạn, máy tự tách nền.

**2. Bản tin / điểm tin**
- Dán nội dung (hoặc link bài báo) thành video tin có tiêu đề, thanh chữ chạy, ảnh minh hoạ, luôn ghi nguồn.
- Máy tự đọc câu tin để bật thẻ đồ hoạ: **con số lớn** đếm tăng dần, **so sánh trước/nay** có mũi tên và % thay đổi, **mục lục** đầu bản tin. Không cần AI.

**3. Video "Ngẫm": hai nhân vật trò chuyện (2.5D)**
- Hai nhân vật 3D hoạt hình (rối 2.5D: đổi khẩu hình, dáng, đi bộ) nói chuyện rồi chốt bằng một câu ngẫm.
- Camera trôi chậm, lia máy khi đổi góc, lá rơi/bụi nắng/đom đóm theo cảnh, tia nắng, hạt phim; câu kết hiện từ nhoè sang rõ, từ đắt nhất sáng vàng.
- Sau khi dựng, máy **tự soát lỗi**: tốc độ nói, nhịp đổi cảnh, phụ đề che mặt, khung hình đứng im, đã đọc hết câu chưa.
- Kịch bản: tự viết, hoặc chép câu lệnh sẵn sang ChatGPT (miễn phí) rồi dán kết quả lại.

**Chung cho mọi loại:** giọng đọc tiếng Việt [VieNeu-TTS](https://github.com/pnnbao97/VieNeu-TTS) (dự phòng giọng Microsoft), nhạc nền tự nhỏ đi khi có lời, âm lượng chuẩn mạng xã hội (-14 LUFS), video lưu ở mục *Releases* (tự xoá sau 60 ngày).

## Chi phí

| Phần | Chi phí |
|---|---|
| Máy dựng video (GitHub Actions) | **Miễn phí** với kho công khai |
| Trang web điều khiển (Cloudflare Workers) | **Miễn phí** (gói Free) |
| Giọng đọc VieNeu-TTS | **Miễn phí**, chạy ngay trên máy dựng |
| Ảnh minh hoạ bản tin (Pixabay, Pexels) | Miễn phí, cần đăng ký lấy khoá |
| AI tự viết kịch bản (Gemini / Claude) | **Tuỳ chọn, có thể tốn tiền** theo giá của Google/Anthropic. Không muốn tốn: dùng nút chép câu lệnh sang ChatGPT bản miễn phí |

## Cài đặt (khoảng 20 phút, làm trên trình duyệt)

1. **Fork** kho này về tài khoản GitHub của bạn (nút *Fork* góc trên). Vào tab *Actions* của bản fork, bấm bật Actions.
2. Mở `web/wrangler.toml`, sửa dòng `REPO = "kenhgt247/hdvideos"` thành `REPO = "<tên-bạn>/hdvideos"`.
3. Tạo 2 mã:
   - **GitHub**: Settings → Developer settings → *Fine-grained tokens*, chỉ chọn kho hdvideos của bạn, quyền *Actions* và *Contents* = Read and write.
   - **Cloudflare** (đăng ký miễn phí): My Profile → API Tokens → dùng mẫu *Edit Cloudflare Workers*.
4. Vào kho của bạn → *Settings → Secrets and variables → Actions* → thêm các mã ở bảng dưới.
5. Vào *Actions → Dang trang web → Run workflow*. Xong sẽ có trang web dạng `https://hdv.<tên-bạn>.workers.dev`. Mở trên điện thoại, nhập mật khẩu, bắt đầu làm video.

### Mã bí mật

| Tên | Bắt buộc? | Là gì |
|---|---|---|
| `GH_PAT` | ✅ | Mã GitHub ở bước 3 |
| `CF_API_TOKEN` | ✅ | Mã Cloudflare ở bước 3 |
| `APP_PASSWORD` | ✅ | Mật khẩu để vào trang web (bạn tự đặt) |
| `ADMIN_PASSWORD` | | Mật khẩu quản trị (cài đặt, thống kê) |
| `PIXABAY_KEY`, `PEXELS_KEY` | | Ảnh minh hoạ cho bản tin |
| `TG_TOKEN` | | Bot Telegram cho phần tự động (gửi tin, thông báo) |
| `GEMINI_KEY`, `CLAUDE_KEY` | | AI tự viết kịch bản (tốn phí theo nhà cung cấp) |
| `SUPADATA_KEY` | | Lấy phụ đề video YouTube làm tư liệu |
| `NGAM_FIREBASE_KEY` | | Chỉ dùng để tự đăng câu ngẫm lên ngam.blog, người khác không cần |

⚠️ Chỉ cất mã trong *GitHub Secrets*, **không** dán vào mã nguồn hay gửi cho ai. Kho công khai thì video trong mục *Releases* cũng công khai: đừng làm video có thông tin riêng tư.

## Cấu trúc

- `engine/`: bộ máy dựng: `engine.py` (vẽ tay), `stroke.py` (dò nét, tô màu), `bantin.py` + `tintuc.py` + `the_tin.py` (bản tin), `ngam.py` + `khongkhi.py` (video Ngẫm), `amthanh.py` (âm thanh)
- `render.py`: dựng 1 video trên máy GitHub
- `process_uploads.py`: tách nền ảnh tải lên
- `web/`: trang web điều khiển (Cloudflare Worker)
- `.github/workflows/`: dựng video, xử lý ảnh, đăng web, dọn video cũ

## Giấy phép

Mã nguồn: **MIT** (`LICENSE`). Một số ảnh và thương hiệu **không** thuộc giấy phép này (ảnh người thật, ảnh trường học, logo, nhân vật ông Tư và bé Bin của kênh NGẪM). Chi tiết và lời cảm ơn các dự án đã học hỏi: xem [`TAI_NGUYEN.md`](TAI_NGUYEN.md).

Chạy thử video Ngẫm nhân vật 3D: kênh [ngam.blog](https://ngam.blog).

---

💛 Nếu HDVideos giúp bạn bớt được chút việc, hãy **tặng ⭐ Star** và chia sẻ cho người đang cần làm video. Gặp khó khi cài đặt, cứ mở mục *Issues* hỏi, mình sẽ hỗ trợ.
