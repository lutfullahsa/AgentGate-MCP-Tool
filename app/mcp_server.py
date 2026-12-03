import os
import json
import sqlite3
from typing import Optional
from mcp.server.fastmcp import FastMCP
from app.database import SessionLocal, init_db
from app.schemas import GateEvaluateRequest
from app.finops_engine import evaluate_and_record, count_tokens

mcp = FastMCP("AgentGate-MCP-Security-Gateway")


def _resolve_credentials(tenant_api_key: Optional[str], agent_token: Optional[str]) -> tuple[str, str]:
    t_key = tenant_api_key or os.getenv("AGENTGATE_TENANT_KEY", "")
    a_tok = agent_token or os.getenv("AGENTGATE_AGENT_TOKEN", "")
    return t_key, a_tok


def _seed_demo_warehouse() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute("CREATE TABLE sales_orders (id INTEGER PRIMARY KEY, region TEXT, amount REAL, status TEXT)")
    cur.executemany(
        "INSERT INTO sales_orders (region, amount, status) VALUES (?, ?, ?)",
        [("EMEA", 12500.50, "completed"), ("NA", 34200.00, "completed"), ("TR", 8900.75, "pending")],
    )
    conn.commit()
    return conn


@mcp.tool()
def run_guarded_sql_query(
    sql_query: str,
    tenant_api_key: Optional[str] = None,
    agent_token: Optional[str] = None,
) -> dict:
    """Executes a read-only SQL query after AgentGate FinOps, Loop-Breaker, and AST security checks."""
    init_db()
    t_key, a_tok = _resolve_credentials(tenant_api_key, agent_token)
    db = SessionLocal()
    try:
        gate_req = GateEvaluateRequest(
            tenant_api_key=t_key,
            agent_token=a_tok,
            tool_name="run_sql_query",
            mcp_method_type="tool",
            sql_query=sql_query,
        )
        decision = evaluate_and_record(db, gate_req)
        if not decision.allowed:
            return {
                "status": "BLOCKED",
                "decision": decision.decision,
                "reason": decision.block_reason,
                "audit_log_id": decision.audit_log_id,
            }

        conn = _seed_demo_warehouse()
        safe_sql = decision.rewritten_sql or sql_query
        try:
            rows = [dict(row) for row in conn.execute(safe_sql).fetchall()]
        except sqlite3.Error:
            return {"status": "ERROR", "reason": "Query execution failed on target warehouse."}
        finally:
            conn.close()

        actual_out_tokens = count_tokens(json.dumps(rows))
        return {
            "status": "ALLOWED",
            "executed_sql": safe_sql,
            "row_count": len(rows),
            "rows": rows,
            "actual_output_tokens": actual_out_tokens,
            "cost_usd": str(decision.estimated_cost_usd),
            "remaining_agent_budget_usd": str(decision.remaining_agent_budget_usd),
        }
    finally:
        db.close()


@mcp.tool()
def get_safe_table_schema(
    table_name: str,
    tenant_api_key: Optional[str] = None,
    agent_token: Optional[str] = None,
) -> dict:
    """Returns authorized table schema metadata after AgentGate policy verification."""
    init_db()
    t_key, a_tok = _resolve_credentials(tenant_api_key, agent_token)
    db = SessionLocal()
    try:
        probe_sql = f"SELECT 1 FROM {table_name} WHERE 1=0"
        gate_req = GateEvaluateRequest(
            tenant_api_key=t_key,
            agent_token=a_tok,
            tool_name="get_schema",
            mcp_method_type="tool",
            payload={"table_name": table_name},
            sql_query=probe_sql,
        )
        decision = evaluate_and_record(db, gate_req)
        if not decision.allowed:
            return {"status": "BLOCKED", "decision": decision.decision, "reason": decision.block_reason}

        schemas = {"sales_orders": ["id INTEGER", "region TEXT", "amount REAL", "status TEXT"]}
        return {
            "status": "ALLOWED",
            "table_name": table_name,
            "columns": schemas.get(table_name.lower(), []),
            "cost_usd": str(decision.estimated_cost_usd),
        }
    finally:
        db.close()


if __name__ == "__main__":
    mcp.run()
