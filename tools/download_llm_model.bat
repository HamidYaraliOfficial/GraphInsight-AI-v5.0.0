@echo off
setlocal EnableExtensions EnableDelayedExpansion
chcp 65001 >nul
title GraphInsight AI - Download local LLM model
cd /d "%~dp0\.."
echo ==========================================================
echo   GraphInsight AI - Optional offline LLM for Smart Extraction
echo ==========================================================
echo This downloads ONE small, open-weight GGUF model (about 600-900 MB)
echo for fully OFFLINE smart extraction of article text (no API, no key).
echo Needs your own internet connection; runs once.
echo.
set "DEST=core\llm_models"
if not exist "%DEST%" mkdir "%DEST%"
set "URL=https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/qwen2.5-0.5b-instruct-q4_k_m.gguf"
set "OUT=%DEST%\qwen2.5-0.5b-instruct-q4_k_m.gguf"
if exist "%OUT%" (
  echo [OK] Model already present: %OUT%
  goto :pip
)
echo [..] Downloading model (this can take a few minutes) ...
where curl >nul 2>&1 && (curl -L "%URL%" -o "%OUT%") || (
  echo [..] curl not found, trying PowerShell ...
  powershell -Command "Invoke-WebRequest -Uri '%URL%' -OutFile '%OUT%'"
)
if not exist "%OUT%" (
  echo [ERROR] Download failed. Check your internet connection and retry.
  echo         You can also download the file manually from:
  echo         %URL%
  echo         and save it as: %OUT%
  pause
  exit /b 1
)
echo [OK] Model saved to %OUT%
:pip
echo [..] Installing llama-cpp-python (CPU build) ...
if exist "venv\Scripts\python.exe" (set "PY=venv\Scripts\python.exe") else (set "PY=python")
"%PY%" -m pip install llama-cpp-python
if errorlevel 1 (
  echo [WARN] llama-cpp-python installation failed. The heuristic (no-LLM) method still works.
  echo        You can retry later with: pip install llama-cpp-python
) else (
  echo [DONE] Local LLM ready. In the dashboard, choose "Local LLM" as the extraction method.
)
pause
