import json, base64, os, sys, urllib.request, time
K = os.environ['K']; MODEL = 'gemini-3-pro-image'
URL = f'https://generativelanguage.googleapis.com/v1beta/models/{MODEL}:generateContent'
def b64(p): return base64.b64encode(open(p, 'rb').read()).decode()
def ve(prompt, refs, out, ratio):
    parts = [{'inlineData': {'mimeType': 'image/jpeg' if r.endswith('.jpg') else 'image/png', 'data': b64(r)}} for r in refs] + [{'text': prompt}]
    body = {'contents': [{'parts': parts}], 'generationConfig': {'responseModalities': ['IMAGE'], 'imageConfig': {'aspectRatio': ratio, 'imageSize': '2K'}}}
    for lan in range(3):
        try:
            req = urllib.request.Request(URL, json.dumps(body).encode(), {'content-type': 'application/json', 'x-goog-api-key': K})
            d = json.load(urllib.request.urlopen(req, timeout=300))
            for p in d['candidates'][0]['content']['parts']:
                if 'inlineData' in p:
                    open(out, 'wb').write(base64.b64decode(p['inlineData']['data'])); print('OK', out); return True
            print('khong co anh', out, str(d)[:300])
        except Exception as e:
            print('LOI', out, getattr(e, 'read', lambda: b'')()[:300] if hasattr(e, 'read') else e)
        time.sleep(5)
    return False
jobs = json.load(open('ve/jobs.json'))
os.makedirs('ve/ra', exist_ok=True)
for j in jobs:
    refs = [r if r.startswith('ve/') else 've/ra/' + r for r in j['ref']]
    if os.path.exists('ve/ra/' + j['ten'] + '.png'):
        print('da co', j['ten']); continue
    if all(os.path.exists(r) for r in refs):
        ve(j['prompt'], refs, 've/ra/' + j['ten'] + '.png', j.get('khung', '2:3'))
    else:
        print('thieu anh mau cho', j['ten'])
