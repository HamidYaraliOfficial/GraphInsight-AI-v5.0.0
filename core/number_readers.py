"""Several independent methods to read the numbers on the axes.

Methods (selectable in the dashboard, 'auto' tries them in this order):
  1. tesseract – Tesseract OCR (if installed)
  2. easyocr   – EasyOCR deep-learning OCR (optional: pip install easyocr)
  3. builtin   – built-in template matcher (always available, no install)
  4. spacing   – tick geometry only: equal spacing → value = index (user sets first value/step later)
  5. manual    – no reading; the user types values
Every candidate result must pass a progression check (equal steps or constant ratio)
before it is used for calibration; the method and raw text are logged."""
from __future__ import annotations

import numpy as np

METHODS = {
    "auto": "خودکار (به ترتیب: Tesseract ← EasyOCR ← خواننده داخلی)",
    "tesseract": "Tesseract OCR",
    "easyocr": "EasyOCR (یادگیری عمیق، اختیاری)",
    "builtin": "خواننده داخلی (بدون نصب)",
    "spacing": "فقط هندسه تیکها (اعداد فرضی 0,1,2,… — باید اولین مقدار و گام را وارد کنید)",
    "manual": "ورود دستی",
}


def available() -> dict:
    out = {"builtin": True, "spacing": True, "manual": True}
    try:
        from core.axis_detector import ocr_available
        out["tesseract"] = bool(ocr_available()["available"])
    except Exception:  # noqa: BLE001
        out["tesseract"] = False
    try:
        import easyocr  # noqa: F401  # type: ignore
        out["easyocr"] = True
    except Exception:  # noqa: BLE001
        out["easyocr"] = False
    return out


_EASY = None


def _easyocr_axis(rgb, area, ticks, axis):
    global _EASY
    import easyocr  # type: ignore
    from core.builtin_ocr import _consistent, _to_float
    if _EASY is None:
        _EASY = easyocr.Reader(["en"], gpu=False, verbose=False)
    h, w = rgb.shape[:2]
    if axis == "x":
        y0 = area["x_axis_y"] + 4
        crop, off = rgb[y0:min(h, y0 + max(30, int(0.08 * h))), :], (0, y0)
    else:
        xa = area["y_axis_x"] if axis == "y" else area["right_axis_x"]
        x0 = max(0, xa - int(0.14 * w)) if axis == "y" else xa + 4
        x1 = xa - 4 if axis == "y" else min(w, xa + int(0.14 * w))
        crop, off = rgb[:, x0:x1], (x0, 0)
    res = _EASY.readtext(np.ascontiguousarray(crop), allowlist="0123456789.-")
    vals = []
    for box, txt, conf in res:
        v = _to_float(txt)
        if v is None:
            continue
        cx = np.mean([p[0] for p in box]) + off[0]; cy = np.mean([p[1] for p in box]) + off[1]
        c = cx if axis == "x" else cy
        j = int(np.argmin([abs(c - t) for t in ticks]))
        if abs(c - ticks[j]) < 20:
            vals.append([float(ticks[j]), v, float(conf)])
    vals = sorted({v[0]: v for v in vals}.values())
    ok = len(vals) >= 2 and _consistent([v[1] for v in vals])
    return {"values": vals if ok else [], "raw": [r[1] for r in res], "ok": ok, "note": ""}


def _spacing(ticks, axis):
    t = sorted(ticks, reverse=(axis != "x"))
    return {"values": [[float(p), float(i), 0.2] for i, p in enumerate(t)], "raw": [], "ok": len(t) >= 2,
            "note": "PLACEHOLDER values 0,1,2… — set first value and step in calibration"}


def read_ticks(rgb, area, ticks, method: str, project) -> dict:
    """Return {'x': [[px, value, conf]], 'y': [...], 'y2': [...], 'ocr': status, 'method': {...}}."""
    from core import axis_detector as ad
    from core import builtin_ocr
    out = {"x": [], "y": [], "y2": [], "ocr": {"available": False}, "method": {}}
    av = available()
    order = {"auto": ["tesseract", "easyocr", "builtin"]}.get(method, [method])
    tess = None
    for axis in ("x", "y", "y2"):
        anchor = {"x": "x_axis_y", "y": "y_axis_x", "y2": "right_axis_x"}[axis]
        major = (ticks.get("major") or {}).get(axis) or ticks.get(axis) or []
        if len(major) < 2 or area.get(anchor) is None:
            continue
        tried = []
        for m in order:
            if m == "manual" or not av.get(m, False):
                tried.append(f"{m}: unavailable" if m != "manual" else "manual"); continue
            try:
                if m == "tesseract":
                    if tess is None:
                        tess = ad.ocr_tick_labels(rgb, area, ticks)
                        out["ocr"] = tess["ocr"]
                    vals = tess.get(axis) or []
                    rd = {"values": vals, "ok": len(vals) >= 2, "raw": [v[1] for v in vals], "note": ""}
                elif m == "easyocr":
                    rd = _easyocr_axis(rgb, area, major, axis)
                elif m == "builtin":
                    rd = builtin_ocr.read_axis(rgb, area, major, axis)
                    if not rd["ok"] and len(ticks.get(axis) or []) > len(major):
                        rd = builtin_ocr.read_axis(rgb, area, ticks[axis], axis)
                else:
                    rd = _spacing(major, axis)
            except Exception as e:  # noqa: BLE001
                rd = {"ok": False, "values": [], "raw": [], "note": f"error {e}"}
            tried.append(f"{m}: {'OK' if rd['ok'] else 'failed'} {rd.get('raw')}")
            if rd["ok"]:
                out[axis] = [[p, (0.0 if v == 0 else v), c] for p, v, c in rd["values"]]
                out["method"][axis] = m
                project.add_log("ocr", f"{axis}: values {[r[1] for r in out[axis]]} read with '{m}' {rd.get('note', '')}")
                break
        else:
            project.add_log("ocr", f"{axis}: no method succeeded ({'; '.join(tried)}) — manual entry needed", "warning")
    project.ticks["read_methods"] = out["method"]
    return out
