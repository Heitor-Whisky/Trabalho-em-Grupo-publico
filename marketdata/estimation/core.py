"""Numerical core of the estimation (v16, phase 3): the functions of the chain of scripts estimar.py (v11), estimar_v15_3.py and
estimar_v15_5.py, with the same operations in the same order, so that the module reproduces the delivered grids.

Only numpy and pandas (the project environment has no statsmodels or scipy); p-values by the normal and by Student's t.
"""
import math

import numpy as np
import pandas as pd


def normal_p(t):
    return math.erfc(abs(t) / math.sqrt(2))


def one_sided_normal_p(stat):
    """Upper-tail p of a statistic under the normal (H1: positive); NaN stays NaN."""
    return 0.5 * math.erfc(stat / math.sqrt(2)) if stat == stat else float("nan")


def _betacf(a, b, x):
    """Continued fraction of the regularized incomplete beta (Numerical Recipes, betacf)."""
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c, d = 1.0, 1.0 - qab * x / qap
    d = 1.0 / (d if abs(d) > 1e-300 else 1e-300)
    h = d
    for m in range(1, 300):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > 1e-300 else 1e-300)
        c = 1.0 + aa / c if abs(1.0 + aa / c) > 1e-300 else 1e-300
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        d = 1.0 / (d if abs(d) > 1e-300 else 1e-300)
        c = 1.0 + aa / c if abs(1.0 + aa / c) > 1e-300 else 1e-300
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < 1e-15:
            break
    return h


def student_p(t, df):
    """Two-sided p-value of t under Student's t with df degrees of freedom: I_{df/(df+t²)}(df/2, 1/2)."""
    if t is None or df is None or not np.isfinite(t) or df <= 0:
        return np.nan
    x = df / (df + t * t)
    a, b = df / 2.0, 0.5
    front = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log1p(-x)) if 0 < x < 1 else 0.0
    if x <= 0:
        return 0.0
    if x >= 1:
        return 1.0
    return front * _betacf(a, b, x) / a if x < (a + 1) / (a + b + 2) else 1.0 - front * _betacf(b, a, 1 - x) / b


def ols(y, X):
    beta, *_ = np.linalg.lstsq(X, y, rcond=None)
    return beta, y - X @ beta


def cluster_se(X, resid, groups):
    """Liang-Zeger cluster-robust covariance with the usual small-sample factor."""
    n, k = X.shape
    bread = np.linalg.pinv(X.T @ X)
    meat = np.zeros((k, k))
    codes, uniq = pd.factorize(groups)
    g = len(uniq)
    for j in range(g):
        s = X[codes == j].T @ resid[codes == j]
        meat += np.outer(s, s)
    factor = g / (g - 1) * (n - 1) / (n - k) if g > 1 and n > k else 1.0
    return np.sqrt(np.diag(factor * bread @ meat @ bread))


def cluster_cov(X, resid, groups):
    """Liang-Zeger covariance (whole matrix) with the small-sample factor of cluster_se."""
    n, k = X.shape
    bread = np.linalg.pinv(X.T @ X)
    codes, uniq = pd.factorize(groups)
    g = len(uniq)
    scores = np.zeros((g, k))
    np.add.at(scores, codes, X * resid[:, None])
    factor = g / (g - 1) * (n - 1) / (n - k) if g > 1 and n > k else 1.0
    return factor * bread @ (scores.T @ scores) @ bread


def two_way(X, resid, company, date, columns):
    """Standard errors of ``columns`` clustered by date and by company and date (Cameron-Gelbach-Miller), and where the two-way variance
    was not positive (replaced by the larger one-way variance)."""
    pair = pd.Series(company).astype(str).str.cat(pd.Series(date).astype(str), sep="|").to_numpy()
    vc, vd, vcd = (np.diag(cluster_cov(X, resid, g))[columns] for g in (company, date, pair))
    v2 = vc + vd - vcd
    adjusted = v2 <= 0
    return np.sqrt(vd), np.sqrt(np.where(adjusted, np.maximum(vc, vd), v2)), adjusted


def demean(frame, columns, keys):
    """Two-way within transformation (company and date) by alternating projections."""
    out = frame[columns].astype(float).copy()
    for _ in range(100):
        before = out.copy()
        for key in keys:
            out = out - out.groupby(frame[key]).transform("mean")
        if np.nanmax(np.abs((out - before).to_numpy())) < 1e-10:
            break
    return out


def by_date_demeaned(d, cols):
    return d[cols] - d.groupby("formation_date")[cols].transform("mean")


def winsor_by_date(frame, column, q=(0.01, 0.99)):
    g = frame.groupby("formation_date")[column]
    return frame[column].clip(g.transform(lambda s: s.quantile(q[0])), g.transform(lambda s: s.quantile(q[1])))


def winsor_on_population(frame, column, population, flags=None, q=(0.01, 0.99)):
    """winsor_by_date with the bounds taken from ``population``, the formation-eligible rows (grid.limits_population, v17): the rule of
    estimation_preparation.winsorize for an indicator. It is written again here because code_identity follows imports inside functions
    too, and importing that module would put marketdata/services in the identity of every estimate; a test holds the two together.
    ``flags``: the indicator whose <flags>_known_at_signal, _components_consistent and _mixed_scope columns say which values are admissible
    (bounds only from those, the others NA in the output, as winsorization.admissible_only and na_inadmissible do)."""
    def admissible(f):
        return (np.isfinite(f[column]) & f[flags + "_known_at_signal"].eq(True) & f[flags + "_components_consistent"].eq(True)
                & ~f[flags + "_mixed_scope"].eq(True))
    values = population[column] if flags is None else population[column].where(admissible(population))
    groups = values.groupby(population["formation_date"])
    lower, upper = groups.agg(lambda s: s.quantile(q[0])), groups.agg(lambda s: s.quantile(q[1]))
    out = frame[column].clip(frame["formation_date"].map(lower), frame["formation_date"].map(upper))
    return out if flags is None else out.where(admissible(frame))


def sample_rows(b, flag):
    """The rows of a sample: those not marked by ``flag`` (None: all of them). A flag the base does not have is an error (v17, T8): it used
    to become the full sample in silence."""
    if flag is None:
        return b
    if flag not in b:
        raise ValueError(f"amostra: a marca {flag} não existe na base")
    return b[~b[flag].fillna(False).astype(bool)]


def complete_column(conjunto, columns=None):
    """complete_<set>, or the column of grid.complete_columns (v17)."""
    return (columns or {}).get(conjunto, "complete_" + conjunto)


def regressors(by_model, model, xs):
    """The regressors of ``model``: those of grid.model_sets (v17) or the set's."""
    return (by_model or {}).get(model, xs)


def all_regressors(xs, by_model):
    """Every regressor of a set and of its models, the set's first; the rows must have all of them, so that the models share the rows."""
    return list(dict.fromkeys(list(xs) + [x for v in (by_model or {}).values() for x in v]))


def nw_t(series, lags=1):
    """t of the mean of a series with the Newey-West variance (Bartlett weights); non-finite values dropped. Returns (t, length)."""
    s = np.asarray(series, float)
    s = s[np.isfinite(s)]
    T = len(s)
    if T < 3:
        return np.nan, T
    m = s.mean()
    e = s - m
    var = (e @ e) / T
    for lag in range(1, lags + 1):
        var += 2 * (1 - lag / (lags + 1)) * (e[lag:] @ e[:-lag]) / T
    return m / math.sqrt(var / T), T


def holm(p):
    """Holm adjusted p-values (step-down); NaN stays NaN and out of the family."""
    p = np.asarray(p, float)
    out = np.full(p.shape, np.nan)
    finite = np.flatnonzero(np.isfinite(p))
    order = finite[np.argsort(p[finite], kind="stable")]
    m = len(order)
    out[order] = np.minimum(np.maximum.accumulate((m - np.arange(m)) * p[order]), 1.0) if m else p[order]
    return out


def benjamini_hochberg(p):
    """Benjamini-Hochberg adjusted p-values (step-up); NaN stays NaN and out of the family."""
    p = np.asarray(p, float)
    out = np.full(p.shape, np.nan)
    finite = np.flatnonzero(np.isfinite(p))
    order = finite[np.argsort(p[finite], kind="stable")]
    m = len(order)
    out[order] = np.minimum(np.minimum.accumulate((m / np.arange(1, m + 1) * p[order])[::-1])[::-1], 1.0) if m else p[order]
    return out


def cross_section_r2(y, forecast, dates):
    """Out-of-sample R² of the cross-section (v17, R9): y and the forecast centred on their date means, so that the market of each date does
    not count. Returns the R² (1 − Σ(yc − fc)² / Σyc²), the t of H0: R² = 0 (Newey-West, 1 lag, on the date means of yc² − (yc − fc)², every
    date with the same weight, like the other tests of analyses.oos_tests) and its two-sided Student p on dates − 1."""
    f = pd.DataFrame({"y": np.asarray(y, float), "f": np.asarray(forecast, float), "date": np.asarray(dates)})
    by_date = f.groupby("date")
    yc, fc = f["y"] - by_date["y"].transform("mean"), f["f"] - by_date["f"].transform("mean")
    total = float((yc ** 2).sum())
    gain = yc ** 2 - (yc - fc) ** 2
    t, T = nw_t(gain.groupby(f["date"]).mean().sort_index().to_numpy())
    return (float(gain.sum()) / total if total > 0 else float("nan")), t, student_p(t, T - 1)


def long_run_test(values, dates, lags=1):
    """Statistic and two-sided p of H0: E[d] = 0 for per-observation d, summed by date (S_t), centred, Bartlett weights."""
    s = pd.Series(values).groupby(pd.Series(dates).to_numpy()).sum().sort_index().to_numpy()
    total = s.sum()
    u = s - s.mean()
    var = (u * u).sum()
    if lags:
        var += 2 * (1 - 1 / (lags + 1)) * (u[1:] * u[:-1]).sum()
    stat = total / math.sqrt(var) if var > 0 else float("nan")
    return stat, normal_p(stat) if stat == stat else float("nan")


def driscoll_kraay(X, e, dates, lags):
    """Driscoll-Kraay standard errors (Bartlett kernel, no small-sample factor) for each number of lags."""
    codes, uniq = pd.factorize(dates)
    order = np.argsort(uniq)
    h = np.zeros((len(uniq), X.shape[1]))
    np.add.at(h, codes, X * e[:, None])
    h = h[order]
    bread = np.linalg.pinv(X.T @ X)
    out = {}
    for L in lags:
        S = h.T @ h
        for lag in range(1, L + 1):
            w = 1 - lag / (L + 1)
            G = h[lag:].T @ h[:-lag]
            S += w * (G + G.T)
        out[L] = np.sqrt(np.diag(bread @ S @ bread))
    return out
