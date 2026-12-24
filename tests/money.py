# الأرقام والحفظ المحلي (v37): الفواصل، التقريب، الدمج، الاسترجاع، تحويل الطلب مرتين
from lib import *

def main(br):
    t = T('money'); errs = []; p = page(br, errs=errs); E = p.evaluate
    for a, b in (('1,500', 1500), ('1,500.50', 1500.5), ('12,345,678', 12345678), ('١٬٥٠٠', 1500), ('١،٥٠٠', 1500), ('3,5', 3.5), ('٣٫٥', 3.5), ('٣،٥', 3.5), ('0,375', .375), ('1500', 1500), ('1.500', 1.5), ('1.500,25', 1500.25), ('2.5', 2.5), ('-7', -7), ('100,25', 100.25), ('1,2,3', None)):
        v = E('x=>parseFloat(nrm(x))', a)
        if b is not None: t.eq(f'{a} تُقرأ {b}', v, b)
    # كتابة حقيقية بلوحة المفاتيح في سند الدفع
    E("()=>{S.offs=['حسن'];S.ob=[{id:uid(),t:'off',n:'حسن',a:5000,d:'2026-01-01',x:0}];save();go('vs');vp='حسن';render()}")
    p.click('#va'); p.keyboard.type('1,500'); t.ok('أثناء الكتابة تبقى كما كُتبت', p.input_value('#va') == '1,500', p.input_value('#va'))
    p.keyboard.press('Tab'); t.ok('بعد الخروج من الخانة 1500', p.input_value('#va') == '1500', p.input_value('#va'))
    E('vIssue()'); okm(p); t.eq('السند 1500 لا 1.5', E('S.vch[0].a'), 1500); t.eq('والباقي 3500', E("acc('حسن','0','9').rem"), 3500)
    # بلا خروج من الخانة (زر الحفظ مباشرة)
    go(p, 'vs'); E("vp='حسن';render()"); p.click('#va'); p.keyboard.type('1,000'); E('vIssue()'); okm(p); t.eq('حفظ مباشر بلا خروج من الخانة', E('S.vch[S.vch.length-1].a'), 1000)
    # التقريب: مجموع الكشف = المتبقي = مجموع أسطر الفاتورة
    E("()=>{S.stock=[];S.vch=[];S.ob=[];const d=iso(new Date());for(let i=0;i<20;i++)S.stock.push({id:uid(),no:i+1,d,t:Date.now(),item:'خيار',off:'حسن',q:3,b:3.125,pi:i+1,bt:Date.now(),x:0});save()}")
    r = E("(()=>{const L=ledger('حسن','0','9');return [L.dr,L.rem,L.rows[L.rows.length-1].bal,acc('حسن','0','9').bill]})()")
    t.ok('20 × (3 × 3.125): كل المجاميع متطابقة', len({round(x, 2) for x in r}) == 1 and round(r[0], 2) == 187.6, r)
    # إعادة التسمية إلى اسم له حساب وغير موجود في القائمة: تسأل
    E("()=>{S.offs=['حسن','قديم'];S.ob=[{id:uid(),t:'off',n:'محذوف',a:10,d:'2026-01-01',x:0},{id:uid(),t:'off',n:'قديم',a:5,d:'2026-01-01',x:0}];save();go('sct');renName(1)}")
    inp = E("[...document.querySelectorAll('#m input')].map(e=>e.id)[0]"); p.fill('#' + inp, 'محذوف'); E('doRen()'); p.wait_for_timeout(100)
    if p.is_visible('#cf #cfy'): p.click('#cf #cfy'); p.wait_for_timeout(100)
    t.ok('إعادة تسمية إلى حساب غير موجود في القائمة: تسأل قبل الدمج', 'دمج' in p.inner_text('#m') and E("acc('قديم','0','9').rem") == 5, p.inner_text('#m')); E("$('m').style.display='none'")
    # استرجاع نسخة أقدم لا يكرر الأرقام، والنسخة التالفة مرفوضة
    E("S.n.p=50;S.n.s=20;save()")
    def restore(o):
        go(p, 'sbk'); E("o=>{$('bk').value=JSON.stringify(o);bkRestore()}", o); p.wait_for_timeout(200); return p.is_visible('#m #ok') or p.is_visible('#cf #cfy')
    base = {'items': [], 'offs': ['حسن'], 'vch': [], 'n': {'p': 3, 'd': 1, 's': 2}}
    try: ok1 = restore({**base, 'stock': {}})
    except Exception as x: ok1 = str(x)
    t.ok('نسخة تالفة (stock ليس قائمة) مرفوضة', ok1 is False, ok1); E("$('m').style.display='none';$('cf').style.display='none'")
    t.ok('نسخة سليمة تُقبل', restore({**base, 'stock': []})); okm(p); p.wait_for_timeout(200)
    t.ok('الأرقام تكمل ولا ترجع', E('S.n.p') == 50 and E('S.n.s') == 20, E('S.n'))
    # تحويل الطلب مرتين
    E("()=>{S.ord=[{id:77,d:rToday(),off:'حسن',st:'n',L:[{item:'خيار',q:4}],note:'',bt:Date.now(),x:0}];save();ordRcv(77);$('m').style.display='none';saveStock2()}"); p.wait_for_timeout(200); E("$('m').style.display='none';ordRcv(77)")
    t.ok('تحويل نفس الطلب مرة ثانية: ينبّه', 'سبق تحويله' in p.inner_text('#m'), p.inner_text('#m')); E("$('m').style.display='none'")
    # خانة «العدد نهائي» لا تضيع إذا ظهر تنبيه قبل الحفظ
    E("()=>{const d=iso(new Date());S.stock=[{id:uid(),no:1,d,t:Date.now(),item:'خيار',off:'حسن',q:5,b:2,pi:60,pq:1,bt:Date.now(),x:0}];save();ivEdit(60)}")
    if p.is_visible('#ive_pq0'):
        p.check('#ive_pq0'); p.fill('#ive_n', 'مورد جديد ٩'); E('ivSave()'); okm(p); t.ok('«العدد نهائي» مع تغيير المورد: يُحفظ', E('!S.stock[0].pq'), E('S.stock[0]'))
    # الموظف الأخضر: زر الرجوع مقروء، والبحث لا يخرج عن الشاشة 360
    q = page(br, w=360, errs=errs); go(q, 'fnd'); o = q.evaluate("[...document.querySelectorAll('#f_per button')].every(b=>{const r=b.getBoundingClientRect();return r.left>=0&&r.right<=innerWidth})")
    t.ok('أزرار فترة البحث كلها داخل الشاشة 360', o)
    t.ok('بلا أخطاء جافاسكربت', not errs, errs[:3]); t.done()

run(main)
