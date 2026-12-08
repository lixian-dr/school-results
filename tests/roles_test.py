import json, time, uuid, urllib.parse as up, threading, random
from playwright.sync_api import sync_playwright
SUPA='https://fdfezzqqzdqoxbkweffo.supabase.co'
USERS={}; TOK={}; DATA={}; SNAPS=[]; OWNERS=set(); SCHOOLS={}; ADMINS=set(); MEMBERS={}; LOCK=threading.RLock()
now=lambda: time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime())
def sess(uid):
    t='tok-'+uuid.uuid4().hex; TOK[t]=uid
    return {'access_token':t,'refresh_token':'r-'+t,'expires_in':3600,'user':{'id':uid,'email':USERS[uid]['email']}}
is_owner=lambda u: u in OWNERS
admin_sees=lambda u,t: t in MEMBERS and (u,MEMBERS[t]) in ADMINS
can_read=lambda u,t: u==t or is_owner(u) or admin_sees(u,t)
def handler(route, req):
  with LOCK:
    u=up.urlparse(req.url); q=up.parse_qs(u.query); path=u.path
    body=json.loads(req.post_data) if req.post_data else None
    uid=TOK.get(req.headers.get('authorization','').replace('Bearer ',''))
    def J(o,st=200): route.fulfill(status=st,content_type='application/json',body=json.dumps(o))
    def E(msg,st=400): J({'message':msg},st)
    if path=='/auth/v1/signup':
        i=str(uuid.uuid4()); USERS[i]={'email':body['email'],'pw':body['password']}; return J(sess(i))
    if path=='/auth/v1/token':
        if q['grant_type'][0]=='password':
            for i,x in USERS.items():
                if x['email']==body['email'] and x['pw']==body['password']: return J(sess(i))
            return J({'error_description':'Invalid login credentials'},400)
        t=body['refresh_token'][2:]; return J(sess(TOK[t])) if t in TOK else E('bad',400)
    if path=='/auth/v1/user': return J({'id':uid,'email':USERS[uid]['email']}) if uid else E('no',401)
    if path=='/auth/v1/logout': return J({})
    if not uid: return E('permission denied',401)
    if path.startswith('/rest/v1/rpc/'):
        fn=path.split('/')[-1]; a=body or {}
        if fn=='srs_my_access':
            sc=SCHOOLS.get(MEMBERS.get(uid))
            return J({'owner':is_owner(uid),'admin_schools':[{'id':s['id'],'name':s['name'],'code':s['code']} for s in SCHOOLS.values() if (uid,s['id']) in ADMINS],
                      'school':({'id':sc['id'],'name':sc['name'],'admins':sum(1 for x in ADMINS if x[1]==sc['id'])} if sc else None)})
        if fn=='srs_join_school':
            s=[s for s in SCHOOLS.values() if s['code']==a['p_code'].strip().upper()]
            if not s: return E('No school has this code. Check the code with your school admin.')
            MEMBERS[uid]=s[0]['id']; return J({'id':s[0]['id'],'name':s[0]['name']})
        if fn in('srs_create_school','srs_grant_admin','srs_revoke_admin','srs_new_school_code','srs_delete_school','srs_remove_member','srs_rename_school') and not is_owner(uid): return E('Only the system owner can do this')
        if fn=='srs_create_school':
            i=str(uuid.uuid4()); SCHOOLS[i]={'id':i,'name':a['p_name'].upper(),'code':a['p_name'][:3].upper()+'-%04d'%random.randint(0,9999)}; return J(SCHOOLS[i])
        if fn=='srs_grant_admin':
            us=[i for i,x in USERS.items() if x['email']==a['p_email'].lower()]
            if not us: return E('No confirmed account with this email yet. Ask the person to create an account in the app first.')
            ADMINS.add((us[0],a['p_school'])); return J({'user_id':us[0]})
        if fn=='srs_revoke_admin': ADMINS.discard((a['p_user'],a['p_school'])); return J(None)
        if fn=='srs_remove_member': MEMBERS.pop(a['p_user'],None); return J(None)
        if fn=='srs_list_schools':
            return J([{**s,'teachers':sum(1 for v in MEMBERS.values() if v==s['id']),'admins':[{'user_id':x[0],'email':USERS[x[0]]['email']} for x in ADMINS if x[1]==s['id']]} for s in SCHOOLS.values() if is_owner(uid) or (uid,s['id']) in ADMINS])
        if fn=='srs_list_teachers':
            out=[]
            for t in set(DATA)|set(MEMBERS):
                if not(is_owner(uid) or admin_sees(uid,t)): continue
                d=DATA.get(t); sc=SCHOOLS.get(MEMBERS.get(t))
                out.append({'user_id':t,'email':USERS[t]['email'],'school_id':sc and sc['id'],'school_name':sc and sc['name'],'updated_at':d and d['updated_at'],'rev':d and d['rev'],'school':d and d['data'].get('settings',{}).get('school',{}).get('name'),'exams':len((d or {'data':{}})['data'].get('exams',{}))})
            return J(out)
        return E('rpc not mocked '+fn,404)
    if path=='/rest/v1/srs_members' and req.method=='DELETE':
        t=q['user_id'][0][3:]
        if t==uid or is_owner(uid): MEMBERS.pop(t,None)
        return J(None,204)
    if path=='/rest/v1/srs_data':
        t=q.get('user_id',['eq.'+uid])[0][3:]
        if req.method=='GET':
            if not can_read(uid,t): return J([])
            return J([DATA[t]] if t in DATA else [])
        if req.method=='POST':
            if uid in DATA: return E('dup',409)
            DATA[uid]={'data':body['data'],'rev':1,'device':body.get('device'),'updated_at':now()}; return J([{'rev':1}],201)
        if req.method=='PATCH':
            if not(t==uid or is_owner(uid)): return J([])
            base=int(q['rev'][0][3:]); row=DATA.get(t)
            if not row or row['rev']!=base: return J([])
            if body['rev']!=base+1: return E('rev')
            row.update(data=body['data'],rev=body['rev'],device=body.get('device'),updated_at=now()); return J([{'rev':row['rev']}])
    if path=='/rest/v1/srs_snapshots':
        if req.method=='POST':
            owner_of=body.get('user_id',uid)
            if owner_of!=uid and not is_owner(uid): return E('rls',403)
            SNAPS.append({'id':len(SNAPS)+1,'user_id':owner_of,'data':body['data'],'note':body.get('note','daily'),'created_at':now()}); return J(None,201)
        mine=[s for s in SNAPS if s['user_id']==uid]
        if 'id' in q: mine=[s for s in mine if str(s['id'])==q['id'][0][3:]]
        if 'note' in q: mine=[s for s in mine if s['note']==q['note'][0][3:]]
        mine=sorted(mine,key=lambda s:-s['id'])
        if 'limit' in q: mine=mine[:int(q['limit'][0])]
        sel=q.get('select',['*'])[0].split(',')
        return J([{k:s[k] for k in sel} for s in mine])
    return E('not mocked '+path,404)
errs=[]
U='http://localhost:8766/'
def page(b,w=1280,h=860):
    c=b.new_context(viewport={'width':w,'height':h},accept_downloads=True); c.route(SUPA+'/**',handler); c.route('**fonts.g**',lambda r:r.abort())
    p=c.new_page(); p.set_default_timeout(8000); p.on('pageerror',lambda e: errs.append(str(e))); p.on('console',lambda m: m.type=='error' and 'ERR_FAILED' not in m.text and '400' not in m.text and errs.append(m.text)); return p
def signup(p,email):
    p.goto(U); p.wait_for_timeout(600); p.click('[data-av=up]'); p.fill('#a_em',email); p.fill('#a_pw','password123'); p.fill('#a_pw2','password123'); p.click('#a_btn'); p.wait_for_timeout(800)
uid_of=lambda e:[i for i,x in USERS.items() if x['email']==e][0]
ok=lambda c,m: print(('PASS ' if c else 'FAIL ')+m)
with sync_playwright() as pw:
    b=pw.chromium.launch()
    import playwright

    O=page(b); signup(O,'rlyebu05@gmail.com'); OWNERS.add(uid_of('rlyebu05@gmail.com'))
    O.goto(U+'#data'); O.wait_for_timeout(300); O.set_input_files('#impFile','in/f1.xlsx'); O.wait_for_timeout(5000)
    T=page(b); signup(T,'teacher@test.tz')
    T.goto(U+'#school'); T.wait_for_timeout(300); T.fill('[data-b="settings.school.name"]','MWENGE SECONDARY'); T.goto(U+'#data'); T.wait_for_timeout(300); T.set_input_files('#impFile','in/f1.xlsx'); T.wait_for_timeout(5000)
    T.wait_for_timeout(3000); tid=uid_of('teacher@test.tz'); ok(tid in DATA,'teacher saved online')
    A=page(b); signup(A,'kivuyozwd19@gmail.com')
    # owner: admin page
    O.reload(); O.wait_for_timeout(1500)
    ok(O.is_visible('#navAdmin'),'owner sees Admin in the menu')
    ok(not T.is_visible('#navAdmin'),'teacher does not see Admin')
    O.goto(U+'#admin'); O.wait_for_timeout(1200)
    ok('teacher@test.tz' in O.inner_text('#main'),'owner sees teacher in list')
    O.fill('#newSchool','Kinzudi Secondary School'); O.click('[data-act=createSchool]'); O.wait_for_timeout(1000)
    code=list(SCHOOLS.values())[0]['code']; ok(code in O.inner_text('#main'),'school created with code '+code)
    sid=list(SCHOOLS)[0]
    O.fill(f'[data-newadmin="{sid}"]','nobody@test.tz'); O.click('[data-act=grantAdmin]'); O.wait_for_timeout(600)
    ok(not ADMINS,'unknown email refused as admin')
    O.fill(f'[data-newadmin="{sid}"]','kivuyozwd19@gmail.com'); O.click('[data-act=grantAdmin]'); O.wait_for_timeout(1000)
    ok((uid_of('kivuyozwd19@gmail.com'),sid) in ADMINS,'admin granted'); O.screenshot(path='shots/r-owner-admin.png',full_page=True)
    # teacher joins
    T.goto(U+'#data'); T.wait_for_timeout(800)
    ok('only you and the system owner' in T.inner_text('#main'),'teacher told who can see results (before joining)')
    T.fill('#joinCode',code.lower()); T.click('[data-act=joinSchool]'); T.wait_for_timeout(1000)
    ok(MEMBERS.get(tid)==sid and 'You joined' in T.inner_text('#main'),'teacher joined with code')
    T.screenshot(path='shots/r-teacher-school.png')
    # admin views
    A.reload(); A.wait_for_timeout(1500); ok(A.is_visible('#navAdmin'),'admin sees Admin menu')
    A.goto(U+'#admin'); A.wait_for_timeout(1200)
    lst=A.inner_text('#main'); ok('teacher@test.tz' in lst and 'rlyebu05' not in lst,'admin sees only their school teacher')
    ok(A.locator('[data-act=createSchool]').count()==0 and A.locator('[data-act=grantAdmin]').count()==0,'admin cannot add schools or admins')
    A.click('[data-act=openT]'); A.wait_for_timeout(1200)
    ok('Viewing the results of teacher@test.tz' in A.inner_text('#main'),'admin view-only banner')
    ok(A.inner_text('#schName')=='MWENGE SECONDARY','admin sees teacher data')
    A.goto(U+'#marks'); A.wait_for_timeout(500); ok(A.locator('input[data-m]').first.is_disabled(),'marks locked for admin')
    A.goto(U+'#reports'); A.wait_for_timeout(500); A.click('[data-k=cards]'); A.wait_for_timeout(400)
    ok(not A.locator('[data-act=printNow]').is_disabled() and not A.locator('[data-o=who]').is_disabled(),'admin can choose student and print')
    with A.expect_download() as d: A.click('[data-act=xlsx]')
    ok(d.value.suggested_filename.endswith('.xlsx'),'admin downloads Excel')
    with A.expect_download() as d: A.click('[data-act=print]')
    ok(d.value.suggested_filename.endswith('.html'),'admin downloads printable file')
    A.screenshot(path='shots/r-admin-view.png')
    rev_before=DATA[tid]['rev']; A.wait_for_timeout(2500); ok(DATA[tid]['rev']==rev_before,'admin view did not change teacher data')
    A.click('[data-act=exitInspect]'); A.wait_for_timeout(800); ok(A.inner_text('#schName')!='MWENGE SECONDARY' and A.evaluate("localStorage.getItem('srs-v1')") is None,'admin back to own results, teacher data not kept'); A.wait_for_timeout(3500); ok(uid_of('kivuyozwd19@gmail.com') not in DATA,'teacher data not saved into admin account')
    # owner edits teacher
    O.goto(U+'#admin'); O.click('[data-act=reloadAdmin]'); O.wait_for_timeout(1200)
    O.click(f'[data-act=openT][data-user="{tid}"]'); O.wait_for_timeout(1200)
    ok('Editing the results of teacher@test.tz' in O.inner_text('#main'),'owner edit banner')
    O.goto(U+'#school'); O.wait_for_timeout(300); f=O.locator('[data-b="settings.school.head"]'); f.fill('Corrected by owner'); O.wait_for_timeout(3500)
    ok(DATA[tid]['data']['settings']['school']['head']=='Corrected by owner' and DATA[tid]['data'].get('ownerEdit'),'owner edit saved to teacher with note')
    ok(any(s['user_id']==tid and 'system owner' in s['note'] for s in SNAPS),'copy kept in teacher history before edit')
    own_head_before=O.evaluate("JSON.parse(localStorage.getItem('srs-v1')).settings.school.name")
    ok(own_head_before=='KINZUDI SECONDARY SCHOOL','owner own data on device untouched while editing teacher')
    O.click('[data-act=exitInspect]'); O.wait_for_timeout(1000)
    ok(O.inner_text('#schName')=='KINZUDI SECONDARY SCHOOL','owner back to own results')
    ok(DATA[uid_of('rlyebu05@gmail.com')]['data']['settings']['school']['name']=='KINZUDI SECONDARY SCHOOL','owner online data not mixed up')
    # teacher sees note
    T.click('#save'); T.wait_for_timeout(1500); T.goto(U+'#home'); T.wait_for_timeout(400)
    ok('system owner changed your results' in T.inner_text('#main'),'teacher sees owner-change note')
    T.goto(U+'#school'); T.wait_for_timeout(300); ok(T.locator('[data-b="settings.school.head"]').input_value()=='Corrected by owner','teacher has corrected value')
    T.screenshot(path='shots/r-teacher-note.png')
    # conflict: owner opens, teacher edits first, owner edit refused
    O.goto(U+'#admin'); O.wait_for_timeout(500); O.click(f'[data-act=openT][data-user="{tid}"]'); O.wait_for_timeout(1000)
    T.fill('[data-b="settings.school.city"]','Teacher city'); T.wait_for_timeout(4000)
    O.goto(U+'#school'); O.wait_for_timeout(300); O.fill('[data-b="settings.school.city"]','Owner city'); O.wait_for_timeout(3500)
    ok(DATA[tid]['data']['settings']['school']['city']=='Teacher city' and 'not saved' in O.inner_text('#main').lower(),'owner cannot overwrite newer teacher change')
    O.click('[data-act=exitInspect]'); O.wait_for_timeout(800)
    # leave school
    T.goto(U+'#data'); T.wait_for_timeout(600); T.click('[data-act=leaveSchool]'); T.click('.dlg [data-x="1"]'); T.wait_for_timeout(1000)
    ok(tid not in MEMBERS,'teacher can leave school')
    A.goto(U+'#admin'); A.click('[data-act=reloadAdmin]'); A.wait_for_timeout(1200); ok('teacher@test.tz' not in A.inner_text('#main'),'admin no longer sees teacher after leaving')
    m=page(b,390,844); m.goto(U); m.wait_for_timeout(500); m.fill('#a_em','rlyebu05@gmail.com'); m.fill('#a_pw','password123'); m.click('#a_btn'); m.wait_for_timeout(2500)
    m.goto(U+'#admin'); m.wait_for_timeout(1500); m.screenshot(path='shots/r-mobile-admin.png',full_page=True)
    b.close()
print('ERRORS',errs)
