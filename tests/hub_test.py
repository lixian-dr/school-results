# Innovista Shule: School Results served at /results/ shares the Hub's one sign-in.
# Run from the repo root:  python3 tests/hub_test.py   (needs: pip install playwright; playwright install chromium)
import json, os, sys, uuid, threading, tempfile, functools, http.server, urllib.parse as up
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SUPA = 'https://fdfezzqqzdqoxbkweffo.supabase.co'
HK = 'sb-fdfezzqqzdqoxbkweffo-auth-token'
USERS = {'u1': {'email': 'mwalimu@kinzudi.test', 'pw': 'mwalimu2026'}}
TOK, REF, CALLS = {}, {}, []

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
    if p.startswith('/rest/v1/rpc'): return J(None)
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
    b.close()
httpd.shutdown()
print(('%d OF %d HUB CHECKS FAILED' % (fails, n)) if fails else 'ALL %d HUB CHECKS PASSED' % n)
sys.exit(1 if fails else 0)
