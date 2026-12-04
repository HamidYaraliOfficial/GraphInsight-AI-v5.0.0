"""Matplotlib figures: reconstructed chart, per-series fits, residuals, derivatives,
overlay on original image. Saved as PNG and SVG."""
from __future__ import annotations

import io

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from analysis.mathematical_analysis import best_fit, evaluate_fit  # noqa: E402

try:  # register bundled Persian font for figure text
    from matplotlib import font_manager as _fm  # noqa: E402
    from config.settings import ASSETS_DIR  # noqa: E402
    for _f in (ASSETS_DIR / "fonts").glob("Vazirmatn-*.ttf"):
        _fm.fontManager.addfont(str(_f))
    matplotlib.rcParams["font.family"] = ["DejaVu Sans", "Vazirmatn"]
except Exception:  # noqa: BLE001
    pass


def _axes_labels(ax, project):
    c = project.chart
    xl = c.x_label or "X (axis title not present in image)"
    yl = c.y_label or "Y"
    if c.x_unit:
        xl += f" ({c.x_unit})"
    if c.y_unit:
        yl += f" ({c.y_unit})"
    ax.set_xlabel(xl); ax.set_ylabel(yl)
    for cal, setter in ((project.calib_x, ax.set_xscale), (project.calib_y, ax.set_yscale)):
        if cal.scale != "linear":
            setter("log", base={"log10": 10, "log2": 2, "ln": np.e}[cal.scale])


def fig_reconstructed(project, title=None, style=None):
    style = style or {}
    fig, ax = plt.subplots(figsize=style.get("size", (8, 5)), dpi=style.get("dpi", 130))
    for s in project.series:
        if not s.visible:
            continue
        pts = [p for p in s.points if p.x is not None]
        pts.sort(key=lambda p: p.x)
        x = [p.x for p in pts]; y = [p.y for p in pts]
        col = style.get("colors", {}).get(s.name, s.color)
        ax.plot(x, y, "-", color=col, lw=style.get("lw", 1.6), label=s.name)
        mk = [p for p in pts if p.status == "marker"]
        if mk:
            ax.plot([p.x for p in mk], [p.y for p in mk], "o", color=col, ms=4)
            eb = [p for p in mk if p.y_err_plus is not None or p.y_err_minus is not None]
            if eb:
                ax.errorbar([p.x for p in eb], [p.y for p in eb],
                            yerr=[[p.y_err_minus or 0 for p in eb], [p.y_err_plus or 0 for p in eb]],
                            fmt="none", ecolor=col, capsize=3)
    _axes_labels(ax, project)
    ax.set_title(title or project.chart.title or f"{project.name} — reconstructed from image")
    if style.get("xlim"):
        ax.set_xlim(*style["xlim"])
    if style.get("ylim"):
        ax.set_ylim(*style["ylim"])
    ax.grid(alpha=0.3)
    if style.get("legend", True):
        ax.legend(loc=style.get("legend_loc", "best"))
    fig.tight_layout()
    return fig


def fig_fit(project, sid):
    r = project.analysis["math"]["series"][sid]
    s = project.series_by_id(sid)
    from analysis.data_cleaning import clean_xy
    d = clean_xy(s)
    bf = best_fit(r)
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(8, 6.5), dpi=130, gridspec_kw={"height_ratios": [3, 1]}, sharex=True)
    a1.plot(d["x"], d["y"], ".", ms=3, color=s.color, label=f"{s.name} (extracted)")
    if bf:
        xe = np.linspace(min(d["x"]), max(d["x"]), 500)
        a1.plot(xe, evaluate_fit(bf, xe), "k--", lw=1.3, label=f"{bf['label']} (R²={bf['metrics']['R2']:.4f})")
        a2.plot(d["x"], d["y"] - evaluate_fit(bf, d["x"]), ".", ms=3, color=s.color)
    sp = r["fits"].get("spline", {})
    if sp.get("x"):
        a1.plot(sp["x"], sp["y"], ":", color="gray", lw=1, label="spline (shape only)")
    a2.axhline(0, color="k", lw=0.8); a2.set_ylabel("residual"); a1.grid(alpha=.3); a2.grid(alpha=.3)
    a1.legend(fontsize=8); a1.set_title(f"Curve fitting — {s.name}")
    _axes_labels(a2, project); a1.set_ylabel(a2.get_ylabel()); a2.set_ylabel("residual")
    fig.tight_layout()
    return fig


def fig_derivative(project, sid):
    r = project.analysis["math"]["series"][sid]
    der = r["derivatives"]
    s = project.series_by_id(sid)
    fig, ax = plt.subplots(figsize=(8, 3.6), dpi=130)
    ax.plot(der["x"], der["dy_dx"], color=s.color, lw=1.3)
    ax.axhline(0, color="k", lw=.7)
    ax.set_title(f"First derivative dy/dx — {s.name}"); ax.grid(alpha=.3)
    ax.set_xlabel(project.chart.x_label or "X"); ax.set_ylabel("dy/dx")
    fig.tight_layout()
    return fig


def fig_overlay(project, original_rgb):
    """Extracted pixel points over the analysed image (visual verification)."""
    h, w = original_rgb.shape[:2]
    fig, ax = plt.subplots(figsize=(8, 8 * h / w), dpi=130)
    ax.imshow(original_rgb)
    a = project.plot_area
    if a:
        ax.add_patch(plt.Rectangle((a["x0"], a["y0"]), a["x1"] - a["x0"], a["y1"] - a["y0"], fill=False, ec="lime", lw=1, ls="--"))
    for s in project.series:
        pts = [p for p in s.points if p.px is not None]
        ax.plot([p.px for p in pts], [p.py for p in pts], "x", ms=3, color="k", mew=.8)
        ax.plot([p.px for p in pts], [p.py for p in pts], ".", ms=2, color="yellow")
    ax.set_axis_off(); ax.set_title("Extracted points over processed image (verification)")
    fig.tight_layout()
    return fig


def fig_comparison(project):
    m = project.analysis.get("math", {})
    summ = m.get("summary", {})
    if not summ:
        return None
    names = list(summ)
    fig, axs = plt.subplots(1, 3, figsize=(11, 3.6), dpi=130)
    cols = {s.name: s.color for s in project.series}
    for ax, key, t in zip(axs, ["y_max", "auc", "max_slope"], ["Maximum y", "Area under curve", "Maximum slope"]):
        vals = [summ[n].get(key) or 0 for n in names]
        ax.bar(names, vals, color=[cols.get(n, "gray") for n in names])
        ax.set_title(t); ax.tick_params(axis="x", rotation=30); ax.grid(axis="y", alpha=.3)
    fig.tight_layout()
    return fig


def to_bytes(fig, fmt="png") -> bytes:
    b = io.BytesIO()
    fig.savefig(b, format=fmt, bbox_inches="tight")
    plt.close(fig)
    return b.getvalue()


def all_figures(project, original_rgb=None) -> dict:
    """name -> matplotlib Figure (caller must convert/close)."""
    figs = {"reconstructed": fig_reconstructed(project)}
    if original_rgb is not None:
        figs["overlay"] = fig_overlay(project, original_rgb)
    if project.analysis.get("math"):
        for sid, r in project.analysis["math"]["series"].items():
            if "error" in r:
                continue
            safe = "".join(ch if ch.isalnum() else "_" for ch in r["name"])
            figs[f"fit_{safe}"] = fig_fit(project, sid)
            figs[f"derivative_{safe}"] = fig_derivative(project, sid)
        c = fig_comparison(project)
        if c is not None:
            figs["comparison"] = c
    return figs
