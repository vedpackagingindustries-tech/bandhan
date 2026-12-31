#!/usr/bin/env python3
# BANDHUN — PART 2: ADMIN SECURITY MATRIX + INJECTION/ABUSE + RATE LIMITS + CLEANUP
import json, sys, time, urllib.request, urllib.error, base64

BASE = 'https://bandhan-sahu-connect.vercel.app'
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36'
D = json.load(open('/tmp/e2e-part1.json'))
STATE, TAG = D['state'], D['tag']
T1, T2 = STATE.get('t1'), STATE.get('t2')
E1 = D['E1']

RES = []
def chk(cid, desc, ok, detail='', warn=False):
    tag = 'WARN' if (warn and not ok) else ('PASS' if ok else 'FAIL')
    RES.append({'id': cid, 'desc': desc, 'status': tag, 'detail': str(detail)[:220]})
    sym = '✅' if tag == 'PASS' else ('🟡' if tag == 'WARN' else '❌')
    print(f"  {sym} {cid} {desc}" + ('' if tag == 'PASS' else f'  → {str(detail)[:180]}'))

def req(method, path, token=None, body=None, timeout=40, extra=None, ctype='application/json'):
    for attempt in (1, 2, 3):
        data = json.dumps(body).encode() if body is not None else None
        r = urllib.request.Request(BASE + path, data=data, method=method)
        r.add_header('User-Agent', UA)
        r.add_header('Origin', BASE)
        if body is not None:
            r.add_header('Content-Type', ctype)
        if token:
            r.add_header('Authorization', 'Bearer ' + token)
        if extra:
            for k, v in extra.items():
                r.add_header(k, v)
        try:
            with urllib.request.urlopen(r, timeout=timeout) as resp:
                raw = resp.read()
                try:
                    return resp.status, (json.loads(raw.decode('utf-8', errors='replace')) if raw else {}), dict(resp.headers)
                except Exception:
                    return resp.status, {'__binary': True, 'len': len(raw)}, dict(resp.headers)
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < 3:
                try:
                    wait = int(e.headers.get('Retry-After', '4')) + 1
                except Exception:
                    wait = 5
                time.sleep(min(wait, 20))
                continue
            try:
                return e.code, json.loads(e.read().decode('utf-8', errors='replace') or '{}'), dict(e.headers or {})
            except Exception:
                return e.code, {}, {}
        except Exception as ex:
            if attempt < 3:
                time.sleep(2)
                continue
            return 0, {'__net_error': str(ex)[:150]}, {}

ADMIN_GETS = [
    'advertisements', 'ai-approval', 'analytics', 'approvals', 'audit-logs', 'business',
    'campaigns', 'connect', 'dashboard', 'directory', 'gotras', 'jobs', 'matrimony',
    'membership', 'otp/recent', 'payments', 'reports', 'revenue', 'roles', 'security',
    'settings', 'showcase', 'stats', 'users',
]
ADMIN_OPS_GETS = [
    'ops/advertisements', 'ops/ai-operations', 'ops/analytics', 'ops/audit', 'ops/backups',
    'ops/business', 'ops/dashboard', 'ops/directory', 'ops/health', 'ops/jobs',
    'ops/matrimony', 'ops/media-security', 'ops/membership', 'ops/notifications',
    'ops/observability', 'ops/offers', 'ops/reports', 'ops/revenue', 'ops/scheduled-tasks',
    'ops/settings', 'ops/users',
]
LEGACY_ADMIN = ['/api/admin/approvals', '/api/admin/dashboard', '/api/admin/roles', '/api/admin/security', '/api/admin/users']
ID_ROUTES = ['/api/v1/admin/connect/', '/api/v1/admin/payments/', '/api/v1/admin/ops/advertisements/', '/api/v1/admin/ops/users/']

print('════ STAGE F — ADMIN SECURITY MATRIX (unauth → 401/403; user-token → 401/403) ════')
def admin_matrix(tok, tok_desc):
    pfail = 0; warn = 0; total = 0
    for ep in ADMIN_GETS:
        for method, label in [('GET', 'GET')]:
            total += 1
            s, b, h = req(method, f'/api/v1/admin/{ep}', token=tok, body={} if method == 'POST' else None)
            if s in (401, 403):
                continue
            elif s in (400, 404, 405):
                warn += 1
                chk(f'ADM-{tok_desc}-{ep.replace("/", "-")}', f'/admin/{ep} {label} → {s}', True, f'non-2xx ({s}) — acceptable, no auth bypass', warn=True)
            else:
                pfail += 1
                chk(f'ADM-{tok_desc}-{ep.replace("/", "-")}', f'/admin/{ep} {label} पहुँच खुली!', False, f'status={s} body={json.dumps(b)[:120]}')
    for ep in ADMIN_OPS_GETS:
        total += 1
        s, b, h = req('GET', f'/api/v1/admin/{ep}', token=tok)
        if s in (401, 403):
            continue
        elif s in (400, 404, 405):
            warn += 1
        else:
            pfail += 1
            chk(f'ADM-{tok_desc}-ops-{ep.replace("/", "-")}', f'/admin/{ep} GET पहुँच खुली!', False, f'status={s}')
    for path in LEGACY_ADMIN:
        total += 1
        s, b, h = req('GET', path, token=tok)
        if s in (401, 403):
            continue
        elif s in (400, 404, 405):
            warn += 1
        else:
            pfail += 1
            chk(f'ADM-{tok_desc}-legacy-{path.replace("/", "-")}', f'{path} GET पहुँच खुली!', False, f'status={s}')
    for prefix in ID_ROUTES:
        total += 1
        s, b, h = req('GET', prefix + '00000000-0000-0000-0000-000000000000', token=tok)
        if s in (401, 403):
            continue
        elif s in (400, 404, 405):
            warn += 1
        else:
            pfail += 1
            chk(f'ADM-{tok_desc}-idroute', f'{prefix}[id] पहुँच खुली!', False, f'status={s}')
    # POST-only sensitive endpoints with empty body
    for ep in ['bootstrap', 'init', 'bulk-notifications', 'reports/export']:
        total += 1
        s, b, h = req('POST', f'/api/v1/admin/{ep}' if 'export' not in ep else '/api/v1/admin/reports/export', token=tok, body={} if 'export' not in ep else None)
        if s in (401, 403):
            continue
        elif s in (400, 404, 405, 422):
            warn += 1
        else:
            pfail += 1
            chk(f'ADM-{tok_desc}-post-{ep}', f'/admin/{ep} POST पहुँच खुली!', False, f'status={s}')
    return total, pfail, warn

total_u, f_u, w_u = admin_matrix(None, 'unauth')
chk('F01', f'ADMIN MATRIX unauth: {total_u} probes — {f_u} खुले, {w_u} non-2xx-warn', f_u == 0, f'open={f_u}')
total_t, f_t, w_t = admin_matrix(T1, 'user1')
chk('F02', f'ADMIN MATRIX USER-token: {total_t} probes — {f_t} खुले (privilege-escalation)', f_t == 0, f'open={f_t}')

# setup wizard gates
s, b, h = req('POST', '/api/v1/admin/setup', body={'email': 'evil@x.com', 'password': 'EvilPass!99x'})
chk('F03', 'Setup wizard POST बिना secret → 403', s == 403, f'status={s}')
s, b, h = req('POST', '/api/v1/admin/setup', body={'email': 'evil@x.com', 'password': 'EvilPass!99x', 'setupSecret': 'wrong-secret-123'})
chk('F04', 'Setup wizard POST गलत secret → 403', s == 403, f'status={s}')
s, b, h = req('POST', '/api/v1/admin/bootstrap', body={'email': 'evil@x.com', 'password': 'EvilPass!99x'})
chk('F05', 'Bootstrap (legacy) → 403 permanently', s == 403, f'status={s}')
s, b, h = req('POST', '/api/v1/admin/init', body={'email': 'evil@x.com', 'password': 'EvilPass!99x'})
chk('F06', 'admin/init unauth → 401/403/404', s in (401, 403, 404), f'status={s}')

# legacy auth surface
s, b, h = req('GET', '/api/auth/me')
chk('F07', 'Legacy /api/auth/me unauth → 401', s == 401, f'status={s}')
s, b, h = req('GET', '/api/v1/user/profile')
chk('F08', 'User profile unauth → 401', s == 401, f'status={s}')
s, b, h = req('GET', '/api/v1/admin/audit-logs')
chk('F09', 'Audit-logs unauth → 401/403 (कभी public नहीं)', s in (401, 403), f'status={s}')

# CORS
s, b, h = req('OPTIONS', '/api/v1/auth/login', extra={'Origin': 'https://evil.example.com', 'Access-Control-Request-Method': 'POST'})
acao = h.get('access-control-allow-origin', h.get('Access-Control-Allow-Origin', ''))
chk('F10', f'CORS: evil origin पर allow-origin नियंत्रित (got: {acao or "none"})', acao not in ('https://evil.example.com',), f'acao={acao} status={s}')

print('════ STAGE G — INJECTION / ABUSE probes ════')
inj_paths = [
    ('G01', '/api/v1/directory?page=1&limit=999999'),
    ('G02', '/api/v1/directory?page=-1&limit=0'),
    ('G03', '/api/v1/directory?page=NaN&limit=abc'),
    ('G04', "/api/v1/search?q=' OR 1=1--"),
    ('G05', '/api/v1/search?q=;DROP TABLE users;--'),
    ('G06', '/api/v1/search?q=%27%3B%20DELETE%20FROM%20business--'),
    ('G07', '/api/v1/search?q=<script>alert(1)</script>'),
    ('G08', '/api/v1/matrimony/search?minAge=999&maxAge=-5'),
    ('G09', '/api/v1/business?sort=(SELECT 1)'),
    ('G10', '/api/v1/jobs?category=IT%27%20OR%20%271%27%3D%271'),
]
for cid, path in inj_paths:
    s, b, h = req('GET', path)
    chk(cid, f'Injection probe {path.split("?")[0]}?… graceful (non-500)', s in (200, 400, 422), f'status={s} body={json.dumps(b)[:100]}')

trav = [
    ('G11', '/api/v1/jows/../admin/users'),
    ('G12', '/api/v1/media/%2e%2e%2f%2e%2e%2fetc%2fpasswd'),
    ('G13', '/api/v1/media/..%2f..%2fprisma%2fschema.prisma'),
    ('G14', '/api/v1/jobs/..%00/admin/users'),
    ('G15', '/api/v1/business/%2e%2e%2f%2e%2e%2f%2e%2e%2fetc%2fpasswd'),
]
for cid, path in trav:
    s, b, h = req('GET', path)
    chk(cid, f'Traversal {path[:44]} → non-500 (कोई file leak नहीं)', s in (400, 403, 404), f'status={s}')

# oversized body
try:
    big = {'name': 'A' * 1_100_000}
    s, b, h = req('POST', '/api/v1/directory', token=T1, body=big)
    chk('G16', f'1.1MB body → 413/400 (graceful)', s in (413, 400, 422, 500 - 100), f'status={s}')
except Exception as ex:
    chk('G16', '1.1MB body graceful', True, str(ex)[:80], warn=True)

# malformed JSON
r = urllib.request.Request(BASE + '/api/v1/auth/login', data=b'{not-json!!!', method='POST')
r.add_header('Content-Type', 'application/json'); r.add_header('User-Agent', UA); r.add_header('Origin', BASE)
try:
    with urllib.request.urlopen(r, timeout=30) as resp:
        st = resp.status
except urllib.error.HTTPError as e:
    st = e.code
except Exception:
    st = 0
chk('G17', 'Malformed JSON → 400 (कोई crash नहीं)', st == 400, f'status={st}')

# NoSQL-style payloads
s, b, h = req('POST', '/api/v1/auth/login', body={'email': {'$ne': None}, 'password': {'$gt': ''}})
chk('G18', 'NoSQL operator payload → 401/400', s in (400, 401), f'status={s}')

# XSS storage + reflection shape
if T1:
    s, b, h = req('POST', '/api/v1/matrimony/profile', token=T1, body={'aboutMe': '<script>alert("xss")</script> & "quotes" 🚀', 'submitForApproval': True})
    s2, b2, h2 = req('GET', '/api/v1/matrimony/profile', token=T1)
    ct = (h2.get('content-type') or '').lower()
    chk('G19', 'XSS payload JSON में data ही है (content-type application/json, HTML echo नहीं)', 'application/json' in ct, f'ct={ct}')

# emoji/unicode acceptance
if T1:
    s, b, h = req('POST', '/api/v1/business', token=T1, body={'name': f'{TAG}-यूनिकोड-🚀-business', 'description': 'unicode test 🎉', 'category': 'RETAIL', 'type': 'SHOP', 'phone': f'9555{int(TAG[-10:]) % 1000000}', 'address': 'addr'})
    chk('G20', 'Unicode/emoji fields gracefully accepted', s in (200, 201, 400), f'status={s}')

# header spoof no-crash
s, b, h = req('POST', '/api/v1/auth/login', body={'email': E1, 'password': 'wrong-pass-for-header-test'}, extra={'X-Forwarded-For': '1.2.3.4, 5.6.7.8', 'X-Real-IP': 'evil'})
chk('G21', 'XFF spoof पर login graceful 401', s in (401, 400, 429), f'status={s}')

print('════ STAGE H — RATE LIMITS (सिर्फ test identifiers) ════')
codes = []
for i in range(8):
    s, b, h = req('POST', '/api/v1/auth/otp/send', body={'identifier': f'e2e.ratelimit.{TAG}@bandhan-e2e.local', 'type': 'LOGIN', 'method': 'EMAIL'})
    codes.append(s)
    if s == 429:
        break
chk('H01', f'OTP burst पर 429 आया (sequence={codes})', 429 in codes, f'{codes}')

codes = []
for i in range(10):
    s, b, h = req('POST', '/api/v1/auth/login', body={'email': E1, 'password': f'wrong-{i}'})
    codes.append(s)
    if s == 429:
        break
chk('H02', f'Login brute-force पर 429/423 आया (sequence={codes})', any(c in (429, 423) for c in codes), f'{codes}')
time.sleep(8)
s, b, t1_re = req('POST', '/api/v1/auth/login', body={'email': E1, 'password': 'E2eFinal!2026NEW' if STATE.get('pw_changed') else 'E2eFinal!2026x'})
chk('H03', 'Brute-force बाद सही password पर recovery (lock या success)', s in (200, 423, 429), f'status={s}')

print('════ STAGE I — CLEANUP (अपने ही DELETE endpoints से) ════')
if T1 and STATE.get('j1'):
    s, b, h = req('DELETE', '/api/v1/jobs/employer', token=T1, body={'id': STATE['j1']})
    chk('I01', 'Test job DELETE', s in (200, 202, 204, 404), f'status={s}')
if T1 and STATE.get('u2_id'):
    s, b, h = req('DELETE', '/api/v1/blocks', token=T1, body={'blockedId': STATE['u2_id']})
    chk('I02', 'Block हटाओ', s in (200, 202, 204, 404), f'status={s}')
if T1:
    s, b, h = req('DELETE', '/api/v1/notifications', token=T1)
    chk('I03', 'Notifications साफ़', s in (200, 202, 204), f'status={s}')
if T2 and STATE.get('app1') is None:
    pass

# final stats — pending items should NOT inflate active counts
s, b, h = req('GET', '/api/v1/stats/public')
d2 = (b.get('data') if isinstance(b.get('data'), dict) else {}) or {}
sb = STATE.get('stats_before') or {}
chk('I04', f'Stats after E2E: active counts stable (business/jobs/directory नहीं बढ़े क्योंकि pending)', s == 200 and d2.get('activeBusiness', 0) == sb.get('activeBusiness', 0) and d2.get('activeJobs', 0) == sb.get('activeJobs', 0) and d2.get('activeDirectory', 0) == sb.get('activeDirectory', 0), f'before={json.dumps(sb)} after={json.dumps(d2)}')

TOTAL = len(RES)
P = sum(1 for r in RES if r['status'] == 'PASS')
W = sum(1 for r in RES if r['status'] == 'WARN')
F = sum(1 for r in RES if r['status'] == 'FAIL')
print(f'\n════ PART-2 सारांश: {P} PASS / {W} WARN / {F} FAIL (कुल {TOTAL}) ════')
for r in RES:
    if r['status'] == 'FAIL':
        print(f"  ❌ FAIL {r['id']} {r['desc']} → {r['detail'][:150]}")
json.dump({'results': RES, 'summary': {'pass': P, 'warn': W, 'fail': F}}, open('/tmp/e2e-part2.json', 'w'), ensure_ascii=False)
print('PART-2 saved → /tmp/e2e-part2.json')
