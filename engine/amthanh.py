# -*- coding: utf-8 -*-
"""Âm thanh cho Video Ngẫm: nhạc piano chậm tự tổng hợp, tiếng động nhẹ, nhạc tự hạ khi có giọng, chuẩn âm lượng −14 LUFS.

Ý tưởng học từ LumReels (github.com/lumtekvn/lumreels, giấy phép MIT): nhạc và tiếng động tự tổng hợp
(không tải file), nhạc nhường giọng (sidechain), chuẩn hoá loudness hai lượt theo mức Facebook/TikTok.
Viết lại bằng numpy cho bộ dựng Python."""
import json
import re
import subprocess

import numpy as np


def _bp_noise(n, sr, lo, hi, rng):
    """Nhiễu lọc dải [lo, hi] Hz (lọc trong miền tần số)."""
    x = rng.standard_normal(n)
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(n, 1 / sr)
    X[(f < lo) | (f > hi)] = 0
    y = np.fft.irfft(X, n)
    return y / (np.abs(y).max() or 1)


def _sweep_noise(dur, sr, f0, f1, rng, width=1.2, step=0.02):
    """Nhiễu có dải lọc quét từ f0 tới f1 (ghép từng đoạn ngắn, hoà mép)."""
    n = int(dur * sr)
    out = np.zeros(n)
    seg = int(step * sr)
    win = np.hanning(seg * 2)
    for s in range(0, n, seg):
        u = s / max(1, n - 1)
        fc = f0 * (f1 / f0) ** u
        y = _bp_noise(seg * 2, sr, fc / width, fc * width, rng) * win
        e = min(n, s + seg * 2)
        out[s:e] += y[:e - s]
    return out / (np.abs(out).max() or 1)


def _bell(f, dur, sr, tau=0.6):
    t = np.arange(int(dur * sr)) / sr
    env = np.minimum(1, t / 0.003) * np.exp(-t / tau)
    return env * (np.sin(2 * np.pi * f * t) + 0.35 * np.sin(2 * np.pi * f * 2.76 * t) * np.exp(-t / (tau * 0.4))
                  + 0.15 * np.sin(2 * np.pi * f * 5.4 * t) * np.exp(-t / (tau * 0.2)))


def sfx(name, sr, seed=3):
    """Tiếng động ngắn, đỉnh 1.0. whoosh: chuyển góc máy · pop: dấu ? ! · giot: giọt mồ hôi · sao: lấp lánh
    · riser: dâng 1,5s trước câu ngẫm · chime: chuông gió 3 nốt ở chữ đầu câu ngẫm."""
    rng = np.random.default_rng(seed)
    if name == 'whoosh':
        d = 0.55
        y = _sweep_noise(d, sr, 300, 2600, rng)
        t = np.arange(len(y)) / sr
        y *= np.sin(np.pi * np.minimum(1, t / d)) ** 1.6
    elif name == 'pop':
        d = 0.14
        t = np.arange(int(d * sr)) / sr
        f = 1100 * (320 / 1100) ** np.minimum(1, t / 0.05)
        y = np.sin(2 * np.pi * np.cumsum(f) / sr) * np.minimum(1, t / 0.001) * np.exp(-t / 0.035)
    elif name == 'giot':
        d = 0.28
        t = np.arange(int(d * sr)) / sr
        f = 600 * (2000 / 600) ** np.minimum(1, t / 0.04)
        y = np.sin(2 * np.pi * np.cumsum(f) / sr) * np.minimum(1, t / 0.002) * np.exp(-t / 0.03)
        y += 0.35 * np.sin(2 * np.pi * 1650 * t) * np.where(t > 0.04, np.exp(-(t - 0.04) / 0.05), 0)
    elif name == 'sao':
        d = 0.9
        y = np.zeros(int(d * sr))
        for k in range(9):
            s = int(rng.uniform(0, 0.55) * sr)
            b = _bell(rng.uniform(2200, 4200), 0.35, sr, tau=0.12) * rng.uniform(0.4, 1)
            y[s:s + len(b)] += b[:len(y) - s]
    elif name == 'riser':
        d = 1.5
        t = np.arange(int(d * sr)) / sr
        y = _sweep_noise(d, sr, 250, 3800, rng, width=1.35) * (t / d) ** 2
        f = 180 * (520 / 180) ** (t / d)
        y += 0.5 * np.sin(2 * np.pi * np.cumsum(f) / sr) * (t / d) ** 2.4
    elif name == 'chime':
        y = np.zeros(int(1.6 * sr))
        for k, f in enumerate((1318.5, 1568.0, 2093.0)):           # E6 G6 C7 đi lên
            b = _bell(f, 1.2, sr, tau=0.45)
            s = int(k * 0.11 * sr)
            y[s:s + len(b)] += b[:len(y) - s] * (0.9 - 0.15 * k)
    else:
        return np.zeros(1)
    return (y / (np.abs(y).max() or 1)).astype(np.float32)


def piano_bed(n, sr, seed=7):
    """Nhạc nền piano chậm 70 BPM, không trống: hợp âm rải + pad trầm + vang. Trả mảng float ~[-1, 1]."""
    rng = np.random.default_rng(seed)
    out = np.zeros(n + sr * 4)
    beat = 60 / 70
    # vòng hợp âm C - G/B - Am - F (ấm, chậm), mỗi hợp âm 4 phách
    prog = [(48, 55, 60, 64, 67), (47, 55, 59, 62, 67), (45, 52, 57, 60, 64), (41, 53, 57, 60, 65)]
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)

    def note(f, dur, vel):
        t = np.arange(int(dur * sr)) / sr
        env = np.minimum(1, t / 0.006) * np.exp(-t / (0.9 + 120 / f))
        y = sum(a * np.sin(2 * np.pi * f * h * t * (1 + 0.0004 * h)) * np.exp(-t * h * 0.35)
                for h, a in ((1, 1), (2, 0.45), (3, 0.2), (4, 0.1)))
        return y * env * vel

    k = 0
    while True:
        s0 = int(k * beat * sr)
        if s0 >= n:
            break
        ch = prog[(k // 4) % 4]
        if k % 4 == 0:                                             # nốt trầm + pad mềm đầu ô nhịp
            b = note(hz(ch[0] - 12), beat * 4, 0.55)
            out[s0:s0 + len(b)] += b
            t = np.arange(int(beat * 4 * sr)) / sr
            pad = sum(np.sin(2 * np.pi * hz(m) * t) for m in ch[1:4]) * np.minimum(1, t / 0.9) * np.minimum(1, (t[::-1]) / 0.9) * 0.05
            out[s0:s0 + len(pad)] += pad
        # rải: 2 nốt mỗi phách, nhẹ tay, lệch nhịp người chơi một chút
        for j in range(2):
            m = ch[1 + (k * 2 + j) % 4] + (12 if (k // 8) % 2 and j else 0)
            s = s0 + int((j * beat / 2 + rng.uniform(0, 0.015)) * sr)
            y = note(hz(m), beat * 2.5, 0.22 + 0.06 * rng.random())
            out[s:s + len(y)] += y
        k += 1
    for d_, g in ((0.11, 0.32), (0.23, 0.22), (0.37, 0.14)):       # vang phòng nhỏ
        dl = int(d_ * sr)
        out[dl:] += out[:-dl] * g
    out = out[:n]
    fade = int(min(3.0, n / sr / 3) * sr)                         # tắt dần 3 giây cuối
    out[-fade:] *= np.linspace(1, 0, fade) ** 1.5
    out[:int(0.8 * sr)] *= np.linspace(0, 1, int(0.8 * sr))
    return (out / (np.abs(out).max() or 1)).astype(np.float32)


def duck(voice, sr, amount_db=11.0, attack=0.02, release=0.4):
    """Hệ số nhân cho nhạc: hạ ~amount_db khi có giọng, lên lại từ từ khi hết câu."""
    hop = sr // 100
    m = len(voice) // hop
    env = np.sqrt(np.mean(voice[:m * hop].reshape(m, hop) ** 2, axis=1)) if m else np.zeros(1)
    on = np.clip((env - 300) / 1200, 0, 1)
    g = np.zeros_like(on)
    a, r = 1 - np.exp(-1 / (attack * 100)), 1 - np.exp(-1 / (release * 100))
    cur = 0.0
    for i, v in enumerate(on):
        cur += (v - cur) * (a if v > cur else r)
        g[i] = cur
    low = 10 ** (-amount_db / 20)
    gain = 1 - (1 - low) * g
    return np.interp(np.arange(len(voice)), np.arange(len(gain)) * hop, gain).astype(np.float32)


def place(track, clip, t, sr, gain):
    s = int(max(0.0, t) * sr)
    if s >= len(track):
        return
    e = min(len(track), s + len(clip))
    track[s:e] += clip[:e - s] * gain


def loudnorm(ffmpeg, src, dst, lufs=-14.0):
    """Chuẩn âm lượng hai lượt (đo rồi chỉnh) → AAC 48 kHz stereo. Lỗi thì trả False để dùng bản thường."""
    try:
        r = subprocess.run([ffmpeg, '-hide_banner', '-nostats', '-i', src, '-af', f'loudnorm=I={lufs}:TP=-1.5:LRA=11:print_format=json',
                            '-f', 'null', '-'], capture_output=True, text=True, timeout=180)
        j = json.loads(re.findall(r'\{[^{}]*"input_i"[^{}]*\}', r.stderr)[-1])
        af = (f"loudnorm=I={lufs}:TP=-1.5:LRA=11:measured_I={j['input_i']}:measured_TP={j['input_tp']}:"
              f"measured_LRA={j['input_lra']}:measured_thresh={j['input_thresh']}:offset={j['target_offset']}:linear=true")
        r2 = subprocess.run([ffmpeg, '-y', '-hide_banner', '-loglevel', 'error', '-i', src, '-af', af, '-ar', '48000', '-ac', '2', dst],
                            capture_output=True, text=True, timeout=180)
        return r2.returncode == 0
    except Exception as e:  # noqa: BLE001
        print('Chuẩn âm lượng lỗi, dùng bản thường:', e)
        return False
