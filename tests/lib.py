# أدوات مشتركة لاختبارات حسبة الموردين (Playwright بايثون، بلا خادم)
import os, math, glob, json, sys, threading, http.server, socketserver, functools
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PORT = int(os.environ.get('MK_PORT', '8199'))
URL = os.environ.get('MK_URL', f'http://127.0.0.1:{PORT}/index.html')
SHOTS = os.environ.get('SHOTS', '/tmp/makatib_shots')

def _serve():
    class Q(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a): pass
    h = functools.partial(Q, directory=ROOT)
    class S(socketserver.ThreadingMixIn, socketserver.TCPServer):
        allow_reuse_address = True; daemon_threads = True
    try:
        srv = S(('127.0.0.1', PORT), h)
    except OSError:
        return None  # يعمل خادم مسبقاً (run_all.sh)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv

def launch(p):
    try:
        return p.chromium.launch()
    except Exception:
        ex = sorted(glob.glob('/opt/pw-browsers/chromium-*/chrome-linux*/chrome'))
        if not ex: raise
        return p.chromium.launch(executable_path=ex[-1])

class T:
    """سجل نتائج: ok(name, cond, info)"""
    def __init__(self, name):
        self.name = name; self.n = 0; self.fail = []
    def ok(self, name, cond, info=''):
        self.n += 1
        if not cond:
            self.fail.append(name); print('  ✗', name, str(info)[:300])
        return cond
    def eq(self, name, a, b, tol=0.005):
        try: c = abs(float(a) - float(b)) <= tol
        except Exception: c = a == b
        return self.ok(name, c, f'{a!r} != {b!r}')
    def done(self):
        print(f'RESULT {self.n - len(self.fail)} / {self.n} {self.fail}')
        sys.exit(1 if self.fail else 0)

def page(br, w=390, h=800, errs=None, sb=''):
    """صفحة جديدة بتخزين نظيف (سياق مستقل). sb = رابط Supabase (فارغ = الوضع المحلي بلا حساب، حتى بعد وضع رابط المشروع الحقيقي)"""
    ctx = br.new_context(viewport={'width': w, 'height': h}, service_workers='block')
    ctx.add_init_script(f"window.__SBURL={json.dumps(sb)};window.__SBKEY={json.dumps('sb_publishable_test' if sb else '')}")
    pg = ctx.new_page()
    pg.route('**/cdnjs.cloudflare.com/**', lambda r: r.abort())
    if errs is not None:
        pg.on('pageerror', lambda e: errs.append(str(e)))
    pg.goto(URL); pg.wait_for_function('typeof S=="object"&&typeof render=="function"')
    pg.wait_for_timeout(1000)  # بعد تنبيه الأسطر غير المكتملة عند الفتح (900ms) حتى لا يتسابق مع الاختبار
    return pg

def go(pg, t):
    pg.evaluate('t=>go(t)', t); pg.wait_for_timeout(60)

def okm(pg, need=True):
    """اضغط «تأكيد» في نوافذ التأكيد (cfm ثم ask) حتى لا يبقى شيء"""
    n = 0
    for _ in range(6):
        if pg.is_visible('#cf #cfy'): pg.click('#cf #cfy')
        elif pg.is_visible('#m #ok'): pg.click('#m #ok')
        else:
            if n or not need: break
            pg.wait_for_timeout(100); continue
        n += 1; pg.wait_for_timeout(60)
    return n

def S(pg):
    return pg.evaluate('JSON.parse(JSON.stringify(S))')

def overflow(pg):
    return pg.evaluate('''()=>{const d=document.documentElement,n=document.getElementById('nav');
      return {page:d.scrollWidth-d.clientWidth, nav:n?n.scrollWidth-n.clientWidth:0, tabs:n?n.querySelectorAll('button').length:0}}''')

# أصل الحساب: رصيد المورد = افتتاحي + فواتير الاستلام − سندات الصرف (غير الملغاة)
def line(b):
    """مبلغ السطر = العدد × السعر مقرّباً للهللة (v37)، كما يظهر في الفاتورة"""
    return math.floor(b['q'] * b['b'] * 100 + .5) / 100

def oracle(s, n, a='0', z='9'):
    ob = [o for o in s.get('ob', []) if o.get('t') == 'off' and o['n'] == n and not o.get('x')]
    st = [b for b in s.get('stock', []) if b['off'] == n and not b.get('x')]
    vc = [v for v in s.get('vch', []) if v.get('k') == 's' and v['w'] == n and not v.get('x')]
    open_ = sum(o['a'] for o in ob if o['d'] < a) + sum(line(b) for b in st if b['d'] < a) - sum(v['a'] for v in vc if v['d'] < a)
    bill = sum(o['a'] for o in ob if a <= o['d'] <= z) + sum(line(b) for b in st if a <= b['d'] <= z)
    paid = sum(v['a'] for v in vc if a <= v['d'] <= z)
    return {'open': open_, 'bill': bill, 'paid': paid, 'rem': round(open_ + bill - paid, 2)}

def suppliers(s):
    return sorted({b['off'] for b in s.get('stock', []) if not b.get('x')} | {v['w'] for v in s.get('vch', []) if v.get('k') == 's' and not v.get('x')}
                  | {o['n'] for o in s.get('ob', []) if o.get('t') == 'off' and not o.get('x')} | set(s.get('offs', [])))

def run(fn):
    srv = _serve()
    with sync_playwright() as p:
        br = launch(p)
        try: fn(br)
        finally: br.close()

def set_off(pg, off):
    """مورد السطر في فاتورة الاستلام: الخانة مخفية إن كان مورد الفاتورة معروفاً (v80)، ونضغط «مورد مختلف» إن اختلف"""
    if not pg.is_visible('#off'):
        if pg.evaluate('S.sd.off') == off: return
        pg.click('#st_ofb')
    pg.fill('#off', off)
