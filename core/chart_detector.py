"""Rule-based chart-type classifier from structural features. Returns ranked candidates
with confidence; when confidence is low the UI asks the user to choose manually."""
from __future__ import annotations

import numpy as np

from core._compat import component_stats, label_components


def classify(rgb: np.ndarray, area: dict, clusters: list, panels: list, ticks: dict, chart_text: str = "") -> dict:
    feats = {"n_panels": len(panels), "has_axes": area.get("x_axis_y") is not None and area.get("y_axis_x") is not None,
             "n_colors": len(clusters), "dual_y": bool(ticks.get("y2"))}
    scores: dict[str, float] = {}
    if feats["n_panels"] > 1:
        scores["multi_panel"] = 0.9
    if not feats["has_axes"]:
        # circular? measure radial symmetry of colourful pixels
        a = rgb.astype(int)
        col = (a.max(2) - a.min(2)) > 50
        if col.sum() > 0.05 * col.size:
            scores["pie"] = 0.45
        scores["unknown"] = 0.4
    bar_like, line_like, scatter_like, area_like = 0, 0, 0, 0
    for c in clusters:
        lab, n = label_components(c.mask)
        comps = component_stats(lab, n)
        if not comps:
            continue
        rects = 0
        for k in comps:
            x0, y0, x1, y1 = k["bbox"]
            fill = k["area"] / float((x1 - x0 + 1) * (y1 - y0 + 1))
            if fill > 0.85 and (x1 - x0) > 4 and (y1 - y0) > 4:
                rects += 1
        W_ = area["x1"] - area["x0"] + 1
        widths = [k["bbox"][2] - k["bbox"][0] + 1 for k in comps]
        big = max(comps, key=lambda k: k["area"])
        bfill = big["area"] / float((big["bbox"][2] - big["bbox"][0] + 1) * (big["bbox"][3] - big["bbox"][1] + 1))
        if rects >= 2 and rects >= 0.6 * len(comps):
            bar_like += 1
        elif max(widths) > 0.3 * W_ and bfill > 0.5:
            area_like += 1
        elif max(widths) > 0.2 * W_:
            line_like += 1
        elif len(comps) >= 5:
            scatter_like += 1
    tl = chart_text.lower()
    if feats["has_axes"]:
        if bar_like:
            scores["bar"] = 0.55 + 0.1 * min(3, bar_like)
            if bar_like >= 2:
                scores["grouped_bar"] = 0.6
        if area_like:
            scores["area"] = 0.55
        if line_like:
            base = 0.6 + 0.05 * min(4, line_like)
            scores["multi_series" if line_like > 1 else "line"] = base
            if any(k in tl for k in ("force", "load", "نیرو")):
                scores["force_displacement" if any(k in tl for k in ("disp", "mm", "جابجایی")) else "experimental"] = base + 0.05
            if "stress" in tl or "تنش" in tl:
                scores["stress_strain"] = base + 0.1
        if scatter_like and not line_like:
            scores["scatter"] = 0.6
        if feats["dual_y"]:
            scores["dual_y"] = 0.7
        if not scores:
            scores["unknown"] = 0.3
    ranked = sorted(scores.items(), key=lambda kv: -kv[1])
    best, conf = ranked[0] if ranked else ("unknown", 0.0)
    return {"type": best, "confidence": round(conf, 2), "alternatives": [[k, round(v, 2)] for k, v in ranked[1:5]],
            "features": feats, "needs_user_confirmation": conf < 0.6}
