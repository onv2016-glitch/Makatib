// تشغيل دالة الخادم supabase/functions/mk-admin محلياً للاختبار على منفذ محدد (FN_PORT) بدل 8000
const port = Number(Deno.env.get("FN_PORT") || "54402");
const orig = Deno.serve.bind(Deno);
// deno-lint-ignore no-explicit-any
(Deno as any).serve = (h: (r: Request) => Response | Promise<Response>) =>
  orig({ port, hostname: "127.0.0.1", onListen: () => console.log("fn on", port) }, h);
await import("../../supabase/functions/mk-admin/index.ts");
