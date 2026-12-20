# سرعة إدخال فاتورة الاستلام (منقولة من Tajer v75/v76/v80/v81): أزرار آخر الموردين وأكثر الأصناف، وإجمالي السطر،
# وخانة المورد المخفية، وEnter، ومنع التكرار، وعدد اللمسات، و390/360، وXSS.
from lib import *

XSS = '<img src=x onerror=window.__x=1>'

def seed(pg):
    pg.evaluate('''()=>{const t=Date.now();['مورد أ','مورد ب','مورد ج'].forEach(o=>{if(!S.offs.includes(o))S.offs.push(o)});
      const L=[['مورد أ','طماط كبير',9],['مورد ب','خيار',8],['مورد ج','كوسه',7],['مورد أ','بصل أحمر',6],['مورد أ','طماط كبير',5],['مورد ب','ليمون',4],['مورد أ','جزر',3],['مورد ب','ثوم',2]];
      L.forEach(([o,i,k],n)=>S.stock.push({id:uid(),no:S.n.d++,d:iso(new Date()),t,item:i,off:o,q:1,b:1,pi:S.n.p++,bt:t-n*1000,x:0}));save()}''')

def main(br):
    t = T('speed'); errs = []
    pg = page(br, errs=errs); seed(pg); go(pg, 'sti')
    rc = pg.evaluate("[...document.querySelectorAll('#st_rc .chip')].map(b=>b.innerText)")
    t.ok('أزرار آخر الموردين بالأحدث', rc[:3] == ['مورد أ', 'مورد ب', 'مورد ج'], rc)
    ig = pg.evaluate("[...document.querySelectorAll('#st_ig .icard')].map(b=>b.innerText)")
    t.ok('أزرار الأصناف: الأكثر شراءً أولاً', ig[0] == 'طماط كبير' and len(ig) == 12, ig[:4])
    t.eq('أول 6 أصناف ظاهرة فقط', pg.evaluate("[...document.querySelectorAll('#st_ig .icard')].filter(b=>b.offsetParent).length"), 6)
    pg.click('#st_igm'); t.eq('«كل الأصناف ▾» يظهر الباقي', pg.evaluate("[...document.querySelectorAll('#st_ig .icard')].filter(b=>b.offsetParent).length"), 12); pg.click('#st_igm')
    t.ok('بلا مورد للفاتورة: خانة المورد ظاهرة', pg.is_visible('#off'))
    t.ok('خانة الإجمالي معطّلة والعدد فارغ', pg.is_disabled('#tt'))

    # تدفق اللمس: مورد ← صنف ← العدد ⏎ ← السعر ⏎ = 4 لمسات + كتابة الرقمين
    taps = 0
    pg.click('#st_rc .chip >> nth=0'); taps += 1
    t.ok('اختيار المورد يخفي خانته ويكتب «المورد: …»', not pg.is_visible('#off') and 'مورد أ' in pg.inner_text('#st_ofl'))
    pg.click('#st_ig .icard >> nth=0'); taps += 1
    t.ok('اختيار الصنف يكتبه وينقل المؤشر للعدد', pg.input_value('#item') == 'طماط كبير' and pg.evaluate("document.activeElement.id") == 'q')
    pg.keyboard.type('10'); pg.keyboard.press('Enter'); taps += 1
    t.ok('Enter في العدد والسعر فارغ ينقل للسعر', pg.evaluate("document.activeElement.id") == 'b')
    pg.keyboard.type('7.5'); pg.keyboard.press('Enter'); taps += 1; pg.wait_for_timeout(150)
    s = S(pg)
    t.ok('أُضيف السطر بـ4 لمسات', len(s['sd']['lines']) == 1 and s['sd']['lines'][0] == {'item': 'طماط كبير', 'q': 10, 'b': 7.5, 'off': 'مورد أ'} and taps == 4, s['sd']['lines'])
    t.ok('تأكيد بصري كبير بعد الإضافة', pg.evaluate("$('okf')&&$('okf').classList.contains('on')"))
    t.ok('مورد الفاتورة يبقى للسطر التالي', S(pg)['sd']['off'] == 'مورد أ' and not pg.is_visible('#off'))

    # إجمالي السطر ⇒ السعر بدقة كاملة
    pg.click('#st_ig .icard >> nth=1'); pg.fill('#q', '3'); pg.dispatch_event('#q', 'input')
    t.ok('العدد يفتح خانة الإجمالي', not pg.is_disabled('#tt'))
    pg.fill('#tt', '10'); pg.dispatch_event('#tt', 'input')
    t.ok('الإجمالي 10 ÷ 3 ⇒ السعر 3.333', pg.input_value('#b') == '3.333', pg.input_value('#b'))
    pg.click('#sd_add'); pg.wait_for_timeout(150)
    l2 = S(pg)['sd']['lines'][1]
    t.ok('السعر المحفوظ دقيق (10/3) والإجمالي 10 بالضبط', abs(l2['b'] - 10 / 3) < 1e-12 and round(l2['q'] * l2['b'], 2) == 10, l2)
    t.ok('الإجمالي في الجدول قابل للضغط للتعديل', pg.locator('#sd_tbl button.te').count() == 2)
    pg.fill('#q', '2'); pg.dispatch_event('#q', 'input'); pg.fill('#tt', '1000.555'); pg.dispatch_event('#tt', 'input'); pg.dispatch_event('#tt', 'change')
    t.ok('تقريب الإجمالي المكتوب نصفاً للأعلى (1000.555 ⇒ 1000.56)', pg.input_value('#tt') == '1000.56', pg.input_value('#tt'))
    pg.evaluate("(()=>{['q','b','tt','item'].forEach(i=>$(i).value='');stTq('q')})()")

    # تعديل سطر بالإجمالي
    pg.click('#sd_tbl button.te >> nth=0'); pg.wait_for_timeout(100)
    t.ok('الضغط على الإجمالي يفتح التعديل على خانة الإجمالي', pg.evaluate("document.activeElement.id") == 'ed_t')
    pg.fill('#ed_t', '80'); pg.dispatch_event('#ed_t', 'input'); pg.evaluate('saveS(0)'); okm(pg, False); pg.wait_for_timeout(100)
    t.eq('تعديل الإجمالي 80 للعدد 10 ⇒ السعر 8', S(pg)['sd']['lines'][0]['b'], 8)

    # مورد مختلف لسطر واحد
    pg.click('#st_ofb'); t.ok('«مورد مختلف لهذا الصنف» يظهر الخانة', pg.is_visible('#off'))
    set_off(pg, 'مورد ب'); pg.fill('#item', 'خيار'); pg.fill('#q', '4'); pg.fill('#b', '2'); pg.evaluate('hideSug()'); pg.click('#sd_add'); okm(pg, False); pg.wait_for_timeout(150)
    s = S(pg)
    t.ok('السطر بمورده المختلف', s['sd']['lines'][-1]['off'] == 'مورد ب')

    # منع التكرار بالضغط المزدوج
    n0 = len(S(pg)['sd']['lines'])
    pg.click('#st_ig .icard >> nth=2'); pg.fill('#q', '1'); pg.fill('#b', '1')
    # نمنع إعادة الرسم لحظتها حتى تصل الضغطة الثانية لنفس الزر قبل الرسم (كما يحدث في الجوال البطيء)
    pg.evaluate('window.__r=render;render=()=>{}'); pg.dblclick('#sd_add'); pg.wait_for_timeout(500); pg.evaluate('render=window.__r;render()')
    t.eq('الضغط المزدوج يضيف سطراً واحداً', len(S(pg)['sd']['lines']), n0 + 1)

    # الحفظ والأرصدة كما هي
    pg.evaluate('saveStock()'); pg.click('#m button:has-text("تأكيد الحفظ")'); pg.wait_for_timeout(150)
    s = S(pg); new = [b for b in s['stock'] if b.get('id') and b['q'] in (10, 3, 4, 1) and b['bt'] > 10**12 and b['item'] != 'x']
    t.ok('الحفظ: أسطر الفاتورة في المخزون بالأسعار الدقيقة', any(abs(b['b'] - 10 / 3) < 1e-12 for b in s['stock']) and any(b['b'] == 8 and b['q'] == 10 for b in s['stock']))
    t.ok('رصيد المورد = oracle', pg.evaluate("acc('مورد أ','0','9').rem") == round(sum(b['q'] * b['b'] for b in s['stock'] if b['off'] == 'مورد أ' and not b.get('x')), 2))

    # XSS في أسماء الأزرار
    pg.evaluate(f"(()=>{{S.items.unshift({{n:{XSS!r},p:0,b:''}});S.offs.push({XSS!r});S.stock.push({{id:uid(),no:1,d:iso(new Date()),t:Date.now(),item:{XSS!r},off:{XSS!r},q:1,b:1,pi:999,bt:Date.now(),x:0}});save();go('sti')}})()")
    pg.wait_for_timeout(200)
    t.ok('XSS في أزرار المورد والصنف لا يُنفَّذ', not pg.evaluate('window.__x') and '&lt;img' in pg.evaluate("$('st_qk').innerHTML"))
    for w in (390, 360):
        pg.set_viewport_size({'width': w, 'height': 800}); go(pg, 'sti'); o = overflow(pg)
        t.ok(f'{w} فاتورة الاستلام بلا تجاوز', o['page'] <= 0, o)
        x = pg.evaluate("(()=>{const r=$('sd_add').getBoundingClientRect(),q=$('q').getBoundingClientRect();return[r.width,q.height]})()")
        t.ok(f'{w} زر + ≥ 56 والخانات ≥ 52', x[0] >= 55 and x[1] >= 51, x)
    t.ok('لا أخطاء JS', not errs, errs[:3])
    t.done()

run(main)
