"""Catalogue of chart types and the level of automatic support for each."""
from __future__ import annotations

# support: "auto"   -> automatic digitisation pipeline is designed for it
#          "general"-> generic colour/line extraction applies, review recommended
#          "manual" -> structure recognised/selectable; values need manual calibration/entry
CHART_TYPES = {
    "2D": {
        "line": ("Line Chart", "auto"), "scatter": ("Scatter Plot", "auto"),
        "smooth_curve": ("Smooth Curve", "auto"), "bar": ("Bar Chart", "auto"),
        "horizontal_bar": ("Horizontal Bar Chart", "auto"), "grouped_bar": ("Grouped Bar Chart", "auto"),
        "stacked_bar": ("Stacked Bar Chart", "general"), "area": ("Area Chart", "general"),
        "stacked_area": ("Stacked Area Chart", "general"), "step": ("Step Chart", "auto"),
        "error_bar": ("Error Bar Chart", "auto"), "scientific_curve": ("Scientific Curve Plot", "auto"),
        "time_series": ("Time Series", "auto"), "multi_series": ("Multiple Series Plot", "auto"),
        "dual_y": ("Dual Y-Axis Chart", "auto"), "multi_axes": ("Multiple Axes Chart", "general"),
        "piecewise": ("Piecewise Curve", "auto"), "parametric": ("Parametric Plot", "general"),
    },
    "Statistical": {
        "histogram": ("Histogram", "auto"), "box": ("Box Plot", "manual"), "violin": ("Violin Plot", "manual"),
        "density": ("Density Plot", "auto"), "kde": ("KDE Plot", "auto"), "ecdf": ("ECDF", "auto"),
        "qq": ("Q-Q Plot", "auto"), "regression": ("Regression Plot", "auto"), "residual": ("Residual Plot", "auto"),
        "roc": ("ROC Curve", "auto"), "pr": ("Precision-Recall Curve", "auto"),
        "confusion_matrix": ("Confusion Matrix", "manual"), "forest": ("Forest Plot", "manual"),
        "survival": ("Survival Curve", "auto"), "kaplan_meier": ("Kaplan-Meier Plot", "auto"),
        "bland_altman": ("Bland-Altman Plot", "auto"),
    },
    "Scientific & Engineering": {
        "stress_strain": ("Stress-Strain Curve", "auto"), "force_displacement": ("Force-Displacement Curve", "auto"),
        "force_elongation": ("Force-Elongation Curve", "auto"), "load_deformation": ("Load-Deformation Curve", "auto"),
        "tensile": ("Tensile Test Graph", "auto"), "compression": ("Compression Test Graph", "auto"),
        "rheology": ("Rheological Curves", "auto"), "frequency_response": ("Frequency Response", "auto"),
        "bode": ("Bode Plot", "auto"), "nyquist": ("Nyquist Plot", "general"), "polar": ("Polar Plot", "manual"),
        "impedance": ("Impedance Plot", "general"), "spectral": ("Spectral Curves", "auto"),
        "spectrum": ("Absorption and Transmission Spectra", "auto"), "sensor": ("Sensor Measurements", "auto"),
        "experimental": ("Experimental Curves", "auto"), "calibration_curve": ("Calibration Curves", "auto"),
        "material": ("Material Characterization Graphs", "auto"),
    },
    "Multidimensional": {
        "scatter3d": ("3D Scatter Plot", "manual"), "line3d": ("3D Line Plot", "manual"),
        "surface3d": ("3D Surface Plot", "manual"), "mesh": ("Mesh Plot", "manual"),
        "contour": ("Contour Plot", "general"), "heatmap": ("Heatmap", "general"),
        "ternary": ("Ternary Plot", "manual"), "radar": ("Radar Chart", "manual"),
        "parallel": ("Parallel Coordinates", "general"), "bubble": ("Bubble Chart", "general"),
    },
    "Combined & special": {
        "pie": ("Pie Chart", "general"), "donut": ("Donut Chart", "general"), "treemap": ("Treemap", "manual"),
        "sankey": ("Sankey Diagram", "manual"), "waterfall": ("Waterfall Chart", "general"),
        "funnel": ("Funnel Chart", "manual"), "network": ("Network Graph", "manual"), "gantt": ("Gantt Chart", "manual"),
        "candlestick": ("Candlestick Chart", "general"), "financial": ("Financial Charts", "general"),
        "multi_panel": ("Multi-panel Scientific Figures", "auto"),
    },
}

ALL_TYPES = {k: v for cat in CHART_TYPES.values() for k, v in cat.items()}
ALL_TYPES["unknown"] = ("Unknown / generic", "general")


def label(key: str) -> str:
    return ALL_TYPES.get(key, (key, ""))[0]


def support_level(key: str) -> str:
    return ALL_TYPES.get(key, ("", "general"))[1]


def options() -> list[tuple[str, str]]:
    return [(k, f"{cat} — {v[0]}") for cat, d in CHART_TYPES.items() for k, v in d.items()] + [("unknown", "Unknown / generic")]
