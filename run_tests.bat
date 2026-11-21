@echo off
cd /d "%~dp0"
echo ========================================================
echo   Running ShopSphere Pytest Suite inside .venv
echo ========================================================
".venv\Scripts\pytest.exe" -v
pause

