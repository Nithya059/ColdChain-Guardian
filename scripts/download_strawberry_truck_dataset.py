"""Download and normalize published strawberry refrigerated-transport measurements.

Source: NifferLi/cold-chain-strawberry-sensors (CC BY 4.0), derived from the
field dataset described by Abdella et al. (2021). Historical data, not live feed.
"""
from __future__ import annotations
import argparse, csv, hashlib, json, urllib.request
from pathlib import Path
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

REPO = "https://huggingface.co/datasets/NifferLi/cold-chain-strawberry-sensors/resolve/main/data"
SENSORS = ["Front_Top", "Front_Middle", "Front_Bottom", "Middle_Top", "Middle_Middle", "Middle_Bottom", "Rear_Top", "Rear_Middle", "Rear_Bottom"]
VALID_SHIPMENTS = {"S1", "S2", "S3", "S4", "S5", "S6"}
BASE = Path(__file__).resolve().parents[1]

def parse_source_time(value):
    if isinstance(value, datetime):
        return value
    raw = str(value).strip()
    for fmt in ('%Y/%m/%d %H:%M', '%Y/%m/%d %H:%M:%S', '%Y-%m-%d %H:%M', '%Y-%m-%d %H:%M:%S'):
        try:
            return datetime.strptime(raw, fmt)
        except ValueError:
            pass
    try:
        return datetime.fromisoformat(raw.replace('Z', '+00:00'))
    except ValueError as exc:
        raise ValueError(f'Unsupported source timestamp: {raw}') from exc

def load_timezone_map(path, shipments):
    mapping = json.loads(Path(path).read_text(encoding='utf-8'))
    result = {}
    for shipment in shipments:
        zone = mapping.get(shipment)
        if not zone or str(zone).startswith('REPLACE_'):
            raise SystemExit(f'Missing verified source timezone for {shipment} in {path}; do not guess it.')
        try:
            result[shipment] = ZoneInfo(zone)
        except Exception as exc:
            raise SystemExit(f'Invalid IANA timezone for {shipment}: {zone}') from exc
    return result

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output-dir', default='data/strawberry_truck')
    parser.add_argument('--shipments', default='S1,S2,S3,S4,S5,S6')
    parser.add_argument('--timezone-map', help='JSON mapping shipment IDs to verified IANA source timezones; required only with --timestamp-mode absolute.')
    parser.add_argument('--timestamp-mode', choices=['relative-replay','absolute'], default='relative-replay', help='relative-replay preserves exact elapsed intervals but anchors each shipment to a synthetic UTC epoch; absolute requires verified per-shipment IANA zones.')
    args = parser.parse_args()
    selected = [x.strip().upper() for x in args.shipments.split(',') if x.strip()]
    if not selected or any(x not in VALID_SHIPMENTS for x in selected):
        raise SystemExit('Shipments must be selected from S1,S2,S3,S4,S5,S6.')
    timezones = load_timezone_map(args.timezone_map, selected) if args.timestamp_mode == 'absolute' and args.timezone_map else {}
    if args.timestamp_mode == 'absolute' and not args.timezone_map:
        raise SystemExit('--timestamp-mode absolute requires --timezone-map with verified source timezones.')
    try:
        import pyarrow.parquet as pq
    except ImportError as exc:
        raise SystemExit('Missing pyarrow. Install project requirements first: pip install -r requirements-dataset.txt') from exc
    out = (BASE / args.output_dir).resolve()
    out.mkdir(parents=True, exist_ok=True)
    manifest = {
        'dataset': 'NifferLi/cold-chain-strawberry-sensors',
        'license': 'CC BY 4.0',
        'upstream_basis': 'Abdella et al. (2021), arXiv:2103.12895',
        'downloaded_at_utc': datetime.now(timezone.utc).isoformat(),
        'timestamp_mode': args.timestamp_mode,
        'timestamp_semantics': ('absolute_utc_converted_from_verified_source_timezone' if args.timestamp_mode == 'absolute' else 'synthetic_utc_anchor_preserving_within_shipment_elapsed_intervals_only'),
        'source_timezones': {k: v.key for k, v in timezones.items()},
        'files': [],
    }
    for shipment in selected:
        replay_anchor = datetime(2020, 1, 1, tzinfo=timezone.utc)
        first_source_time = None
        name = shipment.lower() + '-00000-of-00001.parquet'
        url = f'{REPO}/{name}'
        target = out / name
        print(f'Downloading {url}')
        req = urllib.request.Request(url, headers={'User-Agent': 'ColdChainGuardian/1.0 dataset research'})
        with urllib.request.urlopen(req, timeout=120) as response:
            blob = response.read()
        target.write_bytes(blob)
        sha = hashlib.sha256(blob).hexdigest()
        rows = pq.read_table(target).to_pylist()
        csv_path = out / f'{shipment.lower()}_readings.csv'
        created = 0
        missing_values = 0
        with csv_path.open('w', newline='', encoding='utf-8') as handle:
            writer = csv.DictWriter(handle, fieldnames=['temperature_c', 'observed_at', 'device_id', 'external_id', 'dataset_shipment_id', 'dataset_risk_level', 'dataset_conf_level', 'source_observed_at', 'timestamp_mode'])
            writer.writeheader()
            for row in rows:
                timestamp = row.get('Time') or row.get('window_end_time')
                if not timestamp:
                    continue
                raw_dt = parse_source_time(timestamp)
                if args.timestamp_mode == 'absolute':
                    dt = (raw_dt.replace(tzinfo=timezones[shipment]) if raw_dt.tzinfo is None else raw_dt).astimezone(timezone.utc)
                else:
                    # Do not guess the shipment's real timezone. Use a documented synthetic
                    # UTC anchor solely to preserve within-shipment elapsed time for replay.
                    comparable = raw_dt.replace(tzinfo=None)
                    if first_source_time is None: first_source_time = comparable
                    dt = replay_anchor + (comparable - first_source_time)
                ts = dt.isoformat().replace('+00:00', 'Z')
                for sensor in SENSORS:
                    value = row.get(sensor)
                    if value is None:
                        missing_values += 1
                        continue
                    try:
                        temp = float(value)
                    except (TypeError, ValueError):
                        continue
                    writer.writerow({
                        'temperature_c': temp,
                        'observed_at': ts,
                        'device_id': f'{shipment}-{sensor}',
                        'external_id': f'{shipment}:{ts}:{sensor}',
                        'dataset_shipment_id': shipment,
                        'dataset_risk_level': row.get('risk_level'),
                        'dataset_conf_level': row.get('conf_level'),
                        'source_observed_at': str(timestamp),
                        'timestamp_mode': args.timestamp_mode,
                    })
                    created += 1
        manifest['files'].append({
            'shipment': shipment,
            'parquet_file': name,
            'parquet_sha256': sha,
            'source_rows': len(rows),
            'normalized_sensor_readings': created,
            'missing_sensor_values': missing_values,
            'normalized_csv': csv_path.name,
            'timestamp_mode': args.timestamp_mode,
            'timestamp_semantics': manifest['timestamp_semantics'],
        })
        print(f'{shipment}: {len(rows)} source rows, {created} sensor readings -> {csv_path}')
    (out / 'manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    (out / 'ATTRIBUTION.txt').write_text(
        'Dataset: NifferLi/cold-chain-strawberry-sensors\n'
        'License: CC BY 4.0\n'
        'Underlying source: Abdella et al. (2021), A Time-Temperature Dataset for the Strawberry Cold Chain Across Multiple Shipments and Locations, arXiv:2103.12895.\n'
        'This is historical refrigerated-transport data, not a live truck feed. Default relative-replay mode uses a synthetic UTC anchor and preserves elapsed intervals only; it does NOT represent real shipment wall-clock time. Use absolute mode only with verified per-shipment IANA timezones. Risk labels are dataset-specific and are not universal food-safety rules.\n'
        'Dataset URL: https://huggingface.co/datasets/NifferLi/cold-chain-strawberry-sensors\n',
        encoding='utf-8',
    )
    print(f'Complete. Manifest: {out / "manifest.json"}')

if __name__ == '__main__':
    main()
