"""Analyses of the main specification (v16, phase 3): analises_v15_5.py with the specification, the seed and the replicas from the
configuration, and the wild cluster bootstrap by date also for the two-way fixed effects (new in v16).

Outputs (deterministic; fixed seed):
- tabela_principal.csv: coef, t by company, two-way t and its Student p (panel); t and Student p of Fama-MacBeth (Newey-West 1); n,
  companies, dates, R² and the incremental R² of OLS over the date dummies;
- magnitudes.csv: effect of one within-date standard deviation of each regressor, in percentage points of the quarterly return;
- bootstrap_selvagem.csv: WCR wild cluster bootstrap by date (Webb weights) of each coefficient, next to the p of the date t (CR1).
  Column ``modelo``: mqo_efeito_data (the v15.5 rows, same algorithm) and efeitos_fixos_companhia_data (v16). Both models of a set use
  the same draw of weights (one draw per set, sets in order), so the OLS rows reproduce v15.5. Fixed effects: restricted fit on the
  two-way demeaned design, replicate ỹ* = X̃₋ₖ b̃ᵣ + M(ẽᵣ ∘ w) with M the same two-way projection (date means of ẽᵣ ∘ w are zero,
  company means are not), then OLS on X̃ and the date-clustered t;
- driscoll_kraay.csv: Driscoll-Kraay t (Bartlett, lags 0, 1 and 3), OLS and fixed effects;
- fora_da_amostra_testes.csv and quintis.csv: out-of-sample R², Clark-West, Spearman IC and the quintile 5 − quintile 1 portfolio;
- vif_por_periodo.csv: VIF of each set per period, in levels and within date;
- analises.json: the summary.

Optional keys of v17 in analyses, all absent by default (the outputs are then those of v16.2; each draws nothing from the seed's stream):
- multiple_testing: {"family": [{column: value, ...}, ...]}: the family, each entry selecting rows of the main table by conjunto, modelo and
  variavel (an entry without rows of the main table is an error); adds p_holm and p_bh, NaN outside the family, to tabela_principal.csv and
  magnitudes.csv (over p_principal_student) and to bootstrap_selvagem.csv (over p_bootstrap, the rows of the family it has: no Fama-MacBeth),
  and the significant ones to the summary;
- two_way_magnitude: adds to magnitudes.csv, in the fixed-effects rows, the effect of one standard deviation of the two-way projection;
- cross_section_r2: adds r2_transversal, its t and its p to fora_da_amostra_testes.csv;
- raw_long_short: adds to fora_da_amostra_testes.csv the long-short of the raw return on the same quintiles, next to the winsorized target
  (the rows of alvo bruto already had it), and to the summary;
- company_bootstrap: bootstrap_selvagem_companhia.csv, WCR wild cluster bootstrap by company of OLS and fixed effects, own stream of weights;
- past_mean: {"minimum": 8}: media_do_passado.csv, each regressor minus the expanding mean of the earlier rows of the company (rows of the
  set in the main sample, with at least ``minimum`` earlier ones) with date effects, and the two-way fixed effects on the same rows.
"""
import math

import numpy as np
import pandas as pd

from marketdata.estimation.core import (all_regressors, benjamini_hochberg, by_date_demeaned, cluster_se, complete_column, cross_section_r2, demean,
                                        driscoll_kraay, holm, normal_p, nw_t, ols, regressors)
from marketdata.estimation.models import FE, OLS, in_sample

MODEL_ORDER = ["mqo_efeito_data", "efeitos_fixos_companhia_data", "fama_macbeth"]
WEBB = np.array([-math.sqrt(1.5), -1.0, -math.sqrt(0.5), math.sqrt(0.5), 1.0, math.sqrt(1.5)])
FE_KEYS = ["company_id", "formation_date"]


def sample(b, sets, dependent, conjunto, flag, complete_columns=None, by_model=None):
    y, xs = dependent, sets[conjunto]
    keep = b[complete_column(conjunto, complete_columns)].astype(bool)
    if flag is not None:
        keep = keep & ~b[flag].astype(bool)
    return b[keep].dropna(subset=[y] + all_regressors(xs, by_model)).copy(), y, xs


def wild_bootstrap(d, y, xs, W):
    """WCR wild cluster bootstrap by date of OLS with date effects (FWL: everything demeaned by date); ``W``: replicas × dates."""
    Z_ = by_date_demeaned(d, [y] + xs)
    X, yy = Z_[xs].to_numpy(float), Z_[y].to_numpy(float)
    dates = d["formation_date"].to_numpy()
    codes, uniq = pd.factorize(dates)
    G = len(uniq)
    beta, e = ols(yy, X)
    se = cluster_se(X, e, dates)
    rows = []
    for k, v in enumerate(xs):
        others = [j for j in range(len(xs)) if j != k]
        br, er = ols(yy, X[:, others])
        fit = X[:, others] @ br
        tk = []
        for w in W:
            ys = fit + er * w[codes]
            bs, es = ols(ys, X)
            tk.append(bs[k] / cluster_se(X, es, dates)[k])
        tk = np.abs(np.array(tk))
        t_obs = beta[k] / se[k]
        rows.append(dict(modelo="mqo_efeito_data", variavel=v, coef=beta[k], t_data=t_obs, p_data_normal=normal_p(t_obs),
                         p_bootstrap=float((tk >= abs(t_obs)).mean()), replicas=len(W), datas=G, n=len(d)))
    return rows


class _Groups:
    """Group sums of the rows of a matrix by one key (rows sorted once; np.add.reduceat)."""

    def __init__(self, codes):
        self.codes = codes
        self.order = np.argsort(codes, kind="stable")
        sorted_codes = codes[self.order]
        self.starts = np.flatnonzero(np.r_[True, sorted_codes[1:] != sorted_codes[:-1]])
        self.counts = np.diff(np.r_[self.starts, len(codes)])

    def sums(self, M):
        return np.add.reduceat(M[self.order], self.starts, axis=0)

    def means_per_row(self, M):
        return (self.sums(M) / self.counts[:, None])[self.codes]


def two_way_project(M, groups, tolerance=1e-10, iterations=100):
    """The alternating projections of ``demean`` (company, then date) on every column of ``M`` at once."""
    out = M.copy()
    for _ in range(iterations):
        before = out.copy()
        for g in groups:
            out = out - g.means_per_row(out)
        if np.nanmax(np.abs(out - before)) < tolerance:
            break
    return out


def wild_bootstrap_fe(d, y, xs, W):
    """WCR wild cluster bootstrap by date of the two-way fixed effects (v16), all replicas of a coefficient at once."""
    Wd = demean(d, [y] + xs, FE_KEYS)
    X, yy = Wd[xs].to_numpy(float), Wd[y].to_numpy(float)
    dates = d["formation_date"].to_numpy()
    codes, uniq = pd.factorize(dates)
    G = len(uniq)
    groups = [_Groups(pd.factorize(d[k].to_numpy())[0]) for k in FE_KEYS]
    by_date = groups[1]
    beta, e = ols(yy, X)
    se = cluster_se(X, e, dates)
    n, K = X.shape
    bread = np.linalg.pinv(X.T @ X)
    factor = G / (G - 1) * (n - 1) / (n - K) if G > 1 and n > K else 1.0
    rows = []
    for k, v in enumerate(xs):
        others = [j for j in range(K) if j != k]
        br, er = ols(yy, X[:, others])
        fit = X[:, others] @ br
        Ys = fit[:, None] + two_way_project(er[:, None] * W.T[codes], groups)
        Bs = np.linalg.lstsq(X, Ys, rcond=None)[0]
        Es = Ys - X @ Bs
        c = X @ bread[k]
        se_k = np.sqrt(factor * (by_date.sums(c[:, None] * Es) ** 2).sum(axis=0))
        tk = np.abs(Bs[k] / se_k)
        t_obs = beta[k] / se[k]
        rows.append(dict(modelo="efeitos_fixos_companhia_data", variavel=v, coef=beta[k], t_data=t_obs, p_data_normal=normal_p(t_obs),
                         p_bootstrap=float((tk >= abs(t_obs)).mean()), replicas=len(W), datas=G, n=len(d)))
    return rows


def wild_bootstrap_cluster(d, y, xs, W, cluster, keys, model):
    """WCR wild cluster bootstrap by ``cluster`` (v17), with the effects ``keys`` projected out; ``W``: replicas × clusters. The structure of
    wild_bootstrap_fe, whose replicate is the case cluster = date: the weights are not constant by date, so also the date effects need the
    projection M of ẽᵣ ∘ w."""
    Wd = demean(d, [y] + xs, keys)
    X, yy = Wd[xs].to_numpy(float), Wd[y].to_numpy(float)
    clusters = d[cluster].to_numpy()
    codes, uniq = pd.factorize(clusters)
    G = len(uniq)
    groups, by_cluster = [_Groups(pd.factorize(d[k].to_numpy())[0]) for k in keys], _Groups(codes)
    beta, e = ols(yy, X)
    se = cluster_se(X, e, clusters)
    n, K = X.shape
    bread = np.linalg.pinv(X.T @ X)
    factor = G / (G - 1) * (n - 1) / (n - K) if G > 1 and n > K else 1.0
    rows = []
    for k, v in enumerate(xs):
        others = [j for j in range(K) if j != k]
        br, er = ols(yy, X[:, others])
        fit = X[:, others] @ br
        Ys = fit[:, None] + two_way_project(er[:, None] * W.T[codes], groups)
        Bs = np.linalg.lstsq(X, Ys, rcond=None)[0]
        Es = Ys - X @ Bs
        c = X @ bread[k]
        se_k = np.sqrt(factor * (by_cluster.sums(c[:, None] * Es) ** 2).sum(axis=0))
        t_obs = beta[k] / se[k]
        rows.append(dict(modelo=model, variavel=v, coef=beta[k], t_grupo=t_obs, p_grupo_normal=normal_p(t_obs),
                         p_bootstrap=float((np.abs(Bs[k] / se_k) >= abs(t_obs)).mean()), replicas=len(W), grupos=G, n=len(d)))
    return rows


def past_mean_rows(d, y, xs, minimum):
    """Each regressor minus the expanding mean of the earlier rows of its company, with date effects (v17, R1), on the rows with at least
    ``minimum`` earlier ones; next to it the two-way fixed effects on the same rows, whose company mean uses the future."""
    s = d.sort_values(["company_id", "formation_date"])
    earlier = s.groupby("company_id").cumcount()
    past = s.groupby("company_id")[xs].transform(lambda c: c.shift(1).expanding().mean())
    rows = s[earlier >= minimum]
    if rows.empty:
        return []
    adjusted = rows.assign(**{x: rows[x] - past.loc[rows.index, x] for x in xs})
    return ([dict(r, modelo="media_do_passado") for r in in_sample(adjusted, y, xs) if r["modelo"] == OLS]
            + [r for r in in_sample(rows, y, xs) if r["modelo"] == FE])


def dk_rows(d, y, xs, conjunto, by_model=None):
    rows = []
    dates = d["formation_date"].to_numpy()
    xs_ols, xs_fe = regressors(by_model, OLS, xs), regressors(by_model, FE, xs)
    Z_ = by_date_demeaned(d, [y] + xs_ols)
    X, yy = Z_[xs_ols].to_numpy(float), Z_[y].to_numpy(float)
    b, e = ols(yy, X)
    W = demean(d, [y] + xs_fe, FE_KEYS)
    Xw, yw = W[xs_fe].to_numpy(), W[y].to_numpy()
    bw, ew = ols(yw, Xw)
    for model, beta, XX, ee, names in (("mqo_efeito_data", b, X, e, xs_ols), ("efeitos_fixos_companhia_data", bw, Xw, ew, xs_fe)):
        ses = driscoll_kraay(XX, ee, dates, (0, 1, 3))
        for k, v in enumerate(names):
            rows.append(dict(conjunto=conjunto, modelo=model, variavel=v, coef=beta[k], **{f"t_dk_L{L}": beta[k] / s[k] for L, s in ses.items()},
                             n=len(d), datas=len(np.unique(dates))))
    return rows


def oos_tests(pred, raw, cross_section=False, raw_long_short=False):
    rows, quint = [], []
    p = pred.merge(raw, on=["company_id", "formation_date"], how="left")
    for (conjunto, minimo), g in p.groupby(["conjunto", "minimo_treino"]):
        for model in ("mqo_agrupado", "efeitos_fixos", "fama_macbeth"):
            for target in ("y", "retorno_bruto"):
                q = g.dropna(subset=[target, model, "media_historica"])
                yv, f, bench = q[target].to_numpy(), q[model].to_numpy(), q["media_historica"].to_numpy()
                r2 = 1 - ((yv - f) ** 2).sum() / ((yv - bench) ** 2).sum()
                cw = (yv - bench) ** 2 - ((yv - f) ** 2 - (bench - f) ** 2)
                cw_t, T = nw_t(pd.Series(cw).groupby(q["formation_date"].to_numpy()).mean().sort_index().to_numpy())
                ic = q.groupby("formation_date").apply(lambda x: x[model].rank().corr(x[target].rank()) if len(x) > 4 else np.nan,
                                                        include_groups=False).sort_index()
                ic_t, _ = nw_t(ic.to_numpy(), lags=0)
                ls, ls_raw = [], []
                for dt, x in q.groupby("formation_date"):
                    if len(x) < 10:
                        continue
                    qq = pd.qcut(x[model].rank(method="first"), 5, labels=False)
                    ls.append((dt, x.loc[qq == 4, target].mean() - x.loc[qq == 0, target].mean(),
                               *[x.loc[qq == j, target].mean() for j in range(5)]))
                    if raw_long_short:
                        ls_raw.append(x.loc[qq == 4, "retorno_bruto"].mean() - x.loc[qq == 0, "retorno_bruto"].mean())
                lsd = pd.DataFrame(ls, columns=["formation_date", "q5_menos_q1", "q1", "q2", "q3", "q4", "q5"])
                ls_t, _ = nw_t(lsd["q5_menos_q1"].to_numpy())
                extra = dict(zip(("r2_transversal", "r2_transversal_t", "r2_transversal_p"),
                                 cross_section_r2(yv, f, q["formation_date"]))) if cross_section else {}
                if raw_long_short:
                    extra |= dict(long_short_bruto_medio_pp=float(np.nanmean(ls_raw)) if ls_raw else np.nan, long_short_bruto_t=nw_t(ls_raw)[0])
                rows.append(dict(conjunto=conjunto, minimo_treino=minimo, modelo=model, alvo="winsorizado" if target == "y" else "bruto",
                                 n=len(q), datas=T, r2_fora=r2, clark_west_t=cw_t, clark_west_p_unilateral=0.5 * math.erfc(cw_t / math.sqrt(2)) if np.isfinite(cw_t) else np.nan,
                                 ic_medio=float(ic.mean()), ic_t=ic_t, ic_positivo_fracao=float((ic > 0).mean()),
                                 long_short_medio_pp=float(lsd["q5_menos_q1"].mean()), long_short_t=ls_t, **extra))
                quint.append(dict(conjunto=conjunto, minimo_treino=minimo, modelo=model, alvo="winsorizado" if target == "y" else "bruto",
                                  **{c: float(lsd[c].mean()) for c in ("q1", "q2", "q3", "q4", "q5", "q5_menos_q1")}, datas=len(lsd)))
    return pd.DataFrame(rows), pd.DataFrame(quint)


def vifs(b, sets, names, periods, complete_columns=None):
    rows = []
    for period, flag in periods.items():
        mask = np.ones(len(b), bool) if flag is None else ~b[flag].astype(bool).to_numpy()
        for conjunto in names:
            xs = sets[conjunto]
            d = b[mask & b[complete_column(conjunto, complete_columns)].astype(bool).to_numpy()].dropna(subset=xs)
            for label, x in (("nivel", d[xs]), ("dentro_da_data", by_date_demeaned(d, xs))):
                for v in xs:
                    others = x[[k for k in xs if k != v]].to_numpy(float)
                    design = np.column_stack([np.ones(len(x)), others])
                    yy = x[v].to_numpy(float)
                    beta = np.linalg.lstsq(design, yy, rcond=None)[0]
                    sst, sse = float(((yy - yy.mean()) ** 2).sum()), float(((yy - design @ beta) ** 2).sum())
                    rows.append(dict(periodo=period, conjunto=conjunto, transformacao=label, variavel=v, vif=sst / sse if sse > 0 else np.nan, n=len(d)))
    return pd.DataFrame(rows)


def family_mask(table, family, strict=True):
    """The rows of ``table`` in the declared family; ``strict`` (the main table): an entry that selects nothing is an error, not a smaller
    family."""
    mask = pd.Series(False, index=table.index)
    for entry in family:
        hit = pd.Series(True, index=table.index)
        for column, value in entry.items():
            hit &= table[column].astype(str) == value
        if strict and not hit.any():
            raise ValueError(f"multiple_testing: nenhuma linha da tabela principal para {entry}")
        mask |= hit
    return mask


def execute(b, grid_dir, out, cfg, sets, dependent, samples, grid=None):
    """``cfg``: main (amostra, winsorizacao, variante, dependente), sets, seed, replicas, fe_bootstrap, vif_periods and the optional keys
    of v17 (top of this file). ``grid``: the configuration of the grid, for complete_columns and model_sets."""
    out.mkdir(parents=True, exist_ok=True)
    grid = grid or {}
    complete_columns, model_sets = grid.get("complete_columns"), grid.get("model_sets") or {}
    family = (cfg.get("multiple_testing") or {}).get("family")
    two_way_sd, raw_long_short, past_mean = cfg.get("two_way_magnitude"), cfg.get("raw_long_short"), cfg.get("past_mean")
    main_spec, names = cfg["main"], cfg["sets"]
    flag = samples[main_spec["amostra"]]
    yname = dependent[main_spec["dependente"]]
    grid = pd.read_csv(grid_dir / "dentro_da_amostra.csv")
    main = grid[np.logical_and.reduce([grid[k] == v for k, v in main_spec.items()]) & grid.conjunto.isin(names)].copy()
    cols = ["conjunto", "modelo", "variavel", "coef", "t", "t_duplo", "p_duplo_t", "p_t", "n", "companhias", "datas", "r2", "r2_tipo", "r2_incremental"]
    main = main[[c for c in cols if c in main.columns]]
    main["conjunto"] = pd.Categorical(main.conjunto, names)
    main["modelo"] = pd.Categorical(main.modelo, MODEL_ORDER)
    main = main.sort_values(["conjunto", "modelo", "variavel"])
    main["t_principal"] = np.where(main.modelo.astype(str) == "fama_macbeth", main.t, main.t_duplo)
    main["p_principal_student"] = np.where(main.modelo.astype(str) == "fama_macbeth", main.p_t, main.p_duplo_t)
    if family:
        tested = main["p_principal_student"].where(family_mask(main, family))
        main["p_holm"], main["p_bh"] = holm(tested), benjamini_hochberg(tested)
    main.to_csv(out / "tabela_principal.csv", index=False)
    rng = np.random.default_rng(cfg["seed"])
    company_rng = np.random.default_rng([cfg["seed"], 1]) if cfg.get("company_bootstrap") else None  # own stream: the date draws stay those of v16
    mags, boot, boot_company, dk, past = [], [], [], [], []
    for conjunto in names:
        by_model = model_sets.get(conjunto)
        d, y, xs = sample(b, sets, yname, conjunto, flag, complete_columns, by_model)
        xs_ols, xs_fe = regressors(by_model, OLS, xs), regressors(by_model, FE, xs)
        sd = by_date_demeaned(d, [y] + all_regressors(xs, by_model)).std()
        sd2 = demean(d, [y] + all_regressors(xs, by_model), FE_KEYS).std() if two_way_sd else None
        for r in main[main.conjunto == conjunto].itertuples():
            extra = {"p_holm": r.p_holm, "p_bh": r.p_bh} if family else {}
            if two_way_sd:
                fixed = str(r.modelo) == FE
                extra |= dict(dp_dois_sentidos=float(sd2[r.variavel]) if fixed else np.nan, efeito_1dp_dois_sentidos_pp=float(r.coef * sd2[r.variavel]) if fixed else np.nan,
                              dp_retorno_dois_sentidos=float(sd2[y]) if fixed else np.nan)
            mags.append(dict(conjunto=conjunto, modelo=str(r.modelo), variavel=r.variavel, coef=r.coef, dp_dentro_da_data=float(sd[r.variavel]),
                             efeito_1dp_pp=float(r.coef * sd[r.variavel]), dp_retorno_dentro_da_data=float(sd[y]),
                             t_principal=r.t_principal, p_principal_student=r.p_principal_student, **extra))
        G = len(pd.factorize(d["formation_date"].to_numpy())[1])
        W = WEBB[rng.integers(0, 6, size=(cfg["replicas"], G))]  # one draw per set, shared by both models
        boot += [dict(conjunto=conjunto, **x) for x in wild_bootstrap(d, y, xs_ols, W)]
        if cfg.get("fe_bootstrap"):
            boot += [dict(conjunto=conjunto, **x) for x in wild_bootstrap_fe(d, y, xs_fe, W)]
        if company_rng is not None:
            C = WEBB[company_rng.integers(0, 6, size=(cfg["replicas"], d["company_id"].nunique()))]
            boot_company += [dict(conjunto=conjunto, **x) for x in wild_bootstrap_cluster(d, y, xs_ols, C, "company_id", ["formation_date"], OLS)]
            boot_company += [dict(conjunto=conjunto, **x) for x in wild_bootstrap_cluster(d, y, xs_fe, C, "company_id", FE_KEYS, FE)]
        dk += dk_rows(d, y, xs, conjunto, by_model)
        if past_mean:
            past += [dict(conjunto=conjunto, **x) for x in past_mean_rows(d, y, xs, past_mean["minimum"])]
        print(f"{conjunto}: n={len(d)}, bootstrap e Driscoll-Kraay feitos", flush=True)
    pd.DataFrame(mags).to_csv(out / "magnitudes.csv", index=False)
    boot_table = pd.DataFrame(boot)
    if family:
        tested = boot_table["p_bootstrap"].where(family_mask(boot_table, family, strict=False))
        boot_table["p_holm"], boot_table["p_bh"] = holm(tested), benjamini_hochberg(tested)
    boot_table.to_csv(out / "bootstrap_selvagem.csv", index=False)
    pd.DataFrame(dk).to_csv(out / "driscoll_kraay.csv", index=False)
    if company_rng is not None:
        pd.DataFrame(boot_company).to_csv(out / "bootstrap_selvagem_companhia.csv", index=False)
    if past_mean:
        pd.DataFrame(past).to_csv(out / "media_do_passado.csv", index=False)
    pred = pd.read_parquet(grid_dir / "previsoes.parquet", filters=[(k, "==", v) for k, v in main_spec.items()])
    pred["formation_date"] = pd.to_datetime(pred["formation_date"])
    raw = b[["company_id", "formation_date", cfg["raw_return"]]].rename(columns={cfg["raw_return"]: "retorno_bruto"})
    tests, quint = oos_tests(pred, raw, cfg.get("cross_section_r2", False), raw_long_short)
    tests.to_csv(out / "fora_da_amostra_testes.csv", index=False)
    quint.to_csv(out / "quintis.csv", index=False)
    v = vifs(b, sets, names, cfg["vif_periods"], complete_columns)
    v.to_csv(out / "vif_por_periodo.csv", index=False)
    t0 = tests[(tests.minimo_treino == 0) & (tests.alvo == "winsorizado")]
    significant = lambda rows, m: sorted(f"{r['conjunto']}:{r['variavel']}" for r in rows if r["p_bootstrap"] < 0.05 and r["modelo"] == m)
    by_model = lambda m: significant(boot, m)
    adjusted = lambda p: {c: sorted(main[(main.conjunto == c) & (main[p] < 0.05)].apply(lambda r: f"{r.modelo}:{r.variavel}", axis=1).tolist()) for c in names}
    boot_adjusted = lambda p: sorted(f"{r.conjunto}:{r.modelo}:{r.variavel}" for r in boot_table[boot_table[p] < 0.05].itertuples())
    summary = {
        "especificacao_principal": main_spec, "semente": cfg["seed"], "replicas_bootstrap": cfg["replicas"],
        "linhas_por_conjunto": {c: int(sample(b, sets, yname, c, flag, complete_columns, model_sets.get(c))[0].shape[0]) for c in names},
        "tabela_principal_significativos_5pc_student": {c: sorted(main[(main.conjunto == c) & (main.p_principal_student < 0.05)]
                                                                  .apply(lambda r: f"{r.modelo}:{r.variavel}", axis=1).tolist()) for c in names},
        **({"familia_testes": int(main["p_holm"].notna().sum()), "tabela_principal_significativos_5pc_holm": adjusted("p_holm"),
            "tabela_principal_significativos_5pc_bh": adjusted("p_bh")} if family else {}),
        "bootstrap_p_menor_que_5pc": by_model("mqo_efeito_data"),
        **({"bootstrap_efeitos_fixos_p_menor_que_5pc": by_model("efeitos_fixos_companhia_data")} if cfg.get("fe_bootstrap") else {}),
        **({"bootstrap_significativos_5pc_holm": boot_adjusted("p_holm"), "bootstrap_significativos_5pc_bh": boot_adjusted("p_bh")} if family else {}),
        **({"bootstrap_companhia_p_menor_que_5pc": {m: significant(boot_company, m) for m in (OLS, FE)}} if company_rng is not None else {}),
        "r2_incremental_mqo": {c: float(main[(main.conjunto == c) & (main.modelo == "mqo_efeito_data")].r2_incremental.iloc[0]) for c in names},
        "fora_da_amostra_minimo_0_alvo_winsorizado": t0[["conjunto", "modelo", "r2_fora", "clark_west_t", "ic_medio", "ic_t", "long_short_medio_pp",
                                                        "long_short_t", *(["long_short_bruto_medio_pp", "long_short_bruto_t"] if raw_long_short else []),
                                                        *(["r2_transversal", "r2_transversal_t", "r2_transversal_p"] if cfg.get("cross_section_r2") else []),
                                                        "datas"]].round(4).to_dict("records"),
        "vif_maximo": {f"{r.periodo}|{r.conjunto}|{r.transformacao}": round(float(r.vif), 2)
                       for r in v.loc[v.groupby(["periodo", "conjunto", "transformacao"]).vif.idxmax()].itertuples()},
    }
    return summary
