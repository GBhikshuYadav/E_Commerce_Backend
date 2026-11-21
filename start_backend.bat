@echo off
cd /d "%~dp0"
echo ========================================================
echo   Starting ShopSphere FastAPI Backend inside .venv
echo   URL: http://localhost:8000
echo   Docs: http://localhost:8000/api/v1/docs
echo ========================================================
".venv\Scripts\python.exe" -m uvicorn app.main:app --reload --port 8000
pause

