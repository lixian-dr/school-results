import json, re, time, uuid, urllib.parse as up, threading
from playwright.sync_api import sync_playwright
SUPA='https://fdfezzqqzdqoxbkweffo.supabase.co'
USERS={}; TOK={}; DATA={}; SNAPS=[]; LOCK=threading.RLock()
def mk_session(uid):
    t='tok-'+uuid.uuid4().hex; TOK[t]=uid
    return {'access_token':t,'refresh_token':'r-'+t,'expires_in':3600,'user':{'id':uid,'email':USERS[uid]['email']}}
def handler(route, req):
    with LOCK:
        u=up.urlparse(req.url); q=up.parse_qs(u.query); path=u.path
        body=json.loads(req.post_data) if req.post_data else None
        auth=req.headers.get('authorization','').replace('Bearer ','')
        uid=TOK.get(auth)
        def J(o,st=200): route.fulfill(status=st,content_type='application/json',body=json.dumps(o))
        if path=='/auth/v1/signup':
            if any(x['email']==body['email'] for x in USERS.values()): return J({'msg':'User already registered'},422)
            i=str(uuid.uuid4()); USERS[i]={'email':body['email'],'pw':body['password']}; return J(mk_session(i))
        if path=='/auth/v1/token':
            if q['grant_type'][0]=='password':
                for i,x in USERS.items():
                    if x['email']==body['email'] and x['pw']==body['password']: return J(mk_session(i))
                return J({'error_description':'Invalid login credentials'},400)
            t=body['refresh_token'][2:]; 
            if t in TOK: return J(mk_session(TOK[t]))
            return J({'msg':'bad refresh'},400)
        if path=='/auth/v1/user':
            if not uid: return J({'msg':'no'},401)
            if req.method=='PUT': USERS[uid]['pw']=body['password']
            return J({'id':uid,'email':USERS[uid]['email']})
        if path=='/auth/v1/logout': return J({})
        if not uid: return J({'message':'permission denied'},401)
        if path=='/rest/v1/srs_data':
            row=DATA.get(uid)
            filt_uid=q.get('user_id',['eq.'+uid])[0][3:]
            if filt_uid!=uid: return J([])
            if req.method=='GET': return J([row] if row else [])
            if req.method=='POST':
                if row: return J({'message':'duplicate key','code':'23505'},409)
                DATA[uid]={'data':body['data'],'rev':1,'device':body.get('device'),'updated_at':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())}
                return J([{'rev':1}],201)
            if req.method=='PATCH':
                base=int(q['rev'][0][3:])
                if not row or row['rev']!=base: return J([])
                if body['rev']!=base+1: return J({'message':'SRS: revision must increase by one'},400)
                row.update(data=body['data'],rev=body['rev'],device=body.get('device'),updated_at=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()))
                return J([{'rev':row['rev']}])
        if path=='/rest/v1/srs_snapshots':
            mine=[s for s in SNAPS if s['user_id']==uid]
            if req.method=='POST':
                SNAPS.append({'id':len(SNAPS)+1,'user_id':uid,'data':body['data'],'note':body.get('note','daily'),'created_at':time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())}); return J(None,201)
            if 'id' in q: mine=[s for s in mine if str(s['id'])==q['id'][0][3:]]
            if 'note' in q: mine=[s for s in mine if s['note']==q['note'][0][3:]]
            mine=sorted(mine,key=lambda s:-s['id'])
            if 'limit' in q: mine=mine[:int(q['limit'][0])]
            sel=q.get('select',['*'])[0].split(',')
            return J([{k:s[k] for k in sel} if sel!=['*'] else s for s in mine])
        return J({'message':'not mocked '+path},404)
errs=[]
def ctx_page(b, w=1280,h=860):
    c=b.new_context(viewport={'width':w,'height':h},accept_downloads=True)
    c.route(SUPA+'/**',handler); c.route('**fonts.g**',lambda r:r.abort())
    p=c.new_page(); p.on('pageerror',lambda e: errs.append(str(e))); p.on('console',lambda m: m.type=='error' and 'ERR_FAILED' not in m.text and errs.append(m.text))
    return c,p
U='http://localhost:8766/'
ok=lambda c,msg: print(('PASS ' if c else 'FAIL ')+msg)
with sync_playwright() as pw:
    b=pw.chromium.launch()
    ca,A=ctx_page(b); A.goto(U); A.wait_for_timeout(800)
    ok(A.is_visible('#auth'),'sign-in screen shown first')
    A.screenshot(path='shots/c-auth.png')
    A.click('[data-av=up]'); A.fill('#a_em','reuben@test.tz'); A.fill('#a_pw','password123'); A.fill('#a_pw2','password123'); A.click('#a_btn'); A.wait_for_timeout(800)
    ok(not A.is_visible('#auth'),'account created and app opened')
    A.goto(U+'#data'); A.wait_for_timeout(300); A.set_input_files('#impFile','in/f1.xlsx'); A.wait_for_timeout(6500)
    uid=list(USERS)[0]
    ok(uid in DATA and len(DATA[uid]['data']['exams'])==1, 'import saved online (rev %s)'%(DATA.get(uid,{}).get('rev')))
    ok(A.inner_text('#save')=='Saved online','status pill says Saved online: '+A.inner_text('#save'))
    ok(any(s['note'].startswith('Daily') for s in SNAPS),'daily copy made online')
    # device B
    cb,B=ctx_page(b,390,844); B.goto(U); B.wait_for_timeout(600)
    B.fill('#a_em','reuben@test.tz'); B.fill('#a_pw','password123'); B.click('#a_btn'); B.wait_for_timeout(2500)
    ok(B.inner_text('#schName')=='KINZUDI SECONDARY SCHOOL','phone sees the school after signing in')
    B.goto(U+'#students'); B.wait_for_timeout(500)
    ok(B.locator('tr[data-id]').count()==142,'phone sees all 142 students')
    B.screenshot(path='shots/c-phone.png')
    # B edits a mark; A gets it
    B.goto(U+'#school'); B.wait_for_timeout(300)
    f=B.locator('[data-b="settings.school.head"]'); f.fill(''); f.type('Mwl. Head From Phone'); B.locator('body').click(position={'x':5,'y':5}); B.wait_for_timeout(4500)
    ok(DATA[uid]['data']['settings']['school']['head']=='Mwl. Head From Phone','phone edit saved online')
    A.click('#save'); A.wait_for_timeout(1500); A.goto(U+'#school'); A.wait_for_timeout(300)
    ok(A.locator('[data-b="settings.school.head"]').input_value()=='Mwl. Head From Phone','computer picks up phone edit')
    # offline edit on A, then back online
    ca.set_offline(True); A.evaluate("window.dispatchEvent(new Event('offline'))")
    f=A.locator('[data-b="settings.school.city"]'); f.fill('Dar es Salaam (offline edit)'); A.wait_for_timeout(3000)
    ok('Offline' in A.inner_text('#save'),'shows Offline: '+A.inner_text('#save'))
    ca.set_offline(False); A.evaluate("window.dispatchEvent(new Event('online'))"); A.wait_for_timeout(3000)
    ok(DATA[uid]['data']['settings']['school']['city']=='Dar es Salaam (offline edit)','offline edit uploaded when back online')
    # conflict: both edit while A offline
    ca.set_offline(True); A.evaluate("window.dispatchEvent(new Event('offline'))")
    A.locator('[data-b="settings.school.email"]').fill('a@offline.tz'); A.wait_for_timeout(500)
    B.locator('[data-b="settings.school.phone"]').fill('0700000000'); B.locator('body').click(position={'x':5,'y':5}); B.wait_for_timeout(4000)
    n_before=len(SNAPS)
    ca.set_offline(False); A.evaluate("window.dispatchEvent(new Event('online'))"); A.wait_for_timeout(4000)
    ok(DATA[uid]['data']['settings']['school']['email']=='a@offline.tz','conflict: later device version kept online')
    ok(any('Replaced version' in s['note'] for s in SNAPS[n_before:]),'conflict: other version kept in Online history')
    # stale write never wins: rev check
    revs=DATA[uid]['rev']; ok(revs>=3,'revisions increased: %d'%revs)
    # history dialog + restore
    A.goto(U+'#data'); A.wait_for_timeout(400); A.click('[data-act=history]'); A.wait_for_timeout(800)
    ok(A.locator('[data-snap]').count()>=2,'online history lists copies')
    A.screenshot(path='shots/c-history.png')
    A.keyboard.press('Escape'); A.locator('.dlg [data-close]').first.click()
    # reload A keeps signed in + data
    A.reload(); A.wait_for_timeout(1500); ok(not A.is_visible('#auth') and A.inner_text('#schName')=='KINZUDI SECONDARY SCHOOL','stays signed in after reload')
    # sign out
    A.goto(U+'#data'); A.wait_for_timeout(300); A.click('[data-act=signOut]'); A.wait_for_timeout(300); A.click('.dlg [data-x="1"]'); A.wait_for_timeout(1500)
    ok(A.is_visible('#auth') and A.evaluate("localStorage.getItem('srs-v1')") is None,'sign out removes data from device')
    # wrong password
    A.fill('#a_em','reuben@test.tz'); A.fill('#a_pw','wrong'); A.click('#a_btn'); A.wait_for_timeout(500); ok('Wrong email or password' in A.inner_text('#a_msg'),'wrong password message')
    A.fill('#a_pw','password123'); A.click('#a_btn'); A.wait_for_timeout(2500); ok(A.inner_text('#schName')=='KINZUDI SECONDARY SCHOOL','sign back in restores data from online')
    B.screenshot(path='shots/c-phone2.png'); A.screenshot(path='shots/c-desk.png')
    b.close()
print('ERRORS',errs)
