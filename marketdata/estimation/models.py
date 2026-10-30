"""Models of the estimation (v16, phase 3), transliterated from the chain of scripts with the same operations in the same order:
- in_sample: estimar.py (v11) with the date and two-way standard errors of estimar_v15_3.py and the Student p-values and R² columns of
  estimar_v15_5.py (the key order of each row is the one of the delivered dentro_da_amostra.csv);
- out_of_sample and scores: estimar.py (v11), expanding window, training only on returns known at the test date;
- fit_predict, paired_oos and comparison: comparar_mesma_amostra.py (v11), with the two nested sets as arguments (the v12 script
  swapped E.SETS instead).
"""
import numpy as np
import pandas as pd

from marketdata.estimation.core import (cluster_se, cross_section_r2, demean, long_run_test, normal_p, nw_t, ols, one_sided_normal_p, regressors,
                                        student_p, two_way)

MODELS = ["mqo_agrupado", "efeitos_fixos", "fama_macbeth"]
KNOWN_DATE = "return_known_date"
OLS, FE, FM = "mqo_efeito_data", "efeitos_fixos_companhia_data", "fama_macbeth"  # the names of grid.model_sets (v17): those of in_sample


def _extra(coef, se_date, se_two, adjusted):
    t_date, t_two = coef / se_date, coef / se_two
    return dict(ep_data=se_date, t_data=t_date, p_data=normal_p(t_date), ep_duplo=se_two, t_duplo=t_two, p_duplo=normal_p(t_two),
                ep_duplo_ajustado=bool(adjusted))


def fama_macbeth_slopes(d, y, xs):
    slopes = []
    for _, g in d.groupby("formation_date"):
        if len(g) > len(xs) + 2:
            b, _ = ols(g[y].to_numpy(float), np.column_stack([np.ones(len(g)), g[xs].to_numpy(float)]))
            slopes.append(b[1:])
    return np.array(slopes)


def in_sample(d, y, xs, by_model=None):
    """Pooled OLS with date effects, two-way fixed effects (company and date) and Fama-MacBeth (Newey-West, 1 lag).

    Panel models: coef, the company-clustered ep/t/p (v11), the date-clustered and two-way (Cameron-Gelbach-Miller) ones (v15.3), the
    Student p-values with G − 1 degrees of freedom (companies for t, dates for t_data, the smaller of the two for t_duplo) and the R² type;
    in OLS, also the R² of the date dummies alone and the increment of the regressors over it (v15.5). Fama-MacBeth: t over the dates,
    with the Student p on dates − 1. ``by_model`` (v17, grid.model_sets): model -> its own regressors, on the same rows ``d``."""
    rows = []
    company, date = d["company_id"].to_numpy(), d["formation_date"].to_numpy()
    # Pooled OLS with date effects.
    xs_all = xs
    xs = regressors(by_model, OLS, xs_all)
    dates = pd.get_dummies(d["formation_date"], drop_first=True, dtype=float)
    X = np.column_stack([np.ones(len(d)), d[xs].to_numpy(float), dates.to_numpy()])
    beta, resid = ols(d[y].to_numpy(float), X)
    se = cluster_se(X, resid, company)
    se_d, se_2, adj = two_way(X, resid, company, date, slice(1, len(xs) + 1))
    r2 = 1 - (resid @ resid) / ((d[y] - d[y].mean()) ** 2).sum()
    rows += [dict(modelo="mqo_efeito_data", variavel=v, coef=beta[i + 1], ep=se[i + 1], t=beta[i + 1] / se[i + 1], p=normal_p(beta[i + 1] / se[i + 1]),
                  n=len(d), companhias=d["company_id"].nunique(), r2=r2, **_extra(beta[i + 1], se_d[i], se_2[i], adj[i])) for i, v in enumerate(xs)]
    # Two-way fixed effects (company and date).
    xs = regressors(by_model, FE, xs_all)
    W = demean(d, [y] + xs, ["company_id", "formation_date"])
    Xw = W[xs].to_numpy()
    beta, resid = ols(W[y].to_numpy(), Xw)
    se = cluster_se(Xw, resid, company)
    se_d, se_2, adj = two_way(Xw, resid, company, date, slice(0, len(xs)))
    r2w = 1 - (resid @ resid) / (W[y] ** 2).sum()
    rows += [dict(modelo="efeitos_fixos_companhia_data", variavel=v, coef=beta[i], ep=se[i], t=beta[i] / se[i], p=normal_p(beta[i] / se[i]),
                  n=len(d), companhias=d["company_id"].nunique(), r2=r2w, **_extra(beta[i], se_d[i], se_2[i], adj[i])) for i, v in enumerate(xs)]
    # Fama-MacBeth with Newey-West (1 lag).
    xs = regressors(by_model, FM, xs_all)
    S = fama_macbeth_slopes(d, y, xs)
    mean = S.mean(axis=0)
    e = S - mean
    T = len(S)
    var = (e * e).sum(axis=0) / T
    if T > 1:
        var += 2 * (1 - 1 / 2) * (e[1:] * e[:-1]).sum(axis=0) / T
    se = np.sqrt(var / T)
    rows += [dict(modelo="fama_macbeth", variavel=v, coef=mean[i], ep=se[i], t=mean[i] / se[i], p=normal_p(mean[i] / se[i]), n=len(d),
                  companhias=d["company_id"].nunique(), datas=T) for i, v in enumerate(xs)]
    # v15.5: Student p-values, R² type and the R² of the date effects.
    companies, n_dates = d["company_id"].nunique(), d["formation_date"].nunique()
    yv = d[y].to_numpy(float)
    within = yv - pd.Series(yv).groupby(d["formation_date"].to_numpy()).transform("mean").to_numpy()
    r2_dates = 1 - float(within @ within) / float(((yv - yv.mean()) ** 2).sum())
    for r in rows:
        if r["modelo"] == "fama_macbeth":
            r["p_t"] = student_p(r["t"], r.get("datas", n_dates) - 1)
            r["r2_tipo"] = None
            continue
        r["p_t"] = student_p(r["t"], companies - 1)
        r["p_data_t"] = student_p(r["t_data"], n_dates - 1)
        r["p_duplo_t"] = student_p(r["t_duplo"], min(companies, n_dates) - 1)
        if r["modelo"] == "mqo_efeito_data":
            r["r2_tipo"], r["r2_datas"], r["r2_incremental"] = "total", r2_dates, r["r2"] - r2_dates
        else:
            r["r2_tipo"] = "within"
    return rows


def out_of_sample(d, y, xs, minimum, test_start, known=KNOWN_DATE, by_model=None):
    """Expanding window: at each test date t >= test_start the training uses the rows whose return was known (``known``, by default
    return_known_date, <= t; v17: grid.known_date_column); ``minimum`` filters only the test rows (companies with at least that many
    training rows); ``by_model`` as in in_sample (the fixed-effects and Fama-MacBeth forecasts use their own regressors)."""
    preds = []
    dates = sorted(d["formation_date"].unique())
    xs_ols, xs_fe, xs_fm = (regressors(by_model, m, xs) for m in (OLS, FE, FM))
    for t in [x for x in dates if x >= test_start]:
        train = d[d[known] <= t]
        test = d[d["formation_date"] == t]
        if len(train) < 50 or test.empty:
            continue
        counts = train.groupby("company_id").size()
        if minimum:
            test = test[test["company_id"].map(counts).fillna(0) >= minimum]
            if test.empty:
                continue
        base = train[y].mean()
        Xtr = np.column_stack([np.ones(len(train)), train[xs_ols].to_numpy(float)])
        b_pool, _ = ols(train[y].to_numpy(float), Xtr)
        Xte = np.column_stack([np.ones(len(test)), test[xs_ols].to_numpy(float)])
        W = train[[y] + xs_fe] - train.groupby("company_id")[[y] + xs_fe].transform("mean")
        b_fe, _ = ols(W[y].to_numpy(float), W[xs_fe].to_numpy(float))
        alpha = (train.groupby("company_id")[y].mean() - train.groupby("company_id")[xs_fe].mean() @ b_fe)
        common = train[y].mean() - train[xs_fe].mean().to_numpy() @ b_fe
        fe = test["company_id"].map(alpha).fillna(common).to_numpy() + test[xs_fe].to_numpy(float) @ b_fe
        slopes = []
        for _, g in train.groupby("formation_date"):
            if len(g) > len(xs_fm) + 2:
                slopes.append(ols(g[y].to_numpy(float), np.column_stack([np.ones(len(g)), g[xs_fm].to_numpy(float)]))[0])
        b_fm = np.mean(slopes, axis=0)
        preds.append(pd.DataFrame({"company_id": test["company_id"].to_numpy(), "formation_date": t, "y": test[y].to_numpy(float),
                                   "media_historica": base, "mqo_agrupado": Xte @ b_pool, "efeitos_fixos": fe,
                                   "fama_macbeth": np.column_stack([np.ones(len(test)), test[xs_fm].to_numpy(float)]) @ b_fm,
                                   "linhas_treino": len(train), "datas_treino_fm": len(slopes)}))
    return pd.concat(preds, ignore_index=True) if preds else pd.DataFrame()


def scores(p, label, cross_section=False):
    """Out-of-sample scores of each model; ``cross_section`` (v17, grid.cross_section_r2) adds the cross-sectional R² and its test."""
    rows = []
    for model in MODELS:
        err, ref = p["y"] - p[model], p["y"] - p["media_historica"]
        extra = dict(zip(("r2_transversal", "r2_transversal_t", "r2_transversal_p"),
                         cross_section_r2(p["y"], p[model], p["formation_date"]))) if cross_section else {}
        rows.append(dict(modelo=model, r2_fora=1 - (err ** 2).sum() / (ref ** 2).sum(), eqm=(err ** 2).mean(), eqm_media=(ref ** 2).mean(),
                         eam=err.abs().mean(), acerto_sinal=(np.sign(p[model]) == np.sign(p["y"])).mean(), n=len(p),
                         datas=p["formation_date"].nunique(), companhias=p["company_id"].nunique(), **extra, **label))
    return rows


def fit_predict(train, test, y, xs, by_model=None):
    """The three models of out_of_sample on one training set; returns the predictions on ``test`` and the Fama-MacBeth dates."""
    xs_ols, xs_fe, xs_fm = (regressors(by_model, m, xs) for m in (OLS, FE, FM))
    Xtr = np.column_stack([np.ones(len(train)), train[xs_ols].to_numpy(float)])
    b_pool, _ = ols(train[y].to_numpy(float), Xtr)
    Xte = np.column_stack([np.ones(len(test)), test[xs_ols].to_numpy(float)])
    W = train[[y] + xs_fe] - train.groupby("company_id")[[y] + xs_fe].transform("mean")
    b_fe, _ = ols(W[y].to_numpy(float), W[xs_fe].to_numpy(float))
    alpha = train.groupby("company_id")[y].mean() - train.groupby("company_id")[xs_fe].mean() @ b_fe
    common = train[y].mean() - train[xs_fe].mean().to_numpy() @ b_fe
    fe = test["company_id"].map(alpha).fillna(common).to_numpy() + test[xs_fe].to_numpy(float) @ b_fe
    slopes = [ols(g[y].to_numpy(float), np.column_stack([np.ones(len(g)), g[xs_fm].to_numpy(float)]))[0]
              for _, g in train.groupby("formation_date") if len(g) > len(xs_fm) + 2]
    Xfm = np.column_stack([np.ones(len(test)), test[xs_fm].to_numpy(float)])
    return {"mqo_agrupado": Xte @ b_pool, "efeitos_fixos": fe, "fama_macbeth": Xfm @ np.mean(slopes, axis=0)}, len(slopes)


def paired_oos(d, y, minimum, mode, small, large, test_start, known=KNOWN_DATE, small_by_model=None, large_by_model=None):
    """Expanding window with the same training and test rows for two nested sets (``small`` and ``large``: lists of regressors).
    ``mode``: so_teste (the minimum filters only the test rows) or treino_e_teste (also the training). Prediction columns keep the
    names of v11: <model>_basico for ``small`` and <model>_ampliado for ``large``. ``known`` as in out_of_sample; ``small_by_model`` and
    ``large_by_model``: the regressors of each model of the two sets, as in in_sample."""
    rows, checks = [], {"datas": 0, "treino_antes_de_t": True}
    for t in [x for x in sorted(d["formation_date"].unique()) if x >= test_start]:
        train = d[d[known] <= t]
        test = d[d["formation_date"] == t]
        if minimum and mode == "treino_e_teste":
            counts = train.groupby("company_id").size()
            train = train[train["company_id"].map(counts) >= minimum]
        if len(train) < 50 or test.empty:
            continue
        if minimum:
            test = test[test["company_id"].map(train.groupby("company_id").size() if mode == "treino_e_teste" else
                                               d[d[known] <= t].groupby("company_id").size()).fillna(0) >= minimum]
            if test.empty:
                continue
        checks["datas"] += 1
        checks["treino_antes_de_t"] &= bool((train["formation_date"] < t).all() and (train[known] <= t).all())
        pb, _ = fit_predict(train, test, y, small, small_by_model)
        pa, folds = fit_predict(train, test, y, large, large_by_model)
        frame = pd.DataFrame({"company_id": test["company_id"].to_numpy(), "formation_date": t, "y": test[y].to_numpy(float),
                              "media_historica": train[y].mean(), "linhas_treino": len(train), "datas_treino_fm": folds})
        for m in MODELS:
            frame[f"{m}_basico"], frame[f"{m}_ampliado"] = pb[m], pa[m]
        rows.append(frame)
    return (pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()), checks


def clark_west(values, dates, date_mean=False):
    """Standardized Clark-West of per-observation ``values``: summed by date (v11, long_run_test) or, with ``date_mean`` (v17,
    same_sample.cw_date_mean), averaged by date, the form of analyses.oos_tests."""
    if not date_mean:
        return long_run_test(values, dates, 1)[0]
    return nw_t(pd.Series(values).groupby(pd.Series(dates).to_numpy()).mean().sort_index().to_numpy())[0]


def comparison(p, label, cw_date_mean=False):
    """Gain of the larger set over the smaller on the same rows: EQM, out-of-sample R², Diebold-Mariano (NW 1 and 0 lags, two-sided)
    and Clark-West (nested, one-sided), also of each set against the historical mean."""
    out = []
    for m in MODELS:
        yb, ya, y, mean = p[f"{m}_basico"], p[f"{m}_ampliado"], p["y"], p["media_historica"]
        eb, ea, em = (y - yb) ** 2, (y - ya) ** 2, (y - mean) ** 2
        d_it = eb - ea
        dm, dm_p = long_run_test(d_it.to_numpy(), p["formation_date"], 1)
        _, dm_p0 = long_run_test(d_it.to_numpy(), p["formation_date"], 0)
        cw = clark_west((eb - (ea - (yb - ya) ** 2)).to_numpy(), p["formation_date"], cw_date_mean)
        cwb = clark_west((em - (eb - (mean - yb) ** 2)).to_numpy(), p["formation_date"], cw_date_mean)
        cwa = clark_west((em - (ea - (mean - ya) ** 2)).to_numpy(), p["formation_date"], cw_date_mean)
        out.append(dict(modelo=m, n=len(p), datas=p["formation_date"].nunique(), companhias=p["company_id"].nunique(), eqm_media=em.mean(),
                        eqm_basico=eb.mean(), eqm_ampliado=ea.mean(), r2_fora_basico=1 - eb.sum() / em.sum(), r2_fora_ampliado=1 - ea.sum() / em.sum(),
                        delta_r2=(eb.sum() - ea.sum()) / em.sum(), delta_eqm=eb.mean() - ea.mean(), dm_estat=dm, dm_p=dm_p, dm_p_sem_defasagem=dm_p0,
                        cw_estat=cw, cw_p=one_sided_normal_p(cw), cw_basico_vs_media_p=one_sided_normal_p(cwb),
                        cw_ampliado_vs_media_p=one_sided_normal_p(cwa),
                        eam_basico=(y - yb).abs().mean(), eam_ampliado=(y - ya).abs().mean(),
                        acerto_basico=(np.sign(yb) == np.sign(y)).mean(), acerto_ampliado=(np.sign(ya) == np.sign(y)).mean(), **label))
    return out
