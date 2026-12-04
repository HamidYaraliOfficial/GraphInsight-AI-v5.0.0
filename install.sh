#!/usr/bin/env bash
# GraphInsight AI installer (Linux / macOS) — Hamid Yarali
set -u
cd "$(dirname "$(readlink -f "$0" 2>/dev/null || python3 -c 'import os,sys;print(os.path.realpath(sys.argv[1]))' "$0")")" || exit 1
red(){ printf "\033[31m%s\033[0m\n" "$*"; }; grn(){ printf "\033[32m%s\033[0m\n" "$*"; }; ylw(){ printf "\033[33m%s\033[0m\n" "$*"; }
echo "=========================================================="
echo "  GraphInsight AI - Installation"
echo "=========================================================="
PY=""
for c in python3.11 python3.12 python3.10 python3 python; do
  if command -v "$c" >/dev/null 2>&1 && "$c" -c 'import sys;sys.exit(0 if (3,10)<=sys.version_info[:2]<=(3,12) else 1)' 2>/dev/null; then PY="$c"; break; fi
done
if [ -z "$PY" ]; then
  red "[ERROR] Python 3.10-3.12 not found."
  echo "  Ubuntu/Debian: sudo apt install python3.11 python3.11-venv"
  echo "  macOS:         brew install python@3.11"
  exit 1
fi
grn "[OK] $($PY --version) ($PY)"
if [ ! -x venv/bin/python ]; then
  echo "[..] Creating virtual environment ..."
  "$PY" -m venv venv || { red "[ERROR] venv creation failed (Debian/Ubuntu: sudo apt install python3-venv)"; exit 1; }
fi
venv/bin/python -m pip install --upgrade pip >/dev/null
echo "[..] Installing dependencies ..."
if ! venv/bin/python -m pip install -r requirements.txt; then
  red "[ERROR] Dependency installation failed. Check internet/proxy and retry ./install.sh"; exit 1
fi
venv/bin/python -c "import hashlib,pathlib;print(hashlib.sha256(pathlib.Path('requirements.txt').read_bytes()).hexdigest())" > venv/.deps_ok
venv/bin/python -m tools.make_samples >/dev/null 2>&1 || true
chmod +x run.sh install.sh 2>/dev/null || true
if command -v tesseract >/dev/null 2>&1; then grn "[OK] Tesseract OCR found"; else
  ylw "[INFO] Tesseract OCR not found (optional). Ubuntu: sudo apt install tesseract-ocr | macOS: brew install tesseract"
  ylw "       Manual tick entry works without OCR."
fi
grn "[DONE] Run ./run.sh to start GraphInsight AI."
