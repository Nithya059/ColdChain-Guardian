from __future__ import annotations
import os, csv, io, json, hmac, hashlib, secrets, time, asyncio, urllib.request, urllib.error, math, threading
from datetime import datetime, timezone, timedelta
from contextlib import asynccontextmanager
from typing import Optional
from fastapi import FastAPI, Depends, HTTPException, UploadFile, File, Header, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ConfigDict
from sqlalchemy import create_engine, String, Float, DateTime, ForeignKey, Text, Boolean, Integer, select, UniqueConstraint
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker, Session

DATABASE_URL=os.getenv('DATABASE_URL','sqlite:///./coldchain.db')
SECRET_KEY=os.getenv('SECRET_KEY','dev-only-change-this-secret-before-deployment')
ADMIN_EMAIL=os.getenv('ADMIN_EMAIL','admin@coldchain.local')
ADMIN_PASSWORD=os.getenv('ADMIN_PASSWORD','ChangeMe123!')
WEBHOOK_SECRET=os.getenv('WEBHOOK_SECRET','dev-webhook-secret-change-me')
GOOGLE_MAPS_API_KEY=os.getenv('GOOGLE_MAPS_API_KEY','').strip()
ENVIRONMENT=os.getenv('ENVIRONMENT','development').lower()
_LOGIN_FAILURES={}
_LOGIN_LOCK=threading.Lock()
LOGIN_MAX_ATTEMPTS=int(os.getenv('LOGIN_MAX_ATTEMPTS','8'))
LOGIN_WINDOW_SECONDS=int(os.getenv('LOGIN_WINDOW_SECONDS','300'))

class Base(DeclarativeBase): pass
class User(Base):
    __tablename__='users'
    id:Mapped[int]=mapped_column(primary_key=True); email:Mapped[str]=mapped_column(String,unique=True); password_hash:Mapped[str]=mapped_column(String); role:Mapped[str]=mapped_column(String,default='admin'); org_id:Mapped[str]=mapped_column(String,index=True)
class Shipment(Base):
    __tablename__='shipments'
    id:Mapped[int]=mapped_column(primary_key=True); org_id:Mapped[str]=mapped_column(String,index=True); code:Mapped[str]=mapped_column(String,index=True); product:Mapped[str]=mapped_column(String); driver_name:Mapped[str]=mapped_column(String,default='Unassigned'); vehicle:Mapped[str]=mapped_column(String,default='Unassigned'); min_c:Mapped[float]=mapped_column(Float); max_c:Mapped[float]=mapped_column(Float); breach_seconds:Mapped[int]=mapped_column(Integer,default=0); sensor_id:Mapped[str]=mapped_column(String,default=''); provider_shipment_id:Mapped[Optional[str]]=mapped_column(String,nullable=True,index=True,default=None); status:Mapped[str]=mapped_column(String,default='active'); created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc)); __table_args__=(UniqueConstraint('org_id','code'),)
class Reading(Base):
    __tablename__='readings'
    id:Mapped[int]=mapped_column(primary_key=True); org_id:Mapped[str]=mapped_column(String,index=True); shipment_id:Mapped[int]=mapped_column(ForeignKey('shipments.id')); device_id:Mapped[str]=mapped_column(String); temperature_c:Mapped[float]=mapped_column(Float); observed_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),index=True); received_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc)); source:Mapped[str]=mapped_column(String); external_id:Mapped[Optional[str]]=mapped_column(String,nullable=True,default=None); raw:Mapped[str]=mapped_column(Text,default='')
    __table_args__=(UniqueConstraint('org_id','source','external_id'),)
class Incident(Base):
    __tablename__='incidents'
    id:Mapped[int]=mapped_column(primary_key=True); org_id:Mapped[str]=mapped_column(String,index=True); shipment_id:Mapped[int]=mapped_column(ForeignKey('shipments.id')); status:Mapped[str]=mapped_column(String,default='open'); severity:Mapped[str]=mapped_column(String,default='high'); started_at:Mapped[datetime]=mapped_column(DateTime(timezone=True)); ended_at:Mapped[Optional[datetime]]=mapped_column(DateTime(timezone=True),nullable=True); min_observed_c:Mapped[float]=mapped_column(Float); max_observed_c:Mapped[float]=mapped_column(Float); summary:Mapped[str]=mapped_column(Text,default='Temperature excursion detected')
class VoiceReport(Base):
    __tablename__='voice_reports'
    id:Mapped[int]=mapped_column(primary_key=True); org_id:Mapped[str]=mapped_column(String,index=True); incident_id:Mapped[int]=mapped_column(ForeignKey('incidents.id')); transcript:Mapped[str]=mapped_column(Text); cause:Mapped[str]=mapped_column(String,default=''); duration_minutes:Mapped[Optional[int]]=mapped_column(Integer,nullable=True); corrective_action:Mapped[str]=mapped_column(String,default=''); confirmed:Mapped[bool]=mapped_column(Boolean,default=False); created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))
class RecoveryAction(Base):
    __tablename__='recovery_actions'
    id:Mapped[int]=mapped_column(primary_key=True); org_id:Mapped[str]=mapped_column(String,index=True); incident_id:Mapped[int]=mapped_column(ForeignKey('incidents.id')); action:Mapped[str]=mapped_column(Text); assigned_to:Mapped[str]=mapped_column(String); status:Mapped[str]=mapped_column(String,default='assigned'); completion_evidence:Mapped[str]=mapped_column(Text,default=''); created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc)); updated_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))
class Audit(Base):
    __tablename__='audit_events'
    id:Mapped[int]=mapped_column(primary_key=True); org_id:Mapped[str]=mapped_column(String,index=True); entity_type:Mapped[str]=mapped_column(String); entity_id:Mapped[int]=mapped_column(Integer); event:Mapped[str]=mapped_column(String); actor:Mapped[str]=mapped_column(String); details:Mapped[str]=mapped_column(Text,default=''); created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))

class AgentJob(Base):
    __tablename__='agent_jobs'
    id:Mapped[int]=mapped_column(primary_key=True); org_id:Mapped[str]=mapped_column(String,index=True); incident_id:Mapped[int]=mapped_column(ForeignKey('incidents.id'),index=True); kind:Mapped[str]=mapped_column(String); status:Mapped[str]=mapped_column(String,default='queued',index=True); attempts:Mapped[int]=mapped_column(Integer,default=0); available_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc)); last_error:Mapped[str]=mapped_column(Text,default=''); result:Mapped[str]=mapped_column(Text,default=''); created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc)); updated_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc)); __table_args__=(UniqueConstraint('org_id','incident_id','kind'),)
class AgentRecommendation(Base):
    __tablename__='agent_recommendations'
    id:Mapped[int]=mapped_column(primary_key=True); org_id:Mapped[str]=mapped_column(String,index=True); incident_id:Mapped[int]=mapped_column(ForeignKey('incidents.id'),index=True); title:Mapped[str]=mapped_column(String); rationale:Mapped[str]=mapped_column(Text); evidence_json:Mapped[str]=mapped_column(Text); approval_status:Mapped[str]=mapped_column(String,default='pending'); created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))
class NotificationOutbox(Base):
    __tablename__='notification_outbox'
    id:Mapped[int]=mapped_column(primary_key=True); org_id:Mapped[str]=mapped_column(String,index=True); incident_id:Mapped[int]=mapped_column(ForeignKey('incidents.id'),index=True); channel:Mapped[str]=mapped_column(String,default='webhook'); payload_json:Mapped[str]=mapped_column(Text); status:Mapped[str]=mapped_column(String,default='pending',index=True); attempts:Mapped[int]=mapped_column(Integer,default=0); next_attempt_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc)); last_error:Mapped[str]=mapped_column(Text,default=''); delivered_at:Mapped[Optional[datetime]]=mapped_column(DateTime(timezone=True),nullable=True); created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc)); __table_args__=(UniqueConstraint('org_id','incident_id','channel'),)

class GPSReading(Base):
    __tablename__='gps_readings'
    id:Mapped[int]=mapped_column(primary_key=True); org_id:Mapped[str]=mapped_column(String,index=True); vehicle_id:Mapped[str]=mapped_column(String,index=True); device_id:Mapped[str]=mapped_column(String); latitude:Mapped[float]=mapped_column(Float); longitude:Mapped[float]=mapped_column(Float); observed_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),index=True); received_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc)); provider:Mapped[str]=mapped_column(String); external_id:Mapped[str]=mapped_column(String); accuracy_m:Mapped[Optional[float]]=mapped_column(Float,nullable=True); speed_kph:Mapped[Optional[float]]=mapped_column(Float,nullable=True); __table_args__=(UniqueConstraint('org_id','provider','external_id'),)

class Facility(Base):
    __tablename__='facilities'
    id:Mapped[int]=mapped_column(primary_key=True); org_id:Mapped[str]=mapped_column(String,index=True); name:Mapped[str]=mapped_column(String); address:Mapped[str]=mapped_column(Text); latitude:Mapped[float]=mapped_column(Float); longitude:Mapped[float]=mapped_column(Float); facility_type:Mapped[str]=mapped_column(String,default='cold_storage'); supported_products_json:Mapped[str]=mapped_column(Text,default='[]'); min_storage_c:Mapped[Optional[float]]=mapped_column(Float,nullable=True); max_storage_c:Mapped[Optional[float]]=mapped_column(Float,nullable=True); capacity_units:Mapped[Optional[float]]=mapped_column(Float,nullable=True); availability_status:Mapped[str]=mapped_column(String,default='unknown'); contact:Mapped[str]=mapped_column(String,default=''); data_source:Mapped[str]=mapped_column(String); last_verified_at:Mapped[Optional[datetime]]=mapped_column(DateTime(timezone=True),nullable=True); created_at:Mapped[datetime]=mapped_column(DateTime(timezone=True),default=lambda:datetime.now(timezone.utc))


def make_engine(url):
    kw={'check_same_thread':False} if url.startswith('sqlite') else {}
    return create_engine(url,connect_args=kw,pool_pre_ping=True)
engine=make_engine(DATABASE_URL); SessionLocal=sessionmaker(bind=engine,expire_on_commit=False)
def get_db():
    db=SessionLocal()
    try: yield db
    finally: db.close()
def now(): return datetime.now(timezone.utc)
def normdt(v):
    if isinstance(v,datetime): d=v
    else: d=datetime.fromisoformat(str(v).replace('Z','+00:00'))
    if d.tzinfo is None: d=d.replace(tzinfo=timezone.utc)
    return d.astimezone(timezone.utc)

def action_json(a):
    return {
        'id': a.id,
        'action': a.action,
        'assigned_to': a.assigned_to,
        'status': a.status,
        'completion_evidence': a.completion_evidence,
        'created_at': a.created_at.isoformat() if a.created_at else None,
        'updated_at': a.updated_at.isoformat() if a.updated_at else None
    }


def validate_live_timestamp(value,max_age_seconds=86400):
    observed=normdt(value)
    if observed>now()+timedelta(minutes=5): raise HTTPException(422,'Provider event timestamp is too far in the future')
    if (now()-observed).total_seconds()>max_age_seconds: raise HTTPException(422,'Provider event is stale and was rejected')
    return observed
def hashpw(p):
    # Per-user cryptographically random salt; stored format is self-describing.
    import base64
    salt=secrets.token_bytes(16); iterations=260000
    digest=hashlib.pbkdf2_hmac('sha256',p.encode(),salt,iterations)
    return f"pbkdf2_sha256${iterations}${base64.b64encode(salt).decode()}${digest.hex()}"
def verify_password(stored,p):
    if stored.startswith('pbkdf2_sha256$'):
        import base64
        try:
            _,iterations,salt,digest=stored.split('$',3)
            actual=hashlib.pbkdf2_hmac('sha256',p.encode(),base64.b64decode(salt),int(iterations)).hex()
            return hmac.compare_digest(actual,digest)
        except Exception: return False
    # One-time compatibility for accounts created by the previous release.
    legacy=hashlib.pbkdf2_hmac('sha256',p.encode(),b'coldchain-v1',180000).hex()
    return hmac.compare_digest(stored,legacy)

def token_for(email,org,role):
    payload=json.dumps({'email':email,'org':org,'role':role,'exp':int(time.time())+43200},separators=(',',':')).encode(); import base64
    b=base64.urlsafe_b64encode(payload).decode().rstrip('='); sig=hmac.new(SECRET_KEY.encode(),b.encode(),hashlib.sha256).hexdigest(); return b+'.'+sig
def current_user(authorization: str|None=Header(default=None),db:Session=Depends(get_db)):
    if not authorization or not authorization.startswith('Bearer '): raise HTTPException(401,'Authentication required')
    import base64
    try:
        b,s=authorization[7:].split('.'); expected=hmac.new(SECRET_KEY.encode(),b.encode(),hashlib.sha256).hexdigest()
        if not hmac.compare_digest(s,expected): raise ValueError()
        payload=json.loads(base64.urlsafe_b64decode(b+'='*(-len(b)%4)))
        if payload['exp']<time.time(): raise ValueError()
        user=db.scalar(select(User).where(User.email==payload['email'],User.org_id==payload['org']))
        if not user: raise ValueError()
        return user
    except Exception: raise HTTPException(401,'Invalid or expired token')
def audit(db,org,typ,eid,event,actor,details=''):
    db.add(Audit(org_id=org,entity_type=typ,entity_id=eid,event=event,actor=actor,details=details))

ROLE_ALIASES={
    'admin':'organization_admin', 'super_admin':'super_admin',
    'organization_admin':'organization_admin', 'fleet_owner':'fleet_owner',
    'supervisor':'supervisor', 'driver':'driver',
    'quality_control':'quality_control', 'auditor':'auditor',
}
def require_roles(user, *allowed):
    role=ROLE_ALIASES.get((user.role or '').lower(), (user.role or '').lower())
    permitted={ROLE_ALIASES.get(x,x) for x in allowed}
    if role not in permitted and role!='super_admin':
        raise HTTPException(403,'Your role is not permitted to perform this operation')
    return user

def login_rate_check(key):
    stamp=time.time()
    with _LOGIN_LOCK:
        history=[x for x in _LOGIN_FAILURES.get(key,[]) if stamp-x<LOGIN_WINDOW_SECONDS]
        _LOGIN_FAILURES[key]=history
        if len(history)>=LOGIN_MAX_ATTEMPTS:
            raise HTTPException(429,'Too many login attempts. Try again later.')

def login_failure(key):
    with _LOGIN_LOCK: _LOGIN_FAILURES.setdefault(key,[]).append(time.time())

def login_success(key):
    with _LOGIN_LOCK: _LOGIN_FAILURES.pop(key,None)

def haversine_km(lat1,lon1,lat2,lon2):
    radius=6371.0088
    p1,p2=math.radians(lat1),math.radians(lat2)
    dp=math.radians(lat2-lat1); dl=math.radians(lon2-lon1)
    a=math.sin(dp/2)**2+math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
    return 2*radius*math.asin(min(1,math.sqrt(a)))

def evaluate_shipment_timeline(db,org,shipment,source='batch_import',reading_id=None,observed=None):
    # Evaluate the complete ordered timeline once. This is also used by batch
    # import so a large historical replay is O(n log n), not repeated O(n^2) scans.
    readings=list(db.scalars(select(Reading).where(Reading.shipment_id==shipment.id,Reading.org_id==org).order_by(Reading.observed_at.asc(),Reading.id.asc())))
    grouped={}
    for item in readings:
        key=normdt(item.observed_at)
        grouped.setdefault(key,[]).append(item)
    timeline=sorted(grouped.items(),key=lambda x:x[0])
    active=db.scalar(select(Incident).where(Incident.shipment_id==shipment.id,Incident.org_id==org,Incident.status=='open').order_by(Incident.id.desc()))
    segment=[]
    for timestamp,items in timeline:
        if any(x.temperature_c<shipment.min_c or x.temperature_c>shipment.max_c for x in items): segment.append((timestamp,items))
        else: segment=[]
    if segment:
        first_ts,last_ts=segment[0][0],segment[-1][0]
        breach_duration=(last_ts-first_ts).total_seconds()
        segment_values=[x.temperature_c for _,items in segment for x in items]
        if active:
            active.min_observed_c=min(active.min_observed_c,min(segment_values)); active.max_observed_c=max(active.max_observed_c,max(segment_values))
        elif breach_duration>=shipment.breach_seconds:
            inc=Incident(org_id=org,shipment_id=shipment.id,started_at=first_ts,min_observed_c=min(segment_values),max_observed_c=max(segment_values),summary='Temperature outside configured shipment range')
            db.add(inc); db.flush(); audit(db,org,'incident',inc.id,'incident.created','system',f'reading_id={reading_id};source={source}'); db.add(AgentJob(org_id=org,incident_id=inc.id,kind='investigate_incident'))
    elif active:
        latest_ts=timeline[-1][0] if timeline else (normdt(observed) if observed else now())
        active.status='monitoring_recovered'; active.ended_at=latest_ts; audit(db,org,'incident',active.id,'temperature_returned_to_range','system','Human quality assessment still required')

def record_reading(db,org,shipment,device,temp,observed,source,external_id='',raw='',evaluate=True):
    observed=normdt(observed)
    if not math.isfinite(float(temp)) or not -100 <= float(temp) <= 100:
        raise HTTPException(422,'Temperature must be a finite Celsius value between -100 and 100')
    if not device or len(device)>200:
        raise HTTPException(422,'Invalid sensor/device identifier')
    if external_id:
        old=db.scalar(select(Reading).where(Reading.org_id==org,Reading.source==source,Reading.external_id==external_id))
        if old: return old,False
    r=Reading(org_id=org,shipment_id=shipment.id,device_id=device,temperature_c=float(temp),observed_at=observed,source=source,external_id=external_id,raw=raw)
    db.add(r); db.flush()
    if evaluate: evaluate_shipment_timeline(db,org,shipment,source,r.id,observed)
    return r,True

class LoginIn(BaseModel): email:str; password:str
class ShipmentIn(BaseModel): code:str; product:str; driver_name:str='Unassigned'; vehicle:str='Unassigned'; min_c:float=Field(allow_inf_nan=False); max_c:float=Field(allow_inf_nan=False); breach_seconds:int=0; sensor_id:str=''; provider_shipment_id:Optional[str]=None
class ReadingIn(BaseModel): temperature_c:float=Field(allow_inf_nan=False); observed_at:datetime; device_id:str='manual'; source:str='manual'; external_id:Optional[str]=None
class VoiceIn(BaseModel): transcript:str=Field(min_length=1,max_length=5000)
class ConfirmIn(BaseModel): confirmed:bool; cause:str=''; duration_minutes:Optional[int]=None; corrective_action:str=''
class ActionIn(BaseModel): action:str=Field(min_length=3,max_length=2000); assigned_to:str; status:str='assigned'; completion_evidence:str=''

def process_agent_jobs(limit:int=20):
    """Durable, deterministic agent worker. Consequential actions remain approval-gated."""
    processed=0
    with SessionLocal() as db:
        jobs=list(db.scalars(select(AgentJob).where(AgentJob.status=='queued',AgentJob.available_at<=now()).order_by(AgentJob.created_at.asc()).limit(limit).with_for_update(skip_locked=True)))
        for job in jobs:
            job.status='running'; job.attempts+=1; job.updated_at=now(); db.flush()
            try:
                incident=db.scalar(select(Incident).where(Incident.id==job.incident_id,Incident.org_id==job.org_id))
                if not incident:
                    job.status='dead_letter'; job.last_error='Incident no longer exists'; continue
                shipment=db.scalar(select(Shipment).where(Shipment.id==incident.shipment_id,Shipment.org_id==job.org_id))
                readings=list(db.scalars(select(Reading).where(Reading.shipment_id==shipment.id,Reading.org_id==job.org_id).order_by(Reading.observed_at.desc()).limit(20)))
                latest=readings[0] if readings else None
                evidence={'incident_id':incident.id,'shipment_code':shipment.code,'product':shipment.product,'configured_min_c':shipment.min_c,'configured_max_c':shipment.max_c,'incident_min_c':incident.min_observed_c,'incident_max_c':incident.max_observed_c,'latest_temperature_c':latest.temperature_c if latest else None,'latest_observed_at':latest.observed_at.isoformat() if latest else None,'reading_ids':[x.id for x in readings]}
                if not db.scalar(select(AgentRecommendation).where(AgentRecommendation.org_id==job.org_id,AgentRecommendation.incident_id==incident.id)):
                    if latest and latest.temperature_c>shipment.max_c:
                        title='Verify refrigeration and cargo condition'
                        rationale='Sensor evidence shows temperature above the configured shipment maximum. Ask the driver/control room to verify the refrigeration unit, door closure and airflow when safe; request a qualified quality assessment. This is not a food-safety clearance.'
                    elif latest and latest.temperature_c<shipment.min_c:
                        title='Verify possible over-cooling and cargo condition'
                        rationale='Sensor evidence shows temperature below the configured shipment minimum. Verify the set-point and cargo condition with the control room; request a qualified quality assessment.'
                    else:
                        title='Investigate temperature excursion and verify current conditions'
                        rationale='Review the incident readings, sensor health and shipment conditions. Do not infer product safety from temperature recovery alone.'
                    rec=AgentRecommendation(org_id=job.org_id,incident_id=incident.id,title=title,rationale=rationale,evidence_json=json.dumps(evidence))
                    db.add(rec); db.flush(); audit(db,job.org_id,'incident',incident.id,'agent.recommendation_created','autonomous_agent',f'recommendation_id={rec.id};approval=pending')
                if not db.scalar(select(NotificationOutbox).where(NotificationOutbox.org_id==job.org_id,NotificationOutbox.incident_id==incident.id,NotificationOutbox.channel=='webhook')):
                    rec=db.scalar(select(AgentRecommendation).where(AgentRecommendation.org_id==job.org_id,AgentRecommendation.incident_id==incident.id))
                    notice={'event':'coldchain.incident.detected','organization_id':job.org_id,'incident_id':incident.id,'shipment_code':shipment.code,'product':shipment.product,'severity':incident.severity,'min_observed_c':incident.min_observed_c,'max_observed_c':incident.max_observed_c,'recommendation':rec.title if rec else None,'requires_human_approval':True,'food_safety_clearance':False}
                    db.add(NotificationOutbox(org_id=job.org_id,incident_id=incident.id,payload_json=json.dumps(notice)))
                job.result=json.dumps({'incident_id':incident.id,'evidence':evidence,'human_approval_required':True})
                job.status='completed'; job.last_error=''; job.updated_at=now(); processed+=1
            except Exception as exc:
                job.last_error=str(exc)[:1000]; job.status='queued' if job.attempts<5 else 'dead_letter'; job.available_at=now()+timedelta(seconds=min(300,2**job.attempts)); job.updated_at=now()
        db.commit()
    return processed

def process_notification_outbox(limit:int=20):
    """Deliver incident notifications to a configured HTTPS webhook with retry state."""
    endpoint=os.getenv('NOTIFICATION_WEBHOOK_URL','').strip()
    token=os.getenv('NOTIFICATION_WEBHOOK_TOKEN','').strip()
    processed=0
    with SessionLocal() as db:
        pending=list(db.scalars(select(NotificationOutbox).where(NotificationOutbox.status.in_(['pending','retry','blocked_configuration']),NotificationOutbox.next_attempt_at<=now()).order_by(NotificationOutbox.created_at.asc()).limit(limit).with_for_update(skip_locked=True)))
        for item in pending:
            if not endpoint:
                item.status='blocked_configuration'; item.last_error='NOTIFICATION_WEBHOOK_URL is not configured'; continue
            if not (endpoint.startswith('https://') or endpoint.startswith('http://127.0.0.1') or endpoint.startswith('http://localhost')):
                item.status='blocked_configuration'; item.last_error='Notification endpoint must use HTTPS (HTTP allowed only for localhost tests)'; continue
            item.attempts+=1
            try:
                headers={'Content-Type':'application/json','User-Agent':'ColdChainGuardian/1.0'}
                if token: headers['Authorization']='Bearer '+token
                req=urllib.request.Request(endpoint,data=item.payload_json.encode(),headers=headers,method='POST')
                with urllib.request.urlopen(req,timeout=8) as response:
                    if not 200<=response.status<300: raise RuntimeError(f'Notification endpoint returned HTTP {response.status}')
                item.status='delivered'; item.delivered_at=now(); item.last_error=''; processed+=1
                audit(db,item.org_id,'incident',item.incident_id,'notification.delivered','autonomous_agent',f'outbox_id={item.id};channel={item.channel}')
            except Exception as exc:
                item.last_error=str(exc)[:1000]
                item.status='retry' if item.attempts<5 else 'dead_letter'
                item.next_attempt_at=now()+timedelta(seconds=min(300,2**item.attempts))
            db.flush()
        db.commit()
    return processed

async def agent_worker():
    while True:
        try:
            await asyncio.to_thread(process_agent_jobs)
            await asyncio.to_thread(process_notification_outbox)
        except Exception: pass
        await asyncio.sleep(float(os.getenv('AGENT_POLL_SECONDS','3')))

def migrate_schema():
    # create_all creates new tables but does not add columns to existing databases.
    # Add this column before create_all tries to create its index on a legacy table.
    from sqlalchemy import inspect, text as sql_text
    inspector=inspect(engine)
    if inspector.has_table('shipments'):
        columns={x['name'] for x in inspector.get_columns('shipments')}
        if 'provider_shipment_id' not in columns:
            with engine.begin() as conn: conn.execute(sql_text('ALTER TABLE shipments ADD COLUMN provider_shipment_id VARCHAR'))
    Base.metadata.create_all(engine)
    indexes={x['name'] for x in inspect(engine).get_indexes('shipments')}
    if 'ix_shipments_provider_shipment_id' not in indexes:
        with engine.begin() as conn: conn.execute(sql_text('CREATE INDEX ix_shipments_provider_shipment_id ON shipments (provider_shipment_id)'))

@asynccontextmanager
async def lifespan(application):
    if ENVIRONMENT=='production':
        if len(SECRET_KEY)<32 or SECRET_KEY.startswith('dev-only') or WEBHOOK_SECRET.startswith('dev-') or ADMIN_PASSWORD=='ChangeMe123!':
            raise RuntimeError('Production startup blocked: configure strong SECRET_KEY, WEBHOOK_SECRET and ADMIN_PASSWORD')
    migrate_schema()
    with SessionLocal() as db:
        if not db.scalar(select(User).where(User.email==ADMIN_EMAIL)):
            db.add(User(email=ADMIN_EMAIL,password_hash=hashpw(ADMIN_PASSWORD),role='admin',org_id='demo-org')); db.commit()
    worker=asyncio.create_task(agent_worker())
    application.state.agent_worker=worker
    try: yield
    finally:
        worker.cancel()
        try: await worker
        except asyncio.CancelledError: pass

app=FastAPI(title='ColdChain Guardian',version='1.0.0',description='Evidence-linked cold-chain incident and recovery coordination',lifespan=lifespan)

@app.middleware('http')
async def security_headers_and_limits(request:Request,call_next):
    if request.method in {'POST','PUT','PATCH'}:
        length=request.headers.get('content-length')
        if length and length.isdigit() and int(length)>12_000_000:
            return JSONResponse(status_code=413,content={'detail':'Request body exceeds 12 MB limit'})
    response=await call_next(request)
    response.headers.setdefault('X-Content-Type-Options','nosniff')
    response.headers.setdefault('X-Frame-Options','DENY')
    response.headers.setdefault('Referrer-Policy','strict-origin-when-cross-origin')
    response.headers.setdefault('Permissions-Policy','microphone=(self), geolocation=(self), camera=()')
    if ENVIRONMENT=='production': response.headers.setdefault('Strict-Transport-Security','max-age=31536000; includeSubDomains')
    return response


@app.get('/ready')
def readiness(db:Session=Depends(get_db)):
    try:
        db.execute(select(1))
        return {'status':'ready','database':'connected','environment':ENVIRONMENT}
    except Exception:
        raise HTTPException(503,'Database is not ready')

@app.get('/health')
def health(db:Session=Depends(get_db)):
    try: db.execute(select(1)); return {'status':'ok','database':'connected','time_utc':now().isoformat()}
    except Exception: raise HTTPException(503,'Database unavailable')
@app.post('/api/auth/login')
def login(data:LoginIn,request:Request,db:Session=Depends(get_db)):
    client_ip=request.client.host if request.client else 'unknown'
    key=f'{client_ip}:{data.email.strip().lower()}'
    login_rate_check(key)
    u=db.scalar(select(User).where(User.email==data.email))
    if not u or not verify_password(u.password_hash,data.password):
        login_failure(key)
        raise HTTPException(401,'Incorrect email or password')
    login_success(key)
    if not u.password_hash.startswith('pbkdf2_sha256$'):
        u.password_hash=hashpw(data.password); db.commit()
    return {'access_token':token_for(u.email,u.org_id,u.role),'token_type':'bearer','role':u.role,'organization':u.org_id}
@app.get('/api/me')
def me(u:User=Depends(current_user)): return {'email':u.email,'role':u.role,'organization':u.org_id}
@app.post('/api/shipments')
def create_shipment(data:ShipmentIn,db:Session=Depends(get_db),u:User=Depends(current_user)):
    require_roles(u,'super_admin','organization_admin','fleet_owner','supervisor')
    if data.min_c>=data.max_c or data.breach_seconds<0: raise HTTPException(422,'Invalid temperature range or breach duration')
    s=Shipment(org_id=u.org_id,**data.model_dump()); db.add(s); db.flush(); audit(db,u.org_id,'shipment',s.id,'shipment.created',u.email); db.commit(); return shipment_json(s)
@app.get('/api/shipments')
def shipments(db:Session=Depends(get_db),u:User=Depends(current_user)):
    return [shipment_json(x) for x in db.scalars(select(Shipment).where(Shipment.org_id==u.org_id).order_by(Shipment.id.desc()))]
def shipment_json(s): return {'id':s.id,'code':s.code,'product':s.product,'driver_name':s.driver_name,'vehicle':s.vehicle,'min_c':s.min_c,'max_c':s.max_c,'breach_seconds':s.breach_seconds,'sensor_id':s.sensor_id,'provider_shipment_id':s.provider_shipment_id,'status':s.status}
def get_shipment(db,u,sid):
    s=db.scalar(select(Shipment).where(Shipment.id==sid,Shipment.org_id==u.org_id))
    if not s: raise HTTPException(404,'Shipment not found')
    return s
@app.post('/api/shipments/{sid}/readings')
def add_reading(sid:int,data:ReadingIn,db:Session=Depends(get_db),u:User=Depends(current_user)):
    require_roles(u,'super_admin','organization_admin','fleet_owner','supervisor','quality_control')
    s=get_shipment(db,u,sid); r,created=record_reading(db,u.org_id,s,data.device_id,data.temperature_c,data.observed_at,'operator_manual',data.external_id); db.commit(); return {'created':created,'reading_id':r.id,'incident_status':'evaluated'}
@app.get('/api/shipments/{sid}/readings')
def list_readings(sid:int,db:Session=Depends(get_db),u:User=Depends(current_user)):
    get_shipment(db,u,sid); return [{'id':r.id,'temperature_c':r.temperature_c,'observed_at':r.observed_at.isoformat(),'received_at':r.received_at.isoformat(),'device_id':r.device_id,'source':r.source} for r in db.scalars(select(Reading).where(Reading.shipment_id==sid,Reading.org_id==u.org_id).order_by(Reading.observed_at.desc()).limit(500))]
@app.post('/api/import/csv')
async def import_csv(file:UploadFile=File(...),shipment_id:int=0,db:Session=Depends(get_db),u:User=Depends(current_user)):
    require_roles(u,'super_admin','organization_admin','fleet_owner','quality_control')
    s=get_shipment(db,u,shipment_id); content=await file.read()
    if len(content)>10_000_000: raise HTTPException(413,'CSV exceeds 10 MB')
    try: rows=list(csv.DictReader(io.StringIO(content.decode('utf-8-sig'))))
    except Exception: raise HTTPException(400,'Could not parse UTF-8 CSV')
    required={'temperature_c','observed_at'}
    if not rows or not required.issubset(rows[0]): raise HTTPException(422,'CSV needs temperature_c and observed_at columns')
    created=skipped=0; errors=[]
    for i,row in enumerate(rows,2):
        try:
            temp=float(row['temperature_c']); dt=normdt(row['observed_at']); dev=row.get('device_id') or s.sensor_id or 'csv-import'; ext=row.get('external_id') or f'{file.filename}:{i}'
            _,ok=record_reading(db,u.org_id,s,dev,temp,dt,'csv_import',ext,json.dumps(row),evaluate=False); created+=int(ok); skipped+=int(not ok)
        except Exception as e: errors.append({'row':i,'error':str(e)})
    if created:
        evaluate_shipment_timeline(db,u.org_id,s,'csv_import',None)
    audit(db,u.org_id,'shipment',s.id,'csv.imported',u.email,f'created={created};skipped={skipped};errors={len(errors)}'); db.commit()
    return {'rows_received':len(rows),'created':created,'duplicates_skipped':skipped,'errors':errors[:50],'source_filename':file.filename,'source_type':'uploaded_historical_data'}
@app.get('/api/incidents')
def incidents(db:Session=Depends(get_db),u:User=Depends(current_user)):
    out=[]
    for x in db.scalars(select(Incident).where(Incident.org_id==u.org_id).order_by(Incident.id.desc())):
        s=get_shipment(db,u,x.shipment_id); out.append(incident_json(x,s))
    return out
def incident_json(i,s): return {'id':i.id,'shipment_id':s.id,'shipment_code':s.code,'product':s.product,'status':i.status,'severity':i.severity,'started_at':i.started_at.isoformat(),'ended_at':i.ended_at.isoformat() if i.ended_at else None,'min_observed_c':i.min_observed_c,'max_observed_c':i.max_observed_c,'summary':i.summary}
def get_incident(db,u,iid):
    i=db.scalar(select(Incident).where(Incident.id==iid,Incident.org_id==u.org_id))
    if not i: raise HTTPException(404,'Incident not found')
    return i
@app.post('/api/incidents/{iid}/resolve')
def resolve_incident(
    iid: int,
    db: Session = Depends(get_db),
    u: User = Depends(current_user)
):
    require_roles(
        u, 'super_admin', 'organization_admin',
        'supervisor', 'quality_control'
    )

    incident = get_incident(db, u, iid)

    if incident.status == 'resolved':
        return {'message': 'Incident already resolved', 'status': incident.status}

    actions = list(db.scalars(
        select(RecoveryAction).where(
            RecoveryAction.incident_id == iid,
            RecoveryAction.org_id == u.org_id
        )
    ))

    if not actions:
        raise HTTPException(400, 'Assign at least one recovery action first')

    if any(a.status != 'completed' for a in actions):
        raise HTTPException(400, 'Complete all recovery actions first')

    incident.status = 'resolved'
    incident.ended_at = datetime.now(timezone.utc)

    audit(
        db, u.org_id, 'incident', incident.id,
        'incident.resolved', u.email
    )

    db.commit()

    return {
        'message': 'Incident resolved successfully',
        'status': incident.status
    }

@app.post('/api/incidents/{iid}/voice-reports')
def voice_report(iid:int,data:VoiceIn,db:Session=Depends(get_db),u:User=Depends(current_user)):
    require_roles(u,'super_admin','organization_admin','fleet_owner','supervisor','driver','quality_control')
    i=get_incident(db,u,iid)
    t=data.transcript.strip()
    low=t.lower()
    import re

    cause=''
    action=''
    duration=None


    # Lightweight multilingual natural-text extraction
    import re

    text = re.sub(r'\s+', ' ', low).strip()

    # Detect likely incident cause
    cause_patterns = [
        (r'door|दरवाज|ಬಾಗಿಲ', 'Door closure problem reported'),
        (r'compressor|cooling unit|refrigerat|reefer|ठंडा|कूलिंग|ಶೀತಲೀಕರಣ', 'Cooling or refrigeration issue reported'),
        (r'power failure|power cut|power outage|बिजली|विद्युत|ವಿದ್ಯುತ್', 'Power interruption reported'),
        (r'temperature|तापमान|ಬಿಸಿಲು|ಉಷ್ಣತೆ', 'Temperature issue reported'),
    ]

    for pattern, description in cause_patterns:
        if re.search(pattern, text, re.IGNORECASE):
            cause = description
            break

    # Detect duration in digits
    duration_match = re.search(
        r'(\d+)\s*(?:minutes?|mins?|मिनट|ನಿಮಿಷ)',
        text,
        re.IGNORECASE
    )

    if duration_match:
        duration = int(duration_match.group(1))

    # Detect corrective actions
    action_patterns = [
        (r'closed|shut|बंद किया|बंद कर दिया|ಮುಚ್ಚಿದೆ|ಮುಚ್ಚಿದ್ದೇನೆ', 'Driver reported closing the door'),
        (r'restarted|restart|पुनः चालू|फिर से चालू|ಮರುಪ್ರಾರಂಭ', 'Driver reported restarting the cooling unit'),
        (r'repaired|fixed|ठीक किया|ದುರಸ್ತಿ', 'Driver reported repairing the issue'),
        (r'switched on|turned on|चालू किया|ಆನ್ ಮಾಡಿದೆ', 'Driver reported switching equipment on'),
    ]

    for pattern, description in action_patterns:
        if re.search(pattern, text, re.IGNORECASE):
            action = description
            break


    

    r=VoiceReport(
        org_id=u.org_id,
        incident_id=iid,
        transcript=t,
        cause=cause,
        duration_minutes=duration,
        corrective_action=action
    )

    db.add(r)
    db.flush()

    audit(
        db,u.org_id,'voice_report',r.id,
        'voice_report.created',u.email
    )

    db.commit()

    missing=[]
    if not cause:
        missing.append('suspected cause')
    if duration is None:
        missing.append('duration')
    if not action:
        missing.append('corrective action')

    return {
        'id':r.id,
        'transcript':t,
        'cause':cause,
        'duration_minutes':duration,
        'corrective_action':action,
        'confirmed':False,
        'missing_fields':missing,
        'follow_up_question':(
            'Please clarify the '+', '.join(missing)+'.'
            if missing else
            'Please verify and confirm these details.'
        )
    }


class VoiceReportConfirm(BaseModel):
    confirmed: bool
    cause: str = ''
    duration_minutes: Optional[int] = None
    corrective_action: str = ''


@app.post('/api/voice-reports/{report_id}/confirm')
def confirm_voice_report(
    report_id: int,
    data: VoiceReportConfirm,
    db: Session = Depends(get_db),
    u: User = Depends(current_user)
):
    require_roles(
        u, 'super_admin', 'organization_admin',
        'fleet_owner', 'supervisor', 'driver', 'quality_control'
    )

    report = db.scalar(
        select(VoiceReport).where(
            VoiceReport.id == report_id,
            VoiceReport.org_id == u.org_id
        )
    )

    if not report:
        raise HTTPException(404, 'Voice report not found')

    report.cause = data.cause.strip()
    report.duration_minutes = data.duration_minutes
    report.corrective_action = data.corrective_action.strip()
    report.confirmed = data.confirmed

    audit(
        db, u.org_id, 'voice_report', report.id,
        'voice_report.confirmed' if data.confirmed else 'voice_report.saved_unconfirmed',
        u.email
    )

    db.commit()

    return {
        'id': report.id,
        'confirmed': report.confirmed,
        'cause': report.cause,
        'duration_minutes': report.duration_minutes,
        'corrective_action': report.corrective_action
    }
class RecoveryActionIn(BaseModel):
    action: str
    assigned_to: str
    status: str = 'assigned'


@app.post('/api/incidents/{iid}/actions')
def create_recovery_action(
    iid: int,
    data: RecoveryActionIn,
    db: Session = Depends(get_db),
    u: User = Depends(current_user)
):
    require_roles(
        u, 'super_admin', 'organization_admin',
        'supervisor', 'quality_control'
    )

    incident = get_incident(db, u, iid)

    if incident.status == 'resolved':
        raise HTTPException(400, 'Cannot add actions to a resolved incident')

    action_text = data.action.strip()
    assigned_to = data.assigned_to.strip()

    if not action_text or not assigned_to:
        raise HTTPException(422, 'Action and assignee are required')

    action = RecoveryAction(
        org_id=u.org_id,
        incident_id=iid,
        action=action_text,
        assigned_to=assigned_to,
        status='assigned'
    )

    db.add(action)
    db.flush()

    audit(
        db, u.org_id, 'incident', iid,
        'recovery_action.assigned', u.email
    )

    db.commit()
    db.refresh(action)

    return action_json(action)

@app.get('/api/incidents/{iid}/actions')
def actions(iid:int,db:Session=Depends(get_db),u:User=Depends(current_user)):
    get_incident(db,u,iid); return [action_json(a) for a in db.scalars(select(RecoveryAction).where(RecoveryAction.incident_id==iid,RecoveryAction.org_id==u.org_id))]

@app.get('/api/incidents/{iid}/timeline')
def incident_timeline(
    iid: int,
    db: Session = Depends(get_db),
    u: User = Depends(current_user)
):
    get_incident(db, u, iid)

    events = list(db.scalars(
        select(Audit).where(
            Audit.org_id == u.org_id,
            Audit.entity_type == 'incident',
            Audit.entity_id == iid
        )
    ))

    report_ids = list(db.scalars(
        select(VoiceReport.id).where(
            VoiceReport.org_id == u.org_id,
            VoiceReport.incident_id == iid
        )
    ))

    if report_ids:
        events.extend(db.scalars(
            select(Audit).where(
                Audit.org_id == u.org_id,
                Audit.entity_type == 'voice_report',
                Audit.entity_id.in_(report_ids)
            )
        ))

    events.sort(key=lambda x: x.created_at, reverse=True)

    return [
        {
            'id': e.id,
            'event': e.event,
            'actor': e.actor,
            'created_at': e.created_at.isoformat(),
            'details': e.details
        }
        for e in events
    ]

@app.post('/api/webhooks/readings')
async def provider_webhook(request:Request,x_webhook_signature:str|None=Header(default=None),db:Session=Depends(get_db)):
    body=await request.body(); expected=hmac.new(WEBHOOK_SECRET.encode(),body,hashlib.sha256).hexdigest()
    if not x_webhook_signature or not hmac.compare_digest(x_webhook_signature,expected): raise HTTPException(401,'Invalid webhook signature')
    try: p=json.loads(body); org=p['organization_id']; code=p['shipment_code']; temp=float(p['temperature_c']); observed=p['observed_at']; device=p['device_id']; ext=str(p['event_id'])
    except Exception: raise HTTPException(422,'Expected organization_id, shipment_code, temperature_c, observed_at, device_id, event_id')
    s=db.scalar(select(Shipment).where(Shipment.org_id==org,Shipment.code==code))
    if not s: raise HTTPException(404,'Shipment not found for provider event')
    observed=validate_live_timestamp(observed)
    r,created=record_reading(db,org,s,device,temp,observed,'provider_webhook',ext,json.dumps(p)); db.commit(); return {'accepted':True,'created':created,'reading_id':r.id}
@app.post('/api/webhooks/tive')
async def tive_webhook(request:Request,x_tive_signature:str|None=Header(default=None),db:Session=Depends(get_db)):
    """Receive Tive's documented default Device Data Structure webhook format."""
    secret=os.getenv('TIVE_WEBHOOK_SECRET','')
    if not secret: raise HTTPException(503,'Tive webhook secret is not configured')
    body=await request.body()
    if not x_tive_signature: raise HTTPException(401,'Missing X-Tive-Signature')
    import re, base64
    match=re.fullmatch(r't=([0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2}:[0-9]{2}Z),v1=(\S+)',x_tive_signature)
    if not match: raise HTTPException(401,'Malformed Tive signature')
    signed_at,provided=match.groups()
    try:
        signed_dt=datetime.strptime(signed_at,'%Y-%m-%d %H:%M:%SZ').replace(tzinfo=timezone.utc)
        if abs((now()-signed_dt).total_seconds())>86400: raise HTTPException(401,'Tive signature timestamp outside 24-hour acceptance window')
    except ValueError: raise HTTPException(401,'Invalid Tive signature timestamp')
    expected=base64.b64encode(hmac.new(secret.encode(),signed_at.encode()+b'.'+body,hashlib.sha256).digest()).decode()
    if not hmac.compare_digest(provided,expected): raise HTTPException(401,'Invalid Tive signature')
    try:
        p=json.loads(body)
        device=str(p['DeviceId'])
        shipment_id=str(p.get('ShipmentId') or (p.get('Shipment') or {}).get('Id') or '')
        entry=p.get('EntryTimeUtc')
        epoch=p.get('EntryTimeEpoch')
        temp=(p.get('Temperature') or {}).get('Celsius')
        if temp is None: temp=(p.get('ProbeTemperature') or {}).get('Celsius')
        if temp is None or not entry or not device or not shipment_id: raise ValueError('Missing DeviceId, ShipmentId, EntryTimeUtc or temperature')
        observed=validate_live_timestamp(entry)
        event_id=f"tive:{device}:{epoch or observed.isoformat()}"
        location=p.get('Location') or {}
        lat=location.get('Latitude'); lon=location.get('Longitude')
        gps_accuracy=None
        if lat is not None and lon is not None:
            lat=float(lat); lon=float(lon)
            if not math.isfinite(lat) or not math.isfinite(lon) or not -90<=lat<=90 or not -180<=lon<=180:
                raise ValueError('Tive Location latitude/longitude are outside valid coordinate ranges')
            accuracy=location.get('Accuracy') or {}
            if isinstance(accuracy,dict) and accuracy.get('Meters') is not None:
                gps_accuracy=float(accuracy['Meters'])
                if not math.isfinite(gps_accuracy) or gps_accuracy<0: raise ValueError('Invalid Tive location accuracy')
        else:
            lat=lon=None
    except Exception as exc: raise HTTPException(422,f'Unsupported Tive device data payload: {exc}')
    matches=list(db.scalars(select(Shipment).where(Shipment.provider_shipment_id==shipment_id)))
    if not matches: matches=list(db.scalars(select(Shipment).where(Shipment.code==shipment_id)))
    if not matches: raise HTTPException(404,'No shipment is mapped to this Tive ShipmentId. Set provider_shipment_id on the shipment before enabling the webhook.')
    if len(matches)>1: raise HTTPException(409,'Tive ShipmentId mapping is ambiguous across organizations; use a unique provider shipment mapping.')
    s=matches[0]
    r,created=record_reading(db,s.org_id,s,device,float(temp),observed,'tive_webhook',event_id,body.decode('utf-8','replace'))
    gps_created=False; gps_id=None
    if lat is not None and lon is not None:
        prior_gps=db.scalar(select(GPSReading).where(GPSReading.org_id==s.org_id,GPSReading.provider=='tive',GPSReading.external_id==event_id))
        if not prior_gps:
            gps_item=GPSReading(org_id=s.org_id,vehicle_id=s.vehicle,device_id=device,latitude=lat,longitude=lon,observed_at=observed,provider='tive',external_id=event_id,accuracy_m=gps_accuracy)
            db.add(gps_item); db.flush(); gps_created=True; gps_id=gps_item.id
            audit(db,s.org_id,'gps_reading',gps_item.id,'gps.position_received','tive_webhook',f'vehicle={s.vehicle};device={device};event={event_id}')
        else: gps_id=prior_gps.id
    audit(db,s.org_id,'shipment',s.id,'tive.measurement_received','tive_webhook',f'device={device};event={event_id};created={created};gps_created={gps_created}')
    db.commit()
    return {'accepted':True,'created':created,'reading_id':r.id,'gps_created':gps_created,'gps_reading_id':gps_id,'source':'tive_webhook','shipment_code':s.code}

@app.get('/api/audit')
def audit_list(db:Session=Depends(get_db),u:User=Depends(current_user)):
    require_roles(u,'super_admin','organization_admin','supervisor','quality_control','auditor')
    return [{'id':a.id,'entity_type':a.entity_type,'entity_id':a.entity_id,'event':a.event,'actor':a.actor,'details':a.details,'created_at':a.created_at.isoformat()} for a in db.scalars(select(Audit).where(Audit.org_id==u.org_id).order_by(Audit.created_at.desc()).limit(1000))]
@app.get('/api/analytics')
def analytics(db:Session=Depends(get_db),u:User=Depends(current_user)):
    ss=list(db.scalars(select(Shipment).where(Shipment.org_id==u.org_id))); ii=list(db.scalars(select(Incident).where(Incident.org_id==u.org_id)))
    return {'shipments':len(ss),'incidents':len(ii),'open_incidents':sum(x.status=='open' for x in ii),'recovered_monitoring':sum(x.status=='monitoring_recovered' for x in ii),'readings':db.scalar(select(Reading).where(Reading.org_id==u.org_id).count()) if False else len(list(db.scalars(select(Reading).where(Reading.org_id==u.org_id))))}
@app.get('/api/agent/status')
def agent_status(db:Session=Depends(get_db),u:User=Depends(current_user)):
    jobs=list(db.scalars(select(AgentJob).where(AgentJob.org_id==u.org_id)))
    recs=list(db.scalars(select(AgentRecommendation).where(AgentRecommendation.org_id==u.org_id)))
    return {'worker':'running_in_application_process','queued_jobs':sum(x.status=='queued' for x in jobs),'running_jobs':sum(x.status=='running' for x in jobs),'completed_jobs':sum(x.status=='completed' for x in jobs),'dead_letter_jobs':sum(x.status=='dead_letter' for x in jobs),'pending_human_approvals':sum(x.approval_status=='pending' for x in recs),'notification_adapter':'not_configured' if not os.getenv('NOTIFICATION_WEBHOOK_URL') else 'configured_external_webhook','notifications_blocked':sum(x.status=='blocked_configuration' for x in db.scalars(select(NotificationOutbox).where(NotificationOutbox.org_id==u.org_id))),'notifications_delivered':sum(x.status=='delivered' for x in db.scalars(select(NotificationOutbox).where(NotificationOutbox.org_id==u.org_id))),'last_job_at':max((x.updated_at.isoformat() for x in jobs),default=None)}
@app.get('/api/agent/jobs')
def agent_jobs(db:Session=Depends(get_db),u:User=Depends(current_user)):
    require_roles(u,'super_admin','organization_admin','fleet_owner','supervisor','quality_control','auditor')
    return [{'id':x.id,'incident_id':x.incident_id,'kind':x.kind,'status':x.status,'attempts':x.attempts,'last_error':x.last_error,'result':json.loads(x.result) if x.result else None,'updated_at':x.updated_at.isoformat()} for x in db.scalars(select(AgentJob).where(AgentJob.org_id==u.org_id).order_by(AgentJob.id.desc()).limit(200))]
@app.get('/api/agent/recommendations')
def agent_recommendations(db:Session=Depends(get_db),u:User=Depends(current_user)):
    return [{'id':x.id,'incident_id':x.incident_id,'title':x.title,'rationale':x.rationale,'evidence':json.loads(x.evidence_json),'approval_status':x.approval_status,'created_at':x.created_at.isoformat()} for x in db.scalars(select(AgentRecommendation).where(AgentRecommendation.org_id==u.org_id).order_by(AgentRecommendation.id.desc()).limit(200))]
class RecommendationDecision(BaseModel): approval_status:str

@app.patch('/api/agent/recommendations/{recommendation_id}')
def decide_recommendation(
    recommendation_id: int,
    data: RecommendationDecision,
    db: Session = Depends(get_db),
    u: User = Depends(current_user)
):
    require_roles(
        u,
        'super_admin',
        'organization_admin',
        'supervisor',
        'quality_control'
    )

    if data.approval_status not in ['approved', 'rejected']:
        raise HTTPException(422, 'Decision must be approved or rejected')

    rec = db.scalar(
        select(AgentRecommendation).where(
            AgentRecommendation.id == recommendation_id,
            AgentRecommendation.org_id == u.org_id
        )
    )

    if not rec:
        raise HTTPException(404, 'Recommendation not found')

    if rec.approval_status != 'pending':
        raise HTTPException(
            409,
            f'Recommendation already has decision: {rec.approval_status}'
        )

    rec.approval_status = data.approval_status

    audit(
        db,
        u.org_id,
        'incident',
        rec.incident_id,
        'agent.recommendation_' + data.approval_status,
        u.email,
        f'recommendation_id={rec.id}'
    )

    db.commit()

    return {
        'id': rec.id,
        'approval_status': rec.approval_status
    }

@app.post('/api/agent/run-once')
def agent_run_once(db:Session=Depends(get_db),u:User=Depends(current_user)):
    require_roles(u,'super_admin','organization_admin','supervisor')
    # Manual trigger is useful for diagnostics; it processes only this tenant's queued work.
    jobs=list(db.scalars(select(AgentJob).where(AgentJob.org_id==u.org_id,AgentJob.status=='queued').order_by(AgentJob.id.asc()).limit(20)))
    ids=[x.id for x in jobs]
    for x in jobs: x.status='running'; x.attempts+=1
    db.commit()
    processed=0
    for jid in ids:
        with SessionLocal() as worker_db:
            job=worker_db.scalar(select(AgentJob).where(AgentJob.id==jid,AgentJob.org_id==u.org_id))
            if not job: continue
            try:
                inc=worker_db.scalar(select(Incident).where(Incident.id==job.incident_id,Incident.org_id==u.org_id)); ship=worker_db.scalar(select(Shipment).where(Shipment.id==inc.shipment_id,Shipment.org_id==u.org_id)) if inc else None
                if not inc or not ship: job.status='dead_letter'; job.last_error='Incident/shipment missing'
                else:
                    rr=list(worker_db.scalars(select(Reading).where(Reading.shipment_id==ship.id,Reading.org_id==u.org_id).order_by(Reading.observed_at.desc()).limit(20))); latest=rr[0] if rr else None
                    evidence={'incident_id':inc.id,'shipment_code':ship.code,'configured_min_c':ship.min_c,'configured_max_c':ship.max_c,'incident_min_c':inc.min_observed_c,'incident_max_c':inc.max_observed_c,'latest_temperature_c':latest.temperature_c if latest else None,'reading_ids':[r.id for r in rr]}
                    if not worker_db.scalar(select(AgentRecommendation).where(AgentRecommendation.org_id==u.org_id,AgentRecommendation.incident_id==inc.id)):
                        title='Verify refrigeration and cargo condition' if latest and latest.temperature_c>ship.max_c else 'Verify possible over-cooling and cargo condition' if latest and latest.temperature_c<ship.min_c else 'Investigate excursion and verify current conditions'
                        rec=AgentRecommendation(org_id=u.org_id,incident_id=inc.id,title=title,rationale='Review sensor evidence, check refrigeration and door/airflow conditions when safe, and obtain a qualified quality assessment. Temperature recovery alone is not food-safety clearance.',evidence_json=json.dumps(evidence)); worker_db.add(rec); worker_db.flush(); audit(worker_db,u.org_id,'incident',inc.id,'agent.recommendation_created','autonomous_agent',f'recommendation_id={rec.id};approval=pending')
                    if not worker_db.scalar(select(NotificationOutbox).where(NotificationOutbox.org_id==u.org_id,NotificationOutbox.incident_id==inc.id,NotificationOutbox.channel=='webhook')):
                        rec=worker_db.scalar(select(AgentRecommendation).where(AgentRecommendation.org_id==u.org_id,AgentRecommendation.incident_id==inc.id))
                        notice={'event':'coldchain.incident.detected','organization_id':u.org_id,'incident_id':inc.id,'shipment_code':ship.code,'product':ship.product,'severity':inc.severity,'min_observed_c':inc.min_observed_c,'max_observed_c':inc.max_observed_c,'recommendation':rec.title if rec else None,'requires_human_approval':True,'food_safety_clearance':False}
                        worker_db.add(NotificationOutbox(org_id=u.org_id,incident_id=inc.id,payload_json=json.dumps(notice)))
                    job.result=json.dumps({'evidence':evidence,'human_approval_required':True}); job.status='completed'; job.last_error=''; processed+=1
                job.updated_at=now(); worker_db.commit()
            except Exception as exc:
                job.status='queued' if job.attempts<5 else 'dead_letter'; job.last_error=str(exc)[:1000]; job.available_at=now()+timedelta(seconds=min(300,2**job.attempts)); worker_db.commit()
    return {'processed':processed,'job_ids':ids}

@app.get('/api/agent/notifications')
def agent_notifications(db:Session=Depends(get_db),u:User=Depends(current_user)):
    return [{'id':x.id,'incident_id':x.incident_id,'channel':x.channel,'status':x.status,'attempts':x.attempts,'last_error':x.last_error,'payload':json.loads(x.payload_json),'delivered_at':x.delivered_at.isoformat() if x.delivered_at else None} for x in db.scalars(select(NotificationOutbox).where(NotificationOutbox.org_id==u.org_id).order_by(NotificationOutbox.id.desc()).limit(200))]

@app.get('/')
def index(): return FileResponse('web/index.html')
app.mount('/static',StaticFiles(directory='web'),name='static')

class ActionUpdate(BaseModel): status:str; completion_evidence:str=''
@app.patch('/api/actions/{action_id}')
def update_action(action_id:int,data:ActionUpdate,db:Session=Depends(get_db),u:User=Depends(current_user)):
    require_roles(u,'super_admin','organization_admin','fleet_owner','supervisor','quality_control')
    a=db.scalar(select(RecoveryAction).where(RecoveryAction.id==action_id,RecoveryAction.org_id==u.org_id))
    if not a: raise HTTPException(404,'Recovery action not found')
    if data.status not in ['assigned','acknowledged','completed','blocked']: raise HTTPException(422,'Invalid action status')
    if data.status=='completed' and not data.completion_evidence.strip(): raise HTTPException(422,'Completion evidence is required')
    a.status=data.status; a.completion_evidence=data.completion_evidence; a.updated_at=now(); audit(db,u.org_id,'recovery_action',a.id,'recovery_action.'+a.status,u.email,data.completion_evidence); db.commit(); return action_json(a)
class GPSWebhookIn(BaseModel):
    organization_id:str=Field(min_length=1,max_length=128)
    vehicle_id:str=Field(min_length=1,max_length=128)
    device_id:str=Field(min_length=1,max_length=200)
    latitude:float=Field(ge=-90,le=90,allow_inf_nan=False)
    longitude:float=Field(ge=-180,le=180,allow_inf_nan=False)
    observed_at:datetime
    provider:str=Field(min_length=1,max_length=100)
    event_id:str=Field(min_length=1,max_length=200)
    accuracy_m:Optional[float]=Field(default=None,ge=0,allow_inf_nan=False)
    speed_kph:Optional[float]=Field(default=None,ge=0,allow_inf_nan=False)

class FacilityIn(BaseModel):
    name:str=Field(min_length=2,max_length=200)
    address:str=Field(min_length=4,max_length=1000)
    latitude:float=Field(ge=-90,le=90,allow_inf_nan=False)
    longitude:float=Field(ge=-180,le=180,allow_inf_nan=False)
    facility_type:str='cold_storage'
    supported_products:list[str]=[]
    min_storage_c:Optional[float]=Field(default=None,allow_inf_nan=False)
    max_storage_c:Optional[float]=Field(default=None,allow_inf_nan=False)
    capacity_units:Optional[float]=Field(default=None,gt=0,allow_inf_nan=False)
    availability_status:str='unknown'
    contact:str=''
    data_source:str=Field(min_length=3,max_length=300)
    last_verified_at:Optional[datetime]=None

@app.post('/api/webhooks/gps')
async def gps_webhook(request:Request,x_webhook_signature:str|None=Header(default=None),db:Session=Depends(get_db)):
    body=await request.body()
    expected=hmac.new(WEBHOOK_SECRET.encode(),body,hashlib.sha256).hexdigest()
    if not x_webhook_signature or not hmac.compare_digest(x_webhook_signature,expected):
        raise HTTPException(401,'Invalid GPS webhook signature')
    try: payload=GPSWebhookIn.model_validate_json(body)
    except Exception as exc: raise HTTPException(422,'Invalid GPS event payload') from exc
    observed=normdt(payload.observed_at)
    if observed>now()+timedelta(minutes=5): raise HTTPException(422,'GPS timestamp is too far in the future')
    if (now()-observed).total_seconds()>86400: raise HTTPException(422,'GPS event is stale; maximum age is 24 hours')
    duplicate=db.scalar(select(GPSReading).where(GPSReading.org_id==payload.organization_id,GPSReading.provider==payload.provider,GPSReading.external_id==payload.event_id))
    if duplicate: return {'accepted':True,'created':False,'gps_reading_id':duplicate.id}
    item=GPSReading(org_id=payload.organization_id,vehicle_id=payload.vehicle_id,device_id=payload.device_id,latitude=payload.latitude,longitude=payload.longitude,observed_at=observed,provider=payload.provider,external_id=payload.event_id,accuracy_m=payload.accuracy_m,speed_kph=payload.speed_kph)
    db.add(item); db.flush(); audit(db,payload.organization_id,'gps_reading',item.id,'gps.position_received',payload.provider,f'vehicle={payload.vehicle_id};event={payload.event_id}'); db.commit()
    return {'accepted':True,'created':True,'gps_reading_id':item.id,'source':'authenticated_provider_gps'}

@app.get('/api/shipments/{sid}/location')
def shipment_location(sid:int,db:Session=Depends(get_db),u:User=Depends(current_user)):
    shipment=get_shipment(db,u,sid)
    item=db.scalar(select(GPSReading).where(GPSReading.org_id==u.org_id,GPSReading.vehicle_id==shipment.vehicle).order_by(GPSReading.observed_at.desc()).limit(1))
    if not item: return {'available':False,'reason':'No authorized GPS reading has been received for this vehicle'}
    age=(now()-normdt(item.observed_at)).total_seconds()
    return {'available':age<=3600,'fresh':age<=3600,'age_seconds':max(0,int(age)),'latitude':item.latitude,'longitude':item.longitude,'observed_at':normdt(item.observed_at).isoformat(),'provider':item.provider,'accuracy_m':item.accuracy_m,'speed_kph':item.speed_kph,'source':'authenticated_provider_gps'}

@app.post('/api/facilities')
def create_facility(data:FacilityIn,db:Session=Depends(get_db),u:User=Depends(current_user)):
    require_roles(u,'super_admin','organization_admin','fleet_owner','quality_control')
    if data.min_storage_c is not None and data.max_storage_c is not None and data.min_storage_c>=data.max_storage_c: raise HTTPException(422,'Invalid facility storage temperature range')
    if data.availability_status not in {'unknown','verified_available','verified_unavailable'}: raise HTTPException(422,'Invalid availability status')
    if data.availability_status!='unknown' and not data.last_verified_at: raise HTTPException(422,'Verified availability requires last_verified_at')
    facility=Facility(org_id=u.org_id,name=data.name,address=data.address,latitude=data.latitude,longitude=data.longitude,facility_type=data.facility_type,supported_products_json=json.dumps(data.supported_products),min_storage_c=data.min_storage_c,max_storage_c=data.max_storage_c,capacity_units=data.capacity_units,availability_status=data.availability_status,contact=data.contact,data_source=data.data_source,last_verified_at=normdt(data.last_verified_at) if data.last_verified_at else None)
    db.add(facility); db.flush(); audit(db,u.org_id,'facility',facility.id,'facility.created',u.email,f'source={facility.data_source}'); db.commit()
    return facility_json(facility)

def facility_json(f):
    return {'id':f.id,'name':f.name,'address':f.address,'latitude':f.latitude,'longitude':f.longitude,'facility_type':f.facility_type,'supported_products':json.loads(f.supported_products_json),'min_storage_c':f.min_storage_c,'max_storage_c':f.max_storage_c,'capacity_units':f.capacity_units,'availability_status':f.availability_status,'contact':f.contact,'data_source':f.data_source,'last_verified_at':normdt(f.last_verified_at).isoformat() if f.last_verified_at else None}

@app.get('/api/facilities')
def list_facilities(db:Session=Depends(get_db),u:User=Depends(current_user)):
    return [facility_json(f) for f in db.scalars(select(Facility).where(Facility.org_id==u.org_id).order_by(Facility.name.asc()))]

@app.get('/api/shipments/{sid}/facility-recommendations')
def facility_recommendations(sid:int,db:Session=Depends(get_db),u:User=Depends(current_user)):
    shipment=get_shipment(db,u,sid)
    gps=db.scalar(select(GPSReading).where(GPSReading.org_id==u.org_id,GPSReading.vehicle_id==shipment.vehicle).order_by(GPSReading.observed_at.desc()).limit(1))
    if not gps or (now()-normdt(gps.observed_at)).total_seconds()>3600:
        return {'available':False,'reason':'Fresh authorized GPS position is required; no route or facility distance is fabricated','recommendations':[]}
    facilities=list(db.scalars(select(Facility).where(Facility.org_id==u.org_id)))
    ranked=[]
    for f in facilities:
        products=json.loads(f.supported_products_json)
        product_match=not products or shipment.product.lower() in [x.lower() for x in products]
        temp_match=(f.min_storage_c is None or f.min_storage_c<=shipment.min_c) and (f.max_storage_c is None or f.max_storage_c>=shipment.max_c)
        if not (product_match and temp_match): continue
        distance=haversine_km(gps.latitude,gps.longitude,f.latitude,f.longitude)
        ranked.append({'facility':facility_json(f),'straight_line_distance_km':round(distance,2),'distance_type':'straight_line_estimate_not_route','availability_verified':f.availability_status=='verified_available' and f.last_verified_at is not None and (now()-normdt(f.last_verified_at)).total_seconds()<86400,'reason':'Product and configured temperature range are compatible; verify current capacity and operating status by contacting the facility'})
    ranked.sort(key=lambda x:x['straight_line_distance_km'])
    return {'available':True,'vehicle_position_observed_at':normdt(gps.observed_at).isoformat(),'recommendations':ranked[:10],'limitations':['Straight-line distance only; no road route or ETA','Capacity and availability must be confirmed with the facility','Recommendations do not authorize diversion']}

@app.get('/api/shipments/{sid}/facility-routes/{facility_id}')
def facility_route(sid:int,facility_id:int,db:Session=Depends(get_db),u:User=Depends(current_user)):
    """Compute a real road route using Google Routes API; never return a fabricated ETA."""
    if not GOOGLE_MAPS_API_KEY:
        raise HTTPException(503,'Google Routes API is not configured. Set GOOGLE_MAPS_API_KEY on the backend.')
    shipment=get_shipment(db,u,sid)
    gps=db.scalar(select(GPSReading).where(GPSReading.org_id==u.org_id,GPSReading.vehicle_id==shipment.vehicle).order_by(GPSReading.observed_at.desc()).limit(1))
    if not gps or (now()-normdt(gps.observed_at)).total_seconds()>3600:
        raise HTTPException(409,'Fresh authorized GPS position is required for routing')
    facility=db.scalar(select(Facility).where(Facility.id==facility_id,Facility.org_id==u.org_id))
    if not facility: raise HTTPException(404,'Facility not found')
    products=json.loads(facility.supported_products_json)
    if products and shipment.product.lower() not in [x.lower() for x in products]:
        raise HTTPException(422,'Facility product compatibility is not established')
    if (facility.min_storage_c is not None and facility.min_storage_c>shipment.min_c) or (facility.max_storage_c is not None and facility.max_storage_c<shipment.max_c):
        raise HTTPException(422,'Facility storage range is not compatible with shipment requirements')
    payload={'origin':{'location':{'latLng':{'latitude':gps.latitude,'longitude':gps.longitude}}},'destination':{'location':{'latLng':{'latitude':facility.latitude,'longitude':facility.longitude}}},'travelMode':'DRIVE','routingPreference':'TRAFFIC_AWARE'}
    request=urllib.request.Request('https://routes.googleapis.com/directions/v2:computeRoutes',data=json.dumps(payload).encode(),headers={'Content-Type':'application/json','X-Goog-Api-Key':GOOGLE_MAPS_API_KEY,'X-Goog-FieldMask':'routes.distanceMeters,routes.duration'},method='POST')
    try:
        with urllib.request.urlopen(request,timeout=10) as response:
            result=json.loads(response.read().decode('utf-8'))
        route=(result.get('routes') or [None])[0]
        if not route: raise ValueError('No route returned')
        duration_text=route.get('duration','')
        seconds=float(duration_text[:-1]) if duration_text.endswith('s') else None
        distance_m=route.get('distanceMeters')
        if seconds is None or distance_m is None: raise ValueError('Route response omitted distance or duration')
        return {'provider':'google_routes_api','estimated':True,'travel_mode':'DRIVE','distance_meters':int(distance_m),'duration_seconds':int(seconds),'origin_observed_at':normdt(gps.observed_at).isoformat(),'destination_facility_id':facility.id,'limitations':['Route and ETA are estimates, not guaranteed','Facility availability and capacity must be independently confirmed','Route response is not an authorization to divert']}
    except urllib.error.HTTPError as exc:
        raise HTTPException(502,f'Google Routes API returned HTTP {exc.code}') from exc
    except (urllib.error.URLError,TimeoutError) as exc:
        raise HTTPException(503,'Google Routes API is temporarily unavailable') from exc
    except Exception as exc:
        raise HTTPException(502,'Google Routes API returned an invalid route response') from exc

@app.get('/api/data-sources')
def data_sources():
    return {'sources':[{'type':'tive_webhook','mode':'push','status':'ready_for_authorized_account','description':'Tive default Device Data Structure; verifies X-Tive-Signature; requires TIVE_WEBHOOK_SECRET and shipment provider_shipment_id mapping; stores Location coordinates as GPS when present.'},{'type':'gps_webhook','mode':'push','status':'ready_for_authorized_provider','description':'Signed normalized GPS event; requires authorized telematics provider and matching vehicle IDs.'},{'type':'facility_registry','mode':'operator_managed','status':'available_with_verified_source_metadata','description':'Organization-scoped facilities; current capacity/availability is never inferred.'},{'type':'provider_webhook','mode':'push','status':'ready','description':'Generic normalized JSON HMAC-SHA256 webhook; configure an authorized provider-side adapter to this endpoint.'},{'type':'csv_import','mode':'batch','status':'ready','description':'Import historical measurements exported from a real logger or provider.'},{'type':'operator_manual','mode':'manual','status':'ready','description':'Record an actual measured value and operator identity.'},{'type':'strawberry_truck_historical_dataset','mode':'dataset','status':'download_script_available','description':'Published historical strawberry refrigerated-transport measurements derived from Abdella et al. 2021; six shipments, nine sensor positions, 10-minute sampling; historical only, not live.'},{'type':'zenodo_cold_storage','mode':'dataset','status':'external_download_required','description':'Published physical DHT22 cold-storage dataset; not transport-truck telemetry.'}],'webhook_endpoint':'/api/webhooks/readings','tive_webhook_endpoint':'/api/webhooks/tive','gps_webhook_endpoint':'/api/webhooks/gps','routing_provider':'google_routes_api','routing_status':'configured' if GOOGLE_MAPS_API_KEY else 'requires_backend_api_key','signature_header':'X-Webhook-Signature','signature_algorithm':'HMAC-SHA256 over raw request body'}



# ============================================================
# TEST MODE — SIMULATED TEMPERATURE BREACH
# Development/testing only. Never creates real sensor readings.
# ============================================================

@app.post('/api/shipments/{sid}/test-mode')
def run_test_mode(
    sid: int,
    db: Session = Depends(get_db),
    u: User = Depends(current_user)
):
    require_roles(
        u,
        'super_admin',
        'organization_admin',
        'fleet_owner',
        'supervisor'
    )

    # Never permit simulated readings in production.
    if ENVIRONMENT not in {'development', 'test'}:
        raise HTTPException(
            403,
            'Test Mode is disabled outside development/testing.'
        )

    shipment = get_shipment(db, u, sid)

    # Only explicitly named test shipments are eligible.
    if not shipment.code.startswith('TEST-'):
        raise HTTPException(
            403,
            'Test Mode is available only for shipments beginning with TEST-.'
        )

    # Select a safe simulated value outside the configured range.
    if shipment.max_c < 100:
        simulated_temp = shipment.max_c + 2.0
    elif shipment.min_c > -100:
        simulated_temp = shipment.min_c - 2.0
    else:
        raise HTTPException(
            422,
            'No valid simulated temperature is available for this range.'
        )

    current_time = now()
    test_device = 'TEST-MODE-SIMULATOR'
    test_run_id = secrets.token_hex(12)

    try:
        # Two simulated readings separated by 90 seconds.
        # This allows the existing breach-duration logic to run.
        first, created_first = record_reading(
            db=db,
            org=u.org_id,
            shipment=shipment,
            device=test_device,
            temp=simulated_temp,
            observed=current_time - timedelta(
                seconds=max(90, shipment.breach_seconds + 1)
            ),
            source='simulation_test',
            external_id=f'testmode-{test_run_id}-1',
            raw=json.dumps({
                'simulated': True,
                'test_mode': True,
                'notice': 'NOT REAL SENSOR DATA'
            })
        )

        second, created_second = record_reading(
            db=db,
            org=u.org_id,
            shipment=shipment,
            device=test_device,
            temp=simulated_temp,
            observed=current_time,
            source='simulation_test',
            external_id=f'testmode-{test_run_id}-2',
            raw=json.dumps({
                'simulated': True,
                'test_mode': True,
                'notice': 'NOT REAL SENSOR DATA'
            })
        )

        audit(
            db,
            u.org_id,
            'shipment',
            shipment.id,
            'test_mode.temperature_breach_simulated',
            u.email,
            f'test_run={test_run_id}; simulated_temperature={simulated_temp}'
        )

        db.flush()

        incident = db.scalar(
            select(Incident)
            .where(
                Incident.org_id == u.org_id,
                Incident.shipment_id == shipment.id
            )
            .order_by(Incident.id.desc())
        )

        db.commit()

        return {
            'success': True,
            'simulated': True,
            'source': 'simulation_test',
            'message': 'Test Mode completed. These readings are simulated, not real sensor measurements.',
            'shipment_code': shipment.code,
            'simulated_temperature_c': simulated_temp,
            'readings_created': int(created_first) + int(created_second),
            'reading_ids': [first.id, second.id],
            'incident_id': incident.id if incident else None,
            'incident_status': incident.status if incident else None
        }

    except Exception:
        db.rollback()
        raise
