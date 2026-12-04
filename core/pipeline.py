"""End-to-end Chart Digitization Engine. UI-independent; every step is logged into the
Project. Supports cancellation and progress callbacks."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from config.constants import (SOURCE_IMAGE, SOURCE_INTERP, SOURCE_VECTOR, STATUS_INTERPOLATED, STATUS_MARKER,
                              STATUS_RECONSTRUCTED, STATUS_VECTOR)
from config.logging_config import get_logger
from core import axis_calibration as ac
from core import axis_detector as ad
from core import chart_detector, curve_detector as cd, curve_digitizer as dg, legend_detector as lg
from core.confidence_estimator import point_confidence, quality_assessment, series_confidence
from core.axis_calibration import calibration_confidence
from core.image_preprocessor import PreprocessOptions, preprocess, quality_metrics
from core.plot_area_detector import dark_mask, detect_grid_lines, detect_panels, detect_plot_area
from models.data_models import DataPoint, Project, Series

log = get_logger("pipeline")


class Cancelled(Exception):
    pass


@dataclass
class ExtractionOptions:
    mode: str = "adaptive"        # adaptive | uniform | all | markers
    n_points: int = 200
    spacing_px: float | None = None
    tol_px: float = 0.75
    max_spacing_px: float = 20.0
    min_pixels: int = 40
    merge_de: float = 22.0
    include_dark_curves: bool = True
    remove_grid: bool = True
    detect_markers: bool = True
    detect_error_bars: bool = True
    max_gap_px: int = 25
    ocr_method: str = "auto"      # auto | tesseract | easyocr | builtin | spacing | manual
    preprocess: PreprocessOptions = field(default_factory=PreprocessOptions)


def _progress(cb, frac, msg):
    if cb:
        if cb(frac, msg) is False:
            raise Cancelled(msg)


def analyze_image(rgb: np.ndarray, project: Project, opt: ExtractionOptions | None = None,
                  progress=None, manual_area: dict | None = None, panel_index: int | None = None,
                  vector_paths: list | None = None) -> dict:
    """Run the complete pipeline on an RGB image and fill the project. Returns the
    working state (processed image, masks) for visualisation."""
    opt = opt or ExtractionOptions()
    state: dict = {}
    _progress(progress, 0.02, "Pre-processing / پیش‌پردازش")
    pre = preprocess(rgb, opt.preprocess)
    img = pre.rgb
    state["processed"] = img
    project.settings["preprocess_steps"] = pre.steps
    project.settings["preprocess_scale"] = pre.scale
    project.add_log("preprocess", "; ".join(pre.steps) or "no changes")
    iq = quality_metrics(img)
    project.image_meta["quality"] = iq

    _progress(progress, 0.1, "Panel / plot-area detection / تشخیص محدوده نمودار")
    panels = detect_panels(img)
    state["panels"] = panels
    project.settings["panels"] = panels
    if len(panels) > 1:
        project.add_log("panels", f"{len(panels)} panels detected; analysing panel {panel_index or 1}")
    if panel_index is not None and len(panels) > 1:
        x0, y0, x1, y1 = panels[panel_index]["bbox"]
        work = img.copy()
        mask = np.ones(img.shape[:2], bool); mask[y0:y1 + 1, x0:x1 + 1] = False
        work[mask] = 255
        img_for_area = work
    else:
        img_for_area = img
    area = manual_area or detect_plot_area(img_for_area)
    if manual_area:
        area = {**detect_plot_area(img_for_area), **manual_area, "method": "manual", "confidence": 1.0}
    project.plot_area = {k: v for k, v in area.items() if k not in ("h_lines", "v_lines")}
    project.add_log("plot_area", f"bbox=({area['x0']},{area['y0']})-({area['x1']},{area['y1']}) "
                                 f"method={area['method']} conf={area['confidence']}")
    grid = detect_grid_lines(img_for_area, area) if opt.remove_grid else {"h": [], "v": []}
    state["grid"] = grid
    project.add_log("grid", f"{len(grid['h'])} horizontal / {len(grid['v'])} vertical grid lines")

    _progress(progress, 0.2, "Ticks & OCR / تیک‌ها و OCR")
    ticks = ad.detect_ticks(img_for_area, area)
    project.ticks = {"pixels": ticks}
    project.add_log("ticks", f"x ticks: {len(ticks['x'])}, y ticks: {len(ticks['y'])}, y2 ticks: {len(ticks['y2'])}")
    from core import number_readers
    ocr = number_readers.read_ticks(img_for_area, area, ticks, opt.ocr_method, project)
    project.chart.ocr_used = any(len(ocr.get(a) or []) >= 2 for a in ("x", "y"))
    from core import builtin_ocr
    if not project.chart.ocr_used:
        project.add_log("ticks", f"major ticks (for manual values): x {[round(t, 1) for t in ticks['major']['x']]}, "
                                 f"y {[round(t, 1) for t in ticks['major']['y']]}")
        project.add_log("ocr", "Tesseract not available — manual tick entry required. " + ocr["ocr"].get("help", ""), "warning")
    titles = ad.ocr_titles(img_for_area, area) if ocr["ocr"].get("available") else {}
    for key in ("title", "x_label", "y_label"):
        if titles.get(key) and not getattr(project.chart, key):
            setattr(project.chart, key, titles[key])
            project.add_log("ocr", f"{key} read by OCR: '{titles[key]}' (verify)")
    if not project.chart.x_label or not project.chart.y_label:
        try:
            bt = builtin_ocr.read_titles(img_for_area, area)
            for key in ("x_label", "y_label"):
                conf = bt[key[0] + "_conf"]
                if bt[key] and not getattr(project.chart, key) and conf >= 0.35:
                    setattr(project.chart, key, bt[key])
                    project.add_log("ocr", f"{key} read by built-in reader: '{bt[key]}' (conf {conf:.2f}, verify)")
        except Exception as e:  # noqa: BLE001
            project.add_log("ocr", f"title reading failed: {e}", "warning")
    project.chart.x_label, xu = ad.split_unit(project.chart.x_label)
    project.chart.y_label, yu = ad.split_unit(project.chart.y_label)
    project.chart.x_unit = project.chart.x_unit or xu
    project.chart.y_unit = project.chart.y_unit or yu

    # auto calibration (only if user has not calibrated already)
    ocr_conf = []
    for axis, attr in (("x", "calib_x"), ("y", "calib_y"), ("y2", "calib_y2")):
        cal = getattr(project, attr)
        if cal.ready and cal.source == "manual":
            continue
        auto = ac.auto_calibrate(ocr[axis], axis, min_conf=0.0)
        if auto:
            setattr(project, attr, auto)
            ocr_conf += [r[2] for r in auto.ref_points if len(r) > 2]
            project.add_log("calibration", f"{axis}: auto from OCR, scale={auto.scale}, rms={auto.error_px:.2f}px")
        elif axis != "y2":
            project.add_log("calibration", f"{axis}: automatic calibration not possible — enter tick values manually", "warning")
    project.chart.ocr_details = {"score": float(np.mean(ocr_conf)) if ocr_conf else 0.0}

    _progress(progress, 0.35, "Colour segmentation / تفکیک رنگ منحنی‌ها")
    clusters = cd.find_color_clusters(img_for_area, area, grid, min_pixels=opt.min_pixels, merge_de=opt.merge_de,
                                      include_dark=opt.include_dark_curves)
    project.add_log("segmentation", f"{len(clusters)} colour clusters: " + ", ".join(f"{c.hex}({c.count}px)" for c in clusters))

    _progress(progress, 0.45, "Chart-type detection / تشخیص نوع نمودار")
    ctype = chart_detector.classify(img_for_area, area, clusters, panels, ticks,
                                    " ".join(filter(None, [project.chart.title, project.chart.x_label, project.chart.y_label])))
    if project.chart.chart_type_source != "manual":
        project.chart.chart_type = ctype["type"]
        project.chart.chart_type_confidence = ctype["confidence"]
        project.chart.chart_type_alternatives = ctype["alternatives"]
    project.add_log("chart_type", f"{ctype['type']} (conf {ctype['confidence']}); alternatives {ctype['alternatives']}")

    _progress(progress, 0.5, "Digitising curves / استخراج منحنی‌ها")
    old = {s.color: s for s in project.series}
    project.series = []
    masks = {}
    dark = dark_mask(img_for_area)
    for ci, c in enumerate(clusters):
        _progress(progress, 0.5 + 0.35 * ci / max(1, len(clusters)), f"Series {ci + 1}/{len(clusters)}")
        m = c.mask.copy()
        thick = cd.line_thickness(m)
        samples = lg.find_legend_samples(m, area, thick)
        name, name_conf, legend_bbox = None, 0.0, None
        if samples:
            s0 = samples[0]
            legend_bbox = s0["bbox"]
            name, name_conf = lg.read_legend_label(img_for_area, s0["bbox"])
            if not name:
                bx0, by0, bx1, by1 = s0["bbox"]; cy = (by0 + by1) // 2
                name, name_conf = builtin_ocr.read_text_line(img_for_area, (bx1 + 3, cy - 18, bx1 + 300, cy + 18))
                if name and name_conf < 0.3:
                    name = None
            m &= ~lg.legend_exclusion_mask(m.shape, samples, pad=2)
        m = dg.keep_main_components(m)
        if m.sum() < opt.min_pixels:
            continue
        span = np.flatnonzero(m.any(axis=0))
        if c.is_dark and (len(span) < 0.06 * (area["x1"] - area["x0"] + 1) or m.sum() < 3 * opt.min_pixels):
            project.add_log("digitize", f"Dark cluster {c.hex} ({int(m.sum())}px, {len(span)} cols) rejected as text/label/noise")
            continue
        thick = cd.line_thickness(m) or thick
        s = Series(name=name or f"Series {len(project.series) + 1}", color=c.hex, pixel_count=int(m.sum()),
                   line_thickness=round(thick, 2), legend_bbox=legend_bbox,
                   name_source="ocr" if name else "auto", kind="dark" if c.is_dark else "line")
        if name and name_conf < 0.6:
            s.warnings.append(f"Legend label OCR confidence {name_conf:.2f}")
        prev = old.get(c.hex)
        if prev and prev.name_source == "manual":
            s.name, s.name_source = prev.name, "manual"
        trace = dg.trace_centerline(m, thick, max_gap=opt.max_gap_px)
        s.trace = [[round(v, 3) if isinstance(v, float) and np.isfinite(v) else v for v in r] for r in trace]
        ambig = sum(1 for r in trace if r[3] == dg.AMBIG)
        n_tr = sum(1 for r in trace if r[3] >= 0)
        if n_tr and ambig / n_tr > 0.15:
            s.warnings.append(f"{100 * ambig / n_tr:.0f}% of columns ambiguous (overlap/crossing) — review")
        gaps = sum(1 for r in trace if r[3] == dg.GAP)
        if gaps:
            s.warnings.append(f"{gaps} px-columns bridged by interpolation (gaps)")
        if opt.detect_markers:
            s.markers = dg.detect_markers(m, thick)
        masks[s.id] = m
        project.series.append(s)
        project.add_log("digitize", f"{s.name}: color {s.color}, {s.pixel_count}px, thickness {thick:.1f}px, "
                                    f"trace {n_tr} cols, markers {len(s.markers)}")
    state["masks"] = masks
    state["clusters"] = clusters
    resample_all(project, opt, state)
    if vector_paths:
        apply_vector_paths(project, vector_paths, area)
    _progress(progress, 0.92, "Quality assessment / ارزیابی کیفیت")
    coverage = {}
    W_ = area["x1"] - area["x0"] + 1
    for s in project.series:
        xs = [r[0] for r in s.trace if r[3] >= 0 and r[3] != dg.GAP]
        coverage[s.id] = {"coverage": round(len(set(int(x) for x in xs)) / max(1, W_), 3),
                          "x_px_range": [min(xs), max(xs)] if xs else None}
    project.analysis["coverage"] = coverage
    project.quality = quality_assessment(project, iq)
    project.status = "digitized" if project.calibrated else "needs_calibration"
    project.touch()
    _progress(progress, 1.0, "Done / پایان")
    return state


def resample_series(project: Project, s: Series, opt: ExtractionOptions, mask=None, dark=None) -> None:
    """(Re)build s.points from s.trace / s.markers according to sampling mode."""
    manual = [p for p in s.points if p.status == "manual"]
    cal_conf = (calibration_confidence(project.calib_x) + calibration_confidence(project.calib_for(s))) / 2
    pts: list[DataPoint] = []
    if opt.mode == "markers" and s.markers:
        mks = sorted(s.markers, key=lambda m: m[0])
        errs = dg.detect_error_bars(mks, mask, dark, s.line_thickness) if (opt.detect_error_bars and mask is not None) else [None] * len(mks)
        for mk, er in zip(mks, errs):
            p = DataPoint(px=float(mk[0]), py=float(mk[1]), status=STATUS_MARKER, method="marker blob centroid",
                          source=SOURCE_IMAGE, confidence=round(mk[4] * (0.4 + 0.6 * cal_conf), 3))
            if er and er[2] > 0:
                p.err_px_top, p.err_px_bottom = er[0], er[1]
            pts.append(p)
    else:
        rows = dg.sample_trace(s.trace, mode=("adaptive" if opt.mode == "markers" else opt.mode), n_points=opt.n_points,
                               spacing_px=opt.spacing_px, tol_px=opt.tol_px, max_spacing_px=opt.max_spacing_px)
        for r in rows:
            if r[3] == -1 or not np.isfinite(r[0]):
                continue
            gap = r[3] == dg.GAP
            pts.append(DataPoint(px=float(r[0]), py=float(r[1]),
                                 status=STATUS_INTERPOLATED if gap else STATUS_RECONSTRUCTED,
                                 source=SOURCE_INTERP if gap else SOURCE_IMAGE,
                                 method=("linear gap bridge" if gap else
                                         {0: "column centre-line", 1: "tracked centre-line (ambiguous column)",
                                          2: "steep-segment sampling"}.get(int(r[3]), "centre-line")),
                                 confidence=point_confidence(r[3], r[2], s.line_thickness, cal_conf)))
    s.points = sorted(pts + manual, key=lambda p: (p.px if p.px is not None else 0))
    for p in s.points:
        p.series, p.color = s.name, s.color


def resample_all(project: Project, opt: ExtractionOptions, state: dict | None = None) -> None:
    state = state or {}
    masks = state.get("masks", {})
    dark = None
    if "processed" in state:
        dark = dark_mask(state["processed"])
    for s in project.series:
        resample_series(project, s, opt, masks.get(s.id), dark)
        if opt.mode == "markers" and not s.markers:
            s.warnings.append("No markers found — fell back to dense line sampling")
    project.recompute_values()
    for s in project.series:
        cov = project.analysis.get("coverage", {}).get(s.id, {}).get("coverage", 0.8)
        s.confidence = series_confidence(s.points, cov, s.warnings)
    project.settings["extraction"] = {k: v for k, v in vars(opt).items() if k != "preprocess"}
    project.add_log("sampling", f"mode={opt.mode}, total points={project.total_points()}")


def apply_vector_paths(project: Project, paths: list, area: dict) -> None:
    """Replace raster traces by exact vector coordinates when a path matches a series colour."""
    from core.curve_detector import rgb_to_lab
    for s in project.series:
        sl = rgb_to_lab(np.array([int(s.color[i:i + 2], 16) for i in (1, 3, 5)], float)[None])[0]
        best, bd = None, 1e9
        for p in paths:
            try:
                c = p["color"]
                rgb = [int(c[i:i + 2], 16) for i in (1, 3, 5)]
            except (ValueError, TypeError, IndexError):
                continue
            d = np.linalg.norm(rgb_to_lab(np.array(rgb, float)[None])[0] - sl)
            inside = np.mean([(area["x0"] - 3 <= x <= area["x1"] + 3 and area["y0"] - 3 <= y <= area["y1"] + 3) for x, y in p["points"]])
            if d < 15 and inside > 0.8 and len(p["points"]) > (len(best["points"]) if best else 0):
                best, bd = p, d
        if best:
            s.points = [DataPoint(px=float(x), py=float(y), status=STATUS_VECTOR, source=SOURCE_VECTOR,
                                  method="PDF/SVG vector path vertex", confidence=0.98) for x, y in best["points"]]
            project.add_log("vector", f"{s.name}: {len(best['points'])} exact vector vertices used")
    project.recompute_values()


def add_series_by_color(rgb: np.ndarray, project: Project, color_hex: str, tol_de: float = 25.0, name: str | None = None,
                        opt: ExtractionOptions | None = None, x_px_range=None) -> Series:
    """Manual series creation from a user-picked colour (for same-colour/ambiguous cases)."""
    opt = opt or ExtractionOptions()
    area = project.plot_area
    if not area:
        raise ValueError("Plot area not defined")
    rgbv = [int(color_hex[i:i + 2], 16) for i in (1, 3, 5)]
    grid = detect_grid_lines(rgb, area) if opt.remove_grid else None
    m = cd.mask_for_color(rgb, area, rgbv, tol_de, grid)
    if x_px_range:
        m[:, :int(x_px_range[0])] = False; m[:, int(x_px_range[1]) + 1:] = False
    m = dg.keep_main_components(m)
    if m.sum() < 10:
        raise ValueError("No pixels of this colour found in the plot area — increase tolerance or pick another colour")
    thick = cd.line_thickness(m)
    s = Series(name=name or f"Series {len(project.series) + 1}", color=color_hex, pixel_count=int(m.sum()),
               line_thickness=round(thick, 2), name_source="manual" if name else "auto")
    s.trace = [[round(v, 3) if isinstance(v, float) and np.isfinite(v) else v for v in r]
               for r in dg.trace_centerline(m, thick, max_gap=opt.max_gap_px, x_range=x_px_range)]
    s.markers = dg.detect_markers(m, thick) if opt.detect_markers else []
    project.series.append(s)
    resample_series(project, s, opt, m, dark_mask(rgb))
    project.recompute_values()
    project.add_log("manual", f"Series '{s.name}' added from picked colour {color_hex} (ΔE≤{tol_de}), {s.pixel_count}px")
    return s


def split_series_at(project: Project, sid: str, x_px: float, new_name: str | None = None) -> Series:
    """Split a series in two at a pixel x (separating overlapping/joined curves)."""
    s = project.series_by_id(sid)
    a = [p for p in s.points if (p.px or 0) <= x_px]
    b = [p for p in s.points if (p.px or 0) > x_px]
    s.points = a
    t = Series(name=new_name or f"{s.name} (b)", color=s.color, line_thickness=s.line_thickness, points=b,
               trace=[r for r in s.trace if r[0] == r[0] and r[0] > x_px], name_source="manual")
    s.trace = [r for r in s.trace if not (r[0] == r[0] and r[0] > x_px)]
    project.series.insert(project.series.index(s) + 1, t)
    project.recompute_values()
    project.add_log("manual", f"Series '{s.name}' split at pixel x={x_px:.1f}")
    return t
