# عامل الخدمة sw.js (v37): نت ضعيف، موقع متعطل، زر التحديث، والترقية. موقع مؤقت من نفس الملفات بلا رابط الخادم الحقيقي
import shutil, tempfile, threading, http.server, socketserver, functools, re, time
from lib import *

D = tempfile.mkdtemp(prefix='mk_pwa_'); PT = int(os.environ.get('MK_PWA_PORT', '8397'))
for f in ('index.html', 'sw.js', 'manifest.json', 'icon-192.png', 'icon-512.png'): shutil.copy(os.path.join(ROOT, f), D)
def edit(f, a, b):
    p = os.path.join(D, f); s = open(p, encoding='utf-8').read(); n = re.sub(a, b, s, count=1); assert n != s, f; open(p, 'w', encoding='utf-8').write(n)
edit('index.html', r"window\.__SBURL!==undefined\?window\.__SBURL:'[^']*'", "''")   # محلي بلا حساب
M = {'m': 'ok'}
class H(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
    def do_GET(self):
        if M['m'] == 'hang':
            for _ in range(100):
                if M['m'] != 'hang': break
                time.sleep(0.1)
        if M['m'] == '503': self.send_response(503); self.end_headers(); self.wfile.write(b'Service down'); return
        super().do_GET()
class Sv(socketserver.ThreadingMixIn, socketserver.TCPServer): allow_reuse_address = True; daemon_threads = True

def main(br):
    t = T('pwa'); errs = []; sv = Sv(('127.0.0.1', PT), functools.partial(H, directory=D)); threading.Thread(target=sv.serve_forever, daemon=True).start()
    U = f'http://127.0.0.1:{PT}/index.html'; ctx = br.new_context(viewport={'width': 390, 'height': 800}); p = ctx.new_page(); p.on('pageerror', lambda e: errs.append(str(e)))
    p.goto(U); t.ok('لا اتصال بأي خادم في هذا الاختبار', p.evaluate('SBC.url') == ''); p.wait_for_timeout(1800); p.reload(); p.wait_for_timeout(1000)
    t.ok('عامل الخدمة يعمل', p.evaluate('!!navigator.serviceWorker.controller'))
    p.evaluate("S.ob.push({id:uid(),t:'off',n:'مورد',a:77,d:'2026-01-01',x:0});save()"); rem = lambda: p.evaluate("acc('مورد','0','9').rem")
    ctx.set_offline(True); p.reload(); p.wait_for_timeout(600); t.eq('بدون نت: يفتح وبياناته فيه', rem(), 77); ctx.set_offline(False)
    M['m'] = '503'; p.reload(); p.wait_for_timeout(600); t.ok('الموقع متعطل (503): التطبيق يفتح', p.evaluate("typeof S=='object'") and rem() == 77)
    M['m'] = 'hang'; s = time.time(); p.goto(U, timeout=9000, wait_until='domcontentloaded'); dt = time.time() - s
    t.ok('نت معلّق: يفتح خلال 6 ثوانٍ', dt < 6 and rem() == 77, round(dt, 1)); M['m'] = 'ok'; p.wait_for_timeout(400); p.goto(U); p.wait_for_timeout(600)
    for _ in range(4): p.evaluate('appRefresh()'); p.wait_for_timeout(500)
    K = "caches.keys().then(async k=>{const o=[];for(const x of k)o.push(...(await(await caches.open(x)).keys()).map(r=>r.url));return o})"
    k = p.evaluate(K); t.ok('زر التحديث لا يراكم نسخاً', not any('rf=' in x for x in k) and len(k) <= 6, k)
    # ترقية
    edit('index.html', r"VER='[^']+'", "VER='2027-01-01 · 99'"); edit('sw.js', r'makatib-v\d+', 'makatib-v99'); p.click('#h_rf')
    try: p.wait_for_function("VER.endsWith('99')", timeout=9000)
    except Exception: pass
    t.ok('الترقية بزر التحديث', p.evaluate('VER').endswith('99')); t.eq('والبيانات باقية', rem(), 77); p.wait_for_timeout(1200)
    t.eq('كاش النسخة القديمة حُذف', p.evaluate('caches.keys()'), ['makatib-v99'])
    ctx.set_offline(True); p.reload(); p.wait_for_timeout(500); t.ok('النسخة الجديدة تفتح بدون نت', p.evaluate('VER').endswith('99'))
    t.ok('بلا أخطاء جافاسكربت', not errs, errs[:3]); sv.shutdown(); shutil.rmtree(D, ignore_errors=True); t.done()

run(main)
