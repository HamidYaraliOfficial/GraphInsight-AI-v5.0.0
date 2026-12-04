import numpy as np

from analysis.curve_fitting import fit_model, render_equation
from analysis.model_selection import rank_models


def test_linear_exact():
    x = np.linspace(0, 10, 50); y = 3 * x - 2
    f = fit_model("linear", x, y)
    assert np.isclose(f.params["a"], 3) and np.isclose(f.params["b"], -2)
    assert f.metrics["R2"] > 0.999999


def test_exponential_recovered():
    rng = np.random.default_rng(0)
    x = np.linspace(0, 5, 80); y = 2 * np.exp(0.6 * x) + rng.normal(0, 0.05, 80)
    r = rank_models(x, y)
    assert r["best"] in ("exponential",)
    best = next(f for f in r["ranked"] if f["model"] == r["best"])
    assert abs(best["params"]["b"] - 0.6) < 0.02


def test_parsimony_prefers_linear():
    rng = np.random.default_rng(1)
    x = np.linspace(0, 10, 60); y = 1.5 * x + 1 + rng.normal(0, 0.1, 60)
    assert rank_models(x, y)["best"] == "linear"


def test_equation_rendering():
    eq, tex, py, xl = render_equation("linear", {"a": 2.0, "b": -1.5})
    assert "2" in eq and "1.5" in eq and "x" in py and xl.startswith("=")
    assert eval(py, {"np": np, "x": 2.0}) == 2.5
