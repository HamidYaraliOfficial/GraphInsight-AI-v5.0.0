<div align="center">

<img src="assets/logo/logo.png" width="120" alt="GraphInsight AI logo"/>

# GraphInsight AI · v5.0.0

**Scientific chart digitisation & analysis · استخراج و تحلیل علمی نمودار · 科学图表数字化与分析**

[![GitHub](https://img.shields.io/badge/GitHub-HamidYaraliOfficial-181717?logo=github)](https://github.com/HamidYaraliOfficial)
[![LinkedIn](https://img.shields.io/badge/LinkedIn-hamidyaraliofficial-0A66C2?logo=linkedin)](https://www.linkedin.com/in/hamidyaraliofficial/)
![Python](https://img.shields.io/badge/Python-3.10–3.12-3776AB?logo=python&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-dashboard-FF4B4B?logo=streamlit&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green)
![i18n](https://img.shields.io/badge/UI-فارسی%20·%20English%20·%20中文-7C3AED)

**Author / سازنده / 作者: Hamid Yarali — حمید یارعلی**

[English](README.md) · [فارسی](README_FA.md) · [中文](README_ZH.md)

</div>

## Screenshots

| Persian (RTL) | English (LTR) | Chinese (LTR) |
|---|---|---|
| ![](docs/images/overview_fa.png) | ![](docs/images/overview_en.png) | ![](docs/images/overview_zh.png) |

| Dark mode (Persian) | Dark mode (English) | Dark mode (Chinese) |
|---|---|---|
| ![](docs/images/overview_dark_fa.png) | ![](docs/images/overview_dark_en.png) | ![](docs/images/overview_dark_zh.png) |

> Previews are rendered from the real engine output and the v4 design. To capture live browser screenshots run
> `python -m tools.capture_screenshots` while the app is running.

## What's new in v5.0.0 (final)
* **Three languages – Persian, English, Chinese** with a language switcher in the sidebar; the layout switches automatically
  between **RTL** (فارسی) and **LTR** (English, 中文). Every UI string is translated (enforced by `tests/test_i18n.py`).
  Reports include English, Persian and Chinese interpretation.
* **New professional design**: glass cards, gradient hero, KPI tiles with icons, workflow stepper, gradient sidebar, new logo.
* **Dark mode fixed**: every text, input, dropdown, table, uploader, tab and chart is styled for dark backgrounds
  (charts switch to the `plotly_dark` template).
* **Author links** in the sidebar, footer, reports and README: [GitHub](https://github.com/HamidYaraliOfficial) · [LinkedIn](https://www.linkedin.com/in/hamidyaraliofficial/).
* Five number-reading methods, several analysis methods, fully automatic processing of real charts (from v1.2).
* 28 automated tests (all passing).


---

## Table of contents
1. [What it does](#1-what-it-does)
2. [Screenshots](#2-screenshots)
3. [Worked example – Force (N) chart with PAM / PAMCZ3% / PAMCZ1% / PA](#3-worked-example)
4. [Requirements](#4-requirements)
5. [Install & run on Windows](#5-windows)
6. [Install & run on Linux / macOS](#6-linux--macos)
7. [User guide](#7-user-guide) – upload · calibration · digitisation · mathematical analysis · Excel · Word
8. [Architecture & folder structure](#8-architecture)
9. [Algorithms](#9-algorithms)
10. [Validation results](#10-validation)
11. [Running the tests](#11-tests)
12. [Troubleshooting](#12-troubleshooting)
13. [Scientific & technical limitations](#13-limitations)

---

## 1. What it does

GraphInsight AI turns an **image of a chart** into **numbers you can use in research**:

| Stage | Output |
|---|---|
| Image intake | PNG, JPG, JPEG, TIFF, BMP, WEBP, SVG, PDF (page selection, vector paths, multi-file) |
| Pre-processing | denoise, contrast, brightness, de-skew, rotation, upscaling, background removal, crop |
| Structure detection | plot area, axes, frame, grid lines, ticks, multi-panel figures, secondary Y axis, legend |
| Calibration | linear / log10 / log2 / ln, reversed & non-uniform tick handling, ≥3-tick cross-check, residuals in px |
| Curve separation | colour clustering in CIE-Lab, anti-alias halo merging, grid & text suppression, dark-curve support |
| Digitisation | centre-line tracking, steep-segment handling, gap bridging, adaptive (curvature) / uniform / dense / marker modes |
| Markers & error bars | marker centroids, whisker ends (error type is **never assumed**) |
| Mathematics | 13 model families + spline + piecewise linear + custom model; R², adj-R², RMSE, MAE, MSE, MAPE, SSE, AIC, AICc, BIC, CV-RMSE, Durbin-Watson, SE & 95 % CI, bootstrap |
| Calculus | dy/dx, d²y/dx², curvature, inflections, slopes, trapezoid / Simpson integrals, cumulative ∫, area between curves |
| Statistics | descriptive stats, Pearson / Spearman / Kendall, covariance, OLS, pairwise curve comparison, intersections, ranking |
| Reliability | per-point / per-series / calibration confidence, provenance of every number, Quality Assessment, Processing Log |
| Outputs | Excel (17+ sheets, live formulas, native charts), Word, PDF, CSV, JSON (re-loadable), TXT, PNG, SVG, ZIP |

**Core principle:** everything recoverable from the image is extracted; everything that is not is
reported with its confidence and limitation. No number, unit, variable or formula is invented.
Missing axis titles are stored as *Unknown*.

## 3. Worked example

`sample_charts/pam_force_sample.png` is a **Sample Data** chart with the same structure as the evaluation figure
(Force (N) on Y, four curves **PAM, PAMCZ3%, PAMCZ1%, PA**, no X-axis title). Because the ground truth is known, the
extraction accuracy can be measured.

**Input → extracted points overlaid → reconstructed chart**

| Input | Reconstructed from extracted data |
|---|---|
| ![](sample_charts/pam_force_sample.png) | ![](docs/images/reconstructed.png) |

**Extracted results (excerpt — full tables in `sample_charts/results/`)**

| Series | x at max | Max force (N) | True max (N) | ∫F dx (trapezoid) | Initial slope | Best approximate model (AICc) | R² |
|---|---|---|---|---|---|---|---|
| PAMCZ3% | 44.82 | **521.0** | 520 | 20 394 | 34.9 | Polynomial deg 4 | 0.9947 |
| PAMCZ1% | 41.19 | **471.0** | 470 | 17 267 | 36.7 | Polynomial deg 4 | 0.9987 |
| PAM | 37.44 | **410.3** | 410 | 13 558 | 30.3 | Polynomial deg 4 | 0.9970 |
| PA | 30.05 | **330.9** | 330 | 7 872 | 21.1 | Polynomial deg 4 | 0.9941 |

The X axis has no title in the image → reported as *Unknown*; therefore the integral is in "N·(unknown x unit)".
The polynomial is an empirical description of the curve shape, not a material law (see §13).

Generated files: [Excel](sample_charts/results/pam_force_sample.xlsx) ·
[Word](sample_charts/results/pam_force_sample.docx) · [PDF](sample_charts/results/pam_force_sample.pdf) ·
[JSON](sample_charts/results/pam_force_sample.json)

| Curve fit + residuals (PAM) | First derivative (PAMCZ3%) |
|---|---|
| ![](docs/images/fit_PAM.png) | ![](docs/images/derivative_PAMCZ3_.png) |

## 4. Requirements

* Windows 10/11, Linux or macOS · 4 GB RAM (8 GB recommended)
* **Python 3.10 – 3.12** (3.11 recommended)
* Optional: **Tesseract OCR** for automatic reading of tick numbers, titles and legend text.
  Without it everything works with manual tick entry.

## 5. Windows

1. Install Python 3.11 from python.org — tick **"Add python.exe to PATH"**.
2. Unzip `GraphInsight-AI.zip`.
3. Double-click **`install.bat`** (first time only; creates `venv` and installs packages).
4. Double-click **`run.bat`** → open **http://127.0.0.1:8501**.

`run.bat` checks Python and the virtual environment, re-installs packages only when `requirements.txt` changed,
shows readable errors and keeps the window open on failure.

Optional OCR: install Tesseract from <https://github.com/UB-Mannheim/tesseract/wiki>; if it is not on PATH set
`TESSERACT_CMD` (see `.env.example`).

## 6. Linux / macOS

```bash
unzip GraphInsight-AI.zip && cd GraphInsight-AI
chmod +x install.sh run.sh
./install.sh        # first time
./run.sh            # every time → http://127.0.0.1:8501
```
Optional OCR: `sudo apt install tesseract-ocr` / `brew install tesseract`.
Manual start: `venv/bin/python -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501`.

## 7. User guide

### 7.1 Uploading images
*New Analysis* → drag & drop one or more files. For PDFs choose pages; vector PDFs/SVGs are read from their drawing
paths (exact coordinates). Choose sampling mode and pre-processing in *Extraction settings*, then **Start automatic
analysis**. Each image becomes its own project.

### 7.2 Calibration (most important step)
*Image Processing → Axis calibration*. Detected tick pixels are pre-filled; type the real value of each tick
(at least 2 per axis, **3+ recommended** — the RMS / max residual in pixels shows whether ticks and scale type are
consistent; an inconsistent tick is reported and excluded automatically). Choose the scale (auto, linear, log10, log2, ln)
and, if present, the secondary Y axis. With OCR installed values are proposed automatically and marked with confidence.
If the plot area was detected wrongly, edit its pixel box and re-run extraction.

### 7.3 Point extraction
*Chart Digitization*:
* rename / recolour series, assign them to Y or Y2, hide them;
* **add a series by picking its colour** (for same-colour or missed curves) and limit it to an x-pixel range (start/end of curve);
* split joined curves; remove outliers (Hampel filter);
* edit X/Y, add or delete points (they become *manual* with full provenance);
* resample: *adaptive* (dense where curvature is high), *uniform* (N points), *all columns*, *markers only*;
* **Undo / Redo** for every change.

Point status is always shown: **marker** (real marker), **reconstructed** (sampled from the line — not an original
measurement), **interpolated** (gap bridge), **manual**, **vector**.

### 7.4 Mathematical analysis
Select model families → **Run**. For every series you get the ranked model table, LaTeX / plain / Python / Excel forms
of each equation, parameters with SE and 95 % CI, residual plots, derivatives, integrals over any interval, extrema,
inflections, plateaus, plus a custom-model fitter (`a*x**n/(b**n+x**n)` …). Model selection uses AICc with a parsimony
rule and cross-validation to avoid over-fitting.

### 7.5 Excel export
Sheets: `Overview, Original_Metadata, Axis_Calibration, Extracted_Data, Series_1 … Series_N (dynamic), Curve_Fitting,
Model_Parameters, Statistical_Analysis, Derivatives, Integrals, Intersections, Error_Analysis, Confidence,
Processing_Log`. Series sheets contain **live Excel formulas** (slope, trapezoid area, cumulative area, best-fit ŷ that
references parameter cells, residual), auto-filters, frozen panes and native Excel charts.

### 7.6 Word export
Title page, image specs, chart info, calibration table, quality assessment, verification overlay, reconstructed chart,
point tables, model tables, equations, fit plots, derivatives, statistics, comparison, bilingual interpretation,
provenance and limitations. Fully editable DOCX.

Other exports: PDF, per-series and combined CSV, JSON (load it back in *Reports*), TXT summary, PNG/SVG figures,
everything in one ZIP. Whole projects (with images) can be exported/imported as ZIP in *Project History*.

## 8. Architecture

```
GraphInsight-AI/
├── app.py                  Streamlit entry (sidebar navigation, theme)
├── config/                 settings, constants (provenance labels, caveats), logging
├── core/                   Chart Digitization Engine (UI-independent)
│   ├── image_loader.py     validated loading of all formats
│   ├── pdf_processor.py    page render, embedded images, vector paths (PDF/SVG)
│   ├── image_preprocessor.py
│   ├── plot_area_detector.py  axes, frame, grid, panels
│   ├── axis_detector.py    ticks + OCR (optional)
│   ├── axis_calibration.py linear/log, validation
│   ├── chart_detector.py   chart-type classifier + confidence
│   ├── curve_detector.py   colour segmentation (CIE-Lab)
│   ├── legend_detector.py  legend samples + label OCR
│   ├── curve_digitizer.py  centre-line tracing, sampling, markers, error bars
│   ├── confidence_estimator.py, coordinate_transform.py, pipeline.py
├── analysis/               Mathematical Analysis Engine
│   ├── curve_fitting.py    13 models, LM solver, metrics, CV, spline, piecewise, custom
│   ├── model_selection.py, derivative_analysis.py, integral_analysis.py
│   ├── statistical_analysis.py, correlation_analysis.py, intersection_analysis.py
│   ├── uncertainty_analysis.py, mathematical_analysis.py, scientific_interpretation.py
├── exporters/              excel, word, pdf, csv, json, chart (png/svg), zip
├── dashboard/              10 pages + components (state, ui/css, plots)
├── models/                 chart_types, data_models (Project/Series/DataPoint/AxisCalibration), analysis_models
├── storage/                SQLite database, project manager (ZIP import/export), undo/redo history
├── tools/                  make_samples.py (Sample Data), validate.py (accuracy metrics)
├── sample_charts/          sample images, ground truth JSON, validation_results.json, results/
├── tests/                  pytest suite
├── docs/images/            README images
└── run.bat · run.sh · install.bat · install.sh · requirements.txt · README.md · README_FA.md · LICENSE
```

Processing logic never imports Streamlit; every engine function is testable and usable from Python:

```python
from core.image_loader import load_path
from core.pipeline import analyze_image
from core.axis_calibration import calibrate
from analysis.mathematical_analysis import analyze_project
from exporters.excel_exporter import build_excel
from models.data_models import Project

img = load_path("sample_charts/pam_force_sample.png")[0]
p = Project(name="pam")
analyze_image(img.rgb, p)
tx, ty = p.ticks["pixels"]["x"], sorted(p.ticks["pixels"]["y"], reverse=True)
p.calib_x = calibrate("x", list(zip(tx, range(0, 61, 10))))
p.calib_y = calibrate("y", list(zip(ty, range(0, 601, 100))))
p.recompute_values()
analyze_project(p)
open("pam.xlsx", "wb").write(build_excel(p))
```

## 9. Algorithms

* **Plot area** – projection of dark low-saturation pixels with an adaptive (Otsu) threshold and gap bridging; longest
  bottom horizontal / left vertical runs = axes; frame detection; multi-panel via connected long-line components.
* **Ticks** – short perpendicular runs adjacent to axis lines, spacing regularisation.
* **Calibration** – least-squares `T(v)=a·px+b` with `T` = identity or log; residuals in pixels; robust exclusion of a
  bad tick; confidence from tick count, residuals and OCR confidence.
* **Curve separation** – structural (axes/grid) and text masks removed; colour modes found in quantised RGB, merged in
  CIE-Lab (ΔE threshold); halos merged by chromatic direction + spatial adjacency; speckle clusters rejected.
* **Centre-line** – column runs; tracking with slope prediction for crossings; steep runs sampled vertically; gaps ≤
  25 px bridged and flagged *interpolated*.
* **Sampling** – Ramer–Douglas–Peucker with tolerance + maximum spacing (adaptive), arc-length uniform, or dense.
* **Markers** – morphological opening removes lines/whiskers, then compact-blob test; error bars by vertical whisker
  scanning.
* **Fitting** – OLS on centred/scaled design for polynomials; Levenberg–Marquardt (SciPy when present, built-in
  otherwise) with multiple starts; covariance → SE and t-based 95 % CI; interleaved k-fold CV; AICc + parsimony rule;
  moving-block bootstrap.
* **Calculus** – uniform resampling + light smoothing + 2nd-order central differences; trapezoid and Simpson.

## 10. Validation

`python -m tools.validate` (results stored in `sample_charts/validation_results.json`). Errors are relative to the axis
range; *coordinate error* = median distance to the true curve in normalised plot coordinates.

| Sample | Series | MAE (% of Y range) | Coord. error (%) | Coverage | Calib. RMS x / y (px) |
|---|---|---|---|---|---|
| pam_force_sample | PAM / PAMCZ3% / PAMCZ1% / PA | 0.17 / 0.27 / 0.27 / 0.18 | 0.14 – 0.17 | 0.98 – 1.00 | 0.48 / 0.60 |
| low_quality_pam (JPEG+noise+blur) | PAM / PAMCZ3% / PAMCZ1% / PA | 0.24 / 0.36 / 0.46 / 0.38 | 0.16 – 0.19 | 0.55 – 0.99 | 0.73 / 0.60 |
| linear_single | line | 0.19 | 0.22 | 1.00 | 0.43 / 0.46 |
| exponential_grid | exp | 0.22 | 0.21 | 1.00 | 0.45 / 0.63 |
| log_axis (log10 Y) | log | 0.24 (in decades) | 0.22 | 1.00 | 0.49 / 0.57 |
| close_curves | s1 / s2 | 0.19 / 0.20 | 0.19 / 0.20 | 1.00 | 0.51 / 0.14 |
| markers_errorbars | 8 markers | 0.05 | 0.07 | – | 0.47 / 0.14 |

Markers: **precision 1.00, recall 1.00**, error-bar half-length MAE 0.025. Multi-panel: 2/2 panels detected; dual-axis:
both series separated (right axis calibrated separately). In the low-quality case the overlapping PAMCZ1%/PAMCZ3%
section reduces coverage of one series — this is flagged as a warning and can be fixed with *Add series by colour*.

## 11. Tests

```bash
venv/bin/python -m pytest          # Windows: venv\Scripts\python -m pytest
venv/bin/python -m tools.validate  # accuracy report
```
23 tests: labelling, file validation, plot area, panels, de-skew, calibration (linear/log/inverted/bad tick),
digitisation accuracy on all samples, markers/error bars, provenance, fitting (exact, exponential, parsimony,
equation rendering), statistics, calculus, intersections, all exporters, SQLite storage, undo/redo, ZIP round-trip.

## 12. Troubleshooting

| Problem | Solution |
|---|---|
| `Python was not found` | Install Python 3.11 with *Add to PATH*, reopen the terminal |
| pip install fails | check internet/proxy; on Windows install the *VC++ Redistributable*; run `install.bat` again |
| Port 8501 busy | `streamlit run app.py --server.port 8502` |
| OCR disabled | install Tesseract or set `TESSERACT_CMD`; manual ticks work anyway |
| No / wrong series found | lower *colour sensitivity ΔE*, disable grid removal, or *Add series by colour* |
| Wrong plot area | edit the pixel box in *Image Processing* and re-run |
| Large residual in calibration | a tick value is wrong or the scale is logarithmic — check the table |
| PDF not accepted | `pip install pymupdf` |
| Details of any error | `logs/graphinsight.log` and the project *Processing Log* |

## 13. Limitations

1. Raster digitisation precision is bounded by resolution, line width and calibration (typically 0.1–0.5 % of axis range on clean images).
2. Points sampled from a drawn line are **reconstructions**, not the original measurements; they are serially correlated,
   so p-values on them are not evidence about the experiment (the software states this next to every test).
3. A fitted equation is an **empirical approximation** in the extracted range, not the physical law of the phenomenon.
4. Hidden, overlapping or legend-covered parts cannot be recovered; they are reported as gaps or warnings.
5. Error-bar type (SD/SE/CI) is never inferred; titles, units and labels absent from the image are reported as unknown.
6. 3-D, polar, ternary, Sankey and similar charts are recognised/selectable but require manual calibration and point entry.
7. OCR quality depends on Tesseract and image quality; OCR values are always marked with their confidence.

---
<div align="center">

**GraphInsight AI** — © 2026 **Hamid Yarali (حمید یارعلی)** — MIT License

</div>


## Changelog 1.1
* Built-in numeric/label reader: axis ticks, legend names and axis titles are read **without Tesseract** (verified by progression check).
* Fixed Excel error *Chart1 must contain at least one data series* for uncalibrated projects.
* No empty / NaN X,Y: calibration is automatic; uncalibrated exports show a clear warning.
* Independent analysis for each curve: `Analysis_N` sheets, per-series Word/CSV/figures (`per_series_analysis.zip`) and the new **Per-series analysis** dashboard page.
* Professional dashboard: workflow stepper, quality gauge, active-project panel, improved styling.
* Real user chart (`sample_charts/pam_force_user.jpg`) added as regression test.


## Changelog 1.2.0 (final)
* **Five methods to read axis numbers** (selectable in *New Analysis → settings* and as buttons in *Image Processing*):
  built-in reader (no install), Tesseract OCR, EasyOCR (optional), tick-geometry only, manual entry. `auto` tries them in order;
  every result must pass a progression check before calibration.
* **Several analysis methods**: model-selection criterion (AICc, BIC, CV-RMSE, adjusted R², RMSE) and derivative method
  (central differences, Savitzky–Golay local polynomial, spline) with adjustable smoothing.
* New dashboard design (gradient sidebar, workflow stepper, KPI cards, per-series page). README screenshots now match the code.
* Real chart `sample_charts/pam_force_user.jpg` is processed **fully automatically** (ticks 0–0.8 mm / 0–40 N, legend names,
  axis titles); results in `sample_charts/results/user_pam/`.

| Real chart: extracted points overlay | Reconstructed |
|---|---|
| ![](docs/images/overview_dark_zh.png) | ![](docs/images/user_reconstructed.png) |


---
<div align="center">© 2026 <b>Hamid Yarali (حمید یارعلی)</b> · <a href="https://github.com/HamidYaraliOfficial">GitHub</a> · <a href="https://www.linkedin.com/in/hamidyaraliofficial/">LinkedIn</a></div>


## New in 5.0.0: multi-source import, combined reports & smart extraction

* **Multi-source import** (`🧩 Multi-source Import`): drop any mix of chart images, PDF papers and Word documents.
  Every embedded figure in a PDF/DOCX is scanned and scored for how chart-like it is (long straight axis lines,
  a handful of distinct colours, low photographic texture); the ones that look like charts are shown for your
  confirmation, then digitized and named after the source paper and figure caption (e.g.
  `Smith2023_Figure_1_Force-displacement_curve`).
* **Combined reports** (`📦 Combined Report`): pick any set of projects — standalone images or figures pulled from
  papers — and build ONE Excel / Word / PDF / CSV / JSON / ZIP covering all of them (a `Master_Overview` sheet plus
  one data/fit section per project), instead of exporting each project separately.
* **Smart Extraction** (`🔎 Smart Extraction`): give one or more PDF/Word papers and describe, in your own words,
  what you are looking for — a metric, an algorithm name, a material property, a limitation, anything that can
  appear in a paper. Two selectable methods:
  - **Pattern / synonym (local)** — default, no download, matches your request against a builtin concept
    dictionary (metrics, methods, datasets, materials, significance, features, limitations, comparisons) plus your
    own words, scored by keyword overlap, nearby numbers/units and heading context.
  - **Local LLM (offline)** — run `tools/download_llm_model.bat` (Windows) or `tools/download_llm_model.sh`
    (Linux/macOS) once, with your own internet connection, to fetch a small open-weight GGUF model (~600 MB) into
    `core/llm_models/`, then `pip install llama-cpp-python`. Everything then runs 100% offline, no API key, no
    per-request cost. The dashboard automatically falls back to the pattern method if no model is installed.
