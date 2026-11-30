/* Nền vẽ bằng code SVG cho Video Ngẫm (khung 1080 x 1080, nhân vật đứng ở đáy, khoảng y 1000–1060).
   hien_nha: hiên nhà quê (mái ngói, cột gỗ, tường vôi vàng, cửa gỗ, câu đối đỏ, sàn gạch tàu, bàn trà)
   san_vuon: sân vườn quê (lũy tre, cây cau, bụi chuối, nhà ngói, hàng rào dâm bụt, chum nước, sân gạch, gà) */
(function (root) {
  'use strict';
  const INK = '#4A3226';
  const f = n => Math.round(n * 10) / 10;
  function rng(seed) { let s = seed >>> 0; return () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296); }

  const DEFS = `<defs>
<linearGradient id="tuong" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#F3DDA6"/><stop offset="1" stop-color="#E7C47E"/></linearGradient>
<linearGradient id="go" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#6E4423"/><stop offset=".35" stop-color="#9A6536"/><stop offset=".6" stop-color="#84552C"/><stop offset="1" stop-color="#5A361B"/></linearGradient>
<linearGradient id="cua" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#8E5A2E"/><stop offset="1" stop-color="#6B4021"/></linearGradient>
<linearGradient id="san" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#B9573A"/><stop offset="1" stop-color="#C9684A"/></linearGradient>
<linearGradient id="troi" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#9FD3F0"/><stop offset=".7" stop-color="#DDF1FA"/><stop offset="1" stop-color="#F4F8EC"/></linearGradient>
<linearGradient id="sangach" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#C97A5C"/><stop offset="1" stop-color="#D98E6E"/></linearGradient>
<radialGradient id="nang" cx=".85" cy=".1" r=".9"><stop offset="0" stop-color="#FFF6D8" stop-opacity=".55"/><stop offset="1" stop-color="#FFF6D8" stop-opacity="0"/></radialGradient>
<radialGradient id="bong" cx=".5" cy=".5" r=".5"><stop offset="0" stop-color="#000" stop-opacity=".25"/><stop offset="1" stop-color="#000" stop-opacity="0"/></radialGradient>
<linearGradient id="la" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#6DB35A"/><stop offset="1" stop-color="#3E7F3A"/></linearGradient>
<linearGradient id="chum" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="#7A4A2A"/><stop offset=".4" stop-color="#A66B3E"/><stop offset="1" stop-color="#5E3920"/></linearGradient>
</defs>`;

  // sàn gạch phối cảnh: từ y0 tới đáy, điểm tụ (vx, vy)
  function floor(y0, fill, line, vx, vy, cols, rows, r) {
    let s = `<rect x="0" y="${y0}" width="1080" height="${1080 - y0}" fill="${fill}"/>`;
    // ô gạch so le màu
    const ys = []; for (let i = 0; i <= rows; i++) { const t = i / rows; ys.push(y0 + (1080 - y0) * t * t * .55 + (1080 - y0) * t * .45); }
    const X = (x, y) => vx + (x - vx) * (y - vy) / (1080 - vy);
    for (let i = 0; i < rows; i++) for (let j = -cols; j <= 2 * cols; j++) {
      if (r() < .45) continue;
      const xa = j * 1080 / cols, xb = (j + 1) * 1080 / cols, ya = ys[i], yb = ys[i + 1];
      const k = r() < .5 ? '#000' : '#fff';
      s += `<path d="M${f(X(xa, ya))},${f(ya)} L${f(X(xb, ya))},${f(ya)} L${f(X(xb, yb))},${f(yb)} L${f(X(xa, yb))},${f(yb)}Z" fill="${k}" opacity="${f(.03 + r() * .05)}"/>`;
    }
    for (let i = 1; i <= rows; i++) s += `<path d="M0,${f(ys[i])} H1080" stroke="${line}" stroke-width="${f(1.2 + i * .25)}"/>`;
    for (let j = -cols; j <= 2 * cols; j++) { const x = j * 1080 / cols; s += `<path d="M${f(X(x, y0))},${y0} L${f(X(x, 1080))},1080" stroke="${line}" stroke-width="2"/>`; }
    return s;
  }

  function cloud(x, y, k) {
    return `<g transform="translate(${x},${y}) scale(${k})" fill="#fff" opacity=".92"><ellipse cx="0" cy="0" rx="70" ry="30"/><ellipse cx="-50" cy="8" rx="46" ry="24"/><ellipse cx="52" cy="10" rx="50" ry="22"/><ellipse cx="10" cy="-22" rx="44" ry="30"/></g>`;
  }

  function teapotTable(x, y) {
    let s = `<g id="ban_tra">`;
    s += `<ellipse cx="${x}" cy="${y + 66}" rx="96" ry="12" fill="url(#bong)"/>`;
    s += `<path d="M${x - 84},${y} L${x + 84},${y} L${x + 78},${y + 14} L${x - 78},${y + 14}Z" fill="#7A4A26" stroke="${INK}" stroke-width="3" stroke-linejoin="round"/>`;
    s += `<path d="M${x - 70},${y + 14} L${x - 66},${y + 64} M${x + 70},${y + 14} L${x + 66},${y + 64}" stroke="#5E3A1E" stroke-width="9" stroke-linecap="round"/>`;
    s += `<path d="M${x - 60},${y + 40} H${x + 60}" stroke="#5E3A1E" stroke-width="5"/>`;
    // ấm trà
    s += `<path d="M${x - 30},${y} C${x - 34},${y - 30} ${x - 18},${y - 44} ${x},${y - 44} C${x + 18},${y - 44} ${x + 34},${y - 30} ${x + 30},${y}Z" fill="#EDE6D6" stroke="${INK}" stroke-width="3"/>`;
    s += `<path d="M${x + 28},${y - 22} C${x + 44},${y - 26} ${x + 50},${y - 36} ${x + 54},${y - 44}" fill="none" stroke="${INK}" stroke-width="7" stroke-linecap="round"/><path d="M${x + 28},${y - 22} C${x + 44},${y - 26} ${x + 50},${y - 36} ${x + 54},${y - 44}" fill="none" stroke="#EDE6D6" stroke-width="3.5" stroke-linecap="round"/>`;
    s += `<path d="M${x - 30},${y - 30} C${x - 50},${y - 30} ${x - 50},${y - 6} ${x - 30},${y - 8}" fill="none" stroke="${INK}" stroke-width="4"/>`;
    s += `<ellipse cx="${x}" cy="${y - 44}" rx="14" ry="5" fill="#D8CFBC" stroke="${INK}" stroke-width="2.4"/><circle cx="${x}" cy="${y - 50}" r="4" fill="#D8CFBC" stroke="${INK}" stroke-width="2"/>`;
    s += `<path d="M${x - 16},${y - 28} q16,8 32,0" fill="none" stroke="#4E8BB5" stroke-width="3" stroke-linecap="round"/>`;
    for (const cx of [x - 62, x + 58]) s += `<path d="M${cx - 10},${y - 18} L${cx + 10},${y - 18} L${cx + 7},${y} L${cx - 7},${y}Z" fill="#EDE6D6" stroke="${INK}" stroke-width="2.4" stroke-linejoin="round"/>`;
    return s + '</g>';
  }

  function plantPot(x, y, k) {
    let s = `<g transform="translate(${x},${y}) scale(${k})">`;
    s += `<ellipse cx="0" cy="8" rx="70" ry="12" fill="url(#bong)"/>`;
    const r = rng(7);
    for (let i = 0; i < 11; i++) {
      const a = -150 + i * 12 + r() * 6, L = 110 + r() * 70, rad = a * Math.PI / 180;
      const ex = Math.cos(rad) * L * .7, ey = -90 + Math.sin(rad) * L;
      s += `<path d="M0,-80 Q${f(ex * .4)},${f(ey * .6 - 30)} ${f(ex)},${f(ey)} Q${f(ex * .55 + 10)},${f(ey * .6 - 10)} 0,-80Z" fill="${i % 2 ? '#4E9A47' : '#3E8040'}" stroke="#2E5F2E" stroke-width="2"/>`;
    }
    s += `<path d="M-46,-84 L46,-84 L36,0 L-36,0Z" fill="#B5603A" stroke="${INK}" stroke-width="3" stroke-linejoin="round"/><path d="M-52,-96 L52,-96 L50,-82 L-50,-82Z" fill="#C9714A" stroke="${INK}" stroke-width="3"/>`;
    s += `<path d="M-28,-60 q28,10 56,0" fill="none" stroke="#E7A07A" stroke-width="3" opacity=".7"/>`;
    return s + '</g>';
  }

  function hienNha() {
    const r = rng(11);
    let s = DEFS;
    // tường vôi vàng
    s += `<rect width="1080" height="830" fill="url(#tuong)"/>`;
    for (let i = 0; i < 70; i++) s += `<ellipse cx="${f(r() * 1080)}" cy="${f(150 + r() * 600)}" rx="${f(10 + r() * 40)}" ry="${f(4 + r() * 14)}" fill="#C9A35F" opacity="${f(.06 + r() * .08)}"/>`;
    s += `<rect y="742" width="1080" height="88" fill="#C99A5B"/><path d="M0,742 H1080" stroke="#A97C44" stroke-width="5"/>`;
    // cửa sổ song gỗ (trái, phải)
    for (const wx of [90, 830]) {
      s += `<rect x="${wx}" y="330" width="160" height="210" rx="6" fill="#3B2A1E" stroke="#5A361B" stroke-width="12"/>`;
      s += `<rect x="${wx + 8}" y="338" width="144" height="194" fill="#7FA36A" opacity=".55"/>`;
      for (let k = 1; k < 6; k++) s += `<rect x="${wx + k * 26.6 - 4}" y="338" width="8" height="194" fill="url(#go)"/>`;
      s += `<path d="M${wx - 8},${545} H${wx + 168}" stroke="#6E4423" stroke-width="12" stroke-linecap="round"/>`;
    }
    // cửa gỗ đôi + câu đối đỏ
    const dx = 540;
    s += `<rect x="${dx - 150}" y="250" width="300" height="500" fill="#5A361B" rx="4"/>`;
    s += `<rect x="${dx - 136}" y="264" width="134" height="486" fill="url(#cua)" stroke="#4A2C16" stroke-width="3"/><rect x="${dx + 2}" y="264" width="134" height="486" fill="url(#cua)" stroke="#4A2C16" stroke-width="3"/>`;
    for (const px of [dx - 122, dx + 16]) for (const [py, ph] of [[282, 140], [440, 120], [578, 150]]) s += `<rect x="${px}" y="${py}" width="106" height="${ph}" rx="4" fill="none" stroke="#4A2C16" stroke-width="3" opacity=".8"/><path d="M${px + 8},${py + 8} h90" stroke="#B07A45" stroke-width="2" opacity=".6"/>`;
    s += `<circle cx="${dx - 14}" cy="520" r="6" fill="#D8B45A" stroke="${INK}" stroke-width="2"/><circle cx="${dx + 14}" cy="520" r="6" fill="#D8B45A" stroke="${INK}" stroke-width="2"/>`;
    for (const cx of [dx - 200, dx + 172]) {
      s += `<rect x="${cx}" y="280" width="30" height="300" fill="#C8322A" stroke="#8E1F1A" stroke-width="2"/>`;
      for (let k = 0; k < 6; k++) s += `<path d="M${cx + 8},${300 + k * 46} q7,-8 14,0 q-7,10 -14,18" fill="none" stroke="#F2C14E" stroke-width="3" stroke-linecap="round"/>`;
    }
    s += `<rect x="${dx - 110}" y="196" width="220" height="40" rx="6" fill="#7A2A1E" stroke="#5A1D14" stroke-width="3"/>`;
    for (let k = 0; k < 4; k++) s += `<path d="M${dx - 80 + k * 46},${206} q10,10 20,0 q-6,14 -10,20" fill="none" stroke="#F2C14E" stroke-width="3" stroke-linecap="round"/>`;
    // mái hiên: xà gỗ, rui, ngói
    s += `<rect width="1080" height="96" fill="#5E3A1E"/>`;
    for (let x = -20; x < 1100; x += 54) s += `<path d="M${x},0 L${x + 16},96" stroke="#3E2412" stroke-width="12"/>`;
    s += `<rect y="96" width="1080" height="30" fill="url(#go)" stroke="${INK}" stroke-width="3"/>`;
    s += `<rect y="0" width="1080" height="40" fill="#A8492E"/>`;
    for (let x = 0; x < 1100; x += 36) s += `<path d="M${x},40 q18,22 36,0" fill="#C25A38" stroke="#7E2F1C" stroke-width="3"/>`;
    s += `<rect y="126" width="1080" height="40" fill="#000" opacity=".08"/>`;
    // cột gỗ hai bên + chân tảng
    for (const cx of [26, 1054]) {
      s += `<rect x="${cx - 30}" y="120" width="60" height="740" fill="url(#go)" stroke="${INK}" stroke-width="3"/>`;
      s += `<path d="M${cx - 12},140 V850" stroke="#C08A55" stroke-width="5" opacity=".5"/>`;
      s += `<path d="M${cx - 46},860 L${cx + 46},860 L${cx + 38},900 L${cx - 38},900Z" fill="#8E8A80" stroke="${INK}" stroke-width="3" stroke-linejoin="round"/>`;
    }
    // sàn gạch tàu
    s += floor(830, 'url(#san)', '#8E3E26', 540, 560, 9, 6, r);
    s += `<path d="M0,830 H1080" stroke="#7E3520" stroke-width="5"/>`;
    s += `<rect y="830" width="1080" height="40" fill="#000" opacity=".1"/>`;
    s += teapotTable(540, 900);
    s += plantPot(990, 905, .9) + plantPot(92, 905, .75);
    // nắng chiếu xiên
    s += `<path d="M1080,170 L700,1080 L1080,1080Z" fill="#FFF3C8" opacity=".12"/>`;
    return s;
  }

  function bamboo(x, base, h, r) {
    let s = '';
    for (let i = 0; i < 5; i++) {
      const bx = x + (i - 2) * 14, top = base - h + r() * 60, lean = (i - 2) * 10;
      s += `<path d="M${bx},${base} Q${bx + lean * .3},${(base + top) / 2} ${bx + lean},${top}" stroke="#6E8F3E" stroke-width="5" fill="none"/>`;
    }
    for (let i = 0; i < 26; i++) {
      const cx = x + (r() - .5) * 170, cy = base - h * .35 - r() * h * .7;
      s += `<ellipse cx="${f(cx)}" cy="${f(cy)}" rx="${f(30 + r() * 30)}" ry="${f(18 + r() * 16)}" fill="${['#5E9448', '#4F8540', '#6FA552'][i % 3]}"/>`;
    }
    return s;
  }

  function arecaPalm(x, base, h) {
    let s = `<path d="M${x},${base} C${x + 6},${base - h * .5} ${x - 4},${base - h * .8} ${x + 8},${base - h}" stroke="#8C7B62" stroke-width="12" fill="none" stroke-linecap="round"/>`;
    for (let k = 0; k < 9; k++) s += `<path d="M${x - 6},${base - k * h / 9 - 10} h12" stroke="#6F604B" stroke-width="2"/>`;
    const tx = x + 8, ty = base - h;
    for (let a = -160; a <= -20; a += 20) {
      const rad = a * Math.PI / 180, ex = tx + Math.cos(rad) * 130, ey = ty + Math.sin(rad) * 60 + 40;
      s += `<path d="M${tx},${ty} Q${f((tx + ex) / 2)},${f(ty - 50)} ${f(ex)},${f(ey)}" stroke="#3F7D3A" stroke-width="6" fill="none" stroke-linecap="round"/>`;
      for (let k = 1; k < 7; k++) { const t = k / 7, px = tx + (ex - tx) * t, py = ty + (ey - ty) * t - Math.sin(t * Math.PI) * 30; s += `<path d="M${f(px)},${f(py)} l${f(-8 + Math.cos(rad) * 4)},26 M${f(px)},${f(py)} l${f(8 + Math.cos(rad) * 4)},24" stroke="#4E9247" stroke-width="4" stroke-linecap="round"/>`; }
    }
    s += `<ellipse cx="${tx}" cy="${ty + 16}" rx="16" ry="12" fill="#C9A43A"/>`;
    return s;
  }

  function banana(x, base) {
    let s = `<path d="M${x - 10},${base} L${x - 6},${base - 230} L${x + 10},${base - 230} L${x + 14},${base}Z" fill="#8DA54E" stroke="#5E7432" stroke-width="3"/>`;
    const leaves = [[-140, 1], [-110, -1], [-70, 1], [-40, -1], [-15, 1]];
    for (const [a, sg] of leaves) {
      const rad = a * Math.PI / 180, ex = x + Math.cos(rad) * 190, ey = base - 230 + Math.sin(rad) * 150 + 60;
      s += `<path d="M${x},${base - 228} Q${f((x + ex) / 2 + sg * 30)},${f((base - 228 + ey) / 2 - 70)} ${f(ex)},${f(ey)} Q${f((x + ex) / 2 - sg * 20)},${f((base - 228 + ey) / 2 + 10)} ${x},${base - 228}Z" fill="url(#la)" stroke="#2F6A2E" stroke-width="2.5"/>`;
      s += `<path d="M${x},${base - 228} Q${f((x + ex) / 2 + sg * 6)},${f((base - 228 + ey) / 2 - 30)} ${f(ex)},${f(ey)}" fill="none" stroke="#A8D07A" stroke-width="2.5"/>`;
    }
    return s;
  }

  function house(x, y) {        // góc nhà ngói ở xa (bên phải)
    let s = `<g id="nha_xa">`;
    s += `<rect x="${x}" y="${y}" width="420" height="190" fill="#EFD9A4" stroke="${INK}" stroke-width="3"/>`;
    s += `<path d="M${x - 40},${y + 8} L${x + 60},${y - 110} L${x + 470},${y - 110} L${x + 470},${y + 8}Z" fill="#B4543A" stroke="${INK}" stroke-width="3" stroke-linejoin="round"/>`;
    for (let k = 0; k < 9; k++) s += `<path d="M${x - 30 + k * 12},${y - k * 13} H${x + 470}" stroke="#8E3E26" stroke-width="2.5"/>`;
    s += `<rect x="${x + 40}" y="${y + 50}" width="80" height="140" fill="#7A4A26" stroke="${INK}" stroke-width="3"/><rect x="${x + 180}" y="${y + 60}" width="90" height="70" fill="#3B2A1E" stroke="#6E4423" stroke-width="6"/>`;
    for (let k = 1; k < 4; k++) s += `<rect x="${x + 180 + k * 22.5 - 3}" y="${y + 60}" width="6" height="70" fill="#9A6536"/>`;
    return s + '</g>';
  }

  function hedge(y, r) {
    let s = '';
    for (let x = -30; x < 1110; x += 46) s += `<ellipse cx="${x}" cy="${y + r() * 10}" rx="${f(40 + r() * 14)}" ry="${f(34 + r() * 10)}" fill="${['#3F7F3A', '#4D8E45', '#467F3C'][Math.floor(r() * 3)]}"/>`;
    for (let i = 0; i < 26; i++) { const x = r() * 1080, yy = y - 20 + r() * 40; s += `<circle cx="${f(x)}" cy="${f(yy)}" r="7" fill="#E2453B"/><circle cx="${f(x)}" cy="${f(yy)}" r="2.5" fill="#FFD24A"/>`; }
    return s;
  }

  function jar(x, y, k) {
    let s = `<g transform="translate(${x},${y}) scale(${k})"><ellipse cx="0" cy="4" rx="80" ry="12" fill="url(#bong)"/>`;
    s += `<path d="M-40,-140 C-90,-120 -86,-20 -46,0 L46,0 C86,-20 90,-120 40,-140Z" fill="url(#chum)" stroke="${INK}" stroke-width="3"/>`;
    s += `<ellipse cx="0" cy="-140" rx="44" ry="10" fill="#4A2C16" stroke="${INK}" stroke-width="3"/><path d="M-60,-90 q60,16 120,0" fill="none" stroke="#C98B55" stroke-width="3" opacity=".6"/>`;
    s += `<path d="M-30,-150 L60,-190" stroke="#8C6A3A" stroke-width="6" stroke-linecap="round"/><ellipse cx="66" cy="-193" rx="16" ry="9" fill="#C9A56A" stroke="${INK}" stroke-width="2.5"/>`;
    return s + '</g>';
  }

  function hen(x, y, k, dir) {
    let s = `<g transform="translate(${x},${y}) scale(${k * dir},${k})">`;
    s += `<ellipse cx="0" cy="34" rx="40" ry="7" fill="url(#bong)"/>`;
    s += `<path d="M-34,0 C-36,-26 -10,-34 10,-26 C18,-44 40,-44 42,-26 C44,-14 36,-8 30,-2 C24,20 -6,26 -22,16 C-40,14 -48,-4 -34,0Z" fill="#B9672E" stroke="${INK}" stroke-width="3" stroke-linejoin="round"/>`;
    s += `<path d="M-36,-2 C-56,-14 -54,-34 -40,-30 C-46,-18 -40,-10 -30,-8Z" fill="#3A3A3A" stroke="${INK}" stroke-width="2.4"/>`;
    s += `<path d="M30,-40 q4,-10 10,-4 q4,-8 8,0 q-6,4 -8,8Z" fill="#D8352A"/><circle cx="34" cy="-28" r="3" fill="${INK}"/><path d="M42,-24 l10,4 l-10,3Z" fill="#E7A52E"/><path d="M38,-16 q2,8 -2,10" fill="#D8352A"/>`;
    s += `<path d="M-6,-6 q12,10 24,0" fill="none" stroke="#8A4518" stroke-width="2.5"/><path d="M-4,20 v14 l-5,4 M10,20 v14 l6,4" stroke="#E7A52E" stroke-width="3" fill="none" stroke-linecap="round"/>`;
    return s + '</g>';
  }

  function sanVuon() {
    const r = rng(23);
    let s = DEFS;
    s += `<rect width="1080" height="1080" fill="url(#troi)"/>`;
    s += cloud(220, 120, 1.1) + cloud(760, 90, .9) + cloud(990, 200, .7);
    s += `<circle cx="930" cy="110" r="56" fill="#FFF1B8" opacity=".9"/>`;
    // đồi xa + lũy tre
    s += `<path d="M0,560 Q200,470 420,530 T860,500 T1080,520 V700 H0Z" fill="#A9C98E" opacity=".8"/>`;
    for (let x = -40; x < 1120; x += 120) s += bamboo(x + r() * 40, 640, 220 + r() * 120, r);
    s += house(640, 520);
    s += arecaPalm(140, 700, 520) + arecaPalm(255, 690, 430) + arecaPalm(990, 700, 470);
    s += banana(60, 760);
    s += `<rect y="690" width="1080" height="60" fill="#8BB36C"/>`;
    s += hedge(712, r);
    // sân gạch
    s += floor(760, 'url(#sangach)', '#A8593E', 540, 520, 11, 7, r);
    s += `<path d="M0,760 H1080" stroke="#8E4A30" stroke-width="4"/>`;
    s += `<rect y="760" width="1080" height="34" fill="#000" opacity=".08"/>`;
    s += jar(110, 960, .9) + hen(560, 905, .9, 1) + hen(640, 935, .75, -1);
    // rơm vương trên sân
    for (let i = 0; i < 30; i++) { const x = 380 + r() * 340, y = 980 + r() * 70, a = r() * 40 - 20; s += `<path d="M${f(x)},${f(y)} l${f(18 * Math.cos(a / 57))},${f(18 * Math.sin(a / 57))}" stroke="#E4C26A" stroke-width="2.5" stroke-linecap="round"/>`; }
    s += `<rect width="1080" height="1080" fill="url(#nang)"/>`;
    return s;
  }

  const NEN = { hien_nha: hienNha, san_vuon: sanVuon };
  function build(kind) {
    const fn = NEN[kind] || sanVuon;
    return `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1080 1080" width="1080" height="1080">${fn()}</svg>`;
  }
  const api = { build, KINDS: Object.keys(NEN) };
  if (typeof module !== 'undefined' && module.exports) module.exports = api; else root.NEN = api;
})(typeof window !== 'undefined' ? window : globalThis);
