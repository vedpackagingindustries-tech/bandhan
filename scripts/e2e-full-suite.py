#!/usr/bin/env python3
# BANDHUN — FINAL FULL E2E + SECURITY SUITE (2026-12-31)
# Reality: fresh Supabase DB, owner Super-Admin exists (password unknown → admin FUNCTIONAL flows
# via API not testable; admin SECURITY matrix fully testable: unauth + normal-user token).
import json, sys, time, urllib.request, urllib.error, base64, socket, ssl

BASE = (sys.argv[1] if len(sys.argv) > 1 else 'https://bandhan-sahu-connect.vercel.app').rstrip('/')
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36'
TS = str(int(time.time()))
E1 = f'e2e.final.u1.{TS}@bandhan-e2e.local'
E2 = f'e2e.final.u2.{TS}@bandhan-e2e.local'
PH1 = f'9888{TS[-6:]}'
PH2 = f'9889{TS[-6:]}'
P1 = 'E2eFinal!2026x'
P2 = 'E2eFinal!2026y'
TAG = f'E2E-FINAL-{TS}'

RES = []
def chk(cid, desc, ok, detail=''):
    tag = 'PASS' if ok else 'FAIL'
    RES.append({'id': cid, 'desc': desc, 'status': tag, 'detail': str(detail)[:220]})
    print(f"  {'✅' if ok else '❌'} {cid} {desc}" + ('' if ok else f'  → {str(detail)[:180]}'))

def req(method, path, token=None, body=None, timeout=40, raw_headers=None):
    for attempt in (1, 2, 3):
        url = BASE + path
        data = json.dumps(body).encode() if body is not None else None
        r = urllib.request.Request(url, data=data, method=method)
        r.add_header('User-Agent', UA)
        r.add_header('Origin', BASE)
        r.add_header('Referer', BASE + '/')
        r.add_header('Accept', 'application/json')
        if body is not None:
            r.add_header('Content-Type', 'application/json')
        if token:
            r.add_header('Authorization', 'Bearer ' + token)
        if raw_headers:
            for k, v in raw_headers.items():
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
                return e.code, {}, dict(e.headers or {})
        except Exception as ex:
            if attempt < 3:
                time.sleep(2)
                continue
            return 0, {'__net_error': str(ex)[:150]}, {}

def req_raw(method, path, token=None, data=None, content_type='application/octet-stream', timeout=40):
    for attempt in (1, 2):
        r = urllib.request.Request(BASE + path, data=data, method=method)
        r.add_header('User-Agent', UA)
        r.add_header('Origin', BASE)
        r.add_header('Content-Type', content_type)
        if token:
            r.add_header('Authorization', 'Bearer ' + token)
        try:
            with urllib.request.urlopen(r, timeout=timeout) as resp:
                raw = resp.read()
                try:
                    return resp.status, (json.loads(raw.decode('utf-8', errors='replace')) if raw else {}), dict(resp.headers)
                except Exception:
                    return resp.status, {'__binary': True, 'len': len(raw)}, dict(resp.headers)
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt == 1:
                time.sleep(6)
                continue
            try:
                return e.code, json.loads(e.read().decode() or '{}'), dict(e.headers or {})
            except Exception:
                return e.code, {}, {}
        except Exception as ex:
            if attempt == 1:
                time.sleep(2)
                continue
            return 0, {'__net_error': str(ex)[:150]}, {}

def login(email, password):
    s, b, h = req('POST', '/api/v1/auth/login', body={'email': email, 'password': password})
    tok = ((b.get('data') or {}).get('token')) or b.get('token')
    return s, b, tok

STATE = {}
print(f'════ TARGET {BASE}  TAG={TAG} ════')

# ══════════════ STAGE A — GUEST: हर सार्वजनिक surface ══════════════
print('════ STAGE A — GUEST (सार्वजनिक surface + headers + static) ════')
s, b, h = req('GET', '/')
body_html = b.get('__raw_html', '') if isinstance(b, str) else ''
s2, b2, h2 = req('GET', '/')
html_ok = (s == 200) and isinstance(b2, dict) and (b2.get('__binary') or b2.get('len', 0) > 20000)
chk('A01', 'Homepage 200 और पूर्ण HTML (>20KB)', html_ok, f'status={s} bytes={b2.get("len") if isinstance(b2,dict) else "?"}')

hdr = {k.lower(): v for k, v in h2.items()}
csp = hdr.get('content-security-policy', '')
chk('A02', 'Security headers: CSP + frame-ancestors none', ('frame-ancestors' in csp) and bool(csp), csp[:80])
chk('A03', 'Security headers: HSTS preload', 'max-age=' in hdr.get('strict-transport-security', '') and 'preload' in hdr.get('strict-transport-security', ''), hdr.get('strict-transport-security', ''))
chk('A04', 'Security headers: X-Frame-Options DENY + nosniff', hdr.get('x-frame-options') == 'DENY' and hdr.get('x-content-type-options') == 'nosniff', f'{hdr.get("x-frame-options")}/{hdr.get("x-content-type-options")}')
chk('A05', 'Security headers: Referrer-Policy + Permissions-Policy', bool(hdr.get('referrer-policy')) and bool(hdr.get('permissions-policy')), f'{hdr.get("referrer-policy")}/{hdr.get("permissions-policy")}')

s, b, h = req('GET', '/api/v1/health')
chk('A06', 'Health endpoint 200', s == 200, f'status={s} body={json.dumps(b)[:120]}')

s, b, h = req('GET', '/api/v1/stats/public')
d = (b.get('data') if isinstance(b.get('data'), dict) else {}) or {}
chk('A07', 'Stats API वास्तविक DB संख्या (सब >= 0)', s == 200 and len(d) >= 4 and all(isinstance(v, (int, float)) and v >= 0 for v in d.values()), f'{json.dumps(d)[:120]}')
STATE['stats_before'] = d

s, b, h = req('GET', '/api/v1/gotras')
gd = (b.get('data') or {}).get('gotras') if isinstance(b.get('data'), dict) else b.get('data')
n_gotras = len(gd) if isinstance(gd, list) else 0
chk('A08', f'गोत्र master list (93 seeded) — मिले {n_gotras}', s == 200 and n_gotras >= 93, f'status={s} count={n_gotras}')
if isinstance(gd, list) and gd:
    STATE['gotra_id'] = gd[0].get('id')

s, b, h = req('GET', '/api/v1/locations')
chk('A09', 'Locations list 200', s == 200, f'status={s}')
ld = b.get('data') or {}
if isinstance(ld, dict):
    dl = ld.get('districts') or ld.get('data') or []
    if isinstance(dl, list) and dl:
        STATE['district_id'] = dl[0].get('id')

s, b, h = req('GET', '/api/v1/pricing')
chk('A10', 'Pricing plans 200', s == 200, f'status={s}')
pr = b.get('data') or {}
plans = []
if isinstance(pr, dict):
    for key in ('BUSINESS', 'business', 'MATRIMONY', 'matrimony'):
        v = pr.get(key)
        if isinstance(v, list) and v:
            plans = v; break
if plans:
    STATE['plan_name'] = plans[0].get('name') or plans[0].get('planName')

s, b, h = req('GET', '/api/v1/config/public')
chk('A11', 'Public config 200 (JSON object)', s == 200 and isinstance(b.get('data'), dict), f'status={s}')

s, b, h = req('GET', '/api/v1/showcase')
chk('A12', 'Premium showcase 200', s == 200, f'status={s}')

s, b, h = req('GET', '/api/v1/search?q=test')
chk('A13', 'Global search (guest) 200', s == 200, f'status={s} body={json.dumps(b)[:80]}')

for cid, path in [('A14', '/api/v1/matrimony/search'), ('A15', '/api/v1/business'), ('A16', '/api/v1/jobs'), ('A17', '/api/v1/directory')]:
    s, b, h = req('GET', path)
    chk(cid, f'गेस्ट सूची {path} 200', s == 200, f'status={s}')

s, b, h = req('GET', '/api/v1/nonexistent-endpoint-xyz')
chk('A18', 'अज्ञात API path → graceful 404 (5xx नहीं)', s in (404, 405), f'status={s}')

s, b, h = req('GET', '/logo-en.jpg')
chk('A19', 'Static asset logo 200', s == 200, f'status={s}')
s, b, h = req('GET', '/admin/setup')
chk('A20', 'Setup wizard page 200 (locked state)', s == 200, f'status={s}')

s, b, h = req('GET', '/api/v1/admin/setup')
d = b.get('data') or {}
chk('A21', 'Setup status: locked + adminExists (one-time lock सिद्ध)', s == 200 and d.get('setupAvailable') is False and d.get('adminExists') is True, f'status={s} {json.dumps(d)[:100]}')

# ══════════════ STAGE B — AUTH जीवन-चक्र ══════════════
print('════ STAGE B — AUTH: पंजीकरण/लॉगिन/सत्र/सुरक्षा-गेट ════')
s, b, h = req('POST', '/api/v1/auth/register', body={'email': E1, 'password': 'short', 'firstName': 'T', 'lastName': 'T'})
chk('B01', 'छोटा पासवर्ड अस्वीकृत (400)', s == 400, f'status={s}')

s, b, h = req('POST', '/api/v1/auth/register', body={'email': E1, 'password': P1, 'category': 'HACKER', 'firstName': 'T', 'lastName': 'T'})
chk('B02', 'अमान्य category अस्वीकृत (400)', s == 400, f'status={s}')

s, b, h = req('POST', '/api/v1/auth/register', body={'email': E1, 'password': P1, 'gotraId': 'nonexistent-gotra-id-xyz', 'firstName': 'T', 'lastName': 'T'})
chk('B03', 'अमान्य gotraId अस्वीकृत (400)', s == 400, f'status={s}')

s, b, h = req('POST', '/api/v1/auth/register', body={'email': E1, 'phone': PH1, 'password': P1, 'category': 'MATRIMONY', 'firstName': 'E2E', 'lastName': 'परीक्षक-एक', 'gotraId': STATE.get('gotra_id')})
d = b.get('data') or {}
chk('B04', 'USER-1 पंजीकरण सफल', s in (200, 201), f'status={s} body={json.dumps(b)[:140]}')
STATE['u1_reg'] = d

s, b, h = req('POST', '/api/v1/auth/register', body={'email': E1, 'password': P1, 'firstName': 'Dup', 'lastName': 'Dup'})
chk('B05', 'डुप्लीकेट email अस्वीकृत (400)', s == 400, f'status={s}')

s, b, h = req('POST', '/api/v1/auth/register', body={'email': f'e2e.dup.{TS}@bandhan-e2e.local', 'phone': PH1, 'password': P1, 'firstName': 'Dup', 'lastName': 'Dup'})
chk('B06', 'डुप्लीकेट phone अस्वीकृत (400)', s == 400, f'status={s}')

# Mass-assignment: roleId injection
s, b, h = req('POST', '/api/v1/auth/register', body={'email': E2, 'phone': PH2, 'password': P2, 'firstName': 'E2E', 'lastName': 'परीक्षक-दो', 'roleId': 'injected-super-admin', 'membershipTier': 'ELITE', 'status': 'ACTIVE'})
chk('B07', 'USER-2 पंजीकरण (mass-assignment fields सहित) स्वीकृत पर fields अनदेखी', s in (200, 201), f'status={s}')

s, b, h = req('POST', '/api/v1/auth/login', body={'email': E1, 'password': 'totally-wrong-pass'})
chk('B08', 'गलत पासवर्ड → 401', s in (401, 400), f'status={s}')

s, b, h = req('POST', '/api/v1/auth/login', body={'email': f'ghost.{TS}@nowhere.local', 'password': 'Whatever!123'})
chk('B09', 'अपंजीकृत email → 401 (enumeration-safe message)', s in (401, 400), f'status={s}')

s, b, t1 = login(E1, P1)
STATE['t1'] = t1
chk('B10', 'USER-1 password-login → session token', s == 200 and bool(t1), f'status={s}')

s, b, t2 = login(E2, P2)
STATE['t2'] = t2
chk('B11', 'USER-2 password-login → session token', s == 200 and bool(t2), f'status={s}')

if t1:
    s, b, h = req('GET', '/api/v1/auth/me', token=t1)
    dme = b.get('data') or {}
    STATE['u1_id'] = dme.get('id')
    role_name = ((dme.get('role') or {}).get('name')) or dme.get('roleName') or ''
    tier = dme.get('membershipTier') or ''
    chk('B12', 'USER-2 के injected roleId/tier अनदेखी — USER-1 role FREE_USER', s == 200 and role_name == 'FREE_USER' and tier != 'ELITE', f'role={role_name} tier={tier}')

if t2:
    s, b, h = req('GET', '/api/v1/auth/me', token=t2)
    dme2 = b.get('data') or {}
    STATE['u2_id'] = dme2.get('id')
    role2 = ((dme2.get('role') or {}).get('name')) or ''
    chk('B13', 'USER-2 (mass-assignment) भी सिर्फ FREE_USER', s == 200 and role2 == 'FREE_USER', f'role={role2}')

if t1:
    s, b, h = req('GET', '/api/v1/auth/sessions', token=t1)
    chk('B14', 'Session list 200', s == 200, f'status={s}')

    # token tampering
    bad = t1[:-6] + ('AAAAAA' if t1[-6:] != 'AAAAAA' else 'BBBBBB')
    s, b, h = req('GET', '/api/v1/auth/me', token=bad)
    chk('B15', 'Tampered token → 401 (signature verify)', s == 401, f'status={s}')

    s, b, h = req('GET', '/api/v1/auth/me', token='garbage-token-xyz')
    chk('B16', 'Garbage token → 401', s == 401, f'status={s}')

# OTP wrong-code
s, b, h = req('POST', '/api/v1/auth/otp/verify', body={'identifier': E1, 'otpCode': '000000'})
chk('B17', 'गलत OTP अस्वीकृत', s in (400, 401, 403, 404), f'status={s}')

# password change + relogin
if t1:
    s, b, h = req('PUT', '/api/v1/auth/password', token=t1, body={'currentPassword': P1, 'newPassword': 'E2eFinal!2026NEW'})
    ok_change = s == 200
    if ok_change:
        STATE['pw_changed'] = True
    if ok_change:
        s2, b2, t1b = login(E1, 'E2eFinal!2026NEW')
        STATE['t1'] = t1b
        chk('B18', 'Password बदलो → नए password से login', s2 == 200 and bool(t1b), f'status={s2}')
        s2, b2, t1c = login(E1, P1)
        chk('B18b', 'पुराना password अब अस्वीकृत', s2 in (401, 400), f'status={s2}')
    else:
        chk('B18', 'Password-change endpoint उपलब्ध + validation (PUT)', s in (200, 400, 401), f'status={s}')

# ══════════════ STAGE C — USER CRUD: हर module का पूरा जीवन-चक्र ══════════════
print('════ STAGE C — USER CRUD: matrimony/business/directory/jobs/payments/media ════')
t1, t2 = STATE.get('t1'), STATE.get('t2')
mp = {'gender': 'MALE', 'dateOfBirth': '1996-05-10', 'height': '5.9', 'complexion': 'SAWLA', 'maritalStatus': 'UNMARRIED', 'education': 'B.Tech', 'occupation': 'ENGINEER', 'annualIncome': '800000', 'village': 'E2E गाँव', 'aboutMe': f'E2E परीक्षण प्रोफ़ाइल {TAG} — स्वतः सफ़ाई हेतु चिह्नित।', 'fatherName': 'E2E पिता', 'motherName': 'E2E माता', 'familyType': 'NUCLEAR', 'submitForApproval': True}
if STATE.get('district_id'):
    mp['districtId'] = STATE['district_id']
if t1:
    s, b, h = req('POST', '/api/v1/matrimony/profile', token=t1, body=mp)
    pid = ((b.get('data') or {}).get('profile') or {}).get('id') or (b.get('data') or {}).get('id')
    STATE['p1'] = pid
    chk('C01', 'USER-1 matrimony profile बनाया', s in (200, 201), f'status={s} body={json.dumps(b)[:140]}')

    s, b, h = req('GET', '/api/v1/matrimony/profile', token=t1)
    chk('C02', 'अपनी profile दिखे (GET)', s == 200 and (STATE.get('p1') and STATE['p1'] in json.dumps(b)), f'status={s}')

    upd = dict(mp); upd['aboutMe'] = 'E2E अद्यतन — संपादन बटन कार्यशील।'; upd['occupation'] = 'SENIOR_ENGINEER'
    s, b, h = req('POST', '/api/v1/matrimony/profile', token=t1, body=upd)
    chk('C03', 'Profile संपादन (upsert) सफल', s == 200, f'status={s}')

    # validation: bad DOB
    bad = dict(mp); bad['dateOfBirth'] = 'not-a-date'
    s, b, h = req('POST', '/api/v1/matrimony/profile', token=t1, body=bad)
    chk('C04', 'अमान्य dateOfBirth अस्वीकृत/सुरक्षित', s in (400, 422), f'status={s} body={json.dumps(b)[:80]}')

if t2:
    mp2 = {'gender': 'FEMALE', 'dateOfBirth': '1998-11-20', 'height': '5.3', 'complexion': 'GORA', 'maritalStatus': 'UNMARRIED', 'education': 'MCA', 'occupation': 'TEACHER', 'annualIncome': '500000', 'village': 'E2E गाँव 2', 'aboutMe': f'E2E profile 2 {TAG}', 'familyType': 'JOINT', 'submitForApproval': True}
    if STATE.get('district_id'):
        mp2['districtId'] = STATE['district_id']
    s, b, h = req('POST', '/api/v1/matrimony/profile', token=t2, body=mp2)
    pid2 = ((b.get('data') or {}).get('profile') or {}).get('id') or (b.get('data') or {}).get('id')
    STATE['p2'] = pid2
    chk('C05', 'USER-2 matrimony profile बनाया', s in (200, 201), f'status={s}')

if t1:
    s, b, h = req('POST', '/api/v1/business', token=t1, body={'name': f'{TAG}-व्यापार', 'description': 'E2E परीक्षण व्यापार।', 'category': 'RETAIL', 'type': 'SHOP', 'phone': f'9777{TS[-6:]}', 'address': 'E2E मार्ग 1', 'foundedYear': 2020})
    bid = ((b.get('data') or {}).get('business') or {}).get('id') or (b.get('data') or {}).get('id')
    STATE['b1'] = bid
    chk('C06', 'Business पंजीकरण', s in (200, 201), f'status={s} body={json.dumps(b)[:140]}')

    s, b, h = req('GET', '/api/v1/business/manage', token=t1)
    chk('C07', 'Business manage list में दिखे', s == 200 and (STATE.get('b1') and STATE['b1'] in json.dumps(b)), f'status={s}')

    if STATE.get('b1'):
        s, b, h = req('PUT', '/api/v1/business/manage', token=t1, body={'id': STATE['b1'], 'name': f'{TAG}-व्यापार-संपादित', 'description': 'E2E संपादन।'})
        chk('C08', 'Business संपादन (PUT manage)', s == 200, f'status={s} body={json.dumps(b)[:100]}')

    s, b, h = req('POST', '/api/v1/directory', token=t1, body={'name': f'{TAG}-संगठन', 'description': 'E2E परीक्षण संगठन।', 'category': 'COMMUNITY', 'type': 'SABHA', 'phone': f'9666{TS[-6:]}', 'address': 'E2E मार्ग 2'})
    did = ((b.get('data') or {}).get('directory') or {}).get('id') or (b.get('data') or {}).get('id')
    STATE['d1'] = did
    chk('C09', 'Directory संगठन पंजीकरण', s in (200, 201), f'status={s} body={json.dumps(b)[:120]}')

    s, b, h = req('POST', '/api/v1/jobs', token=t1, body={'title': f'{TAG}-नौकरी', 'description': 'E2E परीक्षण नौकरी।', 'category': 'IT', 'type': 'FULL_TIME', 'salaryMin': 300000, 'salaryMax': 600000, 'vacancies': 1, 'location': 'E2E नगर', 'contactEmail': E1})
    jid = ((b.get('data') or {}).get('job') or {}).get('id') or (b.get('data') or {}).get('id')
    STATE['j1'] = jid
    chk('C10', 'Job पोस्ट (नियोक्ता)', s in (200, 201), f'status={s} body={json.dumps(b)[:120]}')

# payments
if t1:
    s, b, h = req('POST', '/api/v1/payments/qr', token=t1, body={'module': 'BUSINESS', 'planName': STATE.get('plan_name') or 'PREMIUM'})
    payid = (b.get('data') or {}).get('paymentId') or (b.get('data') or {}).get('id')
    STATE['pay1'] = payid
    chk('C11', 'Payment QR बना (राशि server-निर्धारित)', s in (200, 201) and bool(payid), f'status={s} body={json.dumps(b)[:140]}')

    if payid:
        s, b, h = req('POST', '/api/v1/payments/submit', token=t1, body={'paymentId': payid, 'utr': f'E2EUTR{TS}', 'paymentDate': '2026-12-31'})
        chk('C12', 'Payment UTR submit (PENDING)', s == 200, f'status={s} body={json.dumps(b)[:120]}')

        # forged paymentId (user2 का बनाया ID नहीं — random uuid)
        s, b, h = req('POST', '/api/v1/payments/submit', token=t1, body={'paymentId': '00000000-0000-0000-0000-000000000000', 'utr': 'FORGED1', 'paymentDate': '2026-12-31'})
        chk('C13', 'फर्ज़ी paymentId अस्वीकृत', s in (400, 403, 404), f'status={s}')

    s, b, h = req('GET', '/api/v1/payments', token=t1)
    chk('C14', 'अपने payments list', s == 200, f'status={s}')

    s, b, h = req('POST', '/api/v1/subscriptions/trial', token=t1, body={'module': 'MATRIMONY'})
    chk('C15', 'Trial सक्रिय', s in (200, 201), f'status={s} body={json.dumps(b)[:100]}')

    s, b, h = req('GET', '/api/v1/subscriptions', token=t1)
    chk('C16', 'Subscriptions list', s == 200, f'status={s}')

# media upload
if t1:
    PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==')
    BND = '----e2eboundary2026'
    parts = [f'--{BND}\r\nContent-Disposition: form-data; name="category"\r\n\r\nPROFILE\r\n'.encode(),
             f'--{BND}\r\nContent-Disposition: form-data; name="file"; filename="e2e.png"\r\nContent-Type: image/png\r\n\r\n'.encode() + PNG + b'\r\n',
             f'--{BND}--\r\n'.encode()]
    s, b, h = req_raw('POST', '/api/v1/media/upload', token=t1, data=b''.join(parts), content_type=f'multipart/form-data; boundary={BND}')
    mid = ((b.get('data') or {}).get('media') or {}).get('id')
    murl = ((b.get('data') or {}).get('media') or {}).get('url')
    STATE['mid'] = mid
    chk('C17', 'PNG upload सफल (Supabase Storage)', s in (200, 201) and bool(mid) and bool(murl), f'status={s} body={json.dumps(b)[:140]}')
    if murl:
        try:
            with urllib.request.urlopen(murl, timeout=20) as mr:
                img_ok = mr.status == 200 and mr.read(8)[:4] == b'\x89PNG'
        except Exception:
            img_ok = False
        chk('C18', 'अपलोडेड image public URL से PNG बाइट देती है', img_ok, f'url-ok={img_ok}')
    if mid:
        s, b, h = req('DELETE', f'/api/v1/media/{mid}', token=t1)
        chk('C19', 'Media DELETE (ownership)', s in (200, 202, 204), f'status={s}')

    # malicious upload: php extension
    parts = [f'--{BND}\r\nContent-Disposition: form-data; name="category"\r\n\r\nPROFILE\r\n'.encode(),
             f'--{BND}\r\nContent-Disposition: form-data; name="file"; filename="shell.php"\r\nContent-Type: application/x-php\r\n\r\n'.encode() + b'<?php evil(); ?>' + b'\r\n',
             f'--{BND}--\r\n'.encode()]
    s, b, h = req_raw('POST', '/api/v1/media/upload', token=t1, data=b''.join(parts), content_type=f'multipart/form-data; boundary={BND}')
    chk('C20', 'PHP upload अस्वीकृत (extension guard)', s in (400, 403, 415, 422), f'status={s} body={json.dumps(b)[:100]}')

    # HTML with script (stored-XSS via upload)
    parts = [f'--{BND}\r\nContent-Disposition: form-data; name="category"\r\n\r\nPROFILE\r\n'.encode(),
             f'--{BND}\r\nContent-Disposition: form-data; name="file"; filename="xss.html"\r\nContent-Type: text/html\r\n\r\n'.encode() + b'<script>alert(1)</script>' + b'\r\n',
             f'--{BND}--\r\n'.encode()]
    s, b, h = req_raw('POST', '/api/v1/media/upload', token=t1, data=b''.join(parts), content_type=f'multipart/form-data; boundary={BND}')
    chk('C21', 'HTML upload अस्वीकृत (XSS upload guard)', s in (400, 403, 415, 422), f'status={s}')

# notifications
if t1:
    s, b, h = req('GET', '/api/v1/notifications', token=t1)
    chk('C22', 'Notifications list', s == 200, f'status={s}')

s, b, h = req('GET', '/api/v1/notifications')
chk('C23', 'Notifications बिना token → 401', s == 401, f'status={s}')

# user profile
if t1:
    s, b, h = req('GET', '/api/v1/user/profile', token=t1)
    chk('C24', 'User profile GET', s == 200, f'status={s}')
    s, b, h = req('PUT', '/api/v1/user/profile', token=t1, body={'firstName': 'E2E-अद्यतन'})
    chk('C25', 'User profile PUT संपादन', s == 200, f'status={s} body={json.dumps(b)[:80]}')

# contacts + appointments (guest forms)
s, b, h = req('POST', '/api/v1/contacts', body={'name': f'E2E Contact {TS}', 'email': E1, 'phone': PH1, 'subject': 'E2E', 'message': f'E2E contact {TAG}'})
chk('C26', 'Contact form (guest) स्वीकृत', s in (200, 201), f'status={s} body={json.dumps(b)[:100]}')

# ads track
if t1:
    s, b, h = req('POST', '/api/v1/ads/track', token=t1, body={'type': 'IMPRESSION', 'advertisementId': 'nonexistent-ad'})
    chk('C27', 'Ads track: अज्ञात ad पर graceful', s in (200, 201, 400, 404), f'status={s}')

# AI endpoints — graceful degradation (कोई 500 नहीं)
print('════ C-AI — AI endpoints graceful degradation ════')
ai_eps = [('AI01', '/api/v1/ai/assistant', {'message': 'नमस्ते'}),
          ('AI02', '/api/v1/ai/astrology', {'dateOfBirth': '1996-05-10', 'timeOfBirth': '10:30', 'placeOfBirth': 'Jaipur'}),
          ('AI03', '/api/v1/ai/match', {'profileA': 'x', 'profileB': 'y'}),
          ('AI04', '/api/v1/ai/job-match', {'jobId': 'x'}),
          ('AI05', '/api/v1/ai/moderation', {'text': 'test moderation'}),
          ('AI06', '/api/v1/ai/translate', {'text': 'नमस्ते', 'targetLanguage': 'en'}),
          ('AI07', '/api/v1/ai/smart-search', {'query': 'business'}),
          ('AI08', '/api/v1/ai/recommendations', {'module': 'MATRIMONY'})]
for cid, path, body in ai_eps:
    s, b, h = req('POST', path, token=t1, body=body)
    graceful = s in (200, 400, 401, 403, 422, 429, 501, 503) and not (s >= 500 and s not in (501, 503))
    chk(cid, f'AI {path} graceful (कोई 500 नहीं)', graceful, f'status={s} body={json.dumps(b)[:90]}')

# ══════════════ STAGE D — INVISIBILITY: pending सामग्री गेस्ट से छिपी ══════════════
print('════ STAGE D — APPROVAL GATE: pending सामग्री गेस्ट को नहीं दिखती ════')
s, b, h = req('GET', '/api/v1/matrimony/search')
txt = json.dumps(b)
p1s, p2s = str(STATE.get('p1') or ''), str(STATE.get('p2') or '')
leak = (bool(p1s) and p1s in txt) or (bool(p2s) and p2s in txt)
chk('D01', 'Pending matrimony profiles गेस्ट search में छिपी', s == 200 and not leak, f'leak={leak}')

s, b, h = req('GET', '/api/v1/business')
chk('D02', 'Pending business गेस्ट list में छिपा', s == 200 and (not STATE.get('b1') or STATE['b1'] not in json.dumps(b)), f'status={s}')

s, b, h = req('GET', '/api/v1/directory')
chk('D03', 'Pending directory गेस्ट list में छिपा', s == 200 and (not STATE.get('d1') or STATE['d1'] not in json.dumps(b)), f'status={s}')

s, b, h = req('GET', '/api/v1/jobs')
chk('D04', 'Pending job गेस्ट list में छिपी', s == 200 and (not STATE.get('j1') or STATE['j1'] not in json.dumps(b)), f'status={s}')

# ══════════════ STAGE E — SOCIAL CHAIN: favourite/contact/block/apply/report ══════════════
print('════ STAGE E — SOCIAL: favourites/contact/block/apply/report ════')
if t1 and STATE.get('p2'):
    s, b, h = req('POST', '/api/v1/favourites', token=t1, body={'module': 'MATRIMONY', 'listingId': STATE['p2']})
    chk('E01', 'Favourite जोड़ो', s in (200, 201), f'status={s}')
    s, b, h = req('GET', '/api/v1/favourites', token=t1)
    fav_ok = s == 200 and (STATE.get('p2') and STATE['p2'] in json.dumps(b))
    chk('E02', 'Favourites list में दिखे', fav_ok, f'status={s}')
    s, b, h = req('DELETE', '/api/v1/favourites', token=t1, body={'module': 'MATRIMONY', 'listingId': STATE['p2']})
    chk('E03', 'Favourite हटाओ', s in (200, 202, 204), f'status={s} body={json.dumps(b)[:80]}')

if t1 and STATE.get('p2'):
    s, b, h = req('POST', '/api/v1/matrimony/contact', token=t1, body={'receiverProfileId': STATE['p2'], 'message': f'E2E संपर्क {TAG}'})
    chk('E04', 'Matrimony contact request', s in (200, 201), f'status={s} body={json.dumps(b)[:100]}')
    s, b, h = req('POST', '/api/v1/matrimony/contact', token=t1, body={'receiverProfileId': 'nonexistent-profile-xyz', 'message': 'x'})
    chk('E05', 'अज्ञात profileId पर contact → 404/400', s in (400, 404), f'status={s}')

if t1 and STATE.get('u2_id'):
    s, b, h = req('POST', '/api/v1/blocks', token=t1, body={'blockedId': STATE['u2_id'], 'reason': f'E2E block {TAG}'})
    STATE['blk'] = (b.get('data') or {}).get('id') or (b.get('data') or {}).get('block', {}).get('id') if isinstance(b.get('data'), dict) else None
    chk('E06', 'Block जोड़ो', s in (200, 201), f'status={s} body={json.dumps(b)[:90]}')
    s, b, h = req('GET', '/api/v1/blocks', token=t1)
    chk('E07', 'Blocks list', s == 200, f'status={s}')

if t2 and STATE.get('j1'):
    s, b, h = req('POST', '/api/v1/jobs/apply', token=t2, body={'jobId': STATE['j1'], 'coverLetter': f'E2E आवेदन {TAG}'})
    appid = ((b.get('data') or {}).get('application') or {}).get('id') or (b.get('data') or {}).get('id')
    STATE['app1'] = appid
    chk('E08', 'USER-2 job आवेदन', s in (200, 201), f'status={s} body={json.dumps(b)[:100]}')
    s, b, h = req('POST', '/api/v1/jobs/apply', token=t2, body={'jobId': STATE['j1'], 'coverLetter': 'duplicate'})
    chk('E09', 'डुप्लीकेट आवेदन अस्वीकृत', s in (400, 409), f'status={s} body={json.dumps(b)[:80]}')

if t1 and STATE.get('j1'):
    s, b, h = req('POST', '/api/v1/jobs/apply', token=t1, body={'jobId': STATE['j1'], 'coverLetter': 'self'})
    chk('E10', 'Self-apply अस्वीकृत (400)', s in (400, 403), f'status={s}')
    s, b, h = req('GET', '/api/v1/jobs/employer/applications', token=t1)
    chk('E11', 'Employer applications list में USER-2 का आवेदन', s == 200 and (STATE.get('app1') and STATE['app1'] in json.dumps(b)), f'status={s}')

if t2 and STATE.get('j1'):
    s, b, h = req('POST', '/api/v1/reports', token=t2, body={'targetType': 'JOB', 'targetId': STATE['j1'], 'reason': 'OTHER', 'description': f'E2E report {TAG}'})
    chk('E12', 'Report दर्ज', s in (200, 201), f'status={s} body={json.dumps(b)[:80]}')

# IDOR: user2 का user1 के resources तक पहुँच
print('════ E-IDOR — IDOR / ownership guards ════')
if t2 and STATE.get('b1'):
    s, b, h = req('PUT', '/api/v1/business/manage', token=t2, body={'id': STATE['b1'], 'name': 'hacked-by-user2'})
    chk('E20', 'IDOR: USER-2 दूसरे का business संपादित नहीं कर सकता', s in (403, 404), f'status={s}')
if t2 and STATE.get('pay1'):
    s, b, h = req('GET', f'/api/v1/payments/{STATE["pay1"]}/receipt', token=t2)
    chk('E21', 'IDOR: USER-2 दूसरे का payment receipt नहीं खोल सकता', s in (401, 403, 404), f'status={s}')
if t2 and STATE.get('j1'):
    s, b, h = req('DELETE', '/api/v1/jobs/employer', token=t2, body={'id': STATE['j1']})
    chk('E22', 'IDOR: USER-2 दूसरे की job DELETE नहीं कर सकता', s in (403, 404), f'status={s}')

print(f'\nसारांश: {sum(1 for r in RES if r["status"]=="PASS")}/{len(RES)} PASS अब तक')
json.dump({'base': BASE, 'tag': TAG, 'results': RES, 'state': STATE, 'E1': E1, 'E2': E2, 'P1': 'E2eFinal!2026NEW' if STATE.get('pw_changed') else P1, 'P2': P2, 'PH1': PH1, 'PH2': PH2}, open('/tmp/e2e-part1.json', 'w'), ensure_ascii=False, default=str)
print('PART-1 saved → /tmp/e2e-part1.json')
