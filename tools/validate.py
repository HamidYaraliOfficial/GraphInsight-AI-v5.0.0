"""Validation of the digitisation engine against SAMPLE charts with known ground truth.
Calibration uses the known tick values at the automatically detected tick pixels
(this reproduces the manual-calibration workflow without OCR).
Metrics: MAE, RMSE, Coordinate Error, Axis Calibration Error, Point Detection
Precision/Recall (markers), Extraction Coverage. Run: python -m tools.validate"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
from PIL import Image

from core import axis_calibration as ac
from core.pipeline import ExtractionOptions, analyze_image
from core.curve_detector import rgb_to_lab
from models.data_models import Project

SAMPLES = Path(__file__).resolve().parent.parent / "sample_charts"


def _hex2lab(h):
    return rgb_to_lab(np.array([int(h[i:i + 2], 16) for i in (1, 3, 5)], float)[None])[0]


def evaluate(name: str, mode: str = "adaptive") -> dict:
    meta = json.loads((SAMPLES / f"{name}.json").read_text())
    img_path = next(p for p in SAMPLES.glob(f"{name}.*") if p.suffix != ".json")
    rgb = np.asarray(Image.open(img_path).convert("RGB"))
    p = Project(name=name)
    analyze_image(rgb, p, ExtractionOptions(mode="markers" if meta.get("markers") else mode))
    tk = p.ticks["pixels"]
    out = {"sample": name, "series_truth": len(meta["series"]), "series_found": len(p.series)}
    if "x_ticks" not in meta:
        out["note"] = "no tick ground truth (structure test only)"
        out["panels_detected"] = len(p.settings.get("panels", []))
        return out
    xt, yt = meta["x_ticks"], meta["y_ticks"]
    if len(tk["x"]) != len(xt) or len(tk["y"]) != len(yt):
        out["error"] = f"tick count mismatch x {len(tk['x'])}/{len(xt)} y {len(tk['y'])}/{len(yt)}"
        return out
    p.calib_x = ac.calibrate("x", [[a, b] for a, b in zip(tk["x"], xt)])
    p.calib_y = ac.calibrate("y", [[a, b] for a, b in zip(sorted(tk["y"], reverse=True), yt)], meta.get("y_scale"))
    p.recompute_values()
    out["axis_calibration_error_px"] = {"x": round(p.calib_x.error_px, 3), "y": round(p.calib_y.error_px, 3)}
    xr = max(xt) - min(xt)
    yr = (np.log10(max(yt)) - np.log10(min(yt))) if meta.get("y_scale") == "log10" else (max(yt) - min(yt))
    per = {}
    for tn, t in meta["series"].items():
        tl = _hex2lab(t["color"])
        # match by hue angle in Lab (robust to washed-out colours in degraded images)
        def hue_d(s_):
            a = _hex2lab(s_.color)
            return abs((np.degrees(np.arctan2(a[2], a[1]) - np.arctan2(tl[2], tl[1])) + 180) % 360 - 180)
        s = min(p.series, key=hue_d) if p.series else None
        if s is None or hue_d(s) > 25:
            per[tn] = {"found": False}
            continue
        tx, ty = np.array(t["x"]), np.array(t["y"])
        pts = [q for q in s.points if q.x is not None and q.status != "interpolated"]
        ex = np.array([q.x for q in pts]); ey = np.array([q.y for q in pts])
        inr = (ex >= tx.min()) & (ex <= tx.max())
        ex, ey = ex[inr], ey[inr]
        o = np.argsort(tx)
        if meta.get("y_scale") == "log10":
            err = np.log10(ey) - np.log10(np.interp(ex, tx[o], ty[o]))
        else:
            err = ey - np.interp(ex, tx[o], ty[o])
        # coordinate error = distance from each extracted point to the nearest truth sample (normalised by axis range)
        tn_ = np.column_stack([(tx - min(xt)) / xr, ((np.log10(ty) if meta.get("y_scale") == "log10" else ty) - (np.log10(min(yt)) if meta.get("y_scale") == "log10" else min(yt))) / yr])
        en_ = np.column_stack([(ex - min(xt)) / xr, ((np.log10(ey) if meta.get("y_scale") == "log10" else ey) - (np.log10(min(yt)) if meta.get("y_scale") == "log10" else min(yt))) / yr])
        ce = np.array([np.min(np.hypot(*(tn_ - e).T)) for e in en_]) if len(en_) else np.array([np.nan])
        cov = (ex.max() - ex.min()) / (tx.max() - tx.min()) if len(ex) else 0
        r = {"found": True, "name_assigned": s.name, "n_points": int(len(ex)), "MAE": float(np.mean(np.abs(err))),
             "RMSE": float(np.sqrt(np.mean(err ** 2))), "MAE_%range": float(100 * np.mean(np.abs(err)) / yr),
             "coordinate_error_%": float(100 * np.median(ce)), "coverage": float(cov)}
        if meta.get("markers"):
            mk = [q for q in s.points if q.status == "marker"]
            mx = np.array([q.x for q in mk])
            tp = sum(np.any(np.abs(mx - x0) < 0.02 * xr) for x0 in tx) if len(mx) else 0
            r["precision"] = float(tp / max(1, len(mx))); r["recall"] = float(tp / len(tx))
            if "errors" in meta:
                pe = [q.y_err_plus for q in sorted(mk, key=lambda q: q.x) if q.y_err_plus is not None]
                if len(pe) == len(meta["errors"]):
                    r["error_bar_MAE"] = float(np.mean(np.abs(np.array(pe) - np.array(meta["errors"]))))
        per[tn] = r
    out["series"] = per
    return out


def main(write: bool = True, verbose: bool = True):
    names = sorted({p.stem for p in SAMPLES.glob("*.json") if p.stem != "validation_results"})
    res = [evaluate(n) for n in names]
    if write:
        (SAMPLES / "validation_results.json").write_text(json.dumps(res, indent=1))
    for r in (res if verbose else []):
        print(r["sample"], {k: v for k, v in r.items() if k not in ("sample", "series")})
        for k, v in r.get("series", {}).items():
            print("   ", k, {a: (round(b, 4) if isinstance(b, float) else b) for a, b in v.items()})
    return res


if __name__ == "__main__":
    main()
