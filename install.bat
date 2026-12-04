@echo off
setlocal EnableExtensions EnableDelayedExpansion
chcp 65001 >nul
title GraphInsight AI - Installer
cd /d "%~dp0"
echo ==========================================================
echo   GraphInsight AI - Installation  ^|  Hamid Yarali
echo ==========================================================

set "PY="
where py >nul 2>&1 && (py -3.11 -c "import sys" >nul 2>&1 && set "PY=py -3.11")
if not defined PY (where py >nul 2>&1 && set "PY=py -3")
if not defined PY (where python >nul 2>&1 && set "PY=python")
if not defined PY (
  echo [ERROR] Python was not found.
  echo         Install Python 3.11 from https://www.python.org/downloads/
  echo         and tick "Add python.exe to PATH" during setup.
  goto :fail
)
for /f "tokens=*" %%v in ('%PY% -c "import sys;print('%%d.%%d'%%sys.version_info[:2])"') do set "PYV=%%v"
echo [OK] Python %PYV% found  (%PY%)
%PY% -c "import sys;sys.exit(0 if (3,10)<=sys.version_info[:2]<=(3,12) else 1)"
if errorlevel 1 (
  echo [ERROR] Python %PYV% is not supported. Please use Python 3.10, 3.11 or 3.12.
  goto :fail
)

if not exist "venv\Scripts\python.exe" (
  echo [..] Creating virtual environment venv ...
  %PY% -m venv venv || (echo [ERROR] Could not create venv. & goto :fail)
)
set "VPY=%~dp0venv\Scripts\python.exe"
echo [..] Upgrading pip ...
"%VPY%" -m pip install --upgrade pip >nul
echo [..] Installing dependencies (this can take several minutes the first time) ...
"%VPY%" -m pip install -r requirements.txt
if errorlevel 1 (
  echo.
  echo [ERROR] Dependency installation failed.
  echo   - Check your internet connection / proxy.
  echo   - Make sure "Microsoft Visual C++ Redistributable" is installed.
  echo   - Try again: install.bat
  goto :fail
)
"%VPY%" -c "import hashlib,pathlib;print(hashlib.sha256(pathlib.Path('requirements.txt').read_bytes()).hexdigest())" > venv\.deps_ok
echo [..] Generating sample charts ...
"%VPY%" -m tools.make_samples >nul 2>&1
where tesseract >nul 2>&1
if errorlevel 1 (
  echo.
  echo [INFO] Tesseract OCR not found - automatic reading of axis numbers is disabled.
  echo        Optional: https://github.com/UB-Mannheim/tesseract/wiki
  echo        Manual tick entry works without OCR.
) else (
  echo [OK] Tesseract OCR found.
)
echo.
echo [DONE] Installation finished. Run run.bat to start GraphInsight AI.
pause
exit /b 0
:fail
echo.
echo Installation did not complete. See messages above.
pause
exit /b 1
