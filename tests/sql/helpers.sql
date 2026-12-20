-- أدوات اختبار SQL مشتركة (t.chk / t.run / t.st / t.v / t.anon / t.svv) — نفس ما في أول tests_v29.sql
create schema t;
create table t.res(n serial, name text, ok boolean, info text);
create function t.chk(nm text, ok boolean, info text default '') returns void language sql as
$$ insert into t.res(name, ok, info) values (nm, coalesce(ok, false), info) $$;
-- يشغّل q كمستخدم u (authenticated)، والمتوقع: ok · fail · rows:N
create function t.run(nm text, u uuid, q text, expect text default 'ok') returns void language plpgsql as $$
declare n bigint;
begin
 perform set_config('request.jwt.claim.sub', coalesce(u::text,''), false);
 begin
   execute 'set local role authenticated';
   execute q; get diagnostics n = row_count;
   execute 'reset role';
   if expect='fail' then insert into t.res(name,ok,info) values(nm,false,'نجحت وهي مفروض تفشل n='||n);
   elsif expect like 'rows:%' then insert into t.res(name,ok,info) values(nm, n=substr(expect,6)::int, 'rows='||n);
   else insert into t.res(name,ok,info) values(nm,true,'rows='||n); end if;
 exception when others then
   insert into t.res(name,ok,info) values(nm, expect='fail', left(sqlerrm,90));
 end;
 execute 'reset role';
end $$;
-- رمز الخطأ (sqlstate) أو ok
create function t.st(u uuid, q text) returns text language plpgsql as $$
begin
 perform set_config('request.jwt.claim.sub', coalesce(u::text,''), false);
 begin
   execute 'set local role authenticated'; execute q; execute 'reset role'; return 'ok';
 exception when others then return sqlstate; end;
end $$;
-- قيمة نص من استعلام كمستخدم u (أو ERR:رمز)
create function t.v(u uuid, q text) returns text language plpgsql as $$
declare v text;
begin
 perform set_config('request.jwt.claim.sub', coalesce(u::text,''), false);
 begin
   execute 'set local role authenticated'; execute q into v; execute 'reset role'; return v;
 exception when others then return 'ERR:' || sqlstate; end;
end $$;
-- كزائر بلا حساب (anon)
create function t.anon(q text) returns text language plpgsql as $$
declare v text;
begin
 perform set_config('request.jwt.claim.sub', '', false);
 begin execute 'set local role anon'; execute q into v; execute 'reset role'; return coalesce(v, 'ok');
 exception when others then return 'ERR:' || sqlstate; end;
end $$;
-- كدالة الخادم (مفتاح الخدمة): role service_role وبلا مستخدم
create function t.svv(q text) returns text language plpgsql as $$
declare v text;
begin
 perform set_config('request.jwt.claim.sub', '', false);
 begin execute 'set local role service_role'; execute q into v; execute 'reset role'; return v;
 exception when others then return 'ERR:' || sqlstate; end;
end $$;
