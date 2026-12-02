// Chạy một lần: đếm câu ngẫm và tạo chỉ mục Firestore (isApproved + createdAt mới nhất) cho ngam.blog.
const crypto = require('crypto');
const PROJ = 'dh34-441615';
const DB = 'projects/' + PROJ + '/databases/ai-studio-a3b851b0-da8c-4601-9177-0474a95dbb56';
const b64u = s => Buffer.from(s).toString('base64').replace(/=/g, '').replace(/\+/g, '-').replace(/\//g, '_');
async function token(sa) {
  const now = Math.floor(Date.now() / 1000);
  const head = b64u(JSON.stringify({ alg: 'RS256', typ: 'JWT' }));
  const body = b64u(JSON.stringify({ iss: sa.client_email, scope: 'https://www.googleapis.com/auth/cloud-platform https://www.googleapis.com/auth/datastore',
    aud: 'https://oauth2.googleapis.com/token', iat: now, exp: now + 3600 }));
  const sig = crypto.createSign('RSA-SHA256').update(head + '.' + body).sign(sa.private_key).toString('base64').replace(/=/g, '').replace(/\+/g, '-').replace(/\//g, '_');
  const r = await fetch('https://oauth2.googleapis.com/token', { method: 'POST', headers: { 'content-type': 'application/x-www-form-urlencoded' },
    body: 'grant_type=urn%3Aietf%3Aparams%3Aoauth%3Agrant-type%3Ajwt-bearer&assertion=' + head + '.' + body + '.' + sig });
  const j = await r.json();
  if (!j.access_token) throw new Error('Không lấy được quyền: ' + JSON.stringify(j).slice(0, 200));
  return j.access_token;
}
(async () => {
  const sa = JSON.parse(process.env.NGAM_FIREBASE_KEY);
  const tok = await token(sa);
  const H = { authorization: 'Bearer ' + tok, 'content-type': 'application/json' };
  const base = 'https://firestore.googleapis.com/v1/' + DB;
  // 1) đếm câu
  for (const [ten, where] of [['tat_ca', null], ['da_duyet', { fieldFilter: { field: { fieldPath: 'isApproved' }, op: 'EQUAL', value: { booleanValue: true } } }]]) {
    const q = { structuredAggregationQuery: { structuredQuery: Object.assign({ from: [{ collectionId: 'quotes' }] }, where ? { where } : {}),
      aggregations: [{ alias: 'n', count: {} }] } };
    const r = await fetch(base + '/documents:runAggregationQuery', { method: 'POST', headers: H, body: JSON.stringify(q) });
    const j = await r.json();
    console.log('SO_CAU', ten, JSON.stringify(j).match(/"integerValue":"(\d+)"/)?.[1] || JSON.stringify(j).slice(0, 200));
  }
  // 2) tạo chỉ mục
  const idx = { queryScope: 'COLLECTION', fields: [{ fieldPath: 'isApproved', order: 'ASCENDING' }, { fieldPath: 'createdAt', order: 'DESCENDING' }] };
  const r = await fetch(base + '/collectionGroups/quotes/indexes', { method: 'POST', headers: H, body: JSON.stringify(idx) });
  const t = await r.text();
  console.log('TAO_CHI_MUC', r.status, t.slice(0, 400));
  const l = await fetch(base + '/collectionGroups/quotes/indexes', { headers: H });
  const lj = await l.json();
  for (const i of lj.indexes || []) console.log('CHI_MUC', i.state, (i.fields || []).map(f => f.fieldPath + ':' + (f.order || f.arrayConfig)).join(', '));
  if (!lj.indexes) console.log('DS_CHI_MUC', l.status, JSON.stringify(lj).slice(0, 300));
})().catch(e => { console.log('LOI', e.message); process.exit(1); });
