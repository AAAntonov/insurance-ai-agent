@echo off
setlocal
cd /d "%~dp0backend"
if not exist .venv (
  echo Create venv: python -m venv .venv
  echo Then: .venv\Scripts\pip install -r requirements.txt -r requirements-dev.txt
  exit /b 1
)
call .venv\Scripts\activate.bat
set DEMO_MODE=true
set ROUTER_MOCK_MODE=true
set RETRIEVAL_MOCK_MODE=true
set ANSWER_MOCK_MODE=true
set CITATION_MOCK_MODE=true
set QUALITY_MOCK_MODE=true
set KNOWLEDGE_MOCK_MODE=true
python -m uvicorn app.main:app --reload --reload-exclude "data/*" --reload-exclude "runtime/*" --reload-exclude "logs/*" --port 8000
