# Innovista Shule: School Results served at /results/ shares the Hub's one sign-in.
# Run from the repo root:  python3 tests/hub_test.py   (needs: pip install playwright; playwright install chromium)
import json, os, sys, uuid, threading, tempfile, functools, http.server, urllib.parse as up
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SUPA = 'https://fdfezzqqzdqoxbkweffo.supabase.co'
HK = 'sb-fdfezzqqzdqoxbkweffo-auth-token'
USERS = {'u1': {'email': 'mwalimu@kinzudi.test', 'pw': 'mwalimu2026'}}
TOK, REF, CALLS, UPLOADS = {}, {}, [], []
OWNER = [False]

def session(uid):
    a, r = 'acc-' + uuid.uuid4().hex, 'ref-' + uuid.uuid4().hex
    TOK[a] = uid; REF[r] = uid
    import time
    return {'access_token': a, 'refresh_token': r, 'expires_in': 3600, 'expires_at': int(time.time()) + 3600, 'token_type': 'bearer', 'user': {'id': uid, 'email': USERS[uid]['email']}}

def handler(route, req):
    u = up.urlparse(req.url); q = up.parse_qs(u.query); p = u.path; CALLS.append(req.method + ' ' + p)
    body = json.loads(req.post_data) if req.post_data else None
    uid = TOK.get(req.headers.get('authorization', '').replace('Bearer ', ''))
    J = lambda o, st=200: route.fulfill(status=st, content_type='application/json', body=json.dumps(o))
    if p == '/auth/v1/token':
        if q['grant_type'][0] == 'password':
            for i, x in USERS.items():
                if x['email'] == body['email'] and x['pw'] == body['password']: return J(session(i))
            return J({'error_description': 'Invalid login credentials'}, 400)
        i = REF.pop(body['refresh_token'], None)          # refresh tokens work once only
        return J(session(i)) if i else J({'error_description': 'Invalid Refresh Token'}, 400)
    if p == '/auth/v1/user': return J({'id': uid, 'email': USERS[uid]['email']}) if uid else J({'msg': 'no'}, 401)
    if p == '/auth/v1/logout': return J({})
    if not uid: return J({'message': 'permission denied'}, 401)
    if p == '/rest/v1/rpc/srs_my_access': return J({'owner': OWNER[0], 'admin_schools': [], 'school': None})
    if p.startswith('/rest/v1/rpc'): return J(None)
    if p == '/rest/v1/members' and 'school_id' in q.get('select', [''])[0]: return J([{'school_id': 'sch'}])
    if p == '/rest/v1/school_exams': return J([{'id': 'se1', 'title': 'FORM ONE TERMINAL', 'form': 1, 'term': 'I', 'year': 2027, 'max_mark': 50, 'subject_ids': ['gBIO', 'gKIS'], 'status': 'open'}])
    if p == '/rest/v1/school_subjects': return J([{'id': 'gBIO', 'name': 'Biology', 'code': 'BIO'}, {'id': 'gKIS', 'name': 'Kiswahili', 'code': 'KISW'}])
    if p == '/rest/v1/school_exam_marks': return J([{'student_id': 'r1', 'subject_id': 'gBIO', 'mark': 40, 'absent': False}, {'student_id': 'r9', 'subject_id': 'gBIO', 'mark': 25, 'absent': False},
                                                    {'student_id': 'r1', 'subject_id': 'gKIS', 'mark': 30, 'absent': False}])
    if p == '/rest/v1/school_students' and 'id' in q: return J([{'id': 'r1', 'name': 'ASHA JUMA', 'sex': 'F', 'stream_id': 'sA', 'parent_phone': ''}, {'id': 'r9', 'name': 'Kassim Yusuf', 'sex': 'M', 'stream_id': 'sB', 'parent_phone': ''}])
    if p == '/rest/v1/school_streams': return J([{'id': 'sA', 'form': 1, 'name': 'A'}, {'id': 'sB', 'form': 1, 'name': 'B'}, {'id': 'x2', 'form': 2, 'name': 'A'}])
    if p == '/rest/v1/school_students':
        f = q.get('form', ['eq.1'])[0][3:]
        rows = [{'id': 'r1', 'name': 'ASHA JUMA', 'sex': 'F', 'parent_phone': '0712000000', 'stream_id': 'sA'}, {'id': 'r2', 'name': 'Zuhura Ally Kassim', 'sex': 'F', 'parent_phone': '0716643637', 'stream_id': 'sB'},
                {'id': 'r3', 'name': 'Peter Paul', 'sex': 'M', 'parent_phone': '', 'stream_id': 'sA'}] if f == '1' else []
        return J(rows)
    if p == '/rest/v1/srs_data' and req.method in ('POST', 'PATCH'):
        UPLOADS.append(body); return J([{'rev': 1 if req.method == 'POST' else body.get('rev', 2)}], 201)
    return J([])

# serve the app at /results/ (as on the Hub) and at /own/ (its own address)
srv = tempfile.mkdtemp(); os.symlink(ROOT, os.path.join(srv, 'results')); os.symlink(ROOT, os.path.join(srv, 'own'))
class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
httpd = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=srv))
threading.Thread(target=httpd.serve_forever, daemon=True).start()
BASE = 'http://127.0.0.1:%d' % httpd.server_address[1]

fails = 0; n = 0
def ok(c, m):
    global fails, n; n += 1
    if not c: fails += 1; print('HUB FAIL', m)

def hub_session():
    s = session('u1'); s['user']['user_metadata'] = {'full_name': 'Reuben Maige Lyebu'}; return s

with sync_playwright() as pw:
    b = pw.chromium.launch()
    def page(seed=None):
        c = b.new_context(); c.route(SUPA + '/**', handler); c.route('**fonts.g**', lambda r: r.abort())
        pg = c.new_page()
        if seed is not None:
            pg.goto(BASE + '/results/missing.txt'); pg.evaluate('([k,v]) => localStorage.setItem(k, v)', [HK, json.dumps(seed)])
        return pg
    auth_shown = lambda pg: pg.is_visible('#auth')

    store = lambda pg, k: pg.evaluate('k => JSON.parse(localStorage.getItem(k))', k)
    # 1. signed in on the Hub only: School Results opens without its own sign-in
    h1 = hub_session(); A = page(h1); A.goto(BASE + '/results/'); A.wait_for_timeout(1200)
    ok(not auth_shown(A) and (store(A, 'srs-session-v1') or {}).get('access_token') == h1['access_token'], 'Hub sign-in reused, no second sign-in')
    ok(A.get_attribute('#shule-home', 'href') == '/' and A.is_visible('#shule-home'), 'inside Innovista Shule: a button back to its home')

    # 2. an expired sign-in is refreshed and written back to the Hub copy, keeping the Hub user details
    A.evaluate("""k => { for (const key of [k, 'srs-session-v1']) { const s = JSON.parse(localStorage.getItem(key)); s.expires_at = 0; localStorage.setItem(key, JSON.stringify(s)); } }""", HK)
    old = store(A, HK)['refresh_token']; A.reload(); A.wait_for_timeout(1500)
    hub, own = store(A, HK), store(A, 'srs-session-v1')
    ok(hub['refresh_token'] != old and hub['refresh_token'] == own['refresh_token'], 'refresh written back to the Hub copy')
    ok(hub['user'].get('user_metadata', {}).get('full_name') == 'Reuben Maige Lyebu', 'Hub user details kept')
    # 3. another app refreshed first: the newer Hub tokens are taken, no extra refresh
    fresh = session('u1'); REF.pop(hub['refresh_token'], None)
    A.evaluate("""([k, a, r, e]) => { const h = JSON.parse(localStorage.getItem(k)); Object.assign(h, {access_token: a, refresh_token: r, expires_at: e}); localStorage.setItem(k, JSON.stringify(h));
      const s = JSON.parse(localStorage.getItem('srs-session-v1')); s.expires_at = 0; localStorage.setItem('srs-session-v1', JSON.stringify(s)); }""", [HK, fresh['access_token'], fresh['refresh_token'], fresh['expires_at']])
    before = len(CALLS); A.reload(); A.wait_for_timeout(1500)
    ok(store(A, 'srs-session-v1')['access_token'] == fresh['access_token'] and not any('/token' in c for c in CALLS[before:]), 'newer Hub tokens adopted, no extra refresh')
    # 3b. an online save carries the Hub's home-screen summary of the latest exam
    A.goto(BASE + '/results/#school'); A.wait_for_timeout(500)
    A.fill('[data-b="settings.school.name"]', 'KINZUDI SECONDARY SCHOOL'); A.dispatch_event('[data-b="settings.school.name"]', 'change')
    A.wait_for_timeout(500); A.click('#save'); A.wait_for_timeout(2500)
    hubs = [u['data'].get('hub') for u in UPLOADS if u and u.get('data')]
    ok(hubs and hubs[-1] and hubs[-1]['school'] == 'KINZUDI SECONDARY SCHOOL', 'online save carries the summary (%s)' % (hubs[-1] if hubs else None))
    ok(hubs and hubs[-1] and (hubs[-1]['exam'] is None or ('div' in hubs[-1] and 'students' in hubs[-1])), 'summary has the exam, students and divisions')
    # 4. sign out on the Hub clears every app and returns to the Hub home
    A.evaluate("localStorage.setItem('subjectTeacherSystem_session_v1', '{}')")
    A.goto(BASE + '/results/#data'); A.wait_for_timeout(500); A.click('[data-act=signOut]'); A.wait_for_timeout(400)
    A.click('.dlg [data-x="1"]'); A.wait_for_timeout(1500)
    ok(A.url.rstrip('/') == BASE, 'sign-out returns to the Hub home (got ' + A.url + ')')
    left = A.evaluate("k => [localStorage.getItem(k), localStorage.getItem('srs-session-v1'), localStorage.getItem('subjectTeacherSystem_session_v1')]", HK)
    ok(left == [None, None, None], 'sign-out clears the Hub, Results and STS sign-ins')
    # 5. on the app's own address the Hub copy is ignored (nothing changes there)
    B = page(hub_session()); B.goto(BASE + '/own/'); B.wait_for_timeout(1200)
    ok(auth_shown(B) and store(B, 'srs-session-v1') is None, 'own address: own sign-in as before')
    ok(B.query_selector('#shule-home') is None, 'own address: no Innovista Shule button')
    # 6. with an exam and marks, the summary reports the latest exam's students, divisions and average (Core.compute)
    subs = ['BIO', 'CHE', 'PHY', 'MAT', 'ENG', 'KIS', 'CIV']
    studs = [{'id': 's1', 'first': 'ASHA', 'last': 'JUMA', 'sex': 'F'}, {'id': 's2', 'first': 'BARAKA', 'last': 'ALI', 'sex': 'M'}, {'id': 's3', 'first': 'CHAUSIKU', 'last': 'MUSA', 'sex': 'F'}]
    exam = {'id': 'e1', 'created': 1, 'title': 'FORM ONE TERMINAL EXAMINATION RESULTS', 'className': 'FORM ONE', 'term': 'I', 'year': '2027', 'passMark': 50, 'useCA': False, 'caWeight': 50,
            'bestMode': 'average', 'bestDivs': ['I', 'II', 'III'], 'criteria': [1, 2, 3], 'subjects': [{'id': x, 'name': x, 'short': x} for x in subs], 'streams': [], 'combos': [], 'students': studs}
    marks = {x: {'s1': {'ex': 88}, 's2': {'ex': 52}, 's3': {'ex': 18}} for x in subs}
    del UPLOADS[:]
    E = page(hub_session()); E.evaluate('v => localStorage.setItem("srs-v1", v)', json.dumps({'settings': {'school': {'name': 'KINZUDI SECONDARY SCHOOL'}}, 'exams': {'e1': exam}, 'marks': {'e1': marks}, 'beh': {}, 'cur': 'e1', 'stamps': {}}))
    E.goto(BASE + '/results/'); E.wait_for_timeout(2500)
    hs = [u['data'].get('hub') for u in UPLOADS if u and u.get('data')]
    h = hs[-1] if hs else {}
    ok(h.get('exam', {}) and h['exam']['title'] == 'FORM ONE TERMINAL EXAMINATION RESULTS' and h['students'] == 3 and h['sat'] == 3, 'summary names the exam and counts 3 students (%s)' % h)
    ok(sum(h.get('div', {}).values()) == 3 and h.get('avg') is not None, 'divisions add up to the students, with an average')
    ok(not any(u['data'].get('stsMarks') for u in UPLOADS if u and u.get('data')), 'not the owner: no marks published for STS')
    # 6b. a newer exam that is only set up (no marks yet) doesn't hide the exam with results
    e2 = dict(exam, id='e2', created=2, title='FORM ONE ANNUAL EXAMINATION RESULTS', students=[])
    del UPLOADS[:]
    G = page(hub_session()); G.evaluate('v => localStorage.setItem("srs-v1", v)', json.dumps({'settings': {'school': {'name': 'KINZUDI SECONDARY SCHOOL'}}, 'exams': {'e1': exam, 'e2': e2}, 'marks': {'e1': marks}, 'beh': {}, 'cur': 'e2', 'stamps': {}}))
    G.goto(BASE + '/results/'); G.wait_for_timeout(2500)
    hs = [u['data'].get('hub') for u in UPLOADS if u and u.get('data')]
    h = hs[-1] if hs else {}
    ok(h.get('exam') and h['exam']['id'] == 'e1' and h['students'] == 3, 'summary skips the newer empty exam (%s)' % (h.get('exam') if h else None))
    cl = h.get('classes') or []
    ok(len(cl) == 1 and cl[0]['id'] == 'e1' and cl[0]['marked'] == 21 and cl[0]['sat'] == 3, 'one row per class: Form One uses the exam with marks (%s)' % cl)
    # a link from the hub opens the named exam (own account)
    G.goto(BASE + '/results/?open=u1&exam=e2#home'); G.wait_for_timeout(2500)
    ok('open=' not in G.url and 'FORM ONE ANNUAL EXAMINATION RESULTS' in G.inner_text('body'), 'hub link opens that exam and tidies the address (%s)' % G.url)
    # 7. the system owner: final marks per exam, subject and student are published for STS's "Pull from Results"
    OWNER[0] = True; del UPLOADS[:]
    F = page(hub_session()); F.evaluate('v => localStorage.setItem("srs-v1", v)', json.dumps({'settings': {'school': {'name': 'KINZUDI SECONDARY SCHOOL'}}, 'exams': {'e1': exam}, 'marks': {'e1': marks}, 'beh': {}, 'cur': 'e1', 'stamps': {}}))
    F.goto(BASE + '/results/'); F.wait_for_timeout(6000)
    sm = [u['data'].get('stsMarks') for u in UPLOADS if u and u.get('data') and u['data'].get('stsMarks')]
    e1 = sm[-1][0] if sm else {}
    st = {x['name']: x['m'] for x in e1.get('students', [])}
    ok(e1.get('title') == 'FORM ONE TERMINAL EXAMINATION RESULTS' and [x['id'] for x in e1['subjects']][:2] == ['BIO', 'CHE'], 'owner: exam and subjects published for STS')
    ok(st.get('ASHA JUMA', {}).get('BIO') == 88 and st.get('CHAUSIKU MUSA', {}).get('CIV') == 18, 'owner: final marks per student and subject (%s)' % list(st.items())[:1])
    # 8. pull a class from the school's student list (Innovista Shule): matched by name, streams kept
    F.goto(BASE + '/results/#students'); F.wait_for_timeout(1500)
    n0 = F.evaluate('JSON.parse(localStorage.getItem("srs-v1")).exams.e1.students.length')
    F.click('[data-act=regPull]'); F.wait_for_timeout(1000)
    ok(F.input_value('#rpF') == '1', 'form taken from the exam class (FORM ONE)')
    F.uncheck('.rpS[value=sB]'); F.click('#rpGo'); F.wait_for_timeout(1000)
    out = F.inner_text('#rpOut')
    ok('1 will be added' in out and '1 already here, sex/stream/phone filled' in out, 'preview: Peter new, Asha matched; stream B left out (%s)' % out)
    F.click('#rpGo'); F.wait_for_timeout(1200)
    sts = F.evaluate('JSON.parse(localStorage.getItem("srs-v1")).exams.e1.students')
    pp = next((x for x in sts if x['first'] == 'PETER'), {}); aj = next((x for x in sts if x['first'] == 'ASHA'), {})
    ok(len(sts) == n0 + 1 and pp.get('last') == 'PAUL' and pp.get('stream') == 'A' and pp.get('sex') == 'M' and aj.get('stream') == 'A' and aj.get('regId') == 'r1', 'Peter added in stream A; Asha linked and given her stream (%s)' % pp)
    # 9. pull marks that subject teachers entered in Innovista Shule
    F.goto(BASE + '/results/#marks'); F.wait_for_timeout(1500)
    F.click('[data-act=pullMarks]'); F.wait_for_timeout(1000); F.click('#pmGo'); F.wait_for_timeout(1200)
    out = F.inner_text('#pmOut')
    ok('3 mark(s)' in out and 'BIO 2' in out and 'KIS 1' in out and '1 not in this exam' in out, 'preview: Biology and Kiswahili matched by name, Kassim new (%s)' % out)
    F.click('#pmGo'); F.wait_for_timeout(1200)
    st = F.evaluate('JSON.parse(localStorage.getItem("srs-v1"))')
    e1 = st['exams']['e1']; aj = next(x for x in e1['students'] if x['first'] == 'ASHA'); ky = next((x for x in e1['students'] if x['first'] == 'KASSIM'), {})
    ok(st['marks']['e1']['BIO'][aj['id']]['ex'] == 80 and st['marks']['e1']['BIO'][ky.get('id', '-')]['ex'] == 50, 'marks out of 50 scaled to 100 and put in; Kassim added (%s)' % st['marks']['e1']['BIO'].get(aj['id']))
    b.close()
httpd.shutdown()
print(('%d OF %d HUB CHECKS FAILED' % (fails, n)) if fails else 'ALL %d HUB CHECKS PASSED' % n)
sys.exit(1 if fails else 0)
