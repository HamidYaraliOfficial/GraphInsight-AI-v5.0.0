"""Image pre-processing: denoise, contrast, brightness, deskew, upscaling, background
removal. Every step is optional and recorded so it can be reproduced."""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter

from core._compat import cv2


@dataclass
class PreprocessOptions:
    upscale: float = 1.0           # 1.0 = off; e.g. 2.0 for small images
    auto_upscale_min_side: int = 700
    denoise: str = "none"          # none | median | bilateral | nlmeans
    contrast: float = 1.0
    brightness: float = 1.0
    sharpen: bool = False
    deskew: bool = True
    max_deskew_deg: float = 5.0
    rotate_deg: float = 0.0        # manual rotation
    remove_background: bool = False
    crop: tuple | None = None      # (x0, y0, x1, y1)


@dataclass
class PreprocessResult:
    rgb: np.ndarray
    steps: list = field(default_factory=list)
    skew_deg: float = 0.0
    scale: float = 1.0
    crop_offset: tuple = (0, 0)


def to_gray(rgb: np.ndarray) -> np.ndarray:
    return (0.299 * rgb[..., 0] + 0.587 * rgb[..., 1] + 0.114 * rgb[..., 2]).astype(np.float32)


def background_color(rgb: np.ndarray) -> np.ndarray:
    """Most frequent quantised colour along the border (robust paper/background colour)."""
    b = np.concatenate([rgb[0], rgb[-1], rgb[:, 0], rgb[:, -1]]).astype(int)
    q = (b // 8)
    keys = q[:, 0] * 1024 + q[:, 1] * 32 + q[:, 2]
    k = np.bincount(keys).argmax()
    sel = b[keys == k]
    return sel.mean(axis=0)


def estimate_skew(gray: np.ndarray, max_deg: float = 5.0) -> float:
    """Skew angle (deg) maximising horizontal projection sharpness of dark pixels."""
    dark = gray < min(160, np.percentile(gray, 20) + 10)
    if dark.sum() < 50:
        return 0.0
    ys, xs = np.nonzero(dark)
    if len(xs) > 60000:
        sel = np.random.default_rng(0).choice(len(xs), 60000, replace=False)
        ys, xs = ys[sel], xs[sel]
    best, best_s = 0.0, -1.0
    for ang in np.arange(-max_deg, max_deg + 1e-9, 0.1):
        t = np.deg2rad(ang)
        r = (ys * np.cos(t) - xs * np.sin(t)).astype(int)
        r -= r.min()
        h = np.bincount(r)
        s = float((h.astype(float) ** 2).sum())
        if s > best_s:
            best, best_s = ang, s
    return float(best)


def preprocess(rgb: np.ndarray, opt: PreprocessOptions | None = None) -> PreprocessResult:
    opt = opt or PreprocessOptions()
    steps = []
    img = Image.fromarray(rgb)
    off = (0, 0)
    if opt.crop:
        x0, y0, x1, y1 = [int(v) for v in opt.crop]
        img = img.crop((x0, y0, x1, y1)); off = (x0, y0)
        steps.append(f"crop {opt.crop}")
    scale = opt.upscale
    if scale == 1.0 and min(img.size) < opt.auto_upscale_min_side and opt.auto_upscale_min_side > 0:
        scale = min(3.0, opt.auto_upscale_min_side / max(1, min(img.size)))
        scale = round(scale, 2) if scale > 1.15 else 1.0
    if scale != 1.0:
        img = img.resize((int(img.width * scale), int(img.height * scale)), Image.LANCZOS)
        steps.append(f"upscale x{scale}")
    if opt.rotate_deg:
        img = img.rotate(opt.rotate_deg, resample=Image.BICUBIC, expand=True, fillcolor=(255, 255, 255))
        steps.append(f"rotate {opt.rotate_deg} deg (manual)")
    skew = 0.0
    if opt.deskew:
        skew = estimate_skew(to_gray(np.asarray(img)), opt.max_deskew_deg)
        if abs(skew) >= 0.2:
            img = img.rotate(-skew, resample=Image.BICUBIC, expand=False, fillcolor=(255, 255, 255))
            steps.append(f"deskew {skew:.2f} deg")
        else:
            skew = 0.0
    if opt.denoise == "median":
        img = img.filter(ImageFilter.MedianFilter(3)); steps.append("median denoise")
    elif opt.denoise in ("bilateral", "nlmeans") and cv2 is not None:
        a = np.asarray(img)
        a = cv2.bilateralFilter(a, 5, 40, 5) if opt.denoise == "bilateral" else cv2.fastNlMeansDenoisingColored(a, None, 5, 5, 7, 21)
        img = Image.fromarray(a); steps.append(f"{opt.denoise} denoise")
    elif opt.denoise != "none":
        img = img.filter(ImageFilter.MedianFilter(3)); steps.append("median denoise (OpenCV unavailable)")
    if opt.contrast != 1.0:
        img = ImageEnhance.Contrast(img).enhance(opt.contrast); steps.append(f"contrast x{opt.contrast}")
    if opt.brightness != 1.0:
        img = ImageEnhance.Brightness(img).enhance(opt.brightness); steps.append(f"brightness x{opt.brightness}")
    if opt.sharpen:
        img = img.filter(ImageFilter.UnsharpMask(2, 120, 3)); steps.append("unsharp mask")
    out = np.asarray(img).copy()
    if opt.remove_background:
        bg = background_color(out)
        d = np.abs(out.astype(int) - bg).sum(axis=2)
        out[d < 40] = 255
        steps.append(f"background {bg.astype(int).tolist()} -> white")
    return PreprocessResult(rgb=out, steps=steps, skew_deg=skew, scale=scale, crop_offset=off)


def foreground_mask(rgb: np.ndarray, tol: int = 60) -> np.ndarray:
    bg = background_color(rgb)
    return np.abs(rgb.astype(int) - bg).sum(axis=2) > tol


def quality_metrics(rgb: np.ndarray) -> dict:
    g = to_gray(rgb)
    lap = np.abs(g[1:-1, 1:-1] * 4 - g[:-2, 1:-1] - g[2:, 1:-1] - g[1:-1, :-2] - g[1:-1, 2:])
    sharp = float(lap.var())
    contrast = float(g.std())
    h, w = g.shape
    noise = float(np.median(np.abs(np.diff(g, axis=1))))
    res_score = min(1.0, (min(h, w) / 600.0))
    sharp_score = min(1.0, sharp / 1500.0)
    con_score = min(1.0, contrast / 60.0)
    return {"width": w, "height": h, "sharpness": round(sharp, 1), "contrast": round(contrast, 1),
            "noise_median_grad": round(noise, 2),
            "score": round(0.4 * res_score + 0.35 * sharp_score + 0.25 * con_score, 3)}
