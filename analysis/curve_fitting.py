"""Non-linear least-squares curve fitting of 16 model families.

Uses SciPy's curve_fit when available; otherwise a built-in Levenberg–Marquardt solver.
For every model: parameters, standard errors, 95% CI (t-distribution), R², adj-R², RMSE,
MAE, MSE, MAPE, SSE, AIC, BIC, k-fold CV RMSE, residuals, equation in plain text, LaTeX,
Python and Excel form."""
from __future__ import annotations

import math
import re
from dataclasses import asdict

import numpy as np

from analysis._special import t_ppf
from models.analysis_models import FitResult

try:  # pragma: no cover
    from scipy.optimize import curve_fit as _scipy_curve_fit  # type: ignore
except Exception:  # noqa: BLE001
    _scipy_curve_fit = None


# ----------------------------------------------------------------------------- models
def _poly(deg):
    def f(x, *c):
        return sum(c[i] * x ** i for i in range(deg + 1))
    return f


MODELS: dict = {
    "linear": {"label": "Linear", "f": lambda x, a, b: a * x + b, "p": ["a", "b"],
               "eq": "y = {a}·x + {b}", "tex": r"y = {a}\,x {b:+}", "py": "{a}*x + ({b})", "xl": "={a}*X+({b})"},
    "quadratic": {"label": "Quadratic", "f": lambda x, a, b, c: a * x ** 2 + b * x + c, "p": ["a", "b", "c"],
                  "eq": "y = {a}·x² + {b}·x + {c}", "tex": r"y = {a}\,x^{{2}} {b:+}\,x {c:+}",
                  "py": "{a}*x**2 + ({b})*x + ({c})", "xl": "={a}*X^2+({b})*X+({c})"},
    "cubic": {"label": "Cubic", "f": lambda x, a, b, c, d: a * x ** 3 + b * x ** 2 + c * x + d, "p": ["a", "b", "c", "d"],
              "eq": "y = {a}·x³ + {b}·x² + {c}·x + {d}", "tex": r"y = {a}\,x^{{3}} {b:+}\,x^{{2}} {c:+}\,x {d:+}",
              "py": "{a}*x**3 + ({b})*x**2 + ({c})*x + ({d})", "xl": "={a}*X^3+({b})*X^2+({c})*X+({d})"},
    "poly4": {"label": "Polynomial (deg 4)", "f": lambda x, a, b, c, d, e: a * x ** 4 + b * x ** 3 + c * x ** 2 + d * x + e,
              "p": ["a", "b", "c", "d", "e"], "eq": "y = {a}·x⁴ + {b}·x³ + {c}·x² + {d}·x + {e}",
              "tex": r"y = {a}\,x^{{4}} {b:+}\,x^{{3}} {c:+}\,x^{{2}} {d:+}\,x {e:+}",
              "py": "{a}*x**4 + ({b})*x**3 + ({c})*x**2 + ({d})*x + ({e})", "xl": "={a}*X^4+({b})*X^3+({c})*X^2+({d})*X+({e})"},
    "exponential": {"label": "Exponential", "f": lambda x, a, b, c: a * np.exp(np.clip(b * x, -700, 700)) + c, "p": ["a", "b", "c"],
                    "eq": "y = {a}·exp({b}·x) + {c}", "tex": r"y = {a}\,e^{{{b}\,x}} {c:+}",
                    "py": "{a}*np.exp({b}*x) + ({c})", "xl": "={a}*EXP({b}*X)+({c})"},
    "logarithmic": {"label": "Logarithmic", "f": lambda x, a, b: a * np.log(x) + b, "p": ["a", "b"], "xpos": True,
                    "eq": "y = {a}·ln(x) + {b}", "tex": r"y = {a}\,\ln x {b:+}", "py": "{a}*np.log(x) + ({b})", "xl": "={a}*LN(X)+({b})"},
    "power": {"label": "Power law", "f": lambda x, a, b: a * np.power(x, b), "p": ["a", "b"], "xpos": True,
              "eq": "y = {a}·x^{b}", "tex": r"y = {a}\,x^{{{b}}}", "py": "{a}*x**({b})", "xl": "={a}*X^({b})"},
    "logistic": {"label": "Logistic / Sigmoid", "f": lambda x, L, k, x0, c: L / (1 + np.exp(np.clip(-k * (x - x0), -700, 700))) + c,
                 "p": ["L", "k", "x0", "c"], "eq": "y = {L} / (1 + exp(-{k}·(x − {x0}))) + {c}",
                 "tex": r"y = \frac{{{L}}}{{1+e^{{-{k}(x-{x0})}}}} {c:+}",
                 "py": "{L}/(1+np.exp(-({k})*(x-({x0})))) + ({c})", "xl": "={L}/(1+EXP(-({k})*(X-({x0}))))+({c})"},
    "gaussian": {"label": "Gaussian", "f": lambda x, A, mu, s, c: A * np.exp(-((x - mu) ** 2) / (2 * s ** 2)) + c,
                 "p": ["A", "mu", "sigma", "c"], "eq": "y = {A}·exp(−(x − {mu})² / (2·{sigma}²)) + {c}",
                 "tex": r"y = {A}\,e^{{-\frac{{(x-{mu})^{{2}}}}{{2\cdot {sigma}^{{2}}}}}} {c:+}",
                 "py": "{A}*np.exp(-(x-({mu}))**2/(2*({sigma})**2)) + ({c})", "xl": "={A}*EXP(-(X-({mu}))^2/(2*({sigma})^2))+({c})"},
    "sinusoidal": {"label": "Sinusoidal", "f": lambda x, A, w, ph, c: A * np.sin(w * x + ph) + c, "p": ["A", "omega", "phi", "c"],
                   "eq": "y = {A}·sin({omega}·x + {phi}) + {c}", "tex": r"y = {A}\sin({omega}x {phi:+}) {c:+}",
                   "py": "{A}*np.sin({omega}*x + ({phi})) + ({c})", "xl": "={A}*SIN({omega}*X+({phi}))+({c})"},
    "rational": {"label": "Rational (1,1)", "f": lambda x, a, b, c: (a * x + b) / (1 + c * x), "p": ["a", "b", "c"],
                 "eq": "y = ({a}·x + {b}) / (1 + {c}·x)", "tex": r"y = \frac{{{a}x {b:+}}}{{1 {c:+}x}}",
                 "py": "({a}*x + ({b}))/(1 + ({c})*x)", "xl": "=({a}*X+({b}))/(1+({c})*X)"},
    "saturation": {"label": "Saturation (exp. rise)", "f": lambda x, ymax, k, c: ymax * (1 - np.exp(np.clip(-k * x, -700, 700))) + c,
                   "p": ["ymax", "k", "c"], "eq": "y = {ymax}·(1 − exp(−{k}·x)) + {c}",
                   "tex": r"y = {ymax}\left(1-e^{{-{k}x}}\right) {c:+}",
                   "py": "{ymax}*(1-np.exp(-({k})*x)) + ({c})", "xl": "={ymax}*(1-EXP(-({k})*X))+({c})"},
    "michaelis": {"label": "Saturation (hyperbolic)", "f": lambda x, vmax, km: vmax * x / (km + x), "p": ["vmax", "km"], "xpos": True,
                  "eq": "y = {vmax}·x / ({km} + x)", "tex": r"y = \frac{{{vmax}\,x}}{{{km}+x}}",
                  "py": "{vmax}*x/(({km})+x)", "xl": "={vmax}*X/(({km})+X)"},
}
DEFAULT_MODELS = ["linear", "quadratic", "cubic", "poly4", "exponential", "logarithmic", "power", "logistic",
                  "gaussian", "sinusoidal", "rational", "saturation", "michaelis"]


# --------------------------------------------------------------------- initial guesses
def _guesses(name, x, y):
    xr = np.ptp(x) or 1.0
    yr = np.ptp(y) or 1.0
    ym, xm = float(np.mean(y)), float(np.mean(x))
    if name == "linear":
        return [np.polyfit(x, y, 1).tolist()]
    if name in ("quadratic", "cubic", "poly4"):
        deg = {"quadratic": 2, "cubic": 3, "poly4": 4}[name]
        return [np.polyfit(x, y, deg).tolist()]
    if name == "exponential":
        g = []
        for b in (1 / xr, -1 / xr, 3 / xr, -3 / xr, 0.3 / xr):
            e = np.exp(np.clip(b * x, -700, 700))
            A = np.column_stack([e, np.ones_like(x)])
            (a, c), *_ = np.linalg.lstsq(A, y, rcond=None)
            g.append([a, b, c])
        return g
    if name == "logarithmic":
        return [np.polyfit(np.log(x), y, 1).tolist()]
    if name == "power":
        m = y > 0
        if m.sum() >= 2:
            b, la = np.polyfit(np.log(x[m]), np.log(y[m]), 1)
            return [[math.exp(la), b]]
        return [[ym, 1.0]]
    if name == "logistic":
        s = 1 if y[np.argmax(x)] > y[np.argmin(x)] else -1
        return [[yr, s * 4 / xr * k, xm, float(y.min())] for k in (1, 3)] + [[yr, s * 10 / xr, x[np.argmin(np.abs(y - (y.min() + y.max()) / 2))], float(y.min())]]
    if name == "gaussian":
        i = int(np.argmax(np.abs(y - np.median(y))))
        return [[y[i] - np.median(y), x[i], xr / 6, float(np.median(y))], [yr, xm, xr / 4, float(y.min())]]
    if name == "sinusoidal":
        yc = y - ym
        g = []
        if len(x) >= 8:
            xs = np.linspace(x.min(), x.max(), 256)
            ys = np.interp(xs, x, yc)
            F = np.abs(np.fft.rfft(ys)); F[0] = 0
            k = int(np.argmax(F))
            if k > 0:
                g.append([np.std(yc) * math.sqrt(2), 2 * math.pi * k / (xs[-1] - xs[0]), 0.0, ym])
        g.append([np.std(yc) * math.sqrt(2), 2 * math.pi / xr, 0.0, ym])
        return g
    if name == "rational":
        return [[np.polyfit(x, y, 1)[0], np.polyfit(x, y, 1)[1], 0.0], [yr / xr, float(y[np.argmin(x)]), 1 / xr]]
    if name == "saturation":
        s = float(y[np.argmax(x)] - y[np.argmin(x)])
        return [[s, 3 / xr, float(y[np.argmin(x)])], [s, 1 / xr, float(y[np.argmin(x)])]]
    if name == "michaelis":
        return [[float(y.max()) * 1.2, xm], [float(y.max()) * 2, xr]]
    return [[1.0] * len(MODELS[name]["p"])]


# --------------------------------------------------------------- Levenberg–Marquardt
def _jac(f, x, p, f0):
    J = np.empty((len(x), len(p)))
    for j in range(len(p)):
        h = 1e-7 * max(1.0, abs(p[j]))
        pp = p.copy(); pp[j] += h
        J[:, j] = (f(x, *pp) - f0) / h
    return J


def levenberg_marquardt(f, x, y, p0, max_iter=400, tol=1e-12):
    p = np.asarray(p0, float).copy()
    r = y - f(x, *p)
    cost = float(r @ r)
    lam = 1e-3
    for _ in range(max_iter):
        J = _jac(f, x, p, f(x, *p))
        if not np.all(np.isfinite(J)):
            break
        A = J.T @ J
        g = J.T @ r
        improved = False
        for _ in range(30):
            try:
                dp = np.linalg.solve(A + lam * np.diag(np.diag(A) + 1e-12), g)
            except np.linalg.LinAlgError:
                lam *= 10; continue
            pn = p + dp
            with np.errstate(all="ignore"):
                rn = y - f(x, *pn)
            cn = float(rn @ rn) if np.all(np.isfinite(rn)) else np.inf
            if cn < cost:
                rel = (cost - cn) / max(cost, 1e-300)
                p, r, cost = pn, rn, cn
                lam = max(lam / 3, 1e-12)
                improved = True
                break
            lam *= 4
        if not improved or rel < tol:
            break
    J = _jac(f, x, p, f(x, *p))
    return p, J, cost


def _covariance(J, sse, n, k):
    if n <= k:
        return None
    try:
        return np.linalg.pinv(J.T @ J) * (sse / (n - k))
    except np.linalg.LinAlgError:
        return None


# -------------------------------------------------------------------------- metrics
def metrics(y, yhat, k):
    n = len(y)
    res = y - yhat
    sse = float(res @ res)
    sst = float(((y - y.mean()) ** 2).sum())
    r2 = 1 - sse / sst if sst > 0 else float("nan")
    adj = 1 - (1 - r2) * (n - 1) / (n - k - 1) if n - k - 1 > 0 and np.isfinite(r2) else float("nan")
    mse = sse / n
    aic = n * math.log(max(sse / n, 1e-300)) + 2 * k
    aicc = aic + (2 * k * (k + 1)) / (n - k - 1) if n - k - 1 > 0 else float("inf")
    bic = n * math.log(max(sse / n, 1e-300)) + k * math.log(n)
    nz = np.abs(y) > 1e-12 * max(1.0, np.abs(y).max())
    mape = float(np.mean(np.abs(res[nz] / y[nz])) * 100) if nz.sum() >= max(3, 0.9 * n) else None
    dw = float(np.sum(np.diff(res) ** 2) / sse) if sse > 0 else float("nan")
    return {"n": n, "k": k, "R2": r2, "adj_R2": adj, "RMSE": math.sqrt(mse), "MAE": float(np.mean(np.abs(res))),
            "MSE": mse, "MAPE_%": mape, "SSE": sse, "AIC": aic, "AICc": aicc, "BIC": bic, "Durbin_Watson": dw,
            "max_abs_residual": float(np.abs(res).max())}


def _fmt(v, sig=6):
    if v == 0 or not np.isfinite(v):
        return "0" if v == 0 else str(v)
    return f"{v:.{sig}g}"


_FIELD = re.compile(r"\{\{|\}\}|\{(\w+)(:\+)?\}")


def _subst(template: str, values: dict, signed: bool = False) -> str:
    """Minimal, safe template substitution: {name}, {name:+} (explicit sign), {{ and }}."""
    def rep(m):
        tok = m.group(0)
        if tok == "{{":
            return "{"
        if tok == "}}":
            return "}"
        v = values[m.group(1)]
        if m.group(2) and not v.startswith("-"):
            return "+" + v
        return v
    return _FIELD.sub(rep, template)


def render_equation(name, params: dict, sig=6):
    spec = MODELS[name]
    fmt = {k: _fmt(v, sig) for k, v in params.items()}
    tex_vals = {}
    for k, v in fmt.items():
        if "e" in v and not v.startswith("n"):
            m_, e_ = v.split("e")
            v = m_ + r"\times10^{" + str(int(e_)) + "}"
        tex_vals[k] = v
    eq = _subst(spec["eq"], fmt).replace("+ -", "− ").replace("+-", "−")
    tex = _subst(spec["tex"], tex_vals)
    py = _subst(spec["py"], fmt)
    xl = _subst(spec["xl"], fmt)
    return eq, tex, py, xl


# --------------------------------------------------------------------------- fitting
def _stable_polyfit(x, y, deg):
    """Polynomial LSQ on centred/scaled x, converted back to raw coefficients (highest first)."""
    xm, xs = float(x.mean()), float(x.std()) or 1.0
    c = np.polyfit((x - xm) / xs, y, deg)
    t = np.poly1d([1 / xs, -xm / xs])
    raw = np.poly1d([0.0])
    for i, ci in enumerate(c[::-1]):
        raw = raw + ci * t ** i
    co = raw.coeffs
    return np.concatenate([np.zeros(deg + 1 - len(co)), co])


def fit_model(name, x, y, cv_folds=5, max_points=3000) -> FitResult:
    spec = MODELS[name]
    f = spec["f"]
    k = len(spec["p"])
    x = np.asarray(x, float); y = np.asarray(y, float)
    ok = np.isfinite(x) & np.isfinite(y)
    x, y = x[ok], y[ok]
    warn = []
    if spec.get("xpos"):
        if np.any(x <= 0):
            return FitResult(model=name, label=spec["label"], params={}, success=False,
                             message="Model requires x > 0 over the whole domain")
    n = len(x)
    if n < k + 2:
        return FitResult(model=name, label=spec["label"], params={}, success=False,
                         message=f"Needs at least {k + 2} points (has {n})")
    if n > max_points:
        idx = np.linspace(0, n - 1, max_points).astype(int)
        x, y = x[idx], y[idx]
        n = len(x)
        warn.append(f"Subsampled to {max_points} points for fitting")
    best = None
    method = "Levenberg–Marquardt (built-in)"
    for p0 in _guesses(name, x, y):
        try:
            if name in ("linear", "quadratic", "cubic", "poly4"):
                deg = {"linear": 1, "quadratic": 2, "cubic": 3, "poly4": 4}[name]
                p = _stable_polyfit(x, y, deg)
                J = np.column_stack([x ** (deg - i) for i in range(deg + 1)])
                sse = float(((y - J @ p) ** 2).sum())
                method = "Ordinary least squares (centred/scaled design)"
                cand = (sse, p, J)
            elif _scipy_curve_fit is not None:
                with np.errstate(all="ignore"):
                    p, pcov = _scipy_curve_fit(f, x, y, p0=p0, maxfev=20000)
                yhat = f(x, *p); sse = float(((y - yhat) ** 2).sum())
                J = _jac(f, x, np.asarray(p, float), yhat)
                method = "Levenberg–Marquardt (SciPy curve_fit)"
                cand = (sse, np.asarray(p, float), J)
            else:
                with np.errstate(all="ignore"):
                    p, J, sse = levenberg_marquardt(f, x, y, p0)
                cand = (sse, p, J)
            if np.isfinite(cand[0]) and (best is None or cand[0] < best[0]):
                best = cand
        except Exception:  # noqa: BLE001
            continue
    if best is None:
        return FitResult(model=name, label=spec["label"], params={}, success=False, message="Fit did not converge")
    sse, p, J = best
    # parameter order for polynomials: highest power first matches spec letters a,b,c...
    yhat = f(x, *p)
    if not np.all(np.isfinite(yhat)):
        return FitResult(model=name, label=spec["label"], params={}, success=False, message="Non-finite prediction")
    m = metrics(y, yhat, k)
    cov = _covariance(J, sse, n, k)
    params = {pn: float(v) for pn, v in zip(spec["p"], p)}
    se, ci = {}, {}
    if cov is not None and np.all(np.isfinite(np.diag(cov))):
        tq = t_ppf(0.975, n - k)
        for i, pn in enumerate(spec["p"]):
            s_ = float(math.sqrt(max(cov[i, i], 0)))
            se[pn] = s_
            ci[pn] = [params[pn] - tq * s_, params[pn] + tq * s_]
            if abs(params[pn]) > 0 and s_ > 2 * abs(params[pn]):
                warn.append(f"Parameter '{pn}' poorly determined (SE > 2×|value|)")
        cond = np.linalg.cond(J.T @ J) if J.size else 0
        if cond > 1e14:
            warn.append("Ill-conditioned fit: parameters strongly correlated")
    else:
        warn.append("Parameter covariance not available")
    m["CV_RMSE"] = cross_validate(name, x, y, cv_folds) if n >= 2 * k + 4 else None
    eq, tex, py, xl = render_equation(name, params)
    if name == "sinusoidal" and params.get("omega", 0) * np.ptp(x) < 2 * math.pi:
        warn.append("Less than one full period in the data: sinusoidal fit is weakly constrained")
    return FitResult(model=name, label=spec["label"], params=params, param_se=se, ci95=ci, metrics=m,
                     equation=eq, latex=tex, python=f"lambda x: {py}", excel=xl.replace("X", "A2"),
                     domain=[float(x.min()), float(x.max())], method=method, n_points=n, warnings=warn)


def cross_validate(name, x, y, folds=5):
    """k-fold (interleaved) CV RMSE: interleaving keeps the domain covered in each fold."""
    n = len(x)
    if n < folds * 3:
        return None
    errs = []
    f = MODELS[name]["f"]
    order = np.argsort(x)
    for k in range(folds):
        test = order[k::folds]
        train = np.setdiff1d(order, test)
        try:
            r = fit_model_fast(name, x[train], y[train])
            if r is None:
                return None
            with np.errstate(all="ignore"):
                pred = f(x[test], *r)
            if not np.all(np.isfinite(pred)):
                return None
            errs.append(np.mean((y[test] - pred) ** 2))
        except Exception:  # noqa: BLE001
            return None
    return float(math.sqrt(np.mean(errs)))


def fit_model_fast(name, x, y):
    f = MODELS[name]["f"]
    if name in ("linear", "quadratic", "cubic", "poly4"):
        deg = {"linear": 1, "quadratic": 2, "cubic": 3, "poly4": 4}[name]
        return _stable_polyfit(x, y, deg)
    best = None
    for p0 in _guesses(name, x, y):
        try:
            if _scipy_curve_fit is not None:
                with np.errstate(all="ignore"):
                    p, _ = _scipy_curve_fit(f, x, y, p0=p0, maxfev=5000)
                sse = float(((y - f(x, *p)) ** 2).sum())
            else:
                with np.errstate(all="ignore"):
                    p, _, sse = levenberg_marquardt(f, x, y, p0, max_iter=150)
            if np.isfinite(sse) and (best is None or sse < best[0]):
                best = (sse, p)
        except Exception:  # noqa: BLE001
            continue
    return None if best is None else best[1]


def spline_fit(x, y, smoothing: float | None = None, n_eval: int = 400) -> dict:
    """Smoothing spline (SciPy UnivariateSpline when available; otherwise a natural cubic
    interpolating spline on a binned/averaged copy of the data)."""
    x = np.asarray(x, float); y = np.asarray(y, float)
    o = np.argsort(x); x, y = x[o], y[o]
    ux, inv = np.unique(x, return_inverse=True)
    uy = np.bincount(inv, weights=y) / np.bincount(inv)
    xe = np.linspace(ux.min(), ux.max(), n_eval)
    try:
        from scipy.interpolate import UnivariateSpline  # type: ignore
        s = UnivariateSpline(ux, uy, s=smoothing if smoothing is not None else len(ux) * np.var(uy) * 1e-4)
        ye = s(xe); yhat = s(ux); method = "SciPy UnivariateSpline (cubic, smoothing)"
    except Exception:  # noqa: BLE001
        nb = min(len(ux), 60)
        edges = np.linspace(ux.min(), ux.max(), nb + 1)
        idx = np.clip(np.digitize(ux, edges) - 1, 0, nb - 1)
        kx = np.array([ux[idx == i].mean() for i in range(nb) if np.any(idx == i)])
        ky = np.array([uy[idx == i].mean() for i in range(nb) if np.any(idx == i)])
        ye = natural_cubic_spline(kx, ky, xe); yhat = natural_cubic_spline(kx, ky, ux)
        method = f"Natural cubic spline through {len(kx)} binned knots"
    m = metrics(uy, yhat, k=min(len(ux) - 2, 10))
    return {"model": "spline", "label": "Spline", "method": method, "x": xe.tolist(), "y": ye.tolist(),
            "metrics": m, "note": "Spline is an interpolation/smoothing device without a closed-form equation; "
                                  "use it to describe shape, not as a physical law."}


def natural_cubic_spline(x, y, xe):
    n = len(x)
    if n < 3:
        return np.interp(xe, x, y)
    h = np.diff(x)
    A = np.zeros((n, n)); rhs = np.zeros(n)
    A[0, 0] = A[-1, -1] = 1
    for i in range(1, n - 1):
        A[i, i - 1], A[i, i], A[i, i + 1] = h[i - 1], 2 * (h[i - 1] + h[i]), h[i]
        rhs[i] = 3 * ((y[i + 1] - y[i]) / h[i] - (y[i] - y[i - 1]) / h[i - 1])
    c = np.linalg.solve(A, rhs)
    b = (np.diff(y) / h) - h * (2 * c[:-1] + c[1:]) / 3
    d = np.diff(c) / (3 * h)
    i = np.clip(np.searchsorted(x, xe) - 1, 0, n - 2)
    dx = xe - x[i]
    return y[i] + b[i] * dx + c[i] * dx ** 2 + d[i] * dx ** 3


def piecewise_linear(x, y, max_breaks: int = 3) -> dict:
    """Segmented linear regression, number of breakpoints chosen by BIC."""
    x = np.asarray(x, float); y = np.asarray(y, float)
    o = np.argsort(x); x, y = x[o], y[o]
    n = len(x)
    best = None
    cand = np.quantile(x, np.linspace(0.05, 0.95, 37))
    for nb in range(0, max_breaks + 1):
        if n < 3 * (nb + 1) + 2:
            break
        bks = []
        for _ in range(nb):
            bb, bs = None, np.inf
            for c in cand:
                if any(abs(c - b) < 0.05 * np.ptp(x) for b in bks):
                    continue
                X = _seg_design(x, sorted(bks + [c]))
                coef, *_ = np.linalg.lstsq(X, y, rcond=None)
                s = float(((y - X @ coef) ** 2).sum())
                if s < bs:
                    bb, bs = c, s
            if bb is None:
                break
            bks.append(bb)
        bks = sorted(bks)
        X = _seg_design(x, bks)
        coef, *_ = np.linalg.lstsq(X, y, rcond=None)
        yhat = X @ coef
        m = metrics(y, yhat, k=X.shape[1] + len(bks))
        if best is None or m["BIC"] < best["metrics"]["BIC"]:
            slopes = np.cumsum(coef[1:]).tolist()
            best = {"model": "piecewise_linear", "label": f"Piecewise linear ({len(bks)} breaks)",
                    "breakpoints": bks, "slopes": slopes, "intercept": float(coef[0]), "metrics": m,
                    "method": "Segmented least squares, greedy breakpoint search, BIC selection",
                    "equation": f"y = {coef[0]:.6g} + {coef[1]:.6g}·x" + "".join(
                        f" + {c:.6g}·max(0, x − {b:.6g})" for c, b in zip(coef[2:], bks))}
    return best or {}


def _seg_design(x, bks):
    cols = [np.ones_like(x), x] + [np.maximum(0, x - b) for b in bks]
    return np.column_stack(cols)


def fit_custom(expr: str, param_names: list, x, y, p0=None) -> FitResult:
    """User-defined model, e.g. expr='a*x**n/(b+x**n)', params ['a','b','n'].
    Evaluated with a restricted namespace (NumPy functions only)."""
    import ast
    allowed = {"exp": np.exp, "log": np.log, "sqrt": np.sqrt, "sin": np.sin, "cos": np.cos, "tan": np.tan,
               "tanh": np.tanh, "abs": np.abs, "pi": np.pi, "e": np.e, "log10": np.log10, "arctan": np.arctan}
    tree = ast.parse(expr, mode="eval")
    for node in ast.walk(tree):
        if isinstance(node, (ast.Attribute, ast.Subscript, ast.Lambda)) or (isinstance(node, ast.Name) and node.id not in allowed and node.id not in param_names and node.id != "x"):
            raise ValueError(f"Disallowed token in expression: {ast.dump(node)[:40]}")
    code = compile(tree, "<custom>", "eval")

    def f(xx, *p):
        env = dict(allowed); env.update(dict(zip(param_names, p))); env["x"] = xx
        return eval(code, {"__builtins__": {}}, env)  # noqa: S307 - validated AST, no builtins
    x = np.asarray(x, float); y = np.asarray(y, float)
    p0 = p0 or [1.0] * len(param_names)
    with np.errstate(all="ignore"):
        p, J, sse = levenberg_marquardt(f, x, y, p0)
    yhat = f(x, *p)
    m = metrics(y, yhat, len(p))
    cov = _covariance(J, sse, len(x), len(p))
    params = dict(zip(param_names, map(float, p)))
    se = {pn: float(math.sqrt(max(cov[i, i], 0))) for i, pn in enumerate(param_names)} if cov is not None else {}
    eq = "y = " + expr
    for k_, v in params.items():
        eq = eq.replace(k_, _fmt(v))
    return FitResult(model="custom", label=f"Custom: {expr}", params=params, param_se=se, metrics=m, equation=eq,
                     latex=eq, python=f"lambda x: {expr}", excel="", domain=[float(x.min()), float(x.max())],
                     method="Levenberg–Marquardt (built-in)", n_points=len(x))


def fit_to_dict(fr: FitResult) -> dict:
    return asdict(fr)
