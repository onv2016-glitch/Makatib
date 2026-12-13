# فحوص ثابتة على ملفات المستودع (بلا متصفح)
import os, re, json, subprocess
from lib import T, ROOT
t = T('static')
html = open(ROOT + '/index.html', encoding='utf-8').read(); sw = open(ROOT + '/sw.js', encoding='utf-8').read()
ver = re.search(r"const VER='([^']+)'", html); t.ok('VER موجود', ver)
t.ok('اسم كاش sw.js بصيغة makatib-vN', re.search(r"const V='makatib-v\d+'", sw))
files = subprocess.run(['git', 'ls-files'], cwd=ROOT, capture_output=True, text=True).stdout.split()
imgs = [f for f in files if re.search(r'\.(png|jpe?g|gif|webp)$', f, re.I) and f not in ('icon-192.png', 'icon-512.png')]
t.ok('لا صور في المستودع غير الأيقونات', not imgs, imgs)
t.ok('لا ملفات نسخ احتياطية/بيانات', not [f for f in files if re.search(r'backup|\.json$', f) and f != 'manifest.json'])
sec = re.compile(r'sb_secret_|service_role|eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9\.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6[^"]*cm9sZSI6InNlcnZpY2Vfcm9sZ')
bad = [f for f in files if os.path.isfile(os.path.join(ROOT, f)) and not f.startswith('tests/') and not f.endswith(('.png', '.md')) and sec.search(open(os.path.join(ROOT, f), encoding='utf-8', errors='ignore').read())]
t.ok('لا مفاتيح سرية في الملفات', not bad, bad)
t.ok('manifest صالح', json.load(open(ROOT + '/manifest.json', encoding='utf-8')).get('start_url'))
t.done()
