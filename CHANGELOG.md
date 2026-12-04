# Changelog

## 5.0.0
- **Multi-source import**: upload any mix of images, PDF papers and Word documents at once. Chart figures embedded
  in PDF/DOCX files are detected automatically (image-structure heuristic, no text understanding needed), named
  after the source document and figure caption, and digitized exactly like a standalone image.
- **Combined reports**: select any set of projects (single images or figures pulled from papers) and export ONE
  Excel / Word / PDF / CSV / JSON / ZIP covering all of them, instead of downloading project by project.
- **Table & text extraction** from PDF/DOCX papers (pdfplumber / python-docx), searchable in the new Smart
  Extraction page.
- **Smart Extraction**: free-text, open-ended search over a paper's text, tables and figure captions ("model
  accuracy", "algorithm names", "material property", "limitations", ...). Two selectable backends:
  - Pattern/synonym heuristic (local, always available, no download) — default.
  - Local offline LLM (GGUF via llama-cpp-python) — opt-in; `tools/download_llm_model.bat`/`.sh` fetches a small
    open-weight model (~600 MB, your own internet, one time) into `core/llm_models/`.
- 8 new automated tests (document ingestion, smart extraction, combined export) — 37 tests total.

## 4.3.1
- Fixed "cannot access local variable 't'" on Image Processing, Digitization, Mathematical and Statistical pages (local variables shadowed the translation function)
- Analysis pages tolerate deleted/split/added series; analysis is refreshed after edits
- Every page and every button exercised in fa/en/zh, light/dark, menu open/collapsed (`tests/test_dashboard_pages.py`)

## 4.3.0
- Persian: menu, buttons, toggles, selects, alerts and columns fully right-aligned (RTL)
- Dark mode: info/warning/error/success boxes, tables, progress text readable

## 4.2.0
- Dashboard shell rewritten: custom dark-navy navigation panel (collapsible ☰), gradient hero, workflow chips, KPI cards — matches the v1.2 reference design
- Navigation sits on the right in Persian and on the left in English/Chinese
- Native Streamlit header/sidebar hidden; icon-font bug ("keyboard_double…" text) fixed

## 4.1.0
- Ecme-style admin layout: clean white/dark sidebar with icon menu and soft active state
- Sidebar and whole layout switch side with language (RTL fa → right, LTR en/zh → left)
- Robust translation lookup (invisible characters ignored); every menu item translated
- Readable dark mode for all widgets; charts blend with theme

## 4.0.0 — final
- Trilingual UI (fa/en/zh) with automatic RTL/LTR
- New professional design, logo, fixed dark mode
- Author GitHub/LinkedIn links
- Chinese report section

## 1.2.0
- Five axis-number reading methods; multiple analysis methods

## 1.1.0
- Built-in OCR, per-series analysis, Excel chart fix

## 1.0.0
- Initial release
