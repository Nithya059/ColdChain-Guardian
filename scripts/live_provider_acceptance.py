"""Run credentialed, live acceptance checks for Tive, GPS webhook and Google Routes.

This script never prints secret values. It creates clearly named integration-test records
in the ColdChain Guardian database when the relevant checks are enabled.
"""
from __future__ import annotations
import argparse, base64, hashlib, hmac, json, os, time, uuid
from datetime import datetime, timezone
from pathlib import Path
import httpx

ROOT = Path(__file__).resolve().parents[1]
def load_env_file():
    path = ROOT / '.env'
    if not path.exists(): return
    for line in path.read_text(encoding='utf-8').splitlines():
        line=line.strip()
        if not line or line.startswith('#') or '=' not in line: continue
        k,v=line.split('=',1); os.environ.setdefault(k.strip(),v.strip().strip('"').strip("'"))
def env(name, default=''): return os.getenv(name, default).strip()
def report(name,status,detail):
    print(f'[{status}] {name}: {detail}')
def main():
    load_env_file()
    ap=argparse.ArgumentParser(description='Credentialed live acceptance checks. Never use a production shipment for synthetic test events.')
    ap.add_argument('--app-url',default=env('COLDCHAIN_BASE_URL','http://127.0.0.1:8000'))
    ap.add_argument('--email',default=env('ADMIN_EMAIL','admin@coldchain.local'))
    ap.add_argument('--password',default=env('ADMIN_PASSWORD'))
    ap.add_argument('--skip-gps',action='store_true')
    ap.add_argument('--skip-google',action='store_true')
    ap.add_argument('--skip-tive',action='store_true')
    args=ap.parse_args(); results=[]
    def add(n,s,d): results.append({'check':n,'status':s,'detail':d}); report(n,s,d)

    # Tive account API authentication and configured webhook visibility.
    if not args.skip_tive:
        cid,secret,account=env('TIVE_CLIENT_ID'),env('TIVE_CLIENT_SECRET'),env('TIVE_ACCOUNT_ID')
        if not (cid and secret and account): add('Tive API authentication','BLOCKED','Set TIVE_CLIENT_ID, TIVE_CLIENT_SECRET and TIVE_ACCOUNT_ID in local .env.')
        else:
            try:
                with httpx.Client(timeout=30) as c:
                    auth=c.post('https://api.tive.com/public/v3/authenticate',data={'client_id':cid,'client_secret':secret,'grant_type':'client_credentials'},headers={'accept':'text/plain'})
                    auth.raise_for_status(); token=auth.json().get('token')
                    if not token: raise RuntimeError('Tive authentication response did not contain a bearer token')
                    wh=c.get('https://api.tive.com/public/v3/Webhooks',params={'pageSize':50,'pageNumber':1},headers={'Authorization':f'Bearer {token}','x-tive-account-id':account,'accept':'application/json'})
                    wh.raise_for_status(); data=wh.json()
                    configured_url=env('TIVE_WEBHOOK_URL')
                    serialized=json.dumps(data)
                    if configured_url and configured_url not in serialized:
                        add('Tive account API + webhook inventory','WARN','Credentials authenticated, but the configured webhook URL was not found in the first page of returned webhook records. Verify account, URL and pagination in Tive.')
                    else:
                        add('Tive account API + webhook inventory','PASS','Live bearer-token authentication and webhook inventory request succeeded. This does not prove a device measurement has reached the app.')
            except Exception as e: add('Tive account API + webhook inventory','FAIL',f'Live Tive API request failed: {type(e).__name__}: {e}')
    else: add('Tive account API + webhook inventory','SKIPPED','Skipped by command line.')

    # Application login used for GPS route acceptance.
    client=None; me=None
    if not args.skip_gps or not args.skip_google:
        if not args.password:
            add('ColdChain API login','BLOCKED','Set ADMIN_PASSWORD or pass --password.')
        else:
            try:
                client=httpx.Client(base_url=args.app_url.rstrip('/'),timeout=45)
                login=client.post('/api/auth/login',json={'email':args.email,'password':args.password}); login.raise_for_status()
                client.headers['Authorization']='Bearer '+login.json()['access_token']
                me=client.get('/api/me'); me.raise_for_status(); me=me.json()
                add('ColdChain API login','PASS','Authenticated to the running application.')
            except Exception as e:
                add('ColdChain API login','FAIL',f'Application login failed: {type(e).__name__}: {e}')

    # Signed Tive receiver smoke test using a clearly synthetic event. This validates
    # receiver signature/payload/mapping, not physical tracker delivery.
    if not args.skip_tive and client and me:
        tive_test_id=env('TIVE_TEST_SHIPMENT_ID'); tive_secret=env('TIVE_WEBHOOK_SECRET')
        if tive_test_id and tive_secret:
            try:
                run=uuid.uuid4().hex[:8]
                synthetic_tive_id=f'{tive_test_id}-ccgtest-{run}'
                sh=client.post('/api/shipments',json={'code':'TIVE-ACCEPT-'+run,'product':'Test chilled product','driver_name':'Integration test only','vehicle':'TIVE-ACCEPT-'+run,'min_c':0,'max_c':4,'breach_seconds':600,'sensor_id':'tive-acceptance','provider_shipment_id':synthetic_tive_id}); sh.raise_for_status()
                stamp=datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%SZ')
                payload={'EntityName':'CCG-TEST-DEVICE','EntryTimeEpoch':int(time.time()*1000),'EntryTimeUtc':datetime.now(timezone.utc).isoformat(timespec='seconds').replace('+00:00','Z'),'Temperature':{'Celsius':3.5},'DeviceId':'CCG-TEST-DEVICE','ShipmentId':synthetic_tive_id,'Location':{'Latitude':12.9716,'Longitude':77.5946,'Accuracy':{'Meters':15}}}
                body=json.dumps(payload,separators=(',',':')).encode()
                digest=base64.b64encode(hmac.new(tive_secret.encode(),stamp.encode()+b'.'+body,hashlib.sha256).digest()).decode()
                event=client.post('/api/webhooks/tive',content=body,headers={'X-Tive-Signature':f't={stamp},v1={digest}','Content-Type':'application/json'}); event.raise_for_status()
                if not event.json().get('gps_created'): raise RuntimeError('Tive temperature event accepted but Location coordinates were not persisted as GPS')
                add('Tive receiver temperature + GPS round-trip','PASS','Synthetic signed Tive-format event accepted; temperature and Tive Location coordinates persisted. This is not a real tracker measurement.')
            except Exception as e: add('Tive receiver signature/payload round-trip','FAIL',f'Tive receiver test failed: {type(e).__name__}: {e}')
        else:
            add('Tive receiver signature/payload round-trip','BLOCKED','Optional synthetic receiver check requires TIVE_TEST_SHIPMENT_ID and TIVE_WEBHOOK_SECRET. This is not a substitute for a real tracker event.')

    # Signed GPS webhook acceptance and location readback. This is an app endpoint test,
    # not a test of any particular fleet vendor's upstream API.
    if not args.skip_gps:
        secret=env('WEBHOOK_SECRET')
        if not (client and me and secret): add('GPS signed webhook round-trip','BLOCKED','Requires app login and WEBHOOK_SECRET. This sends a synthetic integration-test point, not a live vehicle position.')
        else:
            try:
                run=uuid.uuid4().hex[:8]; vehicle='CCG-GPS-ACCEPT-'+run
                sh=client.post('/api/shipments',json={'code':'GPS-ACCEPT-'+run,'product':'Test chilled product','driver_name':'Integration test only','vehicle':vehicle,'min_c':0,'max_c':4,'breach_seconds':600,'sensor_id':'gps-acceptance'}); sh.raise_for_status(); sid=sh.json()['id']
                payload={'organization_id':me['organization'],'vehicle_id':vehicle,'device_id':'gps-acceptance-device','latitude':12.9716,'longitude':77.5946,'observed_at':datetime.now(timezone.utc).isoformat(),'provider':'acceptance-test-not-a-fleet-feed','event_id':'gps-'+run,'accuracy_m':10,'speed_kph':0}
                body=json.dumps(payload,separators=(',',':')).encode(); sig=hmac.new(secret.encode(),body,hashlib.sha256).hexdigest()
                ingest=client.post('/api/webhooks/gps',content=body,headers={'X-Webhook-Signature':sig,'Content-Type':'application/json'}); ingest.raise_for_status()
                loc=client.get(f'/api/shipments/{sid}/location'); loc.raise_for_status()
                if not loc.json().get('available'): raise RuntimeError('GPS point accepted but shipment location did not become available')
                add('GPS signed webhook round-trip','PASS','Signed GPS payload accepted and read back from shipment location. Synthetic test point only; upstream fleet-provider delivery remains unverified.')
            except Exception as e: add('GPS signed webhook round-trip','FAIL',f'GPS endpoint round-trip failed: {type(e).__name__}: {e}')
    else: add('GPS signed webhook round-trip','SKIPPED','Skipped by command line.')

    # Live Google Routes call (direct provider API) plus optional app route path.
    if not args.skip_google:
        key=env('GOOGLE_MAPS_API_KEY'); coords=[env('ROUTE_ORIGIN_LAT'),env('ROUTE_ORIGIN_LNG'),env('ROUTE_DEST_LAT'),env('ROUTE_DEST_LNG')]
        if not key: add('Google Routes live provider call','BLOCKED','Set GOOGLE_MAPS_API_KEY in backend .env, enable Routes API and billing.')
        elif not all(coords): add('Google Routes live provider call','BLOCKED','Set ROUTE_ORIGIN_LAT, ROUTE_ORIGIN_LNG, ROUTE_DEST_LAT and ROUTE_DEST_LNG to approved test coordinates.')
        else:
            try:
                origin={'latitude':float(coords[0]),'longitude':float(coords[1])}; dest={'latitude':float(coords[2]),'longitude':float(coords[3])}
                payload={'origin':{'location':{'latLng':origin}},'destination':{'location':{'latLng':dest}},'travelMode':'DRIVE','routingPreference':'TRAFFIC_AWARE'}
                r=httpx.post('https://routes.googleapis.com/directions/v2:computeRoutes',json=payload,headers={'X-Goog-Api-Key':key,'X-Goog-FieldMask':'routes.distanceMeters,routes.duration','Content-Type':'application/json'},timeout=45)
                r.raise_for_status(); route=(r.json().get('routes') or [None])[0]
                if not route or not route.get('distanceMeters') or not route.get('duration'): raise RuntimeError('Google returned no route distance/duration')
                add('Google Routes live provider call','PASS',f'Live route returned distance={route["distanceMeters"]} m, duration={route["duration"]}.')
                if client and me and env('WEBHOOK_SECRET'):
                    run=uuid.uuid4().hex[:8]; vehicle='CCG-ROUTE-ACCEPT-'+run
                    sh=client.post('/api/shipments',json={'code':'ROUTE-ACCEPT-'+run,'product':'Test chilled product','driver_name':'Integration test only','vehicle':vehicle,'min_c':0,'max_c':4,'breach_seconds':600,'sensor_id':'route-acceptance'}); sh.raise_for_status(); sid=sh.json()['id']
                    gps_payload={'organization_id':me['organization'],'vehicle_id':vehicle,'device_id':'route-acceptance-device','latitude':origin['latitude'],'longitude':origin['longitude'],'observed_at':datetime.now(timezone.utc).isoformat(),'provider':'acceptance-test-not-a-fleet-feed','event_id':'route-gps-'+run}
                    gps_body=json.dumps(gps_payload,separators=(',',':')).encode(); gps_sig=hmac.new(env('WEBHOOK_SECRET').encode(),gps_body,hashlib.sha256).hexdigest()
                    gps_ingest=client.post('/api/webhooks/gps',content=gps_body,headers={'X-Webhook-Signature':gps_sig,'Content-Type':'application/json'}); gps_ingest.raise_for_status()
                    facility=client.post('/api/facilities',json={'name':'Route acceptance facility '+run,'address':'Test-only destination','latitude':dest['latitude'],'longitude':dest['longitude'],'facility_type':'cold_storage','supported_products':['Test chilled product'],'min_storage_c':0,'max_storage_c':4,'availability_status':'unknown','data_source':'integration acceptance test'}); facility.raise_for_status()
                    app_route=client.get(f'/api/shipments/{sid}/facility-routes/{facility.json()["id"]}'); app_route.raise_for_status()
                    if not app_route.json().get('distance_meters') or not app_route.json().get('duration_seconds'): raise RuntimeError('Application route endpoint returned no route metrics')
                    add('ColdChain-to-Google route endpoint','PASS','Backend route endpoint returned live Google route metrics using a synthetic test GPS point and test facility; not a real vehicle diversion recommendation.')
                else:
                    add('ColdChain-to-Google route endpoint','BLOCKED','Live direct Google call passed, but app login and WEBHOOK_SECRET are needed to verify the backend route endpoint with a synthetic test GPS point.')
            except Exception as e: add('Google Routes live provider call','FAIL',f'Live Google Routes request failed: {type(e).__name__}: {e}')
    else: add('Google Routes live provider call','SKIPPED','Skipped by command line.')

    out=ROOT/'data'/'live-provider-acceptance-report.json'; out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps({'created_at':datetime.now(timezone.utc).isoformat(),'app_url':args.app_url,'results':results,'note':'Synthetic GPS test events and API health checks are not proof of real vehicle telematics or physical sensor delivery.'},indent=2),encoding='utf-8')
    print(f'\nReport: {out}')
    if client: client.close()
    if any(x['status']=='FAIL' for x in results): raise SystemExit(1)
if __name__=='__main__': main()
