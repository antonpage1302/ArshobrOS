import json, os, posixpath, re, secrets, shlex, shutil, subprocess, threading, time, urllib.request
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from urllib.parse import urlparse, parse_qs, unquote

SITE = 'https://antonpage1302.github.io'

ROOT = os.path.dirname(os.path.abspath(__file__))
if os.path.basename(ROOT) == 'scripts':  # сам сайт лежит уровнем выше
    ROOT = os.path.dirname(ROOT)
HOME = os.path.expanduser('~')
DATA = os.path.join(HOME, 'storage/shared/ArshobrOS' if os.path.isdir(os.path.join(HOME, 'storage/shared')) else 'ArshobrOS')
os.makedirs(DATA, exist_ok=True)
MP = 'https://cdn.jsdelivr.net/npm/@mediapipe/tasks-vision@0.10.14/'
NEED = {'three.module.js': 'https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.module.js',
        'vision_bundle.mjs': MP + 'vision_bundle.mjs',
        'hand_landmarker.task': 'https://storage.googleapis.com/mediapipe-models/hand_landmarker/hand_landmarker/float16/1/hand_landmarker.task'}
for n in ('internal', 'nosimd_internal'):
    for ext in ('js', 'wasm'):
        NEED[f'wasm/vision_wasm_{n}.{ext}'] = MP + f'wasm/vision_wasm_{n}.{ext}'

def download():
    for name, url in NEED.items():
        path = os.path.join(ROOT, 'vendor', name)
        if os.path.exists(path):
            continue
        os.makedirs(os.path.dirname(path), exist_ok=True)
        print('Скачиваю', name)
        try:
            urllib.request.urlretrieve(url, path + '.part')
            os.replace(path + '.part', path)
        except Exception as e:
            print('  не вышло:', e)

tok_file = os.path.join(HOME, '.arshobr_token')
if not os.path.exists(tok_file):
    with open(tok_file, 'w') as f:
        f.write(secrets.token_hex(16))
TOKEN = open(tok_file).read().strip()

def run(args, timeout=20):
    try:
        r = subprocess.run(args, capture_output=True, text=True, timeout=timeout,
                           env={**os.environ, 'RISH_APPLICATION_ID': 'com.termux'})
        return r.stdout + r.stderr
    except Exception as e:
        return 'Ошибка: ' + str(e)

# Кнопки громкости: в режиме ipd изменение громкости превращается в шаг IPD
vol = {'mode': 'sound', 'seen': 0.0, 'd': 0}
def watch_volume():
    base = None
    while True:
        time.sleep(0.3)
        if vol['mode'] != 'ipd' or time.time() - vol['seen'] > 3 or not shutil.which('termux-volume'):
            base = None
            continue
        try:
            m = next(s for s in json.loads(run(['termux-volume'], 5)) if s['stream'] == 'music')
            if base is None:
                base = max(1, min(m['max_volume'] - 1, m['volume']))
            elif m['volume'] != base:
                vol['d'] += 1 if m['volume'] > base else -1
            else:
                continue
            run(['termux-volume', 'music', str(base)], 5)
        except Exception as e:
            print('Громкость:', e)

def wifi_scan():
    run(['rish', '-c', 'cmd wifi start-scan'])
    time.sleep(3)
    out = run(['rish', '-c', 'cmd wifi list-scan-results'])
    nets = {}
    for line in out.splitlines():
        m = re.match(r'\s*(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}\s+\d+\s+\S+\s+\S+\s+(.*?)\s*(\[.*)$', line)
        if m and m[1]:
            sec = 'wpa2' if 'PSK' in m[2] else 'wpa3' if 'SAE' in m[2] else 'open'
            nets[m[1]] = {'ssid': m[1], 'sec': sec}
    return list(nets.values())

class H(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, '.mjs': 'text/javascript', '.js': 'text/javascript', '.wasm': 'application/wasm'}

    def __init__(self, *a, **k):
        super().__init__(*a, directory=ROOT, **k)

    def end_headers(self):
        if self.headers.get('Origin') == SITE:  # ответы читает только ваш сайт
            self.send_header('Access-Control-Allow-Origin', SITE)
            self.send_header('Vary', 'Origin')
        super().end_headers()

    def do_OPTIONS(self):
        ok = self.headers.get('Origin') == SITE
        self.send_response(204 if ok else 403)
        if ok:
            self.send_header('Access-Control-Allow-Methods', 'GET, POST, DELETE')
            self.send_header('Access-Control-Allow-Headers', 'X-Token')
            self.send_header('Access-Control-Allow-Private-Network', 'true')
        self.end_headers()

    def log_message(self, *a):
        pass

    def reply(self, data, code=200, kind='text/plain; charset=utf-8'):
        if not isinstance(data, bytes):
            data = data.encode()
        self.send_response(code)
        self.send_header('Content-Type', kind)
        self.send_header('Content-Length', str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def handle_any(self):
        # только этот телефон и только страница с ключом
        if self.headers.get('Host') not in ('127.0.0.1:8080', 'localhost:8080'):
            return self.reply('нет', 403)
        url = urlparse(self.path)
        query = parse_qs(url.query)
        if not url.path.startswith('/api/'):
            # отдаём только файлы системы, а не всю папку
            p = posixpath.normpath(unquote(url.path))
            if p not in ('/', '/index.html', '/sw.js') and not p.startswith('/vendor/'):
                return self.reply('нет такого', 404)
            return super().do_GET() if self.command == 'GET' else super().do_HEAD()
        if not secrets.compare_digest(self.headers.get('X-Token', ''), TOKEN):
            return self.reply('Откройте ссылку, которую напечатал server.py', 403)
        body = self.rfile.read(int(self.headers.get('Content-Length') or 0))
        if url.path == '/api/files':
            names = [n for n in os.listdir(DATA) if os.path.isfile(os.path.join(DATA, n))]
            return self.reply(json.dumps(names), kind='application/json')
        if url.path == '/api/file':
            name = os.path.basename(query.get('n', [''])[0])
            if not name or name.startswith('.'):
                return self.reply('плохое имя', 400)
            path = os.path.join(DATA, name)
            if self.command == 'POST':
                with open(path, 'wb') as f:
                    f.write(body)
            elif not os.path.isfile(path):
                return self.reply('нет файла', 404)
            elif self.command == 'DELETE':
                os.remove(path)
            else:
                with open(path, 'rb') as f:
                    return self.reply(f.read(), kind='application/octet-stream')
            return self.reply('ok')
        if url.path == '/api/vol':
            vol['mode'], vol['seen'] = query.get('mode', ['sound'])[0], time.time()
            d, vol['d'] = vol['d'], 0
            return self.reply(json.dumps({'d': d}), kind='application/json')
        if url.path == '/api/wifi':
            if not shutil.which('rish'):
                return self.reply('Не найден rish: настройте Shizuku в Termux', 500)
            if self.command == 'GET':
                return self.reply(json.dumps(wifi_scan()), kind='application/json')
            j = json.loads(body)
            if 'on' in j:
                cmd = 'cmd wifi set-wifi-enabled ' + ('enabled' if j['on'] else 'disabled')
            else:
                sec = j['sec'] if j['sec'] in ('open', 'wpa2', 'wpa3') else 'wpa2'
                cmd = f"cmd wifi connect-network {shlex.quote(j['ssid'])} {sec}"
                if sec != 'open':
                    cmd += ' ' + shlex.quote(j['pw'])
            return self.reply(run(['rish', '-c', cmd]).strip()[:60] or 'Команда отправлена')
        if url.path == '/api/bt':
            if not shutil.which('rish'):
                return self.reply('Не найден rish: настройте Shizuku в Termux', 500)
            if self.command == 'GET':
                out = run(['rish', '-c', 'dumpsys bluetooth_manager']).split('Bonded devices:')
                names = re.findall(r'^\s*(?:[0-9A-FX]{2}:){5}[0-9A-F]{2}\s*(?:\[[^\]]*\])?\s*(.+)$', out[1].split('\n\n')[0], re.M) if len(out) > 1 else []
                return self.reply(json.dumps(names), kind='application/json')
            j = json.loads(body)
            cmd = 'am start -a android.settings.BLUETOOTH_SETTINGS' if 'settings' in j else 'cmd bluetooth_manager ' + ('enable' if j['on'] else 'disable')
            return self.reply(run(['rish', '-c', cmd]).strip()[:60] or 'Команда отправлена')
        self.reply('нет такого', 404)

    do_GET = do_POST = do_DELETE = do_HEAD = handle_any

if os.path.exists(os.path.join(ROOT, 'index.html')):
    download()
threading.Thread(target=watch_volume, daemon=True).start()
server = ThreadingHTTPServer(('127.0.0.1', 8080), H)
link = SITE + '/ArshobrOS/#' + TOKEN
print('Arshobr OS:', link)
for cmd in (['termux-wake-lock'], ['termux-open-url', link]):
    if shutil.which(cmd[0]):
        run(cmd)
server.serve_forever()
