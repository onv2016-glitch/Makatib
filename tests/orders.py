# الطلبات: منقولة من Tajer (اختبارات t73 قسم «الطلبات» والأدوار) ومكيّفة للموردين،
# ومعها: الطلب لا يدخل رصيد المورد أبداً قبل حفظ فاتورة الاستلام، والتحويل بسعر «لم يصل»، ونص الإرسال للمورد.
import json
from lib import *

def vis(pg, s):
    return pg.evaluate("s=>{const e=document.querySelector(s);return !!e&&getComputedStyle(e).display!='none'&&e.getClientRects().length>0}", s)

def hide(pg):
    pg.evaluate("$('m').style.display='none';$('cf').style.display='none'")

SEED = """(()=>{S.offs=['مورد الخير','بقالة السلام'];
  S.stock.push({id:uid(),no:S.n.d++,d:'2026-01-05',t:Date.now(),item:'طماطم',off:'مورد الخير',q:10,b:5,pi:S.n.p++,bt:Date.now(),x:0});
  S.ord=[{id:9001,d:'2026-11-01',off:'مورد قديم',st:'s',L:[{item:'طماطم',q:10,u:'كرتون',p:5}],bt:1,x:0},
   {id:9002,d:'2026-12-20',off:'بقالة السلام',st:'r',L:[{item:'خيار',q:30}],bt:2,x:0},{id:9003,d:'2026-12-20',off:'مورد قديم',st:'n',L:[{item:'خيار',q:5}],bt:3,x:0},
   {id:9004,d:'2026-12-20',off:'ملغي',st:'n',L:[{item:'بصل',q:5}],bt:4,x:1}];save();go('ord')})()"""

def bal(pg):
    return pg.evaluate("()=>{const r={};[...new Set([...S.offs,...S.ord.map(o=>o.off)])].forEach(n=>r[n]=acc(n,'0','9').rem);return r}")

def main(br):
    t = T('orders')
    errs = []; pg = page(br, errs=errs); pg.evaluate(SEED); pg.wait_for_timeout(120); TD = pg.evaluate('rToday()')
    B0 = bal(pg)
    tx = pg.inner_text('#app')
    t.ok('الرئيسية: الطلبات أول أيقونة', pg.evaluate("go('home');[...document.querySelectorAll('.tl')][0].innerText.includes('الطلبات')"))
    pg.evaluate("go('ord')"); pg.wait_for_timeout(80); tx = pg.inner_text('#app')
    t.ok('لا تاريخ ولا حالة في الواجهة', not pg.query_selector('#od_d,#od_st,.ost-sel') and not any(w in tx for w in ['غداً', 'جُهّز', 'سُلّم', 'تاريخ التسليم', 'الحالة']), tx[:200])
    t.ok('الطلبات القديمة (d وst ووحدة) تظهر بلا ترحيل، والملغى لا يظهر', 'مورد قديم' in tx and 'ملغي' not in tx and pg.evaluate("S.ord.find(o=>o.id==9001).st=='s'&&S.ord[0].L[0].u=='كرتون'"))
    gh = pg.evaluate("[...document.querySelectorAll('.ogh')].map(e=>e.innerText.replace('🏪','').trim())")
    t.ok('قائمة واحدة مجمّعة بالمورد (كل مورد مرة)', gh == ['بقالة السلام', 'مورد قديم'], gh)
    t.ok('ملخص أعلى القائمة بالموردين', '3 طلب' in pg.inner_text('#od_sum') and '2 مورد' in pg.inner_text('#od_sum'), pg.inner_text('#od_sum'))
    t.ok('«المتوفر» فارغ حتى يُكتب', pg.input_value('#oa_9001_0') == '' and 'a' not in pg.evaluate("S.ord.find(o=>o.id==9001).L[0]"))
    pg.fill('#oa_9001_0', '8'); pg.wait_for_timeout(60)
    st = pg.inner_text('#os_9001_0')
    t.ok('الكتابة تُحفظ فوراً في S والتخزين', json.loads(pg.evaluate("localStorage.getItem('makatib_v1')"))['ord'][0]['L'][0].get('a') == 8)
    t.ok('«مطلوب 10 · متوفر 8 · باقي 2» (v77: «باقي» بدل «ناقص»)', 'مطلوب 10' in st and 'متوفر 8' in st and 'باقي 2' in st, st)
    pg.fill('#oa_9001_0', '10'); pg.wait_for_timeout(40); st = pg.inner_text('#os_9001_0')
    t.ok('عند التطابق ✓ بلا باقي', '✓' in st and 'باقي' not in st, st)
    pg.fill('#oa_9001_0', '0'); pg.wait_for_timeout(40); st = pg.inner_text('#os_9001_0')
    t.ok('0 = غير متوفر (يختلف عن الفارغ)', pg.evaluate("S.ord.find(o=>o.id==9001).L[0].a") == 0 and 'باقي 10' in st, st)
    pg.fill('#oa_9001_0', ''); pg.wait_for_timeout(40)
    t.ok('مسح الخانة = فارغ (يُحذف a)', 'a' not in pg.evaluate("S.ord.find(o=>o.id==9001).L[0]"))
    pg.fill('#oa_9001_0', '-3'); pg.wait_for_timeout(40)
    t.ok('قيمة سالبة لا تُحفظ وتُعلَّم', pg.evaluate("$('oa_9001_0').classList.contains('bad')") and 'a' not in pg.evaluate("S.ord.find(o=>o.id==9001).L[0]"))
    pg.fill('#oa_9001_0', '٧'); pg.wait_for_timeout(40)
    t.ok('الأرقام العربية مقبولة', pg.evaluate("S.ord.find(o=>o.id==9001).L[0].a") == 7)
    pg.evaluate("$('oa_9001_0').dispatchEvent(new Event('change'))"); le = pg.evaluate("LOGS[LOGS.length-1]")
    t.ok('تغيير «المتوفر» يُسجَّل في السجل', le['k'] == 'edit' and 'المتوفر 7' in le['m'] and 'مورد قديم' in le['m'], le)
    pg.evaluate("go('home')"); pg.wait_for_timeout(40)
    t.ok('الخروج بعد الكتابة بلا سؤال «لم تحفظ»', pg.evaluate('tab') == 'home' and not vis(pg, '#cf'))

    # النموذج
    pg.evaluate("go('ord');ordNew()"); pg.wait_for_timeout(80)
    t.ok('النموذج: المورد والصنف والعدد المطلوب فقط', vis(pg, '#of_s') and vis(pg, '#of_i0') and vis(pg, '#of_q0') and 'العدد المطلوب' in pg.inner_text('#app') and 'المورد' in pg.inner_text('#of'))
    t.ok('الموردون من القائمة في الاقتراحات', pg.evaluate("[...document.querySelectorAll('#of_offs option')].some(o=>o.value=='مورد الخير')"))
    pg.fill('#of_i0', 'بصل'); pg.evaluate("$('of_i0').dispatchEvent(new Event('change'))"); pg.wait_for_timeout(60)
    t.ok('اختيار الصنف ينقل للعدد', pg.evaluate('document.activeElement.id') == 'of_q0')
    pg.fill('#of_q0', '12'); pg.press('#of_q0', 'Enter'); pg.wait_for_timeout(60)
    t.ok('Enter على العدد يفتح سطراً جديداً', pg.query_selector('#of_i1') is not None and pg.evaluate('document.activeElement.id') == 'of_i1')
    pg.fill('#of_s', 'مورد جديد'); pg.click('#of_b'); pg.wait_for_timeout(100)
    t.ok('سؤال «تضيف المورد الجديد؟»', vis(pg, '#onc_y') and 'مورد جديد: مورد جديد' in pg.inner_text('#m'))
    pg.click('#onc_n'); pg.wait_for_timeout(100)
    o = pg.evaluate("S.ord.find(o=>o.off=='مورد جديد')")
    t.ok('السطر الفاضي لا يُحفظ، والطلب: d=اليوم (الرياض) وst=n وأسطر {item,q}', o and o['d'] == TD and o['st'] == 'n' and o['L'] == [{'item': 'بصل', 'q': 12}], o)
    t.ok('«لا، في الطلب فقط» لا يضيف المورد للقائمة', not pg.evaluate("S.offs.includes('مورد جديد')"))
    pg.evaluate(f"ordEdit({o['id']})"); pg.fill('#of_q0', ''); pg.click('#of_b'); pg.wait_for_timeout(60)
    t.ok('منع سطر بلا عدد', vis(pg, '#of_x') and pg.evaluate(f"S.ord.find(z=>z.id=={o['id']}).L[0].q") == 12)
    pg.evaluate("OD.ed=null;render()")
    pg.evaluate("ordNew()"); pg.click('#of_b'); t.ok('نموذج ناقص يُرفض برسالة', pg.inner_text('#of_x') == 'اكتب اسم المورد', pg.inner_text('#of_x'))
    pg.evaluate("OD.ed=null;render()")
    pg.evaluate("S.ord.find(o=>o.id==9002).L[0].a=25;save();ordEdit(9002)"); pg.fill('#of_q0', '40'); pg.click('#of_b'); pg.wait_for_timeout(80)
    o2 = pg.evaluate("S.ord.find(o=>o.id==9002)")
    t.ok('تعديل الطلب يحافظ على «المتوفر» وd وst', o2['L'][0] == {'item': 'خيار', 'q': 40, 'a': 25} and o2['d'] == '2026-12-20' and o2['st'] == 'r', o2)
    pg.evaluate("ordNew()"); pg.fill('#of_s', 'مورد مضاف'); pg.fill('#of_i0', 'ثوم'); pg.fill('#of_q0', '3'); pg.click('#of_b'); pg.wait_for_timeout(80); pg.click('#onc_y'); pg.wait_for_timeout(80)
    t.ok('«نعم، أضفه» يضيف المورد للقائمة', pg.evaluate("S.offs.includes('مورد مضاف')"))

    # الإجمالي
    pg.evaluate("go('ordt')"); pg.wait_for_timeout(80)
    hd = pg.evaluate("[...document.querySelectorAll('#ord_tot thead th')].map(x=>x.innerText.trim())")
    t.ok('الإجمالي: الصنف | مطلوب | متوفر | باقي', hd == ['الصنف', 'مطلوب', 'متوفر', 'باقي'], hd)
    T_ = {g['item']: g for g in pg.evaluate('ordTot()')}
    t.ok('خيار: مطلوب 45 (40+5) ومتوفر 25 وباقي 15', T_['خيار']['q'] == 45 and T_['خيار']['a'] == 25 and T_['خيار']['na'] == 1 and T_['خيار']['sh'] == 15, T_['خيار'])
    t.ok('تحت كل صنف الموردون وكمياتهم', pg.evaluate("[...document.querySelectorAll('#ord_tot tbody tr')].some(r=>/بقالة السلام/.test(r.innerText)&&/مورد قديم/.test(r.innerText))"))
    t.ok('الصف الإجمالي ثابت أسفل الجدول', pg.evaluate("getComputedStyle(document.querySelector('#ord_tot tfoot td')).position") == 'sticky')

    # الطلب لا يدخل رصيد المورد أبداً
    t.ok('الطلبات (إضافة، متوفر، تعديل) لا تغيّر أي رصيد', bal(pg) == {**{k: 0 for k in bal(pg)}, **B0}, [B0, bal(pg)])
    t.ok('رصيد مورد الطلب فقط = 0', pg.evaluate("acc('مورد قديم','0','9').rem") == 0 and pg.evaluate("acc('بقالة السلام','0','9').rem") == 0)

    # الإرسال للمورد (نص)
    pg.evaluate("Object.defineProperty(navigator,'share',{configurable:true,value:async o=>{window.__sh=o.text}})")
    pg.evaluate("go('ord')"); pg.wait_for_timeout(60); pg.click('#ow_9002'); pg.wait_for_timeout(60)
    sh = pg.evaluate('window.__sh') or ''
    t.ok('«إرسال للمورد»: نص فيه المورد والأصناف والمطلوب', 'إلى المورد: بقالة السلام' in sh and '1) خيار: 40' in sh and 'متوفر' not in sh, sh)
    pg.evaluate("S.me.name='محل التجربة';S.me.ph='0500000000';save()"); pg.click('#ow_9002'); pg.wait_for_timeout(60); sh = pg.evaluate('window.__sh') or ''
    t.ok('النص فيه اسم المحل والجوال', 'طلب من محل التجربة' in sh and 'للتواصل: 0500000000' in sh, sh)

    # التحويل إلى فاتورة استلام
    pg.evaluate("S.ord.push({id:9100,off:'مورد الخير',d:rToday(),st:'n',L:[{item:'طماطم',q:50,a:30},{item:'خيار',q:20,a:0},{item:'بطاطس',q:5}],bt:9,x:0});S.sd.lines=[];save();go('ord')")
    b_before = pg.evaluate("acc('مورد الخير','0','9').rem"); n_st = pg.evaluate('S.stock.length')
    pg.click('#oi_9100'); pg.wait_for_timeout(120)
    sd = pg.evaluate("S.sd.lines.map(l=>[l.item,l.q,l.off,!!l.pp,l.b])"); w = pg.inner_text('#oi_w') if vis(pg, '#oi_w') else ''
    t.ok('التحويل: المتوفر إن كُتب وإلا المطلوب، و0 لا يُضاف مع تنبيه', sd == [['طماطم', 30, 'مورد الخير', True, 0], ['بطاطس', 5, 'مورد الخير', True, 0]] and 'خيار' in w and 'المتوفر 0' in w, [sd, w])
    t.ok('التحويل يفتح فاتورة الاستلام والسعر «لم يصل»', pg.evaluate('tab') == 'sti' and 'لم يصل' in pg.inner_text('#sd_tbl'))
    t.ok('التحويل لا يحفظ شيئاً ولا يغيّر الطلب ولا الرصيد', pg.evaluate('S.stock.length') == n_st and pg.evaluate("S.ord.find(o=>o.id==9100).L[0].a") == 30 and pg.evaluate("acc('مورد الخير','0','9').rem") == b_before)
    hide(pg); pg.evaluate("go('ord')"); pg.click('#oi_9100'); pg.wait_for_timeout(100)
    t.ok('فاتورة قيد الإعداد: يسأل قبل الاستبدال', vis(pg, '#ok') and 'قيد الإعداد' in pg.inner_text('#m'))
    pg.click('#ok'); pg.wait_for_timeout(100); hide(pg)
    pg.evaluate('saveStock2()'); pg.wait_for_timeout(80)
    s = S(pg); new = [b for b in s['stock'] if b['off'] == 'مورد الخير' and b['d'] == pg.evaluate('iso(new Date())')]
    t.ok('بعد حفظ الفاتورة: أسطر استلام بسعر «لم يصل» (pp)', len(new) == 2 and all(b.get('pp') for b in new), new)
    t.eq('الرصيد بعد الحفظ = الأصل (السعر لم يصل = 0 حتى يُكتب)', pg.evaluate("acc('مورد الخير','0','9').rem"), oracle(s, 'مورد الخير')['rem'])
    pi = new[0]['pi']; pg.evaluate('pi=>ivEdit(pi)', pi); pg.wait_for_timeout(60)
    pg.fill('#ive_b0', '6'); pg.fill('#ive_b1', '4'); pg.evaluate('ivSave()'); pg.wait_for_timeout(60); okm(pg)
    t.eq('بعد كتابة السعر يدخل الرصيد (30×6 + 5×4)', pg.evaluate("acc('مورد الخير','0','9').rem"), b_before + 200)
    pg.evaluate("S.ord.push({id:9101,off:'مورد الخير',d:rToday(),st:'n',L:[{item:'خيار',q:3,a:0}],bt:10,x:0});save();ordRcv(9101)"); pg.wait_for_timeout(80)
    t.ok('طلب كل أصنافه غير متوفرة: لا تحويل مع تنبيه', pg.evaluate('tab') == 'sti' and 'لا يوجد صنف متوفر' in pg.inner_text('#m') and pg.evaluate('S.sd.lines.length') == 0); hide(pg)

    # ---------- v77: المتوفر الإجمالي لكل صنف (مثال: 3 موردين × 100 = 300، والإجمالي 280) ----------
    pg.evaluate('''()=>{S.ord.push(...['م1','م2','م3'].map((o,k)=>({id:9500+k,d:rToday(),off:o,st:'n',L:[{item:'بطيخ',q:100}],note:'',bt:Date.now()+k,x:0})));save();go('ordt')}''')
    i = pg.evaluate("ORDTI.indexOf('بطيخ')")
    pg.fill(f'#ot_{i}', '280'); pg.wait_for_timeout(80)
    r = pg.evaluate("(()=>{const t=ordTR('بطيخ');return t&&[t.k,t.at,!!t.up]})()")
    t.ok('الإجمالي يُحفظ كسجل طلبات خاص (k=tot) يتزامن', r == ['tot', 280, True], r)
    t.ok('متوفر الصنف = الإجمالي، والباقي = المطلوب − الإجمالي', pg.evaluate("(()=>{const g=ordTV().find(x=>x.item=='بطيخ');return[g.av,g.rm]})()") == [280, 20])
    t.ok('«موزَّع 0 من 280 · باقي للتوزيع 280»', 'باقي للتوزيع 280' in pg.inner_text(f'#ot_w{i}'))
    pg.evaluate("go('ord')"); pg.fill('#oa_9500_0', '100'); pg.fill('#oa_9501_0', '100'); pg.fill('#oa_9502_0', '100'); pg.wait_for_timeout(80)
    t.ok('التوزيع فوق الإجمالي يُمنع برسالة ولا يُقصّ', pg.evaluate("S.ord.find(o=>o.id==9502).L[0].a") is None and 'يتجاوز المتوفر الإجمالي بـ 20' in pg.inner_text('#os_9502_0'))
    pg.fill('#oa_9502_0', '80'); pg.wait_for_timeout(60); t.eq('التوزيع ضمن الإجمالي يُحفظ', pg.evaluate("S.ord.find(o=>o.id==9502).L[0].a"), 80)
    pg.evaluate("go('ordt')"); i = pg.evaluate("ORDTI.indexOf('بطيخ')"); pg.fill(f'#ot_{i}', '200'); pg.wait_for_timeout(60)
    t.ok('تخفيض الإجمالي تحت الموزَّع ممنوع برسالة', pg.evaluate("ordAT('بطيخ')") == 280 and 'خفّض توزيع الموردين أولاً' in pg.inner_text(f'#ot_w{i}'))
    pg.evaluate("(()=>{const t=ordTR('بطيخ');t.at=250;save();go('ord')})()")
    t.ok('توزيع متجاوز وصل بالمزامنة: تنبيه بلا مسح', pg.is_visible('#od_over') and pg.evaluate("S.ord.find(o=>o.id==9502).L[0].a") == 80)
    pg.evaluate("(()=>{const t=ordTR('بطيخ');t.at=280;S.ord.filter(o=>o.id>=9500&&o.id<9503).forEach(o=>o.x=1);save()})()")
    t.ok('سجل الإجمالي لا يظهر كطلب ولا في الإرسال', pg.evaluate("ordLive().every(o=>o.k!='tot')"))
    # إعادة تسمية المورد تشمل طلباته (فرق عن Tajer)
    pg.evaluate("()=>{go('sct');renName(S.offs.indexOf('بقالة السلام'))}"); pg.fill('#rn', 'بقالة السلام الجديدة'); pg.evaluate("doRen(S.offs.indexOf('بقالة السلام'))"); okm(pg, False)
    t.ok('إعادة تسمية المورد تشمل طلباته', pg.evaluate("S.ord.find(o=>o.id==9002).off") == 'بقالة السلام الجديدة')
    # مسح الكل
    pg.evaluate("go('ord')"); pg.wait_for_timeout(60); n = pg.evaluate('ordLive().length'); L0 = pg.evaluate('LOGS.length'); tot = pg.evaluate('S.ord.length')
    pg.click('#od_clr'); pg.wait_for_timeout(80)
    t.ok('«مسح الكل» يسأل بعدد الطلبات وأنها تنتقل لـ«طلباتك السابقة»', vis(pg, '#ok') and f'مسح كل الطلبات ({n})' in pg.inner_text('#m') and 'طلباتك السابقة' in pg.inner_text('#m'))
    pg.click('#m button.alt'); pg.wait_for_timeout(60)
    t.ok('الإلغاء لا يمسح شيئاً', pg.evaluate('ordLive().length') == n)
    pg.click('#od_clr'); pg.wait_for_timeout(60); pg.click('#ok'); pg.wait_for_timeout(100)
    t.ok('بعد التأكيد: أرشفة (ar) لا حذف، وx يبقى 0، والانتقال لـ«طلباتك السابقة»', pg.evaluate('ordLive().length') == 0 and pg.evaluate('S.ord.length') == tot and pg.evaluate("S.ord.filter(o=>o.ar&&!o.x&&o.k!='tot').length") == n and pg.evaluate("S.ord.filter(o=>o.ar&&o.k=='tot').length") == 1 and pg.evaluate('tab') == 'ordp')
    t.ok('«طلباتك السابقة»: بطاقة المسحة فيها الطلبات للقراءة فقط', pg.locator('.card.ordp').count() == 1 and f'{n} طلب' in pg.inner_text('.card.ordp') and pg.locator('.card.ordp input').count() == 0)
    lg2 = pg.evaluate("LOGS.slice(%d).map(e=>e.k+':'+e.m)" % L0)
    t.ok('قيد واحد في السجل «مسح كل الطلبات · N»', lg2 == [f'cancel:مسح كل الطلبات · {n}'], lg2)
    t.ok('النسخة الاحتياطية والاستعادة تحفظان الطلبات', pg.evaluate("(()=>{const o=JSON.parse(JSON.stringify(S));$('m').style.display='none';go('sbk');$('bk').value=JSON.stringify(o);bkRestore();$('ok').click();return S.ord.length})()") == tot)
    t.ok('سلسلة السجل سليمة', pg.evaluate('lgVerify().ok'))
    t.ok('لا أخطاء JS', not errs, errs[:3]); pg.context.close()

    # الأدوار (الحساب في مرحلة الخادم؛ هنا SY يحاكي الدور): المالك والموظف يكتبان، المحاسب والمنتهي قراءة فقط
    for role, ex in [('owner', 0), ('dallal', 0), ('accountant', 0), ('owner', 1), ('local', 0)]:
        nm = role + ('_exp' if ex else ''); errs = []; pg = page(br, errs=errs)
        pg.evaluate("S.ord.push({id:9200,off:'مورد <img src=x onerror=window.__x=1>',d:rToday(),st:'n',L:[{item:'طماطم<svg onload=window.__x=1>',q:10,a:4}],note:'<b onmouseover=window.__x=1>x</b>',bt:1,x:0});save()")
        if role != 'local': pg.evaluate('([r,e])=>{SY.on=1;SY.role=r;SY.exp=e}', [role, ex])
        pg.evaluate("go('ord')"); pg.wait_for_timeout(80)
        can = role in ('owner', 'dallal', 'local') and not ex
        t.ok(f'{nm}: «المتوفر» {"قابل للكتابة" if can else "للقراءة فقط"} والأزرار {"ظاهرة" if can else "مخفية"}',
             (pg.query_selector('#oa_9200_0') is not None) == can and (pg.query_selector('#od_clr') is not None) == can and (pg.query_selector('#oi_9200') is not None) == can and 'باقي 6' in pg.inner_text('#app'))
        t.ok(f'{nm}: «إرسال للمورد» متاح للجميع', vis(pg, '#ow_9200'))
        if not can:
            pg.evaluate("ordA(9200,0,{value:'9',classList:{add(){},remove(){}}});ordClr();ordDel(9200);ordNew();ordEdit(9200);ordRcv(9200)"); pg.wait_for_timeout(60)
            t.ok(f'{nm}: دوال الكتابة مرفوضة', pg.evaluate("S.ord.find(o=>o.id==9200).L[0].a") == 4 and pg.evaluate("!S.ord.find(o=>o.id==9200).x") and not vis(pg, '#ok') and pg.evaluate('OD.ed') is None and pg.evaluate('S.sd.lines.length') == 0)
        pg.evaluate("go('ordt')"); pg.wait_for_timeout(40)
        t.ok(f'{nm}: XSS في الطلبات والإجمالي لا يُنفَّذ', not pg.evaluate('!!window.__x'))
        t.ok(f'{nm}: لا أخطاء JS', not errs, errs[:3]); pg.context.close()
    t.done()

run(main)
