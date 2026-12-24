# لا تضيع بيانات (v37): أخطاء الاختبار الشامل، كل واحد أُعيد هنا كما حصل. بالتطبيق الحقيقي على الخادم الوهمي فقط (tests/sb_up.sh)
import os, subprocess, sys, time
from lib import *

SB = os.environ.get('MK_SB', 'http://127.0.0.1:54403')
PSQL = ['psql', '-h', os.environ.get('PGHOST', '/tmp/pg'), '-p', os.environ.get('PGPORT', '54329'), '-U', os.environ.get('PGUSER', 'postgres'), '-d', 'mk_s2', '-X', '-At']
def sql(q):
    r = subprocess.run(PSQL + ['-c', q], capture_output=True, text=True); return (r.stdout.strip() + r.stderr.strip())
def wait(p, js, ms=12000):
    try: p.wait_for_function(js, timeout=ms); return True
    except Exception: return False
def synced(p): r = wait(p, "SY.on&&!SY.busy&&!SY.plp&&syPend()==0"); p.wait_for_timeout(250); return r
def pull(p): p.evaluate('syPull()'); p.wait_for_timeout(200); return synced(p)
def off(p, v): p.context.set_offline(bool(v))
def cl(p): p.evaluate("$('m').style.display='none';$('cf').style.display='none';IVE=null")
def inv(p, o, items=('كوسه',)):
    p.evaluate("([o,it])=>{S.sd={d:iso(new Date()),t:iso(new Date()),tm:'',off:o,lines:it.map((x,i)=>({item:x,off:o,q:10+i,b:5+i}))};saveStock2()}", [o, list(items)])
def new(br, e, errs):
    p = page(br, errs=errs, sb=SB); p.click('#au_up'); p.fill('#au_e', e); p.fill('#au_p', '123456'); p.click('#au_b'); wait(p, "!!$('og_n')")
    p.fill('#og_n', 'ح'); p.fill('#og_w', 'مالك'); p.click('#og_b'); wait(p, 'SY.on&&!!SY.org'); synced(p); return p
def login(p, e): p.fill('#au_e', e); p.fill('#au_p', '123456'); p.click('#au_b'); wait(p, 'SY.on&&!!SY.org'); synced(p)
def reopen(p): p.reload(); wait(p, "typeof SY=='object'&&SY.on"); p.wait_for_timeout(900); synced(p)
def pi(p, o): return p.evaluate("o=>(S.stock.find(b=>b.off==o)||{}).pi", o)
def rows(p, o): return p.evaluate("o=>S.stock.filter(b=>b.off==o&&!b.x).map(b=>[b.item,b.q,b.b])", o)

def main(br):
    t = T('safety'); errs = []; e = f'safe{int(time.time())}@x.com'
    A = new(br, e, errs); O = A.evaluate('SY.org')
    q1 = lambda o, f='q': sql(f"select string_agg(coalesce(rec->>'{f}','-'),',' order by rec->>'item') from stock where org_id='{O}' and rec->>'off'='{o}'")
    B = page(br, errs=errs, sb=SB); login(B, e)

    # 1) خطأ مؤقت من الخادم لا يحذف الفاتورة
    code = {}
    for i, st in enumerate((503, 429, 500)):
        code['st'] = st; A.route('**/rest/v1/stock?on_conflict*', lambda r: r.fulfill(status=code['st'], body='{"message":"upstream"}'))
        inv(A, f'م1{i}'); A.wait_for_timeout(1200)
        t.ok(f'{st}: الفاتورة باقية على الجهاز', len(rows(A, f'م1{i}')) == 1)
        A.unroute('**/rest/v1/stock?on_conflict*'); pull(A)
        t.eq(f'{st}: رُفعت بعد رجوع الخادم', q1(f'م1{i}'), '10')
    # رفض مؤكد: تُزال ويُكتب محتواها في السجل
    A.route('**/rest/v1/stock?on_conflict*', lambda r: r.fulfill(status=400, content_type='application/json', body='{"code":"23514","message":"check"}'))
    inv(A, 'مرفوض'); A.wait_for_timeout(1500); A.unroute('**/rest/v1/stock?on_conflict*')
    t.ok('رفض مؤكد: محتوى السجل محفوظ في سجل العمليات', A.evaluate("LOGS.some(l=>JSON.stringify(l).includes('لم يقبله الخادم'))"))
    pull(A)

    # 2) خروج المالك ودخوله لا يرجّع القديم فوق تعديل جهاز آخر
    inv(A, 'م2'); synced(A); pull(B); A.evaluate('syOut2()'); wait(A, "!!$('au_e')")
    B.evaluate('p=>ivEdit(p)', pi(B, 'م2')); B.fill('#ive_b0', '20'); B.evaluate('ivSave()'); okm(B); synced(B)
    login(A, e); pull(A)
    t.eq('خروج ودخول: السعر الجديد باقٍ في الخادم', q1('م2', 'b'), '20'); t.ok('... وعلى الجهاز', rows(A, 'م2')[0][2] == 20, rows(A, 'م2'))

    # 3) المسودة: حُفظت بدون نت ثم فُتح التطبيق
    A.evaluate("S.sd={d:iso(new Date()),t:iso(new Date()),tm:'',off:'م3',lines:[{item:'كوسه',off:'م3',q:10,b:5}]};save()"); synced(A)
    off(A, 1); A.evaluate('saveStock2()'); A.wait_for_timeout(500); off(A, 0); reopen(A)
    t.ok('المسودة لا ترجع بعد حفظ الفاتورة', len(rows(A, 'م3')) == 1 and A.evaluate('S.sd.lines.length') == 0, A.evaluate('S.sd'))
    off(A, 1); A.evaluate("S.sd={d:iso(new Date()),t:iso(new Date()),tm:'',off:'م3',lines:[{item:'جزر',off:'م3',q:1,b:1}]};save()"); A.wait_for_timeout(300); off(A, 0); reopen(A)
    t.ok('مسودة كُتبت بدون نت لا تُمسح', A.evaluate('S.sd.lines.length') == 1)
    A.evaluate("S.sd.lines=[];save()"); synced(A)

    # 4) مساحة التخزين ممتلئة
    A.evaluate("()=>{const o=Storage.prototype.setItem;Storage.prototype.setItem=function(k,v){if(k=='makatib_v1'||k=='mk_base')throw new DOMException('q','QuotaExceededError');return o.call(this,k,v)}}")
    off(A, 1); inv(A, 'م4'); A.wait_for_timeout(700)
    t.ok('شريط تنبيه ثابت', A.is_visible('#sv_bar') and 'امتلأت' in A.inner_text('#sv_bar'))
    off(A, 0); A.reload(); wait(A, "typeof SY=='object'&&SY.on"); A.wait_for_timeout(900)
    t.ok('الفاتورة موجودة بعد إعادة الفتح', len(rows(A, 'م4')) == 1); synced(A); t.eq('... ووصلت الخادم', q1('م4'), '10')

    # 5) جهازان يعدّلان سطرين مختلفين من نفس الفاتورة بدون نت
    inv(A, 'م5', ('باميا', 'خيار')); synced(A); pull(B); off(A, 1); off(B, 1)
    A.evaluate('p=>ivEdit(p)', pi(A, 'م5')); A.fill('#ive_q0', '71'); A.evaluate('ivSave()'); okm(A)
    B.evaluate('p=>ivEdit(p)', pi(B, 'م5')); B.fill('#ive_q1', '82'); B.evaluate('ivSave()'); okm(B); B.wait_for_timeout(300)
    off(A, 0); pull(A); off(B, 0); pull(B); pull(A)
    t.eq('التعديلان محفوظان', q1('م5'), '71,82'); t.ok('الجهازان متطابقان', rows(A, 'م5') == rows(B, 'م5'), (rows(A, 'م5'), rows(B, 'م5')))
    # نفس السطر من جهازين: يُذكر في السجل
    off(B, 1); A.evaluate('p=>ivEdit(p)', pi(A, 'م5')); A.fill('#ive_q0', '30'); A.evaluate('ivSave()'); okm(A); synced(A)
    B.evaluate('p=>ivEdit(p)', pi(B, 'م5')); B.fill('#ive_q0', '40'); B.evaluate('ivSave()'); okm(B); off(B, 0); pull(B); pull(A)
    t.ok('نفس السطر من جهازين: مكتوب في السجل', B.evaluate("LOGS.some(l=>JSON.stringify(l).includes('تعديل من جهازين'))") and rows(A, 'م5') == rows(B, 'م5'))
    # ملغاة لا ترجع
    off(B, 1); B.evaluate('p=>ivEdit(p)', pi(B, 'م5')); B.fill('#ive_b0', '8'); B.evaluate('ivSave()'); okm(B)
    A.evaluate('p=>ivEdit(p)', pi(A, 'م5')); A.evaluate('ivCancel()'); okm(A); synced(A); off(B, 0); pull(B); pull(A)
    t.eq('الملغاة تبقى ملغاة رغم تعديل جهاز بدون نت', q1('م5', 'x'), '1,1'); t.ok('... وعلى الجهازين', not rows(A, 'م5') and not rows(B, 'م5'))

    # 6) نافذة التعديل مفتوحة والمزامنة تصل
    off(A, 1); inv(A, 'م6'); A.evaluate('p=>ivEdit(p)', pi(A, 'م6')); A.fill('#ive_q0', '99'); off(A, 0); wait(A, "S.stock.find(b=>b.off=='م6').pi>0"); 
    A.evaluate('syPull()'); wait(A, "S.stock.find(b=>b.off=='م6').pi>0"); A.evaluate('ivSave()'); okm(A, False); synced(A)
    t.ok('الرقم وصل والتعديل مفتوح: التعديل يُحفظ', rows(A, 'م6')[0][1] == 99, rows(A, 'م6')); cl(A)
    inv(A, 'م7', ('باميا', 'خيار', 'ليمون')); synced(A); pull(B)
    A.evaluate('p=>ivEdit(p)', pi(A, 'م7')); A.fill('#ive_q1', '500')
    B.evaluate('p=>ivEdit(p)', pi(B, 'م7')); B.check('#ive_x0'); B.evaluate('ivSave()'); okm(B); synced(B)
    t.ok('ترتيب الأصناف واحد على الجهازين', [r[0] for r in B.evaluate("p=>S.stock.length&&ivRows(p).map(b=>[b.item])", pi(B, 'م7'))] == ['خيار', 'ليمون'])
    A.evaluate('syPull()'); A.wait_for_timeout(900); A.evaluate('ivSave()'); okm(A, False); synced(A)
    t.ok('سطر أُلغي من جهاز آخر: القيمة للصنف الصحيح', sorted(rows(A, 'م7')) == [['خيار', 500, 6], ['ليمون', 12, 7]], rows(A, 'م7')); cl(A)
    pull(B); A.evaluate('p=>ivEdit(p)', pi(A, 'م7')); A.fill('#ive_q0', '55'); inv(B, 'م8', ('جزر', 'خيار')); synced(B); cl(A); pull(A)
    A.evaluate('p=>ivEdit(p)', pi(A, 'م8')); A.fill('#ive_q0', '44'); B.evaluate('p=>ivEdit(p)', pi(B, 'م8')); B.check('#ive_x0'); B.evaluate('ivSave()'); okm(B); synced(B)
    A.evaluate('syPull()'); A.wait_for_timeout(900); A.evaluate('ivSave()'); A.click('#cf #cfy'); A.wait_for_timeout(100); t.ok('عدّلت صنفاً أُلغي من جهاز آخر: تنبيه', 'أُلغي من جهاز آخر' in A.inner_text('#m')); okm(A, False); synced(A); cl(A)
    t.ok('... ولا يتغيّر غيره', rows(A, 'م8') == [['خيار', 11, 6]], rows(A, 'م8'))
    A.evaluate('p=>ivEdit(p)', pi(A, 'م7')); A.fill('#ive_q0', '77')
    B.evaluate('p=>ivEdit(p)', pi(B, 'م7')); B.evaluate('ivAddL()'); B.fill('#ivn_i0', 'ثوم'); B.fill('#ivn_q0', '3'); B.fill('#ivn_b0', '9'); B.evaluate('ivSave()'); okm(B); synced(B)
    A.evaluate('syPull()'); A.wait_for_timeout(900); A.evaluate('ivSave()'); okm(A, False); synced(A)
    t.ok('سطر أُضيف من جهاز آخر: لا خطأ وكلها محفوظة', sorted(rows(A, 'م7')) == [['ثوم', 3, 9], ['خيار', 77, 6], ['ليمون', 12, 7]], rows(A, 'م7')); cl(A)

    # 7) نافذتان على نفس الجهاز
    A2 = A.context.new_page(); A2.on('pageerror', lambda x: errs.append(str(x))); A2.goto(URL); wait(A2, "typeof SY=='object'&&SY.on"); synced(A2)
    # نافذتان وجهاز ثالث: النافذة التي لم ترفع بنفسها لا ترجّع القيمة القديمة فوق تعديل جهاز آخر
    inv(A, 'ن3'); synced(A); A2.wait_for_timeout(400); pull(A2); pull(B)
    A.evaluate('p=>ivEdit(p)', pi(A, 'ن3')); A.fill('#ive_q0', '21'); A.evaluate('ivSave()'); okm(A); synced(A); pull(B)
    B.evaluate('p=>ivEdit(p)', pi(B, 'ن3')); B.fill('#ive_q0', '22'); B.evaluate('ivSave()'); okm(B); synced(B); pull(A2); pull(A)
    t.eq('نافذتان وجهاز ثالث: آخر تعديل هو الباقي', q1('ن3'), '22'); t.ok('... في النافذتين', rows(A, 'ن3') == rows(A2, 'ن3') == [['كوسه', 22, 5]], (rows(A, 'ن3'), rows(A2, 'ن3')))
    off(A, 1); inv(A, 'نافذة1'); A.wait_for_timeout(200); A2.evaluate("S.items.push({n:'صنف ن2',p:0,b:''});save()"); A2.wait_for_timeout(200)
    t.ok('حفظ النافذة الثانية لا يمحو فاتورة الأولى', A2.evaluate("JSON.parse(localStorage.getItem('makatib_v1')).stock.some(b=>b.off=='نافذة1')"))
    A.close(); A = A2; off(A, 0); reopen(A); t.eq('... وتصل الخادم مرة واحدة', q1('نافذة1'), '10')

    # 8) اسم حُذف أو تغيّر من جهاز لا يرجعه الآخر
    pull(B); it = A.evaluate('S.items[0].n'); A.evaluate("S.items.splice(0,1);S.offs=S.offs.map(x=>x=='م2'?'م2 الجديد':x);S.stock.forEach(b=>{if(b.off=='م2')b.off='م2 الجديد'});save()"); synced(A)
    reopen(B); pull(B); pull(A)
    t.eq('المحذوف لا يرجع للخادم', sql(f"select count(*) from parties where org_id='{O}' and name in ('{it}','م2')"), '0')
    t.ok('... ولا على الجهازين', all(p.evaluate("([i])=>!S.items.some(x=>x.n==i)&&!S.offs.includes('م2')&&S.offs.includes('م2 الجديد')", [it]) for p in (A, B)))

    # 9) معرّف السجل
    ids = A.evaluate("()=>{const a=[];for(let i=0;i<2000;i++)a.push(uid());return {u:new Set(a).size,ok:a.every(Number.isSafeInteger),t:Math.abs(idT(a[0])-Date.now())<5000,o:idT(1700000000000)}}")
    t.ok('المعرّف فريد وآمن وفيه وقته', ids['u'] == 2000 and ids['ok'] and ids['t'] and ids['o'] == 1700000000000, ids)

    # 10) خروج الموظف مع فواتير رفضتها التجربة: يُنبَّه
    n = A.evaluate("()=>{const o=trPend;trPend=()=>[1,2];try{syOut();return $('cf').innerText+$('m').innerText}finally{trPend=o}}") if A.evaluate("(()=>{try{trPend=trPend;return true}catch(e){return false}})()") else None
    if n is not None: t.ok('الخروج ينبّه بالمرفوضة من التجربة', 'لم تُرفع' in n, n[:200])
    cl(A)

    # 11) الخادم لا يستجيب عند الفتح: التطبيق يفتح ببياناته
    A.route('**/rest/v1/**', lambda r: r.fulfill(status=503, body='down')); A.reload(); wait(A, "typeof SY=='object'&&SY.on")
    t.ok('503 عند الفتح: البيانات ظاهرة', A.evaluate("SY.on&&S.stock.length>3")); inv(A, 'وقت العطل'); A.wait_for_timeout(500)
    A.unroute('**/rest/v1/**'); pull(A); t.eq('... وما سُجّل وقت العطل وصل', q1('وقت العطل'), '10')

    # الختام: الأجهزة والخادم متطابقة
    pull(A); pull(B); pull(A)
    F = "S.stock.map(b=>[String(b.id),b.pi,b.off,b.item,b.q,b.b,!!b.x].join()).sort()"
    t.ok('الجهازان متطابقان في النهاية', A.evaluate(F) == B.evaluate(F))
    t.eq('وعدد السجلات في الخادم مثلهما', sql(f"select count(*) from stock where org_id='{O}'"), str(A.evaluate('S.stock.length')))
    t.ok('بلا أخطاء جافاسكربت', not errs, errs[:3]); t.done()

run(main)
