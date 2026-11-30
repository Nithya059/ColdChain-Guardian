"""Import all six published strawberry shipment splits into isolated historical replay shipments.

This is an analysis/replay tool, NOT a live-feed simulator. It uses the normalized
relative-replay timestamps emitted by download_strawberry_truck_dataset.py by default.
"""
from __future__ import annotations
import argparse, csv, io, json, os, uuid
from pathlib import Path
import httpx

BASE = Path(__file__).resolve().parents[1]
def load_env_file():
    path = BASE / '.env'
    if not path.exists(): return
    for line in path.read_text(encoding='utf-8').splitlines():
        line=line.strip()
        if not line or line.startswith('#') or '=' not in line: continue
        key,value=line.split('=',1)
        os.environ.setdefault(key.strip(), value.strip().strip(chr(34)).strip(chr(39)))

SPLITS = [f'S{i}' for i in range(1, 7)]

def chunks(rows, size=3500):
    for start in range(0, len(rows), size):
        yield rows[start:start + size]

def main():
    load_env_file()
    ap = argparse.ArgumentParser(description='Replay all six public historical strawberry shipments into ColdChain Guardian.')
    ap.add_argument('--base-url', default=os.getenv('COLDCHAIN_BASE_URL', 'http://127.0.0.1:8000'))
    ap.add_argument('--email', default=os.getenv('ADMIN_EMAIL', 'admin@coldchain.local'))
    ap.add_argument('--password', default=os.getenv('ADMIN_PASSWORD'))
    ap.add_argument('--data-dir', default='data/strawberry_truck')
    ap.add_argument('--min-c', type=float, default=0.0, help='Study replay lower threshold only; not a universal food-safety limit.')
    ap.add_argument('--max-c', type=float, default=4.0, help='Study replay upper threshold only; not a universal food-safety limit.')
    ap.add_argument('--breach-seconds', type=int, default=1800, help='Replay detection threshold; choose according to the experiment.')
    ap.add_argument('--run-id', default=uuid.uuid4().hex[:8])
    ap.add_argument('--dry-run', action='store_true')
    args = ap.parse_args()
    if not args.password and not args.dry_run:
        ap.error('Provide --password or ADMIN_PASSWORD environment variable; never put credentials in source code.')
    data_dir = (BASE / args.data_dir).resolve()
    manifest_path = data_dir / 'manifest.json'
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
        if manifest.get('timestamp_mode') != 'relative-replay':
            raise SystemExit('Replay requires timestamp_mode=relative-replay. Absolute timestamp data must be reviewed separately.')
        if manifest.get('timestamp_semantics') != 'synthetic_utc_anchor_preserving_within_shipment_elapsed_intervals_only':
            raise SystemExit('Dataset manifest timestamp semantics are not the expected safe replay mode.')
    files = {s: data_dir / f'{s.lower()}_readings.csv' for s in SPLITS}
    missing = [str(p) for p in files.values() if not p.exists()]
    if missing:
        raise SystemExit('Missing normalized shipment CSVs. Run scripts/download_strawberry_truck_dataset.py first:\n' + '\n'.join(missing))
    loaded = {}
    for shipment, path in files.items():
        with path.open(newline='', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f)
            if not {'temperature_c', 'observed_at', 'device_id', 'external_id'}.issubset(reader.fieldnames or []):
                raise SystemExit(f'{path} is missing required normalized columns.')
            rows = list(reader)
        if not rows:
            raise SystemExit(f'{path} contains no normalized sensor readings.')
        loaded[shipment] = rows
    print('Validated full six-shipment CSV set:')
    for shipment, rows in loaded.items(): print(f'  {shipment}: {len(rows):,} sensor readings')
    total = sum(map(len, loaded.values()))
    print(f'Total normalized sensor readings: {total:,}')
    if args.dry_run:
        print('DRY RUN: no API calls made.')
        return
    report = {'dataset': 'NifferLi/cold-chain-strawberry-sensors', 'license': 'CC BY 4.0', 'run_id': args.run_id,
              'timestamp_semantics': 'synthetic_UTC_anchor_preserving_within_shipment_elapsed_intervals_only',
              'thresholds': {'min_c': args.min_c, 'max_c': args.max_c, 'breach_seconds': args.breach_seconds,
                             'warning': 'Research replay settings only; not operational food-safety limits.'}, 'shipments': []}
    with httpx.Client(base_url=args.base_url.rstrip('/'), timeout=90.0) as client:
        login = client.post('/api/auth/login', json={'email': args.email, 'password': args.password})
        login.raise_for_status()
        token = login.json()['access_token']
        client.headers['Authorization'] = f'Bearer {token}'
        for shipment, rows in loaded.items():
            code = f'HIST-{shipment}-{args.run_id}'
            create = client.post('/api/shipments', json={
                'code': code, 'product': 'Strawberries (historical research replay)',
                'driver_name': 'Historical dataset — not a live driver', 'vehicle': f'HISTORICAL-{shipment}',
                'min_c': args.min_c, 'max_c': args.max_c, 'breach_seconds': args.breach_seconds,
                'sensor_id': f'{shipment}-multi-sensor'
            })
            create.raise_for_status()
            sid = create.json()['id']
            imported = duplicates = errors = 0
            for part_no, part in enumerate(chunks(rows), start=1):
                buf = io.StringIO(newline='')
                writer = csv.DictWriter(buf, fieldnames=list(part[0].keys()))
                writer.writeheader(); writer.writerows(part)
                response = client.post(f'/api/import/csv?shipment_id={sid}',
                    files={'file': (f'{shipment}-{args.run_id}-{part_no}.csv', buf.getvalue().encode(), 'text/csv')})
                response.raise_for_status()
                result = response.json()
                imported += result['created']; duplicates += result['duplicates_skipped']; errors += len(result['errors'])
                if result['errors']:
                    raise RuntimeError(f'{shipment} import row errors: {result["errors"][:5]}')
            incident_response = client.get('/api/incidents'); incident_response.raise_for_status()
            shipment_incidents = [x for x in incident_response.json() if x['shipment_id'] == sid]
            report['shipments'].append({'shipment': shipment, 'application_shipment_id': sid, 'code': code,
                'source_rows': len(rows), 'imported': imported, 'duplicates_skipped': duplicates,
                'row_errors': errors, 'incidents_detected': len(shipment_incidents),
                'incident_ids': [x['id'] for x in shipment_incidents]})
            print(f'{shipment}: imported={imported:,}, duplicates={duplicates}, incidents={len(shipment_incidents)}')
    report['total_sensor_readings'] = total
    report['total_imported'] = sum(x['imported'] for x in report['shipments'])
    report['total_incidents_detected'] = sum(x['incidents_detected'] for x in report['shipments'])
    report_path = data_dir / f'replay-report-{args.run_id}.json'
    report_path.write_text(json.dumps(report, indent=2), encoding='utf-8')
    print(f'Completed replay report: {report_path}')
    print('Historical replay is not live telemetry and does not authorize product release or diversion.')

if __name__ == '__main__': main()
