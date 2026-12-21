# الحساب والمزامنة مع خادم وهمي (tests/sb_up.sh): المالك، الموظف، المحاسب، الترقيم الموحّد والأرقام المؤقتة،
# الاشتراك، المستخدمون عبر دالة الخادم mk-admin، والثغرات (الصلاحيات من الكونسول + XSS) وعزل التطبيق عن التاجر الحر.
import os, re, subprocess
from lib import *

SB = os.environ.get('MK_SB', 'http://127.0.0.1:54400')
PSQL = ['psql', '-h', os.environ.get('PGHOST', '/tmp/pg'), '-p', os.environ.get('PGPORT', '54329'), '-U', os.environ.get('PGUSER', 'postgres'), '-d', 'mk_s', '-X', '-At']
def sql(q):
    r = subprocess.run(PSQL + ['-c', q], capture_output=True, text=True); return (r.stdout.strip() + r.stderr.strip())
UID = lambda em: sql(f"select id from auth.users where email='{em}'")
CODE = 'HM-AAAA-2222-7777'
XSS = '<img src=x onerror=window.__x=1>'

def vis(p, s): return p.evaluate("s=>{const e=document.querySelector(s);return !!e&&getComputedStyle(e).display!='none'}", s)
def au(p): return p.inner_text('#au') if vis(p, '#au') else ''
def wait(p, js, ms=8000):
    try: p.wait_for_function(js, timeout=ms); return True
    except Exception: return False
def signup(p, em, pw='123456'):
    p.click('#au_up'); p.fill('#au_e', em); p.fill('#au_p', pw); p.click('#au_b'); p.wait_for_timeout(1200)
def login(p, em, pw):
    p.fill('#au_e', em); p.fill('#au_p', pw); p.click('#au_b'); p.wait_for_timeout(1500)
def newpw(p, a):
    p.fill('#pw_1', a); p.fill('#pw_2', a); p.click('#pw_b'); p.wait_for_timeout(1800)
def rpc(p, fn, b):
    return p.evaluate("async([f,b])=>{try{return {ok:1,j:await sbq('/rest/v1/rpc/'+f,{m:'POST',b})}}catch(e){return {ok:0,st:e.st,code:e.code,msg:e.msg}}}", [fn, b])
def rest(p, path, m='GET', b=None, h=None):
    return p.evaluate("async([u,m,b,h])=>{try{return {ok:1,j:await sbq(u,{m,b:b===null?undefined:b,h:h||{}})}}catch(e){return {ok:0,st:e.st,code:e.code,msg:e.msg}}}", [path, m, b, h])
def synced(p): return wait(p, "SY.on&&!SY.busy&&syPend()==0", 10000)
def add_user(p, em, nm, role, pw):
    p.fill('#us_e', em); p.fill('#us_n', nm); p.select_option('#us_r', role); p.fill('#us_p', pw); p.click('#us_b'); p.wait_for_timeout(1800)
    return p.inner_text('#us_ok') if vis(p, '#us_ok') else 'ERR:' + p.inner_text('#us_x')
def inv_line(p, off, item, q, b):
    """فاتورة استلام بسطر واحد من دوال الواجهة نفسها"""
    p.evaluate("([o,i,q,b])=>{S.sd={d:iso(new Date()),t:iso(new Date()),tm:'',off:o,lines:[{item:i,off:o,q,b}]};saveStock2()}", [off, item, q, b])

def main(br):
    t = T('sync'); errs = []
    sql("insert into sub_codes(hash,hint,kind) values (code_hash('%s'),'7777','y1')" % CODE)

    # ---------- 0) عزل عن التاجر الحر: مفاتيح التاجر على نفس النطاق لا تُقرأ ولا تُمس ----------
    ctx0 = br.new_context(viewport={'width': 390, 'height': 800}, service_workers='block')
    ctx0.add_init_script(f"window.__SBURL='{SB}';window.__SBKEY='sb_publishable_test';if(!sessionStorage.k){{sessionStorage.k=1;localStorage.setItem('tj_sess',JSON.stringify({{access:'x',refresh:'r.x',exp:Date.now()+9e6,uid:'u',email:'t@t'}}));localStorage.setItem('hisbat_v1','{{\"items\":[],\"stock\":[1]}}')}}")
    p0 = ctx0.new_page(); p0.goto(URL); p0.wait_for_timeout(900)
    t.ok('جلسة التاجر الحر (tj_sess) لا تفتح حسبة الموردين: شاشة الدخول', vis(p0, '#au_e') and p0.evaluate('SS') is None)
    t.ok('مفاتيح التاجر الحر لم تُمس', p0.evaluate("localStorage.getItem('tj_sess')!==null&&localStorage.getItem('hisbat_v1')!==null"))
    ctx0.close()

    # ---------- 0ب) النسخة الحقيقية (بلا إعدادات اختبار): شاشة الدخول، ولا أي اتصال بالخادم قبل الدخول ----------
    ctxR = br.new_context(viewport={'width': 390, 'height': 800}, service_workers='block'); hits = []
    ctxR.route('**/*.supabase.co/**', lambda r: (hits.append(r.request.url), r.abort()))
    pR = ctxR.new_page(); pR.goto(URL); pR.wait_for_timeout(900)
    t.ok('النسخة المنشورة: الحساب إجباري (شاشة الدخول)', vis(pR, '#au_e') and pR.evaluate("SBC.url").startswith('https://xytwgqtpqlsymjvlmpyc.'))
    t.ok('لا اتصال بالخادم الحقيقي قبل تسجيل الدخول', not hits, hits[:2])
    ctxR.close()

    # ---------- 1) المالك: حساب جديد ← بلا منشأة ← إنشاء منشأة بكود HM- ----------
    O = page(br, errs=errs, sb=SB)
    t.ok('مع رابط Supabase: الحساب إجباري (شاشة الدخول)', vis(O, '#au_e') and 'حسبة الموردين' in au(O))
    signup(O, 'o@x.com')
    t.ok('حساب بلا منشأة: «غير مرتبط بمنشأة» وحقل الكود', 'غير مرتبط بمنشأة' in au(O) and vis(O, '#og_c'))
    O.fill('#og_n', 'منشأة النور'); O.fill('#og_w', 'غيث'); O.fill('#og_c', 'HM-0000-0000-0000'); O.click('#og_b'); O.wait_for_timeout(1500)
    t.ok('كود خاطئ يُرفض', vis(O, '#og_b') and O.inner_text('#aue').strip() != '', O.inner_text('#aue'))
    O.fill('#og_c', CODE.lower()); O.click('#og_b'); O.wait_for_timeout(2500)
    t.ok('المالك دخل بعد إنشاء المنشأة', not vis(O, '#au') and O.evaluate('SY.on&&SY.role') == 'owner')
    ORG = O.evaluate('SY.org')
    t.ok('الاشتراك سنة من الكود', O.evaluate('SY.sub&&SY.sub.kind') == 'y1' and not O.evaluate('SY.exp'))
    t.ok('زر الحساب في الرأس، وشريط الدور في الرئيسية', vis(O, '#hacc') and 'المالك' in O.inner_text('#app'))

    # ---------- 2) المالك يدخل فاتورة وسنداً ورصيداً وطلباً ← تصل للخادم ----------
    inv_line(O, 'مورد أ', 'طماط', 10, 5)
    O.evaluate("S.vch.push({id:uid(),k:'s',no:takeNo('s'),d:iso(new Date()),w:'مورد أ',a:20,m:'cash',ref:'',note:'',by:'',ph:'',r:30,x:0});save()")
    O.evaluate("S.ob.push({id:uid(),t:'off',n:'مورد ب',a:100,d:'2026-01-01',note:'',by:'',bt:Date.now(),x:0});save()")
    O.evaluate("S.ord.push({id:uid(),d:rToday(),off:'مورد أ',st:'n',L:[{item:'خيار',q:4}],note:'',bt:Date.now(),x:0});save()")
    t.ok('كل عمليات المالك رُفعت', synced(O))
    t.eq('فاتورة المالك في الخادم', sql(f"select count(*) from stock where org_id='{ORG}'"), 1)
    t.eq('السند في الخادم', sql(f"select count(*) from vouchers where org_id='{ORG}'"), 1)
    t.eq('الرصيد الافتتاحي في الخادم', sql(f"select count(*) from opening_bals where org_id='{ORG}'"), 1)
    t.eq('الطلب في الخادم', sql(f"select count(*) from orders where org_id='{ORG}'"), 1)
    t.ok('رقم الفاتورة من الخادم (م-1) ورقم السند (ص-001)', sql(f"select rec->>'pi' from stock where org_id='{ORG}'") == '1' and sql(f"select rec->>'no' from vouchers where org_id='{ORG}'") == '1')
    t.ok('الموردون والأصناف في الخادم (parties)', sql(f"select count(*) from parties where org_id='{ORG}' and kind='off' and name='مورد أ'") == '1' and int(sql(f"select count(*) from parties where org_id='{ORG}' and kind='item'")) > 5)
    O.evaluate("S.me.name='مؤسسة '+'النور';save()"); synced(O); O.wait_for_timeout(900)
    t.ok('بيانات المنشأة في org_settings', 'مؤسسة النور' in sql(f"select data->'me'->>'name' from org_settings where org_id='{ORG}'"))
    t.ok('المسح الكامل والاستعادة ممنوعان مع الحساب', O.evaluate("(()=>{wipe();return $('m').style.display!='flex'&&S.stock.length==1})()"))

    # ---------- 3) إضافة موظف ومحاسب عبر دالة الخادم mk-admin ----------
    O.evaluate("go('cfg')"); O.wait_for_timeout(500)
    rows = O.evaluate("[...document.querySelectorAll('.hrow')].map(b=>b.dataset.k)")
    t.ok('بطاقات الإعدادات للمالك: المستخدمون والاشتراك والموردين والأصناف', all(k in rows for k in ['sus', 'ssub', 'sct', 'set', 'sme', 'sbk']) and 'plt' not in rows, rows)
    O.evaluate("go('sus')"); O.wait_for_timeout(1200)
    t.ok('شاشة المستخدمين: المالك المؤسس', 'المؤسس' in O.inner_text('#us_l'))
    m = add_user(O, 'd@x.com', 'نادر', 'dallal', 'abc')
    t.ok('كلمة مؤقتة ضعيفة تُرفض قبل الإرسال', '8 أحرف' in m and UID('d@x.com') == '', m)
    mD = add_user(O, 'd@x.com', 'نادر', 'dallal', 'Temp1234x')
    t.ok('إضافة الموظف: «تم إرسال الدعوة»', 'تم إرسال الدعوة' in mD, mD)
    mC = add_user(O, 'c@x.com', 'سامي', 'accountant', 'Temp5678y')
    t.ok('إضافة المحاسب', 'تم إرسال الدعوة' in mC, mC)
    O.wait_for_timeout(600); t.ok('«بانتظار القبول» فيها الاثنان', 'نادر' in O.inner_text('#us_i') and 'سامي' in O.inner_text('#us_i'))
    t.eq('حد الأعضاء 20', sql('select org_member_cap()'), 20)

    # ---------- 4) الموظف: كلمة مؤقتة ← تغييرها ← قبول الدعوة ----------
    D = page(br, errs=errs, sb=SB); login(D, 'd@x.com', 'Temp1234x')
    t.ok('أول دخول بكلمة مؤقتة: تغيير كلمة المرور إجباري', vis(D, '#pw_1'))
    newpw(D, 'Newpass99')
    t.ok('بعد التغيير: الدعوة «منشأة النور تدعوك كموظف»', 'منشأة النور' in au(D) and 'موظف' in au(D), au(D)[:150])
    D.click('#inv_ok0'); D.wait_for_timeout(2500)
    t.ok('الموظف دخل', not vis(D, '#au') and D.evaluate('SY.role') == 'dallal')
    s = S(D)
    t.ok('الموظف لا يستلم السندات ولا الأرصدة الافتتاحية من الخادم', not s['vch'] and not s['ob'], [len(s['vch']), len(s['ob'])])
    t.ok('الموظف يستلم فواتير الاستلام والطلبات', len(s['stock']) == 1 and len(s['ord']) == 1)
    home = D.inner_text('#app')
    t.ok('الموظف لا يرى الأرصدة في الرئيسية', 'المتبقي' not in home and 'دفعتَ' not in home, home[:200])
    tiles = D.evaluate("[...document.querySelectorAll('.hg .tl')].map(b=>b.innerText.trim())")
    t.ok('أيقونات الموظف: الطلبات وفواتير الاستلام فقط (الإعدادات من زر الترس)', tiles == ['الطلبات', 'فواتير الاستلام'] and vis(D, '#h_set'), tiles)
    for k in ['vs', 'off', 'ob', 'log', 'fnd', 'sus', 'sct', 'sbk', 'aud']:
        D.evaluate(f"go('{k}')"); t.ok(f'الموظف لا يفتح {k}', D.evaluate('tab') == 'home')
    t.ok('لا زر بحث للموظف', D.locator('#hd [aria-label="بحث"]').count() == 0)
    r = rest(D, f'/rest/v1/vouchers?select=rec&org_id=eq.{ORG}')
    t.ok('ثغرة: الموظف يقرأ السندات من الكونسول ← قائمة فارغة', r['ok'] and r['j'] == [], r)
    r = rest(D, f'/rest/v1/opening_bals?select=rec&org_id=eq.{ORG}')
    t.ok('ثغرة: الموظف يقرأ الأرصدة من الكونسول ← قائمة فارغة', r['ok'] and r['j'] == [], r)
    r = rest(D, '/rest/v1/vouchers', 'POST', [{'org_id': ORG, 'app_id': 'hack1', 'rec': {'id': 'hack1', 'k': 's', 'w': 'مورد أ', 'a': 999}}], {'Prefer': 'return=minimal'})
    t.ok('ثغرة: الموظف يكتب سنداً من الكونسول ← مرفوض', not r['ok'] and sql("select count(*) from vouchers where app_id='hack1'") == '0', r)
    r = rpc(D, 'reserve_nos', {'o': ORG, 'k': 's', 'n': 10, 'fl': 0})
    t.ok('ثغرة: الموظف يحجز أرقام سندات ← مرفوض', not r['ok'], r)

    # الموظف يدخل فاتورته ← رقم مختلف عن فاتورة المالك، ومسجّلة باسمه
    D.evaluate("go('sti')"); inv_line(D, 'مورد أ', 'بصل', 3, 2)
    t.ok('فاتورة الموظف رُفعت', synced(D))
    pis = sql(f"select string_agg(rec->>'pi',',' order by created_at) from stock where org_id='{ORG}'")
    t.ok('فاتورة الموظف برقم موحّد جديد (لا تكرار)', len(set(pis.split(','))) == 2, pis)
    t.ok('فاتورة الموظف مسجّلة باسمه في الخادم', sql(f"select created_by from stock where rec->>'item'='بصل'") == UID('d@x.com'))
    # «بواسطة»: اسم من أدخل الفاتورة تحتها وفي القائمة
    t.ok('السطر يحفظ اسم من أدخله (by)', sql("select rec->>'by' from stock where rec->>'item'='بصل'") == 'نادر')
    t.ok('PDF الفاتورة: «بواسطة: نادر» في أسفلها', D.evaluate("(()=>{const d=stDoc(S.stock.find(b=>b.item=='بصل').pi);return d.html.includes('بواسطة: نادر')&&d.cap.includes('بواسطة: نادر')})()"))
    D.evaluate("STV='p';render()"); t.ok('قائمة الفواتير: «بواسطة نادر»', 'بواسطة نادر' in D.inner_text('#app'))
    O.evaluate('syPull()'); O.wait_for_timeout(2500); O.evaluate("go('sti');STV='p';render()")
    t.ok('المالك يرى «بواسطة نادر» تحت فاتورة الموظف', 'بواسطة نادر' in O.inner_text('#app'))
    t.ok('فاتورة المالك «بواسطة غيث»', O.evaluate("(()=>{const d=stDoc(S.stock.find(b=>b.item=='طماط').pi);return d.html.includes('بواسطة: غيث')})()"))
    O.evaluate("go('home')")
    t.ok('فاتورة الموظف (PDF) بلا «رصيد سابق» ولا «المتبقي»', D.evaluate("(()=>{const p=S.stock.find(b=>b.item=='بصل').pi,d=stDoc(p);return !/رصيد سابق|المتبقي/.test(d.html+d.cap)})()"))
    t.ok('لا زر «دفعت الآن» للموظف بعد الحفظ', 'دفعت الآن' not in D.inner_text('#app'))
    own = D.evaluate("S.stock.find(b=>b.item=='بصل').pi"); opi = D.evaluate("S.stock.find(b=>b.item=='طماط').pi")
    t.ok('الموظف يعدّل فاتورته في نفس اليوم', D.evaluate(f'ivCan({own})'))
    t.ok('الموظف لا يعدّل فاتورة المالك (الواجهة)', not D.evaluate(f'ivCan({opi})'))
    D.evaluate(f"ivEdit({opi})"); t.ok('فتح تعديل فاتورة المالك يُمنع', not vis(D, '#ive_d'))
    # تجاوز الواجهة: تعديل سطر المالك مباشرة في S ← الخادم يرفض ← يرجع كما كان
    D.evaluate("(()=>{const b=S.stock.find(b=>b.item=='طماط');b.q=999;save()})()"); D.wait_for_timeout(3500)
    t.ok('ثغرة: تعديل فاتورة المالك من الكونسول ← الخادم يرفض والسطر يرجع', sql("select rec->>'q' from stock where rec->>'item'='طماط'") == '10' and D.evaluate("S.stock.find(b=>b.item=='طماط').q") == 10)
    # فاتورة الموظف من يوم سابق: لا يعدّلها
    # row_prep يحفظ created_at عند التعديل، فنعطّل المشغّلات لمحاكاة فاتورة قديمة
    sql("set session_replication_role=replica; update stock set created_at=now()-interval '2 days' where rec->>'item'='بصل'")
    D.evaluate("(()=>{const b=S.stock.find(b=>b.item=='بصل');b.bt=Date.now()-2*864e5;SY.quiet=1;save();SY.quiet=0;SY.base.stock[String(b.id)]=ch(b)})()")
    t.ok('الموظف لا يعدّل فاتورته من يوم سابق (الواجهة)', not D.evaluate(f'ivCan({own})'))
    r = rest(D, f"/rest/v1/stock?org_id=eq.{ORG}&app_id=eq.{D.evaluate('String(S.stock.find(b=>b.item==\"بصل\").id)')}", 'PATCH', {'rec': D.evaluate("Object.assign({},S.stock.find(b=>b.item=='بصل'),{q:50})")}, {'Prefer': 'return=minimal'})
    t.ok('ثغرة: تعديل فاتورة يوم سابق من الكونسول ← لا يتغير شيء', sql("select rec->>'q' from stock where rec->>'item'='بصل'") == '3', r)
    sql("set session_replication_role=replica; update stock set created_at=now() where rec->>'item'='بصل'")

    # ---------- 5) المالك يستلم فاتورة الموظف (تحديث دوري) ----------
    O.evaluate('syPull()'); O.wait_for_timeout(2500)
    t.ok('المالك استلم فاتورة الموظف', O.evaluate("S.stock.some(b=>b.item=='بصل')"))
    O.evaluate("go('aud')"); O.wait_for_timeout(1500)
    au_t = O.inner_text('#aud_l')
    t.ok('سجل التدقيق: إضافة فاتورة الموظف باسمه', 'فاتورة استلام' in au_t and 'نادر' in au_t, au_t[:200])

    # الطلبات v77: «مسح الكل» = أرشفة تتزامن (ar داخل السجل وx=false في الخادم) وتصل للجهاز الآخر
    O.evaluate("(()=>{const ar={t:Date.now(),d:rToday(),u:whoNm()};ordLive().forEach(o=>o.ar=Object.assign({},ar));save()})()"); synced(O)
    t.ok('الأرشفة في الخادم: ar موجود وx=false', sql(f"select count(*) from orders where org_id='{ORG}' and rec ? 'ar' and not x") == '1')
    D.evaluate('syPull()'); D.wait_for_timeout(2500)
    t.ok('الجهاز الآخر: الطلب في «طلباتك السابقة» لا في الحالية', D.evaluate('ordLive().length') == 0 and D.evaluate('ordArch().length') == 1)

    # ---------- 6) المحاسب: قراءة وتصدير فقط ----------
    C = page(br, errs=errs, sb=SB); login(C, 'c@x.com', 'Temp5678y'); newpw(C, 'Newpass77'); C.click('#inv_ok0'); C.wait_for_timeout(2500)
    t.ok('المحاسب دخل', C.evaluate('SY.role') == 'accountant')
    s = S(C); t.ok('المحاسب يرى السندات والأرصدة', len(s['vch']) == 1 and len(s['ob']) == 1)
    C.evaluate("go('sti')"); t.ok('المحاسب لا يفتح فاتورة الاستلام', C.evaluate('tab') == 'home')
    n0 = len(s['vch'])
    C.evaluate("S.vch.push({id:uid(),k:'s',no:99,d:iso(new Date()),w:'x',a:1,m:'cash',x:0});save()"); C.wait_for_timeout(600)
    t.ok('المحاسب: الحفظ يُرجع ولا يُرفع', len(S(C)['vch']) == n0 and sql(f"select count(*) from vouchers where org_id='{ORG}'") == '1')
    r = rest(C, '/rest/v1/stock', 'POST', [{'org_id': ORG, 'app_id': 'hack2', 'rec': {'id': 'hack2'}}], {'Prefer': 'return=minimal'})
    t.ok('ثغرة: المحاسب يكتب من الكونسول ← مرفوض', not r['ok'], r)
    t.ok('المحاسب يرى «سجل التدقيق» ولا يرى المستخدمين', C.evaluate("syCan('aud')&&!syCan('sus')"))

    # ---------- 7) الترقيم (v32): الرقم من الخادم فقط وبالترتيب؛ بدون اتصال «بدون رقم» ولا يُرسل ----------
    O.evaluate("go('home')")
    mx = lambda: int(sql(f"select max((rec->>'pi')::bigint) from stock where org_id='{ORG}'"))
    m0 = mx()
    inv_line(O, 'مورد أ', 'فلفل', 1, 1); synced(O)
    inv_line(D, 'مورد أ', 'ليمون', 1, 1); synced(D)
    inv_line(O, 'مورد أ', 'ثوم', 1, 1); synced(O)
    seq = [int(sql(f"select rec->>'pi' from stock where rec->>'item'='{i}'")) for i in ('فلفل', 'ليمون', 'ثوم')]
    t.ok('أرقام متتالية بين جهازين (لا قفزات): مالك، موظف، مالك', seq == [m0 + 1, m0 + 2, m0 + 3], [m0, seq])
    v0 = int(sql(f"select max((rec->>'no')::bigint) from vouchers where org_id='{ORG}'"))
    O.evaluate("(()=>{const v=mkV('مورد أ',5,'cash',iso(new Date()),'');save()})()"); synced(O)
    t.eq('السند التالي بالترتيب', sql(f"select max((rec->>'no')::bigint) from vouchers where org_id='{ORG}'"), v0 + 1)
    # بدون اتصال: يُحفظ ويدخل الرصيد، بلا رقم، ولا يُرسل ولا يُرفع
    O.context.set_offline(True)
    inv_line(O, 'مورد ب', 'جزر', 2, 3); O.wait_for_timeout(1200)
    tp = O.evaluate("S.stock.find(b=>b.item=='جزر').pi")
    t.ok('بدون اتصال: الفاتورة محفوظة برقم داخلي سالب', tp < 0, tp)
    t.ok('تظهر «بدون رقم (N)» لا رقماً', O.evaluate(f'pn({tp})').startswith('بدون رقم (') and 'م-' not in O.evaluate(f'pn({tp})'))
    t.ok('رسالة الحفظ: تترقّم أول ما يرجع النت', 'يرجع النت' in O.inner_text('#t'), O.inner_text('#t'))
    t.ok('تدخل رصيد المورد فوراً', O.evaluate("acc('مورد ب','0','9').LX.some(b=>b.item=='جزر')"))
    t.ok('لا يُرفع سطر بلا رقم', sql("select count(*) from stock where rec->>'item'='جزر'") == '0')
    O.evaluate(f'pdfStInv({tp},true)'); O.wait_for_timeout(300)
    t.ok('PDF/واتساب بلا رقم ممنوع: «يترقّم أول ما يرجع النت»', 'بدون رقم بعد' in O.inner_text('#t') and O.evaluate('PB===null||!PB||!String(PB.name).includes("جزر")'), O.inner_text('#t'))
    t.ok('أي مستند فيه «بدون رقم» لا يُرسل (كشف/يومية)', O.evaluate("(async()=>{PB=null;await makePdf('<b>'+pn(%d)+'</b>','x',true,'');return PB===null})()" % tp))
    O.context.set_offline(False); O.evaluate('syPull()'); O.wait_for_timeout(3500)
    fp = O.evaluate("S.stock.find(b=>b.item=='جزر').pi")
    t.ok('عند الاتصال: يأخذ الرقم التالي بالترتيب ويُرفع', fp == m0 + 4 and sql("select rec->>'pi' from stock where rec->>'item'='جزر'") == str(fp), [m0, fp])
    # مع الاتصال: الإرسال بعد الحفظ مباشرة ينتظر الرقم ثم يكمل
    tq = O.evaluate("(()=>{SY.quiet=1;S.sd={d:iso(new Date()),t:iso(new Date()),tm:'',off:'مورد ب',lines:[{item:'كراث',off:'مورد ب',q:1,b:2}]};saveStock2();SY.quiet=0;return S.stock.find(b=>b.item=='كراث').pi})()")
    O.evaluate(f'pdfStInv({tq},true)'); O.wait_for_timeout(2500)
    t.ok('مع الاتصال: زر الإرسال يرقّم الفاتورة أولاً ثم يكمل', tq < 0 and O.evaluate("S.stock.find(b=>b.item=='كراث').pi") == m0 + 5 and 'بدون رقم بعد' not in O.inner_text('#t'), [tq, O.evaluate("S.stock.find(b=>b.item=='كراث').pi"), O.inner_text('#t')])
    synced(O)
    allp = sql(f"select string_agg(distinct rec->>'pi',',') from stock where org_id='{ORG}'").split(',')
    t.ok('لا تكرار ولا أرقام سالبة في الخادم', all(int(x) > 0 for x in allp) and sql(f"select count(*) from (select rec->>'pi' p, count(distinct created_by) c from stock where org_id='{ORG}' group by 1 having count(distinct rec->>'off')>1) z") == '0', allp)

    # ---------- 8) الاشتراك المنتهي: عرض وتصدير فقط ----------
    sql(f"update org_subs set ends=now()-interval '1 hour' where org_id='{ORG}'")
    O.evaluate('syMySub()'); O.wait_for_timeout(1200); O.evaluate("go('home')")
    t.ok('انتهاء الاشتراك: شريط أحمر وقراءة فقط', O.evaluate('SY.exp') == 1 and 'انتهى الاشتراك' in O.inner_text('#app'))
    n0 = len(S(O)['stock']); O.evaluate("S.stock.push({id:uid(),no:1,d:iso(new Date()),t:Date.now(),item:'x',off:'y',q:1,b:1,pi:1,bt:Date.now(),x:0});save()"); O.wait_for_timeout(500)
    t.ok('الحفظ بعد الانتهاء يُرجع', len(S(O)['stock']) == n0)
    r = rest(O, '/rest/v1/stock', 'POST', [{'org_id': ORG, 'app_id': 'exp1', 'rec': {'id': 'exp1'}}], {'Prefer': 'return=minimal'})
    t.ok('الخادم يرفض الكتابة بعد الانتهاء (MKEXP)', not r['ok'] and r.get('code') == 'MKEXP', r)
    O.evaluate("go('ssub')"); O.wait_for_timeout(800)
    sql("insert into sub_codes(hash,hint,kind) values (code_hash('HM-BBBB-3333-8888'),'8888','m3')")
    O.fill('#sb_c', 'HM-BBBB-3333-8888'); O.click('#sb_b'); O.wait_for_timeout(1500)
    t.ok('التجديد بكود 3 شهور يرفع القراءة فقط', not O.evaluate('SY.exp') and O.evaluate('SY.sub.kind') == 'm3')

    # ---------- 9) مدير المنصة: الأكواد ببادئة HM- ----------
    t.ok('نوع 6 شهور في شاشة الاشتراك والأنواع', O.evaluate("SKN.m6") == '6 شهور' and '6 شهور' in O.inner_text('#app'))
    t.ok('غير المدير لا يرى لوحة المنصة', not O.evaluate("syCan('plt')"))
    sql("select set_config('request.jwt.claim.sub','',false); select platform_grant('o@x.com')")
    O.evaluate('syPltChk().then(()=>{syRole()})'); O.wait_for_timeout(800); O.evaluate("go('plt')"); O.wait_for_timeout(500)
    t.ok('لوحة المنصة: الأنواع تجريبي و3 و6 شهور وسنة', O.evaluate("[...$('pl_k').options].map(o=>o.value)") == ['trial', 'm3', 'm6', 'y1'])
    O.select_option('#pl_k', 'm6'); O.fill('#pl_n', '2'); O.click('#pl_b'); O.wait_for_timeout(1500)
    t.ok('أكواد 6 شهور في الخادم', sql("select count(*) from sub_codes where kind='m6'") == '2')
    cs = O.evaluate('PLT.last')
    t.ok('توليد كودين ببادئة HM-', len(cs) == 2 and all(re.fullmatch(r'HM-[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}', c) for c in cs), cs)
    r = rpc(D, 'plt_make_codes', {'kind': 'y1', 'n': 1})
    t.ok('ثغرة: الموظف يولّد أكواداً ← مرفوض', not r['ok'], r)

    # ---------- 9ب) الشاشات الجديدة بعرض 390 و360: بلا تجاوز، وأقصى 3 تبويبات ----------
    os.makedirs(SHOTS, exist_ok=True)
    for w in (390, 360):
        O.set_viewport_size({'width': w, 'height': 800})
        for k in ['home', 'cfg', 'sus', 'ssub', 'plt', 'aud', 'sct', 'set', 'sme', 'sbk']:
            O.evaluate(f"$('m').style.display='none';go('{k}')"); O.wait_for_timeout(700); o = overflow(O)
            t.ok(f'{w} {k}: بلا تجاوز للعرض', o['page'] <= 0 and o['tabs'] <= 3, o)
            if w == 360: O.screenshot(path=f'{SHOTS}/sync_{k}.png', full_page=True)
        O.evaluate('syMenu()'); O.wait_for_timeout(200); o = overflow(O); t.ok(f'{w} قائمة الحساب بلا تجاوز', o['page'] <= 0, o)
        if w == 360: O.screenshot(path=f'{SHOTS}/sync_menu.png')
        O.evaluate("$('m').style.display='none'")
        A = page(br, w=w, errs=errs, sb=SB); o = overflow(A); t.ok(f'{w} شاشة الدخول بلا تجاوز', o['page'] <= 0, o)
        A.click('#au_up'); A.wait_for_timeout(200); o = overflow(A); t.ok(f'{w} شاشة الحساب الجديد بلا تجاوز', o['page'] <= 0, o)
        if w == 360: A.screenshot(path=f'{SHOTS}/sync_login.png')
        A.context.close()
    O.set_viewport_size({'width': 390, 'height': 800})

    # ---------- 10) XSS في الأسماء ----------
    sql(f"update orgs set name='{XSS}' where id='{ORG}'"); sql(f"update members set display_name='{XSS}' where user_id='{UID('d@x.com')}'")
    O.evaluate("go('sus')"); O.wait_for_timeout(1200); O.evaluate('syMenu()'); O.wait_for_timeout(300)
    D.evaluate('syAfterLogin()'); D.wait_for_timeout(2000); D.evaluate('syMenu()'); D.wait_for_timeout(300)
    D.evaluate(f"(()=>{{SY.name={XSS!r};go('sti')}})()"); inv_line(D, 'مورد أ', 'نعناع', 1, 1); D.evaluate("STV='p';render()"); D.wait_for_timeout(200)
    D.evaluate("(()=>{const p=S.stock.find(b=>b.item=='نعناع').pi;const d=stDoc(p);const x=document.createElement('div');x.innerHTML=d.html;document.body.appendChild(x);x.remove()})()"); D.wait_for_timeout(200)
    t.ok('XSS في الاسم تحت الفاتورة (القائمة وPDF) لا يُنفَّذ', not D.evaluate('window.__x') and D.evaluate("$('app').innerHTML.includes('&lt;img')"))
    t.ok('XSS في اسم المنشأة واسم المستخدم لا يُنفَّذ', not O.evaluate('window.__x') and not D.evaluate('window.__x'))

    # ---------- 11) خروج الموظف يمسح بيانات المنشأة من جهازه ----------
    D.evaluate("$('m').style.display='none';syOut(1)"); D.wait_for_timeout(1500)
    t.ok('بعد خروج الموظف: لا بيانات على الجهاز', D.evaluate("localStorage.getItem('makatib_v1')===null||!(JSON.parse(localStorage.getItem('makatib_v1')).stock||[]).length") and vis(D, '#au_e'))
    t.ok('الدخول من جديد يعيد البيانات من الخادم', (login(D, 'd@x.com', 'Newpass99') or True) and wait(D, "SY.on&&S.stock.length>=2"))

    # ---------- 12) الجلسة بين نافذتين على نفس الجهاز (تاب + التطبيق المثبّت) ----------
    # المحاكي مثل Supabase: رمز التجديد يُستعمل مرة، والقديم بعد المهلة يلغي الجلسة كلها (كان يُخرج المالك فجأة)
    sql("update mock.rt set revoked=false")
    P2 = O.context.new_page(); P2.on('pageerror', lambda e: errs.append(str(e))); P2.goto(URL)
    t.ok('النافذة الثانية تفتح بنفس الجلسة', wait(P2, 'SY.on===true') and P2.evaluate('SY.uid') == O.evaluate('SY.uid'))
    old = P2.evaluate('JSON.parse(JSON.stringify(SS))')
    O.evaluate('(async()=>{SS.exp=0;await sbRefresh()})()'); O.wait_for_timeout(600)
    t.ok('نافذة جدّدت الجلسة: الثانية أخذت الرمز الجديد', P2.evaluate('SS.refresh') == O.evaluate('SS.refresh') != old['refresh'])
    O.wait_for_timeout(2600)   # بعد مهلة إعادة الاستعمال
    r = P2.evaluate("async o=>{SS=o;SS.exp=0;try{await sbRefresh();return await sbq('/rest/v1/rpc/my_orgs',{m:'POST',b:{}})}catch(e){return 'ERR:'+(e.msg||'')}}", old)
    t.ok('نافذة برمز قديم (فاتها التحديث) لا تجدّد به: تأخذ الجديد ولا تُخرج المستخدم', isinstance(r, list) and len(r) >= 1, r)
    t.eq('Supabase لم يُلغِ الجلسة', sql("select count(*) from mock.rt where revoked"), 0)
    r = O.evaluate("async()=>{SS.exp=0;try{await sbRefresh();return await sbq('/rest/v1/rpc/my_orgs',{m:'POST',b:{}})}catch(e){return 'ERR:'+(e.msg||'')}}")
    t.ok('النافذة الأولى ما زالت داخلة', isinstance(r, list) and len(r) >= 1 and not vis(O, '#au_e'), r)
    # رفض مؤقت من الخادم (429 كثرة طلبات): لا خروج
    P2.route('**/auth/v1/token?grant_type=refresh_token', lambda rt: rt.fulfill(status=429, body='{"msg":"rate limit"}', headers={'Content-Type': 'application/json'}))
    r = P2.evaluate("async()=>{SS.exp=0;try{await sbRefresh();return 'ok'}catch(e){return e.offline?'offline':'auth'}}")
    t.ok('رفض مؤقت (429) لا يُخرج المستخدم', r == 'offline' and P2.evaluate('SS!==null') and not vis(P2, '#au_e'), r)
    P2.unroute('**/auth/v1/token?grant_type=refresh_token')
    # إلغاء حقيقي للجلسة: الخروج يبقى يعمل، والنوافذ الأخرى تتبعه
    sql(f"update mock.rt set revoked=true where uid='{UID('o@x.com')}'")
    P2.evaluate("(async()=>{SS.exp=0;try{await sbq('/rest/v1/rpc/my_orgs',{m:'POST',b:{}})}catch(e){if(e.auth)auLogin('in',e.msg)}})()"); P2.wait_for_timeout(1500)
    t.ok('جلسة ملغاة فعلاً: شاشة الدخول «انتهت الجلسة»', vis(P2, '#au_e') and 'انتهت الجلسة' in au(P2))
    O.wait_for_timeout(1500)
    t.ok('النافذة الأخرى تتبعها لشاشة الدخول (لا تبقى بجلسة محذوفة)', vis(O, '#au_e'))
    P2.close()

    t.ok('لا أخطاء JS', not errs, errs[:3])
    t.done()

run(main)
