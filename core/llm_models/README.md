Place a GGUF model file here (e.g. `qwen2.5-0.5b-instruct-q4_k_m.gguf`) to enable the offline 'Local LLM' smart-extraction method.

Run `tools/download_llm_model.bat` (Windows) or `tools/download_llm_model.sh` (Linux/macOS) once with your own internet connection to fetch a suitable small open-weight model automatically, then `pip install llama-cpp-python`.

Without a model here, Smart Extraction still works using the built-in heuristic (pattern + synonym) method — no download required.
