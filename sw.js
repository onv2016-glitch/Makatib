const V='makatib-v13',CORE=['./','index.html','manifest.json','icon-192.png','icon-512.png'],WAIT=3500;
self.addEventListener('install',e=>{e.waitUntil(caches.open(V).then(c=>Promise.allSettled(CORE.map(u=>c.add(new Request(u,{cache:'no-cache'}))))).then(()=>self.skipWaiting()))});
// النسخة القديمة تُحذف فقط إذا اكتمل حفظ الجديدة (نت انقطع أثناء التحديث = يبقى التطبيق يفتح بدون نت)
self.addEventListener('activate',e=>{e.waitUntil((async()=>{if(await(await caches.open(V)).match('index.html'))for(const x of await caches.keys())if(x!=V&&x.startsWith('makatib-'))await caches.delete(x);await self.clients.claim()})())});
const put=async(k,res)=>{if(res&&(res.ok||res.type=='opaque')){const cp=res.clone();try{await(await caches.open(V)).put(k,cp)}catch(e){}}return res};
// الشبكة أولاً، وإن تأخرت (نت ضعيف) أو تعطل الموقع (5xx) تُفتح النسخة المحفوظة، والجديدة تُحفظ متى وصلت للفتحة التالية
self.addEventListener('fetch',e=>{const r=e.request;if(r.method!='GET')return;const u=new URL(r.url);
 if(u.origin==location.origin){
  if(!u.href.startsWith(self.registration.scope))return;
  const rf=u.searchParams.has('rf');u.search='';u.hash='';const key=u.href; // بلا ?… حتى لا تتراكم نسخ في الذاكرة
  const net=fetch(rf?r:new Request(r,{cache:'no-cache'})).then(res=>put(key,res));
  if(rf){e.respondWith(net);return}
  const old=async()=>await caches.match(key)||(r.mode=='navigate'?await caches.match('index.html'):undefined);
  e.waitUntil(net.catch(()=>{}));
  e.respondWith((async()=>{let t;const late=new Promise(ok=>{t=setTimeout(ok,WAIT)});
   try{const res=await Promise.race([net,late]);if(res&&(res.ok||res.status<500))return res;return await old()||res||await net}
   catch(x){return await old()||Response.error()}finally{clearTimeout(t)}})());
 }
 else if(u.hostname=='cdnjs.cloudflare.com')e.respondWith(caches.match(r).then(m=>m||fetch(r).then(res=>put(r,res))));
});
