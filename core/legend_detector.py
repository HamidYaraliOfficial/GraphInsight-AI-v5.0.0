"""Legend detection: short isolated stroke samples of each series colour, with the label
text to their right read by OCR. Legend pixels are excluded from curve digitisation."""
from __future__ import annotations

import numpy as np

from core._compat import component_stats, label_components
from core.axis_detector import _ocr_image, ocr_available


def find_legend_samples(cluster_mask: np.ndarray, area: dict, thickness: float) -> list[dict]:
    lab, n = label_components(cluster_mask)
    comps = component_stats(lab, n)
    if not comps:
        return []
    biggest = max(c["area"] for c in comps)
    W_ = area["x1"] - area["x0"] + 1
    out = []
    for c in comps:
        x0, y0, x1, y1 = c["bbox"]
        bw, bh = x1 - x0 + 1, y1 - y0 + 1
        if c["area"] == biggest and len(comps) > 1 and bw > 0.15 * W_:
            continue
        horizontal = (8 <= bw <= 0.15 * W_) and bh <= max(4, 2.5 * thickness + 3)
        fill = c["area"] / float(bw * bh)
        if horizontal and fill > 0.5:
            out.append({"bbox": [x0, y0, x1, y1], "label": c["label"], "area": c["area"]})
    return out


def read_legend_label(rgb: np.ndarray, sample_bbox, max_width: int = 260) -> tuple[str | None, float]:
    if not ocr_available()["available"]:
        return None, 0.0
    x0, y0, x1, y1 = sample_bbox
    h, w = rgb.shape[:2]
    cy = (y0 + y1) // 2
    r0, r1 = max(0, cy - 14), min(h, cy + 15)
    c0, c1 = min(w - 1, x1 + 3), min(w, x1 + max_width)
    if c1 - c0 < 5:
        return None, 0.0
    words = _ocr_image(rgb[r0:r1, c0:c1], 7)
    # stop at a large horizontal gap (next legend entry in a horizontal legend)
    words = sorted(words, key=lambda d: d["x"])
    keep = []
    for wd in words:
        if keep and wd["x"] - (keep[-1]["x"] + keep[-1]["w"]) > 25:
            break
        keep.append(wd)
    txt = " ".join(wd["text"] for wd in keep).strip()
    conf = float(np.mean([wd["conf"] for wd in keep])) if keep else 0.0
    return (txt or None), conf


def legend_exclusion_mask(shape, samples: list[dict], pad: int = 2) -> np.ndarray:
    m = np.zeros(shape, bool)
    for s in samples:
        x0, y0, x1, y1 = s["bbox"]
        m[max(0, y0 - pad):y1 + pad + 1, max(0, x0 - pad):x1 + pad + 1] = True
    return m
