import hashlib, hmac, json
from datetime import datetime, timezone, timedelta
from sqlalchemy import select
from app import main


def _signed(client, payload, path='/api/webhooks/gps'):
    raw=json.dumps(payload,separators=(',',':')).encode()
    sig=hmac.new(main.WEBHOOK_SECRET.encode(),raw,hashlib.sha256).hexdigest()
    return client.post(path,content=raw,headers={'Content-Type':'application/json','X-Webhook-Signature':sig})


def test_gps_webhook_persists_and_deduplicates(client):
    payload={'organization_id':'org-a','vehicle_id':'TRUCK-01','device_id':'gps-1','latitude':13.34,'longitude':77.10,'observed_at':datetime.now(timezone.utc).isoformat(),'provider':'fleet-test-fixture','event_id':'gps-event-1','accuracy_m':8.0,'speed_kph':0}
    first=_signed(client,payload)
    assert first.status_code==200, first.text
    assert first.json()['created'] is True
    second=_signed(client,payload)
    assert second.status_code==200
    assert second.json()['created'] is False


def test_gps_webhook_rejects_bad_signature_and_invalid_coordinates(client):
    payload={'organization_id':'org-a','vehicle_id':'TRUCK-01','device_id':'gps-1','latitude':130,'longitude':77.1,'observed_at':datetime.now(timezone.utc).isoformat(),'provider':'fixture','event_id':'bad-1'}
    raw=json.dumps(payload).encode()
    bad=client.post('/api/webhooks/gps',content=raw,headers={'X-Webhook-Signature':'bad'})
    assert bad.status_code==401
    invalid=_signed(client,payload)
    assert invalid.status_code==422


def test_facility_registry_and_recommendations_require_fresh_gps(client):
    shipment=client.post('/api/shipments',json={'code':'S-GPS','product':'Strawberry','vehicle':'TRUCK-02','min_c':0,'max_c':4,'breach_seconds':0}).json()
    facility=client.post('/api/facilities',json={'name':'Verified Cold Store','address':'Test Industrial Area, Karnataka','latitude':13.35,'longitude':77.11,'facility_type':'cold_storage','supported_products':['Strawberry'],'min_storage_c':0,'max_storage_c':4,'availability_status':'unknown','data_source':'operator verified registry entry'} )
    assert facility.status_code==200, facility.text
    before=client.get(f"/api/shipments/{shipment['id']}/facility-recommendations")
    assert before.status_code==200 and before.json()['available'] is False
    payload={'organization_id':'org-a','vehicle_id':'TRUCK-02','device_id':'gps-2','latitude':13.34,'longitude':77.10,'observed_at':datetime.now(timezone.utc).isoformat(),'provider':'fleet-test-fixture','event_id':'gps-event-2'}
    assert _signed(client,payload).status_code==200
    after=client.get(f"/api/shipments/{shipment['id']}/facility-recommendations")
    assert after.status_code==200 and after.json()['available'] is True
    assert after.json()['recommendations'][0]['distance_type']=='straight_line_estimate_not_route'
    assert after.json()['recommendations'][0]['availability_verified'] is False


def test_driver_cannot_approve_recommendation(client):
    with main.SessionLocal() as db:
        inc=main.Incident(org_id='org-a',shipment_id=1,started_at=main.now(),min_observed_c=5,max_observed_c=7)
        db.add(inc); db.flush()
        rec=main.AgentRecommendation(org_id='org-a',incident_id=inc.id,title='Check equipment',rationale='Evidence review',evidence_json='{}')
        db.add(rec); db.commit(); rid=rec.id
        driver=main.User(email='driver@example.com',password_hash=main.hashpw('password123'),role='driver',org_id='org-a')
        db.add(driver); db.commit()
    token=main.token_for('driver@example.com','org-a','driver')
    response=client.patch(f'/api/agent/recommendations/{rid}',json={'approval_status':'approved'},headers={'Authorization':'Bearer '+token})
    assert response.status_code==403


def test_manual_reading_source_cannot_be_spoofed(client):
    shipment=client.post('/api/shipments',json={'code':'S-SOURCE','product':'Dairy','min_c':0,'max_c':4,'breach_seconds':0}).json()
    response=client.post(f"/api/shipments/{shipment['id']}/readings",json={'temperature_c':2,'observed_at':datetime.now(timezone.utc).isoformat(),'device_id':'operator','source':'tive_webhook'})
    assert response.status_code==200
    readings=client.get(f"/api/shipments/{shipment['id']}/readings").json()
    assert readings[0]['source']=='operator_manual'


def test_security_headers_and_readiness(client):
    response=client.get('/ready')
    assert response.status_code==200
    assert response.headers['x-content-type-options']=='nosniff'
    assert response.headers['x-frame-options']=='DENY'


def test_google_routes_adapter_uses_server_key_and_returns_estimates(client, monkeypatch):
    import io
    shipment=client.post('/api/shipments',json={'code':'S-ROUTE','product':'Strawberry','vehicle':'TRUCK-ROUTE','min_c':0,'max_c':4,'breach_seconds':0}).json()
    facility=client.post('/api/facilities',json={'name':'Route Test Cold Store','address':'Test Road, Karnataka','latitude':13.36,'longitude':77.12,'supported_products':['Strawberry'],'min_storage_c':0,'max_storage_c':4,'data_source':'verified operator registry'}).json()
    gps={'organization_id':'org-a','vehicle_id':'TRUCK-ROUTE','device_id':'gps-route','latitude':13.34,'longitude':77.10,'observed_at':datetime.now(timezone.utc).isoformat(),'provider':'fleet-test-fixture','event_id':'gps-route-1'}
    assert _signed(client,gps).status_code==200
    monkeypatch.setattr(main,'GOOGLE_MAPS_API_KEY','server-side-test-key')
    captured={}
    class FakeResponse:
        def __enter__(self): return self
        def __exit__(self,*args): return False
        def read(self): return b'{"routes":[{"distanceMeters":4200,"duration":"600s"}]}'
    def fake_urlopen(request,timeout=0):
        captured['url']=request.full_url
        captured['key']=request.get_header('X-goog-api-key')
        captured['timeout']=timeout
        return FakeResponse()
    monkeypatch.setattr(main.urllib.request,'urlopen',fake_urlopen)
    response=client.get(f"/api/shipments/{shipment['id']}/facility-routes/{facility['id']}")
    assert response.status_code==200, response.text
    assert response.json()['estimated'] is True
    assert response.json()['distance_meters']==4200
    assert response.json()['duration_seconds']==600
    assert captured['url']=='https://routes.googleapis.com/directions/v2:computeRoutes'
    assert captured['key']=='server-side-test-key'


def test_driver_cannot_create_shipment(client):
    with main.SessionLocal() as db:
        db.add(main.User(email='driver2@example.com',password_hash=main.hashpw('password123'),role='driver',org_id='org-a')); db.commit()
    token=main.token_for('driver2@example.com','org-a','driver')
    response=client.post('/api/shipments',json={'code':'FORBIDDEN','product':'Dairy','min_c':0,'max_c':4},headers={'Authorization':'Bearer '+token})
    assert response.status_code==403


def test_login_rate_limit_returns_429(client, monkeypatch):
    monkeypatch.setattr(main,'LOGIN_MAX_ATTEMPTS',2)
    main._LOGIN_FAILURES.clear()
    first=client.post('/api/auth/login',json={'email':'missing@example.com','password':'bad'})
    second=client.post('/api/auth/login',json={'email':'missing@example.com','password':'bad'})
    third=client.post('/api/auth/login',json={'email':'missing@example.com','password':'bad'})
    assert first.status_code==401 and second.status_code==401 and third.status_code==429
    main._LOGIN_FAILURES.clear()


def test_alembic_fresh_database_migration(monkeypatch, tmp_path):
    from alembic import command
    from alembic.config import Config
    from sqlalchemy import create_engine, inspect
    database=tmp_path/'migrated.db'
    url='sqlite:///'+str(database)
    monkeypatch.setenv('DATABASE_URL',url)
    config=Config(str(__import__('pathlib').Path(__file__).resolve().parents[1]/'alembic.ini'))
    config.set_main_option('sqlalchemy.url',url)
    command.upgrade(config,'head')
    inspector=inspect(create_engine(url))
    assert inspector.has_table('alembic_version')
    assert inspector.has_table('gps_readings')
    assert inspector.has_table('facilities')
    assert inspector.has_table('shipments')


def test_generic_sensor_webhook_rejects_stale_event(client):
    shipment=client.post('/api/shipments',json={'code':'S-STALE','product':'Dairy','min_c':0,'max_c':4,'breach_seconds':0}).json()
    payload={'organization_id':'org-a','shipment_code':shipment['code'],'temperature_c':7,'observed_at':(datetime.now(timezone.utc)-timedelta(days=3)).isoformat(),'device_id':'sensor-stale','event_id':'stale-event-1'}
    response=_signed(client,payload,path='/api/webhooks/readings')
    assert response.status_code==422
    assert 'stale' in response.json()['detail'].lower()
