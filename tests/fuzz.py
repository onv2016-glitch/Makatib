# عمليات عشوائية عبر دوال التطبيق، ثم مقارنة أرصدة كل مورد (كاملة ولفترات عشوائية) بالأصل المستقل في lib.oracle
# الاستعمال: python3 fuzz.py [عدد العمليات] [البذرة]
import random, sys
from lib import *

N = int(sys.argv[1]) if len(sys.argv) > 1 else 150
SEED = int(sys.argv[2]) if len(sys.argv) > 2 else 7
OFFS = ['مورد 1', 'مورد 2', 'مزرعة الخير', 'أبو سعد', 'مورد <b>5</b>']
ITEMS = ['طماط', 'خيار', 'كوسه', 'بصل', 'ليمون']

def day(r): return f'2026-{r.randint(1, 12):02d}-{r.randint(1, 28):02d}'
def amt(r): return round(r.choice([r.randint(1, 50), r.uniform(0.5, 40)]), r.choice([0, 1, 2]))

def main(br):
    t = T('fuzz'); r = random.Random(SEED); errs = []
    pg = page(br, errs=errs)
    pg.evaluate('L=>{L.forEach(n=>{if(!S.offs.includes(n))S.offs.push(n)});save()}', OFFS)
    ops = {'inv': 0, 'done': 0, 'pay': 0, 'vx': 0, 've': 0, 'ob': 0, 'obx': 0, 'lx': 0, 'ren': 0, 'ord': 0, 'oa': 0, 'orc': 0}
    for i in range(N):
        s = S(pg); op = r.choices(list(ops), [30, 10, 20, 5, 5, 6, 3, 6, 2, 8, 8, 5])[0]
        if op == 'inv':
            L = []
            for _ in range(r.randint(1, 4)):
                pp, pq = r.random() < .15, r.random() < .1
                L.append(dict(item=r.choice(ITEMS), off=r.choice(OFFS), q=0 if pq else amt(r), b=0 if pp else amt(r), **({'pp': 1} if pp else {}), **({'pq': 1} if pq else {})))
            pg.evaluate('([d,L])=>{S.sd.d=d;S.sd.tm="";S.sd.lines=L;saveStock2()}', [day(r), L]); ops[op] += 1
        elif op == 'done':
            P = [b for b in s['stock'] if not b.get('x') and (b.get('pp') or b.get('pq'))]
            if not P: continue
            b = r.choice(P); R = [x for x in s['stock'] if x['pi'] == b['pi'] and not x.get('x')]; k = R.index(b)
            pg.evaluate('pi=>ivEdit(pi)', b['pi'])
            if b.get('pq') and not b['q']: pg.fill(f'#ive_q{k}', str(amt(r)))
            elif b.get('pq') and pg.locator(f'#ive_pq{k}').count(): pg.check(f'#ive_pq{k}')
            pg.fill(f'#ive_b{k}', str(amt(r))); pg.evaluate('ivSave()'); okm(pg, False); ops[op] += 1
        elif op == 'pay':
            n = r.choice(OFFS); full = r.random() < .2
            if full and pg.evaluate('n=>acc(n,"0","9").rem', n) <= .005: continue
            pg.evaluate('n=>{vp=n;go("vs")}', n); pg.fill('#vd', day(r))
            if not full: pg.fill('#va', str(amt(r)))
            pg.evaluate('f=>vIssue(f)', 1 if full else 0); okm(pg); ops[op] += 1
        elif op in ('vx', 've'):
            V = [v for v in s['vch'] if not v.get('x') and not v.get('st') and not v.get('auto')]
            if not V: continue
            v = r.choice(V)
            if op == 'vx': pg.evaluate('id=>vCancel(id)', v['id']); okm(pg)
            else:
                pg.evaluate('id=>vEdit(id)', v['id']); pg.fill('#vea', str(amt(r))); pg.fill('#ved', day(r)); pg.evaluate('id=>vEditSave(id)', v['id']); okm(pg, False)
            ops[op] += 1
        elif op == 'ob':
            n = r.choice(OFFS)
            if any(o['n'] == n and not o.get('x') for o in s.get('ob', [])): continue
            pg.evaluate('()=>{go("ob")}'); pg.fill('#obn', n); pg.select_option('#obdir', r.choice(['p', 'n'])); pg.fill('#oba', str(amt(r))); pg.fill('#obd', day(r))
            pg.evaluate('obAdd()'); okm(pg, False); ops[op] += 1
        elif op == 'obx':
            O = [o for o in s.get('ob', []) if not o.get('x')]
            if not O: continue
            pg.evaluate('id=>obCancel(id)', r.choice(O)['id']); okm(pg); ops[op] += 1
        elif op == 'lx':
            P = {}
            for b in s['stock']:
                if not b.get('x'): P.setdefault(b['pi'], []).append(b)
            P = {k: v for k, v in P.items() if len(v) > 1}
            if not P: continue
            pi = r.choice(list(P)); pg.evaluate('pi=>ivEdit(pi)', pi); pg.check(f'#ive_x{r.randrange(len(P[pi]))}'); pg.evaluate('ivSave()'); okm(pg, False); ops[op] += 1
        elif op == 'ord':  # طلب جديد: لا يغيّر أي رصيد (تتحقق منه المقارنة بالأصل الذي لا يقرأ الطلبات)
            L = [dict(item=r.choice(ITEMS), q=amt(r) or 1) for _ in range(r.randint(1, 4))]
            pg.evaluate('([n,L])=>{S.ord.push({id:uid(),d:rToday(),off:n,st:"n",L,note:"",bt:Date.now()});save()}', [r.choice(OFFS), L]); ops[op] += 1
        elif op == 'oa':  # كتابة «المتوفر» من الواجهة
            O = [o for o in s.get('ord', []) if not o.get('x')]
            if not O: continue
            o = r.choice(O); k = r.randrange(len(o['L'])); pg.evaluate("go('ord')")
            pg.fill(f"#oa_{o['id']}_{k}", str(r.choice([0, amt(r)]))); ops[op] += 1
        elif op == 'orc':  # تحويل طلب إلى فاتورة استلام ثم حفظها (السعر «لم يصل» يُكمله 'done' لاحقاً)
            O = [o for o in s.get('ord', []) if not o.get('x')]
            if not O: continue
            o = r.choice(O); pg.evaluate("()=>{S.sd.lines=[];go('ord')}"); pg.evaluate('id=>ordRcv(id)', o['id']); pg.wait_for_timeout(30)
            pg.evaluate("d=>{$('m').style.display='none';if(S.sd.lines.length){S.sd.d=d;saveStock2()}}", day(r))
            if r.random() < .5: pg.evaluate('id=>{const o=S.ord.find(z=>z.id==id);o.x=1;save()}', o['id'])
            ops[op] += 1
        elif op == 'ren':
            k = r.randrange(len(OFFS)); new = OFFS[k] + ' م'
            pg.evaluate('k=>{go("sct");renName(S.offs.indexOf(k))}', OFFS[k])
            if not pg.locator('#rn').count(): continue
            pg.fill('#rn', new); pg.evaluate('k=>doRen(S.offs.indexOf(k))', OFFS[k]); okm(pg, False); OFFS[k] = new; ops[op] += 1
        if i % 15 == 14 or i == N - 1:
            s = S(pg); tot = 0
            for n in suppliers(s):
                o = oracle(s, n); tot += o['rem']
                t.eq(f'[{i}] رصيد {n}', pg.evaluate('n=>acc(n,"0","9").rem', n), o['rem'], .011)
                a, z = sorted([day(r), day(r)]); x = pg.evaluate('([n,a,z])=>{const c=acc(n,a,z);return{open:c.open,bill:c.bill,paid:c.paid}}', [n, a, z]); y = oracle(s, n, a, z)
                t.ok(f'[{i}] كشف فترة {n} {a}..{z}', all(abs(x[k] - y[k]) < .011 for k in x), (x, y))
            hm = pg.evaluate('()=>{go("home");return document.querySelector("#app .big").textContent}')
            t.ok(f'[{i}] إجمالي الرئيسية', f'{round(tot, 2):,}'.rstrip('0').rstrip('.') in hm.replace(' ', ' ') or abs(tot) < .005, (tot, hm))
    print('العمليات:', ops)
    t.ok('لا أخطاء JS', not errs, errs[:3])
    t.done()

run(main)
