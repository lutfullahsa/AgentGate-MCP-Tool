from decimal import Decimal
from datetime import datetime
from typing import Optional, List, Dict, Any
from pydantic import BaseModel, Field, ConfigDict


class TenantCreate(BaseModel):
    name: str = Field(..., min_length=2, max_length=120)
    plan_tier: str = Field(default="starter")
    monthly_budget_usd: Decimal = Field(default=Decimal("200.00"), gt=0)
    external_tenant_ref: Optional[str] = None


class TenantResponse(BaseModel):
    id: str
    name: str
    key_prefix: str
    raw_api_key: Optional[str] = None
    plan_tier: str
    monthly_budget_usd: Decimal
    current_month_spend_usd: Decimal
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AgentCreate(BaseModel):
    tenant_id: str
    agent_name: str = Field(..., min_length=2, max_length=100)
    framework: str = Field(default="claude-desktop")
    daily_budget_usd: Decimal = Field(default=Decimal("10.00"), gt=0)
    rate_limit_per_min: int = Field(default=60, ge=1, le=5000)


class AgentResponse(BaseModel):
    id: str
    tenant_id: str
    agent_name: str
    token_prefix: str
    raw_agent_token: Optional[str] = None
    framework: str
    daily_budget_usd: Decimal
    current_day_spend_usd: Decimal
    rate_limit_per_min: int
    is_suspended: bool
    suspension_reason: Optional[str] = None
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class PolicyCreate(BaseModel):
    tenant_id: str
    agent_id: Optional[str] = None
    allowed_tools: List[str] = Field(default_factory=lambda: ["run_sql_query", "get_schema"])
    blocked_tables: List[str] = Field(default_factory=lambda: ["users_secrets", "payroll"])
    allowed_sql_ops: List[str] = Field(default_factory=lambda: ["SELECT"])
    max_rows_per_query: int = Field(default=1000, ge=1, le=100000)
    require_where_clause: bool = Field(default=True)


class PolicyResponse(BaseModel):
    id: str
    tenant_id: str
    agent_id: Optional[str]
    allowed_tools: List[str]
    blocked_tables: List[str]
    allowed_sql_ops: List[str]
    max_rows_per_query: int
    require_where_clause: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class GateEvaluateRequest(BaseModel):
    tenant_api_key: str
    agent_token: str
    tool_name: str
    mcp_method_type: str = Field(default="tool")
    payload: Dict[str, Any] = Field(default_factory=dict)
    sql_query: Optional[str] = None
    expected_output_tokens: int = Field(default=150, ge=0, le=128000)
    correlation_id: Optional[str] = None


class GateEvaluateResponse(BaseModel):
    allowed: bool
    decision: str
    block_reason: Optional[str] = None
    estimated_cost_usd: Decimal
    remaining_agent_budget_usd: Decimal
    remaining_tenant_budget_usd: Decimal
    rewritten_sql: Optional[str] = None
    audit_log_id: str
    correlation_id: Optional[str] = None
    latency_ms: int = 0
