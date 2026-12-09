#!/usr/bin/env python3
"""BANDHAN — DB integrity sweep via Supabase Management API.
Checks orphaned FK references across all user-linked tables and
cleans expired OTP verification rows.

Usage: python3 scripts/db-integrity-sweep.py
Requires: /tmp/sbt (Supabase personal access token)
Output: scripts/db-integrity-report.json + console summary
"""
import json
import subprocess
import sys
from pathlib import Path

PROJECT = 'sryszjmeikgvbvhjtjmq'
TOKEN = Path('/tmp/sbt').read_text().strip()
OUT = Path(__file__).resolve().parent / 'db-integrity-report.json'

def run_sql(sql: str):
    body = json.dumps({"query": sql})
    r = subprocess.run([
        'curl', '-s', '-X', 'POST',
        f'https://api.supabase.com/v1/projects/{PROJECT}/database/query',
        '-H', f'Authorization: Bearer {TOKEN}',
        '-H', 'Content-Type: application/json',
        '--data-binary', body,
    ], capture_output=True, text=True, timeout=60)
    try:
        return json.loads(r.stdout)
    except Exception:
        return [{'error': r.stdout[:300]}]

# Orphan checks: child rows pointing at missing parents
ORPHANS = [
    ('Profile', 'userId', 'User'),
    ('Business', 'ownerId', 'User'),
    ('Job', 'employerId', 'User'),
    ('Directory', 'ownerId', 'User'),
    ('UserSession', 'userId', 'User'),
    ('Payment', 'userId', 'User'),
    ('Membership', 'userId', 'User'),
    ('Notification', 'userId', 'User'),
    ('Favourite', 'userId', 'User'),
]

def main():
    report = {'orphans': [], 'expiredOtpsBefore': None, 'deletedOtps': None, 'errors': []}

    # 1. Orphan sweep
    for table, fk, parent in ORPHANS:
        sql = (
            f'SELECT count(*)::int AS orphans FROM "{table}" t '
            f'LEFT JOIN "{parent}" p ON t."{fk}" = p.id '
            f'WHERE p.id IS NULL'
        )
        rows = run_sql(sql)
        if rows and isinstance(rows, list) and 'orphans' in rows[0]:
            n = rows[0]['orphans']
            report['orphans'].append({'table': table, 'fk': fk, 'parent': parent, 'count': n})
            print(f'  {"OK" if n == 0 else "ORPHANS!"} {table}.{fk} -> {parent}: {n}')
        else:
            report['errors'].append({'table': table, 'response': rows})
            print(f'  ERR {table}: {str(rows)[:120]}')

    # 2. Expired OTP cleanup
    cnt = run_sql('SELECT count(*)::int AS n FROM "OtpVerification" WHERE "expiresAt" < now()')
    if cnt and isinstance(cnt, list) and 'n' in cnt[0]:
        report['expiredOtpsBefore'] = cnt[0]['n']
        print(f'  expired OTP rows: {cnt[0]["n"]}')
        if cnt[0]['n'] > 0:
            dele = run_sql('DELETE FROM "OtpVerification" WHERE "expiresAt" < now()')
            print(f'  deleted: {dele if isinstance(dele, int) else len(dele) if isinstance(dele, list) else dele}')

    # 3. Final counts
    final = run_sql(
        'SELECT (SELECT count(*)::int FROM "User") AS users, '
        '(SELECT count(*)::int FROM "OtpVerification") AS otps, '
        '(SELECT count(*)::int FROM "UserSession") AS sessions, '
        '(SELECT count(*)::int FROM "Favourite") AS favourites, '
        '(SELECT count(*)::int FROM "Payment") AS payments, '
        '(SELECT count(*)::int FROM "Membership") AS memberships, '
        '(SELECT count(*)::int FROM "Notification") AS notifications'
    )
    report['finalCounts'] = final
    print('  final counts:', json.dumps(final))

    orphan_total = sum(o['count'] for o in report['orphans'])
    report['orphanTotal'] = orphan_total
    OUT.write_text(json.dumps(report, indent=1))
    print('=' * 50)
    print(f'RESULT: {orphan_total} orphaned rows, {report["expiredOtpsBefore"]} expired OTPs cleaned')
    print(f'Report: {OUT}')

if __name__ == '__main__':
    main()
