from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from couchvector.routers import health


def build_client(db):
    app = FastAPI()
    app.dependency_overrides[health.get_db] = lambda: db
    app.include_router(health.router)
    return TestClient(app)


def test_health_live_ok():
    client = build_client(db=object())
    res = client.get("/health/live")

    assert res.status_code == 200
    assert res.json() == {"status": "ok"}


def test_health_ready_ok():
    class FakeDB:
        def execute(self, _stmt):
            return 1

    client = build_client(db=FakeDB())
    res = client.get("/health/ready")

    assert res.status_code == 200
    assert res.json() == {"status": "ok", "checks": {"postgres": "ok"}}


def test_health_ready_returns_503_when_db_fails():
    class FakeDB:
        def execute(self, _stmt):
            raise OperationalError("SELECT 1", {}, Exception("db down"))

    client = build_client(db=FakeDB())
    res = client.get("/health/ready")

    assert res.status_code == 503
    assert "Database readiness check failed" in res.json()["detail"]
