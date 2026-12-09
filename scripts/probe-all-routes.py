#!/usr/bin/env python3
"""BANDHAN — full-route live prober.
Extracts every page and API route from src/app, probes the live site,
classifies responses, and hunts 5xx errors. Anonymous pass + (optional)
Super-Admin pass for admin GET endpoints.

Usage: python3 scripts/probe-all-routes.py <base_url> [admin_token_file]
Output: scripts/route-probe-report.json + console summary.
"""
import json
import re
import subprocess
import sys
import urllib.error
import urllib.request
from pathlib import Path

BASE = sys.argv[1].rstrip('/') if len(sys.argv) > 1 else 'https://bandhan-sahu-connect.vercel.app'
TOKEN_FILE = sys.argv[2] if len(sys.argv) > 2 else None
ROOT = Path(__file__).resolve().parent.parent
APP = ROOT / 'src' / 'app'

UA = 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120'

def extract_routes():
    pages, apis = [], []
    for p in APP.rglob('page.tsx'):
        rel = p.relative_to(APP).with_suffix('')
        parts = [x for x in rel.parts if not (x.startswith('(') or x in ('index', 'page'))]
        route = '/' + '/'.join(parts) if parts else '/'
        pages.append(route)
    for p in APP.rglob('route.ts'):
        rel = p.relative_to(APP).with_suffix('')
        parts = [x for x in rel.parts if not (x.startswith('(') and x != 'api') and x != 'route']
        route = '/' + '/'.join(parts)
        apis.append(route)
    return sorted(set(pages)), sorted(set(apis))

def sample_path(route: str) -> str:
    """Replace dynamic segments with safe sample values."""
    def repl(m):
        name = m.group(1)
        return {'id': 'sample-id', 'code': 'xyz'}.get(name, 'sample-' + name)
    return re.sub(r'\[([^\]]+)\]', repl, route)

import time

def probe(path, method='GET', token=None, body=None):
    url = BASE + path
    headers = {'User-Agent': UA}
    if path.startswith('/api'):
        headers['Origin'] = BASE
        headers['Accept'] = 'application/json'
    if token:
        headers['Authorization'] = 'Bearer ' + token
    data = json.dumps(body).encode() if body is not None else None
    if data is not None:
        headers['Content-Type'] = 'application/json'
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        r = urllib.request.urlopen(req, timeout=30)
        return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except Exception as e:
        return -1  # network error

def main():
    pages, apis = extract_routes()
    admin_token = None
    if TOKEN_FILE:
        admin_token = Path(TOKEN_FILE).read_text().strip()
    admin_only = len(sys.argv) > 3 and sys.argv[3] == 'admin-only'
    results = []
    errors = []

    if admin_only:
        # Auth'd admin sweep only: every /admin GET endpoint with Super Admin token
        admin_apis = [r for r in apis if '/admin' in r]
        print(f'Admin sweep: {len(admin_apis)} admin endpoints with Super Admin token')
        for route in admin_apis:
            path = sample_path(route)
            code = probe(path, token=admin_token)
            time.sleep(1.5)
            status = 'OK' if code == 200 else 'WARN'
            results.append({'kind': 'admin-auth', 'route': route, 'probed': path, 'code': code, 'status': status})
            print(f'  [{status}] {code} GET {path} (admin)')
        report = {
            'base': BASE,
            'totalProbes': len(results),
            'errors': errors,
            'errorCount': len(errors),
            'results': results,
        }
        out = ROOT / 'scripts' / 'admin-probe-report.json'
        out.write_text(json.dumps(report, indent=1))
        print('=' * 60)
        print(f'RESULT: {len(results)} admin probes, {len(errors)} ERRORS')
        print(f'Report: {out}')
        sys.exit(0)

    print(f'Probing {len(pages)} pages + {len(apis)} API routes on {BASE}')

    for route in pages:
        path = sample_path(route)
        code = probe(path)
        time.sleep(0.12)
        status = 'OK' if code in (200, 301, 302, 307, 308, 404) else ('ERROR' if code >= 500 or code == -1 else 'WARN')
        if status == 'ERROR':
            errors.append({'kind': 'page', 'route': route, 'code': code})
        results.append({'kind': 'page', 'route': route, 'probed': path, 'code': code, 'status': status})
        print(f'  [{status}] {code} {path}')

    for route in apis:
        path = sample_path(route)
        code = probe(path)
        time.sleep(0.25)
        # anonymous: 2xx/3xx/4xx are all acceptable behaviors (auth/validation);
        # 5xx or network failure = real defect
        status = 'OK' if (200 <= code < 500 and code != -1) else ('ERROR' if code >= 500 or code == -1 else 'WARN')
        if status == 'ERROR':
            errors.append({'kind': 'api', 'route': route, 'code': code})
        results.append({'kind': 'api', 'route': route, 'probed': path, 'code': code, 'status': status})
        print(f'  [{status}] {code} GET {path}')

    # Auth'd admin sweep: every /admin GET endpoint with Super Admin token
    if admin_token:
        admin_apis = [r for r in apis if '/admin' in r]
        print(f'Admin sweep: {len(admin_apis)} admin endpoints with Super Admin token')
        for route in admin_apis:
            path = sample_path(route)
            code = probe(path, token=admin_token)
            time.sleep(0.25)
            status = 'OK' if code == 200 else 'WARN'
            results.append({'kind': 'admin-auth', 'route': route, 'probed': path, 'code': code, 'status': status})
            print(f'  [{status}] {code} GET {path} (admin)')

    report = {
        'base': BASE,
        'pages': len(pages),
        'apis': len(apis),
        'totalProbes': len(results),
        'errors': errors,
        'errorCount': len(errors),
        'results': results,
    }
    out = ROOT / 'scripts' / 'route-probe-report.json'
    out.write_text(json.dumps(report, indent=1))
    print('=' * 60)
    print(f'RESULT: {len(results)} probes, {len(errors)} ERRORS')
    for e in errors:
        print(f'  ERROR {e["code"]} {e["kind"]} {e["route"]}')
    print(f'Report: {out}')
    sys.exit(1 if errors else 0)

if __name__ == '__main__':
    main()
