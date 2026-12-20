# التجربة المجانية (من التاجر الحر v87/v88) على الخادم الوهمي (tests/sb_up.sh يطبّق v29 ثم v30):
# «جرّب بدون حساب» (الضيف) بحد 30 من كل نوع وعدّاد تراكمي، والتسجيل بلا كود (create_trial_org)، ونقل بيانات الضيف
# ببصمة الأرصدة، ورفض الخادم MKTRL (يبقى على الجهاز «يحتاج اشتراك»)، ولوحة المنصة، والثغرات، و390/360.
import os, subprocess
from lib import *

SB = os.environ.get('MK_SB', 'http://127.0.0.1:54400')
PSQL = ['psql', '-h', os.environ.get('PGHOST', '/tmp/pg'), '-p', os.environ.get('PGPORT', '54329'), '-U', os.environ.get('PGUSER', 'postgres'), '-d', 'mk_s', '-X', '-At']
def sql(q):
    r = subprocess.run(PSQL + ['-c', q], capture_output=True, text=True); return (r.stdout.strip() + r.stderr.strip())
XSS = '<img src=x onerror=window.__x=1>'

def vis(p, s): return p.evaluate("s=>{const e=document.querySelector(s);return !!e&&getComputedStyle(e).display!='none'&&e.getClientRects().length>0}", s)
def au(p): return p.inner_text('#au') if vis(p, '#au') else ''
def wait(p, js, ms=8000):
    try: p.wait_for_function(js, timeout=ms); return True
    except Exception: return False
def signup(p, em, pw='123456'):
    if 'إنشاء الحساب' not in p.inner_text('#au_b'): p.click('#au_up'); p.wait_for_timeout(150)
    p.fill('#au_e', em); p.fill('#au_p', pw); p.click('#au_b'); p.wait_for_timeout(1300)
def login(p, em, pw='123456'):
    p.fill('#au_e', em); p.fill('#au_p', pw); p.click('#au_b'); p.wait_for_timeout(1600)
def rpc(p, fn, b):
    return p.evaluate("async([f,b])=>{try{return {ok:1,j:await sbq('/rest/v1/rpc/'+f,{m:'POST',b})}}catch(e){return {ok:0,st:e.st,code:e.code,msg:e.msg}}}", [fn, b])
def synced(p): return wait(p, "SY.on&&!SY.busy&&syPend()==0", 10000)
def inv(p, off, item='صنف التجربة', q=2, b=5):
    """فاتورة استلام بسطر واحد من دالة الحفظ نفسها (مع المنع). يُرجع عدد أسطر الفواتير بعدها"""
    return p.evaluate("([o,i,q,b])=>{$('m').style.display='none';S.sd={d:iso(new Date()),t:iso(new Date()),tm:'',off:o,lines:[{item:i,off:o,q,b}]};saveStock2();return S.stock.length}", [off, item, q, b])
def vch(p, w, a=10, pi=None):
    """سند دفع مستقل (أو مرتبط بفاتورة pi) بنفس مسار المنع: trNeed ثم الإضافة"""
    return p.evaluate("([w,a,pi])=>{$('m').style.display='none';const g=pi!=null&&S.stock.some(b=>b.pi==pi&&!b.x);if((!g||trVOn('p'+pi).length>=TRVC)&&trNeed('vs',1))return -1;S.vch.push({id:uid(),k:'s',no:takeNo('s'),d:iso(new Date()),w,a,m:'cash',ref:'',note:'',by:'',ph:'',r:0,pi:pi==null?undefined:pi,x:0});save();return S.vch.length}", [w, a, pi])
def blk(p): return vis(p, '#tr_blk')
def close(p): p.evaluate("$('m').style.display='none'")

def main(br):
    t = T('trial'); errs = []

    # ---------- 1) شاشة الدخول: «جرّب بدون حساب» ----------
    G = page(br, errs=errs, sb=SB)
    t.ok('شاشة الدخول فيها «جرّب بدون حساب»', vis(G, '#au_g') and '30 فاتورة استلام' in au(G))
    G.click('#au_up'); G.wait_for_timeout(200)
    t.ok('شاشة الحساب الجديد بلا بطاقة التجربة (قبل البدء)', not vis(G, '#au_g'))
    G.click('#au_in'); G.wait_for_timeout(200)
    G.click('#au_g'); G.wait_for_timeout(700)
    t.ok('الضيف يدخل الرئيسية بلا حساب ولا اتصال', not vis(G, '#au') and G.evaluate('gstOn()&&!SY.on&&SS===null'))
    t.ok('شريط الضيف «تجربة على هذا الجهاز فقط» وزر إنشاء حساب', vis(G, '#gst_bar') and vis(G, '#gst_su'))
    t.ok('العدّاد: استلام 0/30 · دفع 0/30', 'استلام 0/30' in G.inner_text('#tr_cnt') and 'دفع 0/30' in G.inner_text('#tr_cnt'))
    t.ok('لا تنبيه نسخ أحمر قبل أي بيانات', not vis(G, '#gst_w'))

    # ---------- 2) حد فواتير الاستلام: 30، والإلغاء لا يُرجع الرصيد (تراكمي) ----------
    for i in range(30): inv(G, 'مورد ' + str(i % 3))
    G.evaluate("go('home',1)"); G.wait_for_timeout(200)
    t.eq('30 فاتورة محفوظة', G.evaluate('new Set(S.stock.map(b=>b.pi)).size'), 30)
    t.ok('العدّاد 30/30 بالأحمر، وتنبيه النفاد مع «سجّل حساباً» و«اشترك الآن»', 'استلام 30/30' in G.inner_text('#tr_cnt') and vis(G, '#tr_bn') and vis(G, '#gst_su3') and vis(G, '#tr_bwa'))
    t.ok('تنبيه النسخ الأحمر للضيف', vis(G, '#gst_w') and 'على هذا الجهاز فقط' in G.inner_text('#gst_w'))
    n = inv(G, 'مورد 9')
    t.ok('الفاتورة 31 ممنوعة قبل الحفظ برسالة', n == 30 * 1 and blk(G) and 'انتهت فواتير الاستلام المجانية' in G.inner_text('#tr_blk'), n)
    t.ok('رسالة المنع: «سجّل حساباً مجاناً» و«اشترك الآن» برابط واتساب', vis(G, '#gst_su2') and 'wa.me/966508436562' in (G.get_attribute('#tr_wa', 'href') or ''))
    close(G)
    t.ok('المسودة لم تُمسح بعد المنع', G.evaluate('S.sd.lines.length') == 1)
    G.evaluate("const pi=S.stock[0].pi;S.stock.filter(b=>b.pi==pi).forEach(b=>b.x=1);save()")
    t.ok('بعد إلغاء فاتورة: العدّاد يبقى 30 (تراكمي)', G.evaluate("gstUsed('buy')") == 30 and inv(G, 'مورد 9') == 30 and blk(G))
    close(G)
    t.ok('تعديل فاتورة موجودة مسموح بعد النفاد', G.evaluate("(()=>{const b=S.stock.find(x=>!x.x);b.q=7;save();return S.stock.find(x=>x.id==b.id).q})()") == 7)
    t.ok('الحفظ بأكثر من مورد يحسب كل مورد فاتورة (28 + 3 ممنوع، 28 + 2 مسموح)', G.evaluate("(()=>{S.stock.forEach(b=>b.x=1);localStorage.setItem(GSTC,JSON.stringify({buy:[...Array(28).keys()].map(i=>'z'+i)}));return trNeed('buy',3)&&(document.getElementById('m').style.display='none',!trNeed('buy',2))})()") is True)
    close(G)

    # ---------- 3) السندات: 4 مرتبطة بفاتورة معفاة، والخامس يُحسب، والمستقلة حتى 30 ----------
    G.evaluate("localStorage.removeItem(GSTC);S.stock=[];S.vch=[];save()")
    inv(G, 'مورد ر'); pi = G.evaluate('S.stock[0].pi')
    for i in range(4): vch(G, 'مورد ر', 5, pi)
    t.eq('4 سندات مرتبطة بالفاتورة لا تُحسب', G.evaluate("gstUsed('vs')"), 0)
    vch(G, 'مورد ر', 5, pi)
    t.eq('السند الخامس على نفس الفاتورة يُحسب', G.evaluate("gstUsed('vs')"), 1)
    for i in range(29): vch(G, 'مورد س', 1)
    t.eq('30 سنداً محسوباً', G.evaluate("gstUsed('vs')"), 30)
    t.ok('السند 31 ممنوع (مستقل)', vch(G, 'مورد س', 1) == -1 and blk(G) and 'انتهت سندات الدفع المجانية' in G.inner_text('#tr_blk')); close(G)
    t.ok('ولا مرتبط تجاوز 4 على نفس الفاتورة', vch(G, 'مورد ر', 1, pi) == -1); close(G)
    t.ok('الطلبات والأرصدة الافتتاحية لا تُحسب', G.evaluate("(()=>{S.ord.push({id:uid(),d:rToday(),off:'مورد ر',st:'n',L:[{item:'خيار',q:4}],note:'',bt:Date.now(),x:0});S.ob.push({id:uid(),t:'off',n:'مورد ب',a:9,d:'2026-01-01',note:'',by:'',bt:Date.now(),x:0});save();return gstUsed('buy')+gstUsed('vs')})()") == 31)
    t.ok('المنع من الواجهة: زر «إصدار السند» (vIssue) ممنوع', G.evaluate("(()=>{vp='مورد س';const n=S.vch.length;try{vIssue(1)}catch(e){}return S.vch.length==n})()") and blk(G)); close(G)

    # ---------- 4) إعادة الفتح: يبقى ضيفاً والعدّاد محفوظ ----------
    G.reload(); G.wait_for_function('typeof S=="object"'); G.wait_for_timeout(1200)
    t.ok('بعد إعادة الفتح: يبقى في التجربة (بلا شاشة دخول)', not vis(G, '#au') and G.evaluate('gstOn()') and G.evaluate("gstUsed('vs')") == 30)
    for w in (390, 360):
        G.set_viewport_size({'width': w, 'height': 800}); G.evaluate("go('home',1)"); G.wait_for_timeout(300); o = overflow(G)
        t.ok(f'{w} رئيسية الضيف بلا تجاوز', o['page'] <= 0, o)
        if w == 360: G.screenshot(path=f'{SHOTS}/trial_guest.png', full_page=True)
        inv(G, 'x'); o = overflow(G); t.ok(f'{w} رسالة المنع بلا تجاوز', o['page'] <= 0, o); close(G)
    G.set_viewport_size({'width': 390, 'height': 800})
    G.context.close()

    # ---------- 5) الضيف ← حساب ← منشأة بلا كود ← نقل بياناته ببصمة الأرصدة ----------
    P = page(br, errs=errs, sb=SB)
    P.click('#au_g'); P.wait_for_timeout(500)
    for i in range(3): inv(P, ['مورد تجربة أ', 'مورد تجربة ب', XSS][i], 'صنف' + str(i), 3, 10 + i)
    vch(P, 'مورد تجربة أ', 7); vch(P, XSS, 4)
    P.evaluate("S.ob.push({id:uid(),t:'off',n:'مورد تجربة ب',a:100,d:'2026-01-01',note:'',by:'',bt:Date.now(),x:0});S.ord.push({id:uid(),d:rToday(),off:'مورد تجربة أ',st:'n',L:[{item:'خيار',q:4}],note:'',bt:Date.now(),x:0});save()")
    fp0 = P.evaluate('syFp()')
    t.ok('الضيف: لا شيء يُرسل للخادم', P.evaluate('SY.on') is False and sql("select count(*) from stock where rec->>'off' in ('مورد تجربة أ','مورد تجربة ب')") == '0')
    P.click('#gst_su'); P.wait_for_timeout(300)
    t.ok('«إنشاء حساب» يفتح التسجيل مع «رجوع للتجربة»', vis(P, '#au_gb') and 'تُنقل إلى منشأتك' in au(P))
    P.click('#au_gb'); P.wait_for_timeout(400)
    t.ok('«رجوع للتجربة» يعيد البيانات كما هي', not vis(P, '#au') and P.evaluate('S.stock.length') == 3)
    P.click('#gst_su'); P.wait_for_timeout(300)
    signup(P, 'tr_g@x.com')
    t.ok('بعد التسجيل: «غير مرتبط بمنشأة» والكود اختياري', 'غير مرتبط بمنشأة' in au(P) and 'اختياري' in au(P) and vis(P, '#og_tr'))
    P.fill('#og_n', 'منشأة ' + XSS); P.fill('#og_w', 'سالم')
    P.click('#og_b')
    t.ok('رفع بيانات الضيف تلقائياً ثم جدول المطابقة', wait(P, "!!document.getElementById('up_done')", 15000), au(P)[:200])
    t.ok('الأرصدة متطابقة قبل وبعد ✓', 'متطابقة' in au(P) and '✗' not in au(P), au(P)[:300])
    ORG = P.evaluate('SY.org')
    t.eq('الفواتير في الخادم', sql(f"select count(*) from stock where org_id='{ORG}'"), 3)
    t.eq('السندات في الخادم', sql(f"select count(*) from vouchers where org_id='{ORG}'"), 2)
    t.eq('الرصيد الافتتاحي والطلب في الخادم', sql(f"select (select count(*) from opening_bals where org_id='{ORG}')+(select count(*) from orders where org_id='{ORG}')"), 2)
    t.ok('المنشأة تجريبية من الخادم (بلا كود)', sql(f"select kind from org_subs where org_id='{ORG}'") == 'trial' and sql(f"select \"on\" from org_trial where org_id='{ORG}'") == 't')
    t.ok('عدّاد الخادم: استلام 3 ودفع 2', sql(f"select string_agg(k||n,',' order by k) from trial_cnt where org_id='{ORG}'") == 'buy3,vs2')
    t.ok('علم الضيف مُسح ونسخة التجربة محفوظة على الجهاز', P.evaluate("localStorage.getItem(GSTK)===null&&localStorage.getItem(GSTB)!==null"))
    P.click('#up_go'); P.wait_for_timeout(1200)
    t.ok('بعد «متابعة»: مالك متصل والبصمة نفسها', P.evaluate("SY.on&&SY.role=='owner'") and P.evaluate('syFp()') == fp0)
    t.ok('العدّاد من الخادم: استلام 3/30 · دفع 2/30', wait(P, "(document.getElementById('tr_cnt')||{}).innerText?.includes('استلام 3/30')", 5000) and 'دفع 2/30' in P.inner_text('#tr_cnt'))
    t.ok('بلا شريط الضيف بعد الحساب', not vis(P, '#gst_bar'))
    t.ok('أرقام الفواتير من الخادم متتالية', sorted(int(x) for x in sql(f"select distinct rec->>'pi' from stock where org_id='{ORG}'").split()) == [1, 2, 3])
    P.evaluate("go('ssub')"); P.wait_for_timeout(800)
    t.ok('شاشة الاشتراك: «تجربة مفتوحة (30 من كل نوع)» بلا تاريخ انتهاء', vis(P, '#sb_open') and '30 من كل نوع' in P.inner_text('#sb_open') and 'ينتهي في' not in P.inner_text('#app'))
    t.ok('XSS: لا تنفيذ في النقل والاشتراك', P.evaluate('window.__x') is None)

    # ---------- 6) رفض الخادم MKTRL: يبقى على الجهاز «يحتاج اشتراك» ولا يُرجَع ----------
    sql(f"update trial_cnt set n=30 where org_id='{ORG}' and k='buy'")  # الخادم وصل الحد والجهاز لا يعرف بعد
    n0 = P.evaluate('S.stock.length'); inv(P, 'مورد ج'); P.wait_for_timeout(2500)
    t.ok('الجهاز حفظ الفاتورة (العدّاد القديم سمح)', P.evaluate('S.stock.length') == n0 + 1)
    t.ok('الخادم رفضها، ولم تُحذف من الجهاز', sql(f"select count(*) from stock where org_id='{ORG}'") == '3' and P.evaluate("S.stock.some(b=>b.off=='مورد ج'&&!b.x)"))
    t.ok('مُعلَّمة «يحتاج اشتراك» ولا تُعدّ في «لم يُرفع»', P.evaluate('trxN()') == 1 and P.evaluate('syPend()') == 0, [P.evaluate('trxN()'), P.evaluate('syPend()')])
    P.evaluate("go('home',1)"); P.wait_for_timeout(300)
    t.ok('الرئيسية: «يحتاج اشتراك» واسم المورد، والعدّاد 30/30', vis(P, '#tr_q') and 'مورد ج' in P.inner_text('#tr_q') and 'استلام 30/30' in P.inner_text('#tr_cnt'))
    t.ok('بعدها: إنشاء فاتورة جديدة ممنوع على الجهاز', inv(P, 'مورد د') == n0 + 1 and blk(P) and vis(P, '#tr_wa')); close(P)
    r = rpc(P, 'my_trial', {'o': ORG})
    t.ok('my_trial للمالك', r['ok'] and r['j']['on'] is True and r['j']['buy'] == 30, r)
    # الاشتراك بكود: يُلغى وضع التجربة ويُرفع المعلَّق تلقائياً
    sql("insert into sub_codes(hash,hint,kind) values (code_hash('HM-TTTT-4444-9999'),'9999','m3')")
    P.evaluate("go('ssub')"); P.wait_for_timeout(700); P.fill('#sb_c', 'HM-TTTT-4444-9999'); P.click('#sb_b'); P.wait_for_timeout(2500)
    t.ok('بعد الاشتراك: وضع التجربة انتهى', P.evaluate('trOn()') is False and P.evaluate("SY.sub.kind") == 'm3')
    t.ok('المعلَّق رُفع تلقائياً للخادم', synced(P) and sql(f"select count(*) from stock where org_id='{ORG}'") == '4' and P.evaluate('trxN()') == 0)
    P.evaluate("go('home',1)"); P.wait_for_timeout(300)
    t.ok('بلا عدّاد ولا «يحتاج اشتراك» بعد الاشتراك', not vis(P, '#tr_cnt') and not vis(P, '#tr_q'))
    t.ok('إنشاء فاتورة جديدة مسموح', inv(P, 'مورد هـ') == n0 + 2 and not blk(P))

    # ---------- 7) لوحة المنصة: سطر التجربة وزر التفعيل/الإلغاء ----------
    Q = page(br, errs=errs, sb=SB); signup(Q, 'tr_q@x.com')
    Q.fill('#og_n', 'منشأة التجربة 2'); Q.fill('#og_w', 'خالد'); Q.click('#og_b'); Q.wait_for_timeout(2500)
    t.ok('منشأة جديدة بلا كود ولا بيانات ضيف: تدخل مباشرة كتجربة', Q.evaluate("SY.on&&SY.role=='owner'&&trOn()") and not vis(Q, '#up_done'))
    t.ok('لا نافذة «لم تُنقل» بلا بيانات ضيف', not vis(Q, '#gst_left'))
    ORG2 = Q.evaluate('SY.org')
    inv(Q, 'مورد ق'); synced(Q)
    sql("select set_config('request.jwt.claim.sub','',false); select platform_grant('tr_q@x.com')")
    Q.evaluate('syPltChk().then(()=>{syRole()})'); Q.wait_for_timeout(800); Q.evaluate("go('plt')"); Q.wait_for_timeout(1200)
    t.ok('اللوحة: «🧪 تجربة: استلام 1/30 · دفع 0/30»', 'تجربة: استلام 1/30 · دفع 0/30' in Q.inner_text('#app'), Q.inner_text('#app')[:400])
    t.ok('نوع الكود «تجريبي» بالوصف الجديد', 'بلا مدة' in Q.evaluate("[...$('pl_k').options].find(o=>o.value=='trial').text"))
    i2 = Q.evaluate(f"PLT.orgs.findIndex(o=>o.org_id=='{ORG2}')")
    Q.evaluate(f'pltOrg({i2})'); Q.wait_for_timeout(300)
    t.ok('«إلغاء وضع التجربة» في تفاصيل المنشأة', vis(Q, '#po_tr') and 'إلغاء وضع التجربة' in Q.inner_text('#po_tr'))
    Q.click('#po_tr'); Q.wait_for_timeout(300); Q.click('#ok'); Q.wait_for_timeout(1800)
    t.ok('بعد الإلغاء: الخادم بلا تجربة، والجهاز بلا عدّاد', sql(f"select \"on\" from org_trial where org_id='{ORG2}'") == 'f' and Q.evaluate('trOn()') is False)
    t.ok('سجل الاشتراك trial_off', sql(f"select count(*) from sub_log where org_id='{ORG2}' and action='trial_off'") == '1')
    Q.evaluate(f'pltOrg({i2})'); Q.wait_for_timeout(300)
    t.ok('ثم «تفعيل وضع التجربة»', 'تفعيل وضع التجربة' in Q.inner_text('#po_tr'))
    close(Q)
    r = rpc(P, 'plt_trial_set', {'o': ORG, 'enable': False})
    t.ok('ثغرة: غير مدير المنصة يلغي التجربة ← مرفوض', not r['ok'], r)
    r = rpc(P, 'plt_trial_list', {})
    t.ok('ثغرة: غير المدير يقرأ قائمة التجربة ← مرفوض', not r['ok'], r)
    r = rpc(P, 'my_trial', {'o': ORG2})
    t.ok('ثغرة: my_trial لمنشأة أخرى ← مرفوض', not r['ok'] or r['j'] in (None, {}), r)
    r = rpc(P, 'create_trial_org', {'nm': 'ثانية', 'who': 'x'})
    t.ok('ثغرة: تجربة ثانية لنفس الحساب ← مرفوض (MKTR1)', not r['ok'] and r.get('code') == 'MKTR1', r)
    for w in (390, 360):
        Q.set_viewport_size({'width': w, 'height': 800}); Q.evaluate("go('plt')"); Q.wait_for_timeout(900); o = overflow(Q)
        t.ok(f'{w} لوحة المنصة بسطر التجربة بلا تجاوز', o['page'] <= 0, o)
        Q.evaluate(f'pltOrg({i2})'); Q.wait_for_timeout(300); o = overflow(Q); t.ok(f'{w} تفاصيل المنشأة بلا تجاوز', o['page'] <= 0, o); close(Q)
    Q.set_viewport_size({'width': 390, 'height': 800})

    # ---------- 8) ضيف يدخل حساباً منشأته فيها بيانات: لا دمج، ونسخة على الجهاز ----------
    L = page(br, errs=errs, sb=SB)
    L.click('#au_g'); L.wait_for_timeout(400); inv(L, 'مورد الضيف'); inv(L, 'مورد الضيف 2')
    L.click('#gst_su'); L.wait_for_timeout(200); L.click('#au_in'); L.wait_for_timeout(200)
    login(L, 'tr_q@x.com'); L.wait_for_timeout(1500)
    t.ok('لا دمج: بيانات المنشأة من الخادم فقط', L.evaluate("SY.on") and not L.evaluate("S.stock.some(b=>b.off.startsWith('مورد الضيف'))") and L.evaluate("S.stock.some(b=>b.off=='مورد ق')"))
    t.ok('نافذة «بيانات التجربة لم تُنقل» مع زر التنزيل', wait(L, "!!document.getElementById('gst_left')", 3000) and vis(L, '#gst_dl'))
    t.ok('نسخة التجربة محفوظة (mk_guest_bk) وعلم الضيف مُسح', L.evaluate("(()=>{const x=JSON.parse(localStorage.getItem(GSTB));return x.s.stock.length==2&&localStorage.getItem(GSTK)===null})()"))
    t.eq('الخادم لم يستقبل بيانات الضيف', sql(f"select count(*) from stock where org_id='{ORG2}' and rec->>'off' like 'مورد الضيف%'"), 0)
    L.context.close()

    # ---------- 9) خادم بلا v30: التجربة بلا كود «غير متاحة الآن» ----------
    N = page(br, errs=errs, sb=SB)
    N.route('**/rest/v1/rpc/create_trial_org', lambda r: r.fulfill(status=404, content_type='application/json', body='{"code":"PGRST202","message":"Could not find the function"}'))
    signup(N, 'tr_n@x.com'); N.fill('#og_n', 'منشأة ن'); N.fill('#og_w', 'ن'); N.click('#og_b'); N.wait_for_timeout(1200)
    t.ok('خادم بلا v30: «غير متاحة الآن. اكتب كود الاشتراك»', 'غير متاحة الآن' in N.inner_text('#aue') and vis(N, '#og_b'))
    N.context.close()

    # ---------- 10) منشأة قديمة بكود: بلا حدود ولا عدّاد ----------
    sql("insert into sub_codes(hash,hint,kind) values (code_hash('HM-UUUU-5555-2222'),'2222','y1')")
    C = page(br, errs=errs, sb=SB); signup(C, 'tr_c@x.com')
    C.fill('#og_n', 'منشأة بكود'); C.fill('#og_w', 'ع'); C.fill('#og_c', 'HM-UUUU-5555-2222'); C.click('#og_b'); C.wait_for_timeout(2500)
    t.ok('بكود سنة: ليست تجربة، بلا عدّاد', C.evaluate("SY.on&&!trOn()") and not vis(C, '#tr_cnt'))
    C.context.close()

    t.ok('XSS: لا تنفيذ في أي شاشة', P.evaluate('window.__x') is None and Q.evaluate('window.__x') is None)
    t.ok('لا أخطاء JS', not errs, errs[:3])
    t.done()

run(main)
