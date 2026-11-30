from datetime import datetime, timezone
from datetime import datetime,timezone,timedelta
import json,hmac,hashlib

def shipment(c,**kw):
 d={'code':'SHP-001','product':'Chilled produce','driver_name':'Driver A','vehicle':'KA-01-AA-1234','min_c':0,'max_c':4,'breach_seconds':600,'sensor_id':'logger-1'}; d.update(kw); r=c.post('/api/shipments',json=d); assert r.status_code==200,r.text; return r.json()
def reading(c,sid,temp,minutes,source='operator_manual',external_id=''):
 t=datetime(2026,1,1,tzinfo=timezone.utc)+timedelta(minutes=minutes)
 return c.post(f'/api/shipments/{sid}/readings',json={'temperature_c':temp,'observed_at':t.isoformat(),'device_id':'logger-1','source':source,'external_id':external_id or None})
def test_health(client): assert client.get('/health').json()['status']=='ok'
def test_auth_required(client):
 c=client; old=c.headers.pop('Authorization'); assert c.get('/api/shipments').status_code==401; c.headers['Authorization']=old
def test_bad_login(client): assert client.post('/api/auth/login',json={'email':'test@example.com','password':'bad'}).status_code==401
def test_create_shipment(client): assert shipment(client)['code']=='SHP-001'
def test_invalid_range(client): assert client.post('/api/shipments',json={'code':'x','product':'x','min_c':4,'max_c':0}).status_code==422
def test_reading_persists(client):
 s=shipment(client,breach_seconds=0); assert reading(client,s['id'],2,0).status_code==200; assert len(client.get(f"/api/shipments/{s['id']}/readings").json())==1
def test_breach_detected_after_duration(client):
 s=shipment(client); sid=s['id']; reading(client,sid,6,0); reading(client,sid,7,10); assert len(client.get('/api/incidents').json())==1
def test_no_incident_before_duration(client):
 s=shipment(client); reading(client,s['id'],6,0); assert len(client.get('/api/incidents').json())==0
def test_duplicate_external_event(client):
 s=shipment(client,breach_seconds=0); reading(client,s['id'],6,0,'provider', 'evt-1'); reading(client,s['id'],6,0,'provider','evt-1'); assert len(client.get(f"/api/shipments/{s['id']}/readings").json())==1
def test_repeated_breach_one_active_incident(client):
 s=shipment(client,breach_seconds=0); sid=s['id']; reading(client,sid,6,0); reading(client,sid,7,1); assert len(client.get('/api/incidents').json())==1
def test_in_range_resets_breach_duration(client):
 s=shipment(client); sid=s['id']; reading(client,sid,6,0); reading(client,sid,3,5); reading(client,sid,6,10); assert len(client.get('/api/incidents').json())==0
def test_incident_recovers_monitoring_not_food_safety(client):
 s=shipment(client,breach_seconds=0); sid=s['id']; reading(client,sid,6,0); reading(client,sid,3,1); i=client.get('/api/incidents').json()[0]; assert i['status']=='monitoring_recovered'
def test_csv_import(client):
 s=shipment(client,breach_seconds=0); import io
 r=client.post(f"/api/import/csv?shipment_id={s['id']}",files={'file':('real-export.csv',b'temperature_c,observed_at,device_id\n3.2,2026-01-01T00:00:00Z,L1\n', 'text/csv')}); assert r.status_code==200 and r.json()['created']==1
def test_csv_rejects_bad_columns(client):
 s=shipment(client); r=client.post(f"/api/import/csv?shipment_id={s['id']}",files={'file':('bad.csv',b'a,b\n1,2\n','text/csv')}); assert r.status_code==422
def test_csv_duplicate_import(client):
 s=shipment(client); payload=b'temperature_c,observed_at\n3,2026-01-01T00:00:00Z\n';
 for expected in [1,0]:
  r=client.post(f"/api/import/csv?shipment_id={s['id']}",files={'file':('same.csv',payload,'text/csv')}); assert r.json()['created']==expected

def test_voice_parser_and_followup(client):
 s=shipment(client,breach_seconds=0); sid=s['id']; reading(client,sid,6,0); iid=client.get('/api/incidents').json()[0]['id']; r=client.post(f'/api/incidents/{iid}/voice-reports',json={'transcript':'The door was open for ten minutes. I closed it now.'}).json(); assert r['duration_minutes']==10 and r['cause'] and r['corrective_action'] and not r['missing_fields']
def test_voice_missing_fields(client):
 s=shipment(client,breach_seconds=0); reading(client,s['id'],6,0); iid=client.get('/api/incidents').json()[0]['id']; r=client.post(f'/api/incidents/{iid}/voice-reports',json={'transcript':'Something happened'}).json(); assert len(r['missing_fields'])==3
def test_voice_confirm(client):
 s=shipment(client,breach_seconds=0); reading(client,s['id'],6,0); iid=client.get('/api/incidents').json()[0]['id']; r=client.post(f'/api/incidents/{iid}/voice-reports',json={'transcript':'door open ten minutes closed'}).json(); q=client.post(f"/api/voice-reports/{r['id']}/confirm",json={'confirmed':True}); assert q.json()['confirmed']
def test_voice_wrong_org_hidden(client): assert client.post('/api/voice-reports/999/confirm',json={'confirmed':True}).status_code==404
def test_recovery_action(client):
 s=shipment(client,breach_seconds=0); reading(client,s['id'],6,0); iid=client.get('/api/incidents').json()[0]['id']; r=client.post(f'/api/incidents/{iid}/actions',json={'action':'Move shipment to backup cold room','assigned_to':'Ops'}); assert r.status_code==200

def test_completion_requires_evidence(client):
 s=shipment(client,breach_seconds=0); reading(client,s['id'],6,0); iid=client.get('/api/incidents').json()[0]['id']; a=client.post(f'/api/incidents/{iid}/actions',json={'action':'Inspect','assigned_to':'Ops'}).json(); assert client.patch(f"/api/actions/{a['id']}",json={'status':'completed'}).status_code==422
def test_action_completion_with_evidence(client):
 s=shipment(client,breach_seconds=0); reading(client,s['id'],6,0); iid=client.get('/api/incidents').json()[0]['id']; a=client.post(f'/api/incidents/{iid}/actions',json={'action':'Inspect','assigned_to':'Ops'}).json(); q=client.patch(f"/api/actions/{a['id']}",json={'status':'completed','completion_evidence':'Photo and inspection checklist attached'}); assert q.json()['status']=='completed'
def test_signed_provider_webhook(client):
 s=shipment(client,breach_seconds=0); p={'organization_id':'org-a','shipment_code':s['code'],'temperature_c':6,'observed_at':datetime.now(timezone.utc).isoformat(),'device_id':'logger-1','event_id':'provider-1'}; body=json.dumps(p).encode(); sig=hmac.new('dev-webhook-secret-change-me'.encode(),body,hashlib.sha256).hexdigest(); r=client.post('/api/webhooks/readings',content=body,headers={'X-Webhook-Signature':sig,'Content-Type':'application/json'}); assert r.status_code==200 and r.json()['created']
def test_unsigned_webhook_rejected(client): assert client.post('/api/webhooks/readings',json={}).status_code==401
def test_data_sources_disclosed(client):
 r=client.get('/api/data-sources'); assert r.status_code==200 and any(x['type']=='provider_webhook' for x in r.json()['sources'])
def test_audit_events(client):
 s=shipment(client,breach_seconds=0); reading(client,s['id'],6,0); assert len(client.get('/api/audit').json())>=2
def test_analytics(client): assert client.get('/api/analytics').status_code==200
def test_tenant_isolation(client):
 s=shipment(client); from app import main
 with main.SessionLocal() as db: db.add(main.User(email='other@example.com',password_hash=main.hashpw('password123'),role='admin',org_id='org-b')); db.commit()
 r=client.post('/api/auth/login',json={'email':'other@example.com','password':'password123'}); other=client; old=other.headers['Authorization']; other.headers['Authorization']='Bearer '+r.json()['access_token']; assert other.get('/api/shipments').json()==[]; other.headers['Authorization']=old
def test_full_end_to_end_csv_to_verified_recovery(client):
    s=shipment(client,breach_seconds=600); sid=s['id']
    csv_data=b'temperature_c,observed_at,device_id,external_id\n6.2,2026-01-01T00:00:00Z,logger-A,e2e-1\n7.1,2026-01-01T00:10:00Z,logger-A,e2e-2\n'
    imported=client.post(f'/api/import/csv?shipment_id={sid}',files={'file':('measured-export.csv',csv_data,'text/csv')})
    assert imported.status_code==200 and imported.json()['created']==2
    inc=client.get('/api/incidents').json(); assert len(inc)==1; iid=inc[0]['id']
    report=client.post(f'/api/incidents/{iid}/voice-reports',json={'transcript':'The door was open for ten minutes. I closed it now.'}).json()
    assert report['duration_minutes']==10 and report['missing_fields']==[]
    confirmed=client.post(f"/api/voice-reports/{report['id']}/confirm",json={'confirmed':True})
    assert confirmed.status_code==200 and confirmed.json()['confirmed'] is True
    action=client.post(f'/api/incidents/{iid}/actions',json={'action':'Inspect cargo and move to verified cold storage if required','assigned_to':'Control room operator'}).json()
    completed=client.patch(f"/api/actions/{action['id']}",json={'status':'completed','completion_evidence':'Inspection completed; evidence reference QA-001'})
    assert completed.status_code==200 and completed.json()['status']=='completed'
    timeline=client.get(f'/api/incidents/{iid}/timeline').json()
    assert any(x['event']=='voice_report.confirmed' for x in timeline)
    assert any(x['event']=='recovery_action.completed' for x in timeline)
def test_web_application_and_static_assets(client):
    page=client.get('/'); js=client.get('/static/app.js')
    assert page.status_code==200 and 'ColdChain Guardian' in page.text
    assert js.status_code==200 and 'function login' in js.text

def test_autonomous_agent_creates_evidence_linked_recommendation(client):
    from app import main
    s=shipment(client,breach_seconds=0)
    reading(client,s['id'],8,0)
    # Deterministically drain the durable job queue; the background worker may also do this.
    main.process_agent_jobs()
    jobs=client.get('/api/agent/jobs').json()
    recs=client.get('/api/agent/recommendations').json()
    assert jobs and any(j['status']=='completed' for j in jobs)
    assert len(recs)==1
    assert recs[0]['approval_status']=='pending'
    assert recs[0]['evidence']['latest_temperature_c']==8.0
    assert recs[0]['evidence']['shipment_code']=='SHP-001'

def test_agent_recommendation_requires_explicit_human_decision(client):
    from app import main
    s=shipment(client,breach_seconds=0); reading(client,s['id'],8,0); main.process_agent_jobs()
    rec=client.get('/api/agent/recommendations').json()[0]
    assert rec['approval_status']=='pending'
    assert client.patch(f"/api/agent/recommendations/{rec['id']}",json={'approval_status':'approved'}).json()['approval_status']=='approved'

def test_agent_jobs_and_recommendations_are_tenant_scoped(client):
    from app import main
    s=shipment(client,breach_seconds=0); reading(client,s['id'],8,0); main.process_agent_jobs()
    assert client.get('/api/agent/status').status_code==200
    assert client.get('/api/agent/jobs').json()
    with main.SessionLocal() as db:
        db.add(main.User(email='tenant-b@example.com',password_hash=main.hashpw('password123'),role='admin',org_id='org-b')); db.commit()
    token=client.post('/api/auth/login',json={'email':'tenant-b@example.com','password':'password123'}).json()['access_token']
    old=client.headers['Authorization']; client.headers['Authorization']='Bearer '+token
    assert client.get('/api/agent/jobs').json()==[]
    assert client.get('/api/agent/recommendations').json()==[]
    client.headers['Authorization']=old

def test_tive_webhook_signature_and_default_device_payload(client,monkeypatch):
    from app import main
    monkeypatch.setenv('TIVE_WEBHOOK_SECRET','tive-test-secret')
    s=shipment(client,breach_seconds=0)
    # Add the real provider shipment mapping to the shipment created in this test.
    with main.SessionLocal() as db:
        obj=db.scalar(main.select(main.Shipment).where(main.Shipment.id==s['id']))
        obj.provider_shipment_id='tive-shipment-123'; db.commit()
    event_time=datetime.now(timezone.utc)
    payload={'EntityName':'TIVE-DEVICE-1','EntryTimeEpoch':int(event_time.timestamp()*1000),'EntryTimeUtc':event_time.isoformat(),'Temperature':{'Celsius':7.5},'DeviceId':'TIVE-DEVICE-1','ShipmentId':'tive-shipment-123','Location':{'Latitude':12.9716,'Longitude':77.5946,'Accuracy':{'Meters':12}}}
    raw=json.dumps(payload,separators=(',',':')).encode(); stamp=event_time.strftime('%Y-%m-%d %H:%M:%SZ')
    sig=__import__('base64').b64encode(hmac.new(b'tive-test-secret',stamp.encode()+b'.'+raw,hashlib.sha256).digest()).decode()
    r=client.post('/api/webhooks/tive',content=raw,headers={'X-Tive-Signature':f't={stamp},v1={sig}','Content-Type':'application/json'})
    assert r.status_code==200,r.text
    assert r.json()['source']=='tive_webhook' and r.json()['gps_created'] is True
    location=client.get(f"/api/shipments/{s['id']}/location").json()
    assert location['available'] and location['provider']=='tive' and location['latitude']==12.9716
    duplicate=client.post('/api/webhooks/tive',content=raw,headers={'X-Tive-Signature':f't={stamp},v1={sig}','Content-Type':'application/json'})
    assert duplicate.status_code==200 and duplicate.json()['created'] is False
    assert len(client.get(f"/api/shipments/{s['id']}/readings").json())==1

def test_tive_webhook_rejects_invalid_signature(client,monkeypatch):
    monkeypatch.setenv('TIVE_WEBHOOK_SECRET','tive-test-secret')
    r=client.post('/api/webhooks/tive',content=b'{}',headers={'X-Tive-Signature':'t=2026-11-29 09:40:00Z,v1=bad'})
    assert r.status_code==401

def test_tive_webhook_requires_secret_configuration(client,monkeypatch):
    monkeypatch.delenv('TIVE_WEBHOOK_SECRET',raising=False)
    r=client.post('/api/webhooks/tive',content=b'{}')
    assert r.status_code==503

def test_multi_sensor_same_timestamp_is_one_timepoint_not_duration(client):
    s=shipment(client,breach_seconds=600)
    sid=s['id']
    for sensor,temp in [('front-top',7),('middle-top',8),('rear-top',6)]:
        r=client.post(f'/api/shipments/{sid}/readings',json={'temperature_c':temp,'observed_at':'2026-01-01T00:00:00Z','device_id':sensor,'source':'historical_dataset','external_id':sensor+'-0'})
        assert r.status_code==200
    assert client.get('/api/incidents').json()==[]
    r=client.post(f'/api/shipments/{sid}/readings',json={'temperature_c':7,'observed_at':'2026-01-01T00:10:00Z','device_id':'front-top','source':'historical_dataset','external_id':'front-top-1'})
    assert r.status_code==200
    assert len(client.get('/api/incidents').json())==1

def test_multi_sensor_any_probe_breach_counts_at_timestamp(client):
    s=shipment(client,breach_seconds=0); sid=s['id']
    for sensor,temp in [('front-top',3),('middle-top',6),('rear-top',3)]:
        r=client.post(f'/api/shipments/{sid}/readings',json={'temperature_c':temp,'observed_at':'2026-01-01T00:00:00Z','device_id':sensor,'source':'historical_dataset','external_id':sensor+'-same-time'})
        assert r.status_code==200
    assert len(client.get('/api/incidents').json())==1

def test_strawberry_dataset_timestamp_parser_handles_source_format():
    from scripts.download_strawberry_truck_dataset import parse_source_time
    assert parse_source_time('2019/3/12 12:30').isoformat()=='2019-03-12T12:30:00'

def test_notification_outbox_truthfully_blocks_when_no_endpoint(client,monkeypatch):
    from app import main
    monkeypatch.delenv('NOTIFICATION_WEBHOOK_URL',raising=False)
    s=shipment(client,breach_seconds=0); reading(client,s['id'],8,0); main.process_agent_jobs(); main.process_notification_outbox()
    notices=client.get('/api/agent/notifications').json()
    assert len(notices)==1
    assert notices[0]['status']=='blocked_configuration'
    assert 'not configured' in notices[0]['last_error']

def test_notification_outbox_delivers_to_real_local_http_receiver(client,monkeypatch):
    from app import main
    from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
    import threading
    received=[]
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            length=int(self.headers.get('Content-Length','0')); received.append(json.loads(self.rfile.read(length))); self.send_response(204); self.end_headers()
        def log_message(self,*args): pass
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler); thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start()
    monkeypatch.setenv('NOTIFICATION_WEBHOOK_URL',f'http://127.0.0.1:{server.server_port}/events')
    try:
        s=shipment(client,breach_seconds=0); reading(client,s['id'],8,0); main.process_agent_jobs(); main.process_notification_outbox()
        notices=client.get('/api/agent/notifications').json()
        assert received and received[0]['event']=='coldchain.incident.detected'
        assert notices[0]['status']=='delivered'
    finally:
        server.shutdown(); thread.join(timeout=2); server.server_close()

def test_additive_migration_upgrades_legacy_shipments_table(tmp_path,monkeypatch):
    from app import main
    from sqlalchemy import text,inspect
    legacy=main.make_engine('sqlite:///'+str(tmp_path/'legacy.db'))
    with legacy.begin() as conn:
        conn.execute(text('CREATE TABLE shipments (id INTEGER PRIMARY KEY, org_id VARCHAR, code VARCHAR, product VARCHAR, driver_name VARCHAR, vehicle VARCHAR, min_c FLOAT, max_c FLOAT, breach_seconds INTEGER, sensor_id VARCHAR, status VARCHAR, created_at DATETIME)'))
    monkeypatch.setattr(main,'engine',legacy)
    main.migrate_schema()
    columns={x['name'] for x in inspect(legacy).get_columns('shipments')}
    indexes={x['name'] for x in inspect(legacy).get_indexes('shipments')}
    assert 'provider_shipment_id' in columns
    assert 'ix_shipments_provider_shipment_id' in indexes

def test_password_hash_uses_random_salt_and_verifies():
    from app import main
    a=main.hashpw('correct-horse-battery-staple'); b=main.hashpw('correct-horse-battery-staple')
    assert a!=b
    assert main.verify_password(a,'correct-horse-battery-staple')
    assert not main.verify_password(a,'wrong-password')

def test_legacy_password_hash_is_accepted_for_upgrade():
    from app import main
    legacy=__import__('hashlib').pbkdf2_hmac('sha256',b'legacy-password',b'coldchain-v1',180000).hex()
    assert main.verify_password(legacy,'legacy-password')
    assert not main.verify_password(legacy,'incorrect')

def test_non_finite_reading_rejected():
    from app.main import ReadingIn
    import pytest
    with pytest.raises(Exception):
        ReadingIn(temperature_c=float('nan'),observed_at='2026-01-01T00:00:00Z')

def test_background_agent_worker_processes_job_without_manual_trigger(client,monkeypatch):
    import time
    monkeypatch.setenv('AGENT_POLL_SECONDS','0.1')
    s=shipment(client,breach_seconds=0); reading(client,s['id'],9,0)
    deadline=time.time()+3
    completed=False
    while time.time()<deadline:
        jobs=client.get('/api/agent/jobs').json()
        if jobs and any(j['status']=='completed' for j in jobs): completed=True; break
        time.sleep(0.05)
    assert completed
    assert client.get('/api/agent/recommendations').json()

def test_notification_failure_is_recorded_for_retry(client,monkeypatch):
    from app import main
    from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
    import threading
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self): self.send_response(503); self.end_headers()
        def log_message(self,*args): pass
    server=ThreadingHTTPServer(('127.0.0.1',0),Handler); thread=threading.Thread(target=server.serve_forever,daemon=True); thread.start()
    monkeypatch.setenv('NOTIFICATION_WEBHOOK_URL',f'http://127.0.0.1:{server.server_port}/events')
    try:
        s=shipment(client,breach_seconds=0); reading(client,s['id'],8,0); main.process_agent_jobs(); main.process_notification_outbox()
        notice=client.get('/api/agent/notifications').json()[0]
        assert notice['status']=='retry' and notice['attempts']>=1
        assert notice['last_error']
    finally:
        server.shutdown(); thread.join(timeout=2); server.server_close()

def test_published_strawberry_transport_dataset_preview_excerpt_imports_and_triggers_incident(client):
    from pathlib import Path
    s=shipment(client,product='Fresh strawberries',min_c=0,max_c=4,breach_seconds=1800)
    path=Path(__file__).resolve().parents[1]/'data'/'strawberry_public_preview_excerpt.csv'
    with path.open('rb') as handle:
        response=client.post(f"/api/import/csv?shipment_id={s['id']}",files={'file':('strawberry_public_preview_excerpt.csv',handle,'text/csv')})
    assert response.status_code==200,response.text
    assert response.json()['created']==42
    incidents=client.get('/api/incidents').json()
    assert len(incidents)==1
    assert abs(incidents[0]['min_observed_c']-22.799999)<0.001
    assert abs(incidents[0]['max_observed_c']-24.299999)<0.001

def test_historical_downloader_requires_verified_timezone_per_shipment(tmp_path):
    from scripts.download_strawberry_truck_dataset import load_timezone_map
    import json,pytest
    path=tmp_path/'zones.json'; path.write_text(json.dumps({'S1':'America/New_York'}))
    assert load_timezone_map(path,['S1'])['S1'].key=='America/New_York'
    with pytest.raises(SystemExit): load_timezone_map(path,['S1','S2'])

def test_legacy_account_password_hash_upgrades_on_successful_login(client):
    from app import main
    legacy=__import__('hashlib').pbkdf2_hmac('sha256',b'old-password',b'coldchain-v1',180000).hex()
    with main.SessionLocal() as db:
        user=db.scalar(main.select(main.User).where(main.User.email=='test@example.com'))
        user.password_hash=legacy; db.commit()
    response=client.post('/api/auth/login',json={'email':'test@example.com','password':'old-password'})
    assert response.status_code==200
    with main.SessionLocal() as db:
        user=db.scalar(main.select(main.User).where(main.User.email=='test@example.com'))
        assert user.password_hash.startswith('pbkdf2_sha256$')
