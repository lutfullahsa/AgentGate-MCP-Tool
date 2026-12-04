# 🛡️ AgentGate — Multi-Tenant MCP Security & FinOps Gateway

[English](#english) | [Türkçe](#türkçe)

> **60-Second Video Walkthrough:** `[https://www.loom.com/share/24cbfd060edc431c91cc93834f5d1ed2]`

---

<a name="english"></a>
## 🇬🇧 English Overview

**AgentGate** is an enterprise-grade, multi-tenant **Model Context Protocol (MCP) Security & FinOps Gateway** designed to sit between autonomous AI agents (Claude Desktop, Cursor, Copilot, AWS Bedrock Agents) and sensitive enterprise databases or APIs.

It prevents runaway AI agent loops, enforces real-time token/row budget limits, and blocks unauthorized SQL operations using deterministic **Abstract Syntax Tree (AST)** inspection before any query reaches your production data warehouse.

### 🏗️ System Architecture

```mermaid
flowchart LR
    Agent[🤖 AI Agent / MCP Client] -->|MCP Tool / API Call| Gate[🛡️ AgentGate Gateway]
    subgraph Security & FinOps Engine
        Gate --> Auth[🔑 HMAC-SHA256 Tenant & Agent Auth]
        Auth --> Loop[🔁 Rate Limit & Loop Circuit Breaker]
        Loop --> AST[🔍 sqlglot SQL AST Firewall]
        AST --> Budget[💰 tiktoken Cost & Budget Guard]
    end
    Budget -->|ALLOWED + Rewritten SQL| DB[(🗄️ Target Database / Warehouse)]
    Budget -->|BLOCKED / ALLOWED| Audit[(📜 Immutable Audit Log)]
    Audit --> UI[📊 Bilingual FinOps Control Center]
```

### ✨ Core Capabilities
* **SQL AST Firewall (`sqlglot`):** Blocks destructive statements (`DROP`, `DELETE`, `UPDATE`), prevents access to restricted tables (`payroll`, `users_secrets`) even inside CTEs/subqueries, enforces `WHERE` clauses, and injects safe `LIMIT` caps.
* **Infinite Loop Circuit Breaker:** Detects repetitive identical agent calls within a configurable time window (`LOOP_DETECTION_WINDOW_SEC`) and automatically suspends runaway agents (`BLOCKED_LOOP`).
* **Real-Time FinOps Token Governance:** Calculates input/output token and row-scan costs with `Decimal(12,6)` precision, enforcing daily agent and monthly tenant spending caps.
* **One-Click Full-Stack Launch:** Double-click `Start_AgentGate.bat` (Windows) or `start_agentgate.command` (macOS/Linux) to launch both the FastAPI backend and Streamlit dashboard automatically.
* **AegisData-Core Ready:** Isolated PostgreSQL schema support (`agentgate`) and `correlation_id` tracing for seamless integration into larger enterprise data suites.

### 🚀 Quick Start (One-Click or Docker)
1. **One-Click Button:** Double-click **`Start_AgentGate.bat`** (Windows) or **`start_agentgate.command`** (macOS/Linux). The browser opens automatically at `http://localhost:8501`.
2. **Docker Compose:**
   ```bash
   docker compose up -d --build
   ```
3. **Run Automated Tests:**
   ```bash
   pytest -v
   ```
# 🛡️ AgentGate — Multi-Tenant MCP Security & FinOps Gateway

[English](#english) | [Türkçe](#türkçe)

> **60-Second Video Walkthrough:** `[https://www.loom.com/share/24cbfd060edc431c91cc93834f5d1ed2]`

---

<a name="english"></a>
## 🇬🇧 English Overview

**AgentGate** is an enterprise-grade, multi-tenant **Model Context Protocol (MCP) Security & FinOps Gateway** designed to sit between autonomous AI agents (Claude Desktop, Cursor, Copilot, AWS Bedrock Agents) and sensitive enterprise databases or APIs.

It prevents runaway AI agent loops, enforces real-time token/row budget limits, and blocks unauthorized SQL operations using deterministic **Abstract Syntax Tree (AST)** inspection before any query reaches your production data warehouse.

### 🏗️ System Architecture

```mermaid
flowchart LR
    Agent[🤖 AI Agent / MCP Client] -->|MCP Tool / API Call| Gate[🛡️ AgentGate Gateway]
    subgraph Security & FinOps Engine
        Gate --> Auth[🔑 HMAC-SHA256 Tenant & Agent Auth]
        Auth --> Loop[🔁 Rate Limit & Loop Circuit Breaker]
        Loop --> AST[🔍 sqlglot SQL AST Firewall]
        AST --> Budget[💰 tiktoken Cost & Budget Guard]
    end
    Budget -->|ALLOWED + Rewritten SQL| DB[(🗄️ Target Database / Warehouse)]
    Budget -->|BLOCKED / ALLOWED| Audit[(📜 Immutable Audit Log)]
    Audit --> UI[📊 Bilingual FinOps Control Center]
```

### ✨ Core Capabilities
* **SQL AST Firewall (`sqlglot`):** Blocks destructive statements (`DROP`, `DELETE`, `UPDATE`), prevents access to restricted tables (`payroll`, `users_secrets`) even inside CTEs/subqueries, enforces `WHERE` clauses, and injects safe `LIMIT` caps.
* **Infinite Loop Circuit Breaker:** Detects repetitive identical agent calls within a configurable time window (`LOOP_DETECTION_WINDOW_SEC`) and automatically suspends runaway agents (`BLOCKED_LOOP`).
* **Real-Time FinOps Token Governance:** Calculates input/output token and row-scan costs with `Decimal(12,6)` precision, enforcing daily agent and monthly tenant spending caps.
* **One-Click Full-Stack Launch:** Double-click `Start_AgentGate.bat` (Windows) or `start_agentgate.command` (macOS/Linux) to launch both the FastAPI backend and Streamlit dashboard automatically.
* **AegisData-Core Ready:** Isolated PostgreSQL schema support (`agentgate`) and `correlation_id` tracing for seamless integration into larger enterprise data suites.

### 🚀 Quick Start (One-Click or Docker)
1. **One-Click Button:** Double-click **`Start_AgentGate.bat`** (Windows) or **`start_agentgate.command`** (macOS/Linux). The browser opens automatically at `http://localhost:8501`.
2. **Docker Compose:**
   ```bash
   docker compose up -d --build
   ```
3. **Run Automated Tests:**
   ```bash
   pytest -v
   ```
