"""Typed containers for analysis results (stored as plain dicts in Project.analysis)."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class FitResult:
    model: str
    label: str
    params: dict
    param_se: dict = field(default_factory=dict)
    ci95: dict = field(default_factory=dict)
    metrics: dict = field(default_factory=dict)
    equation: str = ""
    latex: str = ""
    python: str = ""
    excel: str = ""
    domain: list = field(default_factory=list)
    method: str = ""
    n_points: int = 0
    success: bool = True
    message: str = ""
    warnings: list = field(default_factory=list)
    source: str = "statistical_fit"
