// Đăng câu triết lý của video Ngẫm lên ngam.blog (Firestore) kèm link video.
// Chạy trên máy dựng sau khi video đã đưa lên GitHub Release.
// Cần mã bí mật NGAM_FIREBASE_KEY (nội dung file JSON "service account" của dự án Firebase).
// Dùng: node engine/dang_ngam.js job.json out/info.json <job_id>
const fs = require('fs');
const crypto = require('crypto');

const DB = 'projects/dh34-441615/databases/ai-studio-a3b851b0-da8c-4601-9177-0474a95dbb56';
const REPO = 'kenhgt247/hdvideos';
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
  if (!j.access_token) throw new Error('Không lấy được quyền Firebase: ' + JSON.stringify(j).slice(0, 300));
  return j.access_token;
}

function slugify(s) {
  return s.normalize('NFD').replace(/[̀-ͯ]/g, '').replace(/đ/g, 'd').replace(/Đ/g, 'D').toLowerCase()
    .replace(/[^a-z0-9]+/g, '-').replace(/^-+|-+$/g, '').slice(0, 50).replace(/-+$/, '');
}

const val = v => typeof v === 'boolean' ? { booleanValue: v } : typeof v === 'number' ? { integerValue: String(Math.round(v)) }
  : Array.isArray(v) ? { arrayValue: { values: v.map(val) } } : { stringValue: String(v) };

(async () => {
  const [jobPath, infoPath, jobId] = process.argv.slice(2);
  const job = JSON.parse(fs.readFileSync(jobPath, 'utf8'));
  const info = JSON.parse(fs.readFileSync(infoPath, 'utf8'));
  const ng = job.ngam || {};
  if (job.kind !== 'ngam' || !info.ok || ng.dang_ngam === false) { console.log('Không đăng lên ngam (không phải video Ngẫm đã xong hoặc đã tắt).'); return; }
  const raw = process.env.NGAM_FIREBASE_KEY;
  if (!raw) { console.log('Chưa có mã bí mật NGAM_FIREBASE_KEY, bỏ qua đăng ngam.'); return; }
  const cau = String(ng.cau || ng.ket || '').trim();
  if (cau.length < 5) { console.log('Không có câu để đăng.'); return; }
  const sa = JSON.parse(raw);
  const tok = await token(sa);
  const H = { authorization: 'Bearer ' + tok, 'content-type': 'application/json' };
  const base = 'https://firestore.googleapis.com/v1/' + DB;

  // Câu này đã có trên ngam chưa? (tránh đăng trùng khi dựng lại)
  const q = await fetch(base + '/documents:runQuery', { method: 'POST', headers: H, body: JSON.stringify({ structuredQuery: {
    from: [{ collectionId: 'quotes' }], where: { fieldFilter: { field: { fieldPath: 'content' }, op: 'EQUAL', value: { stringValue: cau } } }, limit: 1 } }) });
  const found = (await q.json()).filter(x => x.document);
  const PROXY = 'https://hdv.buivanbac.workers.dev/ngam-v';   // phát được trên iPhone (đúng loại video, hỗ trợ tua)
  const video = `${PROXY}/job-${jobId}/${encodeURIComponent(info.file || 'video.mp4')}`;
  const thumb = fs.existsSync('out/bia.jpg') ? `${PROXY}/job-${jobId}/bia.jpg` : '';
  if (found.length) {
    const name = found[0].document.name;
    await fetch('https://firestore.googleapis.com/v1/' + name + '?updateMask.fieldPaths=videoUrl&updateMask.fieldPaths=thumbUrl', { method: 'PATCH', headers: H,
      body: JSON.stringify({ fields: { videoUrl: val(video), thumbUrl: val(thumb) } }) });
    console.log('Câu đã có trên ngam, chỉ cập nhật link video.');
    return;
  }
  const cat = CATS.includes(ng.chu_de) ? ng.chu_de : 'Ngẫm sự đời';
  const mood = MOODS.includes(ng.tam_trang) ? ng.tam_trang : 'Sâu sắc';
  const slug = slugify(cau) + '-' + String(Date.now()).slice(-6);
  const doc = { content: cau, author: 'NGẪM', authorId: '', authorDisplayName: 'NGẪM', authorPhotoURL: '',
    category: cat, mood, tags: ['video'], isApproved: true, isFeatured: false, createdAt: Date.now(), views: 0, likes: 0, reportCount: 0,
    backgroundType: 'gradient', color: '', imageUrl: '', textColor: '', fontFamily: 'font-serif', audioUrl: '', videoUrl: video, thumbUrl: thumb, slug };
  const fields = {}; for (const k in doc) fields[k] = val(doc[k]);
  const r = await fetch(base + '/documents/quotes', { method: 'POST', headers: H, body: JSON.stringify({ fields }) });
  if (!r.ok) throw new Error('Firestore lỗi ' + r.status + ': ' + (await r.text()).slice(0, 300));
  console.log('Đã đăng lên ngam: https://www.ngam.blog/quote/' + slug);
  fs.writeFileSync('out/ngam_link.txt', 'https://www.ngam.blog/quote/' + slug);
})().catch(e => { console.error('Đăng ngam lỗi:', e.message); process.exitCode = 0; });
