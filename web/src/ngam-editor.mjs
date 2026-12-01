// Deterministic safety net for the editorial pass: no AI or network in this module.
const moods=new Set('binh_thuong vui_ve cuoi_lon buon_ba khoc tuc_gian ngac_nhien so_hai suy_nghi dang_noi'.split(' '));
const poses=new Set('dung vay_tay khoanh_tay gai_dau chong_hong om_sach'.split(' '));
const scenes=new Set('san_vuon hien_nha thien_nhien phong duong pho cafe san_khau'.split(' '));
const str=x=>typeof x==='string'?x.trim():'';
const key=x=>str(x).normalize('NFC').toLowerCase().replace(/[^\p{L}\p{N}]+/gu,' ').trim();
const words=x=>key(x).split(/\s+/).filter(Boolean).length;
export function normalizeDraft(j,cau) {
  let action=false;
  const thoai=(Array.isArray(j?.thoai)?j.thoai:[]).slice(0,16).filter(c=>c&&typeof c==='object'&&str(c.loi)&&['ong','be'].includes(c.ai)).map(c=>{
    const hanh_dong=!action&&c.ai==='ong'&&c.hanh_dong==='trao_bat'?'trao_bat':'';
    if(hanh_dong)action=true;
    return {ai:c.ai,loi:str(c.loi).slice(0,220),cam_xuc:moods.has(c.cam_xuc)?c.cam_xuc:'dang_noi',nghe:moods.has(c.nghe)?c.nghe:'binh_thuong',tu_the:poses.has(c.tu_the)?c.tu_the:'dung',hanh_dong};
  });
  return {tieu_de:str(j?.tieu_de).slice(0,80),boi_canh:scenes.has(j?.boi_canh)?j.boi_canh:'hien_nha',ket:cau,cau,thoai};
}
export function draftIssues(d,sec) {
  const issues=[];
  const seen=new Set();
  if(d.thoai.length<2||!d.thoai.some(c=>c.ai==='be')||!d.thoai.some(c=>c.ai==='ong'))issues.push('thiếu đối thoại hai nhân vật');
  if(!d.tieu_de||d.tieu_de.split('|').length!==2)issues.push('tiêu đề chưa có hai dòng');
  const total=words(d.ket)+d.thoai.reduce((n,c)=>n+words(c.loi),0);
  if(total>sec*3.05)issues.push('lời thoại quá dài');
  if(total<sec*1.15)issues.push('lời thoại quá ngắn');
  for(const c of d.thoai){
    const k=key(c.loi);
    if(seen.has(k)||k===key(d.ket))issues.push('lặp câu hoặc lặp câu kết');
    if(words(c.loi)>24)issues.push('lượt thoại quá dài');
    seen.add(k);
  }
  if(d.thoai.some(c=>c.hanh_dong==='trao_bat')&&!/\bbát\b|chiếc bát|cái bát|chén cơm/iu.test(d.thoai.map(c=>c.loi).join(' ')+' '+d.ket))issues.push('đạo cụ chưa khớp nội dung');
  return [...new Set(issues)];
}
export function chooseEdited(draft,candidate,sec){
  const a=draftIssues(draft,sec), b=draftIssues(candidate,sec);
  if(candidate.thoai.length<2||!candidate.thoai.some(c=>c.ai==='be')||!candidate.thoai.some(c=>c.ai==='ong')||b.length>a.length)return {draft,accepted:false,issues:a};
  return {draft:candidate,accepted:true,issues:b};
}
