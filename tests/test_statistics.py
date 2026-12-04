import numpy as np

from analysis.derivative_analysis import derivatives
from analysis.integral_analysis import area_between, integrals
from analysis.intersection_analysis import intersections
from analysis.statistical_analysis import describe, kendall, pearson, spearman


def test_describe():
    d = describe([1, 2, 3, 4, 5])
    assert d["mean"] == 3 and d["median"] == 3 and np.isclose(d["std"], np.std([1, 2, 3, 4, 5], ddof=1))


def test_correlations():
    x = np.arange(20.0); y = x ** 2
    assert np.isclose(spearman(x, y)["rho"], 1)
    assert np.isclose(kendall(x, y)["tau_b"], 1)
    assert pearson(x, y)["r"] > 0.95


def test_integral_and_derivative():
    x = np.linspace(0, np.pi, 400); y = np.sin(x)
    i = integrals(x, y)
    assert abs(i["simpson"] - 2) < 1e-4 and abs(i["trapezoidal"] - 2) < 1e-3
    d = derivatives(x, y)
    assert abs(d["max_slope"]["value"] - 1) < 0.02


def test_intersections_and_area():
    x = np.linspace(0, 2, 200)
    pts = intersections(x, x, x, 2 - x)
    assert len(pts) == 1 and abs(pts[0]["x"] - 1) < 1e-3
    assert abs(area_between(x, x, x, np.zeros_like(x))["signed_area"] - 2) < 1e-3
