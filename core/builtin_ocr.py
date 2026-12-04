"""Built-in numeric OCR for axis tick labels (no Tesseract required).

Glyphs are segmented with connected components in a band next to each axis, grouped
into labels per tick, and each glyph is classified by nearest-template matching
(templates rendered from common scientific fonts: assets/ocr_digit_templates.json).
A decimal point is a small blob on the baseline. The resulting tick values are only
accepted when they form an arithmetic (linear) or geometric (log) progression, which
rejects misreads. Every value carries a confidence score."""
from __future__ import annotations

import json
from functools import lru_cache

import numpy as np
from PIL import Image

from config.settings import ASSETS_DIR
from core._compat import component_stats, label_components

N = 24


@lru_cache(maxsize=1)
def _templates():
    d = json.loads((ASSETS_DIR / "ocr_digit_templates.json").read_text())
    g = np.array(d["glyph"], np.float32).reshape(len(d["char"]), -1)
    g = g - g.mean(axis=1, keepdims=True)
    g /= np.linalg.norm(g, axis=1, keepdims=True) + 1e-9
    return g, np.array(d["char"]), np.array(d["aspect"], np.float32)


def _glyph_vec(mask):
    ys, xs = np.nonzero(mask)
    g = mask[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
    h, w = g.shape
    im = Image.fromarray((g * 255).astype(np.uint8)).resize((N, N), Image.BILINEAR)
    v = (np.asarray(im, np.float32) / 255.0).ravel()
    v = v - v.mean()
    return v / (np.linalg.norm(v) + 1e-9), w / h


def classify(mask):
    g, ch, asp = _templates()
    v, ar = _glyph_vec(mask)
    s = g @ v
    s = s - 0.25 * np.abs(np.log((ar + 1e-3) / (asp + 1e-3)))  # aspect-ratio penalty
    best = {}
    for c, sc in zip(ch, s):
        best[c] = max(best.get(c, -9), float(sc))
    order = sorted(best.items(), key=lambda kv: -kv[1])
    c0, s0 = order[0]
    margin = s0 - order[1][1]
    conf = float(np.clip((s0 - 0.35) / 0.5, 0, 1) * np.clip(0.4 + 4 * margin, 0, 1))
    return c0, conf


def _ink(rgb):
    g = rgb.astype(float).mean(axis=2)
    sat = rgb.max(axis=2).astype(int) - rgb.min(axis=2).astype(int)
    return (g < 140) & (sat < 70)


def read_labels(rgb, boxes):
    """boxes: list of (x0,y0,x1,y1). Returns list of (text, conf, bbox_of_ink)."""
    ink = _ink(rgb)
    out = []
    for (x0, y0, x1, y1) in boxes:
        x0, y0 = max(0, int(x0)), max(0, int(y0))
        sub = ink[y0:int(y1), x0:int(x1)]
        if sub.size == 0 or sub.sum() < 4:
            out.append((None, 0.0, None)); continue
        lab, n = label_components(sub)
        comps = [c for c in component_stats(lab, n) if c["area"] >= 2]
        if not comps:
            out.append((None, 0.0, None)); continue
        H = max(c["bbox"][3] - c["bbox"][1] + 1 for c in comps)
        # keep the text line: components overlapping the vertical band of the tallest glyphs
        tall = [c for c in comps if (c["bbox"][3] - c["bbox"][1] + 1) >= 0.6 * H]
        top = min(c["bbox"][1] for c in tall); bot = max(c["bbox"][3] for c in tall)
        comps = [c for c in comps if c["bbox"][3] >= top - 1 and c["bbox"][1] <= bot + 1]
        comps.sort(key=lambda c: c["bbox"][0])
        # merge components whose x-ranges overlap strongly (broken glyphs)
        merged = []
        for c in comps:
            if merged and c["bbox"][0] <= merged[-1]["bbox"][2] - 1 and (c["bbox"][3] - c["bbox"][1] + 1) >= 0.3 * H:
                m = merged[-1]
                m["labels"].append(c["label"])
                m["bbox"] = (min(m["bbox"][0], c["bbox"][0]), min(m["bbox"][1], c["bbox"][1]),
                             max(m["bbox"][2], c["bbox"][2]), max(m["bbox"][3], c["bbox"][3]))
            else:
                merged.append({"labels": [c["label"]], "bbox": c["bbox"]})
        txt, confs = "", []
        for m in merged:
            bx0, by0, bx1, by1 = m["bbox"]
            h, w = by1 - by0 + 1, bx1 - bx0 + 1
            if h <= 0.35 * H and w <= 0.5 * H and by0 >= top + 0.55 * (bot - top):
                txt += "."; confs.append(0.9); continue
            if h <= 0.35 * H and w > 0.5 * H and by0 < top + 0.8 * (bot - top):
                txt += "-"; confs.append(0.8); continue
            if h < 0.5 * H:
                continue
            g = np.isin(lab, m["labels"])[by0:by1 + 1, bx0:bx1 + 1]
            c, cf = classify(g)
            if c == "-":
                c, cf = "1", cf * 0.5
            txt += c; confs.append(cf)
        ys, xs = np.nonzero(sub)
        out.append((txt or None, float(np.min(confs)) if confs else 0.0,
                    (x0 + xs.min(), y0 + ys.min(), x0 + xs.max(), y0 + ys.max())))
    return out


def _to_float(t):
    if not t:
        return None
    t = t.strip(".")
    if t.count(".") > 1 or t in ("", "-"):
        return None
    try:
        return float(t)
    except ValueError:
        return None


def _consistent(vals):
    v = np.array(vals, float)
    if len(v) < 2 or not np.all(np.isfinite(v)):
        return False
    d = np.diff(v)
    if len(v) == 2:
        return d[0] != 0
    if np.all(d != 0) and np.allclose(d, d.mean(), rtol=0.02, atol=1e-9):
        return True
    if np.all(v > 0):
        r = v[1:] / v[:-1]
        return bool(np.allclose(r, r.mean(), rtol=0.02) and abs(r.mean() - 1) > 0.05)
    return False


def _repair(vals):
    """If exactly one value breaks an arithmetic progression, replace it (reported)."""
    v = np.array(vals, float)
    n = len(v)
    if n < 4:
        return None
    for k in range(n):
        idx = [i for i in range(n) if i != k]
        a, b = np.polyfit(idx, v[idx], 1)
        pred = a * np.arange(n) + b
        if np.allclose(np.delete(v, k), np.delete(pred, k), rtol=0.01, atol=1e-9) and a != 0:
            dec = max(0, -int(np.floor(np.log10(abs(a)))) + 1)
            return [round(float(x), dec) for x in pred], k
    return None


def read_axis(rgb, area, ticks, axis):
    """Return dict(values=[[pixel, value, conf]], raw=[...], ok=bool, note=str)."""
    h, w = rgb.shape[:2]
    boxes = []
    if axis == "x":
        ya = area["x_axis_y"]
        gaps = np.diff(ticks) if len(ticks) > 1 else [60]
        half = 0.48 * float(np.min(gaps))
        for t in ticks:
            boxes.append((t - half, ya + 6, t + half, min(h, ya + 6 + max(22, int(0.07 * h)))))
    else:
        xa = area["y_axis_x"] if axis == "y" else area["right_axis_x"]
        gaps = np.diff(sorted(ticks)) if len(ticks) > 1 else [40]
        half = min(0.48 * float(np.min(gaps)), 30)
        for t in ticks:
            if axis == "y":
                boxes.append((max(0, xa - max(60, int(0.12 * w))), t - half, xa - 6, t + half))
            else:
                boxes.append((xa + 6, t - half, min(w, xa + max(60, int(0.12 * w))), t + half))
    res = read_labels(rgb, boxes)
    raw = [r[0] for r in res]
    vals = [_to_float(r[0]) for r in res]
    confs = [r[1] for r in res]
    keep = [i for i, v in enumerate(vals) if v is not None]
    note = ""
    if len(keep) >= 2:
        tv = [vals[i] for i in keep]
        order = np.argsort([ticks[i] for i in keep])
        tv_sorted = [tv[i] for i in order]
        if not _consistent(tv_sorted) and len(keep) == len(ticks):
            rep = _repair([vals[i] for i in np.argsort(ticks)])
            if rep:
                fixed, k = rep
                srt = list(np.argsort(ticks))
                note = f"label '{raw[srt[k]]}' corrected to {fixed[k]} (progression check)"
                for j, i in enumerate(srt):
                    vals[i] = fixed[j]
                confs[srt[k]] = min(confs[srt[k]], 0.5)
                keep = list(range(len(ticks)))
        tv_sorted = [vals[i] for i in sorted(keep, key=lambda i: ticks[i])]
        if _consistent(tv_sorted):
            return {"values": [[float(ticks[i]), float(vals[i]), round(confs[i], 3)] for i in keep], "raw": raw,
                    "ok": True, "note": note}
    return {"values": [], "raw": raw, "ok": False, "note": "labels not consistent — manual entry needed"}


@lru_cache(maxsize=1)
def _text_templates():
    d = json.loads((ASSETS_DIR / "ocr_text_templates.json").read_text())
    g = np.array(d["glyph"], np.float32).reshape(len(d["char"]), -1)
    g = g - g.mean(axis=1, keepdims=True)
    g /= np.linalg.norm(g, axis=1, keepdims=True) + 1e-9
    return g, np.array(d["char"]), np.array(d["aspect"], np.float32), np.array(d["hrel"], np.float32), np.array(d["base"], np.float32)


def read_text_line(rgb, box):
    """Read a single line of Latin text (legend labels, e.g. 'PAMCZ3%'). Returns (text, conf)."""
    x0, y0, x1, y1 = [int(v) for v in box]
    h, w = rgb.shape[:2]
    x0, y0, x1, y1 = max(0, x0), max(0, y0), min(w, x1), min(h, y1)
    sub = _ink(rgb[y0:y1, x0:x1])
    if sub.sum() < 6:
        return None, 0.0
    lab, n = label_components(sub)
    comps = [c for c in component_stats(lab, n) if c["area"] >= 3]
    if not comps:
        return None, 0.0
    hs = sorted(c["bbox"][3] - c["bbox"][1] + 1 for c in comps)
    H = float(np.median(hs[len(hs) // 2:]))  # cap-height estimate
    line = [c for c in comps if (c["bbox"][3] - c["bbox"][1] + 1) >= 0.25 * H]
    base = float(np.median([c["bbox"][3] for c in line if (c["bbox"][3] - c["bbox"][1] + 1) >= 0.8 * H]))
    line.sort(key=lambda c: c["bbox"][0])
    # stop at big gap (next legend column)
    keep = []
    for c in line:
        if keep and c["bbox"][0] - keep[-1]["bbox"][2] > 1.5 * H:
            break
        keep.append(c)
    # merge components overlapping in x (e.g. % sign, i dot)
    groups = []
    for c in keep:
        if groups and c["bbox"][0] <= groups[-1]["bbox"][2] - 0.3 * (c["bbox"][2] - c["bbox"][0] + 1):
            g = groups[-1]; g["labels"].append(c["label"])
            g["bbox"] = (min(g["bbox"][0], c["bbox"][0]), min(g["bbox"][1], c["bbox"][1]), max(g["bbox"][2], c["bbox"][2]), max(g["bbox"][3], c["bbox"][3]))
        else:
            groups.append({"labels": [c["label"]], "bbox": c["bbox"]})
    G, ch, asp, hrel, bse = _text_templates()
    txt, confs = "", []
    for gi, g in enumerate(groups):
        bx0, by0, bx1, by1 = g["bbox"]
        if gi and bx0 - groups[gi - 1]["bbox"][2] > 0.45 * H:
            txt += " "
        m = np.isin(lab, g["labels"])[by0:by1 + 1, bx0:bx1 + 1]
        v, ar = _glyph_vec(m)
        gh = (by1 - by0 + 1) / H
        gb = (by1 - base) / H
        sc = G @ v - 0.25 * np.abs(np.log((ar + 1e-3) / (asp + 1e-3))) - 0.6 * np.abs(gh - hrel) - 0.6 * np.abs(gb - bse)
        k = int(np.argmax(sc))
        txt += str(ch[k]); confs.append(float(np.clip((sc[k] - 0.3) / 0.5, 0, 1)))
    return _postfix(txt.strip()) or None, (float(np.mean(confs)) if confs else 0.0)


def _postfix(t: str) -> str:
    """Context fixes for typical glyph confusions in scientific labels."""
    import re
    t = re.sub(r"[o0O][A/](?=\s|$)", "%", t)                 # '%' split into 'o' + 'A'
    t = re.sub(r"(?<=[A-Z])l(?=%|\d|$)", "1", t)              # PAMCZl% -> PAMCZ1%
    t = re.sub(r"(?<=\d)[lI](?=\d|%)", "1", t)
    t = re.sub(r"(?<=[a-z])I(?=[a-z])", "i", t)               # DIsplacement -> Displacement
    t = re.sub(r"^([A-Z])I(?=[a-z])", r"\1i", t)
    # unit in brackets misread: 'fmmJ', 'fNj', 'ForcefN1' -> '(mm)', '(N)'
    t = re.sub(r"\s*[f\[({]([A-Za-z%/]{1,5})[1lIJj\])}]$", r" (\1)", t)
    t = re.sub(r"\s+[^\s(]$", "", t)                          # isolated trailing noise glyph
    return t.strip()


def _text_rows(ink_rows, min_h=8):
    """Bands of consecutive rows containing ink."""
    v = ink_rows > 0
    p_ = np.concatenate([[0], v.astype(np.int8), [0]]); d = np.diff(p_)
    st_, en = np.flatnonzero(d == 1), np.flatnonzero(d == -1)
    return [(int(a), int(b)) for a, b in zip(st_, en) if b - a >= min_h]


def _read_band_region(rgb, x0, x1, y0, y1):
    ink = _ink(rgb[y0:y1, x0:x1])
    out = []
    for a, b in _text_rows(ink.sum(axis=1)):
        t, c = read_text_line(rgb, (x0, y0 + a - 2, x1, y0 + b + 2))
        if t:
            out.append((t, c, sum(ch.isalpha() for ch in t)))
    return out


def read_titles(rgb, area):
    """Axis titles: the text row below the x tick labels and the rotated text column
    left of the y tick labels. Rows are snapped to full ink bands so letters are not cut."""
    h, w = rgb.shape[:2]
    out = {"x_label": None, "y_label": None, "x_conf": 0.0, "y_conf": 0.0}
    xa, ya = area.get("x_axis_y"), area.get("y_axis_x")
    if xa is not None:
        cands = [c for c in _read_band_region(rgb, area["x0"], area["x1"], xa + 4, min(h, xa + int(0.25 * h))) if c[2] >= 3]
        if cands:
            t, c, _ = max(cands, key=lambda c: (c[2] >= 3) * c[1] + 0.02 * c[2])
            out["x_label"], out["x_conf"] = t, c
    if ya is not None and ya > 30:
        crop = rgb[area["y0"]:area["y1"], 0:max(1, ya - 4)]
        rot = np.ascontiguousarray(np.rot90(crop, k=-1))
        cands = [c for c in _read_band_region(rot, 0, rot.shape[1], 0, rot.shape[0]) if c[2] >= 3]
        if cands:
            t, c, _ = max(cands, key=lambda c: c[1] + 0.02 * c[2])
            out["y_label"], out["y_conf"] = t, c
    return out
