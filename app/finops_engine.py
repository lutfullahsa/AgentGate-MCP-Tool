import time
from decimal import Decimal, ROUND_HALF_UP
from datetime import datetime, timezone, timedelta
from typing import Tuple, Optional
import tiktoken
from sqlalchemy.orm import Session
from sqlalchemy import func
from app.config import settings
from app.database import is_sqlite
from app.models import Tenant, AgentProfile, AccessPolicy, AuditLog
from app.schemas import GateEvaluateRequest, GateEvaluateResponse
from app.security_guard import (
    hash_secret,
    compute_request_hash,
    sanitize_payload,
    evaluate_security_policy,
)

ENCODING = tiktoken.get_encoding("cl100k_base")


def count_tokens(text: str) -> int:
    return len(ENCODING.encode(text)) if text else 0


def calculate_estimated_cost(input_tokens: int, output_tokens: int, estimated_rows: int) -> Decimal:
    """Input token, beklenen output token ve SQL satır taramasına göre USD maliyeti hesaplar."""
    in_cost = (Decimal(input_tokens) / Decimal(1000)) * Decimal(str(settings.input_token_cost_per_1k))
    out_cost = (Decimal(output_tokens) / Decimal(1000)) * Decimal(str(settings.output_token_cost_per_1k))
    row_cost = (Decimal(estimated_rows) / Decimal(1000)) * Decimal(str(settings.sql_row_scan_cost_per_1k))
    total = (in_cost + out_cost + row_cost).quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP)
    return max(total, Decimal("0.000010"))


def _db_now() -> datetime:
    """SQLite (naive UTC) ve PostgreSQL (aware UTC) uyumlu zaman damgası döndürür."""
    now = datetime.now(timezone.utc)
    return now.replace(tzinfo=None) if is_sqlite else now


def refresh_budget_windows(db: Session, tenant: Tenant, agent: AgentProfile) -> None:
    """Yeni gün veya yeni ay başlamışsa harcama sayaçlarını sıfırlar."""
    now = datetime.now(timezone.utc)
    t_reset = tenant.last_monthly_reset_at
    if t_reset.tzinfo is None:
        t_reset = t_reset.replace(tzinfo=timezone.utc)
    if (now.year, now.month) > (t_reset.year, t_reset.month):
        tenant.current_month_spend_usd = Decimal("0.000000")
        tenant.last_monthly_reset_at = now

    a_reset = agent.last_daily_reset_at
    if a_reset.tzinfo is None:
        a_reset = a_reset.replace(tzinfo=timezone.utc)
    if now.date() > a_reset.date():
        agent.current_day_spend_usd = Decimal("0.000000")
        agent.last_daily_reset_at = now
        if agent.is_suspended and "budget" in (agent.suspension_reason or "").lower():
            agent.is_suspended = False
            agent.suspension_reason = None
    db.flush()


def check_rate_and_loop(db: Session, agent: AgentProfile, req_hash: str) -> Tuple[bool, str, Optional[str]]:
    """Dakikalık hız sınırı (rate-limit) ve sonsuz döngü (loop breaker) denetimi."""
    now = _db_now()
    one_min_ago = now - timedelta(seconds=60)
    recent_count = (
        db.query(func.count(AuditLog.id))
        .filter(AuditLog.agent_id == agent.id, AuditLog.created_at >= one_min_ago)
        .scalar()
        or 0
    )
    if recent_count >= agent.rate_limit_per_min:
        return False, "RATE_LIMITED", f"Rate limit exceeded ({agent.rate_limit_per_min} req/min)."

    loop_window = now - timedelta(seconds=settings.loop_detection_window_sec)
    repeat_count = (
        db.query(func.count(AuditLog.id))
        .filter(
            AuditLog.agent_id == agent.id,
            AuditLog.request_hash == req_hash,
            AuditLog.created_at >= loop_window,
        )
        .scalar()
        or 0
    )
    if repeat_count >= settings.loop_detection_max_repeats:
        agent.is_suspended = True
        agent.suspension_reason = f"Infinite loop detected ({repeat_count + 1} identical calls)."
        return False, "BLOCKED_LOOP", agent.suspension_reason

    return True, "ALLOWED", None
def _find_effective_policy(db: Session, tenant_id: str, agent_id: str) -> Optional[AccessPolicy]:
    """Önce ajana özel politikayı, yoksa kiracı genel politikasını getirir."""
    agent_policy = (
        db.query(AccessPolicy)
        .filter(AccessPolicy.tenant_id == tenant_id, AccessPolicy.agent_id == agent_id)
        .first()
    )
    if agent_policy:
        return agent_policy
    return (
        db.query(AccessPolicy)
        .filter(AccessPolicy.tenant_id == tenant_id, AccessPolicy.agent_id.is_(None))
        .first()
    )


def evaluate_and_record(db: Session, req: GateEvaluateRequest) -> GateEvaluateResponse:
    """Tüm güvenlik, hız, döngü ve bütçe kurallarını işletip AuditLog kaydı oluşturur."""
    start_ns = time.perf_counter_ns()
    t_query = db.query(Tenant).filter(Tenant.api_key_hash == hash_secret(req.tenant_api_key))
    if not is_sqlite:
        t_query = t_query.with_for_update()
    tenant = t_query.first()
    if not tenant or not tenant.is_active:
        raise ValueError("Invalid or inactive Tenant API Key.")

    a_query = db.query(AgentProfile).filter(
        AgentProfile.tenant_id == tenant.id,
        AgentProfile.agent_token_hash == hash_secret(req.agent_token),
    )
    if not is_sqlite:
        a_query = a_query.with_for_update()
    agent = a_query.first()
    if not agent:
        raise ValueError("Invalid Agent Token for this Tenant.")

    refresh_budget_windows(db, tenant, agent)
    policy = _find_effective_policy(db, tenant.id, agent.id)
    req_hash = compute_request_hash(agent.id, req.tool_name, req.payload, req.sql_query)
    sanitized = sanitize_payload(req.payload, req.sql_query)
    in_tokens = count_tokens(sanitized)
    out_tokens = req.expected_output_tokens
    est_rows = (policy.max_rows_per_query if policy else 100) if req.sql_query else 0
    est_cost = calculate_estimated_cost(in_tokens, out_tokens, est_rows)

    decision, block_reason, rewritten_sql = "ALLOWED", None, None

    if agent.is_suspended:
        decision, block_reason = "BLOCKED_SUSPENDED", agent.suspension_reason or "Agent is suspended."
    else:
        ok_flow, flow_dec, flow_msg = check_rate_and_loop(db, agent, req_hash)
        if not ok_flow:
            decision, block_reason = flow_dec, flow_msg
        else:
            ok_sec, sec_msg, rewritten_sql = evaluate_security_policy(req.tool_name, req.sql_query, policy)
            if not ok_sec:
                decision, block_reason = "BLOCKED_POLICY", sec_msg
            elif (agent.current_day_spend_usd + est_cost) > agent.daily_budget_usd:
                decision, block_reason = "BLOCKED_BUDGET", "Agent daily budget limit exceeded."
            elif (tenant.current_month_spend_usd + est_cost) > tenant.monthly_budget_usd:
                decision, block_reason = "BLOCKED_BUDGET", "Tenant monthly budget limit exceeded."

    applied_cost = est_cost if decision == "ALLOWED" else Decimal("0.000000")
    if decision == "ALLOWED":
        agent.current_day_spend_usd += applied_cost
        tenant.current_month_spend_usd += applied_cost

    latency_ms = int((time.perf_counter_ns() - start_ns) / 1_000_000)
    log_entry = AuditLog(
        correlation_id=req.correlation_id,
        tenant_id=tenant.id,
        agent_id=agent.id,
        mcp_method_type=req.mcp_method_type,
        tool_name=req.tool_name,
        request_hash=req_hash,
        sanitized_payload=sanitized,
        decision=decision,
        block_reason=block_reason,
        input_tokens=in_tokens,
        output_tokens=out_tokens,
        estimated_rows=est_rows,
        estimated_cost_usd=applied_cost,
        latency_ms=latency_ms,
    )
    db.add(log_entry)
    db.commit()
    db.refresh(log_entry)

    return GateEvaluateResponse(
        allowed=(decision == "ALLOWED"),
        decision=decision,
        block_reason=block_reason,
        estimated_cost_usd=applied_cost,
        remaining_agent_budget_usd=max(Decimal("0"), agent.daily_budget_usd - agent.current_day_spend_usd),
        remaining_tenant_budget_usd=max(Decimal("0"), tenant.monthly_budget_usd - tenant.current_month_spend_usd),
        rewritten_sql=rewritten_sql,
        audit_log_id=log_entry.id,
        correlation_id=req.correlation_id,
        latency_ms=latency_ms,
    )
