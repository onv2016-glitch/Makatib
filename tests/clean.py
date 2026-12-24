# تنظيف بيانات التجربة (db/supabase_patch_v31.sql ثم db/clean_v31.sql) مع أجهزة عليها نسخة قديمة، بالتطبيق الحقيقي:
# الأجهزة لا ترجّع البيانات الممسوحة، والترقيم يبدأ من م-1 وص-001. على الخادم الوهمي فقط (tests/sb_up.sh).
import os, subprocess
from lib import *

SB = os.environ.get('MK_SB', 'http://127.0.0.1:54400')
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PSQL = ['psql', '-h', os.environ.get('PGHOST', '/tmp/pg'), '-p', os.environ.get('PGPORT', '54329'), '-U', os.environ.get('PGUSER', 'postgres'), '-d', 'mk_s', '-X', '-At']
def sql(q):
    r = subprocess.run(PSQL + ['-c', q], capture_output=True, text=True); return (r.stdout.strip() + r.stderr.strip())
def sqlf(f):
    r = subprocess.run(PSQL + ['-v', 'ON_ERROR_STOP=1', '-f', os.path.join(ROOT, f)], capture_output=True, text=True); return r.returncode, r.stdout + r.stderr
def wait(p, js, ms=12000):
    try: p.wait_for_function(js, timeout=ms); return True
    except Exception: return False
def synced(p): return wait(p, "SY.on&&!SY.busy&&syPend()==0")
def login(p, em, pw='123456'):
    p.fill('#au_e', em); p.fill('#au_p', pw); p.click('#au_b'); p.wait_for_timeout(1800)
def inv(p, off):
    p.evaluate("o=>{S.sd={d:iso(new Date()),t:iso(new Date()),tm:'',off:o,lines:[{item:'صنف تنظيف',off:o,q:2,b:5}]};saveStock2()}", off); p.wait_for_timeout(200)
def vch(p, w):
    p.evaluate("w=>{S.vch.push({id:uid(),k:'s',no:takeNo('s'),d:iso(new Date()),w,a:5,m:'cash',ref:'',note:'',by:'',ph:'',r:0,x:0});save()}", w); p.wait_for_timeout(200)
def reopen(p):
    p.reload(); wait(p, "typeof SY=='object'&&SY.on"); p.wait_for_timeout(3500); synced(p)
CNT = "(select count(*) from stock where org_id='%s')||'/'||(select count(*) from vouchers where org_id='%s')||'/'||(select count(*) from opening_bals where org_id='%s')||'/'||(select count(*) from orders where org_id='%s')"

def main(br):
    t = T('clean'); errs = []
    sql("insert into sub_codes(hash,hint,kind) values (code_hash('HM-CCCC-2222-3333'),'3333','y1')")
    A = page(br, errs=errs, sb=SB); A.click('#au_up'); A.fill('#au_e', 'cl_a@x.com'); A.fill('#au_p', '123456'); A.click('#au_b'); A.wait_for_timeout(1300)
    A.fill('#og_n', 'عين للبرمجيات'); A.fill('#og_w', 'غيث'); A.fill('#og_c', 'HM-CCCC-2222-3333'); A.click('#og_b'); A.wait_for_timeout(2500)
    ORG = A.evaluate('SY.org'); cnt = lambda: sql('select ' + CNT % (ORG, ORG, ORG, ORG))
    sql("select set_config('request.jwt.claim.sub','',false); select platform_grant('cl_a@x.com')")
    # موظف
    D = page(br, errs=errs, sb=SB); D.click('#au_up'); D.fill('#au_e', 'cl_d@x.com'); D.fill('#au_p', '123456'); D.click('#au_b'); D.wait_for_timeout(1300)
    sql(f"insert into members(org_id,user_id,role,display_name) select '{ORG}', id, 'dallal', 'نادر' from auth.users where email='cl_d@x.com'")
    # بيانات تجربة: 3 فواتير وسندان ورصيد وطلب، بأرقام متقدمة (كما في الواقع: عدّاد 70 و30)
    sql(f"insert into counters(org_id,key,val) values ('{ORG}','p',70),('{ORG}','s',30) on conflict (org_id,key) do update set val=excluded.val")
    for i in range(3): inv(A, 'مورد ت' + str(i))
    vch(A, 'مورد ت0'); vch(A, 'مورد ت1')
    A.evaluate("S.ob.push({id:uid(),t:'off',n:'مورد ت0',a:100,d:'2026-01-01',note:'',by:'',bt:Date.now(),x:0});S.ord.push({id:uid(),d:rToday(),off:'مورد ت0',st:'n',L:[{item:'خيار',q:4}],note:'',bt:Date.now(),x:0});if(!S.offs.includes('مورد ت0'))S.offs.push('مورد ت0');save()")
    synced(A); A.wait_for_timeout(800)
    t.eq('بيانات التجربة في الخادم', cnt(), '3/2/1/1')
    t.ok('أرقامها متقدمة (م-71 وص-31)', A.evaluate("Math.min(...S.stock.map(b=>b.pi))") == 71 and A.evaluate("Math.min(...S.vch.map(v=>v.no))") == 31)
    B = page(br, errs=errs, sb=SB); login(B, 'cl_a@x.com'); synced(B)      # جهاز ثانٍ للمالك
    D.reload(); wait(D, "typeof SY=='object'&&SY.on"); synced(D)      # جهاز الموظف
    t.ok('الجهاز الثاني وجهاز الموظف عندهما نسخة', B.evaluate('S.stock.length') == 3 and D.evaluate('S.stock.length') == 3)
    B.goto('about:blank')                                                  # مقفل وقت التنظيف
    parts = sql(f"select count(*) from parties where org_id='{ORG}'")

    rc, out = sqlf('db/clean_v31.sql')
    t.ok('ملف التنظيف نجح', rc == 0, out[-300:]); t.eq('الخادم نظيف', cnt(), '0/0/0/0')

    for nm, p in (('المالك (كان مفتوحاً)', A), ('الموظف', D)):
        reopen(p)
        t.ok(f'جهاز {nm}: انمسحت النسخة القديمة لوحدها', p.evaluate('S.stock.length+S.vch.length+S.ob.length+S.ord.length') == 0, p.evaluate('[S.stock.length,S.vch.length,S.ob.length,S.ord.length]'))
    B.goto(URL); wait(B, "typeof SY=='object'&&SY.on"); B.wait_for_timeout(4000); synced(B)
    t.ok('جهاز المالك الثاني (كان مقفلاً): كذلك', B.evaluate('S.stock.length+S.vch.length+S.ob.length+S.ord.length') == 0)
    t.eq('ولا جهاز رجّع رفع شيء للخادم', cnt(), '0/0/0/0')
    t.ok('الموردون والأصناف باقون', sql(f"select count(*) from parties where org_id='{ORG}'") == parts and A.evaluate("S.offs.includes('مورد ت0')"))
    t.ok('الرصيد صفر في الرئيسية', A.evaluate("acc('مورد ت0','0','9').rem") == 0)

    inv(A, 'مورد جديد'); synced(A); A.wait_for_timeout(600); vch(A, 'مورد جديد'); synced(A); A.wait_for_timeout(600)
    inv(D, 'مورد جديد'); synced(D); D.wait_for_timeout(600)
    t.ok('أول فاتورة م-1 وأول سند ص-001', A.evaluate("S.stock.map(b=>b.pi)") == [1] and A.evaluate("S.vch.map(v=>v.no)") == [1], A.evaluate("[S.stock.map(b=>b.pi),S.vch.map(v=>v.no)]"))
    t.ok('فاتورة الموظف بعدها م-2', D.evaluate("Math.max(...S.stock.map(b=>b.pi))") == 2)
    reopen(A); reopen(B)
    t.ok('بعد إعادة الفتح: الجديدة فقط على كل الأجهزة', A.evaluate("S.stock.map(b=>b.pi).sort()") == [1, 2] and B.evaluate("S.stock.map(b=>b.pi).sort()") == [1, 2])
    rc, out = sqlf('db/clean_v31.sql')
    t.ok('تشغيل الملف مرة ثانية لا يمسح الفواتير الجديدة', rc == 0 and cnt() == '2/1/0/0', cnt())
    t.ok('لا أخطاء JS', not errs, errs[:3])
    t.done()

run(main)
