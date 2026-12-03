import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.config import settings

SQLALCHEMY_TEST_URL = "sqlite://"

engine = create_engine(
    SQLALCHEMY_TEST_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db
client = TestClient(app)
ADMIN_HEADERS = {"X-Admin-Key": settings.master_admin_key}


@pytest.fixture(autouse=True)
def setup_clean_db():
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


def test_full_security_and_finops_lifecycle():
    # 1. Bootstrap demo tenant, agent & Zero-Trust policy
    boot = client.post("/api/v1/demo/bootstrap", headers=ADMIN_HEADERS)
    assert boot.status_code == 200
    creds = boot.json()

    # 2. Safe SELECT with WHERE -> ALLOWED + Auto LIMIT
    safe_res = client.post(
        "/api/v1/gate/evaluate",
        json={
            "tenant_api_key": creds["tenant_api_key"],
            "agent_token": creds["agent_token"],
            "tool_name": "run_sql_query",
            "sql_query": "SELECT id, amount FROM sales_orders WHERE status = 'completed'",
        },
    )
    assert safe_res.status_code == 200
    assert safe_res.json()["allowed"] is True
    assert "LIMIT 100" in safe_res.json()["rewritten_sql"].upper()

    # 3. Restricted table access -> BLOCKED_POLICY
    restricted_res = client.post(
        "/api/v1/gate/evaluate",
        json={
            "tenant_api_key": creds["tenant_api_key"],
            "agent_token": creds["agent_token"],
            "tool_name": "run_sql_query",
            "sql_query": "SELECT * FROM payroll WHERE id = 1",
        },
    )
    assert restricted_res.json()["allowed"] is False
    assert restricted_res.json()["decision"] == "BLOCKED_POLICY"

    # 4. Infinite Loop Detection (6th identical call trips circuit breaker)
    for _ in range(6):
        loop_res = client.post(
            "/api/v1/gate/evaluate",
            json={
                "tenant_api_key": creds["tenant_api_key"],
                "agent_token": creds["agent_token"],
                "tool_name": "run_sql_query",
                "sql_query": "SELECT region FROM sales_orders WHERE id = 99",
            },
        )
    assert loop_res.json()["allowed"] is False
    assert loop_res.json()["decision"] == "BLOCKED_LOOP"
