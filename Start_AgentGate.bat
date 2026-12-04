@echo off
cd /d "%~dp0"
title AgentGate MCP Security and FinOps Gateway Launcher
echo ============================================================
echo   Starting AgentGate MCP Security and FinOps Gateway...
echo ============================================================

if exist ".venv\Scripts\python.exe" (
    set "PY_EXE=.venv\Scripts\python.exe"
) else (
    set "PY_EXE=python"
)

echo [1/2] Starting FastAPI Gateway on http://127.0.0.1:8000 ...
start "AgentGate-Backend-API" cmd /k ""%PY_EXE%" -m uvicorn app.main:app --host 127.0.0.1 --port 8000"

timeout /t 3 /nobreak >nul

echo [2/2] Starting Streamlit Dashboard on http://localhost:8501 ...
"%PY_EXE%" -m streamlit run dashboard/app.py --server.port 8501 --server.address 127.0.0.1
pause
