# كشف PDF لجميع الموردين (منقول من Tajer t73 قسم 8 ومكيّف) + PDF الطلب.
# لا يمكن تنزيل مكتبة PDF هنا، فنفحص المستند HTML الذي يُمرَّر لـ makePdf (نفس آلية Tajer).
import json
from lib import *

def vis(pg, s):
    return pg.evaluate("s=>{const e=document.querySelector(s);return !!e&&getComputedStyle(e).display!='none'&&e.getClientRects().length>0}", s)

SEED = """(()=>{S.offs=['مورد أ','مورد ب','مورد صفري','مورد مسدد','مورد <b>x</b>'];const td=iso(new Date());
  const inv=(d,off,L)=>{S.sd.d=d;S.sd.tm='';S.sd.lines=L.map(([item,q,b])=>({item,off,q,b}));saveStock2()};
  inv('2026-01-10','مورد أ',[['طماطم',10,5],['خيار',4,2.5]]);inv(td,'مورد أ',[['بصل',3,7]]);inv('2026-03-02','مورد ب',[['ثوم',2,40]]);
  inv('2026-02-01','مورد مسدد',[['كوسه',5,10]]);inv('2026-02-01','مورد <b>x</b>',[['جزر',1,1]]);
  S.vch.push({id:uid(),k:'s',no:S.n.s++,d:'2026-02-05',w:'مورد مسدد',a:50,m:'cash',ref:'',note:'',by:'',ph:'',r:0});
  S.vch.push({id:uid(),k:'s',no:S.n.s++,d:td,w:'مورد أ',a:20,m:'bank',ref:'',note:'',by:'',ph:'',r:0});
  S.ob.push({id:uid(),t:'off',n:'مورد ب',a:300,d:'2025-12-31',note:'',by:'',bt:Date.now()});save()})()"""

def main(br):
    t = T('pdf'); errs = []; pg = page(br, errs=errs); pg.evaluate(SEED)
    pg.evaluate("sel=null;go('off')"); pg.wait_for_timeout(80)
    t.ok('زر «كشف PDF لجميع الموردين» في قائمة الكشوف', vis(pg, '#st_all') and 'جميع الموردين' in pg.inner_text('#st_all'))
    D = pg.evaluate("stAllData('0','9')")
    home = pg.evaluate("offNames().reduce((s,n)=>s+acc(n,'0','9').rem,0)")
    t.eq('مجموع الأرصدة الختامية = إجمالي الكشوف', D['T']['rem'], home)
    t.ok('إجمالي المتبقي في رأس الكشوف = نفس الرقم', pg.evaluate(f"f({home})") in pg.inner_text('#app'))
    bad = pg.evaluate("""(()=>{const b=[];for(const[a,z]of[['0','9'],[rToday().slice(0,8)+'01',rToday()],['2026-01-01','2026-02-28']]){const D=stAllData(a,z);D.P.forEach(x=>{const c=acc(x.n,a,z);if(Math.abs(c.rem-x.rem)>0.005||Math.abs(c.open-x.open)>0.005)b.push([a,x.n,c.rem,x.rem])})}return b})()""")
    t.ok('رصيد كل مورد (السابق والختامي) = acc لنفس الفترة (3 فترات)', not bad, bad)
    ns = [x['n'] for x in D['P']]
    t.ok('المورد الصفري بلا حركات محذوف، وذو الحركات (المسدد) باقٍ', 'مورد صفري' not in ns and 'مورد مسدد' in ns, ns)
    t.ok('«مورد مسدد» رصيده صفر وله حركات', abs(pg.evaluate("acc('مورد مسدد','0','9').rem")) < 0.005)
    x = [p for p in D['P'] if p['n'] == 'مورد أ'][0]
    t.ok('مدين = المدفوع ودائن = الفواتير للمورد', abs(x['dr'] - 20) < .005 and abs(x['cr'] - (50 + 10 + 21)) < .005, x)
    pg.evaluate("sel='مورد أ';pt='year';po=0;render()"); pt = pg.inner_text('#app')
    t.ok('رصيد «مورد أ» في الكشف الجماعي = ما يعرضه كشفه الفردي', pg.evaluate(f"f({x['rem']})") in pt)
    pg.evaluate("sel=null;render()"); pg.click('#st_all'); pg.wait_for_timeout(80)
    t.ok('النافذة: الفترة (الكل/هذا الشهر/الشهر الماضي/من-إلى) والنوع وزر «إنشاء PDF»',
         pg.evaluate("[...$('sta_p').options].map(o=>o.value).join()") == 'all,m,pm,c' and pg.evaluate("[...document.querySelectorAll('#sta_k button')].map(b=>b.innerText.trim()).join()") == 'مجمّع,تفصيلي' and vis(pg, '#sta_go'))
    pg.select_option('#sta_p', 'c'); t.ok('«من تاريخ إلى تاريخ» يُظهر الحقلين', vis(pg, '#sta_a') and vis(pg, '#sta_z'))
    rg = pg.evaluate("(()=>{const o=Object.assign({},STA),r={};for(const k of['all','m','pm']){STA.p=k;r[k]=stAllRng()}STA.p='c';STA.a='2026-12-09';STA.z='2026-12-01';r.c=stAllRng();Object.assign(STA,o);return r})()")
    td = pg.evaluate('rToday()'); pm = rg['pm']
    t.ok('حساب الفترات', rg['all'] == ['0', '9'] and rg['m'] == [td[:8] + '01', td] and pm[0][8:] == '01' and pm[1] < td[:8] + '01' and pm[0][:7] != td[:7] and rg['c'] == ['2026-12-01', '2026-12-09'], rg)
    pg.fill('#sta_a', '2026-05-01'); pg.fill('#sta_z', '2026-04-01'); pg.click('#sta_go'); pg.wait_for_timeout(40)
    t.ok('فترة مقلوبة تُرفض', vis(pg, '#sta_go'))
    pg.evaluate("$('m').style.display='none';STA.p='all'")
    before = pg.evaluate("JSON.stringify(S)") + pg.evaluate("localStorage.getItem('makatib_v1')")
    pg.evaluate("window.__pdf=[];window.makePdf=(h,n,d,c)=>window.__pdf.push({h,n,d,c});0")
    for kk in ['sum', 'det']:
        pg.evaluate(f"STA.p='all';STA.k='{kk}';stAllAsk()"); pg.wait_for_timeout(40); pg.click('#sta_go'); pg.wait_for_timeout(40)
    P = pg.evaluate('__pdf')
    t.ok('«إنشاء PDF» يمرّر المستند لـ makePdf (واتساب/تنزيل) للنوعين', len(P) == 2 and all('جميع الموردين' in p['c'] for p in P) and P[0]['n'] == 'statement-all-suppliers-sum', [p['n'] for p in P])
    sm = P[0]['h']
    t.ok('المجمّع: رأس الأعمدة + سطر لكل مورد + الإجمالي', all(w in sm for w in ['الرصيد قبل الفترة', 'مدين (مدفوع)', 'دائن (فواتير)', 'الرصيد الختامي', 'إجمالي الرصيد الختامي']) and sm.count('data-n=') == len(D['P']), sm[:200])
    ref = pg.evaluate("mkDoc('كشف حساب','',rToday(),'',null,{}).slice(0,200)")
    t.ok('المستند بنفس قالب الكشوف (mkDoc) وbuildPdf يرسم RTL', sm[:40] == ref[:40] and pg.evaluate("buildPdf.toString().includes('direction:rtl')"))
    dt = P[1]['h']
    t.ok('التفصيلي: لكل مورد عنوان + رصيد سابق + حركات + رصيد ختامي', dt.count('class="sta_h"') == len(D['P']) and dt.count('sta_e') >= len(D['P']) and 'رصيد سابق' in dt and 'م-1' in dt, dt[:200])
    t.ok('التفصيلي: عنوان المورد ورصيده السابق لا يُقطعان (data-kn) وbuildPdf يستثنيهما', 'data-kn' in dt and pg.evaluate("buildPdf.toString().includes('tr:not([data-kn])')"))
    t.ok('لا تكرار «رصيد افتتاحي · رصيد افتتاحي»', 'رصيد افتتاحي · رصيد افتتاحي' not in dt and 'رصيد افتتاحي' in dt)
    cut = pg.evaluate("""(()=>{const w=document.createElement('div');w.style.cssText='position:absolute;left:-9999px;width:780px';w.innerHTML=stAllHtml('0','9','det').html;document.body.append(w);
      const B=[...w.querySelectorAll('tr:not([data-kn])')].map(r=>r.getAttribute('class')||'');const K=w.querySelectorAll('tr[data-kn]').length;w.remove();return{k:K,anyH:B.includes('sta_h')}})()""")
    t.ok('نقاط القطع لا تشمل عناوين الموردين', cut['k'] > 0 and not cut['anyH'], cut)
    t.ok('اسم مورد فيه HTML يظهر نصاً في المستند', '&lt;b&gt;x&lt;/b&gt;' in sm and '<b>x</b>' not in sm)
    e = pg.evaluate("(()=>{const o=S;S=JSON.parse(JSON.stringify(S));S.stock=[];S.vch=[];S.ob=[];const h=stAllHtml('0','9','sum').html;S=o;return h})()")
    t.ok('لا أرصدة ولا حركات: رسالة واضحة', 'لا توجد أرصدة ولا حركات في هذه الفترة' in e)
    after = pg.evaluate("JSON.stringify(S)") + pg.evaluate("localStorage.getItem('makatib_v1')")
    t.ok('الكشف الجماعي قراءة فقط: لا يتغير S ولا التخزين', before == after)
    t.ok('Excel الحالي باقٍ', pg.evaluate("(()=>{sel=null;go('off');return [...document.querySelectorAll('#app button')].some(b=>b.innerText.includes('Excel'))})()"))
    pg.evaluate("SY.on=1;SY.role='dallal';__pdf=[];stAllAsk()"); pg.wait_for_timeout(40)
    t.ok('الموظف: الكشف الجماعي مرفوض', not vis(pg, '#sta_go'))
    pg.evaluate("SY.on=1;SY.role='accountant';stAllAsk()"); pg.wait_for_timeout(40)
    t.ok('المحاسب: الكشف الجماعي متاح (قراءة وتصدير)', vis(pg, '#sta_go'))
    pg.evaluate("$('m').style.display='none';SY.on=0;SY.role='owner'")

    # PDF الطلب
    pg.evaluate("S.me.name='محل التجربة';S.ord.push({id:5001,d:'2026-12-01',off:'مورد <img src=x onerror=window.__x=1>',st:'n',L:[{item:'طماطم',q:12,a:9},{item:'خيار <b>y</b>',q:3}],note:'قبل <i>الفجر</i>',bt:1,x:0});save();__pdf=[];go('ord')")
    pg.wait_for_timeout(60)
    t.ok('زرا «إرسال نص» و«إرسال PDF» في بطاقة الطلب', vis(pg, '#ow_5001') and vis(pg, '#op_5001'))
    pg.click('#op_5001'); pg.wait_for_timeout(40); P = pg.evaluate('__pdf')
    h = P[0]['h'] if P else ''
    t.ok('PDF الطلب يُرسَل مباشرة (مشاركة/واتساب) ومعه النص كتعليق', len(P) == 1 and P[0]['d'] is True and P[0]['n'].startswith('order-') and 'إلى المورد:' in P[0]['c'], P)
    t.ok('PDF الطلب: العنوان والمورد والتاريخ والأصناف بالعدد المطلوب', 'طلب أصناف' in h and 'العدد المطلوب' in h and '2026-12-01' in h and '>12<' in h and '>3<' in h and 'طماطم' in h)
    t.ok('PDF الطلب بلا «المتوفر» ولا أسعار', '>9<' not in h and 'متوفر' not in h and 'السعر' not in h)
    t.ok('PDF الطلب: النصوص بالهروب (XSS)', '&lt;img' in h and '<img src=x' not in h and '&lt;b&gt;y&lt;/b&gt;' in h and '&lt;i&gt;' in h)
    t.ok('PDF الطلب بنفس قالب المستندات (mkDoc)', h[:40] == ref[:40])
    pg.evaluate("SY.on=1;SY.role='accountant';render()"); pg.wait_for_timeout(40)
    t.ok('المحاسب يرى «إرسال PDF» (تصدير)', vis(pg, '#op_5001'))
    t.ok('لا تنفيذ لـ XSS', not pg.evaluate('!!window.__x'))
    t.ok('لا أخطاء JS', not errs, errs[:3])
    t.done()

run(main)
