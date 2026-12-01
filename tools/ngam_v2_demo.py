"""Isolated offline preview only. No publishing, secrets, or external TTS."""
import json, os, subprocess, sys
from pathlib import Path
root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / 'engine'))
import ngam
import tintuc as T
import engine as E
def local_tts(texts, job, tmp, log):
    files = []
    for i, text in enumerate(texts):
        raw = os.path.join(tmp, f'raw{i}.wav')
        out = os.path.join(tmp, f'voice{i}.wav')
        # Two offline voices for motion timing; not production voice quality.
        subprocess.run(['espeak-ng', '-v', 'vi', '-s', '188', '-p', '62' if os.path.basename(tmp) == 'be' else '36', '-w', raw, text], check=True)
        E.run_ff(['-i', raw, '-ar', '44100', '-ac', '1', out])
        files.append(out)
    return files, 'eSpeak NG offline preview', ''
T.tts_all = local_tts
job = json.loads((root / 'tools' / 'ngam_v2_demo.json').read_text(encoding='utf8'))
out = root / 'preview-out'
out.mkdir(exist_ok=True)
ngam.main(job, str(out), lambda _: 'ngam-v2-demo')
info = json.loads((out / 'info.json').read_text(encoding='utf8'))
if not info.get('ok') or not (out / 'video.mp4').exists():
    raise SystemExit(info.get('error', 'Render failed'))
