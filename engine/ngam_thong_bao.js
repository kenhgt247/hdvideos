// Gửi "Câu ngẫm hôm nay" tới những người đã bấm "Nhận câu ngẫm mỗi sáng" trên ngam.blog.
// Khoá thông báo (VAPID) được suy ra từ mã bí mật NGAM_FIREBASE_KEY nên không cần thêm mã bí mật nào.
const crypto = require('crypto');
const webpush = require('web-push');

const DB = 'projects/dh34-441615/databases/ai-studio-a3b851b0-da8c-4601-9177-0474a95dbb56';
const BASE = 'https://firestore.googleapis.com/v1/' + DB;
const b64u = b => Buffer.from(b).toString('base64').replace(/=+$/, '').replace(/\+/g, '-').replace(/\//g, '_');

async function token(sa) {
  const now = Math.floor(Date.now() / 1000);
  const head = b64u(JSON.stringify({ alg: 'RS256', typ: 'JWT' }));
  const body = b64u(JSON.stringify({ iss: sa.client_email, scope: 'https://www.googleapis.com/auth/datastore', aud: 'https://oauth2.googleapis.com/token', iat: now, exp: now + 3600 }));
  const sig = crypto.createSign('RSA-SHA256').update(head + '.' + body).sign(sa.private_key);
  const r = await fetch('https://oauth2.googleapis.com/token', { method: 'POST', headers: { 'content-type': 'application/x-www-form-urlencoded' },
    body: new URLSearchParams({ grant_type: 'urn:ietf:params:oauth:grant-type:jwt-bearer', assertion: head + '.' + body + '.' + b64u(sig) }) });
  const j = await r.json();
  if (!j.access_token) throw new Error('Không lấy được quyền Firebase');
  return j.access_token;
}
const v = x => (x ? x.stringValue ?? x.integerValue ?? x.booleanValue ?? '' : '');
function hash(s) { let h = 2166136261; for (let i = 0; i < s.length; i++) { h ^= s.charCodeAt(i); h = Math.imul(h, 16777619); } return h >>> 0; }

(async () => {
  const raw = process.env.NGAM_FIREBASE_KEY;
  if (!raw) { console.log('Chưa có NGAM_FIREBASE_KEY'); return; }
  const sa = JSON.parse(raw);
  const H = { authorization: 'Bearer ' + await token(sa), 'content-type': 'application/json' };

  // khoá VAPID cố định, suy ra từ khoá dịch vụ
  const ecdh = crypto.createECDH('prime256v1');
  ecdh.setPrivateKey(crypto.createHmac('sha256', sa.private_key).update('ngam-vapid-v1').digest());
  const pub = b64u(ecdh.getPublicKey()), priv = b64u(ecdh.getPrivateKey());
  await fetch(BASE + '/documents/cau_hinh/push?updateMask.fieldPaths=vapidPublic', { method: 'PATCH', headers: H, body: JSON.stringify({ fields: { vapidPublic: { stringValue: pub } } }) });
  console.log('Đã cập nhật khoá công khai thông báo.');
  if (process.env.CHI_KHOA === '1') return;

  // câu ngẫm hôm nay: cùng cách chọn với trang web
  const q = await (await fetch(BASE + '/documents:runQuery', { method: 'POST', headers: H, body: JSON.stringify({ structuredQuery: {
    from: [{ collectionId: 'quotes' }], where: { fieldFilter: { field: { fieldPath: 'isApproved' }, op: 'EQUAL', value: { booleanValue: true } } }, limit: 500 } }) })).json();
  let list = q.filter(x => x.document).map(x => { const g = x.document.fields || {}; return { id: x.document.name.split('/').pop(), content: v(g.content), slug: v(g.slug),
    featured: v(g.isFeatured) === true, reports: +v(g.reportCount) || 0, ok: v(g.reportOk) === true }; });
  list = list.filter(x => !(x.reports >= 3 && !x.ok));
  if (!list.length) { console.log('Chưa có câu nào.'); return; }
  const pool = list.filter(x => x.featured).length >= 3 ? list.filter(x => x.featured) : list;
  pool.sort((a, b) => (a.id < b.id ? -1 : 1));
  const d = new Date(Date.now() + 7 * 3600e3);
  const today = pool[hash(`${d.getUTCFullYear()}-${d.getUTCMonth() + 1}-${d.getUTCDate()}`) % pool.length];
  const payload = JSON.stringify({ title: '🌿 Câu ngẫm hôm nay', body: today.content.slice(0, 180), url: '/quote/' + (today.slug || today.id) });
  console.log('Câu hôm nay:', today.content);

  webpush.setVapidDetails('https://www.ngam.blog', pub, priv);
  const subs = await (await fetch(BASE + '/documents:runQuery', { method: 'POST', headers: H, body: JSON.stringify({ structuredQuery: { from: [{ collectionId: 'push_subs' }], limit: 5000 } }) })).json();
  let ok = 0, gone = 0;
  for (const s of subs.filter(x => x.document)) {
    const g = s.document.fields || {};
    try { await webpush.sendNotification({ endpoint: v(g.endpoint), keys: { p256dh: v(g.p256dh), auth: v(g.auth) } }, payload, { TTL: 6 * 3600 }); ok++; }
    catch (e) {
      if (e.statusCode === 404 || e.statusCode === 410) { gone++; await fetch('https://firestore.googleapis.com/v1/' + s.document.name, { method: 'DELETE', headers: H }); }
      else console.log('Lỗi gửi:', e.statusCode || e.message);
    }
  }
  console.log(`Đã gửi ${ok} thông báo, xoá ${gone} đăng ký hết hạn.`);
})().catch(e => { console.error(e.message); process.exitCode = 1; });
