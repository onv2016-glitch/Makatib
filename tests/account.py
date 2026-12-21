# الحساب (منقول من Tajer t78/t86): نسيت كلمة المرور، وتغيير الإيميل للمالك، والعودة من رابط تأكيد التسجيل.
# يعمل على نفس الخادم الوهمي (tests/sb_up.sh). روابط البريد تُقرأ من أدوات المحاكي /mock/* (للاختبار فقط).
import os, json, subprocess, urllib.request
from lib import *

SB = os.environ.get('MK_SB', 'http://127.0.0.1:54400')
KEY = 'sb_publishable_test'
PSQL = ['psql', '-h', os.environ.get('PGHOST', '/tmp/pg'), '-p', os.environ.get('PGPORT', '54329'), '-U', os.environ.get('PGUSER', 'postgres'), '-d', 'mk_s', '-X', '-At']
def sql(q):
    r = subprocess.run(PSQL + ['-c', q], capture_output=True, text=True); return (r.stdout.strip() + r.stderr.strip())
def mock(path):
    rq = urllib.request.Request(SB + path, headers={'apikey': KEY})
    with urllib.request.urlopen(rq, timeout=10) as r: return json.loads(r.read() or b'{}')
def vis(p, s): return p.evaluate("s=>{const e=document.querySelector(s);return !!e&&getComputedStyle(e).display!='none'}", s)
def au(p): return p.inner_text('#au') if vis(p, '#au') else ''
def wait(p, js, ms=8000):
    try: p.wait_for_function(js, timeout=ms); return True
    except Exception: return False
UID = lambda em: sql(f"select id from auth.users where email='{em}'")
XSS = '<img src=x onerror=window.__x=1>'

def signup(p, em, pw='123456'):
    p.click('#au_up'); p.fill('#au_e', em); p.fill('#au_p', pw); p.click('#au_b'); p.wait_for_timeout(1200)
def login(p, em, pw):
    if not vis(p, '#au_e'): p.evaluate("auLogin('in')")
    p.fill('#au_e', em); p.fill('#au_p', pw); p.click('#au_b'); p.wait_for_timeout(1500)

def main(br):
    t = T('account'); errs = []
    sql("insert into sub_codes(hash,hint,kind) values (code_hash('HM-ACCT-2222-7777'),'7777','y1') on conflict do nothing")

    # ---------- 1) نسيت كلمة المرور ----------
    A = page(br, errs=errs, sb=SB); signup(A, 'acc@x.com', 'Oldpass11')
    A.fill('#og_n', 'منشأة الحساب'); A.fill('#og_w', 'سالم'); A.fill('#og_c', 'HM-ACCT-2222-7777'); A.click('#og_b'); A.wait_for_timeout(2500)
    t.ok('المالك دخل', A.evaluate('SY.on&&SY.role') == 'owner')
    A.evaluate('syOut(1)'); A.wait_for_timeout(1500)
    t.ok('زر «نسيت كلمة المرور؟» في شاشة الدخول', vis(A, '#au_fg'))
    t.ok('لا زر استعادة في «حساب جديد»', A.evaluate("(()=>{auLogin('up');const x=!!document.querySelector('#au_fg');auLogin('in');return !x})()"))
    A.click('#au_fg'); A.wait_for_timeout(200)
    t.ok('شاشة الاستعادة', vis(A, '#rc_e') and 'استعادة كلمة المرور' in au(A))
    A.fill('#rc_e', 'bad'); A.click('#rc_b'); A.wait_for_timeout(200)
    t.ok('إيميل غير صحيح يُرفض قبل الإرسال', 'غير صحيح' in A.inner_text('#aue'))
    A.fill('#rc_e', 'nobody@x.com'); A.click('#rc_b'); A.wait_for_timeout(800)
    m1 = A.inner_text('#au_rcm') if vis(A, '#au_rcm') else ''
    t.ok('رسالة محايدة لإيميل غير مسجّل', 'إن كان الإيميل مسجلاً' in m1, m1)
    A.fill('#rc_e', 'acc@x.com'); A.click('#rc_b'); A.wait_for_timeout(300)
    t.ok('مهلة 60 ثانية بين الطلبات من الجهاز', 'انتظر' in A.inner_text('#aue'), A.inner_text('#aue'))
    A.evaluate("localStorage.removeItem('mk_rcv_t')")
    A.fill('#rc_e', 'acc@x.com'); A.click('#rc_b'); A.wait_for_timeout(800)
    m2 = A.inner_text('#au_rcm') if vis(A, '#au_rcm') else ''
    t.ok('نفس الرسالة لإيميل مسجّل (لا كشف)', m1 == m2 and m2 != '', [m1, m2])
    link = mock('/mock/last_recover?email=acc@x.com').get('link')
    t.ok('الخادم أرسل رابطاً يعود للتطبيق', link and 'redirect_to=' in link and '8199' in urllib.request.unquote(link), link)
    A.goto(link); A.wait_for_timeout(1500)
    t.ok('العودة من الرابط: شاشة «كلمة مرور جديدة»', vis(A, '#rs_1') and 'كلمة مرور جديدة' in au(A))
    t.ok('المفتاح مُسح من شريط العنوان فوراً', '#' not in A.url and 'access_token' not in A.url, A.url)
    t.ok('المفتاح لا يُحفظ على الجهاز', not A.evaluate("Object.keys(localStorage).some(k=>String(localStorage.getItem(k)).includes(RCV&&RCV.access||'@@'))"))
    A.fill('#rs_1', 'short'); A.fill('#rs_2', 'short'); A.click('#rs_b'); A.wait_for_timeout(300)
    t.ok('كلمة ضعيفة تُرفض', '8 أحرف' in A.inner_text('#aue'))
    A.fill('#rs_1', 'Newpass22'); A.fill('#rs_2', 'Newpass23'); A.click('#rs_b'); A.wait_for_timeout(300)
    t.ok('عدم التطابق يُرفض', 'غير متطابقتين' in A.inner_text('#aue'))
    A.fill('#rs_1', 'Newpass22'); A.fill('#rs_2', 'Newpass22'); A.click('#rs_b'); A.wait_for_timeout(1500)
    t.ok('تم التغيير: شاشة الدخول برسالة', vis(A, '#au_e') and 'تم تغيير كلمة المرور' in au(A), au(A)[:200])
    login(A, 'acc@x.com', 'Oldpass11'); t.ok('الكلمة القديمة لا تعمل', not A.evaluate('SY.on'))
    login(A, 'acc@x.com', 'Newpass22'); t.ok('الكلمة الجديدة تعمل', wait(A, 'SY.on===true'))
    A.evaluate('syOut(1)'); A.wait_for_timeout(1200)
    A.goto(link); A.wait_for_timeout(1500)
    t.ok('الرابط نفسه مرة ثانية: «منتهٍ أو غير صالح» + طلب رابط جديد', vis(A, '#rx_new') and 'منتهٍ' in au(A))
    A.click('#rx_new'); t.ok('«طلب رابط جديد» يفتح الاستعادة', vis(A, '#rc_e'))

    # ---------- 2) العودة من رابط تأكيد التسجيل ----------
    A.goto(URL + '#access_token=abc&expires_in=3600&refresh_token=r&token_type=bearer&type=signup'); A.wait_for_timeout(1300)
    t.ok('تأكيد التسجيل: «تم تأكيد بريدك» والمفتاح مُسح', 'تم تأكيد بريدك' in au(A) and '#' not in A.url, [au(A)[:120], A.url])

    # ---------- 3) تغيير الإيميل (المالك لنفسه) ----------
    login(A, 'acc@x.com', 'Newpass22'); wait(A, 'SY.on===true')
    A.evaluate('syMenu()'); A.wait_for_timeout(200)
    t.ok('قائمة الحساب: «تغيير الإيميل» للمالك', vis(A, '#mn_em'))
    A.click('#mn_em'); A.wait_for_timeout(200)
    A.fill('#em_1', 'new@x.com'); A.fill('#em_2', 'new@x.com'); A.fill('#em_p', 'Wrong999'); A.click('#em_b'); A.wait_for_timeout(1200)
    t.ok('كلمة المرور الحالية الخاطئة تُرفض', 'غير صحيحة' in A.inner_text('#aue'), A.inner_text('#aue'))
    A.fill('#em_1', 'new@x.com'); A.fill('#em_2', 'other@x.com'); A.fill('#em_p', 'Newpass22'); A.click('#em_b'); A.wait_for_timeout(300)
    t.ok('إيميلان غير متطابقين يُرفضان', 'غير متطابقين' in A.inner_text('#aue'))
    A.fill('#em_2', 'new@x.com'); A.click('#em_b'); A.wait_for_timeout(1500)
    t.ok('أُرسل رابطا التأكيد', vis(A, '#em_ok') and vis(A, '#em_pd'))
    t.ok('الإيميل لم يتغيّر قبل التأكيدين', sql("select email from auth.users where id='%s'" % UID('acc@x.com')) == 'acc@x.com')
    uid = UID('acc@x.com'); L = mock('/mock/last_emc?uid=' + uid)
    A.goto(L['old']); A.wait_for_timeout(1300)
    t.ok('الرابط الأول: «تم تأكيد أحد الرابطين»', 'تم تأكيد أحد الرابطين' in au(A), au(A)[:120])
    A.goto(L['new']); A.wait_for_timeout(1800)
    t.ok('الرابط الثاني: «تم تغيير الإيميل» بالإيميل الجديد', 'تم تغيير الإيميل' in au(A) and 'new@x.com' in au(A), au(A)[:160])
    t.eq('الإيميل تغيّر في الخادم', sql(f"select email from auth.users where id='{uid}'"), 'new@x.com')
    A.click('#au_emd button'); A.wait_for_timeout(1500)
    t.ok('يكمل بنفس الجلسة والإيميل الجديد ظاهر', A.evaluate('SY.on===true') and A.evaluate('SY.email') == 'new@x.com')
    A.evaluate('syOut(1)'); A.wait_for_timeout(1200); login(A, 'new@x.com', 'Newpass22')
    t.ok('الدخول بالإيميل الجديد', wait(A, 'SY.on===true'))
    # الموظف لا يغيّر إيميله من هنا (المالك فقط)
    A.evaluate("(()=>{SY.role='dallal';syMenu()})()"); A.wait_for_timeout(200)
    t.ok('لا «تغيير الإيميل» لغير المالك', not vis(A, '#mn_em'))
    A.evaluate("(()=>{SY.role='owner';$('m').style.display='none'})()")

    # ---------- 4) XSS والعرض ----------
    A.evaluate(f"localStorage.setItem('mk_em',{json.dumps(XSS)})"); A.evaluate('syOut(1)'); A.wait_for_timeout(1200)
    A.evaluate('auForgot()'); A.wait_for_timeout(200)
    t.ok('XSS في الإيميل المحفوظ لا يُنفَّذ (الدخول والاستعادة)', not A.evaluate('window.__x'))
    for w in (390, 360):
        A.set_viewport_size({'width': w, 'height': 800})
        for f in ('auForgot()', "(()=>{RCV={access:'x',exp:Date.now()+9e5};auReset()})()"):
            A.evaluate(f); A.wait_for_timeout(150); o = overflow(A)
            t.ok(f'{w} {f[:12]}: بلا تجاوز', o['page'] <= 0, o)
    t.ok('لا أخطاء JS', not errs, errs[:3])
    t.done()

run(main)
