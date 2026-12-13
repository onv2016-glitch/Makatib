# الواجهة: كل شاشة بعرض 390 و360 بلا تجاوز، أقصى 3 تبويبات، منع التحديد بالضغط الطويل، جدول Excel، الاسم الموحّد
import json, re
from lib import *

SCREENS = ['home', 'ord', 'ordt', 'sti', 'sdy', 'vs', 'off', 'ob', 'log', 'fnd', 'cfg', 'set', 'sct', 'sme', 'sbk']

def seed(pg):
    pg.evaluate('''()=>{const P=['مورد بإسم طويل جداً جداً للتجربة على الشاشات الصغيرة','مورد 2'];
      P.forEach(p=>S.offs.push(p));S.sd.d=iso(new Date());
      S.sd.lines=[{item:'طماط كبير جداً بإسم طويل',off:P[0],q:12345.75,b:98765.25},{item:'خيار',off:P[1],q:3,b:0,pp:1},{item:'كوسه',off:P[1],q:0,b:4,pq:1}];saveStock2();
      S.vch.push({id:uid(),k:'s',no:S.n.s++,d:iso(new Date()),w:P[0],a:123456.5,m:'bank',ref:'123',note:'',by:'',ph:'',r:0});
      S.ord.push({id:1,d:rToday(),off:P[0],st:'n',L:[{item:'طماط كبير جداً بإسم طويل جداً للتجربة',q:12345.75,a:9999.5},{item:'خيار',q:3}],note:'ملاحظة طويلة جداً جداً للتجربة على الشاشات الصغيرة',bt:1,x:0});
      S.sd.lines=[{item:'طماط',off:P[0],q:5,b:7},{item:'بصل أحمر بإسم طويل',off:P[1],q:1500,b:12345.5,pp:0}];save()}''')

def main(br):
    t = T('ui')
    for w in (390, 360):
        errs = []; pg = page(br, w=w, errs=errs); seed(pg)
        for s in SCREENS:
            go(pg, s); o = overflow(pg)
            t.ok(f'{w} {s}: بلا تجاوز للعرض', o['page'] <= 0, o); t.ok(f'{w} {s}: أقصى 3 تبويبات', o['tabs'] <= 3 and o['nav'] <= 0, o)
        pg.evaluate('()=>{go("off");sel=S.offs[0];render()}'); o = overflow(pg); t.ok(f'{w} كشف مورد بلا تجاوز', o['page'] <= 0, o)
        for m in ('all', 'det'):
            x = pg.evaluate('m=>{STM=m;render();return[...document.querySelectorAll(".xt-w")].map(e=>[e.scrollWidth,e.clientWidth])}', m)
            t.ok(f'{w} كشف {m}: جدول Excel بلا تمرير أفقي', x and all(a <= b for a, b in x), x)
        pg.evaluate('()=>{STM="all"}')
        pg.evaluate('()=>{go("sdy");DYD=S.stock[0].d;render()}'); o = overflow(pg); t.ok(f'{w} تفاصيل اليوم بلا تجاوز', o['page'] <= 0, o)
        pg.evaluate('()=>{DYD="";go("sti")}')
        x = pg.evaluate('()=>{const e=document.querySelector("#sd_tbl")&&document.querySelector(".xt-w");return e?[e.scrollWidth,e.clientWidth]:null}')
        t.ok(f'{w} جدول الفاتورة بلا تمرير أفقي', x and x[0] <= x[1], x)
        t.ok(f'{w} لا أخطاء JS', not errs, errs[:3]); pg.context.close()

    pg = page(br); seed(pg); go(pg, 'sti')
    # جدول Excel لأسطر فاتورة الاستلام
    t.ok('جدول Excel للأسطر', pg.locator('#sd_tbl.xt').count() == 1)
    if pg.locator('#sd_tbl').count():
        th = [x.strip() for x in pg.locator('#sd_tbl thead th').all_inner_texts()]
        t.ok('أعمدة الجدول', th[:5] == ['#', 'الصنف', 'العدد', 'سعر الوحدة', 'الإجمالي'], th)
        t.eq('أسطر غير محفوظة', pg.locator('#sd_tbl tbody tr.uns').count(), 2)
        t.ok('علامة «لم تُحفظ بعد»', 'لم تُحفظ بعد' in pg.inner_text('#sd_tbl'))
        t.ok('صف الإجمالي ثابت', pg.locator('#sd_tbl tfoot').count() == 1 and '2 صنف' in pg.inner_text('#sd_tbl tfoot'))
        t.ok('قلم التعديل والحذف', pg.locator('#sd_tbl .ia button').count() == 4)
        pg.click('#sd_tbl .ia .ie >> nth=0'); t.ok('القلم يفتح تعديل السطر', pg.is_visible('#ed_q')); pg.evaluate('$("m").style.display="none"')
    # منع التحديد بالضغط الطويل خارج الحقول
    us = pg.evaluate('''()=>{const g=(e,p)=>getComputedStyle(e).getPropertyValue(p);const i=document.querySelector('#app input');
      return {body:g(document.body,'user-select'),call:g(document.body,'-webkit-touch-callout'),inp:i?g(i,'user-select'):'?'}}''')
    t.ok('منع التحديد في الصفحة', us['body'] == 'none', us); t.ok('الحقول قابلة للتحديد', us['inp'] in ('text', 'auto'), us)
    pg.fill('#item', 'نص'); t.ok('الكتابة في الحقل تعمل', pg.input_value('#item') == 'نص')
    # الاسم الموحّد «حسبة الموردين»
    html = open(ROOT + '/index.html', encoding='utf-8').read(); man = json.load(open(ROOT + '/manifest.json', encoding='utf-8'))
    t.ok('اسم manifest', man['name'] == 'حسبة الموردين' and man['short_name'] == 'حسبة الموردين', man['name'])
    t.ok('لا «المكاتب/مكتب» في النصوص', not re.search('مكاتب|مكتب|دلال', html + json.dumps(man, ensure_ascii=False)))
    t.ok('عنوان الرئيسية', 'حسبة الموردين' in pg.evaluate('()=>{go("home");return $("hd").innerText}'))
    go(pg, 'vs'); tt = pg.evaluate('()=>$("hd").innerText+" | "+$("app").innerText'); t.ok('عنوان شاشة السند «سند دفع للمورد» ولا «قبض»', 'سند دفع للمورد' in tt and 'القبض' not in tt and 'العميل' not in tt, tt[:120])
    t.done()

run(main)
