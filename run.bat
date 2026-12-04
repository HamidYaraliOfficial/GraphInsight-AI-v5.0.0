@echo off
setlocal EnableExtensions EnableDelayedExpansion
chcp 65001 >nul
title GraphInsight AI
cd /d "%~dp0"
echo ==========================================================
echo   GraphInsight AI  ^|  Hamid Yarali
echo ==========================================================
set "VPY=%~dp0venv\Scripts\python.exe"
if not exist "%VPY%" (
  echo [..] First run: installing ...
  call "%~dp0install.bat"
  if errorlevel 1 goto :fail
)
rem Re-install only when requirements.txt changed
for /f "tokens=*" %%h in ('"%VPY%" -c "import hashlib,pathlib;print(hashlib.sha256(pathlib.Path('requirements.txt').read_bytes()).hexdigest())"') do set "H=%%h"
set "OLD="
if exist venv\.deps_ok set /p OLD=<venv\.deps_ok
if not "!H!"=="!OLD!" (
  echo [..] requirements.txt changed - updating dependencies ...
  "%VPY%" -m pip install -r requirements.txt || goto :depfail
  echo !H!> venv\.deps_ok
)
"%VPY%" -c "import streamlit, numpy, PIL, xlsxwriter, docx, reportlab" 2>nul || goto :depfail
echo.
echo   Open in your browser:  http://127.0.0.1:8501
echo   Press Ctrl+C in this window to stop.
echo.
"%VPY%" -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501 --browser.gatherUsageStats false
if errorlevel 1 goto :fail
exit /b 0
:depfail
echo [ERROR] Required packages are missing or broken. Run install.bat again.
:fail
echo.
echo GraphInsight AI stopped with an error. Details: logs\graphinsight.log
pause
exit /b 1
