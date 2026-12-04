"""CSV export: one file per series + combined file (UTF-8 with BOM for Excel)."""
from __future__ import annotations

from exporters._common import points_frame


def series_csv(project, series) -> bytes:
    return points_frame(project, series).to_csv(index=False).encode("utf-8-sig")


def combined_csv(project) -> bytes:
    return points_frame(project).to_csv(index=False).encode("utf-8-sig")


def all_csv(project) -> dict:
    out = {"all_series.csv": combined_csv(project)}
    for s in project.series:
        safe = "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in s.name)
        out[f"series_{safe}.csv"] = series_csv(project, s)
    return out
