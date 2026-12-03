import hashlib
import hmac
import secrets
import json
import re
from typing import Tuple, Optional, Dict, Any
import sqlglot
from sqlglot import exp
from app.config import settings
from app.models import AccessPolicy

JSON_SENSITIVE_RE = re.compile(
    r'("?(?:password|secret|token|api_key|credit_card|ssn)"?\s*:\s*)"[^"]*"',
    re.IGNORECASE,
)
SQL_SENSITIVE_RE = re.compile(
    r"(\b(?:password|secret|token|api_key|ssn)\b\s*=\s*)'[^']*'",
    re.IGNORECASE,
)


def generate_secure_key(prefix: str) -> Tuple[str, str, str]:
    """Ham anahtar, ilk 10 karakterlik ön ek ve SHA-256 hash üretir."""
    raw_secret = f"{prefix}_{secrets.token_urlsafe(32)}"
    return raw_secret, raw_secret[:10], hash_secret(raw_secret)


def hash_secret(raw_secret: str) -> str:
    """API anahtarlarını salt ile HMAC-SHA256 özetine dönüştürür."""
    return hmac.new(
        settings.api_key_salt.encode("utf-8"),
        raw_secret.encode("utf-8"),
        hashlib.sha256,
    ).hexdigest()


def compute_request_hash(agent_id: str, tool_name: str, payload: Dict[str, Any], sql_query: Optional[str]) -> str:
    """Sonsuz döngü (agent loop) tespiti için deterministik istek özeti üretir."""
    normalized_sql = " ".join((sql_query or "").strip().lower().split())
    canonical = json.dumps(
        {"agent_id": agent_id, "tool": tool_name, "payload": payload, "sql": normalized_sql},
        sort_keys=True,
    )
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def sanitize_payload(payload: Dict[str, Any], sql_query: Optional[str]) -> str:
    """AuditLog kaydı öncesi JSON ve SQL içindeki hassas verileri maskeler."""
    masked_sql = SQL_SENSITIVE_RE.sub(r"\1'***REDACTED***'", sql_query) if sql_query else None
    raw_str = json.dumps({"payload": payload, "sql_query": masked_sql}, ensure_ascii=False)
    return JSON_SENSITIVE_RE.sub(r'\1"***REDACTED***"', raw_str)[:4000]


def validate_sql_ast(sql_query: str, policy: AccessPolicy) -> Tuple[bool, Optional[str], Optional[str]]:
    """sqlglot ile tüm CTE, JOIN ve alt sorguları denetler; güvenli LIMIT uygular."""
    try:
        parsed_list = sqlglot.parse(sql_query)
    except Exception as exc:
        return False, f"SQL syntax parse error: {exc}", None

    if not parsed_list or len(parsed_list) > 1 or parsed_list[0] is None:
        return False, "Multiple or empty SQL statements are blocked for security.", None

    expression = parsed_list[0]
    op_name = expression.key.upper()
    allowed_ops = [op.upper() for op in (policy.allowed_sql_ops or ["SELECT"])]

    if op_name not in allowed_ops:
        return False, f"SQL operation '{op_name}' is not permitted by policy.", None

    cte_names = {cte.alias_or_name.lower() for cte in expression.find_all(exp.CTE)}
    blocked_tables = {t.lower() for t in (policy.blocked_tables or [])}
    for table in expression.find_all(exp.Table):
        t_name = table.name.lower()
        if t_name and t_name not in cte_names and t_name in blocked_tables:
            return False, f"Access to restricted table '{table.name}' is blocked.", None

    if isinstance(expression, exp.Select):
        if policy.require_where_clause and not expression.args.get("where"):
            return False, "Full table scan blocked: WHERE clause is required by policy.", None

        max_rows = policy.max_rows_per_query or 1000
        existing_limit = expression.args.get("limit")
        if existing_limit is None:
            expression = expression.limit(max_rows)
        else:
            limit_expr = existing_limit.expression
            if isinstance(limit_expr, exp.Literal) and limit_expr.is_int:
                if int(limit_expr.this) > max_rows:
                    expression = expression.limit(max_rows)
            else:
                expression = expression.limit(max_rows)

    return True, None, expression.sql()


def evaluate_security_policy(
    tool_name: str,
    sql_query: Optional[str],
    policy: Optional[AccessPolicy],
) -> Tuple[bool, Optional[str], Optional[str]]:
    """Zero-Trust erişim politikası ve SQL güvenlik denetimi."""
    if policy is None:
        return False, "Zero-Trust Policy Violation: No active AccessPolicy found for agent.", None

    allowed_tools = policy.allowed_tools or []
    if "*" not in allowed_tools and tool_name not in allowed_tools:
        return False, f"Tool '{tool_name}' is not whitelisted in agent AccessPolicy.", None

    if sql_query:
        return validate_sql_ast(sql_query, policy)

    return True, None, None
