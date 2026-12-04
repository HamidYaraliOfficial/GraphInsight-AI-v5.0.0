#!/usr/bin/env bash
# GraphInsight AI — download a small offline GGUF model for Smart Extraction (optional)
set -u
cd "$(dirname "$(readlink -f "$0" 2>/dev/null || python3 -c 'import os,sys;print(os.path.realpath(sys.argv[1]))' "$0")")/.."
echo "=========================================================="
echo "  GraphInsight AI - Optional offline LLM for Smart Extraction"
echo "=========================================================="
echo "Downloads ONE small open-weight GGUF model (~600-900 MB) for fully"
echo "OFFLINE smart extraction of article text (no API, no key)."
echo "Needs your own internet connection; runs once."
DEST="core/llm_models"; mkdir -p "$DEST"
URL="https://huggingface.co/Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/qwen2.5-0.5b-instruct-q4_k_m.gguf"
OUT="$DEST/qwen2.5-0.5b-instruct-q4_k_m.gguf"
if [ -f "$OUT" ]; then
  echo "[OK] Model already present: $OUT"
else
  echo "[..] Downloading model ..."
  if command -v curl >/dev/null 2>&1; then curl -L "$URL" -o "$OUT"
  elif command -v wget >/dev/null 2>&1; then wget -O "$OUT" "$URL"
  else echo "[ERROR] Need curl or wget installed."; exit 1; fi
fi
[ -f "$OUT" ] || { echo "[ERROR] Download failed. Get it manually from: $URL  and save as: $OUT"; exit 1; }
PY=venv/bin/python; [ -x "$PY" ] || PY=python3
echo "[..] Installing llama-cpp-python (CPU build) ..."
"$PY" -m pip install llama-cpp-python || echo "[WARN] install failed; heuristic method still works. Retry: pip install llama-cpp-python"
echo "[DONE] In the dashboard, choose 'Local LLM' as the extraction method."
