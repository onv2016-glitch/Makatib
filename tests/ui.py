# الواجهة: كل شاشة بعرض 390 و360 بلا تجاوز، أقصى 3 تبويبات، منع التحديد بالضغط الطويل، جدول Excel، الاسم الموحّد
import json, re
from lib import *

SCREENS = ['home', 'h_ord', 'h_stk', 'ord', 'ordt', 'sti', 'sdy', 'vs', 'off', 'ob', 'log', 'fnd', 'cfg', 'set', 'sct', 'sme', 'sbk']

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
    # ---------- المرحلة 8: الترويسة والقوائم والتثبيت والدعم (التاجر الحر v80–v82) ----------
    pg = page(br); seed(pg); go(pg, 'home')
    t.ok('الترويسة: الإعدادات والتحديث يساراً والبحث يميناً', pg.is_visible('#h_set') and pg.is_visible('#h_rf') and pg.is_visible('#h_fnd'))
    t.ok('الإعدادات ليست بطاقة في الرئيسية (زر الترس فقط)', pg.evaluate("go('home',1);!document.querySelector('.tl[data-sec=\"set\"]')&&document.querySelectorAll('.hg .tl').length==6"))
    pg.click('#h_set'); pg.wait_for_timeout(150)
    t.ok('زر الترس يفتح الإعدادات', pg.evaluate("tab") == 'cfg'); pg.evaluate("go('home',1)")
    t.ok('شريط البحث في الرئيسية يفتح البحث', pg.is_visible('#h_srch') and (pg.click('#h_srch') or pg.evaluate('tab')) == 'fnd')
    go(pg, 'home'); t.ok('حقوق «عين للبرمجيات» أسفل الرئيسية', 'عين للبرمجيات' in pg.inner_text('#app'))
    pg.click('.tl[data-sec="stk"]'); pg.wait_for_timeout(100)
    t.ok('بلاطة فواتير الاستلام تفتح قائمتها', pg.evaluate('tab') == 'h_stk' and pg.evaluate("[...document.querySelectorAll('#hub_stk .hrow')].map(b=>b.dataset.k)") == ['sti', 'sdy'])
    pg.click('#hub_stk .hrow[data-k="sti"]'); pg.wait_for_timeout(100)
    t.ok('«إضافة فاتورة» تفتح الفاتورة، وزر «→ فواتير الاستلام» للرجوع', pg.evaluate('tab') == 'sti' and pg.is_visible('#nback') and 'فواتير الاستلام' in pg.inner_text('#nback'))
    pg.click('#nback'); pg.wait_for_timeout(100); t.ok('الرجوع للقائمة', pg.evaluate('tab') == 'h_stk')
    go(pg, 'h_ord'); pg.click('#hub_ord .hrow[data-k="ordn"]'); pg.wait_for_timeout(150)
    t.ok('«إضافة طلب» يفتح نموذج الطلب مباشرة', pg.evaluate('tab') == 'ord' and pg.evaluate('!!OD.ed'))
    pg.evaluate("OD.ed=null;go('home')")
    # التحديث: بلا اتصال، وعلى آخر نسخة
    pg.context.set_offline(True); pg.click('#h_rf'); pg.wait_for_timeout(300)
    t.ok('التحديث بدون اتصال: رسالة واضحة بلا إعادة تحميل', 'لا يوجد اتصال' in pg.inner_text('#t'))
    pg.context.set_offline(False); pg.evaluate('window.__nr=1'); pg.click('#h_rf'); pg.wait_for_timeout(1500)
    t.ok('التحديث على نفس النسخة: «أنت على آخر نسخة» ولا إعادة تحميل', 'آخر نسخة' in pg.inner_text('#t') and pg.evaluate('window.__nr') == 1, pg.inner_text('#t'))
    # التثبيت: ورقة من الأسفل بعد beforeinstallprompt، و«لاحقاً» تسكتها
    pg.evaluate("(()=>{const e=new Event('beforeinstallprompt');e.prompt=()=>{window.__ip=1};e.userChoice=Promise.resolve({outcome:'accepted'});dispatchEvent(e);go('home')})()"); pg.wait_for_timeout(1600)
    t.ok('ورقة «تثبيت التطبيق» تظهر على الرئيسية', pg.is_visible('#inst') and pg.is_visible('#inst_go'))
    pg.click('#inst_later'); t.ok('«لاحقاً» تخفيها وتسكتها', not pg.is_visible('#inst') and pg.evaluate("!!localStorage.getItem('mk_inst_snz')"))
    go(pg, 'cfg'); t.ok('الإعدادات: «تثبيت التطبيق» و«تواصل معنا»', pg.is_visible('#cfg_inst') and pg.is_visible('#ct_wa'))
    href = pg.get_attribute('#ct_wa', 'href')
    t.ok('رابط الدعم: واتساب برسالة فيها النسخة فقط (لا إيميل)', href.startswith('https://wa.me/') and 'حسبة' in __import__('urllib.parse').parse.unquote(href) and '@' not in __import__('urllib.parse').parse.unquote(href))
    pg.click('#cfg_inst'); pg.click('#inst_go'); pg.wait_for_timeout(300)
    t.ok('زر التثبيت يستدعي نافذة المتصفح', pg.evaluate('window.__ip') == 1)
    for w in (390, 360):
        pg.set_viewport_size({'width': w, 'height': 800})
        for k in ('home', 'h_ord', 'h_stk', 'cfg'):
            go(pg, k); o = overflow(pg); t.ok(f'{w} {k}: بلا تجاوز والترويسة سطر واحد أو اثنان', o['page'] <= 0 and pg.evaluate("$('hd').offsetHeight") <= 110, [o, pg.evaluate("$('hd').offsetHeight")])
    t.done()

run(main)
