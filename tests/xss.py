# حقن نصوص خبيثة في كل الحقول النصية ثم المرور على كل الشاشات: المتوقع HITS []
from lib import *

P = ['<img src=x onerror="window.__x=(window.__x||0)+1">', '"><svg onload="window.__x=1">', "';window.__x=1;//", '</script><script>window.__x=1</script>', '${window.__x=1}']

def main(br):
    t = T('xss'); errs = []
    pg = page(br, errs=errs)
    pg.evaluate('''P=>{S.me={name:P[0],ph:P[1],ad:P[2]};P.forEach((p,i)=>{S.offs.push(p);S.items.push({n:p,p:0,b:''})});
      P.forEach((p,i)=>{S.sd.d=iso(new Date());S.sd.lines=[{item:P[(i+1)%P.length],off:p,q:2,b:3},{item:p,off:p,q:1,b:0,pp:1}];saveStock2()});
      P.forEach((p,i)=>S.vch.push({id:uid(),k:'s',no:S.n.s++,d:iso(new Date()),w:p,a:1,m:'bank',ref:P[(i+2)%P.length],note:p,by:p,ph:p,r:0}));
      P.forEach((p,i)=>S.ob.push({id:uid(),t:'off',n:p,a:5,d:'2026-01-01',note:p,by:p,bt:Date.now()}));
      S.sd.off=P[0];S.sd.lines=[{item:P[1],off:P[0],q:1,b:1}];P.forEach(p=>lg('add',p));
      P.forEach((p,i)=>S.ord.push({id:7000+i,d:rToday(),off:p,st:'n',L:[{item:p,q:3,a:P[(i+1)%P.length]},{item:P[(i+2)%P.length],q:2}],note:p,bt:i,x:0}));save()}''', P)
    hits = []
    def chk(where):
        x = pg.evaluate('()=>[window.__x||0,document.querySelectorAll("img[src=x],#app svg[onload],#m svg[onload]").length]')
        if x[0] or x[1]: hits.append((where, x))
    tabs = pg.evaluate('Object.keys(viewMap())')
    for tb in tabs:
        go(pg, tb); pg.wait_for_timeout(30); chk(tb)
    d = pg.evaluate('S.stock[0].d')
    for n in range(len(P)):
        pg.evaluate('i=>{go("off");sel=S.offs[S.offs.length-5+i];render()}', n); chk('كشف ' + str(n))
    pg.evaluate('d=>{go("sdy");DYD=d;render()}', d); chk('اليوم')
    pg.evaluate('()=>{DYD="";go("sti")}')
    pg.evaluate('()=>{go("ord");ordEdit(7000)}'); chk('تعديل طلب'); pg.evaluate('()=>{OD.ed=null;ordRcv(7001)}'); chk('تحويل طلب'); pg.evaluate('$("m").style.display="none"')
    pg.evaluate('()=>{S.sd.lines=[];go("ord");ordNew();OD.ed.off=S.offs[S.offs.length-1];OD.ed.L=[{item:"x",q:1}];render();ordSave()}'); chk('مورد جديد من طلب'); pg.evaluate('$("m").style.display="none"')
    pg.evaluate('()=>{DYD="";go("sti")}')
    pg.evaluate('()=>ivEdit(S.stock[0].pi)'); chk('تعديل فاتورة'); pg.evaluate('$("m").style.display="none"')
    pg.evaluate('()=>editS(0)'); chk('تعديل سطر'); pg.evaluate('$("m").style.display="none"')
    pg.evaluate('()=>vEdit(S.vch[0].id)'); chk('تعديل سند'); pg.evaluate('$("m").style.display="none"')
    pg.evaluate('()=>obEdit(S.ob[0].id)'); chk('تعديل افتتاحي'); pg.evaluate('$("m").style.display="none"')
    for pi in pg.evaluate('[...new Set(S.stock.map(b=>b.pi))]'):
        pg.evaluate('pi=>{const x=stDoc(pi);const w=document.createElement("div");w.id="xdoc";w.innerHTML=x.html;document.body.appendChild(w)}', pi); chk('مستند ' + str(pi)); pg.evaluate('$("xdoc").remove()')
    pg.evaluate('d=>{const x=dayDoc(d);const w=document.createElement("div");w.id="xdoc";w.innerHTML=x.html;document.body.appendChild(w)}', d); chk('مستند اليوم'); pg.evaluate('$("xdoc").remove()')
    pg.evaluate('()=>{go("fnd");const q=document.getElementById("fq");if(q){q.value="x";q.dispatchEvent(new Event("input"))}}'); chk('بحث')
    print('HITS', hits)
    t.ok('لا حقن', not hits, hits); t.ok('لا أخطاء JS', not errs, errs[:3])
    t.done()

run(main)
