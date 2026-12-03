#!/usr/bin/env bash
cd "$(dirname "$0")"
echo "Starting AgentGate MCP Security & FinOps Gateway..."

if command -v docker >/dev/null 2>&1 && docker info >/dev/null 2>&1; then
    docker compose up -d --build
    sleep 5
    (open "http://localhost:8501" || xdg-open "http://localhost:8501") >/dev/null 2>&1
    echo "AgentGate is running at http://localhost:8501"
else
    [ -f ".venv/bin/activate" ] && source .venv/bin/activate
    python3 -m uvicorn app.main:app --host 127.0.0.1 --port 8000 &
    sleep 3
    (open "http://localhost:8501" || xdg-open "http://localhost:8501") >/dev/null 2>&1
    python3 -m streamlit run dashboard/app.py --server.port 8501
fi
