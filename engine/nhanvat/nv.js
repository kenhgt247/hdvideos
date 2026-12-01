/* Hệ thống nhân vật hoạt hình vẽ bằng code: Cậu bé (Bin) & Ông lão (Ông Tư)
   Mọi bộ phận là path SVG (Bézier), có id + điểm neo (data-anchor) để điều khiển chuyển động sau này.
   build(charId, view, expr, opts) -> chuỗi <svg>. Dùng được trong trình duyệt và Node. */
(function (root) {
  'use strict';
  const INK = '#3B2A22';

  // ---------------------------------------------------------------- tiện ích màu
  function hex2rgb(h) { h = h.replace('#', ''); return [0, 2, 4].map(i => parseInt(h.substr(i, 2), 16)); }
  function rgb2hex(r) { return '#' + r.map(v => Math.max(0, Math.min(255, Math.round(v))).toString(16).padStart(2, '0')).join(''); }
  function shade(h, k) { const c = hex2rgb(h); return rgb2hex(c.map(v => k < 0 ? v * (1 + k) : v + (255 - v) * k)); }
  const f = n => (Math.round(n * 10) / 10);
  function P(strs, ...vals) { return strs.reduce((a, s, i) => a + s + (i < vals.length ? (typeof vals[i] === 'number' ? f(vals[i]) : vals[i]) : ''), ''); }

  // ---------------------------------------------------------------- nhân vật
  const CHARS = {
    be: {
      ten: 'Cậu bé Bin', skin: '#F7D2B0', hair: '#2A1C16', hairHi: '#5A4033', shirt: '#F4A53A', pants: '#3D6BA6',
      shoe: '#FFFFFF', shoeAcc: '#E8613C', eyes: '#5A361F', brow: '#2A1C16'
    },
    ong: {
      ten: 'Ông Tư', skin: '#EDC09A', hair: '#ECEAE4', hairHi: '#FFFFFF', shirt: '#C9A47C', pants: '#4A4A54',
      shoe: '#7A5434', shoeAcc: '#5C3D24', eyes: '#4A3020', brow: '#F0EEE8', glasses: '#8A6A44', cane: '#7B5230'
    }
  };
  const SHIRTS = ['#F4A53A', '#E25D4E', '#4FA3D8', '#59B36B', '#9B6FC4', '#C9A47C', '#F2F0EA', '#5F7A8C'];

  // ---------------------------------------------------------------- biểu cảm
  // eo: độ mở mắt (0 nhắm, 1 bình thường), smile: mắt cười cong; bi/bo: nâng đầu trong/ngoài lông mày; m: kiểu miệng
  const EXPR = {
    binh_thuong: { ten: 'Bình thường', eo: 1, bi: 0, bo: 0, m: 'thuong', blush: .35 },
    vui_ve: { ten: 'Vui vẻ', eo: .8, bi: 2, bo: 3, m: 'cuoi', blush: .6, lid: .15 },
    cuoi_lon: { ten: 'Cười lớn', eo: 0, smile: 1, bi: 5, bo: 4, m: 'cuoi_to', blush: .8 },
    buon_ba: { ten: 'Buồn bã', eo: .78, bi: 7, bo: -4, m: 'buon', blush: .2, look: [0, 4] },
    khoc: { ten: 'Khóc', eo: .45, bi: 9, bo: -5, m: 'khoc', blush: .7, tears: 1, look: [0, 3] },
    tuc_gian: { ten: 'Tức giận', eo: .72, bi: -8, bo: 4, m: 'gian', blush: .5, angry: 1 },
    ngac_nhien: { ten: 'Ngạc nhiên', eo: 1.25, bi: 10, bo: 10, m: 'o', blush: .3, pupil: .78 },
    so_hai: { ten: 'Sợ hãi', eo: 1.2, bi: 9, bo: 2, m: 'so', blush: 0, pupil: .6, sweat: 1, pale: 1 },
    suy_nghi: { ten: 'Suy nghĩ', eo: .85, bi: 6, bo: -2, biR: -3, boR: 4, m: 'nghi', blush: .3, look: [6, -7] },
    dang_noi: { ten: 'Đang nói', eo: 1, bi: 2, bo: 1, m: 'noi', blush: .4 }
  };
  const VIEWS = { chinh_dien: 'Chính diện', nghieng_trai: 'Nghiêng 45° trái', nghieng_phai: 'Nghiêng 45° phải', nghieng_90: 'Nghiêng 90°', phia_sau: 'Phía sau' };

  // ---------------------------------------------------------------- defs (chuyển sắc)
  function defs(c, u) {
    const sk = c.skin, sh = c.shirt;
    return `<defs>
<linearGradient id="${u}skin" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="${shade(sk, .12)}"/><stop offset=".55" stop-color="${sk}"/><stop offset="1" stop-color="${shade(sk, -.1)}"/></linearGradient>
<linearGradient id="${u}skinD" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="${shade(sk, -.18)}"/><stop offset="1" stop-color="${shade(sk, -.06)}"/></linearGradient>
<linearGradient id="${u}shirt" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="${shade(sh, .16)}"/><stop offset=".5" stop-color="${sh}"/><stop offset="1" stop-color="${shade(sh, -.16)}"/></linearGradient>
<linearGradient id="${u}pants" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="${shade(c.pants, .12)}"/><stop offset=".6" stop-color="${c.pants}"/><stop offset="1" stop-color="${shade(c.pants, -.2)}"/></linearGradient>
<linearGradient id="${u}hair" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="${shade(c.hair, .14)}"/><stop offset="1" stop-color="${shade(c.hair, -.12)}"/></linearGradient>
<radialGradient id="${u}iris" cx=".45" cy=".4" r=".6"><stop offset="0" stop-color="${shade(c.eyes, .35)}"/><stop offset=".7" stop-color="${c.eyes}"/><stop offset="1" stop-color="${shade(c.eyes, -.45)}"/></radialGradient>
<radialGradient id="${u}blush" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="#F08A8A" stop-opacity=".75"/><stop offset="1" stop-color="#F08A8A" stop-opacity="0"/></radialGradient>
<radialGradient id="${u}ground" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="#000" stop-opacity=".22"/><stop offset="1" stop-color="#000" stop-opacity="0"/></radialGradient>
<linearGradient id="${u}cane" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="${shade('#7B5230', .25)}"/><stop offset="1" stop-color="${shade('#7B5230', -.25)}"/></linearGradient>
</defs>`;
  }

  // ---------------------------------------------------------------- mắt (chính diện / 3/4)
  // cx,cy tâm; w,h nửa rộng/cao; side -1 trái, 1 phải (theo người xem); e: biểu cảm; sc: co theo phối cảnh (1 gần, <1 xa)
  function eye(u, id, c, cx, cy, w, h, side, e, sc, old) {
    w *= sc;
    const open = e.eo;
    const lx = (e.look ? e.look[0] : 0) * sc, ly = e.look ? e.look[1] : 0;
    let s = `<g id="${id}" data-anchor="${f(cx)},${f(cy)}">`;
    if (e.smile) {                           // mắt cười híp
      s += P`<path d="M${cx - w},${cy + 2} Q${cx},${cy - h * 1.05} ${cx + w},${cy + 2}" fill="none" stroke="${INK}" stroke-width="${old ? 3.2 : 4}" stroke-linecap="round"/>`;
      if (old) s += P`<path d="M${cx + side * (w + 3)},${cy - 2} l${side * 9},-5 M${cx + side * (w + 3)},${cy + 3} l${side * 10},2" stroke="${shade(c.skin, -.35)}" stroke-width="1.6" fill="none" stroke-linecap="round"/>`;
      return s + '</g>';
    }
    if (open <= 0.05) {
      s += P`<path d="M${cx - w},${cy} Q${cx},${cy + h * .5} ${cx + w},${cy}" fill="none" stroke="${INK}" stroke-width="3.5" stroke-linecap="round"/>`;
      return s + '</g>';
    }
    const top = cy - h * open, bot = cy + h * (old ? .7 : .9);
    const tilt = (e.angry ? 7 : 0) * -side + (e.bi > 6 && !e.angry ? -4 * -side : 0);   // nghiêng mí trên
    // tròng trắng
    const tl = top - tilt * .5 * -side, tr = top + tilt * .5 * -side;
    const white = P`M${cx - w},${cy} C${cx - w},${tl - 2} ${cx - w * .3},${top - 3} ${cx},${top - 2} C${cx + w * .4},${top - 3} ${cx + w},${tr - 2} ${cx + w},${cy} C${cx + w},${bot} ${cx + w * .4},${bot + 2} ${cx},${bot + 2} C${cx - w * .4},${bot + 2} ${cx - w},${bot} ${cx - w},${cy}Z`;
    s += `<clipPath id="${u}${id}c"><path d="${white}"/></clipPath>`;
    s += `<path d="${white}" fill="#FFFDF8" stroke="${INK}" stroke-width="1.8"/>`;
    const ir = Math.min(w, h) * (old ? .78 : .74) * (e.pupil || 1);
    s += `<g clip-path="url(#${u}${id}c)">`;
    s += P`<ellipse cx="${cx + lx}" cy="${cy + ly + 1}" rx="${ir * sc}" ry="${ir * 1.08}" fill="url(#${u}iris)" stroke="${shade(c.eyes, -.45)}" stroke-width="1.6"/>`;
    s += P`<ellipse cx="${cx + lx}" cy="${cy + ly + 1}" rx="${ir * .5 * sc}" ry="${ir * .52}" fill="#120A06"/>`;
    s += P`<circle cx="${cx + lx - ir * .38 * sc}" cy="${cy + ly - ir * .36}" r="${ir * .3}" fill="#fff"/>`;
    s += P`<circle cx="${cx + lx + ir * .32 * sc}" cy="${cy + ly + ir * .34}" r="${ir * .13}" fill="#fff" opacity=".9"/>`;
    // bóng mí trên đổ xuống mắt
    s += P`<path d="M${cx - w},${top + 1} Q${cx},${top - 4} ${cx + w},${top + 1} L${cx + w},${top + 6} Q${cx},${top + 2} ${cx - w},${top + 6}Z" fill="${shade(c.skin, -.4)}" opacity=".25"/>`;
    if (e.lid) s += P`<path d="M${cx - w},${cy + h * .35} Q${cx},${cy + h * .05} ${cx + w},${cy + h * .35} L${cx + w},${bot + 6} L${cx - w},${bot + 6}Z" fill="${c.skin}"/>`;
    s += '</g>';
    // mí trên đậm, có đuôi mi
    const lw = old ? 2.8 : 3.2;
    s += P`<path d="M${cx - w - 1},${cy + 1} C${cx - w},${tl - 3} ${cx - w * .3},${top - 4} ${cx},${top - 3} C${cx + w * .4},${top - 4} ${cx + w + 1},${tr - 3} ${cx + w + 2},${cy - 1}" fill="none" stroke="${INK}" stroke-width="${lw}" stroke-linecap="round"/>`;
    if (!old && sc > .7) s += P`<path d="M${cx + side * (w)},${cy - h * .45} l${side * 5},-4" fill="none" stroke="${INK}" stroke-width="2.4" stroke-linecap="round"/>`;
    // mí dưới
    if (old) s += P`<path d="M${cx - w * .7},${bot + 1} Q${cx},${bot + 5} ${cx + w * .7},${bot + 1}" fill="none" stroke="${shade(c.skin, -.38)}" stroke-width="1.6" stroke-linecap="round"/>`;
    if (old) {   // nếp nhăn đuôi mắt + bọng mắt
      s += P`<path d="M${cx + side * (w + 4)},${cy - 4} l${side * 9},-5 M${cx + side * (w + 5)},${cy + 1} l${side * 10},1 M${cx + side * (w + 4)},${cy + 6} l${side * 8},5" stroke="${shade(c.skin, -.32)}" stroke-width="1.5" fill="none" stroke-linecap="round"/>`;
      s += P`<path d="M${cx - w * .8},${bot + 7} Q${cx},${bot + 13} ${cx + w * .8},${bot + 7}" fill="none" stroke="${shade(c.skin, -.25)}" stroke-width="1.5" stroke-linecap="round"/>`;
    }
    return s + '</g>';
  }

  // lông mày: (x0 trong, x1 ngoài) – bi nâng đầu trong, bo nâng đầu ngoài
  function brow(id, c, xi, xo, y, th, e, side, old) {
    let bi = e.bi, bo = e.bo;
    if (side > 0 && e.biR !== undefined) { bi = e.biR; bo = e.boR; }
    const yi = y - bi, yo = y - bo + (old ? 4 : 0);
    const mx = (xi + xo) / 2, my = Math.min(yi, yo) - (old ? 4 : 6) - (e.angry ? -2 : 0);
    if (old) {   // lông mày bạc rậm, xù
      let s = `<g id="${id}">`;
      s += P`<path d="M${xi},${yi + th * .5} Q${mx},${my - th * .3} ${xo},${yo + 2} Q${xo + side * 4},${yo + th} ${xo - side * 2},${yo + th * 1.2} Q${mx},${my + th * 1.1} ${xi},${yi + th * 1.1} Q${xi - side * 3},${yi + th * .8} ${xi},${yi + th * .5}Z" fill="${c.brow}" stroke="${shade(c.brow, -.35)}" stroke-width="1.6" stroke-linejoin="round"/>`;
      for (let k = 0; k < 5; k++) {
        const t = k / 4, x = xi + (xo - xi) * t, yy = yi + (yo - yi) * t - Math.sin(t * Math.PI) * (my - Math.min(yi, yo) + 6) * -.6;
        s += P`<path d="M${x},${yy + th * .9} l${side * 4},${-th * .9}" stroke="${shade(c.brow, -.25)}" stroke-width="1.3" fill="none" stroke-linecap="round"/>`;
      }
      return s + '</g>';
    }
    return P`<path id="${id}" d="M${xi},${yi + th * .3} Q${mx},${my - th * .2} ${xo},${yo + th * .1} Q${mx},${my + th * .55} ${xi},${yi + th}Z" fill="${c.brow}" stroke="${c.brow}" stroke-width="1.5" stroke-linejoin="round"/>`;
  }

  // miệng: kiểu m; cx,cy; s tỉ lệ; sc co phối cảnh
  function mouth(u, c, m, cx, cy, s, sc, old) {
    const W = 15 * s * sc, lip = shade(c.skin, -.32), dark = '#6E2B25', tongue = '#E07A70';
    let o = `<g id="mieng" data-anchor="${f(cx)},${f(cy)}">`;
    const st = `stroke="${INK}" stroke-width="2.8" stroke-linecap="round" stroke-linejoin="round"`;
    switch (m) {
      case 'cuoi':
        o += P`<path d="M${cx - W},${cy - 3} Q${cx},${cy + 12 * s} ${cx + W},${cy - 3}" fill="none" ${st}/>`;
        o += P`<path d="M${cx - W - 3},${cy - 1} q2,-3 5,-3 M${cx + W + 3},${cy - 1} q-2,-3 -5,-3" fill="none" stroke="${lip}" stroke-width="1.6" stroke-linecap="round"/>`;
        break;
      case 'cuoi_to':
        o += P`<path d="M${cx - W * 1.3},${cy - 6} Q${cx},${cy - 2} ${cx + W * 1.3},${cy - 6} Q${cx + W},${cy + 22 * s} ${cx},${cy + 24 * s} Q${cx - W},${cy + 22 * s} ${cx - W * 1.3},${cy - 6}Z" fill="${dark}" ${st}/>`;
        o += P`<path d="M${cx - W * 1.15},${cy - 4} Q${cx},${cy} ${cx + W * 1.15},${cy - 4} L${cx + W},${cy + 3} Q${cx},${cy + 6} ${cx - W},${cy + 3}Z" fill="#FFFDF6"/>`;
        o += P`<path d="M${cx - W * .6},${cy + 18 * s} Q${cx},${cy + 10 * s} ${cx + W * .6},${cy + 18 * s} Q${cx},${cy + 24 * s} ${cx - W * .6},${cy + 18 * s}Z" fill="${tongue}"/>`;
        break;
      case 'buon':
        o += P`<path d="M${cx - W * .85},${cy + 6} Q${cx},${cy - 5} ${cx + W * .85},${cy + 6}" fill="none" ${st}/>`;
        break;
      case 'khoc':
        o += P`<path d="M${cx - W},${cy + 9} Q${cx - W * .5},${cy - 6} ${cx},${cy - 4} Q${cx + W * .5},${cy - 6} ${cx + W},${cy + 9} Q${cx + W * .3},${cy + 4} ${cx},${cy + 6} Q${cx - W * .3},${cy + 4} ${cx - W},${cy + 9}Z" fill="${dark}" ${st}/>`;
        o += P`<path d="M${cx - W * .5},${cy + 5} Q${cx},${cy} ${cx + W * .5},${cy + 5}" fill="none" stroke="${tongue}" stroke-width="2.5"/>`;
        break;
      case 'gian':
        o += P`<path d="M${cx - W},${cy + 4} Q${cx},${cy - 4} ${cx + W},${cy + 4} L${cx + W * .9},${cy + 9} Q${cx},${cy + 4} ${cx - W * .9},${cy + 9}Z" fill="#FFFDF6" ${st}/>`;
        o += P`<path d="M${cx - W * .5},${cy + 1} v6 M${cx},${cy} v6 M${cx + W * .5},${cy + 1} v6" stroke="${shade(c.skin, -.4)}" stroke-width="1.2"/>`;
        break;
      case 'o':
        o += P`<ellipse cx="${cx}" cy="${cy + 5}" rx="${8 * s * sc}" ry="${11 * s}" fill="${dark}" ${st}/>`;
        o += P`<ellipse cx="${cx}" cy="${cy + 11 * s}" rx="${5 * s * sc}" ry="${3.5 * s}" fill="${tongue}"/>`;
        break;
      case 'so':
        o += P`<path d="M${cx - W},${cy + 6} q${W * .25},-6 ${W * .5},0 t${W * .5},0 t${W * .5},0 t${W * .5},0 Q${cx + W * .6},${cy + 16 * s} ${cx},${cy + 15 * s} Q${cx - W * .6},${cy + 16 * s} ${cx - W},${cy + 6}Z" fill="${dark}" ${st}/>`;
        break;
      case 'nghi':
        o += P`<path d="M${cx - W * .6},${cy + 3} Q${cx},${cy} ${cx + W * .5},${cy - 4}" fill="none" ${st}/>`;
        o += P`<path d="M${cx + W * .55},${cy - 3} q3,0 4,-3" fill="none" stroke="${lip}" stroke-width="1.6" stroke-linecap="round"/>`;
        break;
      case 'noi':
        o += P`<path d="M${cx - W * .8},${cy - 1} Q${cx},${cy + 2} ${cx + W * .8},${cy - 1} Q${cx + W * .55},${cy + 14 * s} ${cx},${cy + 15 * s} Q${cx - W * .55},${cy + 14 * s} ${cx - W * .8},${cy - 1}Z" fill="${dark}" ${st}/>`;
        o += P`<path d="M${cx - W * .45},${cy + 11 * s} Q${cx},${cy + 6 * s} ${cx + W * .45},${cy + 11 * s} Q${cx},${cy + 15 * s} ${cx - W * .45},${cy + 11 * s}Z" fill="${tongue}"/>`;
        break;
      default:
        o += P`<path d="M${cx - W * .75},${cy} Q${cx},${cy + 6 * s} ${cx + W * .75},${cy}" fill="none" ${st}/>`;
    }
    return o + '</g>';
  }

  // ======================================================================= CẬU BÉ – CHÍNH DIỆN / 3/4
  // t: mức quay đầu (0 chính diện, 0.55 ≈ 45°); dấu t > 0 = quay sang trái người xem
  function boyHead(u, c, e, t) {
    const X = 210 - t * 14, Y = 202;
    const k = 1 - Math.abs(t) * .18;               // mặt hẹp lại khi quay
    const sgn = t >= 0 ? 1 : -1, at = Math.abs(t);
    let s = `<g id="dau" data-anchor="210,290">`;
    // tóc phía sau
    s += P`<path id="toc_sau" d="M${X - 96 * k},${Y + 6} C${X - 104 * k},${Y - 80} ${X - 50},${Y - 122} ${X + 4},${Y - 120} C${X + 64},${Y - 120} ${X + 106 * k},${Y - 76} ${X + 98 * k},${Y + 10} C${X + 90 * k},${Y + 40} ${X + 60},${Y + 26} ${X},${Y + 20} C${X - 60},${Y + 26} ${X - 92 * k},${Y + 40} ${X - 96 * k},${Y + 6}Z" fill="${shade(c.hair, -.15)}"/>`;
    // tai (tai xa bị che bớt khi quay)
    const earL = P`<path id="tai_trai" d="M${X - 86 * k},${Y - 6} C${X - 112 * k},${Y - 16} ${X - 116 * k},${Y + 26} ${X - 92 * k},${Y + 34} C${X - 86 * k},${Y + 36} ${X - 82 * k},${Y + 30} ${X - 82 * k},${Y + 24}" fill="url(#${u}skin)" stroke="${INK}" stroke-width="2.6"/><path d="M${X - 92 * k},${Y + 2} C${X - 104 * k},${Y + 2} ${X - 104 * k},${Y + 22} ${X - 92 * k},${Y + 24}" fill="none" stroke="${shade(c.skin, -.3)}" stroke-width="2" stroke-linecap="round"/>`;
    const earR = P`<path id="tai_phai" d="M${X + 86 * k},${Y - 6} C${X + 112 * k},${Y - 16} ${X + 116 * k},${Y + 26} ${X + 92 * k},${Y + 34} C${X + 86 * k},${Y + 36} ${X + 82 * k},${Y + 30} ${X + 82 * k},${Y + 24}" fill="url(#${u}skin)" stroke="${INK}" stroke-width="2.6"/><path d="M${X + 92 * k},${Y + 2} C${X + 104 * k},${Y + 2} ${X + 104 * k},${Y + 22} ${X + 92 * k},${Y + 24}" fill="none" stroke="${shade(c.skin, -.3)}" stroke-width="2" stroke-linecap="round"/>`;
    if (!(at > .3 && sgn > 0)) s += earL;
    if (!(at > .3 && sgn < 0)) s += earR;
    // khuôn mặt (má phúng phính, cằm tròn); khi quay: má xa phồng ra mép mặt
    const L = X - 90 * k - (sgn < 0 ? at * 14 : 0), R = X + 90 * k + (sgn > 0 ? at * 14 : 0);
    const face = P`M${L},${Y - 6} C${L - 2},${Y - 70} ${X - 44},${Y - 94} ${X},${Y - 94} C${X + 44},${Y - 94} ${R + 2},${Y - 70} ${R},${Y - 6} C${R - 1},${Y + 52} ${X + 46 - t * 30},${Y + 90} ${X - t * 30},${Y + 90} C${X - 46 - t * 30},${Y + 90} ${L + 1 - t * 4},${Y + 52} ${L},${Y - 6}Z`;
    s += `<path id="mat_mat" d="${face}" fill="url(#${u}skin)" stroke="${INK}" stroke-width="3"/>`;
    // khối sáng tối trên mặt
    s += P`<path d="M${R - 4},${Y - 10} C${R - 6},${Y + 44} ${X + 40},${Y + 80} ${X + 4},${Y + 86} C${X + 50},${Y + 66} ${R - 18},${Y + 34} ${R - 4},${Y - 10}Z" fill="${shade(c.skin, -.12)}" opacity=".55"/>`;
    s += P`<ellipse cx="${X - 40}" cy="${Y - 56}" rx="26" ry="12" fill="#fff" opacity=".18"/>`;
    // tóc trước: mái lòa xòa, đỉnh có chỏm
    const hx = X - t * 6;
    s += P`<path id="toc_truoc" d="M${L - 4},${Y + 2} C${L - 12},${Y - 74} ${hx - 52},${Y - 116} ${hx + 2},${Y - 114} C${hx + 58},${Y - 114} ${R + 14},${Y - 76} ${R + 4},${Y + 4} C${R - 2},${Y - 22} ${R - 10},${Y - 36} ${R - 20},${Y - 46} C${R - 22},${Y - 30} ${R - 34},${Y - 26} ${hx + 46},${Y - 30} C${hx + 50},${Y - 40} ${hx + 46},${Y - 50} ${hx + 40},${Y - 54} C${hx + 30},${Y - 38} ${hx + 8},${Y - 32} ${hx - 12},${Y - 38} C${hx - 6},${Y - 46} ${hx - 8},${Y - 54} ${hx - 14},${Y - 58} C${hx - 28},${Y - 42} ${hx - 48},${Y - 36} ${hx - 64},${Y - 42} C${hx - 58},${Y - 48} ${hx - 58},${Y - 56} ${hx - 62},${Y - 60} C${L + 4},${Y - 44} ${L},${Y - 22} ${L - 4},${Y + 2}Z" fill="url(#${u}hair)" stroke="${INK}" stroke-width="3" stroke-linejoin="round"/>`;
    s += P`<path id="toc_chom" d="M${hx - 10},${Y - 112} C${hx - 8},${Y - 136} ${hx + 14},${Y - 144} ${hx + 30},${Y - 138} C${hx + 16},${Y - 134} ${hx + 8},${Y - 124} ${hx + 10},${Y - 112}Z" fill="${c.hair}" stroke="${INK}" stroke-width="2.6" stroke-linejoin="round"/>`;
    s += P`<path d="M${hx - 56},${Y - 82} C${hx - 30},${Y - 102} ${hx + 6},${Y - 106} ${hx + 36},${Y - 98} M${hx - 40},${Y - 66} C${hx - 20},${Y - 80} ${hx},${Y - 84} ${hx + 18},${Y - 80} M${hx + 52},${Y - 86} C${hx + 66},${Y - 76} ${hx + 74},${Y - 64} ${hx + 76},${Y - 50}" fill="none" stroke="${c.hairHi}" stroke-width="4" stroke-linecap="round" opacity=".9"/>`;
    // bóng tóc đổ trên trán
    s += P`<path d="M${hx - 62},${Y - 58} C${hx - 48},${Y - 34} ${hx - 26},${Y - 34} ${hx - 14},${Y - 50} C${hx + 4},${Y - 28} ${hx + 30},${Y - 30} ${hx + 40},${Y - 46} C${hx + 50},${Y - 24} ${R - 28},${Y - 20} ${R - 18},${Y - 40} L${R - 20},${Y - 30} C${R - 34},${Y - 14} ${hx + 50},${Y - 16} ${hx + 40},${Y - 34} C${hx + 28},${Y - 16} ${hx},${Y - 16} ${hx - 14},${Y - 36} C${hx - 28},${Y - 20} ${hx - 50},${Y - 22} ${hx - 62},${Y - 50}Z" fill="${shade(c.skin, -.2)}" opacity=".35"/>`;
    // mắt, lông mày, mũi, miệng, má
    const eL = X - 38 - t * 22, eR = X + 38 - t * 22, ey = Y + 8;
    const scL = 1 - Math.max(0, t) * .55, scR = 1 - Math.max(0, -t) * .55;
    s += eye(u, 'mat_trai', c, eL + (t > 0 ? 6 * at : 0), ey, 17, 20, -1, e, scL, false);
    s += eye(u, 'mat_phai', c, eR - (t < 0 ? 6 * at : 0), ey, 17, 20, 1, e, scR, false);
    s += brow('may_trai', c, eL + 16 * scL, eL - 20 * scL, ey - 32, 5, e, -1);
    s += brow('may_phai', c, eR - 16 * scR, eR + 20 * scR, ey - 32, 5, e, 1);
    const nx = X - t * 50, ny = Y + 38;
    if (at > .3) s += P`<path id="mui" d="M${nx + sgn * 2},${ny - 14} C${nx - sgn * 6},${ny} ${nx - sgn * 10},${ny + 6} ${nx - sgn * 4},${ny + 10} C${nx},${ny + 12} ${nx + sgn * 4},${ny + 10} ${nx + sgn * 6},${ny + 8}" fill="none" stroke="${shade(c.skin, -.38)}" stroke-width="2.4" stroke-linecap="round"/>`;
    else s += P`<path id="mui" d="M${nx - 6},${ny + 6} C${nx - 3},${ny + 10} ${nx + 3},${ny + 10} ${nx + 6},${ny + 6}" fill="none" stroke="${shade(c.skin, -.38)}" stroke-width="2.4" stroke-linecap="round"/><ellipse cx="${f(nx)}" cy="${f(ny)}" rx="5" ry="7" fill="#fff" opacity=".22"/>`;
    s += P`<ellipse cx="${eL - 8}" cy="${ey + 34}" rx="${17 * scL}" ry="10" fill="url(#${u}blush)" opacity="${e.blush}"/>`;
    s += P`<ellipse cx="${eR + 8}" cy="${ey + 34}" rx="${17 * scR}" ry="10" fill="url(#${u}blush)" opacity="${e.blush}"/>`;
    s += mouth(u, c, e.m, X - t * 38, Y + 62, 1.05, 1 - at * .3, false);
    s += extras(u, c, e, eL, eR, ey, X, Y, 1);
    return s + '</g>';
  }

  function extras(u, c, e, eL, eR, ey, X, Y, k) {
    let s = '';
    if (e.tears) {
      for (const ex of [eL, eR]) s += P`<path d="M${ex - 6},${ey + 16} C${ex - 12},${ey + 34} ${ex - 2},${ey + 46} ${ex - 8},${ey + 64} C${ex - 2},${ey + 60} ${ex + 4},${ey + 44} ${ex - 1},${ey + 16}Z" fill="#8EC8F2" stroke="#5A9ED6" stroke-width="1.4" opacity=".9"/>`;
    }
    if (e.sweat) s += P`<path d="M${X + 74},${Y - 42} C${X + 68},${Y - 30} ${X + 66},${Y - 20} ${X + 74},${Y - 18} C${X + 82},${Y - 20} ${X + 80},${Y - 30} ${X + 74},${Y - 42}Z" fill="#BFE3FA" stroke="#5A9ED6" stroke-width="1.6"/>`;
    if (e.pale) s += P`<path d="M${X - 50},${Y - 36} l0,14 M${X - 36},${Y - 40} l0,16 M${X - 22},${Y - 42} l0,16" stroke="#7E8FB5" stroke-width="2.5" opacity=".6" stroke-linecap="round"/>`;
    if (e.angry) s += P`<path d="M${X - 8},${Y - 24} l6,6 l6,-6 M${X - 4},${Y - 30} l0,4" stroke="${shade(c.skin, -.38)}" stroke-width="2" fill="none" stroke-linecap="round"/>`;
    return s;
  }

  // ---- thân cậu bé (chính diện, quay nhẹ theo t)
  function boyBody(u, c, e, t) {
    const X = 210 - t * 6, k = 1 - Math.abs(t) * .22;
    const sx = v => X + (v - 210) * k;            // nén chiều ngang
    let s = '';
    // chân + quần (quần dài, gấu xắn)
    s += `<g id="chan" data-anchor="210,470">`;
    s += P`<path id="quan" d="M${sx(148)},${462} L${sx(272)},${462} C${sx(276)},${520} ${sx(280)},${584} ${sx(276)},${632} L${sx(222)},${632} C${sx(220)},${592} ${sx(216)},${560} ${sx(210)},${540} C${sx(204)},${560} ${sx(200)},${592} ${sx(198)},${632} L${sx(144)},${632} C${sx(140)},${584} ${sx(144)},${520} ${sx(148)},${462}Z" fill="url(#${u}pants)" stroke="${INK}" stroke-width="3" stroke-linejoin="round"/>`;
    s += P`<path d="M${sx(210)},${540} L${sx(210)},${500} M${sx(166)},${560} q6,10 2,22 M${sx(254)},${560} q-6,10 -2,22 M${sx(172)},${604} q10,6 20,2 M${sx(228)},${604} q10,6 20,2" fill="none" stroke="${shade(c.pants, -.35)}" stroke-width="2" stroke-linecap="round"/>`;
    s += P`<path d="M${sx(144)},${622} L${sx(198)},${622} L${sx(198)},${634} L${sx(144)},${634}Z M${sx(222)},${622} L${sx(276)},${622} L${sx(276)},${634} L${sx(222)},${634}Z" fill="${shade(c.pants, .18)}" stroke="${INK}" stroke-width="2.4"/>`;
    // giày thể thao
    for (const [a, b, dir0] of [[sx(138), sx(204), -1], [sx(216), sx(282), 1]]) {
      const m = (a + b) / 2, dir = t ? -Math.sign(t) : dir0;
      s += P`<path d="M${a + 4},${632} C${a + 10},${626} ${b - 10},${626} ${b - 4},${632} C${b + 2},${648} ${b + dir * 10 + 2},${660} ${b + dir * 12},${672} C${b + dir * 8},${684} ${a - dir * 4},${686} ${a - 2},${680} C${a - 8},${666} ${a - 4},${646} ${a + 4},${632}Z" fill="${c.shoe}" stroke="${INK}" stroke-width="3" stroke-linejoin="round"/>`;
      s += P`<path d="M${a - 4},${672} C${a + 20},${678} ${b},${678} ${b + dir * 12},${670} L${b + dir * 12},${676} C${b + dir * 8},${686} ${a - dir * 4},${688} ${a - 3},${681}Z" fill="${c.shoeAcc}" stroke="${INK}" stroke-width="2.4" stroke-linejoin="round"/>`;
      s += P`<path d="M${m - 12},${640} l24,0 M${m - 11},${648} l22,0 M${m - 10},${656} l20,0" stroke="${shade(c.shoeAcc, -.1)}" stroke-width="2.4" stroke-linecap="round"/>`;
      s += P`<path d="M${b - 8},${646} C${b - 2},${654} ${b - 4},${662} ${b - 12},${664}" fill="none" stroke="${c.shoeAcc}" stroke-width="3.5" stroke-linecap="round"/>`;
    }
    s += '</g>';
    // tay (sau áo): cánh tay liền khối + bàn tay có ngón
    const arm = (side, ax) => {
      const o = side;   // -1 trái, 1 phải
      const off = t === 0 ? 0 : (o === -Math.sign(t) ? -o * 18 * Math.abs(t) : o * 3);
      const x0 = sx(210 + o * 84) + off, x1 = sx(210 + o * 98) + off;
      let a = `<g id="tay_${o < 0 ? 'trai' : 'phai'}" data-anchor="${f(sx(210 + o * 66))},322">`;
      a += P`<path d="M${x0 - o * 8},${388} C${x0 + o * 2},${420} ${x1},${452} ${x1 - o * 4},${496} L${x1 - o * 30},${496} C${x1 - o * 26},${456} ${x0 - o * 22},${424} ${x0 - o * 34},${392}Z" fill="url(#${u}skin)" stroke="${INK}" stroke-width="2.8" stroke-linejoin="round"/>`;
      a += P`<path d="M${x1 - o * 8},${450} q${-o * 4},6 ${-o * 2},12" fill="none" stroke="${shade(c.skin, -.3)}" stroke-width="1.6" stroke-linecap="round"/>`;
      // bàn tay: lòng bàn tay hướng vào thân, ngón cong, ngón cái phía trước
      const hx = x1 - o * 16, hy = 512;
      a += P`<path id="ban_tay_${o < 0 ? 'trai' : 'phai'}" d="M${hx - 15},${hy - 18} C${hx - 20},${hy - 2} ${hx - 18},${hy + 16} ${hx - 8},${hy + 24} C${hx - 2},${hy + 30} ${hx + 8},${hy + 30} ${hx + 13},${hy + 22} C${hx + 18},${hy + 12} ${hx + 18},${hy - 4} ${hx + 14},${hy - 18}Z" fill="url(#${u}skin)" stroke="${INK}" stroke-width="2.8" stroke-linejoin="round"/>`;
      a += P`<path d="M${hx - 9},${hy + 6} q1,10 4,15 M${hx - 2},${hy + 8} q1,9 3,15 M${hx + 5},${hy + 7} q1,8 2,13" fill="none" stroke="${shade(c.skin, -.32)}" stroke-width="1.6" stroke-linecap="round"/>`;
      a += P`<path d="M${hx - o * 12},${hy - 8} C${hx - o * 22},${hy - 2} ${hx - o * 22},${hy + 10} ${hx - o * 14},${hy + 12} C${hx - o * 10},${hy + 12} ${hx - o * 8},${hy + 6} ${hx - o * 8},${hy}" fill="url(#${u}skin)" stroke="${INK}" stroke-width="2.6" stroke-linejoin="round"/>`;
      return a + '</g>';
    };
    s += arm(-1) + arm(1);
    // cổ
    s += P`<path id="co" d="M${X - 19},${280} C${X - 18},${300} ${X - 20},${312} ${X - 22},${322} L${X + 22},${322} C${X + 20},${312} ${X + 18},${300} ${X + 19},${280}Z" fill="url(#${u}skinD)" stroke="${INK}" stroke-width="2.6"/>`;
    // áo phông: thân + tay áo liền một khối
    s += `<g id="ao" data-anchor="210,400">`;
    s += P`<path d="M${sx(188)},${314} C${sx(170)},${318} ${sx(152)},${322} ${sx(138)},${330} C${sx(118)},${342} ${sx(104)},${364} ${sx(96)},${394} C${sx(108)},${402} ${sx(124)},${406} ${sx(140)},${404} C${sx(144)},${394} ${sx(146)},${386} ${sx(150)},${378} C${sx(150)},${410} ${sx(146)},${444} ${sx(144)},${476} C${sx(186)},${486} ${sx(234)},${486} ${sx(276)},${476} C${sx(274)},${444} ${sx(270)},${410} ${sx(270)},${378} C${sx(274)},${386} ${sx(276)},${394} ${sx(280)},${404} C${sx(296)},${406} ${sx(312)},${402} ${sx(324)},${394} C${sx(316)},${364} ${sx(302)},${342} ${sx(282)},${330} C${sx(268)},${322} ${sx(250)},${318} ${sx(232)},${314} C${sx(226)},${330} ${sx(194)},${330} ${sx(188)},${314}Z" fill="url(#${u}shirt)" stroke="${INK}" stroke-width="3" stroke-linejoin="round"/>`;
    // cổ áo bo, nếp gấp, bóng
    s += P`<path d="M${sx(188)},${314} C${sx(194)},${336} ${sx(226)},${336} ${sx(232)},${314}" fill="none" stroke="${shade(c.shirt, -.3)}" stroke-width="6" stroke-linecap="round"/>`;
    s += P`<path d="M${sx(188)},${314} C${sx(194)},${336} ${sx(226)},${336} ${sx(232)},${314}" fill="none" stroke="${INK}" stroke-width="2.4"/>`;
    s += P`<path d="M${sx(150)},${380} C${sx(160)},${392} ${sx(164)},${404} ${sx(162)},${420} M${sx(270)},${380} C${sx(262)},${396} ${sx(260)},${412} ${sx(262)},${430} M${sx(170)},${468} q14,-10 26,-2 M${sx(222)},${470} q14,-10 28,0 M${sx(112)},${378} q8,4 20,4 M${sx(308)},${378} q-8,4 -20,4" fill="none" stroke="${shade(c.shirt, -.28)}" stroke-width="2.2" stroke-linecap="round"/>`;
    s += P`<path d="M${sx(262)},${340} C${sx(270)},${380} ${sx(268)},${430} ${sx(274)},${474} C${sx(262)},${478} ${sx(254)},${476} ${sx(250)},${472} C${sx(254)},${420} ${sx(254)},${380} ${sx(262)},${340}Z" fill="${shade(c.shirt, -.25)}" opacity=".35"/>`;
    // hình in trên áo: ngôi sao nhỏ
    s += P`<path d="M${sx(236)},${382} l4,9 10,1 -8,6 3,10 -9,-6 -9,6 3,-10 -8,-6 10,-1Z" fill="${shade(c.shirt, .45)}" stroke="${shade(c.shirt, -.25)}" stroke-width="1.5" stroke-linejoin="round"/>`;
    s += '</g>';
    return s;
  }

  // ======================================================================= ÔNG LÃO – CHÍNH DIỆN / 3/4
  function oldHead(u, c, e, t, o) {
    const X = 210 - t * 12, Y = 176;
    const k = 1 - Math.abs(t) * .16, sgn = t >= 0 ? 1 : -1, at = Math.abs(t);
    let s = `<g id="dau" data-anchor="210,262">`;
    const L = X - 72 * k - (sgn < 0 ? at * 12 : 0), R = X + 72 * k + (sgn > 0 ? at * 12 : 0);
    // tai to, dái tai dài
    const ear = (sd, id) => P`<path id="${id}" d="M${X + sd * 68 * k},${Y - 12} C${X + sd * 96 * k},${Y - 26} ${X + sd * 102 * k},${Y + 22} ${X + sd * 86 * k},${Y + 40} C${X + sd * 80 * k},${Y + 48} ${X + sd * 70 * k},${Y + 46} ${X + sd * 68 * k},${Y + 34}" fill="url(#${u}skin)" stroke="${INK}" stroke-width="2.6"/><path d="M${X + sd * 76 * k},${Y - 4} C${X + sd * 90 * k},${Y - 6} ${X + sd * 90 * k},${Y + 20} ${X + sd * 78 * k},${Y + 28}" fill="none" stroke="${shade(c.skin, -.3)}" stroke-width="2" stroke-linecap="round"/>`;
    if (!(at > .3 && sgn > 0)) s += ear(-1, 'tai_trai');
    if (!(at > .3 && sgn < 0)) s += ear(1, 'tai_phai');
        // mặt: trán cao, gò má, cằm hơi chảy
    const face = P`M${L},${Y - 8} C${L - 2},${Y - 76} ${X - 40},${Y - 98} ${X},${Y - 98} C${X + 40},${Y - 98} ${R + 2},${Y - 76} ${R},${Y - 8} C${R + 2},${Y + 30} ${R - 8},${Y + 56} ${X + 40 - t * 16},${Y + 74} C${X + 22},${Y + 84} ${X - 22 - t * 30},${Y + 84} ${X - 40 - t * 16},${Y + 74} C${L + 8},${Y + 56} ${L - 2},${Y + 30} ${L},${Y - 8}Z`;
    s += `<path id="mat_mat" d="${face}" fill="url(#${u}skin)" stroke="${INK}" stroke-width="3"/>`;
    s += P`<path d="M${R - 4},${Y - 12} C${R - 2},${Y + 30} ${R - 14},${Y + 56} ${X + 30},${Y + 74} C${R - 20},${Y + 44} ${R - 14},${Y + 20} ${R - 4},${Y - 12}Z" fill="${shade(c.skin, -.14)}" opacity=".6"/>`;
    s += P`<ellipse cx="${X - 18}" cy="${Y - 70}" rx="30" ry="14" fill="#fff" opacity=".22"/>`;
    // nếp nhăn trán
    s += P`<path d="M${X - 40},${Y - 50} Q${X},${Y - 58} ${X + 40},${Y - 50} M${X - 32},${Y - 40} Q${X},${Y - 46} ${X + 32},${Y - 40} M${X - 22},${Y - 30} Q${X},${Y - 34} ${X + 22},${Y - 30}" fill="none" stroke="${shade(c.skin, -.28)}" stroke-width="1.8" stroke-linecap="round"/>`;
    // tóc bạc hai bên + phía sau, đỉnh hói lưa thưa
    s += P`<path id="toc_trai" d="M${L - 2},${Y + 6} C${L - 10},${Y - 20} ${L - 8},${Y - 48} ${L + 8},${Y - 66} C${L + 14},${Y - 58} ${L + 12},${Y - 52} ${L + 20},${Y - 54} C${L + 14},${Y - 40} ${L + 18},${Y - 30} ${L + 10},${Y - 18} C${L + 8},${Y - 8} ${L + 6},${Y} ${L - 2},${Y + 6}Z" fill="${c.hair}" stroke="${shade(c.hair, -.38)}" stroke-width="2" stroke-linejoin="round"/>`;
    s += P`<path id="toc_phai" d="M${R + 2},${Y + 6} C${R + 10},${Y - 20} ${R + 8},${Y - 48} ${R - 8},${Y - 66} C${R - 14},${Y - 58} ${R - 12},${Y - 52} ${R - 20},${Y - 54} C${R - 14},${Y - 40} ${R - 18},${Y - 30} ${R - 10},${Y - 18} C${R - 8},${Y - 8} ${R - 6},${Y} ${R + 2},${Y + 6}Z" fill="${c.hair}" stroke="${shade(c.hair, -.38)}" stroke-width="2" stroke-linejoin="round"/>`;
    s += P`<path d="M${X - 34},${Y - 92} C${X - 14},${Y - 106} ${X + 16},${Y - 106} ${X + 34},${Y - 92} M${X - 24},${Y - 96} q10,-10 22,-8 M${X + 4},${Y - 100} q12,-4 20,4" fill="none" stroke="${shade(c.hair, -.2)}" stroke-width="2.2" stroke-linecap="round" opacity=".9"/>`;
    // mắt (nhỏ, hiền), lông mày bạc rậm
    const eL = X - 30 - t * 18, eR = X + 30 - t * 18, ey = Y + 4;
    const scL = 1 - Math.max(0, t) * .55, scR = 1 - Math.max(0, -t) * .55;
    s += eye(u, 'mat_trai', c, eL + (t > 0 ? 5 * at : 0), ey, 13, 12, -1, e, scL, true);
    s += eye(u, 'mat_phai', c, eR - (t < 0 ? 5 * at : 0), ey, 13, 12, 1, e, scR, true);
    s += brow('may_trai', c, eL + 14 * scL, eL - 22 * scL, ey - 22, 9, e, -1, true);
    s += brow('may_phai', c, eR - 14 * scR, eR + 22 * scR, ey - 22, 9, e, 1, true);
    // mũi to, tròn
    const nx = X - t * 42, ny = Y + 34;
    if (at > .3) s += P`<path id="mui" d="M${nx + sgn * 4},${ny - 24} C${nx - sgn * 8},${ny - 4} ${nx - sgn * 16},${ny + 4} ${nx - sgn * 10},${ny + 12} C${nx - sgn * 4},${ny + 16} ${nx + sgn * 2},${ny + 14} ${nx + sgn * 6},${ny + 10}" fill="none" stroke="${shade(c.skin, -.4)}" stroke-width="2.6" stroke-linecap="round"/>`;
    else s += P`<path id="mui" d="M${nx - 12},${ny + 6} C${nx - 18},${ny + 4} ${nx - 18},${ny + 16} ${nx - 8},${ny + 15} C${nx - 4},${ny + 20} ${nx + 4},${ny + 20} ${nx + 8},${ny + 15} C${nx + 18},${ny + 16} ${nx + 18},${ny + 4} ${nx + 12},${ny + 6}" fill="none" stroke="${shade(c.skin, -.42)}" stroke-width="2.4" stroke-linecap="round"/><path d="M${nx - 4},${ny - 18} C${nx - 6},${ny - 6} ${nx - 6},${ny + 2} ${nx - 4},${ny + 6}" fill="none" stroke="${shade(c.skin, -.2)}" stroke-width="1.6" stroke-linecap="round"/><ellipse cx="${f(nx)}" cy="${f(ny + 6)}" rx="6" ry="5" fill="#fff" opacity=".25"/>`;
    // rãnh cười
    s += at > .3 ? `<clipPath id="${u}fclip"><path d="${face}"/></clipPath><g clip-path="url(#${u}fclip)">` : '<g>';
    s += P`<path d="M${nx - 20},${ny + 12} C${nx - 30},${ny + 26} ${nx - 30},${ny + 36} ${nx - 26},${ny + 44} M${nx + 20},${ny + 12} C${nx + 30},${ny + 26} ${nx + 30},${ny + 36} ${nx + 26},${ny + 44}" fill="none" stroke="${shade(c.skin, -.28)}" stroke-width="1.8" stroke-linecap="round"/>`;
    s += '</g>';
    s += P`<ellipse cx="${eL - 10}" cy="${ey + 28}" rx="${14 * scL}" ry="8" fill="url(#${u}blush)" opacity="${e.blush * .8}"/>`;
    s += P`<ellipse cx="${eR + 10}" cy="${ey + 28}" rx="${14 * scR}" ry="8" fill="url(#${u}blush)" opacity="${e.blush * .8}"/>`;
    // miệng dưới ria
    s += mouth(u, c, e.m, X - t * 32, Y + 64, .95, 1 - at * .3, true);
    // ria mép bạc
    const mx = X - t * 24, my = Y + 54;
    const mk = (1 - at * .32) * 1.22;
    s += at > .3 ? `<g clip-path="url(#${u}fclip)">` : '<g>';
    s += P`<path id="ria" d="M${mx},${my - 6} C${mx - 10 * mk},${my - 10} ${mx - 26 * mk},${my - 8} ${mx - 32 * mk},${my + 2} C${mx - 34 * mk},${my + 8} ${mx - 30 * mk},${my + 12} ${mx - 24 * mk},${my + 10} C${mx - 18 * mk},${my + 6} ${mx - 8 * mk},${my + 6} ${mx},${my + 2} C${mx + 8 * mk},${my + 6} ${mx + 18 * mk},${my + 6} ${mx + 24 * mk},${my + 10} C${mx + 30 * mk},${my + 12} ${mx + 34 * mk},${my + 8} ${mx + 32 * mk},${my + 2} C${mx + 26 * mk},${my - 8} ${mx + 10 * mk},${my - 10} ${mx},${my - 6}Z" fill="${c.hair}" stroke="${shade(c.hair, -.4)}" stroke-width="2" stroke-linejoin="round"/>`;
    s += P`<path d="M${mx - 22},${my + 2} q6,-4 12,-3 M${mx + 22},${my + 2} q-6,-4 -12,-3 M${mx - 6},${my - 2} l0,4 M${mx + 6},${my - 2} l0,4" stroke="${shade(c.hair, -.25)}" stroke-width="1.3" fill="none" stroke-linecap="round"/>`;
    s += '</g>';
    // kính
    if (o.kinh !== false) {
      const gw = 18 * k;
      s += `<g id="kinh">`;
      const gL = gw * scL + 2, gR = gw * scR + 2, cL = eL + (t > 0 ? 5 * at : 0), cR = eR - (t < 0 ? 5 * at : 0);
      s += P`<ellipse cx="${cL}" cy="${ey}" rx="${gL}" ry="17" fill="#fff" fill-opacity=".12" stroke="${c.glasses}" stroke-width="2.8"/>`;
      s += P`<ellipse cx="${cR}" cy="${ey}" rx="${gR}" ry="17" fill="#fff" fill-opacity=".12" stroke="${c.glasses}" stroke-width="2.8"/>`;
      s += P`<path d="M${cL + gL},${ey - 3} Q${(cL + cR) / 2},${ey - 9} ${cR - gR},${ey - 3}" fill="none" stroke="${c.glasses}" stroke-width="2.8"/>`;
      s += P`<path d="M${cR + gR},${ey - 4} L${X + 70 * k},${ey - 10} M${cL - gL},${ey - 4} L${X - 70 * k},${ey - 10}" fill="none" stroke="${c.glasses}" stroke-width="2.4" opacity="${t ? .0 : 1}"/>`;
      s += P`<path d="M${cL - gL + 5},${ey - 9} l6,-5 M${cR - gR + 5},${ey - 9} l6,-5" stroke="#fff" stroke-width="2" opacity=".7" stroke-linecap="round"/>`;
      s += '</g>';
    }
    s += extras(u, c, e, eL, eR, ey + 4, X, Y + 4, 1);
    return s + '</g>';
  }


  // A continuous arm with a horizontal supporting palm. The wrist follows a scene-space target.
  function supportArm(u,c,S,target,old) {
    const [x,y] = target.map(Number);
    const wx=x+17, wy=y+4;
    const dx=wx-S[0],dy=wy-S[1],len=Math.max(1,Math.hypot(dx,dy));
    const bend=Math.min(old?40:29,Math.max(8, (old?175:125-len)*.25));
    const E=[(S[0]+wx)/2 + dy/len*bend,(S[1]+wy)/2-dx/len*bend];
    const M=[(S[0]*.64+E[0]*.36),(S[1]*.64+E[1]*.36)];
    const path=P`M${S[0]},${S[1]} Q${E[0]},${E[1]} ${wx},${wy}`;
    const sleevePath=old?path:P`M${S[0]},${S[1]} L${M[0]},${M[1]}`;
    const width=old?31:23;
    let s=P`<g data-part="support_arm" data-palm="${x},${y}"><path d="${path}" fill="none" stroke="${INK}" stroke-width="${width+5}" stroke-linecap="round"/><path d="${path}" fill="none" stroke="url(#${u}skin)" stroke-width="${width}" stroke-linecap="round"/><path d="${sleevePath}" fill="none" stroke="${INK}" stroke-width="${old?37:34}" stroke-linecap="round"/><path d="${sleevePath}" fill="none" stroke="url(#${u}shirt)" stroke-width="${old?31:28}" stroke-linecap="round"/>`;
    if(old) s+=P`<path d="M${wx-7},${wy-13} Q${wx+4},${wy} ${wx-7},${wy+13}" fill="none" stroke="${shade(c.shirt,-.3)}" stroke-width="2"/>`;
    s+=P`<g transform="translate(${x},${y})"><path d="M19,-8 C13,-10 7,-10 2,-8 L-15,-10 Q-23,-10 -23,-5 Q-23,-1 -16,0 L-24,1 Q-29,4 -24,8 Q-16,13 1,13 Q14,12 20,8Z" fill="url(#${u}skin)" stroke="${INK}" stroke-width="2.4" stroke-linejoin="round"/><path d="M-19,4 Q-9,7 -3,5 M-12,10 Q-5,11 0,8 M4,-5 Q10,-7 14,-3" fill="none" stroke="${shade(c.skin,-.32)}" stroke-width="1.4" stroke-linecap="round"/></g></g>`;
    return s;
  }

  function oldBody(u, c, e, t, opts = {}) {
    const X = 210 - t * 6, k = 1 - Math.abs(t) * .22;
    const sx = v => X + (v - 210) * k;
    let s = '';
    // gậy (bên phải người xem) – sau tay, trước chân
    const caneX = sx(322);
    const reach = opts.v2 && Array.isArray(opts.reach) ? opts.reach : null;
    const gesture = reach ? 1 : (opts.v2 ? Math.max(0, Math.min(1, Number(opts.gesture) || 0)) : 0);
    // chân + quần
    s += `<g id="chan" data-anchor="210,470">`;
    s += P`<path id="quan" d="M${sx(152)},${452} L${sx(268)},${452} C${sx(274)},${520} ${sx(278)},${590} ${sx(274)},${640} L${sx(220)},${640} C${sx(218)},${600} ${sx(214)},${560} ${sx(210)},${536} C${sx(206)},${560} ${sx(202)},${600} ${sx(200)},${640} L${sx(146)},${640} C${sx(142)},${590} ${sx(146)},${520} ${sx(152)},${452}Z" fill="url(#${u}pants)" stroke="${INK}" stroke-width="3" stroke-linejoin="round"/>`;
    s += P`<path d="M${sx(170)},${520} q8,30 2,60 M${sx(250)},${520} q-8,30 -2,60 M${sx(166)},${620} q10,-8 22,-4 M${sx(232)},${620} q10,-8 24,-2 M${sx(210)},${536} L${sx(210)},${490}" fill="none" stroke="${shade(c.pants, -.4)}" stroke-width="2" stroke-linecap="round"/>`;
    // dép quai hậu: bàn chân lộ ngón
    for (const [a, b] of [[sx(146), sx(202)], [sx(218), sx(274)]]) {
      const m = (a + b) / 2;
      s += P`<path d="M${a - 6},${676} C${a - 8},${686} ${b + 8},${686} ${b + 6},${676} L${b + 4},${670} L${a - 4},${670}Z" fill="${c.shoe}" stroke="${INK}" stroke-width="2.6" stroke-linejoin="round"/>`;
      s += P`<path d="M${a + 2},${638} C${a - 4},${652} ${a - 6},${664} ${a - 2},${672} C${a + 10},${676} ${b - 10},${676} ${b + 2},${672} C${b + 6},${664} ${b + 4},${652} ${b - 2},${638}Z" fill="url(#${u}skin)" stroke="${INK}" stroke-width="2.6" stroke-linejoin="round"/>`;
      for (let i = 0; i < 4; i++) s += P`<path d="M${a + 4 + i * 11},${672} q2,-5 6,-1" fill="none" stroke="${shade(c.skin, -.35)}" stroke-width="1.5" stroke-linecap="round"/>`;
      s += P`<path d="M${a - 2},${652} C${m - 10},${646} ${m + 10},${646} ${b + 2},${652} L${b + 3},${660} C${m + 10},${654} ${m - 10},${654} ${a - 3},${660}Z" fill="${c.shoeAcc}" stroke="${INK}" stroke-width="2.4" stroke-linejoin="round"/>`;
    }
    s += '</g>';
    // gậy
    s += P`<g id="gay" data-anchor="${f(caneX)},500"><path d="M${caneX - 4},${494} L${caneX - 4},${684} L${caneX + 5},${684} L${caneX + 5},${494}Z" fill="url(#${u}cane)" stroke="${INK}" stroke-width="2.4"/><path d="M${caneX},${498} C${caneX - 2},${470} ${caneX + 6},${458} ${caneX + 22},${460} C${caneX + 36},${462} ${caneX + 40},${478} ${caneX + 32},${490}" fill="none" stroke="${INK}" stroke-width="13" stroke-linecap="round"/><path d="M${caneX},${498} C${caneX - 2},${470} ${caneX + 6},${458} ${caneX + 22},${460} C${caneX + 36},${462} ${caneX + 40},${478} ${caneX + 32},${490}" fill="none" stroke="${c.cane}" stroke-width="8" stroke-linecap="round"/><rect x="${caneX - 6}" y="678" width="13" height="8" rx="3" fill="#2A2420"/></g>`;
    // cổ
    s += P`<path id="co" d="M${X - 18},${250} C${X - 18},${266} ${X - 20},${276} ${X - 24},${288} L${X + 24},${288} C${X + 20},${276} ${X + 18},${266} ${X + 18},${250}Z" fill="url(#${u}skinD)" stroke="${INK}" stroke-width="2.6"/>`;
    s += P`<path d="M${X - 8},${262} q8,6 16,0" fill="none" stroke="${shade(c.skin, -.3)}" stroke-width="1.5"/>`;
    // áo sơ mi dài tay, vai hơi gù (vai tròn, thấp)
    s += `<g id="ao" data-anchor="210,380">`;
    s += P`<path d="M${sx(186)},${282} C${sx(160)},${286} ${sx(136)},${296} ${sx(124)},${314} ${gesture > 0 ? P`C${sx(126)},${340} ${sx(134)},${380} ${sx(144)},${404}` : P`C${sx(110)},${336} ${sx(106)},${380} ${sx(104)},${420} C${sx(102)},${450} ${sx(104)},${476} ${sx(106)},${496} L${sx(136)},${496} C${sx(138)},${470} ${sx(140)},${440} ${sx(144)},${404}`} C${sx(146)},${430} ${sx(146)},${450} ${sx(142)},${472} C${sx(186)},${482} ${sx(234)},${482} ${sx(278)},${472} C${sx(274)},${450} ${sx(274)},${430} ${sx(276)},${404} C${sx(280)},${430} ${sx(284)},${452} ${sx(290)},${474} L${sx(318)},${470} C${sx(316)},${444} ${sx(312)},${400} ${sx(306)},${360} C${sx(302)},${334} ${sx(296)},${312} ${sx(280)},${300} C${sx(266)},${290} ${sx(248)},${286} ${sx(234)},${282}Z" fill="url(#${u}shirt)" stroke="${INK}" stroke-width="3" stroke-linejoin="round"/>`;
    // cổ áo bẻ
    s += P`<path d="M${sx(186)},${280} L${sx(178)},${300} L${sx(206)},${320} L${sx(210)},${300}Z M${sx(234)},${280} L${sx(242)},${300} L${sx(214)},${320} L${sx(210)},${300}Z" fill="${shade(c.shirt, .2)}" stroke="${INK}" stroke-width="2.6" stroke-linejoin="round"/>`;
    s += P`<path d="M${sx(210)},${318} L${sx(210)},${476}" stroke="${shade(c.shirt, -.35)}" stroke-width="2"/>`;
    for (const by of [340, 376, 412, 448]) s += P`<circle cx="${sx(213)}" cy="${by}" r="3.4" fill="${shade(c.shirt, .35)}" stroke="${shade(c.shirt, -.4)}" stroke-width="1.4"/>`;
    s += P`<path d="M${sx(228)},${346} L${sx(258)},${346} L${sx(258)},${374} Q${sx(243)},${380} ${sx(228)},${374}Z" fill="${shade(c.shirt, -.06)}" stroke="${shade(c.shirt, -.4)}" stroke-width="1.8"/>`;
    s += P`<path d="M${sx(144)},${404} C${sx(152)},${380} ${sx(150)},${350} ${sx(140)},${330} M${sx(276)},${404} C${sx(268)},${380} ${sx(270)},${350} ${sx(282)},${330} M${sx(118)},${440} q12,4 22,0 M${sx(300)},${440} q-12,4 -22,0 M${sx(170)},${466} q14,-8 30,-2 M${sx(224)},${468} q16,-8 32,0" fill="none" stroke="${shade(c.shirt, -.3)}" stroke-width="2" stroke-linecap="round"/>`;
    s += P`<path d="M${sx(290)},${330} C${sx(300)},${380} ${sx(306)},${430} ${sx(314)},${470} L${sx(296)},${472} C${sx(290)},${430} ${sx(286)},${380} ${sx(290)},${330}Z" fill="${shade(c.shirt, -.3)}" opacity=".3"/>`;
    // cổ tay áo
    if (!gesture) s += P`<path d="M${sx(106)},${484} L${sx(136)},${484} L${sx(136)},${498} L${sx(106)},${498}Z M${sx(290)},${462} L${sx(318)},${458} L${sx(320)},${472} L${sx(292)},${476}Z" fill="${shade(c.shirt, -.08)}" stroke="${INK}" stroke-width="2.4"/>`;
    s += '</g>';
    // bàn tay trái buông, bàn tay phải nắm gậy
    const hx = sx(121) + (t > 0 ? 16 * t : 0), hy = 514;
    if (!gesture) s += P`<g id="tay_trai" data-anchor="${f(sx(140))},300"><path id="ban_tay_trai" d="M${hx - 14},${hy - 16} C${hx - 20},${hy} ${hx - 16},${hy + 18} ${hx - 6},${hy + 24} C${hx + 2},${hy + 30} ${hx + 10},${hy + 26} ${hx + 14},${hy + 18} C${hx + 18},${hy + 6} ${hx + 16},${hy - 6} ${hx + 14},${hy - 16}Z" fill="url(#${u}skin)" stroke="${INK}" stroke-width="2.8" stroke-linejoin="round"/><path d="M${hx - 8},${hy + 6} q1,9 4,14 M${hx},${hy + 8} q1,8 3,14 M${hx + 7},${hy + 6} q1,7 1,12" fill="none" stroke="${shade(c.skin, -.32)}" stroke-width="1.5" stroke-linecap="round"/><path d="M${hx + 10},${hy - 8} C${hx + 22},${hy - 4} ${hx + 22},${hy + 8} ${hx + 14},${hy + 10}" fill="url(#${u}skin)" stroke="${INK}" stroke-width="2.4"/></g>`;
    if (reach) {
      s += supportArm(u,c,[sx(136),322],reach,true);
      s += P`<path d="M${sx(290)},462 L${sx(318)},458 L${sx(320)},472 L${sx(292)},476Z" fill="${shade(c.shirt,-.08)}" stroke="${INK}" stroke-width="2.4"/>`;
    } else if (gesture) {
      // Cánh tay tự do: đường cong liền áo, khuỷu và bàn tay đi cùng nhau; tay cầm gậy giữ nguyên.
      const ax = sx(136), ay = 322, ex = sx(115) - 14 * gesture, ey = 412 - 20 * gesture;
      const wx = sx(117) - 42 * gesture, wy = 488 - 100 * gesture;
      const d = P`M${ax},${ay} Q${ex},${ey} ${wx},${wy}`;
      const angle = Math.atan2(wx-ex, wy-ey) * -180 / Math.PI;
      s += P`<g id="tay_trai" data-anchor="${ax},${ay}"><path d="${d}" fill="none" stroke="${INK}" stroke-width="37" stroke-linecap="round"/><path d="${d}" fill="none" stroke="url(#${u}shirt)" stroke-width="31" stroke-linecap="round"/><g transform="translate(${wx},${wy}) rotate(${angle})"><path d="M-15,-8 Q0,-4 15,-8 L15,7 Q0,11 -15,7Z" fill="${shade(c.shirt,-.08)}" stroke="${INK}" stroke-width="2"/><path d="M-10,8 C-17,14 -16,30 -8,35 Q0,40 7,35 C15,29 13,17 8,11 Q17,4 13,0 Q6,0 2,8Z" fill="url(#${u}skin)" stroke="${INK}" stroke-width="2.3" stroke-linejoin="round"/><path d="M-6,22 Q-2,29 0,32 M2,20 Q6,25 6,29" fill="none" stroke="${shade(c.skin,-.32)}" stroke-width="1.3" stroke-linecap="round"/></g></g>`;
      s += P`<path d="M${sx(290)},${462} L${sx(318)},${458} L${sx(320)},${472} L${sx(292)},${476}Z" fill="${shade(c.shirt,-.08)}" stroke="${INK}" stroke-width="2.4"/>`;
    }
    const gx = caneX, gy = 490;
    s += P`<g id="tay_phai" data-anchor="${f(sx(280))},300"><path id="ban_tay_phai" d="M${gx - 16},${gy - 12} C${gx - 20},${gy + 2} ${gx - 16},${gy + 18} ${gx - 2},${gy + 20} C${gx + 12},${gy + 22} ${gx + 22},${gy + 12} ${gx + 20},${gy - 2} C${gx + 18},${gy - 14} ${gx + 8},${gy - 20} ${gx - 4},${gy - 20} C${gx - 10},${gy - 20} ${gx - 14},${gy - 16} ${gx - 16},${gy - 12}Z" fill="url(#${u}skin)" stroke="${INK}" stroke-width="2.8" stroke-linejoin="round"/><path d="M${gx - 12},${gy - 2} q10,2 18,-2 M${gx - 12},${gy + 8} q10,2 18,-2" fill="none" stroke="${shade(c.skin, -.32)}" stroke-width="1.6" stroke-linecap="round"/></g>`;
    return s;
  }

  // ======================================================================= NGHIÊNG 90° (quay sang trái người xem)
  function boyProfile(u, c, e) {
    const X = 214, Y = 202;
    let s = '';
    // chân sau, chân trước
    s += `<g id="chan">`;
    for (const [dx, dk] of [[10, -.12], [-10, 0]]) {
      s += P`<path d="M${X - 30 + dx},${462} C${X - 34 + dx},${520} ${X - 28 + dx},${580} ${X - 26 + dx},${632} L${X + 22 + dx},${632} C${X + 26 + dx},${580} ${X + 30 + dx},${520} ${X + 30 + dx},${462}Z" fill="${shade(c.pants, dk)}" stroke="${INK}" stroke-width="3" stroke-linejoin="round"/>`;
      s += P`<path d="M${X - 26 + dx},${622} L${X + 22 + dx},${622} L${X + 22 + dx},${634} L${X - 26 + dx},${634}Z" fill="${shade(c.pants, .18 + dk)}" stroke="${INK}" stroke-width="2.4"/>`;
      s += P`<path d="M${X + 20 + dx},${632} C${X + 26 + dx},${652} ${X + 24 + dx},${670} ${X + 18 + dx},${680} L${X - 56 + dx},${680} C${X - 70 + dx},${676} ${X - 70 + dx},${660} ${X - 54 + dx},${652} C${X - 40 + dx},${646} ${X - 30 + dx},${640} ${X - 26 + dx},${632}Z" fill="${shade(c.shoe, dk)}" stroke="${INK}" stroke-width="3" stroke-linejoin="round"/>`;
      s += P`<path d="M${X - 72 + dx},${674} C${X - 40 + dx},${680} ${X},${680} ${X + 22 + dx},${672} L${X + 22 + dx},${680} C${X},${688} ${X - 50 + dx},${688} ${X - 70 + dx},${682}Z" fill="${c.shoeAcc}" stroke="${INK}" stroke-width="2.4"/>`;
      s += P`<path d="M${X - 40 + dx},${648} l8,-8 M${X - 30 + dx},${652} l8,-8" stroke="${c.shoeAcc}" stroke-width="2.6" stroke-linecap="round"/>`;
    }
    s += P`<path d="M${X - 8},${560} q-8,10 -4,20" fill="none" stroke="${shade(c.pants, -.35)}" stroke-width="2" stroke-linecap="round"/></g>`;
    // cổ
    s += P`<path id="co" d="M${X - 14},${280} L${X - 14},${322} L${X + 22},${322} L${X + 22},${280}Z" fill="url(#${u}skinD)" stroke="${INK}" stroke-width="2.6"/>`;
    // thân áo nhìn nghiêng
    s += P`<g id="ao"><path d="M${X - 26},${316} C${X - 46},${330} ${X - 52},${370} ${X - 48},${410} C${X - 46},${440} ${X - 44},${462} ${X - 40},${478} C${X},${486} ${X + 30},${484} ${X + 46},${476} C${X + 50},${440} ${X + 52},${380} ${X + 44},${340} C${X + 40},${322} ${X + 30},${314} ${X + 18},${312}Z" fill="url(#${u}shirt)" stroke="${INK}" stroke-width="3" stroke-linejoin="round"/>`;
    s += P`<path d="M${X - 26},${316} C${X - 14},${326} ${X + 4},${326} ${X + 18},${312}" fill="none" stroke="${shade(c.shirt, -.3)}" stroke-width="5" stroke-linecap="round"/><path d="M${X - 36},${450} q16,-6 30,2 M${X + 30},${360} q-4,40 4,80" fill="none" stroke="${shade(c.shirt, -.28)}" stroke-width="2.2" stroke-linecap="round"/></g>`;
    // tay gần: tay áo + cánh tay + bàn tay
    s += P`<g id="tay_gan"><path d="M${X - 6},${396} C${X - 8},${430} ${X - 6},${460} ${X - 2},${498} L${X + 22},${498} C${X + 22},${460} ${X + 20},${430} ${X + 22},${396}Z" fill="url(#${u}skin)" stroke="${INK}" stroke-width="2.8"/>`;
    s += P`<path d="M${X - 18},${340} C${X - 20},${360} ${X - 18},${386} ${X - 12},${404} C${X + 4},${410} ${X + 22},${410} ${X + 30},${402} C${X + 34},${384} ${X + 34},${360} ${X + 26},${340} C${X + 14},${330} ${X - 8},${330} ${X - 18},${340}Z" fill="url(#${u}shirt)" stroke="${INK}" stroke-width="2.8"/>`;
    s += P`<path d="M${X - 6},${494} C${X - 14},${508} ${X - 12},${528} ${X},${534} C${X + 12},${538} ${X + 24},${528} ${X + 24},${514} C${X + 24},${504} ${X + 22},${498} ${X + 20},${494}Z" fill="url(#${u}skin)" stroke="${INK}" stroke-width="2.8"/><path d="M${X - 4},${508} q-6,6 -2,12" fill="none" stroke="${shade(c.skin, -.3)}" stroke-width="1.6"/></g>`;
    // đầu nhìn nghiêng: gáy tròn, trán, mũi nhỏ hếch, môi, cằm
    s += `<g id="dau" data-anchor="${X},290">`;
    s += P`<path id="mat_mat" d="M${X + 70},${Y - 10} C${X + 72},${Y - 76} ${X + 30},${Y - 96} ${X - 20},${Y - 92} C${X - 60},${Y - 88} ${X - 82},${Y - 56} ${X - 84},${Y - 12} C${X - 86},${Y + 4} ${X - 94},${Y + 18} ${X - 98},${Y + 30} C${X - 100},${Y + 36} ${X - 94},${Y + 40} ${X - 88},${Y + 40} C${X - 88},${Y + 50} ${X - 84},${Y + 58} ${X - 78},${Y + 62} C${X - 82},${Y + 70} ${X - 78},${Y + 80} ${X - 64},${Y + 84} C${X - 40},${Y + 94} ${X + 10},${Y + 92} ${X + 40},${Y + 70} C${X + 62},${Y + 52} ${X + 70},${Y + 24} ${X + 70},${Y - 10}Z" fill="url(#${u}skin)" stroke="${INK}" stroke-width="3" stroke-linejoin="round"/>`;
    s += P`<path id="tai_gan" d="M${X + 22},${Y - 6} C${X + 50},${Y - 18} ${X + 56},${Y + 28} ${X + 30},${Y + 36} C${X + 22},${Y + 38} ${X + 18},${Y + 30} ${X + 18},${Y + 24}Z" fill="url(#${u}skin)" stroke="${INK}" stroke-width="2.6"/><path d="M${X + 28},${Y + 2} C${X + 42},${Y + 2} ${X + 42},${Y + 22} ${X + 30},${Y + 24}" fill="none" stroke="${shade(c.skin, -.3)}" stroke-width="2" stroke-linecap="round"/>`;
    s += P`<path id="toc" d="M${X + 76},${Y + 10} C${X + 90},${Y - 70} ${X + 40},${Y - 124} ${X - 26},${Y - 114} C${X - 74},${Y - 106} ${X - 96},${Y - 70} ${X - 90},${Y - 40} C${X - 80},${Y - 50} ${X - 70},${Y - 52} ${X - 62},${Y - 48} C${X - 60},${Y - 60} ${X - 50},${Y - 64} ${X - 38},${Y - 62} C${X - 30},${Y - 74} ${X - 14},${Y - 72} ${X - 2},${Y - 64} C${X + 8},${Y - 50} ${X + 14},${Y - 34} ${X + 14},${Y - 16} C${X + 30},${Y - 22} ${X + 40},${Y - 12} ${X + 46},${Y + 4} C${X + 54},${Y - 6} ${X + 62},${Y - 4} ${X + 66},${Y + 6} C${X + 70},${Y + 14} ${X + 72},${Y + 18} ${X + 76},${Y + 10}Z" fill="url(#${u}hair)" stroke="${INK}" stroke-width="3" stroke-linejoin="round"/>`;
    s += P`<path d="M${X - 22},${Y - 114} C${X - 20},${Y - 136} ${X},${Y - 142} ${X + 14},${Y - 136} C${X + 2},${Y - 132} ${X - 6},${Y - 122} ${X - 4},${Y - 112}Z" fill="${c.hair}" stroke="${INK}" stroke-width="2.6"/><path d="M${X - 50},${Y - 88} C${X - 20},${Y - 106} ${X + 20},${Y - 104} ${X + 46},${Y - 84} M${X + 40},${Y - 60} C${X + 56},${Y - 46} ${X + 60},${Y - 26} ${X + 60},${Y - 8}" fill="none" stroke="${c.hairHi}" stroke-width="4" stroke-linecap="round"/>`;
    // mắt nghiêng
    const ex = X - 58, ey = Y + 8;
    s += eyeSide(u, 'mat', c, ex, ey, 11, 18, e, false);
    s += P`<path id="may" d="M${ex - 14},${ey - 28 - e.bi * .6} Q${ex},${ey - 36 - (e.bi + e.bo) * .4} ${ex + 14},${ey - 28 - e.bo * .6} Q${ex},${ey - 30 - (e.bi + e.bo) * .4} ${ex - 14},${ey - 22 - e.bi * .6}Z" fill="${c.brow}" stroke="${c.brow}" stroke-width="2" stroke-linejoin="round"/>`;
    s += P`<ellipse cx="${ex + 8}" cy="${ey + 32}" rx="16" ry="10" fill="url(#${u}blush)" opacity="${e.blush}"/>`;
    s += mouthSide(c, e.m, X - 80, Y + 62, false);
    if (e.tears) s += P`<path d="M${ex - 4},${ey + 14} C${ex - 8},${ey + 30} ${ex},${ey + 40} ${ex - 4},${ey + 58} C${ex + 2},${ey + 50} ${ex + 6},${ey + 34} ${ex + 2},${ey + 14}Z" fill="#8EC8F2" stroke="#5A9ED6" stroke-width="1.4"/>`;
    if (e.sweat) s += P`<path d="M${X + 4},${Y - 40} C${X - 2},${Y - 28} ${X - 4},${Y - 18} ${X + 4},${Y - 16} C${X + 12},${Y - 18} ${X + 10},${Y - 28} ${X + 4},${Y - 40}Z" fill="#BFE3FA" stroke="#5A9ED6" stroke-width="1.6"/>`;
    s += '</g>';
    return s;
  }

  function eyeSide(u, id, c, cx, cy, w, h, e, old) {
    let s = `<g id="${id}">`;
    if (e.smile) return s + P`<path d="M${cx - w},${cy + 2} Q${cx - 2},${cy - h * .9} ${cx + w},${cy}" fill="none" stroke="${INK}" stroke-width="3.6" stroke-linecap="round"/></g>`;
    const top = cy - h * e.eo, bot = cy + h * .85;
    const white = P`M${cx - w},${cy} C${cx - w},${top} ${cx + w * .6},${top - 2} ${cx + w},${cy - 2} C${cx + w * .6},${bot} ${cx - w * .6},${bot} ${cx - w},${cy}Z`;
    s += `<clipPath id="${u}${id}c"><path d="${white}"/></clipPath><path d="${white}" fill="#FFFDF8"/>`;
    const r = h * (old ? .6 : .62) * (e.pupil || 1);
    s += P`<g clip-path="url(#${u}${id}c)"><ellipse cx="${cx - w * .3}" cy="${cy + 1}" rx="${r * .6}" ry="${r}" fill="url(#${u}iris)"/><ellipse cx="${cx - w * .4}" cy="${cy + 1}" rx="${r * .3}" ry="${r * .5}" fill="#120A06"/><circle cx="${cx - w * .2}" cy="${cy - r * .4}" r="${r * .26}" fill="#fff"/></g>`;
    s += P`<path d="M${cx - w - 2},${cy + 1} C${cx - w},${top - 2} ${cx + w * .6},${top - 4} ${cx + w + 2},${cy - 3}" fill="none" stroke="${INK}" stroke-width="${old ? 3 : 4}" stroke-linecap="round"/>`;
    if (!old) s += P`<path d="M${cx - w - 1},${cy - 3} l-7,-6" stroke="${INK}" stroke-width="2.4" stroke-linecap="round"/>`;
    return s + '</g>';
  }

  function mouthSide(c, m, x, y, old) {
    const st = `stroke="${INK}" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"`;
    const dark = '#6E2B25';
    const map = {
      cuoi: P`<path d="M${x},${y - 2} Q${x + 10},${y + 8} ${x + 20},${y - 4}" fill="none" ${st}/>`,
      cuoi_to: P`<path d="M${x - 2},${y - 6} Q${x + 12},${y - 2} ${x + 22},${y - 8} Q${x + 20},${y + 16} ${x + 4},${y + 16} Q${x - 4},${y + 8} ${x - 2},${y - 6}Z" fill="${dark}" ${st}/>`,
      buon: P`<path d="M${x},${y + 4} Q${x + 10},${y - 4} ${x + 18},${y + 6}" fill="none" ${st}/>`,
      khoc: P`<path d="M${x - 2},${y + 6} Q${x + 8},${y - 6} ${x + 18},${y + 8} Q${x + 8},${y + 6} ${x - 2},${y + 6}Z" fill="${dark}" ${st}/>`,
      gian: P`<path d="M${x},${y + 4} L${x + 18},${y} L${x + 18},${y + 6} L${x},${y + 9}Z" fill="#fff" ${st}/>`,
      o: P`<ellipse cx="${x + 6}" cy="${y + 5}" rx="6" ry="9" fill="${dark}" ${st}/>`,
      so: P`<path d="M${x - 2},${y + 2} q5,-4 10,0 t10,0 Q${x + 14},${y + 14} ${x + 2},${y + 12}Z" fill="${dark}" ${st}/>`,
      nghi: P`<path d="M${x},${y + 2} Q${x + 8},${y} ${x + 16},${y - 4}" fill="none" ${st}/>`,
      noi: P`<path d="M${x - 2},${y - 2} Q${x + 10},${y} ${x + 18},${y - 2} Q${x + 14},${y + 12} ${x + 2},${y + 12}Z" fill="${dark}" ${st}/>`
    };
    return `<g id="mieng">${map[m] || P`<path d="M${x},${y} Q${x + 8},${y + 4} ${x + 16},${y}" fill="none" ${st}/>`}</g>`;
  }

  function oldProfile(u, c, e, o) {
    const X = 220, Y = 182;
    let s = '';
    s += `<g id="chan">`;
    for (const [dx, dk] of [[10, -.15], [-12, 0]]) {
      s += P`<path d="M${X - 34 + dx},${452} C${X - 36 + dx},${520} ${X - 32 + dx},${590} ${X - 28 + dx},${640} L${X + 22 + dx},${640} C${X + 26 + dx},${590} ${X + 30 + dx},${520} ${X + 26 + dx},${452}Z" fill="${shade(c.pants, dk)}" stroke="${INK}" stroke-width="3" stroke-linejoin="round"/>`;
      s += P`<path d="M${X + 20 + dx},${640} C${X + 24 + dx},${656} ${X + 18 + dx},${670} ${X + 12 + dx},${674} L${X - 50 + dx},${674} C${X - 62 + dx},${672} ${X - 62 + dx},${660} ${X - 50 + dx},${654} C${X - 40 + dx},${650} ${X - 30 + dx},${644} ${X - 26 + dx},${640}Z" fill="url(#${u}skin)" stroke="${INK}" stroke-width="2.6" stroke-linejoin="round"/>`;
      s += P`<path d="M${X - 64 + dx},${674} L${X + 18 + dx},${674} L${X + 18 + dx},${684} L${X - 62 + dx},${684}Z" fill="${shade(c.shoe, dk)}" stroke="${INK}" stroke-width="2.4"/><path d="M${X - 36 + dx},${652} L${X - 30 + dx},${674}" stroke="${c.shoeAcc}" stroke-width="7"/>`;
    }
    s += '</g>';
    // gậy phía trước
    s += P`<g id="gay"><path d="M${X - 92},${470} L${X - 104},${684} L${X - 95},${684} L${X - 83},${470}Z" fill="url(#${u}cane)" stroke="${INK}" stroke-width="2.4"/><path d="M${X - 88},${474} C${X - 86},${446} ${X - 76},${436} ${X - 60},${440} C${X - 46},${444} ${X - 44},${460} ${X - 52},${470}" fill="none" stroke="${INK}" stroke-width="13" stroke-linecap="round"/><path d="M${X - 88},${474} C${X - 86},${446} ${X - 76},${436} ${X - 60},${440} C${X - 46},${444} ${X - 44},${460} ${X - 52},${470}" fill="none" stroke="${c.cane}" stroke-width="8" stroke-linecap="round"/></g>`;
    // thân hơi khom về phía trước
    s += `<g id="than" transform="rotate(-8 ${X} 470)">`;
    s += P`<path id="co" d="M${X - 24},${248} L${X - 18},${292} L${X + 16},${292} L${X + 12},${248}Z" fill="url(#${u}skinD)" stroke="${INK}" stroke-width="2.6"/>`;
    s += P`<g id="ao"><path d="M${X - 30},${284} C${X - 54},${300} ${X - 58},${360} ${X - 54},${410} C${X - 52},${440} ${X - 50},${462} ${X - 46},${476} C${X},${484} ${X + 30},${482} ${X + 46},${474} C${X + 52},${430} ${X + 56},${360} ${X + 46},${314} C${X + 40},${292} ${X + 28},${284} ${X + 14},${282}Z" fill="url(#${u}shirt)" stroke="${INK}" stroke-width="3" stroke-linejoin="round"/>`;
    s += P`<path d="M${X - 30},${282} L${X - 42},${300} L${X - 20},${312} L${X - 12},${292}Z" fill="${shade(c.shirt, .2)}" stroke="${INK}" stroke-width="2.4" stroke-linejoin="round"/>`;
    s += P`<path d="M${X - 40},${330} L${X - 40},${470} M${X + 34},${330} q-6,60 2,130" fill="none" stroke="${shade(c.shirt, -.3)}" stroke-width="2" stroke-linecap="round"/></g>`;
    // tay gần vươn ra trước nắm gậy
    s += P`<g id="tay_gan"><path d="M${X - 10},${306} C${X - 24},${330} ${X - 34},${370} ${X - 48},${400} C${X - 58},${424} ${X - 66},${440} ${X - 70},${452} L${X - 48},${462} C${X - 42},${446} ${X - 34},${426} ${X - 24},${404} C${X - 10},${374} ${X + 6},${344} ${X + 12},${318}Z" fill="url(#${u}shirt)" stroke="${INK}" stroke-width="2.8" stroke-linejoin="round"/><path d="M${X - 72},${448} L${X - 48},${458} L${X - 52},${468} L${X - 76},${458}Z" fill="${shade(c.shirt, -.08)}" stroke="${INK}" stroke-width="2.2"/></g>`;
    // đầu nghiêng, hơi chúi về trước
    s += `<g id="dau" transform="rotate(4 ${X} 260)">`;
    s += P`<path id="mat_mat" d="M${X + 62},${Y - 12} C${X + 64},${Y - 76} ${X + 26},${Y - 100} ${X - 14},${Y - 98} C${X - 52},${Y - 96} ${X - 70},${Y - 66} ${X - 70},${Y - 22} C${X - 70},${Y - 4} ${X - 78},${Y + 6} ${X - 86},${Y + 24} C${X - 90},${Y + 34} ${X - 86},${Y + 40} ${X - 76},${Y + 40} C${X - 76},${Y + 50} ${X - 70},${Y + 60} ${X - 64},${Y + 64} C${X - 66},${Y + 72} ${X - 60},${Y + 80} ${X - 48},${Y + 82} C${X - 20},${Y + 90} ${X + 20},${Y + 82} ${X + 40},${Y + 62} C${X + 58},${Y + 42} ${X + 62},${Y + 18} ${X + 62},${Y - 12}Z" fill="url(#${u}skin)" stroke="${INK}" stroke-width="3" stroke-linejoin="round"/>`;
    s += P`<path id="tai_gan" d="M${X + 16},${Y - 14} C${X + 46},${Y - 28} ${X + 52},${Y + 24} ${X + 30},${Y + 40} C${X + 22},${Y + 46} ${X + 14},${Y + 40} ${X + 14},${Y + 30}Z" fill="url(#${u}skin)" stroke="${INK}" stroke-width="2.6"/><path d="M${X + 22},${Y - 4} C${X + 38},${Y - 4} ${X + 38},${Y + 20} ${X + 26},${Y + 28}" fill="none" stroke="${shade(c.skin, -.3)}" stroke-width="2" stroke-linecap="round"/>`;
    s += P`<path id="toc" d="M${X + 66},${Y + 4} C${X + 72},${Y - 30} ${X + 64},${Y - 56} ${X + 46},${Y - 70} C${X + 44},${Y - 58} ${X + 36},${Y - 52} ${X + 28},${Y - 54} C${X + 34},${Y - 40} ${X + 30},${Y - 24} ${X + 10},${Y - 22} C${X + 16},${Y - 32} ${X + 14},${Y - 40} ${X + 6},${Y - 44} C${X + 4},${Y - 30} ${X},${Y - 20} ${X - 4},${Y - 12} C${X + 10},${Y - 8} ${X + 20},${Y + 4} ${X + 40},${Y + 8} C${X + 50},${Y + 10} ${X + 58},${Y + 10} ${X + 66},${Y + 4}Z" fill="${c.hair}" stroke="${shade(c.hair, -.38)}" stroke-width="2" stroke-linejoin="round"/>`;
    s += P`<path d="M${X - 50},${Y - 50} Q${X - 36},${Y - 56} ${X - 20},${Y - 54} M${X - 52},${Y - 40} Q${X - 40},${Y - 44} ${X - 26},${Y - 42}" fill="none" stroke="${shade(c.skin, -.28)}" stroke-width="1.6" stroke-linecap="round"/>`;
    const ex = X - 46, ey = Y + 4;
    s += eyeSide(u, 'mat', c, ex, ey, 9, 11, e, true);
    s += P`<path d="M${ex + 10},${ey - 2} l9,-4 M${ex + 11},${ey + 3} l10,1" stroke="${shade(c.skin, -.32)}" stroke-width="1.5" stroke-linecap="round"/>`;
    s += P`<path id="may" d="M${ex - 14},${ey - 18 - e.bi * .5} Q${ex},${ey - 28 - (e.bi + e.bo) * .4} ${ex + 18},${ey - 16 - e.bo * .5} Q${ex + 20},${ey - 10} ${ex + 12},${ey - 10} Q${ex},${ey - 18} ${ex - 14},${ey - 12 - e.bi * .5}Z" fill="${c.brow}" stroke="${shade(c.brow, -.35)}" stroke-width="1.6" stroke-linejoin="round"/>`;
    s += P`<path id="mui" d="M${X - 70},${Y - 2} C${X - 84},${Y + 18} ${X - 96},${Y + 30} ${X - 88},${Y + 38} C${X - 82},${Y + 42} ${X - 74},${Y + 40} ${X - 70},${Y + 36}" fill="url(#${u}skin)" stroke="${INK}" stroke-width="2.6" stroke-linejoin="round"/>`;
    s += P`<path d="M${X - 64},${Y + 30} C${X - 52},${Y + 40} ${X - 50},${Y + 52} ${X - 52},${Y + 62}" fill="none" stroke="${shade(c.skin, -.28)}" stroke-width="1.8" stroke-linecap="round"/>`;
    s += mouthSide(c, e.m, X - 72, Y + 58, true);
    s += P`<path id="ria" d="M${X - 74},${Y + 42} C${X - 82},${Y + 46} ${X - 84},${Y + 56} ${X - 78},${Y + 58} C${X - 70},${Y + 58} ${X - 64},${Y + 52} ${X - 56},${Y + 52} C${X - 58},${Y + 44} ${X - 66},${Y + 40} ${X - 74},${Y + 42}Z" fill="${c.hair}" stroke="${shade(c.hair, -.4)}" stroke-width="1.8"/>`;
    if (o.kinh !== false) s += P`<g id="kinh"><rect x="${ex - 16}" y="${ey - 12}" width="22" height="24" rx="8" fill="#fff" fill-opacity=".12" stroke="${c.glasses}" stroke-width="3"/><path d="M${ex + 6},${ey - 4} L${X + 18},${Y - 6}" stroke="${c.glasses}" stroke-width="3"/></g>`;
    if (e.tears) s += P`<path d="M${ex - 2},${ey + 10} C${ex - 6},${ey + 24} ${ex + 2},${ey + 32} ${ex - 2},${ey + 46} C${ex + 4},${ey + 40} ${ex + 6},${ey + 28} ${ex + 2},${ey + 10}Z" fill="#8EC8F2" stroke="#5A9ED6" stroke-width="1.4"/>`;
    s += '</g></g>';
    // bàn tay nắm gậy
    s += P`<path id="ban_tay" d="M${X - 74},${458} C${X - 82},${470} ${X - 76},${484} ${X - 64},${484} C${X - 52},${484} ${X - 46},${474} ${X - 48},${462} C${X - 52},${452} ${X - 66},${450} ${X - 74},${458}Z" fill="url(#${u}skin)" stroke="${INK}" stroke-width="2.6"/><path d="M${X - 72},${468} q10,2 20,-2 M${X - 70},${476} q8,2 16,-2" fill="none" stroke="${shade(c.skin, -.3)}" stroke-width="1.5"/>`;
    return s;
  }

  // ======================================================================= PHÍA SAU
  function boyBack(u, c) {
    const X = 210, Y = 202;
    let s = '';
    // chân + giày nhìn từ sau (gót giày)
    s += P`<g id="chan"><path d="M148,462 L272,462 C276,520 280,584 276,632 L222,632 C220,592 216,560 210,540 C204,560 200,592 198,632 L144,632 C140,584 144,520 148,462Z" fill="url(#${u}pants)" stroke="${INK}" stroke-width="3" stroke-linejoin="round"/>`;
    s += P`<path d="M166,500 q12,6 24,0 M230,500 q12,6 24,0 M210,470 L210,540" fill="none" stroke="${shade(c.pants, -.35)}" stroke-width="2" stroke-linecap="round"/><path d="M144,622 L198,622 L198,634 L144,634Z M222,622 L276,622 L276,634 L222,634Z" fill="${shade(c.pants, .18)}" stroke="${INK}" stroke-width="2.4"/>`;
    for (const a of [142, 220]) s += P`<path d="M${a},${630} L${a + 58},${630} C${a + 62},${650} ${a + 62},${670} ${a + 56},${680} C${a + 40},${686} ${a + 18},${686} ${a + 2},${680} C${a - 4},${670} ${a - 4},${650} ${a},${630}Z" fill="${c.shoe}" stroke="${INK}" stroke-width="3"/><path d="M${a + 2},${672} L${a + 56},${672} L${a + 56},${680} C${a + 40},${688} ${a + 18},${688} ${a + 2},${680}Z" fill="${c.shoeAcc}" stroke="${INK}" stroke-width="2.4"/><path d="M${a + 20},${640} L${a + 38},${640} L${a + 36},${660} L${a + 22},${660}Z" fill="${c.shoeAcc}" stroke="${INK}" stroke-width="2"/>`;
    s += '</g>';
    for (const o of [-1, 1]) s += P`<path d="M${210 + o * 92},${388} C${210 + o * 100},${420} ${210 + o * 104},${460} ${210 + o * 96},${500} C${210 + o * 102},${514} ${210 + o * 100},${532} ${210 + o * 88},${536} C${210 + o * 76},${536} ${210 + o * 70},${520} ${210 + o * 72},${500} C${210 + o * 74},${460} ${210 + o * 72},${424} ${210 + o * 66},${392}Z" fill="url(#${u}skin)" stroke="${INK}" stroke-width="2.8" stroke-linejoin="round"/>`;
    s += P`<path id="co" d="M191,280 L189,322 L231,322 L229,280Z" fill="url(#${u}skinD)" stroke="${INK}" stroke-width="2.6"/>`;
    s += P`<g id="ao"><path d="M188,316 C170,318 152,322 138,330 C118,342 104,364 96,394 C108,402 124,406 140,404 C144,394 146,386 150,378 C150,410 146,444 144,476 C186,486 234,486 276,476 C274,444 270,410 270,378 C274,386 276,394 280,404 C296,406 312,402 324,394 C316,364 302,342 282,330 C268,322 250,318 232,316 C226,322 194,322 188,316Z" fill="url(#${u}shirt)" stroke="${INK}" stroke-width="3" stroke-linejoin="round"/>`;
    s += P`<path d="M188,316 C196,322 224,322 232,316" fill="none" stroke="${shade(c.shirt, -.3)}" stroke-width="5"/><path d="M210,330 L210,470 M160,360 q20,20 0,50 M260,360 q-20,20 0,50" fill="none" stroke="${shade(c.shirt, -.22)}" stroke-width="2.2" stroke-linecap="round" opacity=".8"/></g>`;
    // đầu phía sau: toàn tóc, tai hai bên
    s += `<g id="dau">`;
    for (const o of [-1, 1]) s += P`<path d="M${X + o * 86},${Y - 6} C${X + o * 112},${Y - 16} ${X + o * 116},${Y + 26} ${X + o * 92},${Y + 34} C${X + o * 86},${Y + 36} ${X + o * 82},${Y + 30} ${X + o * 82},${Y + 24}" fill="url(#${u}skin)" stroke="${INK}" stroke-width="2.6"/>`;
    s += P`<path id="toc" d="M${X - 92},${Y + 6} C${X - 100},${Y - 80} ${X - 54},${Y - 118} ${X},${Y - 118} C${X + 54},${Y - 118} ${X + 100},${Y - 80} ${X + 92},${Y + 6} C${X + 90},${Y + 40} ${X + 70},${Y + 66} ${X + 54},${Y + 72} C${X + 50},${Y + 60} ${X + 40},${Y + 56} ${X + 30},${Y + 66} C${X + 20},${Y + 56} ${X + 8},${Y + 56} ${X},${Y + 70} C${X - 8},${Y + 56} ${X - 20},${Y + 56} ${X - 30},${Y + 66} C${X - 40},${Y + 56} ${X - 50},${Y + 60} ${X - 54},${Y + 72} C${X - 70},${Y + 66} ${X - 90},${Y + 40} ${X - 92},${Y + 6}Z" fill="url(#${u}hair)" stroke="${INK}" stroke-width="3" stroke-linejoin="round"/>`;
    s += P`<path d="M${X - 4},${Y - 30} m-8,0 a8,8 0 1,0 16,0 a8,8 0 1,0 -16,0" fill="none" stroke="${c.hairHi}" stroke-width="3"/><path d="M${X - 60},${Y - 70} C${X - 30},${Y - 96} ${X + 30},${Y - 96} ${X + 60},${Y - 70} M${X - 70},${Y - 10} C${X - 60},${Y + 20} ${X - 40},${Y + 40} ${X - 20},${Y + 46}" fill="none" stroke="${c.hairHi}" stroke-width="4" stroke-linecap="round"/>`;
    s += P`<path d="M${X - 6},${Y - 118} C${X - 4},${Y - 140} ${X + 18},${Y - 146} ${X + 32},${Y - 140} C${X + 18},${Y - 136} ${X + 10},${Y - 126} ${X + 12},${Y - 114}Z" fill="${c.hair}" stroke="${INK}" stroke-width="2.6"/>`;
    s += '</g>';
    return s;
  }

  function oldBack(u, c) {
    const X = 210, Y = 176;
    let s = '';
    s += P`<g id="chan"><path d="M152,452 L268,452 C274,520 278,590 274,640 L220,640 C218,600 214,560 210,536 C206,560 202,600 200,640 L146,640 C142,590 146,520 152,452Z" fill="url(#${u}pants)" stroke="${INK}" stroke-width="3" stroke-linejoin="round"/>`;
    for (const a of [148, 222]) s += P`<path d="M${a},${638} L${a + 52},${638} C${a + 56},${656} ${a + 54},${668} ${a + 50},${674} L${a + 2},${674} C${a - 2},${668} ${a - 4},${656} ${a},${638}Z" fill="url(#${u}skin)" stroke="${INK}" stroke-width="2.6"/><path d="M${a - 4},${672} L${a + 56},${672} L${a + 56},${684} L${a - 4},${684}Z" fill="${c.shoe}" stroke="${INK}" stroke-width="2.4"/><path d="M${a + 4},${660} L${a + 48},${660}" stroke="${c.shoeAcc}" stroke-width="6"/>`;
    s += '</g>';
    s += P`<g id="gay"><path d="M94,494 L94,684 L103,684 L103,494Z" fill="url(#${u}cane)" stroke="${INK}" stroke-width="2.4"/><path d="M98,498 C96,470 90,458 74,460 C60,462 56,478 64,490" fill="none" stroke="${INK}" stroke-width="13" stroke-linecap="round"/><path d="M98,498 C96,470 90,458 74,460 C60,462 56,478 64,490" fill="none" stroke="${c.cane}" stroke-width="8" stroke-linecap="round"/></g>`;
    s += P`<path id="co" d="M192,246 L188,288 L232,288 L228,246Z" fill="url(#${u}skinD)" stroke="${INK}" stroke-width="2.6"/>`;
    s += P`<g id="ao"><path d="M186,282 C160,286 136,296 124,314 C110,336 106,380 104,420 C102,450 104,476 106,496 L136,496 C138,470 140,440 144,404 C146,430 146,450 142,472 C186,482 234,482 278,472 C274,450 274,430 276,404 C280,430 284,452 290,474 L318,470 C316,444 312,400 306,360 C302,334 296,312 280,300 C266,290 248,286 234,282 C226,292 194,292 186,282Z" fill="url(#${u}shirt)" stroke="${INK}" stroke-width="3" stroke-linejoin="round"/>`;
    s += P`<path d="M182,280 C190,296 230,296 238,280 L236,292 C226,302 194,302 184,292Z" fill="${shade(c.shirt, .15)}" stroke="${INK}" stroke-width="2.4"/><path d="M150,330 C180,350 240,350 270,330 M210,350 L210,470" fill="none" stroke="${shade(c.shirt, -.3)}" stroke-width="2" stroke-linecap="round"/></g>`;
    s += P`<path d="M110,496 C106,512 108,530 120,536 C132,540 140,528 138,514 L136,496Z" fill="url(#${u}skin)" stroke="${INK}" stroke-width="2.6"/><path d="M84,484 C80,496 86,510 98,510 C110,510 114,498 110,486Z" fill="url(#${u}skin)" stroke="${INK}" stroke-width="2.6"/>`;
    s += `<g id="dau" transform="translate(0,6)">`;
    for (const o of [-1, 1]) s += P`<path d="M${X + o * 68},${Y - 12} C${X + o * 96},${Y - 26} ${X + o * 102},${Y + 22} ${X + o * 86},${Y + 40} C${X + o * 80},${Y + 48} ${X + o * 70},${Y + 46} ${X + o * 68},${Y + 34}" fill="url(#${u}skin)" stroke="${INK}" stroke-width="2.6"/>`;
    s += P`<path d="M${X - 74},${Y} C${X - 78},${Y - 70} ${X - 40},${Y - 100} ${X},${Y - 100} C${X + 40},${Y - 100} ${X + 78},${Y - 70} ${X + 74},${Y} C${X + 72},${Y + 50} ${X + 40},${Y + 76} ${X},${Y + 78} C${X - 40},${Y + 76} ${X - 72},${Y + 50} ${X - 74},${Y}Z" fill="url(#${u}skin)" stroke="${INK}" stroke-width="3"/>`;
    s += P`<path id="toc" d="M${X - 76},${Y - 4} C${X - 80},${Y - 40} ${X - 70},${Y - 62} ${X - 56},${Y - 74} C${X - 50},${Y - 60} ${X - 30},${Y - 56} ${X},${Y - 58} C${X + 30},${Y - 56} ${X + 50},${Y - 60} ${X + 56},${Y - 74} C${X + 70},${Y - 62} ${X + 80},${Y - 40} ${X + 76},${Y - 4} C${X + 72},${Y + 40} ${X + 44},${Y + 70} ${X},${Y + 72} C${X - 44},${Y + 70} ${X - 72},${Y + 40} ${X - 76},${Y - 4}Z" fill="${c.hair}" stroke="${shade(c.hair, -.38)}" stroke-width="2.2"/>`;
    s += P`<path d="M${X - 50},${Y - 20} q20,10 40,4 M${X + 10},${Y - 16} q22,8 40,-6 M${X - 40},${Y + 20} q20,10 40,2 M${X + 4},${Y + 24} q18,6 34,-4" fill="none" stroke="${shade(c.hair, -.2)}" stroke-width="1.8" stroke-linecap="round"/>`;
    s += P`<ellipse cx="${X}" cy="${Y - 76}" rx="40" ry="16" fill="#fff" opacity=".2"/>`;
    s += '</g>';
    return s;
  }

  // ======================================================================= KHUNG XƯƠNG CẬU BÉ (tay, áo, chân)
  // Kỹ thuật "2 lượt": mọi đoạn da (vai→khuỷu→cổ tay→bàn tay) được vẽ 1 lần bằng mực phình to (viền),
  // rồi 1 lần bằng màu da. Các đoạn hòa thành một khối liền, không có đường nối ở khuỷu hay cổ tay.
  // Nhóm lồng nhau: canh_tay_tren > (khuyu, cang_tay > ban_tay). Mỗi nhóm có tâm xoay đúng tại khớp.
  const RAD = Math.PI / 180;
  const POSES = {
    dung: { ten: 'Đứng', L: { d: 9, k: 6, w: 0, h: 'mo' }, R: { d: 9, k: 6, w: 0, h: 'mo' } },
    vay_tay: { ten: 'Vẫy tay', L: { d: 9, k: 6, w: 0, h: 'mo' }, R: { d: 104, k: -62, w: -6, h: 'vay' } },
    khoanh_tay: { ten: 'Khoanh tay', L: { d: 2, k: 100, w: 20, h: 'nam' }, R: { d: 0, k: 118, w: 24, h: 'nam' } },
    gai_dau: { ten: 'Gãi đầu', L: { d: 9, k: 6, w: 0, h: 'mo' }, R: { d: 158, k: -34, w: 14, h: 'mo' } },
    om_sach: { ten: 'Ôm sách', L: { d: 9, k: 6, w: 0, h: 'mo' }, R: { d: 10, k: 98, w: 10, h: 'nam' }, obj: 'sach' },
    chong_hong: { ten: 'Chống hông', L: { d: 38, k: 108, w: 20, h: 'nam' }, R: { d: 38, k: 108, w: 20, h: 'nam' } }
  };

  function cap(L, r0, r1, b) {      // khối thuôn dọc trục +y, hai đầu tròn
    b = b || 0;
    return P`M${-r0},0 C${-r0 - b},${L * .35} ${-r1 - b * .5},${L * .75} ${-r1},${L} A${r1} ${r1} 0 0 0 ${r1},${L} C${r1 + b * .5},${L * .75} ${r0 + b},${L * .35} ${r0},0 A${r0} ${r0} 0 0 0 ${-r0},0Z`;
  }
  const capP = (tr, L, r0, r1, b) => `<path transform="${tr}" d="${cap(L, r0, r1, b)}"/>`;

  function handSkin(shape, c) {
    const det = `fill="none" stroke="${shade(c.skin, -.32)}" stroke-width="1.5" stroke-linecap="round"`;
    let sk = '', d = '';
    if (shape === 'vay') {
      sk += P`<path d="M-11,-3 C-12.5,8 -13,18 -11.5,25 L11.5,25 C13,17 12.5,8 11,-3Z"/>`;
      [15, 18, 17.5, 14].forEach((len, i) => { sk += capP(P`translate(${-7.8 + 5.2 * i},21) rotate(${(1.5 - i) * 7})`, len, 4.2, 3.6); });
      sk += capP('translate(10,8) rotate(-58)', 13, 4.8, 4.2);
      d += `<path d="M-6,9 q4,7 11,6 M-3,4 q3,3 7,3" ${det}/>`;
    } else if (shape === 'nam') {
      sk += P`<path d="M-10,-3 C-11.5,6 -12.5,18 -10,25 C-6,30 5,30 10,26 C12.5,17 11.5,6 10,-3Z"/>`;
      sk += capP('translate(-9,5) rotate(-62)', 12, 4.6, 4.2);
      d += `<path d="M-10,13 q5,-1.5 9,1 M-10,18.5 q5,-1.5 9,1 M-9,24 q4,-1 8,1" ${det}/>`;
    } else {   // mo: thả lỏng, ngón hơi cong
      sk += P`<path d="M-9,-3 C-10.5,6 -11.5,14 -10.5,21 L10,21 C11,13 10.5,5 9,-3Z"/>`;
      sk += P`<path d="M-10.5,17 C-11.5,28 -7,36.5 -1,37 C5,37.5 10,30 10,17Z"/>`;
      sk += capP('translate(-8,5) rotate(28)', 15, 4.6, 4);
      d += `<path d="M-5,24 q.5,7 2,11 M0,25 q.5,6 1.5,11 M5,24 q.3,5 .8,9" ${det}/>`;
    }
    return { sk, d };
  }

  // FK: trả vị trí khớp theo thế giới
  function armFK(S, o, p) {
    const L1 = 66, L2 = 60, fs = p.fs || 1;
    const a1 = p.d * RAD, a2 = (p.d - p.k) * RAD;
    const E = [S[0] + o * L1 * Math.sin(a1), S[1] + L1 * Math.cos(a1)];
    const W = [E[0] + o * L2 * fs * Math.sin(a2), E[1] + L2 * fs * Math.cos(a2)];
    return { E, W, L1, L2 };
  }

  // Một cánh tay hoàn chỉnh: defs (hình), 2 lượt vẽ, tay áo biến dạng
  function rigArm(u, c, side, S, p, T, A) {
    const o = side === 'phai' ? 1 : -1, id = n => `${u}${n}_${side}`;
    const { E, W, L1, L2 } = armFK(S, o, p);
    const fs = p.fs || 1, hs = handSkin(p.h, c);
    const kAbs = Math.abs(p.k), crease = Math.min(1, Math.max(0, (kAbs - 20) / 50));
    const cx = p.k >= 0 ? -1 : 1;             // phía lõm của khuỷu
    const skinDet = `fill="none" stroke="${shade(c.skin, -.3)}" stroke-width="1.6" stroke-linecap="round"`;
    // --- hình học lồng nhau (dùng lại bằng <use>)
    let g = `<g id="${id('canh_tay_tren')}" data-part="canh_tay_tren_${side}" data-pivot="${f(S[0])},${f(S[1])}" transform="translate(${f(S[0])},${f(S[1])}) scale(${o},1) rotate(${f(-p.d)})">`;
    g += `<path d="${cap(L1, 14, 11.2, 1.5)}"/>`;
    g += `<path d="M-12.6,43 Q0,49 12.6,43 L12.4,52 Q0,56 -12.4,52Z" fill="${shade(c.skin, -.3)}" opacity=".35"/>`;           // bóng tay áo đổ xuống
    g += `<g id="${id('cang_tay')}" data-part="cang_tay_${side}" data-pivot="${f(E[0])},${f(E[1])}" transform="translate(0,${L1}) rotate(${f(p.k)}) scale(1,${f(fs)})">`;
    g += `<path d="${cap(L2, 11.2, 9, 1.2)}"/>`;
    g += `<g id="${id('khuyu')}" data-part="khuyu_${side}" data-pivot="${f(E[0])},${f(E[1])}" opacity="${f(crease)}"><path d="M${cx * 4},-6 q${cx * 6},5 ${cx * 4},12" ${skinDet}/></g>`;
    g += `<path d="M5,10 C6,26 6,40 4,52" fill="none" stroke="#fff" stroke-width="3" stroke-linecap="round" opacity=".22"/>`;
    g += `<g id="${id('ban_tay')}" data-part="ban_tay_${side}" data-pivot="${f(W[0])},${f(W[1])}" transform="translate(0,${L2}) scale(1,${f(1 / fs)}) rotate(${f(p.w || 0)})">${hs.sk}${hs.d}</g>`;
    g += `</g></g>`;
    let s = `<defs>${g}</defs>`;
    s += `<g id="${id('tay')}" data-part="tay_${side}">`;
    s += `<use href="#${id('canh_tay_tren')}" fill="${INK}" stroke="${INK}" stroke-width="6" stroke-linejoin="round"/>`;
    s += `<use href="#${id('canh_tay_tren')}" fill="url(#${u}skin)" stroke="none"/>`;
    s += `</g>`;
    s += sleeve(u, c, o, side, S, p, T, A);
    return s;
  }

  // Tay áo: điểm bám vào thân cố định (T: vai, A: nách), phần ống tay bám theo cánh tay trên
  function sleeve(u, c, o, side, S, p, T, A) {
    const a = p.d * RAD, d = [o * Math.sin(a), Math.cos(a)], n = [o * Math.cos(a), -Math.sin(a)];
    const Ls = 40, hw = 18;
    const add = (P0, v, k) => [P0[0] + v[0] * k, P0[1] + v[1] * k];
    const H = add(S, d, Ls), Ho = add(H, n, hw), Hi = add(H, n, -hw);
    const capBase = add(add(S, n, 17), d, -4);
    const wv = Math.min(1, Math.max(0, (p.d - 90) / 60));
    const mid = [(T[0] + Ho[0]) / 2, (T[1] + Ho[1]) / 2];
    const Cp = [capBase[0] + (mid[0] - capBase[0]) * wv, capBase[1] + (mid[1] - capBase[1]) * wv];
    const q = v => `${f(v[0])},${f(v[1])}`;
    const c1 = [T[0] + o * 20 * (1 - wv * .5), T[1] - wv * 4], c2 = add(Cp, d, -12);
    const c3 = add(Cp, d, 14), c4 = add(add(Ho, d, -14), n, -2);
    const dist = Math.hypot(Hi[0] - A[0], Hi[1] - A[1]), kk = Math.min(1, dist / 40);
    const u1 = add(Hi, d, -Math.min(14, dist * .4)), u2 = [A[0] + o * 6 * kk, A[1] - 14 * kk];
    const hemC = add(H, d, 3);
    const inner = [A[0] - o * 12, (A[1] + T[1]) / 2 + 8];
    const outline = `M${q(T)} C${q(c1)} ${q(c2)} ${q(Cp)} C${q(c3)} ${q(c4)} ${q(Ho)} Q${q(hemC)} ${q(Hi)} C${q(u1)} ${q(u2)} ${q(A)}`;
    let s = `<g id="${u}vai_${side}" data-part="vai_${side}" data-pivot="${f(S[0])},${f(S[1])}"><g id="${u}tay_ao_${side}" data-part="tay_ao_${side}" data-follow="canh_tay_tren_${side}">`;
    s += `<path d="${outline} L${q(inner)} Z" fill="url(#${u}shirt)"/>`;
    // miệng tay áo (lòng trong tối hơn)
    s += `<path d="M${q(Ho)} Q${q(hemC)} ${q(Hi)} Q${q(add(H, d, -5))} ${q(Ho)}Z" fill="${shade(c.shirt, -.32)}"/>`;
    // nếp vải: căng ở nách khi giơ tay, chùng nhẹ khi buông
    const lift = Math.min(1, Math.max(0, (p.d - 25) / 70));
    const fold = `fill="none" stroke="${shade(c.shirt, -.3)}" stroke-width="2.2" stroke-linecap="round"`;
    if (lift > 0) {
      const f1a = add(A, [o, -1], 6), f1b = add(add(H, n, -4), d, -6), f1c = add(add(S, n, -2), d, 14);
      s += `<path d="M${q(f1a)} Q${q(f1c)} ${q(f1b)}" ${fold} opacity="${f(lift)}"/>`;
      const f2a = add(A, [o * .4, -1], 16), f2b = add(add(H, n, 4), d, -14);
      s += `<path d="M${q(f2a)} Q${q(add(S, d, 8))} ${q(f2b)}" ${fold} opacity="${f(lift * .8)}"/>`;
      s += `<path d="M${q(add(A, [-o, 0], 4))} q${-o * 8},14 ${-o * 6},30" ${fold} opacity="${f(lift * .7)}"/>`;
    } else {
      s += `<path d="M${q(add(add(H, n, -10), d, -6))} q${f(n[0] * 6 - d[0] * 8)},${f(n[1] * 6 - d[1] * 8)} ${f(n[0] * 12 - d[0] * 10)},${f(n[1] * 12 - d[1] * 10)}" ${fold}/>`;
    }
    // ánh sáng trên đỉnh vai
    s += `<path d="M${q(add(T, [o, 0], 10))} Q${q(add(Cp, n, -3))} ${q(add(add(Cp, d, 16), n, -4))}" fill="none" stroke="#fff" stroke-width="4" stroke-linecap="round" opacity=".22"/>`;
    s += `<path d="${outline}" fill="none" stroke="${INK}" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"/>`;
    s += P`<path d="M${Ho[0]},${Ho[1]} Q${hemC[0]},${hemC[1]} ${Hi[0]},${Hi[1]}" fill="none" stroke="${shade(c.shirt, .3)}" stroke-width="1.4" transform="translate(${-d[0] * 4},${-d[1] * 4})" opacity=".8"/>`;
    s += `</g></g>`;
    return s;
  }

  function shoeLocal(c, dir) {
    const a = -33, b = 33, m = 0, y = v => v;
    let s = P`<path d="M${a + 4},0 C${a + 10},-6 ${b - 10},-6 ${b - 4},0 C${b + 2},16 ${b + dir * 10 + 2},28 ${b + dir * 12},40 C${b + dir * 8},52 ${a - dir * 4},54 ${a - 2},48 C${a - 8},34 ${a - 4},14 ${a + 4},0Z" fill="${c.shoe}" stroke="${INK}" stroke-width="3" stroke-linejoin="round"/>`;
    s += P`<path d="M${a - 4},40 C${a + 20},46 ${b},46 ${b + dir * 12},38 L${b + dir * 12},44 C${b + dir * 8},54 ${a - dir * 4},56 ${a - 3},49Z" fill="${c.shoeAcc}" stroke="${INK}" stroke-width="2.4" stroke-linejoin="round"/>`;
    s += P`<path d="M${m - 12},8 l24,0 M${m - 11},16 l22,0 M${m - 10},24 l20,0" stroke="${shade(c.shoeAcc, -.1)}" stroke-width="2.4" stroke-linecap="round"/>`;
    s += P`<path d="M${b - 8},14 C${b - 2},22 ${b - 4},30 ${b - 12},32" fill="none" stroke="${c.shoeAcc}" stroke-width="3.5" stroke-linecap="round"/>`;
    s += P`<path d="M${a + 6},6 C${a + 4},18 ${a + 4},30 ${a + 6},38" fill="none" stroke="#fff" stroke-width="3" opacity=".6" stroke-linecap="round"/>`;
    return s;
  }

  function rigLegs(u, c, sx, lg, t) {
    let defs = '', g = `<g id="${u}hong" data-part="hong">`;
    g += `<path d="M${f(sx(150))},462 L${f(sx(270))},462 C${f(sx(272))},480 ${f(sx(268))},500 ${f(sx(262))},512 L${f(sx(210))},522 L${f(sx(158))},512 C${f(sx(152))},500 ${f(sx(148))},480 ${f(sx(150))},462Z"/>`;
    for (const side of ['trai', 'phai']) {
      const o = side === 'phai' ? 1 : -1, q = lg[side === 'phai' ? 'R' : 'L'] || {};
      const H = [sx(210 + o * 30), 498], kL = 1 - .2 * (q.lift || 0) + (q.str || 0), a = q.a || 1.5, kn = (q.lift || 0) * 4;
      const dir = t ? -Math.sign(t) * o : 1;
      g += `<g id="${u}dui_${side}" data-part="dui_${side}" data-pivot="${f(H[0])},498" transform="translate(${f(H[0])},498) scale(${o},1) rotate(${f(-a)}) scale(1,${f(kL)})">`;
      g += `<path d="${cap(66, 27, 23, 1)}"/>`;
      g += `<g id="${u}ong_chan_${side}" data-part="ong_chan_${side}" transform="translate(0,66) scale(1,${f(1 / kL)}) rotate(${f(kn)})">`;
      g += `<path d="${cap(64, 23, 22)}"/>`;
      g += `<path d="M-20,${-2} q4,10 2,22" fill="none" stroke="${shade(c.pants, -.35)}" stroke-width="2" stroke-linecap="round"/>`;
      g += `<path d="M-23.4,50 L23,50 L22.6,62 L-23,62Z" fill="${shade(c.pants, .18)}" stroke="${INK}" stroke-width="2.4" stroke-linejoin="round"/>`;
      g += `<g id="${u}ban_chan_${side}" data-part="ban_chan_${side}" transform="translate(0,64) rotate(${f(a - kn)})">${shoeLocal(c, dir)}</g>`;
      g += `</g></g>`;
    }
    g += `</g>`;
    defs = `<defs>${g}</defs>`;
    let s = defs + `<g id="${u}chan" data-part="chan">`;
    s += `<use href="#${u}hong" fill="${INK}" stroke="${INK}" stroke-width="6" stroke-linejoin="round"/>`;
    s += `<use href="#${u}hong" fill="url(#${u}pants)" stroke="none"/>`;
    s += P`<path d="M${sx(210)},468 L${sx(210)},516 M${sx(166)},468 q10,14 26,16 M${sx(254)},468 q-10,14 -26,16" fill="none" stroke="${shade(c.pants, -.35)}" stroke-width="2" stroke-linecap="round"/>`;
    s += `</g>`;
    return s;
  }

  function book(cx, cy) {
    let s = `<g id="sach" data-part="do_vat" transform="translate(${f(cx)},${f(cy)}) rotate(-8)">`;
    s += `<path d="M-34,-44 L30,-44 Q36,-44 36,-38 L36,40 Q36,46 30,46 L-34,46Z" fill="#2F7D6B" stroke="${INK}" stroke-width="3" stroke-linejoin="round"/>`;
    s += `<path d="M-34,-44 L-26,-44 L-26,46 L-34,46Z" fill="#245F52" stroke="${INK}" stroke-width="2.4"/>`;
    s += `<path d="M36,-36 L40,-34 L40,40 L36,42" fill="#FFF7E2" stroke="${INK}" stroke-width="2.2"/>`;
    s += `<rect x="-14" y="-28" width="38" height="20" rx="4" fill="#F2C94C" stroke="${INK}" stroke-width="2"/>`;
    s += `<path d="M-10,8 h30 M-10,16 h24" stroke="#BFE3D6" stroke-width="3" stroke-linecap="round"/>`;
    return s + '</g>';
  }

  // cậu bé có khung xương: chính diện & 3/4
  function boyRig(u, c, e, t, pose, headSvg, opts = {}) {
    const X = 210 - t * 6, k = 1 - Math.abs(t) * .22;
    const sx = v => X + (v - 210) * k;
    const bob = pose.bob || 0, sgn = Math.sign(t);
    let s = rigLegs(u, c, sx, pose.legs || {}, t);
    s += `<g id="${u}than_tren" data-part="than_tren" transform="translate(0,${f(-bob)})">`;
    s += P`<path id="co" d="M${X - 19},${280} C${X - 18},${300} ${X - 20},${312} ${X - 22},${322} L${X + 22},${322} C${X + 20},${312} ${X + 18},${300} ${X + 19},${280}Z" fill="url(#${u}skinD)" stroke="${INK}" stroke-width="2.6"/>`;
    // thân áo (không có tay áo – tay áo là phần riêng biến dạng theo cánh tay)
    s += `<g id="ao" data-part="than_ao">`;
    s += P`<path d="M${sx(190)},314 C${sx(176)},316 ${sx(156)},320 ${sx(134)},330 C${sx(130)},350 ${sx(140)},378 ${sx(154)},392 C${sx(152)},420 ${sx(151)},448 ${sx(152)},476 C${sx(190)},486 ${sx(230)},486 ${sx(268)},476 C${sx(269)},448 ${sx(268)},420 ${sx(266)},392 C${sx(280)},378 ${sx(290)},350 ${sx(286)},330 C${sx(264)},320 ${sx(244)},316 ${sx(230)},314 C${sx(224)},330 ${sx(196)},330 ${sx(190)},314Z" fill="url(#${u}shirt)" stroke="${INK}" stroke-width="3" stroke-linejoin="round"/>`;
    s += P`<path d="M${sx(190)},314 C${sx(196)},336 ${sx(224)},336 ${sx(230)},314" fill="none" stroke="${shade(c.shirt, -.3)}" stroke-width="6" stroke-linecap="round"/><path d="M${sx(190)},314 C${sx(196)},336 ${sx(224)},336 ${sx(230)},314" fill="none" stroke="${INK}" stroke-width="2.4"/>`;
    s += P`<path d="M${sx(256)},352 C${sx(262)},390 ${sx(262)},430 ${sx(266)},474 C${sx(256)},478 ${sx(250)},476 ${sx(246)},472 C${sx(250)},424 ${sx(250)},388 ${sx(256)},352Z" fill="${shade(c.shirt, -.25)}" opacity=".35"/>`;
    s += P`<path d="M${sx(168)},468 q14,-10 26,-2 M${sx(222)},470 q14,-10 28,0" fill="none" stroke="${shade(c.shirt, -.28)}" stroke-width="2.2" stroke-linecap="round"/>`;
    s += P`<path d="M${sx(232)},382 l4,9 10,1 -8,6 3,10 -9,-6 -9,6 3,-10 -8,-6 10,-1Z" fill="${shade(c.shirt, .45)}" stroke="${shade(c.shirt, -.25)}" stroke-width="1.5" stroke-linejoin="round"/>`;
    s += `</g>`;
    // vị trí khớp vai, điểm bám tay áo
    const joint = o => {
      const far = t && o === -sgn;
      const Sx = sx(210 + o * 72) + (far ? -o * 10 * Math.abs(t) : 0);
      return { S: [Sx, 344], T: [sx(210 + o * 40), 318], A: [sx(210 + o * 56), 392] };
    };
    const jL = joint(-1), jR = joint(1);
    if (pose.obj === 'sach') {
      const W = armFK(jR.S, 1, pose.R).W;
      s += book(W[0] - 24, W[1] - 6);
    }
    s += `<g id="${u}dau_khop" data-part="dau" data-pivot="${f(X)},290" transform="rotate(${f(pose.tilt || 0)} ${f(X)} 290)">${headSvg}</g>`;
    s += opts.v2 && Array.isArray(opts.reach) ? supportArm(u,c,jL.S,opts.reach,false) : rigArm(u, c, 'trai', jL.S, pose.L, jL.T, jL.A);
    s += rigArm(u, c, 'phai', jR.S, pose.R, jR.T, jR.A);
    s += `</g>`;
    return s;
  }

  // chu kỳ đi bộ (nhìn chính diện): ph 0..1
  function walkPose(ph) {
    const sn = Math.sin(ph * 2 * Math.PI);
    const lr = Math.max(0, sn), ll = Math.max(0, -sn);
    const bob = 2.5 * Math.abs(sn);
    const arm = (fw) => ({ d: 8 + 3 * (1 - fw), k: 8 + 26 * fw, w: 4 * fw, fs: 1 - .12 * fw, h: 'mo' });
    return {
      L: arm(lr), R: arm(ll), bob, tilt: 2 * sn,
      legs: { L: { lift: ll, a: 1.5, str: bob / 130 * (ll ? 0 : 1) }, R: { lift: lr, a: 1.5, str: bob / 130 * (lr ? 0 : 1) } }
    };
  }

  // nội suy tư thế có độ trễ theo khớp (vai dẫn, khuỷu theo sau, cổ tay theo sau nữa)
  function lerpPose(A, B, t) {
    const ez = x => { x = Math.max(0, Math.min(1, x)); return x * x * (3 - 2 * x); };
    const arm = (a, b) => {
      const t1 = ez(t * 1.25), t2 = ez(t * 1.25 - .12), t3 = ez(t * 1.25 - .25);
      return { d: a.d + (b.d - a.d) * t1, k: a.k + (b.k - a.k) * t2, w: (a.w || 0) + ((b.w || 0) - (a.w || 0)) * t3, fs: (a.fs || 1) + ((b.fs || 1) - (a.fs || 1)) * t2, h: t < .55 ? a.h : b.h };
    };
    return { L: arm(A.L, B.L), R: arm(A.R, B.R), obj: t > .6 ? B.obj : A.obj, bob: 0, tilt: 0 };
  }

  // ======================================================================= dựng
  let uid = 0;
  function build(cid, view, exprId, opts) {
    opts = opts || {};
    const base = CHARS[cid];
    const c = Object.assign({}, base, opts.shirt ? { shirt: opts.shirt } : {});
    let e = EXPR[exprId] || EXPR.binh_thuong;
    if (opts.blink) e = Object.assign({}, e, { eo: 0, smile: 0, lid: 0 });
    if (opts.mouth) e = Object.assign({}, e, { m: opts.mouth });
    if (opts.v2 && Array.isArray(opts.look) && (!e.look || opts.reach)) e = Object.assign({}, e, { look: opts.look });
    const u = opts.uid || ('nv' + (++uid) + '_');
    const pose = typeof opts.pose === 'object' ? opts.pose : (POSES[opts.pose] || POSES.dung);
    let body = '', head = '';
    const flip = view === 'nghieng_phai';
    const t = view === 'chinh_dien' ? 0 : .9;
    if (view === 'nghieng_90') {
      body = cid === 'be' ? boyProfile(u, c, e) : oldProfile(u, c, e, opts);
    } else if (view === 'phia_sau') {
      body = cid === 'be' ? boyBack(u, c) : oldBack(u, c);
    } else {
      body = cid === 'be' ? boyRig(u, c, e, t, pose, boyHead(u, c, e, t), opts) : oldBody(u, c, e, t, opts) + (opts.v2 ? P`<g transform="rotate(${Number(opts.tilt)||0} 210 250)">${oldHead(u,c,e,t,opts)}</g>` : oldHead(u,c,e,t,opts));
    }
    const shadow = `<ellipse cx="210" cy="684" rx="${cid === 'be' ? 110 : 130}" ry="16" fill="url(#${u}ground)"/>`;
    const tr = flip ? ' transform="translate(420,0) scale(-1,1)"' : '';
    const w = opts.width || 420, h = opts.height || 720;
    return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 40 420 670" width="${w}" height="${h}" data-nv="${cid}" data-view="${view}" data-expr="${exprId}">${defs(c, u)}${shadow}<g id="${cid}" data-view="${view}"${tr}>${body}</g></svg>`;
  }

  const api = { build, CHARS, EXPR, VIEWS, SHIRTS, POSES, walkPose, lerpPose, armFK };
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.NV = api;
})(typeof window !== 'undefined' ? window : globalThis);
