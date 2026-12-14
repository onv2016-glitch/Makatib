// =====================================================================
// حسبة الموردين — دالة الخادم mk-admin (Supabase Edge Function) — منقولة من التاجر الحر v70 (tj-admin)
//
// لماذا دالة على الخادم؟ إنشاء حساب بكلمة مرور مؤقتة وإعادة تعيين كلمة مرور مستخدم آخر يحتاجان
// «مفتاح الخدمة» (service role / secret key). هذا المفتاح لا يوضع أبداً في التطبيق ولا في المستودع:
// Supabase يوفّره للدالة تلقائياً من متغيرات البيئة داخل مشروعك. الترتيب:
//   1) MK_SERVICE_KEY إن أضفته أنت كسر من لوحة Supabase (اختياري).
//   2) المفتاح السري الجديد من SUPABASE_SECRET_KEYS (قاموس JSON، نأخذ «default» أو أول مفتاح).
//   3) المفتاح القديم SUPABASE_SERVICE_ROLE_KEY (Supabase يوقف المفاتيح القديمة في 2027).
//
// كل الصلاحيات تُفحص في قاعدة البيانات (دوال staff_* في supabase_patch_v29.sql): هذه الدالة فقط
//  1) تتحقق من هوية المتصل من رمز دخوله، 2) تستدعي دوال الفحص باسمه، 3) تنشئ الحساب أو تغيّر كلمة المرور.
// لا مكتبات خارجية (fetch فقط) حتى تُلصق كما هي في محرر Supabase.
//
// الطلبات (POST، مع Authorization: Bearer <رمز دخول المالك>):
//   {action:"add",   org, email, name, role:"owner"|"dallal" (موظف)|"accountant", password}
//   {action:"reset", org, user, password}
// الرد: {ok:true, msg} أو {ok:false, msg} — رسالة الإضافة واحدة سواء كان الإيميل مسجلاً أو لا.
// =====================================================================

const SB_URL = (Deno.env.get("SUPABASE_URL") || "").replace(/\/+$/, "");
function secretKey(): string {
  try {
    const d = JSON.parse(Deno.env.get("SUPABASE_SECRET_KEYS") || "{}");
    if (d && typeof d === "object") {
      const v = typeof d.default === "string" && d.default ? d.default : Object.values(d).find((x) => typeof x === "string" && x);
      if (typeof v === "string") return v;
    }
  } catch { /* قيمة غير صالحة: نكمل بالمفتاح القديم */ }
  return "";
}
const SKEY = Deno.env.get("MK_SERVICE_KEY") || secretKey() || Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") || "";

const CORS: Record<string, string> = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
};
const SENT = "تم إرسال الدعوة. إذا كان الإيميل جديداً فقد أُنشئ له حساب بكلمة المرور المؤقتة، وإذا كان لديه حساب فسيقبل الدعوة عند دخوله. يظهر في القائمة «بانتظار القبول» حتى يقبل.";
const PEND_RESET = "تم. إذا كان الحساب أُنشئ من هنا ولم يُستخدم بعد فقد صارت هذه كلمة مروره المؤقتة، وإذا كان لصاحبه حساب من قبل فيدخل بكلمة مروره المعتادة ويقبل الدعوة.";
const ROLES = ["owner", "dallal", "accountant"];
const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

class Fail extends Error {
  st: number;
  constructor(st: number, msg: string) { super(msg); this.st = st; }
}
const out = (st: number, body: unknown) =>
  new Response(JSON.stringify(body), { status: st, headers: { ...CORS, "Content-Type": "application/json; charset=utf-8" } });

// ترويسات مفتاح الخدمة: المفاتيح الجديدة (sb_secret_...) تُرسل في apikey فقط، القديمة (JWT) في الاثنين
function svc(): Record<string, string> {
  const h: Record<string, string> = { apikey: SKEY, "Content-Type": "application/json" };
  if (!SKEY.startsWith("sb_")) h.Authorization = "Bearer " + SKEY;
  return h;
}

// دالة قاعدة بيانات بمفتاح الخدمة (لا يستطيع أي مستخدم استدعاءها مباشرة)
async function rpc(fn: string, args: Record<string, unknown>): Promise<unknown> {
  const r = await fetch(`${SB_URL}/rest/v1/rpc/${fn}`, { method: "POST", headers: svc(), body: JSON.stringify(args) });
  const t = await r.text();
  let j: any = null;
  try { j = t ? JSON.parse(t) : null; } catch { j = t; }
  if (!r.ok) {
    const code = j && j.code;
    const msg = (j && (j.message || j.msg)) || "تعذر تنفيذ العملية";
    if (code === "PGRST202" || r.status === 404) throw new Fail(500, "لم يُشغَّل ملف قاعدة البيانات supabase_patch_v29.sql بعد");
    throw new Fail(code === "42501" || r.status === 403 ? 403 : code === "MKPWD" ? 409 : 400, msg);
  }
  return j;
}

function checkPw(pw: string) {
  // نفس الفحص قبل أي شيء وفي كل الحالات (حتى لا تختلف الرسالة بين إيميل مسجّل وغير مسجّل)
  if (pw.length < 8 || pw.length > 72 || !/[0-9٠-٩]/.test(pw) || !/[^0-9٠-٩\s]/.test(pw)) {
    throw new Fail(400, "كلمة المرور المؤقتة: 8 أحرف على الأقل وفيها أرقام وحروف");
  }
}

async function add(caller: string, b: any) {
  const org = String(b.org || ""), email = String(b.email || "").trim().toLowerCase();
  const name = String(b.name || "").trim(), role = String(b.role || ""), pw = String(b.password || "");
  if (!UUID.test(org)) throw new Fail(400, "منشأة غير صحيحة");
  if (!/^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email) || email.length > 200) throw new Fail(400, "الإيميل غير صحيح");
  if (!name || name.length > 60) throw new Fail(400, "اكتب الاسم (60 حرفاً على الأكثر)");
  if (!ROLES.includes(role)) throw new Fail(400, "اختر الدور");
  checkPw(pw);
  const args = { caller, o: org, em: email, r: role, who: name };
  let s = await rpc("staff_add", args);
  if (s === "member") return out(200, { ok: true, member: true, msg: "هذا المستخدم عضو في المنشأة بالفعل" });
  if (s === "create") {
    const cr = await fetch(`${SB_URL}/auth/v1/admin/users`, {
      method: "POST", headers: svc(), body: JSON.stringify({ email, password: pw, email_confirm: true }),
    });
    const cj: any = await cr.json().catch(() => ({}));
    if (cr.ok) {
      const uid = cj.id || (cj.user && cj.user.id);
      if (!uid) throw new Fail(500, "تعذر إنشاء الحساب");
      try {
        await rpc("staff_created", { caller, o: org, u: uid, r: role, who: name });
      } catch (e) {
        // لا نترك حساباً يتيماً بكلمة مرور لا يعرفها أحد: نحذفه ثم نُرجع الخطأ
        await fetch(`${SB_URL}/auth/v1/admin/users/${encodeURIComponent(uid)}`, { method: "DELETE", headers: svc() }).catch(() => {});
        throw e;
      }
    } else {
      const c = String(cj.error_code || cj.code || ""), m = String(cj.msg || cj.message || "");
      if (cr.status === 422 && (c === "email_exists" || c === "user_already_exists" || /already/i.test(m))) {
        s = await rpc("staff_add", args);                 // سُجّل للتو بين الفحص والإنشاء: دعوة
        if (s === "member") return out(200, { ok: true, member: true, msg: "هذا المستخدم عضو في المنشأة بالفعل" });
        if (s === "create") throw new Fail(500, "تعذر إنشاء الحساب، أعد المحاولة");
      } else if (c === "weak_password") {
        throw new Fail(400, "كلمة المرور المؤقتة ضعيفة حسب إعدادات Supabase، اختر أقوى");
      } else {
        throw new Fail(500, "تعذر إنشاء الحساب، أعد المحاولة");
      }
    }
  }
  return out(200, { ok: true, msg: SENT });
}

async function reset(caller: string, b: any) {
  const org = String(b.org || ""), u = String(b.user || ""), pw = String(b.password || "");
  if (!UUID.test(org) || !UUID.test(u)) throw new Fail(400, "طلب غير صحيح");
  checkPw(pw);
  // member = عضو · inv = حساب أنشأته المنشأة ولم يُستخدم بعد · skip = دعوة لحساب مسجّل من قبل (لا يُمس)
  // inv وskip يأخذان نفس الرد حتى لا يُعرف من الرد هل الإيميل مسجّل من قبل
  const k = await rpc("staff_reset_check", { caller, o: org, u });
  if (k === "skip") return out(200, { ok: true, msg: PEND_RESET });
  const r = await fetch(`${SB_URL}/auth/v1/admin/users/${encodeURIComponent(u)}`, {
    method: "PUT", headers: svc(), body: JSON.stringify({ password: pw }),
  });
  if (!r.ok) {
    const j: any = await r.json().catch(() => ({}));
    if (String(j.error_code || j.code || "") === "weak_password") throw new Fail(400, "كلمة المرور المؤقتة ضعيفة حسب إعدادات Supabase، اختر أقوى");
    throw new Fail(500, "تعذر تعيين كلمة المرور");
  }
  await rpc("staff_reset_done", { caller, o: org, u });
  return out(200, { ok: true, msg: k === "member" ? "تم تعيين كلمة مرور مؤقتة. أعطها للمستخدم، وسيُطلب منه تغييرها عند دخوله." : PEND_RESET });
}

Deno.serve(async (req: Request) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: CORS });
  try {
    if (req.method !== "POST") throw new Fail(405, "غير مسموح");
    if (!SB_URL || !SKEY) throw new Fail(500, "الدالة غير مضبوطة: مفتاح الخدمة غير موجود في إعدادات Supabase");
    const auth = req.headers.get("Authorization") || "";
    if (!/^Bearer\s+\S+$/.test(auth)) throw new Fail(401, "سجّل دخولك من جديد");
    // من المتصل؟ (Supabase Auth نفسه يتحقق من رمز الدخول)
    const ur = await fetch(`${SB_URL}/auth/v1/user`, { headers: { apikey: SKEY, Authorization: auth } });
    if (!ur.ok) throw new Fail(401, "انتهت الجلسة، سجّل دخولك من جديد");
    const me: any = await ur.json().catch(() => ({}));
    if (!me || !UUID.test(String(me.id || ""))) throw new Fail(401, "انتهت الجلسة، سجّل دخولك من جديد");
    const b: any = await req.json().catch(() => ({}));
    if (b.action === "add") return await add(me.id, b);
    if (b.action === "reset") return await reset(me.id, b);
    throw new Fail(400, "طلب غير معروف");
  } catch (e) {
    if (e instanceof Fail) return out(e.st, { ok: false, msg: e.message });
    console.error(e);
    return out(500, { ok: false, msg: "خطأ في الخادم، أعد المحاولة" });
  }
});
