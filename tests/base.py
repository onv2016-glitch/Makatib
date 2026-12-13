# المسارات الأساسية لحسبة الموردين عبر الواجهة (يجب أن تبقى ناجحة قبل التنظيف وبعده)
from lib import *

def add_line(pg, off, item, q, b):
    pg.fill('#off', off); pg.fill('#item', item); pg.fill('#q', str(q)); pg.fill('#b', str(b))
    pg.evaluate('hideSug()'); pg.click('button.pl.add'); pg.wait_for_timeout(80)
    okm(pg, False)   # مورد جديد غير موجود في القائمة

def save_inv(pg):
    pg.evaluate('saveStock()'); pg.wait_for_selector('#m button:has-text("تأكيد الحفظ")'); pg.click('#m button:has-text("تأكيد الحفظ")'); pg.wait_for_timeout(80)

def pay(pg, off, amt=None, full=False):
    go(pg, 'vs'); pg.select_option('#app select >> nth=0', off); pg.wait_for_timeout(60)
    if not full: pg.fill('#va', str(amt))
    pg.evaluate('f=>vIssue(f)', 1 if full else 0); okm(pg)

def main(br):
    t = T('base'); errs = []
    pg = page(br, errs=errs)
    s = S(pg)
    t.ok('بداية نظيفة بلا فواتير', not s.get('stock') and not s.get('vch'))
    t.ok('عنوان الصفحة', pg.title() == 'حسبة الموردين', pg.title())
    t.ok('6 أيقونات على الأقل في الرئيسية', pg.locator('.hg .tl').count() >= 6)

    # 1) فاتورة استلام بسطرين لموردين + سطر بسعر لم يصل
    go(pg, 'sti')
    add_line(pg, 'مورد أ', 'طماط كبير', 10, 25)
    add_line(pg, 'مورد ب', 'خيار', 4, 12.5)
    pg.fill('#off', 'مورد أ'); pg.fill('#item', 'كوسه'); pg.fill('#q', '3'); pg.fill('#b', ''); pg.evaluate('hideSug()'); pg.click('button.pl.add'); pg.wait_for_timeout(80)
    s = S(pg); t.eq('3 أسطر في المسودة', len(s['sd']['lines']), 3); t.ok('السطر الثالث سعره لم يصل', s['sd']['lines'][2].get('pp') == 1)
    save_inv(pg); s = S(pg)
    t.eq('3 دفعات محفوظة', len(s['stock']), 3)
    pis = sorted({b['pi'] for b in s['stock']}); t.eq('فاتورتان (لكل مورد رقم)', len(pis), 2)
    t.ok('المسودة فرغت', not s['sd']['lines'])
    t.ok('ترقيم الفواتير م-1 وم-2', pis == [1, 2], pis)
    t.eq('رصيد مورد أ', pg.evaluate('acc("مورد أ","0","9").rem'), 250)
    t.eq('رصيد مورد ب', pg.evaluate('acc("مورد ب","0","9").rem'), 50)
    go(pg, 'home'); t.ok('تنبيه البيانات الناقصة في الرئيسية', 'بيانات ناقصة' in pg.inner_text('#app'))
    t.ok('إجمالي الرئيسية 300', '300' in pg.inner_text('#app .card >> nth=1') or '300' in pg.inner_text('#app'))

    # 2) إكمال السعر الناقص من تعديل الفاتورة
    pa = [b for b in s['stock'] if b.get('pp')][0]
    pg.evaluate('pi=>ivEdit(pi)', pa['pi']); pg.wait_for_timeout(80)
    idx = [b['id'] for b in s['stock'] if b['pi'] == pa['pi'] and not b.get('x')].index(pa['id'])
    pg.fill(f'#ive_b{idx}', '8'); pg.evaluate('ivSave()'); pg.wait_for_timeout(80); okm(pg)
    okm(pg, False)
    s = S(pg); b2 = [b for b in s['stock'] if b['id'] == pa['id']][0]
    t.ok('السعر اكتمل', not b2.get('pp') and b2['b'] == 8, b2)
    t.eq('رصيد مورد أ بعد الإكمال', pg.evaluate('acc("مورد أ","0","9").rem'), 274)
    go(pg, 'home'); t.ok('اختفى تنبيه البيانات الناقصة', 'بيانات ناقصة' not in pg.inner_text('#app'))

    # 3) سند صرف جزئي ثم «المتبقي كله»
    pay(pg, 'مورد أ', 100); s = S(pg)
    t.eq('سند واحد', len(s['vch']), 1); t.ok('نوع صرف', s['vch'][0]['k'] == 's')
    t.eq('رصيد أ بعد السند', pg.evaluate('acc("مورد أ","0","9").rem'), 174)
    t.ok('رقم السند ص-001', pg.evaluate('vno(S.vch[0])') == 'ص-001')
    pay(pg, 'مورد ب', full=True)
    t.eq('رصيد ب صفر بعد المتبقي كله', pg.evaluate('acc("مورد ب","0","9").rem'), 0)

    # 4) إلغاء السند يرجع الرصيد
    vid = S(pg)['vch'][0]['id']; pg.evaluate('id=>vCancel(id)', vid); okm(pg)
    t.eq('إلغاء السند يرجع رصيد أ', pg.evaluate('acc("مورد أ","0","9").rem'), 274)

    # 5) رصيد افتتاحي
    go(pg, 'ob'); pg.fill('#obn', 'مورد ج'); pg.fill('#oba', '500'); pg.fill('#obd', '2026-01-01'); pg.evaluate('obAdd()'); pg.wait_for_timeout(80); okm(pg)
    okm(pg, False)
    t.eq('رصيد افتتاحي لمورد ج', pg.evaluate('acc("مورد ج","0","9").rem'), 500)

    # 6) الأصل المستقل يطابق acc لكل مورد + إجمالي الرئيسية
    s = S(pg); tot = 0
    for n in suppliers(s):
        o = oracle(s, n); tot += o['rem']; t.eq('الأصل = acc: ' + n, pg.evaluate('n=>acc(n,"0","9").rem', n), o['rem'])
    go(pg, 'home'); t.ok('إجمالي الرئيسية = مجموع الأرصدة', f'{tot:,.0f}' in pg.inner_text('#app'), (tot, pg.inner_text('#app')[:200]))

    # 7) كشف الحساب
    pg.evaluate('()=>{go("off");sel="مورد أ";render()}'); pg.wait_for_timeout(80)
    tx = pg.inner_text('#app'); t.ok('كشف مورد أ يعرض الفاتورة م-1', 'م-1' in tx, tx[:300]); t.ok('كشف مورد أ يعرض المتبقي 274', '274' in tx)

    # 8) الفاتورة اليومية والبحث
    go(pg, 'sdy'); t.ok('الفاتورة اليومية فيها يوم', pg.locator('#app .li').count() >= 1)
    d = S(pg)['stock'][0]['d']; pg.evaluate('d=>{DYD=d;render()}', d); tx = pg.inner_text('#app')
    t.ok('تفاصيل اليوم فيها الموردين', 'مورد أ' in tx and 'مورد ب' in tx)
    pg.evaluate('DYD=""')
    go(pg, 'fnd'); pg.fill('#fq', 'م-2') if pg.locator('#fq').count() else None
    t.ok('شاشة البحث تفتح', not errs, errs)

    # 9) مستندات PDF تُبنى (بدون مكتبة PDF)
    h = pg.evaluate('pi=>{const x=stDoc(pi);return x&&x.html}', 1); t.ok('مستند فاتورة م-1', h and 'م-1' in h and '274' in h, str(h)[:200])
    h = pg.evaluate('d=>{const x=dayDoc(d);return x&&x.html}', d); t.ok('مستند اليوم', h and 'مورد ب' in h)

    # 10) تعديل الكمية في الفاتورة وإلغاء صنف
    s = S(pg); L = [b for b in s['stock'] if b['pi'] == 1 and not b.get('x')]
    pg.evaluate('ivEdit(1)'); pg.wait_for_timeout(60)
    pg.fill('#ive_q0', '12'); pg.check('#ive_x1'); pg.evaluate('ivSave()'); pg.wait_for_timeout(80); okm(pg)
    okm(pg, False)
    s = S(pg); t.eq('بعد تعديل العدد وحذف صنف', pg.evaluate('acc("مورد أ","0","9").rem'), oracle(s, 'مورد أ')['rem'])
    t.ok('الصنف المحذوف ملغى لا ممسوح', any(b['id'] == L[1]['id'] and b.get('x') for b in s['stock']))

    # 10ب) إلغاء فاتورة استلام كاملة: تبقى السجلات (x=1) ويرجع رصيد المورد
    pi = pg.evaluate('''()=>{S.sd.d=iso(new Date());S.sd.lines=[{item:"صنف ز",off:"مورد د",q:3,b:10},{item:"صنف ح",off:"مورد د",q:1,b:5}];saveStock2();return S.n.p-1}''')
    t.eq('رصيد مورد د قبل الإلغاء', pg.evaluate('acc("مورد د","0","9").rem'), 35)
    n0 = len(S(pg)['stock'])
    pg.evaluate('pi=>ivEdit(pi)', pi); pg.wait_for_timeout(60); pg.evaluate('ivCancel()'); pg.wait_for_timeout(60); okm(pg)
    s = S(pg)
    t.eq('رصيد مورد د بعد الإلغاء', pg.evaluate('acc("مورد د","0","9").rem'), 0)
    t.ok('الإلغاء لا يمسح السجلات', len(s['stock']) == n0 and all(b.get('x') for b in s['stock'] if b['pi'] == pi))
    t.ok('الإلغاء مسجَّل في السجل', 'إلغاء فاتورة استلام م-%d' % pi in pg.evaluate('LOGS.map(l=>l.m).join("|")'))

    # 11) إعادة فتح التطبيق تحفظ البيانات + النسخة الاحتياطية
    before = {n: oracle(s, n)['rem'] for n in suppliers(s)}
    pg.reload(); pg.wait_for_function('typeof S=="object"')
    t.eq('البيانات باقية بعد إعادة الفتح', len(S(pg)['stock']), len(s['stock']))
    bk = pg.evaluate('JSON.stringify(S)')
    pg.evaluate('()=>{wipe()}'); okm(pg)
    t.eq('المسح يفرغ الفواتير', len(S(pg)['stock']), 0)
    go(pg, 'sbk'); pg.evaluate('t=>{$("bk").value=t;bkRestore()}', bk); okm(pg)
    s2 = S(pg); t.ok('الاستعادة ترجع الأرصدة', all(abs(pg.evaluate('n=>acc(n,"0","9").rem', n) - v) < .005 for n, v in before.items()), before)

    # 12) السجل
    go(pg, 'log'); t.ok('السجل فيه عمليات', pg.evaluate('LOGS.length') >= 6)
    t.ok('بصمة السجل سليمة', pg.evaluate('lgVerify().ok'))
    t.ok('لا أخطاء JS', not errs, errs)
    # 10ج) تنبيه الأسطر غير المكتملة لا يغطي نافذة تأكيد مفتوحة
    ok = pg.evaluate('''()=>{S.sd.d="2026-01-02";S.sd.lines=[{item:"صنف ط",off:"مورد د",q:1,b:0,pp:1}];saveStock2();ask("اختبار",()=>{});pendAlert();const k=!!document.querySelector("#m #ok");$("m").style.display="none";return k}''')
    t.ok('التنبيه لا يغطي نافذة مفتوحة', ok)

    t.done()

run(main)
