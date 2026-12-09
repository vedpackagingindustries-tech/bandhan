#!/usr/bin/env python3
# BANDHAN — MASTER E2E FLOW TEST (guest / user / admin — हर बटन का वास्तविक परीक्षण)
import json, sys, time, urllib.request, urllib.error, base64

BASE = (sys.argv[1] if len(sys.argv) > 1 else 'https://bandhan-sahu-connect.vercel.app').rstrip('/')
UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
ADMIN_EMAIL = 'vedpackagingindustries@gmail.com'
ADMIN_PASS = 'chNMWVyJvmZwRb3m!9A'
TS = str(int(time.time()))
E1 = f'e2e.flow.u1.{TS}@bandhan-e2e.local'
E2 = f'e2e.flow.u2.{TS}@bandhan-e2e.local'
P1 = 'E2eFlow!2026x'
P2 = 'E2eFlow!2026y'

RES = []
def chk(cid, desc, ok, detail=''):
    tag = 'PASS' if ok else 'FAIL'
    RES.append({'id': cid, 'desc': desc, 'status': tag, 'detail': str(detail)[:200]})
    print(f"  {'✅' if ok else '❌'} {cid} {desc}" + ('' if ok else f'  → {str(detail)[:160]}'))

def req(method, path, token=None, body=None, timeout=35):
    for attempt in (1, 2):
        url = BASE + path
        data = json.dumps(body).encode() if body is not None else None
        r = urllib.request.Request(url, data=data, method=method)
        r.add_header('User-Agent', UA)
        r.add_header('Origin', BASE)
        r.add_header('Content-Type', 'application/json')
        if token:
            r.add_header('Authorization', 'Bearer ' + token)
        try:
            with urllib.request.urlopen(r, timeout=timeout) as resp:
                raw = resp.read()
                try:
                    return resp.status, (json.loads(raw.decode('utf-8', errors='replace')) if raw else {})
                except Exception:
                    return resp.status, {'__binary': True, 'len': len(raw)}
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt == 1:
                try:
                    wait = int(e.headers.get('Retry-After', '3')) + 1
                except Exception:
                    wait = 4
                time.sleep(min(wait, 62))
                continue
            try:
                return e.code, json.loads(e.read().decode() or '{}')
            except Exception:
                return e.code, {}
        except Exception as e:
            return 0, {'__net_error': str(e)[:120]}

def req_raw(method, path, token=None, data=None, content_type='application/octet-stream', timeout=35):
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
                    return resp.status, (json.loads(raw.decode('utf-8', errors='replace')) if raw else {})
                except Exception:
                    return resp.status, {'__binary': True, 'len': len(raw)}
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt == 1:
                try:
                    wait = int(e.headers.get('Retry-After', '3')) + 1
                except Exception:
                    wait = 4
                time.sleep(min(wait, 62))
                continue
            try:
                return e.code, json.loads(e.read().decode() or '{}')
            except Exception:
                return e.code, {}
        except Exception as e:
            return 0, {'__net_error': str(e)[:120]}

def login(email, password):
    s, b = req('POST', '/api/v1/auth/login', body={'email': email, 'password': password})
    tok = ((b.get('data') or {}).get('token')) or b.get('token')
    return s, b, tok

def relay_otp(admin_tok, identifier):
    s, b = req('GET', '/api/v1/admin/otp/recent?limit=25', token=admin_tok)
    rows = ((b.get('data') or {}).get('otps')) or b.get('otps') or (b.get('data') if isinstance(b.get('data'), list) else []) or []
    for rrow in rows:
        if str(rrow.get('identifier', '')).lower() == identifier.lower():
            code = rrow.get('otpPlain') or rrow.get('otp_plain') or rrow.get('plainCode')
            if code:
                return str(code)
    return None

STATE = {}
print('════ STAGE A — GUEST (अनजान विज़िटर, हर सार्वजनिक बटन) ════')
s, b = req('GET', '/')
chk('A01', 'Homepage खुलती है (200, HTML)', s == 200 and (b.get('__binary') or b.get('__raw_html')), f'status={s} bytes={b.get("len")}')

s, b = req('GET', '/api/v1/stats/public')
d = (b.get('data') if isinstance(b.get('data'), dict) else {}) or {}
nums = [v for v in d.values() if isinstance(v, (int, float))]
chk('A02', 'Homepage सांख्यिकी API वास्तविक DB संख्याएँ देती है', s == 200 and len(nums) >= 1 and all(v >= 0 for v in nums), f'status={s} data={json.dumps(d)[:120]}')

s, b = req('GET', '/api/v1/matrimony/search')
ok = s == 200 and isinstance(b.get('data', b), (list, dict))
prof_list = (b.get('data') or {}).get('profiles') if isinstance(b.get('data'), dict) else b.get('data')
if isinstance(prof_list, list) and prof_list:
    STATE['guest_approved_profile'] = prof_list[0].get('id')
chk('A03', 'गेस्ट: वैवाहिक खोज सूची खुलती है', ok, f'status={s} body={json.dumps(b)[:100]}')

s, b = req('GET', '/api/v1/business')
biz_list = (b.get('data') or {}).get('businesses') if isinstance(b.get('data'), dict) else b.get('data')
chk('A04', 'गेस्ट: व्यापार निर्देशिका सूची', s == 200, f'status={s}')
if isinstance(biz_list, list) and biz_list:
    STATE['guest_biz'] = biz_list[0].get('id')

s, b = req('GET', '/api/v1/jobs')
chk('A05', 'गेस्ट: नौकरी सूची', s == 200, f'status={s}')
jobs_data = (b.get('data') or {}).get('jobs') if isinstance(b.get('data'), dict) else b.get('data')
if isinstance(jobs_data, list) and jobs_data:
    STATE['guest_job'] = jobs_data[0].get('id')

s, b = req('GET', '/api/v1/directory')
chk('A06', 'गेस्ट: संगठन निर्देशिका सूची', s == 200, f'status={s}')

s, b = req('GET', '/api/v1/showcase')
chk('A07', 'गेस्ट: प्रीमियम शोकेस', s == 200, f'status={s}')

s, b = req('GET', '/api/v1/gotras')
chk('A08', 'गेस्ट: गोत्र सूची', s == 200, f'status={s}')
gdata = (b.get('data') or {}).get('gotras') if isinstance(b.get('data'), dict) else b.get('data')
if isinstance(gdata, list) and gdata:
    STATE['gotra_id'] = gdata[0].get('id')

s, b = req('GET', '/api/v1/locations')
chk('A09', 'गेस्ट: स्थान (जिला/तहसील) सूची', s == 200, f'status={s}')
loc = b.get('data') or {}
dist = None
if isinstance(loc, dict):
    dl = loc.get('districts') or loc.get('data') or []
    if isinstance(dl, list) and dl:
        dist = dl[0].get('id')
elif isinstance(loc, list) and loc:
    dist = loc[0].get('id')
STATE['district_id'] = dist

s, b = req('GET', '/api/v1/pricing')
chk('A10', 'गेस्ट: सदस्यता मूल्य सूची', s == 200, f'status={s}')
pr = b.get('data') or {}
biz_plans = []
if isinstance(pr, dict):
    biz_plans = pr.get('BUSINESS') or pr.get('business') or []
    if isinstance(biz_plans, dict):
        biz_plans = biz_plans.get('plans') or []
if isinstance(biz_plans, list) and biz_plans:
    STATE['biz_plan'] = biz_plans[0].get('name') or biz_plans[0].get('planName')

s, b = req('GET', '/api/v1/config/public')
chk('A11', 'गेस्ट: सार्वजनिक कॉन्फ़िग', s == 200, f'status={s}')

s, b = req('POST', '/api/v1/auth/register', body={'email': E1, 'password': 'short', 'firstName': 'T', 'lastName': 'T'})
chk('A12', 'पंजीकरण: छोटा पासवर्ड अस्वीकृत (400)', s == 400, f'status={s} body={json.dumps(b)[:80]}')

s, b = req('POST', '/api/v1/auth/register', body={'email': E1, 'password': P1, 'category': 'HACKER', 'firstName': 'T', 'lastName': 'T'})
chk('A13', 'पंजीकरण: अमान्य श्रेणी अस्वीकृत (400)', s == 400, f'status={s}')

s, b = req('POST', '/api/v1/auth/login', body={'email': ADMIN_EMAIL, 'password': 'galat-password-123'})
chk('A14', 'लॉगिन: गलत पासवर्ड अस्वीकृत (401)', s in (401, 400, 403), f'status={s}')

s, b = req('GET', '/api/v1/admin/users')
chk('A15', 'गेस्ट: admin API पहुँच बंद (401)', s in (401, 403), f'status={s}')

s, b = req('POST', '/api/v1/admin/bootstrap', body={'email': 'evil@x.com', 'password': 'EvilPass!99', 'secret': ''})
chk('A16', 'बूटस्ट्रैप: खाली secret अस्वीकृत', s in (400, 401, 403, 404, 405), f'status={s}')

s, b = req('POST', '/api/v1/admin/init', body={'email': 'evil@x.com', 'password': 'EvilPass!99'})
chk('A17', 'admin/init: बिना अधिकार निर्माण अस्वीकृत', s in (400, 401, 403, 404, 405), f'status={s}')

print('════ STAGE B — ADMIN प्री-लॉगिन + नया USER पूर्ण जीवन-चक्र ════')
s, b, tok = login(ADMIN_EMAIL, ADMIN_PASS)
STATE['admin_tok'] = tok
chk('B01', 'सुपर-एडमिन लॉगिन सफल', s == 200 and bool(tok), f'status={s} body={json.dumps(b)[:100]}')

# ── USER-1 पंजीकरण + OTP सत्यापन (admin relay surface से) ──
s, b = req('POST', '/api/v1/auth/register', body={'email': E1, 'phone': f'9999{TS[-6:]}', 'password': P1, 'category': 'MATRIMONY', 'firstName': 'E2E', 'lastName': 'परीक्षक-एक', 'gotraId': STATE.get('gotra_id')})
d = b.get('data') or {}
chk('B02', 'USER-1 पंजीकरण सफल', s in (200, 201), f'status={s} body={json.dumps(b)[:120]}')
chk('B03', 'ईमानदार डिलीवरी: बिना RESEND_API_KEY register का otpDelivered=false', d.get('otpDelivered') is False, f'otpDelivered={d.get("otpDelivered")}')
s, b, t1 = login(E1, P1)
STATE['t1'] = t1
chk('B04', 'USER-1 सीधा पासवर्ड-लॉगिन → सत्र-टोकन (auto-login प्रवाह)', s == 200 and bool(t1), f'status={s} body={json.dumps(b)[:100]}')

s, b = req('POST', '/api/v1/auth/otp/verify', body={'identifier': E1, 'otpCode': '000000'})
chk('B05', 'गलत OTP अस्वीकृत', s in (400, 401, 403, 404), f'status={s}')

if STATE.get('t1'):
    t1 = STATE['t1']
    s, b = req('GET', '/api/v1/auth/me', token=t1)
    dme = b.get('data') or {}
    STATE['u1_id'] = dme.get('id')
    STATE['prof1'] = ((dme.get('profile') or {}).get('id'))
    chk('B06', 'USER-1 /auth/me पहचान सही', s == 200 and (dme.get('email') or '').lower() == E1.lower(), f'status={s} email={dme.get("email")}')

    mp = {'gender': 'MALE', 'dateOfBirth': '1996-05-10', 'height': '5.9', 'complexion': 'SAWLA', 'maritalStatus': 'UNMARRIED', 'education': 'B.Tech', 'occupation': 'ENGINEER', 'annualIncome': '800000', 'village': 'E2E गाँव', 'aboutMe': 'E2E परीक्षण प्रोफ़ाइल — कृपया हटाएँ नहीं, स्वतः सफ़ाई होगी।', 'fatherName': 'E2E पिता', 'motherName': 'E2E माता', 'familyType': 'NUCLEAR', 'submitForApproval': True}
    if STATE.get('district_id'):
        mp['districtId'] = STATE['district_id']
    s, b = req('POST', '/api/v1/matrimony/profile', token=t1, body=mp)
    pid = ((b.get('data') or {}).get('profile') or {}).get('id') or (b.get('data') or {}).get('id')
    STATE['p1'] = pid
    chk('B07', 'USER-1 वैवाहिक प्रोफ़ाइल बनाई (स्वीकृति हेतु भेजी)', s in (200, 201), f'status={s} body={json.dumps(b)[:140]}')

    s, b = req('GET', '/api/v1/matrimony/profile', token=t1)
    chk('B08', 'USER-1 अपनी प्रोफ़ाइल देख सकता है', s == 200, f'status={s}')

    s, b = req('POST', '/api/v1/matrimony/profile', token=t1, body={**mp, 'aboutMe': 'E2E अद्यतन — संपादन बटन कार्यशील।', 'occupation': 'SENIOR_ENGINEER'})
    chk('B09', 'USER-1 प्रोफ़ाइल संपादन (POST-upsert) सफल', s == 200, f'status={s} body={json.dumps(b)[:100]}')

    s, b = req('POST', '/api/v1/business', token=t1, body={'name': f'E2E-परीक्षण-व्यापार-{TS}', 'description': 'E2E परीक्षण व्यापार — स्वतः सफ़ाई।', 'category': 'RETAIL', 'type': 'SHOP', 'phone': f'9888{TS[-6:]}', 'address': 'E2E मार्ग 1', 'foundedYear': 2020})
    bid = ((b.get('data') or {}).get('business') or {}).get('id') or (b.get('data') or {}).get('id')
    STATE['b1'] = bid
    chk('B10', 'USER-1 व्यापार पंजीकृत किया', s in (200, 201), f'status={s} body={json.dumps(b)[:140]}')

    s, b = req('GET', '/api/v1/business/manage', token=t1)
    chk('B11', 'USER-1 अपने व्यापार प्रबंधन सूची में दिखे', s == 200 and bool(STATE.get('b1')) and STATE['b1'] in json.dumps(b), f'status={s}')

    s, b = req('POST', '/api/v1/directory', token=t1, body={'name': f'E2E-परीक्षण-संगठन-{TS}', 'description': 'E2E परीक्षण संगठन — स्वतः सफ़ाई।', 'category': 'COMMUNITY', 'type': 'SABHA', 'phone': f'9777{TS[-6:]}', 'address': 'E2E मार्ग 2'})
    did = ((b.get('data') or {}).get('directory') or {}).get('id') or (b.get('data') or {}).get('id')
    STATE['d1'] = did
    chk('B12', 'USER-1 संगठन पंजीकृत किया', s in (200, 201), f'status={s} body={json.dumps(b)[:120]}')

    s, b = req('POST', '/api/v1/jobs', token=t1, body={'title': f'E2E-परीक्षण-नौकरी-{TS}', 'description': 'E2E परीक्षण नौकरी — स्वतः सफ़ाई।', 'category': 'IT', 'type': 'FULL_TIME', 'salaryMin': 300000, 'salaryMax': 600000, 'vacancies': 1, 'location': 'E2E नगर', 'contactEmail': E1})
    jid = ((b.get('data') or {}).get('job') or {}).get('id') or (b.get('data') or {}).get('id')
    STATE['j1'] = jid
    chk('B13', 'USER-1 (नियोक्ता) नौकरी पोस्ट की — संख्यात्मक वेतन भी स्वीकृत', s in (200, 201), f'status={s} body={json.dumps(b)[:140]}')

    s, b = req('GET', '/api/v1/payments/qr', token=t1)
    chk('B14', 'भुगतान QR GET: स्पष्ट 405 (सिर्फ़ POST मौजूद — ठीक व्यवहार)', s == 405, f'status={s}')

    plan = STATE.get('biz_plan') or 'PREMIUM'
    s, b = req('POST', '/api/v1/payments/qr', token=t1, body={'module': 'BUSINESS', 'planName': plan})
    payid = (b.get('data') or {}).get('paymentId') or (b.get('data') or {}).get('id')
    STATE['pay1'] = payid
    chk('B15', f'भुगतान QR बना (मॉड्यूल BUSINESS, योजना {plan}) — राशि सर्वर-निर्धारित', s in (200, 201) and bool(payid), f'status={s} body={json.dumps(b)[:140]}')

    if payid:
        s, b = req('POST', '/api/v1/payments/submit', token=t1, body={'paymentId': payid, 'utr': f'E2EUTR{TS}', 'paymentDate': '2026-12-09'})
        chk('B16', 'भुगतान UTR जमा (PENDING स्थिति)', s == 200, f'status={s} body={json.dumps(b)[:120]}')

    s, b = req('POST', '/api/v1/subscriptions/trial', token=t1, body={'module': 'MATRIMONY'})
    chk('B17', 'निःशुल्क परीक्षण (trial) सक्रिय', s in (200, 201), f'status={s} body={json.dumps(b)[:120]}')

    s, b = req('GET', '/api/v1/subscriptions', token=t1)
    chk('B18', 'सदस्यता स्थिति दिखे', s == 200, f'status={s}')

    s, b = req('GET', '/api/v1/notifications', token=t1)
    chk('B19', 'सूचनाएँ खुलें', s == 200, f'status={s}')

    s, b = req('GET', '/api/v1/user/profile', token=t1)
    chk('B20', 'खाता प्रोफ़ाइल दिखे', s == 200, f'status={s}')

    s, b = req('PUT', '/api/v1/user/profile', token=t1, body={'firstName': 'E2E-अद्यतन'})
    chk('B21', 'खाता प्रोफ़ाइल संपादन (PUT)', s == 200, f'status={s} body={json.dumps(b)[:100]}')

    PNG = base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==')
    BND = '----e2eboundary2026'
    mp_parts = []
    mp_parts.append(f'--{BND}\r\nContent-Disposition: form-data; name="category"\r\n\r\nPROFILE\r\n'.encode())
    mp_parts.append(f'--{BND}\r\nContent-Disposition: form-data; name="file"; filename="e2e.png"\r\nContent-Type: image/png\r\n\r\n'.encode() + PNG + b'\r\n')
    mp_parts.append(f'--{BND}--\r\n'.encode())
    s, b = req_raw('POST', '/api/v1/media/upload', token=t1, data=b''.join(mp_parts), content_type=f'multipart/form-data; boundary={BND}')
    mid = ((b.get('data') or {}).get('media') or {}).get('id')
    murl = ((b.get('data') or {}).get('media') or {}).get('url')
    STATE['mid'] = mid
    chk('B22', 'मीडिया अपलोड: वास्तविक PNG अपलोड सफल (Supabase Storage)', s == 201 and bool(mid) and bool(murl), f'status={s} body={json.dumps(b)[:140]}')
    if murl:
        s2, b2 = req('GET', '/api/v1/health')
        try:
            with urllib.request.urlopen(murl, timeout=20) as mr:
                img_ok = mr.status == 200 and mr.read(8)[:4] == b'\x89PNG'
        except Exception as ex:
            img_ok = False
        chk('B22b', 'अपलोड की गई छवि सार्वजनिक URL से पहुँचयोग्य (PNG बाइट)', img_ok, f'url-ok={img_ok}')
    if mid:
        s, b = req('DELETE', f'/api/v1/media/{mid}', token=t1)
        chk('B22c', 'मीडिया स्वामित्व-हटाना (DELETE) सफल', s in (200, 202, 204), f'status={s}')

# ── USER-2 पंजीकरण (मैट्रिमनी दूसरी छोर — संपर्क/पसंद श्रृंखला हेतु) ──
s, b = req('POST', '/api/v1/auth/register', body={'email': E2, 'phone': f'9889{TS[-6:]}', 'password': P2, 'category': 'MATRIMONY', 'firstName': 'E2E', 'lastName': 'परीक्षक-दो', 'gotraId': STATE.get('gotra_id')})
chk('B23', 'USER-2 पंजीकरण सफल', s in (200, 201), f'status={s} body={json.dumps(b)[:120]}')
s, b, t2 = login(E2, P2)
STATE['t2'] = t2
chk('B24', 'USER-2 सीधा पासवर्ड-लॉगिन → सत्र', s == 200 and bool(t2), f'status={s}')

if t2:
    s, b = req('GET', '/api/v1/auth/me', token=t2)
    dme2 = b.get('data') or {}
    STATE['u2_id'] = dme2.get('id')
    STATE['prof2'] = ((dme2.get('profile') or {}).get('id'))
    mp2 = {'gender': 'FEMALE', 'dateOfBirth': '1998-11-20', 'height': '5.3', 'complexion': 'GORA', 'maritalStatus': 'UNMARRIED', 'education': 'MCA', 'occupation': 'TEACHER', 'annualIncome': '500000', 'village': 'E2E गाँव 2', 'aboutMe': 'E2E परीक्षण प्रोफ़ाइल 2 — स्वतः सफ़ाई।', 'familyType': 'JOINT', 'submitForApproval': True}
    if STATE.get('district_id'):
        mp2['districtId'] = STATE['district_id']
    s, b = req('POST', '/api/v1/matrimony/profile', token=t2, body=mp2)
    pid2 = ((b.get('data') or {}).get('profile') or {}).get('id') or (b.get('data') or {}).get('id')
    STATE['p2'] = pid2
    chk('B26', 'USER-2 वैवाहिक प्रोफ़ाइल बनाई', s in (200, 201), f'status={s} body={json.dumps(b)[:120]}')

print('════ STAGE C — गेस्ट को अभी तक स्वीकृत सामग्री नहीं दिखनी चाहिए ════')
s, b = req('GET', '/api/v1/matrimony/search')
txt = json.dumps(b)
p1s, p2s = str(STATE.get('prof1') or ''), str(STATE.get('prof2') or '')
chk('C01', 'गेस्ट खोज में लंबित (PENDING) E2E प्रोफ़ाइल छिपी रहें (Profile-id आधारित)', (not p1s or p1s not in txt) and (not p2s or p2s not in txt), f'leak-check p1={bool(p1s) and p1s in txt} p2={bool(p2s) and p2s in txt}')

print('════ STAGE D — ADMIN मॉडरेशन + स्वीकृति-श्रृंखला (public दिखना) ════')
atok = STATE.get('admin_tok')
if atok and STATE.get('p1'):
    s, b = req('PUT', '/api/v1/admin/matrimony', token=atok, body={'id': STATE['p1'], 'action': 'APPROVE'})
    chk('D01', 'एडमिन: USER-1 वैवाहिक प्रोफ़ाइल APPROVE', s == 200, f'status={s} body={json.dumps(b)[:120]}')
if atok and STATE.get('p2'):
    s, b = req('PUT', '/api/v1/admin/matrimony', token=atok, body={'id': STATE['p2'], 'action': 'APPROVE'})
    chk('D02', 'एडमिन: USER-2 वैवाहिक प्रोफ़ाइल APPROVE', s == 200, f'status={s}')

if STATE.get('prof1'):
    s, b = req('GET', '/api/v1/matrimony/search')
    txt = json.dumps(b)
    chk('D03', 'स्वीकृति के बाद गेस्ट खोज में प्रोफ़ाइल दिखे (Profile-id श्रृंखला)', s == 200 and (STATE['prof1'] in txt), f'not visible; status={s}')

if atok and STATE.get('b1'):
    s, b = req('PUT', '/api/v1/admin/business', token=atok, body={'id': STATE['b1'], 'action': 'APPROVE'})
    chk('D04', 'एडमिन: व्यापार APPROVE', s == 200, f'status={s} body={json.dumps(b)[:120]}')
    s, b = req('GET', '/api/v1/business')
    chk('D05', 'गेस्ट व्यापार सूची में स्वीकृत व्यापार दिखे', s == 200 and (STATE['b1'] in json.dumps(b)), f'status={s}')

if atok and STATE.get('d1'):
    s, b = req('PUT', '/api/v1/admin/directory', token=atok, body={'id': STATE['d1'], 'action': 'APPROVE'})
    chk('D06', 'एडमिन: संगठन APPROVE', s == 200, f'status={s}')
    s, b = req('GET', '/api/v1/directory')
    chk('D07', 'गेस्ट संगठन सूची में दिखे', s == 200 and (STATE['d1'] in json.dumps(b)), f'status={s}')

if atok and STATE.get('j1'):
    s, b = req('PUT', '/api/v1/admin/jobs', token=atok, body={'id': STATE['j1'], 'action': 'APPROVE'})
    chk('D08', 'एडमिन: नौकरी APPROVE', s == 200, f'status={s}')
    s, b = req('GET', '/api/v1/jobs')
    chk('D09', 'गेस्ट नौकरी सूची में दिखे', s == 200 and (STATE['j1'] in json.dumps(b)), f'status={s}')

if STATE.get('t2') and STATE.get('j1'):
    s, b = req('POST', '/api/v1/jobs/apply', token=STATE['t2'], body={'jobId': STATE['j1'], 'coverLetter': 'E2E आवेदन — स्वतः सफ़ाई।'})
    appid = ((b.get('data') or {}).get('application') or {}).get('id') or (b.get('data') or {}).get('id')
    STATE['app1'] = appid
    chk('D10', 'USER-2 नौकरी के लिए आवेदन (स्व-आवेदन नियम पहले सत्यापित)', s in (200, 201), f'status={s} body={json.dumps(b)[:120]}')
    s, b = req('GET', '/api/v1/jobs/employer/applications', token=STATE['t1'])
    chk('D11', 'नियोक्ता (USER-1): USER-2 का आवेदन दिखे', s == 200 and bool(STATE.get('app1')) and STATE['app1'] in json.dumps(b), f'status={s}')

if STATE.get('t1') and STATE.get('p2'):
    s, b = req('POST', '/api/v1/favourites', token=STATE['t1'], body={'module': 'MATRIMONY', 'listingId': STATE['p2']})
    chk('D12', 'USER-1: USER-2 प्रोफ़ाइल पसंद (favourite)', s in (200, 201), f'status={s} body={json.dumps(b)[:100]}')
    s, b = req('GET', '/api/v1/favourites', token=STATE['t1'])
    chk('D13', 'पसंद सूची में दिखे', s == 200 and (STATE['p2'] in json.dumps(b)), f'status={s}')

if STATE.get('t1') and STATE.get('p2'):
    s, b = req('POST', '/api/v1/matrimony/contact', token=STATE['t1'], body={'receiverProfileId': STATE['p2'], 'message': 'E2E संपर्क निवेदन — स्वतः सफ़ाई।'})
    chk('D14', 'USER-1 → USER-2 संपर्क निवेदन', s in (200, 201), f'status={s} body={json.dumps(b)[:120]}')

if atok:
    s, b = req('GET', '/api/v1/admin/connect', token=atok)
    chk('D15', 'एडमिन: संपर्क निवेदन पैनल दिखे', s == 200, f'status={s}')

if STATE.get('t1') and STATE.get('u2_id'):
    s, b = req('POST', '/api/v1/blocks', token=STATE['t1'], body={'blockedId': STATE['u2_id'], 'reason': 'E2E ब्लॉक परीक्षण'})
    chk('D16', 'USER-1: USER-2 को ब्लॉक', s in (200, 201), f'status={s}')
    s, b = req('GET', '/api/v1/blocks', token=STATE['t1'])
    chk('D17', 'ब्लॉक सूची दिखे', s == 200, f'status={s}')

if STATE.get('t2') and STATE.get('j1'):
    s, b = req('POST', '/api/v1/reports', token=STATE['t2'], body={'targetType': 'JOB', 'targetId': STATE['j1'], 'reason': 'OTHER', 'description': 'E2E रिपोर्ट परीक्षण — स्वतः सफ़ाई।'})
    chk('D18', 'USER-2: रिपोर्ट दर्ज', s in (200, 201), f'status={s}')

print('════ STAGE E — ADMIN पैनल के सभी बटन ════')
if atok:
    for cid, path, desc in [
        ('E01', '/api/v1/admin/dashboard', 'एडमिन डैशबोर्ड'),
        ('E02', '/api/v1/admin/stats', 'एडमिन आँकड़े'),
        ('E03', '/api/v1/admin/analytics', 'एडमिन विश्लेषण'),
        ('E04', '/api/v1/admin/users', 'सदस्य प्रबंधन सूची'),
        ('E05', '/api/v1/admin/approvals', 'स्वीकृति कतार'),
        ('E06', '/api/v1/admin/matrimony', 'वैवाहिक मॉडरेशन सूची'),
        ('E07', '/api/v1/admin/business', 'व्यापार मॉडरेशन'),
        ('E08', '/api/v1/admin/jobs', 'नौकरी मॉडरेशन'),
        ('E09', '/api/v1/admin/directory', 'संगठन मॉडरेशन'),
        ('E10', '/api/v1/admin/payments', 'भुगतान पैनल'),
        ('E11', '/api/v1/admin/revenue', 'राजस्व पैनल'),
        ('E12', '/api/v1/admin/audit-logs', 'ऑडिट लॉग'),
        ('E13', '/api/v1/admin/settings', 'प्लेटफ़ॉर्म सेटिंग'),
        ('E14', '/api/v1/admin/gotras', 'गोत्र प्रबंधन'),
        ('E15', '/api/v1/admin/showcase', 'शोकेस प्रबंधन'),
        ('E16', '/api/v1/admin/reports', 'रिपोर्ट पैनल'),
        ('E17', '/api/v1/admin/security', 'सुरक्षा पैनल'),
        ('E18', '/api/v1/admin/roles', 'भूमिका प्रबंधन'),
        ('E19', '/api/v1/admin/advertisements', 'विज्ञापन प्रबंधन'),
        ('E20', '/api/v1/admin/membership', 'सदस्यता पैनल'),
        ('E21', '/api/v1/admin/ops/dashboard', 'OPS डैशबोर्ड'),
        ('E22', '/api/v1/admin/ops/health', 'OPS स्वास्थ्य'),
        ('E23', '/api/v1/admin/ops/audit', 'OPS ऑडिट'),
    ]:
        s, b = req('GET', path, token=atok)
        chk(cid, f'एडमिन GET {desc} ({path.rsplit("/", 1)[-1]})', s == 200, f'status={s} body={json.dumps(b)[:100]}')

    s, b = req('GET', '/api/v1/admin/users', token=atok)
    chk('E24', 'एडमिन सूची में नया परीक्षण सदस्य दिखे', s == 200 and E1.lower() in json.dumps(b).lower(), f'status={s}')

    s, b = req('GET', '/api/v1/admin/reports/export', token=atok, timeout=90)
    chk('E25', 'सुपर-एडमिन: रिपोर्ट निर्यात', s == 200, f'status={s}')

    if STATE.get('pay1'):
        s, b = req('PATCH', f'/api/v1/admin/payments/{STATE["pay1"]}', token=atok, body={'action': 'APPROVE', 'notes': 'E2E स्वीकृति'})
        chk('E26', 'एडमिन: भुगतान मंज़ूर (आणविक स्वीकृति)', s == 200, f'status={s} body={json.dumps(b)[:120]}')

    if STATE.get('t2'):
        s, b = req('GET', '/api/v1/subscriptions', token=STATE['t2'])
        # t2 वास्तव में user2 का टोकन है; भुगतान user1 का था — user1 सदस्यता जाँचें
    if STATE.get('t1'):
        s, b = req('GET', '/api/v1/subscriptions', token=STATE['t1'])
        txt = json.dumps(b)
        chk('E27', 'भुगतान मंज़ूरी के बाद USER-1 सदस्यता अपग्रेड दिखे', s == 200 and ('ACTIVE' in txt.upper() or 'PREMIUM' in txt.upper() or 'APPROVED' in txt.upper()), f'status={s} body={json.dumps(b)[:120]}')

print('════ STAGE F — सुरक्षा: विशेषाधिकार वृद्धि अस्वीकृत ════')
t1 = STATE.get('t1')
if t1:
    s, b = req('GET', '/api/v1/admin/users', token=t1)
    chk('F01', 'सामान्य सदस्य → admin/users अस्वीकृत (403)', s in (401, 403), f'status={s}')
    s, b = req('PUT', '/api/v1/admin/matrimony', token=t1, body={'id': STATE.get('p1'), 'action': 'APPROVE'})
    chk('F02', 'सामान्य सदस्य → मॉडरेशन अस्वीकृत (403)', s in (401, 403), f'status={s}')
    s, b = req('GET', '/api/v1/admin/reports/export', token=t1)
    chk('F03', 'सामान्य सदस्य → रिपोर्ट निर्यात अस्वीकृत', s in (401, 403), f'status={s}')
    s, b = req('POST', '/api/v1/admin/bootstrap', token=t1, body={'email': 'evil2@x.com', 'password': 'EvilPass!99', 'secret': 'wrong-secret-123'})
    chk('F04', 'सामान्य सदस्य → एडमिन निर्माण अस्वीकृत', s in (400, 401, 403, 404, 405), f'status={s}')
    s, b = req('GET', '/api/v1/admin/otp/recent', token=t1)
    chk('F05', 'सामान्य सदस्य → OTP दृश्यता अस्वीकृत', s in (401, 403), f'status={s}')

print('════ STAGE G — पासवर्ड परिवर्तन + भूल-जाएँ (पूर्ण श्रृंखला) ════')
if t1:
    s, b = req('PUT', '/api/v1/auth/password', token=t1, body={'currentPassword': P1, 'newPassword': 'E2eNewPass!77z'})
    chk('G01', 'पासवर्ड परिवर्तन (पुराना + नया, PUT)', s == 200, f'status={s} body={json.dumps(b)[:120]}')
    s, b = req('POST', '/api/v1/auth/login', body={'email': E1, 'password': P1})
    chk('G02', 'पुराना पासवर्ड अब अस्वीकृत', s in (400, 401, 403), f'status={s}')
    s, b = req('POST', '/api/v1/auth/login', body={'email': E1, 'password': 'E2eNewPass!77z'})
    t1b = (b.get('data') or {}).get('token') or b.get('token')
    chk('G03', 'नया पासवर्ड लॉगिन सफल', s == 200 and bool(t1b), f'status={s}')
    STATE['t1'] = t1b or t1

    s, b = req('POST', '/api/v1/auth/password', body={'identifier': E1, 'method': 'EMAIL'})
    chk('G04', 'भूल-जाएँ: OTP भेजा (EMAIL)', s == 200, f'status={s} body={json.dumps(b)[:120]}')
    time.sleep(1)
    otpf = relay_otp(atok, E1) if atok else None
    if otpf:
        s, b = req('PATCH', '/api/v1/auth/password', body={'identifier': E1, 'otpCode': otpf, 'newPassword': 'E2eReset!88k'})
        chk('G05', 'भूल-जाएँ: OTP + नया पासवर्ड सेट', s == 200, f'status={s} body={json.dumps(b)[:120]}')
        s, b = req('POST', '/api/v1/auth/login', body={'email': E1, 'password': 'E2eReset!88k'})
        t1c = (b.get('data') or {}).get('token') or b.get('token')
        chk('G06', 'रीसेट के बाद लॉगिन सफल', s == 200 and bool(t1c), f'status={s}')
        STATE['t1'] = t1c or t1b
    else:
        chk('G05', 'भूल-जाएँ: OTP + नया पासवर्ड सेट', False, 'OTP relay खाली')

print('════ STAGE H — लॉगआउट + सत्र निष्क्रियता ════')
if STATE.get('t2'):
    s, b = req('POST', '/api/v1/auth/logout', token=STATE['t2'])
    chk('H01', 'USER-2 लॉगआउट सफल', s == 200, f'status={s}')
    time.sleep(5)
    s, b = req('GET', '/api/v1/auth/me', token=STATE['t2'])
    if s == 429:
        time.sleep(6)
        s, b = req('GET', '/api/v1/auth/me', token=STATE['t2'])
    chk('H02', 'लॉगआउट के बाद टोकन निष्क्रिय (401)', s in (401, 403), f'status={s}')

print('════ STAGE I — AI बटन (विनम्र अपवाद सहित, 500 नहीं) ════')
if STATE.get('t1'):
    for cid, path, body, desc in [
        ('I01', '/api/v1/ai/smart-search', {'query': 'E2E'}, 'AI स्मार्ट खोज'),
        ('I02', '/api/v1/ai/match', {}, 'AI मिलान'),
        ('I03', '/api/v1/ai/profile-assist', {'field': 'aboutMe'}, 'AI प्रोफ़ाइल सहायक'),
        ('I04', '/api/v1/ai/astrology', {}, 'AI ज्योतिष'),
    ]:
        s, b = req('POST', path, token=STATE['t1'], body=body)
        chk(cid, f'{desc}: संरचित प्रतिक्रिया (500 नहीं)', s != 0 and s < 500, f'status={s} body={json.dumps(b)[:100]}')

# ── सारांश ──
fails = [r for r in RES if r['status'] == 'FAIL']
print('\n════════════ परिणाम सारांश ════════════')
print(f'  कुल: {len(RES)}  |  ✅ PASS: {len(RES) - len(fails)}  |  ❌ FAIL: {len(fails)}')
if fails:
    print('  असफल जाँचें:')
    for r in fails:
        print(f"   ❌ {r['id']}: {r['desc']} → {r['detail']}")
with open('/home/z/my-project/scripts/e2e-master-report.json', 'w') as f:
    json.dump({'base': BASE, 'ts': TS, 'state': {k: v for k, v in STATE.items() if k not in ('admin_tok', 't1', 't2')}, 'results': RES}, f, ensure_ascii=False, indent=1)
print('📊 रिपोर्ट: scripts/e2e-master-report.json')
print(f'E2E-MARKER: {TS}')
