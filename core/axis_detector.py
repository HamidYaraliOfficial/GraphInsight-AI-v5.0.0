"""Tick detection and OCR of tick labels / titles. OCR is optional (Tesseract);
when unavailable the user enters tick values manually."""
from __future__ import annotations

import re
import shutil

import numpy as np
from PIL import Image

from config.logging_config import get_logger
from core.plot_area_detector import dark_mask

log = get_logger("axis")

_NUM_RE = re.compile(r"^[-−–+]?\d+(?:[.,]\d+)?(?:[eE][-−+]?\d+)?%?$")


def ocr_available() -> dict:
    try:
        import os
        import pytesseract  # type: ignore
        if os.getenv("TESSERACT_CMD"):
            pytesseract.pytesseract.tesseract_cmd = os.getenv("TESSERACT_CMD")
        exe = shutil.which("tesseract") or getattr(pytesseract.pytesseract, "tesseract_cmd", None)
        ver = str(pytesseract.get_tesseract_version())
        return {"available": True, "version": ver, "path": exe}
    except Exception as e:  # noqa: BLE001
        return {"available": False, "error": str(e),
                "help": "Install Tesseract OCR: Windows https://github.com/UB-Mannheim/tesseract/wiki ; "
                        "Ubuntu 'sudo apt install tesseract-ocr' ; macOS 'brew install tesseract'. "
                        "Without OCR, enter tick values manually in the Image Processing page."}


def parse_number(s: str):
    s = s.strip().replace("−", "-").replace("–", "-").replace(",", ".").replace("O", "0").replace("o", "0")
    s = s.rstrip("%")
    if not _NUM_RE.match(s + ""):
        try:
            return float(s)
        except ValueError:
            return None
    try:
        return float(s)
    except ValueError:
        return None


def detect_ticks(rgb: np.ndarray, area: dict) -> dict:
    """Find tick marks on x-axis (below/above axis line) and y-axis (left/right of it)."""
    m = dark_mask(rgb)
    h, w = m.shape
    out = {"x": [], "y": [], "y2": []}
    xa, ya = area.get("x_axis_y"), area.get("y_axis_x")
    if xa is not None:
        t = max(1, area.get("axis_thickness", [1, 1])[0])
        for band in ((xa + t // 2 + 1, xa + t // 2 + 9), (xa - t // 2 - 9, xa - t // 2 - 1)):
            b0, b1 = max(0, band[0]), min(h, band[1])
            if b1 <= b0:
                continue
            col = m[b0:b1, :].sum(axis=0)
            cols = np.flatnonzero(col >= max(3, 0.5 * (b1 - b0)))
            cols = cols[(cols >= area["x0"] - 3) & (cols <= area["x1"] + 3)]
            if len(cols) >= 2:
                out["x"] = _centers(cols); break
    if ya is not None:
        t = max(1, area.get("axis_thickness", [1, 1])[1])
        for band in ((ya - t // 2 - 9, ya - t // 2 - 1), (ya + t // 2 + 1, ya + t // 2 + 9)):
            b0, b1 = max(0, band[0]), min(w, band[1])
            if b1 <= b0:
                continue
            row = m[:, b0:b1].sum(axis=1)
            rows = np.flatnonzero(row >= max(3, 0.5 * (b1 - b0)))
            rows = rows[(rows >= area["y0"] - 3) & (rows <= area["y1"] + 3)]
            if len(rows) >= 2:
                out["y"] = _centers(rows); break
    rx = area.get("right_axis_x")
    if rx is not None:
        b0, b1 = rx + 2, min(w, rx + 10)
        if b1 > b0:
            row = m[:, b0:b1].sum(axis=1)
            rows = np.flatnonzero(row >= max(3, 0.5 * (b1 - b0)))
            rows = rows[(rows >= area["y0"] - 3) & (rows <= area["y1"] + 3)]
            out["y2"] = _centers(rows) if len(rows) >= 2 else []
    for k in out:
        out[k] = _regularize(out[k])
    # major / minor classification by tick length (major ticks are longer)
    out["major"] = {}
    for k, axis_pos in (("x", xa), ("y", ya), ("y2", rx)):
        out["major"][k] = _major(m, out[k], k, axis_pos) if out[k] and axis_pos is not None else list(out[k])
    return out


def _tick_len(m, t, axis, pos):
    """Tick length = number of dark pixels in an 18-px band outside the axis line."""
    t = int(round(t))
    if axis == "x":
        return int(m[pos + 2:pos + 20, max(0, t - 1):t + 2].any(axis=1).sum())
    if axis == "y":
        return int(m[max(0, t - 1):t + 2, max(0, pos - 20):pos - 1].any(axis=0).sum())
    return int(m[max(0, t - 1):t + 2, pos + 2:pos + 20].any(axis=0).sum())


def _major(m, ticks, axis, pos):
    """Return only major ticks when two clearly different tick lengths exist."""
    L = np.array([_tick_len(m, t, axis, pos) for t in ticks], float)
    lo, hi = np.percentile(L, 20), np.percentile(L, 80)
    if len(L) < 4 or hi < 1.5 * max(1.0, lo):
        return list(ticks)
    thr = (lo + hi) / 2
    maj = [t for t, l in zip(ticks, L) if l >= thr]
    return maj if len(maj) >= 2 else list(ticks)


def _centers(idx):
    g = []
    for i in idx:
        if g and i - g[-1][-1] <= 1:
            g[-1].append(int(i))
        else:
            g.append([int(i)])
    return [float(np.mean(q)) for q in g]


def _regularize(ticks):
    """Drop spurious ticks: keep the largest subset with near-constant spacing (major ticks)."""
    if len(ticks) < 3:
        return ticks
    d = np.diff(ticks)
    med = np.median(d)
    keep = [ticks[0]]
    for t in ticks[1:]:
        if t - keep[-1] >= 0.6 * med:
            keep.append(t)
    return keep


def _ocr_image(img: np.ndarray, psm: int, whitelist: str | None = None) -> list[dict]:
    import pytesseract  # type: ignore
    pil = Image.fromarray(img)
    scale = 3
    pil = pil.resize((pil.width * scale, pil.height * scale), Image.LANCZOS).convert("L")
    cfg = f"--psm {psm}"
    if whitelist:
        cfg += f" -c tessedit_char_whitelist={whitelist}"
    d = pytesseract.image_to_data(pil, config=cfg, output_type=pytesseract.Output.DICT)
    res = []
    for i, txt in enumerate(d["text"]):
        txt = (txt or "").strip()
        if not txt:
            continue
        res.append({"text": txt, "conf": float(d["conf"][i]) / 100.0,
                    "x": d["left"][i] / scale, "y": d["top"][i] / scale,
                    "w": d["width"][i] / scale, "h": d["height"][i] / scale})
    return res


def ocr_tick_labels(rgb: np.ndarray, area: dict, ticks: dict) -> dict:
    """OCR numbers next to ticks. Returns per-axis list of [pixel, value, conf]."""
    st = ocr_available()
    res = {"x": [], "y": [], "y2": [], "ocr": st}
    if not st["available"]:
        return res
    h, w = rgb.shape[:2]
    wl = "0123456789.-+eE"
    try:
        if area.get("x_axis_y") is not None and ticks.get("x"):
            y0 = area["x_axis_y"] + 3; y1 = min(h, y0 + max(30, int(0.08 * h)))
            words = _ocr_image(rgb[y0:y1, :], 6, wl)
            res["x"] = _match(words, ticks["x"], "x", 0, y0)
        if area.get("y_axis_x") is not None and ticks.get("y"):
            x1 = area["y_axis_x"] - 3; x0 = max(0, x1 - max(70, int(0.12 * w)))
            words = []
            for t in ticks["y"]:
                r0, r1 = int(max(0, t - 14)), int(min(h, t + 14))
                for wd in _ocr_image(rgb[r0:r1, x0:x1], 7, wl):
                    wd["y"] += r0; wd["x"] += x0; words.append(wd)
            res["y"] = _match(words, ticks["y"], "y", 0, 0)
        if area.get("right_axis_x") is not None and ticks.get("y2"):
            x0 = area["right_axis_x"] + 3; x1 = min(w, x0 + max(70, int(0.12 * w)))
            words = []
            for t in ticks["y2"]:
                r0, r1 = int(max(0, t - 14)), int(min(h, t + 14))
                for wd in _ocr_image(rgb[r0:r1, x0:x1], 7, wl):
                    wd["y"] += r0; wd["x"] += x0; words.append(wd)
            res["y2"] = _match(words, ticks["y2"], "y", 0, 0)
    except Exception as e:  # noqa: BLE001
        log.warning("OCR failed: %s", e)
        res["ocr"] = {**st, "available": False, "error": f"OCR runtime error: {e}"}
    return res


def _match(words, ticks, axis, dx, dy):
    out = []
    for wd in words:
        v = parse_number(wd["text"])
        if v is None:
            continue
        c = (wd["x"] + wd["w"] / 2 + dx) if axis == "x" else (wd["y"] + wd["h"] / 2 + dy)
        j = int(np.argmin([abs(c - t) for t in ticks]))
        tol = 18 if axis == "x" else 12
        if abs(c - ticks[j]) <= tol:
            out.append([float(ticks[j]), float(v), round(wd["conf"], 2)])
    # one value per tick (highest conf)
    best = {}
    for p, v, c in out:
        if p not in best or c > best[p][2]:
            best[p] = [p, v, c]
    return sorted(best.values())


def ocr_titles(rgb: np.ndarray, area: dict) -> dict:
    """OCR title (above plot), x-label (below tick labels), y-label (rotated, left)."""
    st = ocr_available()
    out = {"title": None, "x_label": None, "y_label": None, "y2_label": None, "words": []}
    if not st["available"]:
        return out
    h, w = rgb.shape[:2]
    try:
        if area["y0"] > 20:
            t = " ".join(x["text"] for x in _ocr_image(rgb[0:area["y0"] - 2, :], 6) if x["conf"] > 0.5)
            out["title"] = t or None
        xa = area.get("x_axis_y") or area["y1"]
        y0 = min(h - 1, xa + int(0.05 * h) + 8)
        if h - y0 > 8:
            t = " ".join(x["text"] for x in _ocr_image(rgb[y0:h, :], 6) if x["conf"] > 0.5)
            out["x_label"] = t if t and parse_number(t) is None else None
        ya = area.get("y_axis_x") or area["x0"]
        x1 = max(1, ya - int(0.05 * w) - 10)
        if x1 > 8:
            rot = np.rot90(rgb[:, 0:x1], k=-1)
            t = " ".join(x["text"] for x in _ocr_image(np.ascontiguousarray(rot), 6) if x["conf"] > 0.5)
            out["y_label"] = t if t and parse_number(t) is None else None
    except Exception as e:  # noqa: BLE001
        log.warning("Title OCR failed: %s", e)
    return out


def split_unit(label: str | None):
    """'Force (N)' -> ('Force', 'N'); returns unit None when no explicit unit is present."""
    if not label:
        return label, None
    m = re.search(r"[\(\[]([^\)\]]{1,15})[\)\]]\s*$", label)
    if m:
        return label[:m.start()].strip(), m.group(1).strip()
    return label.strip(), None
