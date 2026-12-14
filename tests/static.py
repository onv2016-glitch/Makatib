# فحوص ثابتة على ملفات المستودع (بلا متصفح)
import os, re, json, subprocess
from lib import T, ROOT
t = T('static')
html = open(ROOT + '/index.html', encoding='utf-8').read(); sw = open(ROOT + '/sw.js', encoding='utf-8').read()
ver = re.search(r"const VER='([^']+)'", html); t.ok('VER موجود', ver)
t.ok('اسم كاش sw.js بصيغة makatib-vN', re.search(r"const V='makatib-v\d+'", sw))
t.ok('sw.js يمسح كاشه هو فقط (التاجر الحر على نفس النطاق)', "x.startsWith('makatib-')" in sw)
files = subprocess.run(['git', 'ls-files'], cwd=ROOT, capture_output=True, text=True).stdout.split()
imgs = [f for f in files if re.search(r'\.(png|jpe?g|gif|webp)$', f, re.I) and f not in ('icon-192.png', 'icon-512.png')]
t.ok('لا صور في المستودع غير الأيقونات', not imgs, imgs)
t.ok('لا ملفات نسخ احتياطية/بيانات', not [f for f in files if re.search(r'backup|\.json$', f) and f != 'manifest.json'])
# قيمة مفتاح سري فعلية (اسم الدور service_role في SQL ليس مفتاحاً)
sec = re.compile(r'sb_secret_[A-Za-z0-9_\-]{8,}|eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9\.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6[^"]*cm9sZSI6InNlcnZpY2Vfcm9sZ')
bad = [f for f in files if os.path.isfile(os.path.join(ROOT, f)) and not f.startswith('tests/') and not f.endswith(('.png', '.md')) and sec.search(open(os.path.join(ROOT, f), encoding='utf-8', errors='ignore').read())]
t.ok('لا مفاتيح سرية في الملفات', not bad, bad)
mk = re.search(r"window\.__SBKEY!==undefined\?window\.__SBKEY:'([^']*)'", html)
t.ok('مفتاح Supabase في index.html علني (publishable) أو فارغ', mk and (mk.group(1) == '' or mk.group(1).startswith('sb_publishable_')), mk and mk.group(1)[:20])
mu = re.search(r"window\.__SBURL!==undefined\?window\.__SBURL:'([^']*)'", html)
t.ok('رابط Supabase لمشروع حسبة الموردين (ليس مشروع التاجر الحر)', mu and re.fullmatch(r'https://xytwgqtpqlsymjvlmpyc\.supabase\.co', mu.group(1)) and 'obvicsodrphqkvmqamgs' not in html, mu and mu.group(1))
t.ok('مفتاح Supabase موجود ويبدأ بـ sb_publishable_', mk and mk.group(1).startswith('sb_publishable_'))
t.ok('manifest صالح', json.load(open(ROOT + '/manifest.json', encoding='utf-8')).get('start_url'))
t.done()
