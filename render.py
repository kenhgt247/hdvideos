# -*- coding: utf-8 -*-
"""Dựng một video từ job.json (chạy trên máy GitHub Actions).

python render.py job.json out_dir
Kết quả: out_dir/video.mp4 và out_dir/info.json
"""
import json, os, re, sys, time, traceback, unicodedata

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, 'engine'))
import engine as E  # noqa: E402


def slug(s):
    s = unicodedata.normalize('NFD', s or '')
    s = ''.join(c for c in s if unicodedata.category(c) != 'Mn').replace('đ', 'd').replace('Đ', 'D')
    s = re.sub(r'[^A-Za-z0-9]+', '_', s).strip('_')
    return (s or 'video')[:60]


def lv_logo(lv, lvc, out_dir):
    """Logo của lĩnh vực: assets/lv/<lv>/logo.png; chưa có thì tự vẽ logo chữ từ tên thương hiệu."""
    if lv == 'duhoc' or not lvc:
        return os.path.join(HERE, 'engine', 'assets', 'logo.png')
    p = os.path.join(HERE, 'engine', 'assets', 'lv', lv, 'logo.png')
    if os.path.exists(p):
        return p
    from PIL import Image, ImageDraw
    ten = (lvc.get('ten') or lv).upper()
    words, lines = ten.split(), []
    for w in words:                                   # chia 2 dòng cho gọn
        if lines and len(lines[-1]) + len(w) < max(8, len(ten) // 2 + 1):
            lines[-1] += ' ' + w
        else:
            lines.append(w)
    f = E.font(120)
    sizes = [f.getbbox(t, stroke_width=2) for t in lines]
    W = max(b[2] - b[0] for b in sizes) + 80
    H = sum(b[3] - b[1] for b in sizes) + 40 * len(lines) + 40
    im = Image.new('RGBA', (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, W - 1, H - 1), 50, fill=(255, 255, 255, 255), outline=(25, 70, 170, 255), width=10)
    y = 40
    for t, b in zip(lines, sizes):
        d.text(((W - (b[2] - b[0])) / 2 - b[0], y - b[1]), t, font=f, fill=(200, 60, 30) if y > 40 else (25, 70, 170),
               stroke_width=2, stroke_fill=(200, 60, 30) if y > 40 else (25, 70, 170))
        y += b[3] - b[1] + 40
    out = os.path.join(out_dir, 'logo_chu.png')
    im.save(out)
    return out


def log(msg, frac=None):
    pct = '' if frac is None else ' (%d%%)' % int(frac * 100)
    print('>> %s%s' % (msg, pct), flush=True)


def main():
    job_file, out_dir = sys.argv[1], sys.argv[2]
    os.makedirs(out_dir, exist_ok=True)
    with open(job_file, encoding='utf-8') as fh:
        job = json.load(fh)
    if job.get('kind') == 'tin':          # video điểm tin (tintuc.py), luôn ghi nguồn
        import tintuc
        tintuc.main(job, out_dir, slug)
        return
    if job.get('kind') == 'ngam':         # video Ngẫm: nhân vật vẽ bằng code
        import ngam
        ngam.main(job, out_dir, slug)
        return
    if job.get('kind') == 'bantin':       # bản tin nhiều tin (ngang hoặc dọc)
        import bantin
        bantin.main(job, out_dir, slug)
        return
    name = (job.get('name') or '').strip() or 'Video %s' % time.strftime('%d-%m %H:%M')
    info = {'ok': False, 'name': name, 'file': slug(name) + '.mp4', 'created': int(time.time()),
            'by': job.get('by', ''), 'script': job.get('script', '')[:3000],
            'tpl': job.get('tpl', ''), 'ab': job.get('ab', ''), 'abg': job.get('abg', ''), 'batch': job.get('batch', '')}

    # ---- lĩnh vực (du học / ngói màu / ...): logo, chữ trên bút, kho hình, hotline riêng
    lv = re.sub(r'[^a-z0-9_]', '', job.get('lv') or '') or 'duhoc'
    try:
        lvs = json.load(open(os.path.join(HERE, 'engine', 'linhvuc.json'), encoding='utf-8'))
    except Exception:
        lvs = {}
    lvc = lvs.get(lv) or {}
    info['lv'] = lv
    E.PEN_TEXT = None
    E.KHO_LV = None
    E.CHAR_LV = None
    # Mỗi ngày một trường: dùng kho ảnh thật của trường này (ưu tiên trước kho chung)
    tr = re.sub(r'[^a-z0-9_]', '', job.get('truong') or '')
    trd = os.path.join(HERE, 'engine', 'assets', 'truong', tr) if tr else ''
    E.KHO_TRUONG = trd if tr and os.path.isdir(trd) else None
    info['truong'] = tr
    if lv != 'duhoc' and os.path.isdir(os.path.join(HERE, 'engine', 'assets', 'lv', lv, 'nhanvat')):
        E.CHAR_LV = os.path.join(HERE, 'engine', 'assets', 'lv', lv, 'nhanvat')
    if lv != 'duhoc' and lvc:
        E.PEN_TEXT = lvc.get('but') if lvc.get('but') is not None else lvc.get('ten', '')
        E.KHO_LV = os.path.join(HERE, 'engine', 'assets', re.sub(r'[^a-z0-9_]', '', lvc.get('kho') or 'kho_' + lv))

    voice = job.get('voice') or 'vieneu_nam'
    character = job.get('character') or 'auto'
    opts = {'rate': int(job.get('rate') or 0), 'auto': bool(job.get('auto', True)),
            'label': (job.get('label') or '').strip() or None,
            'hotline': (job.get('hotline') or '').strip() or (lvc.get('hotline') or '').strip() or None,
            'logo': lv_logo(lv, lvc, out_dir),
            'out_path': os.path.join(out_dir, 'video.mp4'), 'cover_path': os.path.join(out_dir, 'bia.jpg')}
    if not job.get('logo', True):
        opts['logo'] = None
    E.STROKE = job.get('stroke', True) is not False
    E.REVEAL = job.get('reveal') if job.get('reveal') in ('quet', 'loang') else 'net'
    E.CharItem._cache.clear()
    fmt = job.get('fmt') or 'doc'
    E.set_format(fmt if fmt in E.FORMATS else 'doc')
    info['fmt'] = fmt
    bg = job.get('bg') or 'trang'
    opts['bg'] = bg if bg in dict(E.BG_STYLES) else 'trang'
    sv = job.get('subs', False)
    opts['subs'] = 'noibat' if sv == 'noibat' else bool(sv)
    for k in ('sfx', 'punch', 'emph', 'pop'):            # hiệu ứng bật/tắt, mặc định bật
        E.FX[k] = job.get(k, True) is not False
    ts = job.get('tsnd') or 'giay'
    E.TRANS_SND = ts if ts in ('giay', 'vut', 'tat') else 'giay'
    tr = job.get('trans') or 'xoa'
    opts['trans'] = tr if tr in ('xoa', 'lia', 'xen', 'bang', 'bay') else 'xoa'
    opts['hook'] = job.get('hook', True) is not False
    opts['cam'] = job.get('cam', True) is not False
    pen = job.get('pen', 1)
    pen = {True: 1.0, False: 0.0}.get(pen, pen)
    try:
        pen = max(0.0, min(3.0, float(pen)))
    except (TypeError, ValueError):
        pen = 1.0
    opts['pen_sound'] = pen > 0
    opts['pen_vol'] = pen
    music = os.path.basename(job.get('music') or '')
    if music and os.path.exists(os.path.join(HERE, 'engine', 'assets', 'nhac', music)):
        opts['music'] = os.path.join(HERE, 'engine', 'assets', 'nhac', music)
        opts['music_vol'] = max(0, min(40, int(job.get('music_vol') or 12)))
        info['music'] = music
        try:
            meta = json.load(open(os.path.join(HERE, 'engine', 'assets', 'nhac', '_danh_sach.json'), encoding='utf-8')).get(music, {})
            if str(meta.get('mo_ta', '')).startswith('Nhạc:'):
                info['credit'] = meta['mo_ta']
        except Exception:
            pass
    clone = os.path.basename(job.get('clone') or '')
    clone_src = os.path.join(HERE, 'engine', 'assets', 'giong', clone) if clone else ''

    who = re.sub(r'[^a-z0-9_]', '', job.get('who') or '')
    if who and os.path.isdir(os.path.join(HERE, 'engine', 'assets', 'nhanvat_rieng', who)):
        E.CHAR_OVERRIDE = os.path.join(HERE, 'engine', 'assets', 'nhanvat_rieng', who)
    gender = 'chi' if voice in ('vieneu_nu', 'hoaimy') else 'anh'
    if voice.startswith('vieneu') and job.get('vieneu_voice'):
        lab = E.norm(job['vieneu_voice'])
        tail = lab.split('—')[-1] if '—' in lab else lab
        if tail.replace('·', ' ').split()[:1] == ['nu']:
            gender = 'chi'
    if voice == 'clone' and re.search(r'(^|_)(chi|nu|co|nu_)', os.path.splitext(clone)[0]):
        gender = 'chi'
    opts['character'] = gender if character == 'auto' else character

    if voice == 'clone' and clone_src and os.path.exists(clone_src):
        ref = os.path.join(out_dir, 'giong_mau.wav')
        E.run_ff(['-i', clone_src, '-ac', '1', '-ar', '24000', '-t', '20', ref])
        opts['voice'] = 'vieneu'
        opts['vieneu_ref'] = ref
        info['clone'] = clone
    elif voice.startswith('vieneu'):
        opts['voice'] = 'vieneu'
        opts['vieneu_voice'] = job.get('vieneu_voice') or ('auto:nu' if voice == 'vieneu_nu' else 'auto:nam')
    else:
        opts['voice'] = voice if voice in ('namminh', 'hoaimy', 'none', '_test') else 'namminh'

    t0 = time.time()
    if job.get('preview'):
        try:
            data = E.preview_scenes(job.get('script', ''), opts, out_dir)
            info.update(ok=True, preview=True, **data)
        except E.VideoError as e:
            info['error'] = str(e)
        except Exception as e:
            info['error'] = 'Lỗi khi xem trước: %s' % e
            traceback.print_exc()
        with open(os.path.join(out_dir, 'info.json'), 'w', encoding='utf-8') as fh:
            json.dump(info, fh, ensure_ascii=False)
        print('preview', info.get('ok'), len(info.get('scenes', [])))
        return
    try:
        try:
            E.render(job.get('script', ''), opts, log)
            used = opts['voice']
        except Exception as e:
            if opts['voice'] != 'vieneu':
                raise
            # VieNeu lỗi -> dùng giọng Microsoft để vẫn ra video
            info['fallback'] = 'VieNeu lỗi, đã dùng giọng Microsoft thay thế: %s' % str(e)[-300:]
            log(info['fallback'])
            opts['voice'] = 'hoaimy' if gender == 'chi' else 'namminh'
            E.render(job.get('script', ''), opts, log)
            used = opts['voice']
        if used == 'vieneu' and opts.get('vieneu_ref'):
            info['voice'] = 'Giọng nhân bản: ' + os.path.splitext(clone)[0].replace('_', ' ')
        elif used == 'vieneu':
            info['voice'] = 'VieNeu: ' + (E.LAST_VIENEU.get('picked') or opts.get('vieneu_voice') or '')
        else:
            info['voice'] = {'namminh': 'Microsoft Nam Minh', 'hoaimy': 'Microsoft Hoài My'}.get(used, used)
        if E.LAST_VIENEU.get('voices'):
            info['voices'] = E.LAST_VIENEU['voices']
        info['ok'] = True
        try:
            from posts import make_posts
            info['posts'] = make_posts(job.get('script', ''), name, (job.get('hotline') or lvc.get('hotline') or ''), info.get('credit', ''), info.get('fmt', 'doc'), lvc if lv != 'duhoc' else None)
        except Exception as e:
            print('Không soạn được bài đăng:', e)
        info['seconds'] = int(time.time() - t0)
        info['size'] = os.path.getsize(opts['out_path'])
    except E.VideoError as e:
        info['error'] = str(e)
    except Exception as e:
        info['error'] = 'Lỗi khi dựng video: %s' % e
        traceback.print_exc()
    try:   # câu không có hình hợp trong Kho -> trang web gom lại thành danh sách 'hình còn thiếu'
        seen, miss = set(), []
        for t in E.MISSING:
            t = ' '.join(str(t).replace('*', '').split())[:80]
            if t and t.lower() not in seen:
                seen.add(t.lower()); miss.append(t)
        if miss:
            info['thieu_hinh'] = miss[:30]
    except Exception:
        pass
    if E.LAST_VIENEU.get('voices') and 'voices' not in info:
        info['voices'] = E.LAST_VIENEU['voices']
    with open(os.path.join(out_dir, 'info.json'), 'w', encoding='utf-8') as fh:
        json.dump(info, fh, ensure_ascii=False)
    print(json.dumps({k: v for k, v in info.items() if k not in ('script', 'voices')}, ensure_ascii=False))


if __name__ == '__main__':
    main()
