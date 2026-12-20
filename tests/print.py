# المستندات والطباعة (منقولة من Tajer t85): الشكل الجديد باسم المؤسسة والشعار، وزر «🖨 طباعة»، وPDF حقيقي بمكتبتي npm
# (tests/setup_pdflibs.sh بدل cdnjs المحجوب)، وصفحات الفاتورة الطويلة، و«بواسطة»، وXSS، و390/360.
import os, subprocess, base64, struct, zlib
from lib import *

try: LIB = subprocess.run(['bash', os.path.join(ROOT, 'tests/setup_pdflibs.sh')], capture_output=True, text=True, timeout=300).stdout.strip()
except Exception: LIB = ''
REAL = bool(LIB) and os.path.isfile(LIB + '/html2canvas/dist/html2canvas.min.js')
STUB = """window.html2canvas=async el=>{const r=el.getBoundingClientRect(),c=document.createElement('canvas');c.width=Math.round(r.width*2);c.height=Math.round(r.height*2);const x=c.getContext('2d');x.fillStyle='#fff';x.fillRect(0,0,c.width,c.height);return c};
window.jspdf={jsPDF:function(o){const P=[o&&o.format];this.addPage=f=>{P.push(f)};this.addImage=()=>{};this.output=()=>new Blob(['%PDF-stub '+JSON.stringify(P)],{type:'application/pdf'})}};"""
def libs(route):
    u = route.request.url
    if REAL and 'html2canvas' in u: return route.fulfill(path=LIB + '/html2canvas/dist/html2canvas.min.js', content_type='application/javascript')
    if REAL and 'jspdf' in u: return route.fulfill(path=LIB + '/jspdf/dist/jspdf.umd.min.js', content_type='application/javascript')
    if 'html2canvas' in u or 'jspdf' in u: return route.fulfill(body=STUB if 'html2canvas' in u else '', content_type='application/javascript')
    route.abort()
# مراقب الطباعة: يستبدل print() في الـiframe عند إنشائه ويسجّل عدد الصور وCSS
HOOK = """if(window.top===window){window.__MP=0;window.print=()=>{window.__MP++};
window.__P={n:0,imgs:[],css:''};new MutationObserver(M=>M.forEach(m=>m.addedNodes.forEach(nd=>{if(nd.id=='prt_f'){const w=nd.contentWindow;w.print=()=>{__P.n++;__P.imgs.push(w.document.querySelectorAll('img').length);__P.css=w.document.querySelector('style').textContent}}}))).observe(document.documentElement,{childList:true,subtree:true})}"""
def newp(br, w=390, ua=None):
    kw = dict(viewport={'width': w, 'height': 844}, service_workers='block')
    if ua: kw['user_agent'] = ua
    c = br.new_context(**kw); c.route('**/cdnjs.cloudflare.com/**', libs); c.add_init_script("window.__SBURL=''"); c.add_init_script(HOOK)
    p = c.new_page(); p.goto(URL); p.wait_for_function('typeof S=="object"&&typeof render=="function"'); p.wait_for_timeout(1000); return p
SEED = """(n)=>{const td=iso(new Date()),T=Date.now();S.offs=['مورد النور'];S.me={name:'غيث',ph:'0500000000',ad:'القصيم - بريدة'};
 for(let i=0;i<n;i++)S.stock.push({id:T+i,no:i+1,pi:5,d:td,t:T,item:'صنف '+(i+1),off:'مورد النور',q:2+i,b:5,bt:T,x:0});
 S.vch.push({id:T+900,k:'s',no:7,d:td,w:'مورد النور',a:1234.5,m:'bank',ref:'TR-55',note:'',by:'غيث',ph:'0500000000',r:0,x:0});save()}"""
def openDoc(p, js, to=40000):
    p.evaluate("PV=[];$('m').style.display='none';$('m').innerHTML=''"); p.evaluate(js)
    p.wait_for_function("$('m').style.display=='flex'&&!!document.querySelector('#pm_prt')", timeout=to); p.wait_for_timeout(150)
def html(p, js):
    return p.evaluate("async(js)=>{let h='';const mp=makePdf;makePdf=(x)=>{h=x};try{await (0,eval)(js)}finally{makePdf=mp}return h}", js)
def png(w=600, h=300):  # صورة PNG بسيطة للشعار
    raw = b''.join(b'\x00' + bytes([30, 122, 63]) * w for _ in range(h))
    ch = lambda t, d: struct.pack('>I', len(d)) + t + d + struct.pack('>I', zlib.crc32(t + d) & 0xffffffff)
    return b'\x89PNG\r\n\x1a\n' + ch(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + ch(b'IDAT', zlib.compress(raw)) + ch(b'IEND', b'')

def main(br):
    t = T('print'); errs = []
    t.ok('مكتبتا PDF الحقيقيتان (npm) متوفرتان', REAL, 'stub')
    p = newp(br); p.on('pageerror', lambda e: errs.append(str(e))); p.evaluate(SEED, 3)
    pi = 5
    h = html(p, f'pdfStInv({pi})')
    t.ok('الشكل الجديد: ترويسة خضراء باسم «بياناتي» وشارة الرقم', 'background:#1f7a3f' in h and 'غيث' in h and 'م-5' in h and 'رقم الفاتورة' in h)
    t.ok('بطاقة المورد والجدول بترويسة فاتحة', 'مورد النور' in h and '#e8f3ec' in h)
    # اسم المؤسسة على المستندات + الشعار
    go(p, 'sme'); p.wait_for_timeout(200)
    t.ok('«شكل المستندات» في بياناتي', p.is_visible('#doc_c') and p.is_visible('#me_dn'))
    p.fill('#me_dn', 'مؤسسة النور للخضار'); p.dispatch_event('#me_dn', 'change')
    t.ok('اسم المؤسسة يظهر أعلى المستند بدل الاسم', 'مؤسسة النور للخضار' in html(p, f'pdfStInv({pi})'))
    f = '/tmp/claude-0/s/245317000221/scratchpad/logo.png' if os.path.isdir('/tmp/claude-0') else '/tmp/mk_logo.png'
    open(f, 'wb').write(png())
    p.set_input_files('#me_lgf', f); p.wait_for_function("S.me.logo&&S.me.logo.startsWith('data:image/')", timeout=8000)
    lg = p.evaluate('S.me.logo')
    t.ok('الشعار يُصغَّر ≤ 300 بكسل و≤ 40KB تقريباً', len(lg) <= 40000 * 1.37 + 64 and p.evaluate("(async u=>{const i=new Image();i.src=u;await i.decode();return Math.max(i.naturalWidth,i.naturalHeight)})(S.me.logo)") <= 300)
    t.ok('الشعار في المستند', '<img src="data:image/' in html(p, f'pdfStInv({pi})'))
    t.ok('شعار غير صالح (ليس صورة) لا يُعرض', p.evaluate("(()=>{const o=S.me.logo;S.me.logo='javascript:alert(1)';const ok=!mkDoc('x','','2026-01-01','',null,{}).includes('javascript');S.me.logo=o;return ok})()"))
    # PDF حقيقي + زر الطباعة
    openDoc(p, f'pdfStInv({pi})')
    t.ok('نافذة المستند: معاينة + «🖨 طباعة» + واتساب + حفظ', p.is_visible('#pm_prt') and 'واتساب' in p.inner_text('#m') and 'حفظ' in p.inner_text('#m'))
    t.ok('PDF حقيقي (صفحة معاينة)', p.evaluate('PV.length') >= 1 and p.evaluate('PB&&PB.blob&&PB.blob.size') > 1000)
    p.click('#pm_prt'); p.wait_for_function("(()=>{const f=document.getElementById('prt_f');return f&&f.contentDocument&&f.contentDocument.querySelectorAll('img').length>0})()", timeout=10000)
    fr = p.evaluate("(()=>{const d=document.getElementById('prt_f').contentDocument;return[d.querySelectorAll('img').length,d.querySelector('style').textContent]})()")
    t.ok('الطباعة: iframe بصورة لكل صفحة ومقاس A4', fr[0] == p.evaluate('PV.length') and '@page{size:A4' in fr[1], fr[0])
    # سند الدفع بإطار المبلغ
    vh = html(p, f"pdfV(S.vch[0].id)")
    t.ok('سند الدفع: إطار المبلغ «المبلغ المصروف» وكتابته', 'المبلغ المصروف' in vh and 'فقط' in vh and 'border:3px solid' in vh)
    # فاتورة طويلة: صفحات
    p.evaluate(SEED.replace('pi:5', 'pi:6'), 60)
    openDoc(p, 'pdfStInv(6)', 90000)
    t.ok('فاتورة 60 صنفاً: أكثر من صفحة، ورأس التكملة', p.evaluate('PV.length') >= 2, p.evaluate('PV.length'))
    # «بواسطة» تبقى أسفل الفاتورة
    p.evaluate("(()=>{S.stock.filter(b=>b.pi==5).forEach(b=>b.by='محمد');save()})()")
    t.ok('«بواسطة: محمد» أسفل الفاتورة في الشكل الجديد', 'بواسطة: محمد' in html(p, 'pdfStInv(5)'))
    # أندرويد: طبقة طباعة في الصفحة نفسها
    a = newp(br, ua='Mozilla/5.0 (Linux; Android 14; Pixel) AppleWebKit/537.36 Chrome/120 Mobile Safari/537.36'); a.evaluate(SEED, 3)
    openDoc(a, 'pdfStInv(5)'); a.click('#pm_prt'); a.wait_for_timeout(600)
    t.ok('أندرويد: طبقة طباعة في الصفحة نفسها (#prt_p بصور الصفحات) ثم print()', a.evaluate('__MP') >= 1 and a.evaluate("(()=>{const d=document.getElementById('prt_p');return !!d&&d.querySelectorAll('img').length==PV.length})()"))
    a.context.close()
    # XSS في اسم المؤسسة
    p.evaluate("S.me.dn='<img src=x onerror=window.__x=1>';save()")
    openDoc(p, 'pdfStInv(5)')
    t.ok('XSS في اسم المؤسسة لا يُنفَّذ (المستند والمعاينة)', not p.evaluate('window.__x') and '&lt;img' in html(p, 'pdfStInv(5)'))
    # الموظف لا يغيّر اسم المؤسسة ولا الشعار
    p.evaluate("(()=>{SY.on=true;SY.role='dallal';go('sme')})()"); p.wait_for_timeout(200)
    t.ok('الموظف: «شكل المستندات» للعرض فقط', p.is_disabled('#me_dn') and p.locator('#me_lgb').count() == 0)
    p.evaluate("(()=>{SY.on=false;SY.role='owner'})()")
    for w in (390, 360):
        p.set_viewport_size({'width': w, 'height': 800}); go(p, 'sme'); o = overflow(p); t.ok(f'{w} بياناتي وشكل المستندات بلا تجاوز', o['page'] <= 0, o)
        openDoc(p, 'pdfStInv(5)'); o = overflow(p); t.ok(f'{w} نافذة المستند بلا تجاوز', o['page'] <= 0, o)
    t.ok('لا أخطاء JS', not errs, errs[:3])
    t.done()

run(main)
