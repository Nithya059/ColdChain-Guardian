import os, tempfile, pytest
from fastapi.testclient import TestClient
from app import main
@pytest.fixture
def client(tmp_path,monkeypatch):
    dbfile=tmp_path/'test.db'; eng=main.make_engine('sqlite:///'+str(dbfile)); main.engine=eng; main.SessionLocal=__import__('sqlalchemy').orm.sessionmaker(bind=eng,expire_on_commit=False); main.Base.metadata.create_all(eng)
    with main.SessionLocal() as db:
        db.add(main.User(email='test@example.com',password_hash=main.hashpw('password123'),role='admin',org_id='org-a')); db.commit()
    with TestClient(main.app) as c:
        r=c.post('/api/auth/login',json={'email':'test@example.com','password':'password123'}); assert r.status_code==200; c.headers.update({'Authorization':'Bearer '+r.json()['access_token']}); yield c
