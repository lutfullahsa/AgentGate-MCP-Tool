@echo off
title AgentGate MCP Security & FinOps Gateway Launcher
echo ============================================================
echo   Starting AgentGate MCP Security & FinOps Gateway...
echo ============================================================

where docker >nul 2>nul
if %errorlevel% equ 0 (
    docker info >nul 2>nul
    if %errorlevel% equ 0 (
        echo [OK] Docker detected. Building and starting containers...
        docker compose up -d --build
        echo Waiting for services to become healthy...
        timeout /t 5 /nobreak >nul
        start "" "http://localhost:8501"
        echo [READY] Frontend opened at http://localhost:8501
        pause
        exit /b 0
    )
)

echo [INFO] Docker is not running. Starting in Local Python Mode...
if exist ".venv\Scripts\activate.bat" (
    call .venv\Scripts\activate.bat
)
start "AgentGate-API" cmd /c "python -m uvicorn app.main:app --host 127.0.0.1 --port 8000"
timeout /t 3 /nobreak >nul
start "" "http://localhost:8501"
python -m streamlit run dashboard/app.py --server.port 8501
