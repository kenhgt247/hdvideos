// Máy vẽ nhân vật: mỗi dòng vào là JSON {cid, view, expr, opts}, mỗi dòng ra là chuỗi SVG (JSON).
const NV = require('./nv.js');
const NEN = require('./nen.js');
const rl = require('readline').createInterface({ input: process.stdin });
rl.on('line', l => {
  let out;
  try { const q = JSON.parse(l); out = q.nen ? NEN.build(q.nen) : NV.build(q.cid, q.view, q.expr, Object.assign({ uid: 'a_' }, q.opts || {})); }
  catch (e) { out = 'ERR ' + e.message; }
  process.stdout.write(JSON.stringify(out) + '\n');
});
