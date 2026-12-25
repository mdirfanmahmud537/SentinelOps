import os
import sys

# DATABASE_URL: prefer the environment (CI sets it in the workflow). Only
# fall back to the local dev password file when it is not set, resolving the
# file relative to the repo root so the suite runs on any machine.
if "DATABASE_URL" not in os.environ:
    _root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    _pass_file = os.path.join(_root, ".dbpass.local")
    _dbpass = "sentinelops_test"
    if os.path.exists(_pass_file):
        with open(_pass_file) as _f:
            _dbpass = _f.read().strip()
    os.environ["DATABASE_URL"] = (
        "postgresql+psycopg://sentinelops:" + _dbpass + "@localhost:5432/sentinelops_test"
    )
os.environ.setdefault("SECRET_KEY", "test-secret-key-at-least-32-chars-long")
os.environ.setdefault("ENCRYPTION_KEY", "")
os.environ["TESTING"] = "true"
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pytest
from app.db import Base, get_db
from app.main import app
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

TEST_URL=os.environ["DATABASE_URL"]
engine=create_engine(TEST_URL, pool_pre_ping=True)
TestingSession=sessionmaker(bind=engine, autoflush=False, autocommit=False)
@pytest.fixture(scope="session", autouse=True)
def _tables():
    Base.metadata.drop_all(bind=engine); Base.metadata.create_all(bind=engine); yield; Base.metadata.drop_all(bind=engine)
@pytest.fixture(autouse=True)
def _clean():
    from sqlalchemy import text
    with engine.begin() as conn:
        conn.execute(text("TRUNCATE " + ", ".join(Base.metadata.tables.keys()) + " CASCADE"))
    yield
@pytest.fixture()
def db():
    s=TestingSession()
    try: yield s
    finally: s.close()
@pytest.fixture()
def client(db):
    def override():
        try: yield db
        finally: pass
    app.dependency_overrides[get_db]=override
    with TestClient(app, raise_server_exceptions=False) as c: yield c
    app.dependency_overrides.clear()
def register(client, email="a@test.com", password="password123", name="Alice"):
    r=client.post("/api/v1/auth/register", json={"email":email,"password":password,"full_name":name})
    assert r.status_code==201, r.text
    return r.json()
def auth_headers(token): return {"Authorization": f"Bearer {token}"}
@pytest.fixture()
def user1(client):
    d=register(client); return d
@pytest.fixture()
def ws1(user1):
    return user1["workspace"]
