import uuid
from decimal import Decimal
from datetime import datetime, timezone
from typing import Optional, List
from sqlalchemy import (
    String,
    Numeric,
    Integer,
    Boolean,
    DateTime,
    ForeignKey,
    Text,
    JSON,
    Index,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.database import Base


def generate_uuid() -> str:
    return str(uuid.uuid4())


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class Tenant(Base):
    """Müşteri / Şirket bazlı izolasyon ve genel FinOps bütçe sınırları."""
    __tablename__ = "tenants"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    external_tenant_ref: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    key_prefix: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    api_key_hash: Mapped[str] = mapped_column(String(128), unique=True, index=True, nullable=False)
    plan_tier: Mapped[str] = mapped_column(String(50), default="starter")
    monthly_budget_usd: Mapped[Decimal] = mapped_column(Numeric(12, 6), default=Decimal("200.000000"))
    current_month_spend_usd: Mapped[Decimal] = mapped_column(Numeric(12, 6), default=Decimal("0.000000"))
    last_monthly_reset_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    agents: Mapped[List["AgentProfile"]] = relationship(
        "AgentProfile", back_populates="tenant", cascade="all, delete-orphan"
    )
    policies: Mapped[List["AccessPolicy"]] = relationship(
        "AccessPolicy", back_populates="tenant", cascade="all, delete-orphan"
    )
    audit_logs: Mapped[List["AuditLog"]] = relationship(
        "AuditLog", back_populates="tenant", cascade="all, delete-orphan"
    )


class AgentProfile(Base):
    """Claude, Cursor, Copilot veya özel otonom botların kimlik ve kota profili."""
    __tablename__ = "agent_profiles"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), nullable=False, index=True)
    agent_name: Mapped[str] = mapped_column(String(100), nullable=False)
    token_prefix: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    agent_token_hash: Mapped[str] = mapped_column(String(128), unique=True, index=True, nullable=False)
    framework: Mapped[str] = mapped_column(String(50), default="claude-desktop")
    daily_budget_usd: Mapped[Decimal] = mapped_column(Numeric(12, 6), default=Decimal("10.000000"))
    current_day_spend_usd: Mapped[Decimal] = mapped_column(Numeric(12, 6), default=Decimal("0.000000"))
    last_daily_reset_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    rate_limit_per_min: Mapped[int] = mapped_column(Integer, default=60)
    is_suspended: Mapped[bool] = mapped_column(Boolean, default=False)
    suspension_reason: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    tenant: Mapped["Tenant"] = relationship("Tenant", back_populates="agents")
    audit_logs: Mapped[List["AuditLog"]] = relationship("AuditLog", back_populates="agent")
class AccessPolicy(Base):
    """Zero-Trust araç (MCP Tool) ve SQL tablo/komut bazlı erişim yetki matrisi."""
    __tablename__ = "access_policies"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), nullable=False, index=True)
    agent_id: Mapped[Optional[str]] = mapped_column(
        String(36), ForeignKey("agent_profiles.id"), nullable=True, index=True
    )
    allowed_tools: Mapped[list] = mapped_column(JSON, default=list)
    blocked_tables: Mapped[list] = mapped_column(JSON, default=list)
    allowed_sql_ops: Mapped[list] = mapped_column(JSON, default=lambda: ["SELECT"])
    max_rows_per_query: Mapped[int] = mapped_column(Integer, default=1000)
    require_where_clause: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    tenant: Mapped["Tenant"] = relationship("Tenant", back_populates="policies")


class AuditLog(Base):
    """Her MCP araç çağrısı ve SQL sorgusu için değişmez FinOps & Güvenlik denetim kaydı."""
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=generate_uuid)
    correlation_id: Mapped[Optional[str]] = mapped_column(String(64), index=True, nullable=True)
    tenant_id: Mapped[str] = mapped_column(String(36), ForeignKey("tenants.id"), nullable=False)
    agent_id: Mapped[str] = mapped_column(String(36), ForeignKey("agent_profiles.id"), nullable=False)
    mcp_method_type: Mapped[str] = mapped_column(String(30), default="tool")
    tool_name: Mapped[str] = mapped_column(String(100), nullable=False)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    sanitized_payload: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    decision: Mapped[str] = mapped_column(String(30), nullable=False)
    block_reason: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)
    estimated_rows: Mapped[int] = mapped_column(Integer, default=0)
    estimated_cost_usd: Mapped[Decimal] = mapped_column(Numeric(12, 6), default=Decimal("0.000000"))
    latency_ms: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)

    tenant: Mapped["Tenant"] = relationship("Tenant", back_populates="audit_logs")
    agent: Mapped["AgentProfile"] = relationship("AgentProfile", back_populates="audit_logs")

    __table_args__ = (
        Index("ix_audit_tenant_created", "tenant_id", "created_at"),
        Index("ix_audit_loop_detection", "agent_id", "request_hash", "created_at"),
    )
