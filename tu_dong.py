# -*- coding: utf-8 -*-
"""Bản tin TỰ ĐỘNG hằng ngày (chạy trên GitHub Actions, mỗi 30 phút một lần).

- Đọc cài đặt ở tin/tu_dong.json (sửa trên trang web, mục Tin > Bản tin > Tự động).
- Đến giờ hẹn: lấy tin nóng nhất chưa làm (bỏ tin đã đăng), đọc bài, AI viết + tự kiểm tra,
  rồi gửi lệnh dựng video 60 giây. Dựng xong máy gửi video qua Telegram.
- Ghi lại giờ đã chạy vào tin/tu_dong.json (mục "da_chay") để không chạy 2 lần.

Cần GitHub Secrets: HDV_PASS (mật khẩu quản lý trang web), TG_TOKEN (mã bot Telegram, không bắt buộc).
"""
import base64, http.cookiejar, json, os, re, sys, time, urllib.request, urllib.parse
from datetime import datetime, timedelta, timezone

VN = timezone(timedelta(hours=7))
WEB = (os.environ.get('HDV_URL') or 'https://hdv.buivanbac.workers.dev').rstrip('/')
REPO = os.environ.get('GITHUB_REPOSITORY', 'kenhgt247/hdvideos')
GH = os.environ.get('GITHUB_TOKEN', '')
CFG_PATH = 'tin/tu_dong.json'
CUA_SO = 55          # phút: đến giờ hẹn thì trong 55 phút sau vẫn chạy (lịch GitHub hay trễ)

jar = http.cookiejar.CookieJar()
opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))


def web(path, body=None, timeout=180):
    data = None if body is None else json.dumps(body).encode()
    req = urllib.request.Request(WEB + path, data=data, method='POST' if body is not None else 'GET',
                                 headers={'content-type': 'application/json', 'user-agent': 'hdv-tu-dong'})
    try:
        with opener.open(req, timeout=timeout) as r:
            return json.loads(r.read().decode('utf-8') or '{}')
    except urllib.error.HTTPError as e:
        msg = e.read().decode('utf-8', 'ignore')
        try:
            msg = json.loads(msg).get('error', msg)
        except Exception:
            pass
        raise RuntimeError('%s %s: %s' % (path, e.code, msg[:300]))


def gh(path, body=None, method=None):
    req = urllib.request.Request('https://api.github.com/repos/%s%s' % (REPO, path),
                                 data=None if body is None else json.dumps(body).encode(),
                                 method=method or ('PUT' if body is not None else 'GET'),
                                 headers={'authorization': 'Bearer ' + GH, 'accept': 'application/vnd.github+json', 'user-agent': 'hdv'})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.loads(r.read().decode('utf-8') or '{}')
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None
        raise


def read_cfg():
    j = gh('/contents/' + CFG_PATH)
    if not j:
        return {}, None
    return json.loads(base64.b64decode(j['content']).decode('utf-8')), j['sha']


def save_cfg(cfg, sha, msg):
    body = {'message': msg, 'content': base64.b64encode(json.dumps(cfg, ensure_ascii=False, indent=1).encode()).decode(), 'branch': 'main'}
    if sha:
        body['sha'] = sha
    gh('/contents/' + CFG_PATH, body)


def tg(token, method, **kw):
    req = urllib.request.Request('https://api.telegram.org/bot%s/%s' % (token, method),
                                 data=urllib.parse.urlencode(kw).encode())
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read().decode('utf-8'))


def tg_chat(token, cfg):
    """Tìm mã cuộc trò chuyện: người dùng chỉ cần nhắn /start cho bot một lần."""
    if cfg.get('tg_chat'):
        return cfg['tg_chat']
    try:
        res = tg(token, 'getUpdates')
        print('Telegram getUpdates:', json.dumps(res, ensure_ascii=False)[:300])
        ups = res.get('result', [])
        for u in reversed(ups):
            m = u.get('message') or u.get('my_chat_member') or {}
            c = (m.get('chat') or {}).get('id')
            if c:
                return str(c)
    except Exception as e:
        print('Telegram:', e)
    return ''


def sim(a, b):
    def k(t):
        t = re.sub(r'[̀-ͯ]', '', __import__('unicodedata').normalize('NFD', (t or '').lower())).replace('đ', 'd')
        return set(w for w in re.split(r'[^a-z0-9]+', t) if len(w) > 1)
    A, B = k(a), k(b)
    return len(A & B) / min(len(A), len(B)) if A and B else 0


def chon_tin(items, n):
    """Tin nóng nhất chưa làm: ưu tiên nhiều báo cùng đưa, rồi mới nhất; không lấy 2 tin cùng một sự việc."""
    now = time.time() * 1000
    ok = [x for x in items if not x.get('da_dang') and (not x.get('t') or now - x['t'] < 14 * 3600e3)]
    ok.sort(key=lambda x: (min(x.get('nong', 0), 4), x.get('t', 0)), reverse=True)
    out = []
    for x in ok:
        if any(sim(x['title'], y['title']) >= 0.45 for y in out):
            continue
        out.append(x)
        if len(out) >= n:
            break
    return out


def main():
    force = os.environ.get('CHAY_NGAY') == '1'
    cfg, sha = read_cfg()
    now = datetime.now(VN)
    slot = None
    if force:
        # máy hẹn giờ Cloudflare gửi kèm khung giờ (đã ghi "đã chạy" rồi); bấm Chạy thử thì không có
        slot = (os.environ.get('SLOT') or '').strip() or 'thu-' + now.strftime('%Y-%m-%d %H:%M')
    elif cfg.get('bat'):
        done = set(cfg.get('da_chay') or [])
        for g in cfg.get('gio') or []:
            hh, mm = map(int, g.split(':'))
            t = now.replace(hour=hh, minute=mm, second=0, microsecond=0)
            key = now.strftime('%Y-%m-%d ') + g
            if 0 <= (now - t).total_seconds() / 60 < CUA_SO and key not in done:
                slot = key
                break
    if not slot:
        print('Chưa đến giờ hẹn (hoặc đang tắt). Giờ VN:', now.strftime('%H:%M'), cfg.get('gio'))
        return
    print('== Chạy bản tin', slot)
    pw = (os.environ.get('HDV_PASS') or '').strip()
    if not pw:
        sys.exit('Thiếu GitHub Secret HDV_PASS (mật khẩu quản lý trang web).')
    r = web('/api/login', {'password': pw})
    if not r.get('admin'):
        raise RuntimeError('HDV_PASS đúng mật khẩu nhân viên nhưng KHÔNG phải mật khẩu quản lý. Hãy sửa secret HDV_PASS thành mật khẩu quản lý.')

    # ghi trước là đã chạy giờ này (tránh 2 lần chạy cùng lúc gửi 2 video)
    if not force:
        cfg.setdefault('da_chay', [])
        cfg['da_chay'] = (cfg['da_chay'] + [slot])[-30:]
        save_cfg(cfg, sha, 'Bản tin tự động ' + slot)
        cfg, sha = read_cfg()

    n = int(cfg.get('so_tin') or 6)
    tron = {k: int(v) for k, v in (cfg.get('tron') or {}).items() if int(v or 0) > 0}
    if not tron:
        tron = {cfg.get('chu_de') or 'nong': n}
    # Trộn chủ đề: lấy đúng số tin từng mục, bỏ tin trùng sự việc giữa các mục; mục nào thiếu thì bù bằng tin nóng
    picks, goiy = [], []
    for cd, k in tron.items():
        g = web('/api/tin/goiy?cd=' + urllib.parse.quote(cd))['items']
        goiy += g
        g = [x for x in g if x['link'] not in {y['link'] for y in picks} and not any(sim(x['title'], y['title']) >= 0.45 for y in picks)]
        got = chon_tin(g, k)
        print('  Mục %s: %d/%d tin' % (cd, len(got), k))
        picks += got
    thieu = sum(tron.values()) - len(picks)
    if thieu > 0:
        g = [x for x in web('/api/tin/goiy?cd=nong')['items'] if x['link'] not in {y['link'] for y in picks}
             and not any(sim(x['title'], y['title']) >= 0.45 for y in picks)]
        bu = chon_tin(g, thieu)
        print('  Bù %d tin nóng' % len(bu))
        picks += bu
    print('Chọn %d tin:' % len(picks))
    for x in picks:
        print('  -', x.get('nguon'), '|', x['title'], '| nóng', x.get('nong'))
    if len(picks) < 3:
        raise SystemExit('Không đủ tin mới (chỉ %d tin chưa làm).' % len(picks))

    arts = []
    for x in picks:
        try:
            a = web('/api/tin/lay', {'link': x['link']})
        except Exception as e:
            print('Không đọc được', x['link'], e)
            a = {}
        arts.append({**x, **{k: v for k, v in a.items() if v}, 'title': a.get('title') or x['title'], 'nguon': a.get('nguon') or x['nguon']})
    kenh = cfg.get('kenh') or 'Nóng 60s'
    bt = web('/api/tin/bantin', {'items': arts, 'kenh': kenh, 'che_do': '60s'}, timeout=300)
    items = [it for it in bt['items'] if it.get('tieu_de') and it.get('nguon')]
    for it in items:
        print('  ✓', it['tieu_de'], '|', it.get('noi_dung', '')[:80], '| sửa:', it.get('sua', ''))

    h = now.hour
    buoi = 'sang' if h < 11 else ('trua' if h < 16 else 'toi')
    token = os.environ.get('TG_TOKEN', '')
    chat = tg_chat(token, cfg) if token else ''
    if chat and not cfg.get('tg_chat'):
        cfg['tg_chat'] = chat
        save_cfg(cfg, sha, 'Lưu mã Telegram')
    name = '60s – %d tin nóng %s (tự động)' % (len(items), now.strftime('%d/%m %H:%M'))
    job = {'kind': 'bantin', 'fmt': cfg.get('fmt') or 'doc', 'name': name, 'kenh': kenh, 'chao': bt.get('chao') or '',
           'items': items, 'che_do': '60s', 'buoi': buoi, 'voice': cfg.get('voice') or 'vieneu_nam',
           'vieneu_voice': cfg.get('vieneu_voice') or '', 'kieu_chu': cfg.get('kieu_chu') or 'vien',
           'rate': cfg.get('rate', 12), 'nen_am': cfg.get('nen_am', True) is not False, 'by': 'Tự động',
           'tu_dong': True, 'tg_chat': chat}
    r = web('/api/jobs', job)
    print('Đã gửi lệnh dựng video, mã', r.get('id'))
    if token and chat:
        try:
            tg(token, 'sendMessage', chat_id=chat, text='🤖 Đang dựng bản tin %s (%d tin). Xong sẽ gửi video vào đây sau khoảng 5–10 phút.\n\n%s' % (
                slot, len(items), '\n'.join('• ' + re.sub(r'\*', '', it['tieu_de']) for it in items)))
        except Exception as e:
            print('Telegram lỗi:', e)
    elif token:
        print('Chưa tìm thấy cuộc trò chuyện Telegram: hãy mở bot và nhắn /start.')


if __name__ == '__main__':
    try:
        main()
    except BaseException as e:
        if isinstance(e, SystemExit) and not e.code:
            raise
        tok = os.environ.get('TG_TOKEN', '')
        if tok:
            try:
                c, _ = read_cfg()
                chat = tg_chat(tok, c)
                if chat:
                    msg = str(e)
                    if '/api/login 401' in msg:
                        msg = 'Sai mật khẩu ở secret HDV_PASS trên GitHub. Hãy sửa lại cho đúng mật khẩu quản lý trang làm video.'
                    tg(tok, 'sendMessage', chat_id=chat, text='⚠️ Bản tin tự động bị lỗi: %s' % msg[:500])
            except Exception:
                pass
        raise
