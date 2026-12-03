import hmac
from contextlib import asynccontextmanager
from decimal import Decimal
from typing import Optional
from fastapi import FastAPI, Depends, HTTPException, Header, Query, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy import func, case
from app.config import settings
from app.database import init_db, get_db
from app.models import Tenant, AgentProfile, AccessPolicy, AuditLog
from app.schemas import (
    TenantCreate,
    TenantResponse,
    AgentCreate,
    AgentResponse,
    PolicyCreate,
    PolicyResponse,
    GateEvaluateRequest,
    GateEvaluateResponse,
)
from app.security_guard import generate_secure_key
from app.finops_engine import evaluate_and_record


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title=settings.app_name,
    version="1.1.0",
    description="Multi-Tenant MCP Security & FinOps Gateway (AegisData-Core Compatible)",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


def verify_admin_key(x_admin_key: str = Header(..., alias="X-Admin-Key")) -> str:
    if not hmac.compare_digest(x_admin_key.encode("utf-8"), settings.master_admin_key.encode("utf-8")):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid Admin Key.")
    return x_admin_key


@app.get("/health", tags=["System"])
def health_check():
    return {"status": "healthy", "service": settings.app_name, "schema": settings.db_schema}


@app.get("/api/v1/tenants", tags=["Admin Management"])
def list_tenants(db: Session = Depends(get_db), _: str = Depends(verify_admin_key)):
    tenants = db.query(Tenant).order_by(Tenant.created_at.desc()).all()
    return [TenantResponse.model_validate(t) for t in tenants]


@app.post("/api/v1/tenants", response_model=TenantResponse, tags=["Admin Management"])
def create_tenant(
    payload: TenantCreate,
    db: Session = Depends(get_db),
    _: str = Depends(verify_admin_key),
):
    raw_key, key_prefix, key_hash = generate_secure_key("ag_ten")
    tenant = Tenant(
        name=payload.name,
        external_tenant_ref=payload.external_tenant_ref,
        key_prefix=key_prefix,
        api_key_hash=key_hash,
        plan_tier=payload.plan_tier,
        monthly_budget_usd=payload.monthly_budget_usd,
    )
    db.add(tenant)
    db.commit()
    db.refresh(tenant)
    res = TenantResponse.model_validate(tenant)
    res.raw_api_key = raw_key
    return res
@app.post("/api/v1/agents", response_model=AgentResponse, tags=["Admin Management"])
def create_agent(
    payload: AgentCreate,
    db: Session = Depends(get_db),
    _: str = Depends(verify_admin_key),
):
    tenant = db.query(Tenant).filter(Tenant.id == payload.tenant_id).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found.")
    raw_token, token_prefix, token_hash = generate_secure_key("ag_agt")
    agent = AgentProfile(
        tenant_id=tenant.id,
        agent_name=payload.agent_name,
        token_prefix=token_prefix,
        agent_token_hash=token_hash,
        framework=payload.framework,
        daily_budget_usd=payload.daily_budget_usd,
        rate_limit_per_min=payload.rate_limit_per_min,
    )
    db.add(agent)
    db.commit()
    db.refresh(agent)
    res = AgentResponse.model_validate(agent)
    res.raw_agent_token = raw_token
    return res


@app.post("/api/v1/policies", response_model=PolicyResponse, tags=["Admin Management"])
def create_policy(
    payload: PolicyCreate,
    db: Session = Depends(get_db),
    _: str = Depends(verify_admin_key),
):
    tenant = db.query(Tenant).filter(Tenant.id == payload.tenant_id).first()
    if not tenant:
        raise HTTPException(status_code=404, detail="Tenant not found.")
    policy = AccessPolicy(**payload.model_dump())
    db.add(policy)
    db.commit()
    db.refresh(policy)
    return PolicyResponse.model_validate(policy)


@app.post("/api/v1/agents/{agent_id}/unsuspend", response_model=AgentResponse, tags=["Admin Management"])
def unsuspend_agent(
    agent_id: str,
    db: Session = Depends(get_db),
    _: str = Depends(verify_admin_key),
):
    agent = db.query(AgentProfile).filter(AgentProfile.id == agent_id).first()
    if not agent:
        raise HTTPException(status_code=404, detail="Agent not found.")
    agent.is_suspended = False
    agent.suspension_reason = None
    db.commit()
    db.refresh(agent)
    return AgentResponse.model_validate(agent)


@app.post("/api/v1/demo/bootstrap", tags=["Admin Management"])
def bootstrap_demo_environment(
    db: Session = Depends(get_db),
    _: str = Depends(verify_admin_key),
):
    """Tek tıkla demo kiracısı, AI ajanı ve Zero-Trust SQL güvenlik politikası oluşturur."""
    raw_t_key, t_prefix, t_hash = generate_secure_key("ag_ten")
    tenant = Tenant(
        name="Acme Enterprise AI",
        key_prefix=t_prefix,
        api_key_hash=t_hash,
        plan_tier="enterprise",
        monthly_budget_usd=Decimal("500.000000"),
    )
    db.add(tenant)
    db.flush()

    raw_a_tok, a_prefix, a_hash = generate_secure_key("ag_agt")
    agent = AgentProfile(
        tenant_id=tenant.id,
        agent_name="Claude-SQL-Analyst",
        token_prefix=a_prefix,
        agent_token_hash=a_hash,
        framework="claude-desktop",
        daily_budget_usd=Decimal("15.000000"),
        rate_limit_per_min=60,
    )
    db.add(agent)
    db.flush()

    policy = AccessPolicy(
        tenant_id=tenant.id,
        agent_id=agent.id,
        allowed_tools=["run_sql_query", "get_schema"],
        blocked_tables=["users_secrets", "payroll", "api_credentials"],
        allowed_sql_ops=["SELECT"],
        max_rows_per_query=100,
        require_where_clause=True,
    )
    db.add(policy)
    db.commit()
    return {
        "tenant_id": tenant.id,
        "tenant_api_key": raw_t_key,
        "agent_id": agent.id,
        "agent_token": raw_a_tok,
    }


@app.post("/api/v1/gate/evaluate", response_model=GateEvaluateResponse, tags=["MCP Gateway"])
def evaluate_gate_request(payload: GateEvaluateRequest, db: Session = Depends(get_db)):
    try:
        return evaluate_and_record(db, payload)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))


@app.get("/api/v1/analytics/summary", tags=["FinOps & Analytics"])
def get_analytics_summary(
    tenant_id: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    _: str = Depends(verify_admin_key),
):
    agg_q = db.query(
        func.count(AuditLog.id).label("total"),
        func.sum(case((AuditLog.decision != "ALLOWED", 1), else_=0)).label("blocked"),
        func.sum(case((AuditLog.decision == "BLOCKED_LOOP", 1), else_=0)).label("loops"),
        func.coalesce(func.sum(AuditLog.estimated_cost_usd), 0).label("spend"),
    )
    agent_q = db.query(AgentProfile)
    if tenant_id:
        agg_q = agg_q.filter(AuditLog.tenant_id == tenant_id)
        agent_q = agent_q.filter(AgentProfile.tenant_id == tenant_id)

    stats = agg_q.one()
    blocked_calls = int(stats.blocked or 0)
    estimated_savings = Decimal(blocked_calls) * Decimal("0.045000")
    agents = [AgentResponse.model_validate(a).model_dump() for a in agent_q.all()]

    return {
        "total_calls": int(stats.total or 0),
        "blocked_calls": blocked_calls,
        "loop_blocks": int(stats.loops or 0),
        "total_spend_usd": float(stats.spend or 0),
        "estimated_savings_usd": float(estimated_savings),
        "active_agents": sum(1 for a in agents if not a["is_suspended"]),
        "suspended_agents": sum(1 for a in agents if a["is_suspended"]),
        "agents": agents,
    }


@app.get("/api/v1/audit-logs", tags=["FinOps & Analytics"])
def list_audit_logs(
    tenant_id: Optional[str] = Query(default=None),
    decision: Optional[str] = Query(default=None),
    limit: int = Query(default=100, ge=1, le=500),
    db: Session = Depends(get_db),
    _: str = Depends(verify_admin_key),
):
    query = db.query(AuditLog).order_by(AuditLog.created_at.desc())
    if tenant_id:
        query = query.filter(AuditLog.tenant_id == tenant_id)
    if decision:
        query = query.filter(AuditLog.decision == decision)
    logs = query.limit(limit).all()
    return [
        {
            "id": log.id,
            "correlation_id": log.correlation_id,
            "tenant_id": log.tenant_id,
            "agent_id": log.agent_id,
            "tool_name": log.tool_name,
            "decision": log.decision,
            "block_reason": log.block_reason,
            "input_tokens": log.input_tokens,
            "output_tokens": log.output_tokens,
            "estimated_cost_usd": float(log.estimated_cost_usd),
            "latency_ms": log.latency_ms,
            "created_at": log.created_at.isoformat(),
        }
        for log in logs
    ]
