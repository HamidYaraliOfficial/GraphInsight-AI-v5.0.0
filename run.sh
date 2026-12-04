#!/usr/bin/env bash
# GraphInsight AI launcher (Linux / macOS) — Hamid Yarali
set -u
SELF="$(readlink -f "$0" 2>/dev/null || python3 -c 'import os,sys;print(os.path.realpath(sys.argv[1]))' "$0")"
cd "$(dirname "$SELF")" || exit 1
red(){ printf "\033[31m%s\033[0m\n" "$*"; }; grn(){ printf "\033[32m%s\033[0m\n" "$*"; }
[ -x install.sh ] || chmod +x install.sh 2>/dev/null || { red "Cannot set execute permission: run 'chmod +x run.sh install.sh'"; }
if [ ! -w . ]; then red "[ERROR] No write permission in $(pwd) (needed for data/ and logs/)."; exit 1; fi
if [ ! -x venv/bin/python ]; then
  echo "[..] First run: installing ..."
  bash ./install.sh || { red "[ERROR] Installation failed."; exit 1; }
fi
H=$(venv/bin/python -c "import hashlib,pathlib;print(hashlib.sha256(pathlib.Path('requirements.txt').read_bytes()).hexdigest())")
if [ "$H" != "$(cat venv/.deps_ok 2>/dev/null)" ]; then
  echo "[..] requirements.txt changed - updating ..."
  venv/bin/python -m pip install -r requirements.txt || { red "[ERROR] update failed"; exit 1; }
  echo "$H" > venv/.deps_ok
fi
venv/bin/python -c "import streamlit, numpy, PIL, xlsxwriter, docx, reportlab" 2>/dev/null || { red "[ERROR] Packages broken. Run ./install.sh"; exit 1; }
grn "  Open: http://127.0.0.1:8501   (Ctrl+C to stop)"
exec venv/bin/python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501 --browser.gatherUsageStats false
