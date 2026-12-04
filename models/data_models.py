"""Core data structures. Every number keeps its provenance (status/source/confidence)."""
from __future__ import annotations

import datetime as _dt
import math
import uuid
from dataclasses import asdict, dataclass, field, fields

import numpy as np

from config.constants import SOURCE_MANUAL

_BASES = {"log10": 10.0, "log2": 2.0, "ln": math.e}


def now_iso() -> str:
    return _dt.datetime.now().isoformat(timespec="seconds")


def _uid(n: int = 10) -> str:
    return uuid.uuid4().hex[:n]


def _filter(cls, d: dict) -> dict:
    names = {f.name for f in fields(cls)}
    return {k: v for k, v in (d or {}).items() if k in names}


@dataclass
class AxisCalibration:
    """Pixel <-> value mapping: T(value) = a * pixel + b, T = identity or log_base."""
    axis: str = "x"
    scale: str = "linear"
    ref_points: list = field(default_factory=list)  # [[pixel, value, source?], ...]
    a: float | None = None
    b: float | None = None
    error_px: float | None = None
    max_error_px: float | None = None
    verified: bool = False
    source: str = "manual"
    notes: list = field(default_factory=list)

    def _t(self, v):
        v = np.asarray(v, dtype=float)
        if self.scale == "linear":
            return v
        if np.any(v <= 0):
            raise ValueError(f"Axis {self.axis}: logarithmic scale requires positive values")
        return np.log(v) / math.log(_BASES[self.scale])

    def _inv(self, t):
        t = np.asarray(t, dtype=float)
        return t if self.scale == "linear" else np.power(_BASES[self.scale], t)

    @property
    def ready(self) -> bool:
        return self.a is not None and self.b is not None and self.a != 0

    def fit(self) -> "AxisCalibration":
        refs = []
        for r in self.ref_points:
            try:
                p, v = float(r[0]), float(r[1])
            except (TypeError, ValueError, IndexError):
                continue
            if np.isfinite(p) and np.isfinite(v):
                refs.append([p, v] + list(r[2:3]))
        if len(refs) < 2:
            raise ValueError(f"Axis {self.axis}: at least two valid reference ticks are required")
        p = np.array([r[0] for r in refs])
        v = np.array([r[1] for r in refs])
        if np.ptp(p) < 1e-9:
            raise ValueError(f"Axis {self.axis}: reference pixels are identical")
        t = self._t(v)
        if np.ptp(t) < 1e-15:
            raise ValueError(f"Axis {self.axis}: reference values are identical")
        A = np.column_stack([p, np.ones_like(p)])
        sol, *_ = np.linalg.lstsq(A, t, rcond=None)
        self.a, self.b = float(sol[0]), float(sol[1])
        err = np.abs((t - self.b) / self.a - p)
        self.error_px = float(np.sqrt(np.mean(err ** 2)))
        self.max_error_px = float(err.max())
        self.verified = len(refs) >= 3
        self.ref_points = refs
        return self

    def to_value(self, p):
        if not self.ready:
            raise ValueError(f"Axis {self.axis} is not calibrated")
        return self._inv(self.a * np.asarray(p, dtype=float) + self.b)

    def to_pixel(self, v):
        if not self.ready:
            raise ValueError(f"Axis {self.axis} is not calibrated")
        return (self._t(v) - self.b) / self.a

    def value_per_pixel(self, p, h: float = 0.5):
        p = np.asarray(p, dtype=float)
        return np.abs(self.to_value(p + h) - self.to_value(p - h)) / (2 * h)


@dataclass
class DataPoint:
    index: int = 0
    x: float | None = None
    y: float | None = None
    px: float | None = None
    py: float | None = None
    series: str = ""
    color: str = ""
    confidence: float = 0.0
    method: str = ""
    status: str = "reconstructed"
    source: str = "image_extraction"
    y_err_plus: float | None = None
    y_err_minus: float | None = None
    err_px_top: float | None = None
    err_px_bottom: float | None = None
    uid: str = field(default_factory=_uid)


@dataclass
class Series:
    id: str = field(default_factory=lambda: _uid(8))
    name: str = "Series"
    color: str = "#000000"
    points: list = field(default_factory=list)
    trace: list = field(default_factory=list)      # full centre line [[px, py, thickness, flag], ...]
    markers: list = field(default_factory=list)    # [[cx, cy, w, h, conf], ...]
    pixel_count: int = 0
    line_thickness: float = 0.0
    kind: str = "line"
    legend_bbox: list | None = None
    name_source: str = "auto"
    confidence: float = 0.0
    warnings: list = field(default_factory=list)
    visible: bool = True
    y_axis: str = "y"
    panel: int = 0


@dataclass
class ChartInfo:
    title: str | None = None
    x_label: str | None = None
    y_label: str | None = None
    y2_label: str | None = None
    x_unit: str | None = None
    y_unit: str | None = None
    y2_unit: str | None = None
    chart_type: str = "unknown"
    chart_type_confidence: float = 0.0
    chart_type_alternatives: list = field(default_factory=list)
    chart_type_source: str = "auto"
    legend: list = field(default_factory=list)
    num_axes: int = 2
    ocr_used: bool = False
    ocr_details: dict = field(default_factory=dict)


@dataclass
class Project:
    id: str = field(default_factory=lambda: _uid(12))
    name: str = "Untitled"
    created_at: str = field(default_factory=now_iso)
    modified_at: str = field(default_factory=now_iso)
    image_meta: dict = field(default_factory=dict)
    chart: ChartInfo = field(default_factory=ChartInfo)
    plot_area: dict | None = None
    calib_x: AxisCalibration = field(default_factory=lambda: AxisCalibration(axis="x"))
    calib_y: AxisCalibration = field(default_factory=lambda: AxisCalibration(axis="y"))
    calib_y2: AxisCalibration = field(default_factory=lambda: AxisCalibration(axis="y2"))
    series: list = field(default_factory=list)
    ticks: dict = field(default_factory=dict)
    analysis: dict = field(default_factory=dict)
    quality: dict = field(default_factory=dict)
    log: list = field(default_factory=list)
    settings: dict = field(default_factory=dict)
    manual_edits: list = field(default_factory=list)
    status: str = "new"

    # ------------------------------------------------------------------ helpers
    def add_log(self, step: str, message: str, level: str = "info") -> None:
        self.log.append({"time": now_iso(), "step": step, "message": message, "level": level})

    def touch(self) -> None:
        self.modified_at = now_iso()

    def calib_for(self, s: Series) -> AxisCalibration:
        if s.y_axis == "y2" and self.calib_y2.ready:
            return self.calib_y2
        return self.calib_y

    @property
    def calibrated(self) -> bool:
        return self.calib_x.ready and self.calib_y.ready

    def series_by_id(self, sid: str) -> Series | None:
        return next((s for s in self.series if s.id == sid), None)

    def total_points(self) -> int:
        return sum(len(s.points) for s in self.series)

    def recompute_values(self) -> None:
        """Re-map every pixel point through the current calibration."""
        cx = self.calib_x
        for s in self.series:
            cy = self.calib_for(s)
            for i, pt in enumerate(s.points):
                pt.index = i + 1
                pt.series, pt.color = s.name, s.color
                if pt.source == SOURCE_MANUAL and pt.x is not None and pt.y is not None:
                    if cx.ready and cy.ready:
                        try:
                            pt.px, pt.py = float(cx.to_pixel(pt.x)), float(cy.to_pixel(pt.y))
                        except ValueError:
                            pass
                    continue
                if pt.px is None or pt.py is None:
                    continue
                try:
                    pt.x = float(cx.to_value(pt.px)) if cx.ready else None
                    pt.y = float(cy.to_value(pt.py)) if cy.ready else None
                except (ValueError, OverflowError):
                    pt.x = pt.y = None
                if pt.x is not None and not math.isfinite(pt.x):
                    pt.x = None
                if pt.y is not None and not math.isfinite(pt.y):
                    pt.y = None
                if cy.ready and pt.y is not None:
                    pt.y_err_plus = (abs(float(cy.to_value(pt.err_px_top)) - pt.y)
                                     if pt.err_px_top is not None else None)
                    pt.y_err_minus = (abs(pt.y - float(cy.to_value(pt.err_px_bottom)))
                                      if pt.err_px_bottom is not None else None)

    # ------------------------------------------------------------ serialisation
    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict) -> "Project":
        d = dict(d)
        chart = ChartInfo(**_filter(ChartInfo, d.pop("chart", {})))
        cals = {k: AxisCalibration(**_filter(AxisCalibration, d.pop(k, None) or {"axis": k[-1] if k != "calib_y2" else "y2"}))
                for k in ("calib_x", "calib_y", "calib_y2")}
        series = []
        for sd in d.pop("series", []):
            sd = dict(sd)
            pts = [DataPoint(**_filter(DataPoint, p)) for p in sd.pop("points", [])]
            s = Series(**_filter(Series, sd))
            s.points = pts
            series.append(s)
        p = cls(**_filter(cls, d))
        p.chart, p.series = chart, series
        p.calib_x, p.calib_y, p.calib_y2 = cals["calib_x"], cals["calib_y"], cals["calib_y2"]
        return p
