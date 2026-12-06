// Mỗi ngày AI tự nghĩ câu ngẫm và đăng thẳng lên ngam.blog (không kèm video).
// Gọi bởi workflow ngam-tu-dang.yml (máy hẹn giờ Cloudflare bấm chạy theo giờ đặt trên trang web).
// Cần: HDV_PASS (mật khẩu quản lý trang web), NGAM_FIREBASE_KEY (khoá dịch vụ Firebase); HDV_URL tuỳ chọn.
// Tuỳ chọn: FB_PAGE_ID + FB_PAGE_TOKEN để đăng thêm lên Trang Facebook.
const crypto = require('crypto');

const WEB = (process.env.HDV_URL || 'https://hdv.buivanbac.workers.dev').replace(/\/+$/, '');
const DB = 'projects/dh34-441615/databases/ai-studio-a3b851b0-da8c-4601-9177-0474a95dbb56';
const CATS = ['Châm ngôn cuộc sống', 'Bài học cuộc sống', 'Ngẫm sự đời', 'Trưởng thành', 'Cô đơn', 'Buông bỏ', 'Cố gắng', 'Động lực',
  'Thức tỉnh', 'Chữa lành', 'Tình người', 'Tiền bạc và giá trị', 'Im lặng', 'Nhân quả', 'Bình yên'];
const MOODS = ['Trầm lắng', 'Tích cực', 'Buồn', 'Bình yên', 'Sâu sắc', 'Động lực', 'Ngẫm sự đời'];

const b64u = b => Buffer.from(b).toString('base64').replace(/=+$/, '').replace(/\+/g, '-').replace(/\//g, '_');
async function token(sa) {
  const now = Math.floor(Date.now() / 1000);
  const head = b64u(JSON.stringify({ alg: 'RS256', typ: 'JWT' }));
  const body = b64u(JSON.stringify({ iss: sa.client_email, scope: 'https://www.googleapis.com/auth/datastore',
    aud: 'https://oauth2.googleapis.com/token', iat: now, exp: now + 3600 }));
  const sig = crypto.createSign('RSA-SHA256').update(head + '.' + body).sign(sa.private_key);
  const r = await fetch('https://oauth2.googleapis.com/token', { method: 'POST', headers: { 'content-type': 'application/x-www-form-urlencoded' },
    body: new URLSearchParams({ grant_type: 'urn:ietf:params:oauth:grant-type:jwt-bearer', assertion: head + '.' + body + '.' + b64u(sig) }) });
  const j = await r.json();
  if (!j.access_token) throw new Error('Không lấy được quyền Firebase');
  return j.access_token;
}
const slugify = s => s.normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/đ/g, 'd').replace(/Đ/g, 'D').toLowerCase()
  .replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 50).replace(/-+$/, '');
const val = v => typeof v === 'boolean' ? { booleanValue: v } : typeof v === 'number' ? { integerValue: String(Math.round(v)) }
  : Array.isArray(v) ? { arrayValue: { values: v.map(val) } } : { stringValue: String(v) };
// chủ đề / tâm trạng AI ghi tự do -> nhãn có sẵn trên ngam (gần đúng theo chữ)
const khop = (x, L, mac) => {
  const n = s => String(s || '').toLowerCase();
  return L.find(c => n(x) === n(c)) || L.find(c => n(x).includes(n(c)) || n(c).includes(n(x))) || mac;
};

(async () => {
  const pw = (process.env.HDV_PASS || '').trim(), raw = process.env.NGAM_FIREBASE_KEY;
  if (!pw || !raw) throw new Error('Thiếu HDV_PASS hoặc NGAM_FIREBASE_KEY trong GitHub Secrets');
  // 1) đăng nhập trang web làm video
  const lg = await fetch(WEB + '/api/login', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ password: pw }) });
  if (!lg.ok) throw new Error('Không đăng nhập được trang web: ' + lg.status);
  const cookie = (lg.headers.getSetCookie ? lg.headers.getSetCookie() : [lg.headers.get('set-cookie') || '']).map(c => c.split(';')[0]).join('; ');
  // 2) AI nghĩ + biên tập + chấm điểm + chống trùng nghĩa với kho (thử lại nếu Gemini đang bận)
  let items = [];
  for (let lan = 0; lan < 3 && !items.length; lan++) {
    const r = await fetch(WEB + '/api/ngam/sangtac', { method: 'POST', headers: { 'content-type': 'application/json', cookie },
      body: JSON.stringify({ so: 5, do_dai: 'ngan', phong_cach: 'doi_thuong' }) });   // giọng đời thường kiểu stt, dễ chia sẻ
    const j = await r.json().catch(() => ({}));
    if (r.ok) items = (j.items || []).filter(x => x.cau);
    else { console.log('Lần', lan + 1, 'AI chưa nghĩ được:', j.error || r.status); await new Promise(ok => setTimeout(ok, 60000)); }
  }
  if (!items.length) throw new Error('AI không nghĩ được câu nào');
  // 3) bỏ câu đã có trên ngam, chọn câu điểm cao nhất
  const sa = JSON.parse(raw), tok = await token(sa);
  const H = { authorization: 'Bearer ' + tok, 'content-type': 'application/json' };
  const base = 'https://firestore.googleapis.com/v1/' + DB;
  let pick = null;
  for (const x of items.sort((a, b) => b.diem - a.diem)) {
    const q = await fetch(base + '/documents:runQuery', { method: 'POST', headers: H, body: JSON.stringify({ structuredQuery: {
      from: [{ collectionId: 'quotes' }], where: { fieldFilter: { field: { fieldPath: 'content' }, op: 'EQUAL', value: { stringValue: x.cau } } }, limit: 1 } }) });
    if (!(await q.json()).some(d => d.document)) { pick = x; break; }
  }
  if (!pick) throw new Error('Các câu AI nghĩ đều đã có trên ngam');
  // 4) đăng
  const slug = slugify(pick.cau) + '-' + String(Date.now()).slice(-6);
  const doc = { content: pick.cau, author: 'NGẪM', authorId: '', authorDisplayName: 'NGẪM', authorPhotoURL: '',
    category: khop(pick.chu_de, CATS, 'Ngẫm sự đời'), mood: khop(pick.tam_trang, MOODS, 'Sâu sắc'), tags: ['ngam-moi-ngay'],
    isApproved: true, isFeatured: false, createdAt: Date.now(), views: 0, likes: 0, reportCount: 0,
    backgroundType: 'gradient', color: '',   // ngam tự chọn ảnh phong cảnh theo câu
    imageUrl: '', textColor: '', fontFamily: 'font-serif',
    audioUrl: '', videoUrl: '', thumbUrl: '', slug };
  const fields = {}; for (const k in doc) fields[k] = val(doc[k]);
  const r = await fetch(base + '/documents/quotes', { method: 'POST', headers: H, body: JSON.stringify({ fields }) });
  if (!r.ok) throw new Error('Firestore lỗi ' + r.status + ': ' + (await r.text()).slice(0, 300));
  console.log(`Đã đăng (${pick.diem}/10): "${pick.cau}"\nhttps://www.ngam.blog/quote/${slug}`);
  // 5) Đăng lên Trang Facebook (nếu đã cài FB_PAGE_ID + FB_PAGE_TOKEN trong GitHub Secrets)
  const fbId = (process.env.FB_PAGE_ID || '').trim(), fbTok = (process.env.FB_PAGE_TOKEN || '').trim();
  if (fbId && fbTok) {
    const link = 'https://www.ngam.blog/quote/' + slug;
    const fr = await fetch(`https://graph.facebook.com/${encodeURIComponent(fbId)}/feed`, { method: 'POST',
      body: new URLSearchParams({ message: pick.cau + '\n\n📖 Thêm nhiều câu ngẫm mỗi ngày: ngam.blog', link, access_token: fbTok }) });
    const fj = await fr.json().catch(() => ({}));
    if (fr.ok && fj.id) console.log('Đã đăng lên Facebook:', fj.id);
    else console.log('Đăng Facebook lỗi:', fr.status, JSON.stringify(fj.error || fj).slice(0, 300));
  } else console.log('Chưa cài Trang Facebook (FB_PAGE_ID, FB_PAGE_TOKEN), bỏ qua.');
})().catch(e => { console.error('Tự đăng câu ngẫm lỗi:', e.message); process.exitCode = 1; });
