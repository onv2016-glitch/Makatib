#!/usr/bin/env python3
"""محاكي بسيط لـ Supabase (Auth + PostgREST) فوق Postgres محلي — للاختبار فقط."""
import json, re, sys, subprocess, base64, time, uuid, urllib.parse, urllib.request, hashlib, secrets
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
PORT=int(sys.argv[1]) if len(sys.argv)>1 else 54400
DB=sys.argv[2] if len(sys.argv)>2 else 'mk_s'
KEY='sb_publishable_test'  # مفتاح وهمي للاختبار (نفس ما يضعه tests/lib.py)
import os
# مفتاح خدمة وهمي للاختبار فقط (ليس مفتاحاً حقيقياً) — يستخدمه محاكي دالة الخادم mk-admin
SVC=os.environ.get('MOCK_SERVICE_KEY','sb_mocksvc_test_only_not_a_secret')
FN_PORT=os.environ.get('MOCK_FN_PORT')   # منفذ Deno الذي يشغّل supabase/functions/mk-admin محلياً
def pwhash(pw):
    salt=secrets.token_hex(4); return 'mock$'+salt+'$'+hashlib.sha256((salt+pw).encode()).hexdigest()
PSQL=['psql','-h',os.environ.get('PGHOST','/tmp/pg'),'-p',os.environ.get('PGPORT','54329'),'-U',os.environ.get('PGUSER','postgres'),'-d',DB,'-X','-q','-At','-v','ON_ERROR_STOP=1','-v','VERBOSITY=verbose']
def q(v):
    if v is None: return 'NULL'
    return "'"+str(v).replace("'","''")+"'"
def ident(s):
    if not re.fullmatch(r'[a-z_][a-z0-9_]*',s): raise ValueError('bad ident '+s)
    return '"'+s+'"'
class PgErr(Exception):
    def __init__(s,code,msg): s.code=code;s.msg=msg
def run(sql,uid=None,role='authenticated'):
    pre='begin;\n'
    if role: pre+='set local role %s;\n'%role
    if uid: pre+="set local request.jwt.claim.sub = %s;\n"%q(uid)
    script=pre+sql.rstrip().rstrip(';')+';\ncommit;\n'
    p=subprocess.run(PSQL,input=script,capture_output=True,text=True)
    if p.returncode!=0:
        m=re.search(r'ERROR:\s+(\w{5}):\s+(.*)',p.stderr)
        raise PgErr(m.group(1) if m else 'XX000',(m.group(2) if m else p.stderr).strip())
    return p.stdout.strip()
def b64(d): return base64.urlsafe_b64encode(json.dumps(d).encode()).decode().rstrip('=')
def unb64(s):
    s+='='*(-len(s)%4); return json.loads(base64.urlsafe_b64decode(s))
# استعادة كلمة المرور وتغيير الإيميل (منقولة من محاكي Tajer v78/v86): في الذاكرة فقط
RECS={};RECT={};LASTREC={};EMC={};EMCT={};EMCRT={};LASTEMC={}
REUSE=float(os.environ.get('MOCK_REUSE_S','10'))   # مثل Supabase: رمز التجديد يُستعمل مرة، والمستعمل يُقبل فقط خلال هذه المهلة
def session(uid,email,family=None):
    rt='r.'+uid+'.'+uuid.uuid4().hex
    run("insert into mock.rt(token,uid,family) values (%s,%s,%s)"%(q(rt),q(uid),q(family or rt)),role=None)
    return {'access_token':b64({'sub':uid,'email':email,'exp':time.time()+3600}),'refresh_token':rt,'expires_in':3600,'token_type':'bearer','user':{'id':uid,'email':email}}
def filt(params):
    w=[]
    ops={'eq':'=','neq':'<>','gt':'>','gte':'>=','lt':'<','lte':'<='}
    for k,v in params:
        if k in('select','order','limit','offset','on_conflict','columns'): continue
        if k=='or':
            inner=v.strip()[1:-1]; parts=[]
            for it in inner.split(','):
                c,o,val=it.split('.',2); parts.append('%s %s %s'%(ident(c),ops[o],q(val)))
            w.append('('+' or '.join(parts)+')'); continue
        o,val=v.split('.',1); w.append('%s %s %s'%(ident(k),ops[o],q(val)))
    return ' where '+' and '.join(w) if w else ''
class H(BaseHTTPRequestHandler):
    protocol_version='HTTP/1.1'
    def log_message(self,*a): pass
    def out(self,code,body=None,extra=None):
        b=b'' if body is None else (body if isinstance(body,bytes) else json.dumps(body,ensure_ascii=False).encode())
        self.send_response(code)
        self.send_header('Access-Control-Allow-Origin','*');self.send_header('Access-Control-Allow-Headers','*');self.send_header('Access-Control-Allow-Methods','GET,POST,PUT,PATCH,DELETE,OPTIONS');self.send_header('Access-Control-Expose-Headers','Content-Range')
        self.send_header('Content-Type','application/json');self.send_header('Content-Length',str(len(b)))
        for k,v in (extra or {}).items(): self.send_header(k,v)
        self.end_headers(); self.wfile.write(b)
    def body(self):
        return self._b
    def do_OPTIONS(self): self.out(204)
    def do_GET(self): self.h('GET')
    def do_POST(self): self.h('POST')
    def do_PATCH(self): self.h('PATCH')
    def do_DELETE(self): self.h('DELETE')
    def do_PUT(self): self.h('PUT')
    def h(self,m):
        n=int(self.headers.get('Content-Length') or 0)
        raw=self.rfile.read(n).decode() if n else ''
        try: self._b=json.loads(raw) if raw else None
        except Exception: self._b=None
        try:
            u=urllib.parse.urlsplit(self.path); params=urllib.parse.parse_qsl(u.query,keep_blank_values=True)
            # رابط الرسالة يُفتح من المتصفح مباشرة (بلا apikey) مثل Supabase
            if u.path=='/auth/v1/verify' and m=='GET': return self.verify(dict(params))
            ak=self.headers.get('apikey')
            if ak not in(KEY,SVC): return self.out(401,{'message':'Invalid API key'})
            if u.path=='/mock/last_recover':
                em=(dict(params).get('email') or '').lower(); return self.out(200,{'link':LASTREC.get(em)})
            if u.path=='/mock/last_emc':
                uid=dict(params).get('uid') or ''; return self.out(200,LASTEMC.get(uid) or {})
            if u.path=='/mock/expire_recover':
                em=(dict(params).get('email') or '').lower()
                if dict(params).get('reset'): RECT.pop(em,None)
                else:
                    for t,r in RECS.items():
                        if r['email']==em: r['exp']=0
                return self.out(200,{})
            self.svc=(ak==SVC)
            if u.path.startswith('/functions/v1/'): return self.fn(m,u.path[14:],raw)
            if u.path.startswith('/auth/v1/'): return self.auth(m,u.path[9:],dict(params))
            if u.path.startswith('/rest/v1/'): return self.rest(m,u.path[9:],params)
            self.out(404,{'message':'not found'})
        except PgErr as e:
            # جدول غير موجود (خادم قديم بلا patch) → 404 PGRST205 مثل PostgREST
            if e.code=='42P01': return self.out(404,{'code':'PGRST205','message':e.msg,'details':None,'hint':None})
            st=403 if e.code=='42501' else 409 if e.code=='23505' else 400
            self.out(st,{'code':e.code,'message':e.msg,'details':None,'hint':None})
        except Exception as e:
            self.out(500,{'message':'mock error: %r'%e})
    def fn(self,m,p,raw):
        # بوابة دوال الخادم: تمرير الطلب لـ Deno (supabase/functions/<p>) كما هو
        if not FN_PORT or p!='mk-admin': return self.out(404,{'code':'NOT_FOUND','message':'Requested function was not found'})
        hd={'Content-Type':self.headers.get('Content-Type','application/json')}
        if self.headers.get('Authorization'): hd['Authorization']=self.headers['Authorization']
        rq=urllib.request.Request('http://127.0.0.1:%s/'%FN_PORT,data=raw.encode() if raw else None,headers=hd,method=m)
        try:
            with urllib.request.urlopen(rq,timeout=30) as r: return self.out(r.status,r.read())
        except urllib.error.HTTPError as e: return self.out(e.code,e.read())
    def setpw(self,uid,pw):
        run("insert into mock.pw(uid,pw) values (%s,%s) on conflict (uid) do update set pw=excluded.pw"%(q(uid),q(pw)),role=None)
        run("update auth.users set encrypted_password=%s where id=%s"%(q(pwhash(pw)),q(uid)),role=None)
    def verify(self,qs):
        if qs.get('type')=='email_change': return self.verify_emc(qs)
        t=qs.get('token') or '';r=RECS.get(t);back=qs.get('redirect_to') or (r and r['redirect']) or 'http://127.0.0.1:8099/index.html'
        if qs.get('type')!='recovery' or not r or r['used'] or r['exp']<time.time():
            loc=back+'#error=access_denied&error_code=otp_expired&error_description='+urllib.parse.quote('Email link is invalid or has expired')
        else:
            r['used']=True;ss=session(r['uid'],r['email'])
            loc=back+'#access_token=%s&expires_at=%d&expires_in=3600&refresh_token=%s&token_type=bearer&type=recovery'%(ss['access_token'],int(time.time())+3600,ss['refresh_token'])
        self.send_response(303);self.send_header('Location',loc);self.send_header('Content-Length','0');self.end_headers()
    def verify_emc(self,qs):
        t=qs.get('token') or '';uid=EMCT.get(t);c=EMC.get(uid) if uid else None
        back=qs.get('redirect_to') or (c and c['redirect']) or 'http://127.0.0.1:8099/index.html'
        if not c or t not in c['toks'] or c['toks'][t] in c['conf'] or c['exp']<time.time():
            loc=back+'#error=access_denied&error_code=otp_expired&error_description='+urllib.parse.quote('Email link is invalid or has expired')
        else:
            c['conf'].add(c['toks'][t])
            if len(c['conf'])<2:
                loc=back+'#message='+urllib.parse.quote_plus('Confirmation link accepted. Please proceed to confirm link sent to the other email')
            else:
                run("update auth.users set email=%s where id=%s"%(q(c['new']),q(uid)),role=None)
                for k in list(c['toks']): EMCT.pop(k,None)
                EMC.pop(uid,None);ss=session(uid,c['new'])
                loc=back+'#access_token=%s&expires_at=%d&expires_in=3600&refresh_token=%s&token_type=bearer&type=email_change'%(ss['access_token'],int(time.time())+3600,ss['refresh_token'])
        self.send_response(303);self.send_header('Location',loc);self.send_header('Content-Length','0');self.end_headers()
    def auth(self,m,p,qs):
        if p=='logout': return self.out(204)
        b=self.body() or {}
        if p=='recover' and m=='POST':
            # مثل Supabase: نفس الرد سواء الإيميل مسجّل أو لا، ومهلة 60 ث لكل إيميل (429)
            em=(b.get('email') or '').strip().lower()
            if em in RECT and time.time()-RECT[em]<60: return self.out(429,{'code':429,'error_code':'over_email_send_rate_limit','msg':'For security purposes, you can only request this after 60 seconds.'})
            RECT[em]=time.time()
            uid=run("select id from auth.users where lower(email)=%s"%q(em),role=None)
            if uid:
                t=uuid.uuid4().hex;RECS[t]={'uid':uid.split('\n')[0],'email':em,'redirect':qs.get('redirect_to') or '','exp':time.time()+3600,'used':False}
                LASTREC[em]='http://127.0.0.1:%s/auth/v1/verify?token=%s&type=recovery&redirect_to=%s'%(PORT,t,urllib.parse.quote(qs.get('redirect_to') or '',safe=''))
            return self.out(200,{})
        if p=='user':
            role,uid=self.who()
            if role!='authenticated': return self.out(401,{'code':401,'error_code':'bad_jwt','msg':'invalid JWT'})
            em=run("select email from auth.users where id=%s"%q(uid),role=None)
            if not em: return self.out(404,{'code':404,'error_code':'user_not_found','msg':'User not found'})
            if m=='PUT' and 'email' in b and 'password' not in b:
                ne=(b.get('email') or '').strip().lower()
                if '@' not in ne: return self.out(400,{'code':400,'error_code':'validation_failed','msg':'Unable to validate email address: invalid format'})
                if ne==em.lower(): return self.out(200,{'id':uid,'email':em,'aud':'authenticated','role':'authenticated'})
                if uid in EMCRT and time.time()-EMCRT[uid]<60: return self.out(429,{'code':429,'error_code':'over_email_send_rate_limit','msg':'For security purposes, you can only request this after 60 seconds.'})
                if run("select 1 from auth.users where lower(email)=%s and id<>%s"%(q(ne),q(uid)),role=None): return self.out(422,{'code':422,'error_code':'email_exists','msg':'A user with this email address has already been registered'})
                EMCRT[uid]=time.time()
                old=EMC.get(uid)
                if old:
                    for k in list(old['toks']): EMCT.pop(k,None)
                to,tn=uuid.uuid4().hex,uuid.uuid4().hex
                EMC[uid]={'new':ne,'toks':{to:'old',tn:'new'},'conf':set(),'redirect':qs.get('redirect_to') or '','exp':time.time()+3600}
                EMCT[to]=uid;EMCT[tn]=uid
                rt=urllib.parse.quote(qs.get('redirect_to') or '',safe='')
                LASTEMC[uid]={'old':'http://127.0.0.1:%s/auth/v1/verify?token=%s&type=email_change&redirect_to=%s'%(PORT,to,rt),'new':'http://127.0.0.1:%s/auth/v1/verify?token=%s&type=email_change&redirect_to=%s'%(PORT,tn,rt),'redirect_to':qs.get('redirect_to')}
                return self.out(200,{'id':uid,'email':em,'new_email':ne,'email_change_sent_at':time.strftime('%Y-%m-%dT%H:%M:%SZ'),'aud':'authenticated','role':'authenticated'})
            if m=='PUT':
                pw=b.get('password') or ''
                if len(pw)<6: return self.out(422,{'code':422,'error_code':'weak_password','msg':'Password should be at least 6 characters.'})
                if run("select 1 from mock.pw where uid=%s and pw=%s"%(q(uid),q(pw)),role=None): return self.out(422,{'code':422,'error_code':'same_password','msg':'New password should be different from the old password.'})
                self.setpw(uid,pw)
            return self.out(200,{'id':uid,'email':em,'aud':'authenticated','role':'authenticated'})
        if p.startswith('admin/'):
            if not self.svc: return self.out(403,{'code':403,'error_code':'not_admin','msg':'User not allowed'})
            if p=='admin/users' and m=='POST':
                em=(b.get('email') or '').strip().lower();pw=b.get('password') or ''
                if '@' not in em: return self.out(400,{'code':400,'error_code':'validation_failed','msg':'Unable to validate email address: invalid format'})
                if len(pw)<6: return self.out(422,{'code':422,'error_code':'weak_password','msg':'Password should be at least 6 characters.'})
                if run("select id from auth.users where lower(email)=%s"%q(em),role=None): return self.out(422,{'code':422,'error_code':'email_exists','msg':'A user with this email address has already been registered'})
                uid=run("insert into auth.users(email) values (%s) returning id;"%q(em),role=None).split('\n')[0]
                self.setpw(uid,pw)
                return self.out(200,{'id':uid,'email':em,'aud':'authenticated','email_confirmed_at':time.strftime('%Y-%m-%dT%H:%M:%SZ')})
            mm=re.fullmatch(r'admin/users/([0-9a-f-]{36})',p)
            if mm and m=='PUT':
                uid=mm.group(1); em=run("select email from auth.users where id=%s"%q(uid),role=None)
                if not em: return self.out(404,{'code':404,'error_code':'user_not_found','msg':'User not found'})
                pw=b.get('password') or ''
                if len(pw)<6: return self.out(422,{'code':422,'error_code':'weak_password','msg':'Password should be at least 6 characters.'})
                self.setpw(uid,pw); return self.out(200,{'id':uid,'email':em})
            if mm and m=='DELETE':
                run("delete from mock.pw where uid=%s; delete from auth.users where id=%s"%(q(mm.group(1)),q(mm.group(1))),role=None); return self.out(200,{})
            return self.out(404,{'msg':'nope'})
        if p=='signup':
            em=(b.get('email') or '').strip().lower();pw=b.get('password') or ''
            if '@' not in em: return self.out(422,{'code':'email_address_invalid','msg':'Email address is invalid'})
            if len(pw)<6: return self.out(422,{'code':'weak_password','msg':'Password should be at least 6 characters.'})
            ex=run("select id from auth.users where lower(email)=%s"%q(em),role=None)
            if ex: return self.out(422,{'code':'user_already_exists','msg':'User already registered'})
            uid=run("insert into auth.users(email) values (%s) returning id;"%q(em),role=None).split('\n')[0]
            self.setpw(uid,pw)
            return self.out(200,session(uid,em))
        if p=='token':
            g=qs.get('grant_type')
            if g=='password':
                em=(b.get('email') or '').strip().lower()
                r=run("select u.id from auth.users u join mock.pw w on w.uid=u.id where lower(u.email)=%s and w.pw=%s"%(q(em),q(b.get('password') or '')),role=None)
                if not r: return self.out(400,{'error':'invalid_grant','error_code':'invalid_credentials','error_description':'Invalid login credentials','msg':'Invalid login credentials'})
                return self.out(200,session(r.split('\n')[0],em))
            if g=='refresh_token':
                t=b.get('refresh_token') or ''
                bad=lambda: self.out(400,{'code':400,'error_code':'refresh_token_already_used','msg':'Invalid Refresh Token: Already Used'})
                r=run("select uid||'|'||family||'|'||revoked||'|'||coalesce(extract(epoch from now()-used_at)::text,'') from mock.rt where token=%s"%q(t),role=None)
                if not r: return self.out(400,{'code':400,'error_code':'refresh_token_not_found','msg':'Invalid Refresh Token: Refresh Token Not Found'})
                uid,fam,rev,age=r.split('|')
                if rev=='true': return bad()
                if age and float(age)>REUSE:
                    # استعمال رمز قديم خارج المهلة: Supabase يعتبره سرقة ويلغي الجلسة كلها
                    run("update mock.rt set revoked=true where family=%s"%q(fam),role=None); return bad()
                run("update mock.rt set used_at=coalesce(used_at,now()) where token=%s"%q(t),role=None)
                em=run("select email from auth.users where id=%s"%q(uid),role=None)
                return self.out(200,session(uid,em,fam))
        self.out(404,{'msg':'nope'})
    def who(self):
        a=self.headers.get('Authorization','')
        if a.startswith('Bearer '):
            try:
                t=unb64(a[7:])
                if t['exp']<time.time(): return 'expired',None
                return 'authenticated',t['sub']
            except Exception: return 'expired',None
        return 'anon',None
    def rest(self,m,p,params):
        role,uid=('service_role',None) if self.svc else self.who()
        if role=='expired': return self.out(401,{'code':'PGRST303','message':'JWT expired'})
        pref=self.headers.get('Prefer','')
        if p.startswith('rpc/'):
            fn=ident(p[4:]); b=self.body() or {}
            def arg(v):
                # مصفوفة أرقام → مصفوفة Postgres (كما يفعل PostgREST)، وغيرها JSON
                if isinstance(v,list) and all(isinstance(x,(int,float)) and not isinstance(x,bool) for x in v): return q('{'+','.join(str(int(x)) for x in v)+'}')
                return q(v if not isinstance(v,(dict,list)) else json.dumps(v))
            args=', '.join('%s => %s'%(ident(k),arg(v)) for k,v in b.items())
            # نوع ما ترجعه الدالة (مجموعة صفوف → مصفوفة JSON، void → 204، غيره → قيمة JSON) كما يفعل PostgREST
            meta=run("select proretset, prorettype::regtype::text from pg_proc where proname=%s and pronamespace='public'::regnamespace limit 1"%q(p[4:]),role=None)
            if not meta: return self.out(404,{'code':'PGRST202','message':'Could not find the function '+p[4:],'details':None,'hint':None})
            rs,rt=meta.split('|')
            if rs=='t': sql="select coalesce(json_agg(t),'[]'::json) from %s(%s) t;"%(fn,args)
            elif rt=='void': sql="select %s(%s);"%(fn,args)
            else: sql="select coalesce(to_json(%s(%s)),'null'::json);"%(fn,args)
            try: r=run(sql,uid,role)
            except PgErr as e:
                if e.code=='42883': return self.out(404,{'code':'PGRST202','message':'Could not find the function '+p[4:],'details':None,'hint':None})
                raise
            if rt=='void' and rs!='t': return self.out(204)
            return self.out(200,r.encode())
        t=ident(p)
        if m=='GET':
            sel=dict(params).get('select','*'); cols='*' if sel=='*' else ','.join(ident(c) for c in sel.split(','))
            order=dict(params).get('order'); ob=''
            if order: ob=' order by '+', '.join('%s %s'%(ident(x.split('.')[0]),'desc' if x.endswith('.desc') else 'asc') for x in order.split(','))
            lim=''
            rg=self.headers.get('Range')
            if rg:
                a,z=rg.split('-'); lim=' limit %d offset %d'%(int(z)-int(a)+1,int(a))
            r=run("select coalesce(json_agg(x),'[]'::json) from (select %s from %s%s%s%s) x;"%(cols,t,filt(params),ob,lim),uid,role)
            return self.out(200,r.encode())
        if m=='POST':
            b=self.body(); b=b if isinstance(b,list) else [b]
            cols=[]
            for o in b:
                for k in o:
                    if k not in cols: cols.append(k)
            cl=','.join(ident(c) for c in cols)
            oc=dict(params).get('on_conflict'); tail=''
            if oc:
                occ=','.join(ident(c) for c in oc.split(','))
                if 'ignore-duplicates' in pref: tail=' on conflict (%s) do nothing'%occ
                else:
                    sets=[c for c in cols if c not in oc.split(',')]
                    tail=' on conflict (%s) do update set %s'%(occ,', '.join('%s = excluded.%s'%(ident(c),ident(c)) for c in sets)) if sets else ' on conflict (%s) do nothing'%occ
            run("insert into %s(%s) select %s from json_populate_recordset(null::%s,%s)%s;"%(t,cl,cl,t,q(json.dumps(b)),tail),uid,role)
            return self.out(201)
        if m=='PATCH':
            b=self.body()
            sets=', '.join('%s = (json_populate_record(null::%s,%s)).%s'%(ident(k),t,q(json.dumps(b)),ident(k)) for k in b)
            run("update %s set %s%s;"%(t,sets,filt(params)),uid,role); return self.out(204)
        if m=='DELETE':
            run("delete from %s%s;"%(t,filt(params)),uid,role); return self.out(204)
if __name__=='__main__':
    subprocess.run(PSQL+['-c','create schema if not exists mock; create table if not exists mock.pw(uid uuid primary key, pw text); create table if not exists mock.rt(token text primary key, uid uuid, family text, used_at timestamptz, revoked boolean not null default false)'])
    print('mock on',PORT,flush=True)
    ThreadingHTTPServer(('127.0.0.1',PORT),H).serve_forever()
