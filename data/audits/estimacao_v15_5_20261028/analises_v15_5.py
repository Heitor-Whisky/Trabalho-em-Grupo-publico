"""Análises da especificação principal da v15.5 (revisão geral de 28/10/2026): tabela principal, magnitudes, inferência robusta e
testes fora da amostra.

Executar da raiz, depois da estimação v15.5, com MKL_THREADING_LAYER=sequential:
    python data/audits/estimacao_v15_5_20261028/analises_v15_5.py
Especificação principal (decisão do pesquisador de 28/10/2026): amostra desde_2012, retorno bruto dos três meses (winsorizado 1/99),
variante base, conjuntos básico, ampliado e mercado; MQO com efeito de data, efeitos fixos de companhia e data e Fama-MacBeth; t principal
agrupado por companhia e data (Cameron, Gelbach e Miller), com o valor-p pela t de Student com G − 1 graus de liberdade (estimar_v15_5.py).
Saídas em analises_v15_5/ (tudo determinístico; semente fixa no bootstrap):
- tabela_principal.csv: coeficiente, t por companhia, t duplo e o seu p pela t (painel); t e p pela t do Fama-MacBeth (Newey-West 1);
  n, companhias, datas, R² (total no MQO, within nos efeitos fixos) e o R² incremental do MQO sobre as dummies de data;
- magnitudes.csv: efeito de um desvio-padrão dentro da data de cada regressora, em pontos percentuais do retorno trimestral (coef × dp),
  e o desvio-padrão do retorno dentro da data, para comparação;
- bootstrap_selvagem.csv: p do wild cluster bootstrap restrito por data (WCR, pesos de Webb, B = 999, semente 20261028) do MQO com efeito
  de data, para cada coeficiente, ao lado do p do t por data (CR1). Os efeitos fixos de companhia exigiriam refazer a dupla projeção a
  cada réplica; ficam com o Driscoll-Kraay;
- driscoll_kraay.csv: t de Driscoll-Kraay (núcleo de Bartlett, defasagens 0, 1 e 3; sem fator de amostra pequena), MQO e efeitos fixos;
- fora_da_amostra_testes.csv e quintis.csv (a partir de previsoes.parquet: janela expansiva, treino só com retornos conhecidos, referência
  a média histórica do treino): R² fora da amostra, Clark-West (estatística ajustada da diferença de EQM, t pela série das médias por
  data com Newey-West 1, p unilateral pela normal), IC de Spearman médio por data e o seu t, e o retorno médio da carteira long-short do
  quintil 5 menos o quintil 1 da previsão (pp por trimestre, t Newey-West 1), com o alvo winsorizado e com o retorno bruto;
- vif_por_periodo.csv: VIF de cada conjunto na base completa e desde 2012, em nível e dentro da data;
- analises_v15_5.json: o resumo, com as contagens usadas.
"""
import importlib.util
import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
OUT = O / "analises_v15_5"
BASE = ROOT / "data/exports/mestrado_didatico_v15_5_20261028/base_principal.parquet"
GRID = O / "v15_5"
SEED, B_REPS, Z = 20261028, 999, 1.959963984540054
spec = importlib.util.spec_from_file_location("estimar_v15_5", O / "estimar_v15_5.py")
M5 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M5)
E = M5.E
SETS = ["basico", "ampliado", "mercado"]
MAIN = dict(amostra="desde_2012", winsorizacao="1_99", variante="base", dependente="retorno")
WEBB = np.array([-math.sqrt(1.5), -1.0, -math.sqrt(0.5), math.sqrt(0.5), 1.0, math.sqrt(1.5)])


def normal_p(t):
    return math.erfc(abs(t) / math.sqrt(2))


def sample(b, conjunto):
    y, xs = E.DEPENDENT["retorno"], E.SETS[conjunto]
    d = b[b["complete_" + conjunto].astype(bool) & ~b["formacao_2011"].astype(bool)].dropna(subset=[y] + xs).copy()
    return d, y, xs


def by_date_demeaned(d, cols):
    return d[cols] - d.groupby("formation_date")[cols].transform("mean")



def wild_bootstrap(d, y, xs, rng):
    """WCR wild cluster bootstrap by date of OLS with date effects (FWL: everything demeaned by date)."""
    Z_ = by_date_demeaned(d, [y] + xs)
    X, yy = Z_[xs].to_numpy(float), Z_[y].to_numpy(float)
    dates = d["formation_date"].to_numpy()
    codes, uniq = pd.factorize(dates)
    G = len(uniq)
    beta, e = E.ols(yy, X)
    se = E.cluster_se(X, e, dates)
    rows = []
    W = WEBB[rng.integers(0, 6, size=(B_REPS, G))]
    for k, v in enumerate(xs):
        others = [j for j in range(len(xs)) if j != k]
        br, er = E.ols(yy, X[:, others])
        fit = X[:, others] @ br
        tk = []
        for w in W:
            ys = fit + er * w[codes]
            bs, es = E.ols(ys, X)
            tk.append(bs[k] / E.cluster_se(X, es, dates)[k])
        tk = np.abs(np.array(tk))
        t_obs = beta[k] / se[k]
        rows.append(dict(variavel=v, coef=beta[k], t_data=t_obs, p_data_normal=normal_p(t_obs), p_bootstrap=float((tk >= abs(t_obs)).mean()),
                         replicas=B_REPS, datas=G, n=len(d)))
    return rows


def driscoll_kraay(X, e, dates, lags):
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


def dk_rows(d, y, xs, conjunto):
    rows = []
    dates = d["formation_date"].to_numpy()
    Z_ = by_date_demeaned(d, [y] + xs)
    X, yy = Z_[xs].to_numpy(float), Z_[y].to_numpy(float)
    b, e = E.ols(yy, X)
    W = E.demean(d, [y] + xs, ["company_id", "formation_date"])
    Xw, yw = W[xs].to_numpy(), W[y].to_numpy()
    bw, ew = E.ols(yw, Xw)
    for model, beta, XX, ee in (("mqo_efeito_data", b, X, e), ("efeitos_fixos_companhia_data", bw, Xw, ew)):
        ses = driscoll_kraay(XX, ee, dates, (0, 1, 3))
        for k, v in enumerate(xs):
            rows.append(dict(conjunto=conjunto, modelo=model, variavel=v, coef=beta[k], **{f"t_dk_L{L}": beta[k] / s[k] for L, s in ses.items()},
                             n=len(d), datas=len(np.unique(dates))))
    return rows


def nw_t(series, lags=1):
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


def oos_tests(pred, raw):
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
                ls = []
                for dt, x in q.groupby("formation_date"):
                    if len(x) < 10:
                        continue
                    qq = pd.qcut(x[model].rank(method="first"), 5, labels=False)
                    ls.append((dt, x.loc[qq == 4, target].mean() - x.loc[qq == 0, target].mean(),
                               *[x.loc[qq == j, target].mean() for j in range(5)]))
                lsd = pd.DataFrame(ls, columns=["formation_date", "q5_menos_q1", "q1", "q2", "q3", "q4", "q5"])
                ls_t, _ = nw_t(lsd["q5_menos_q1"].to_numpy())
                rows.append(dict(conjunto=conjunto, minimo_treino=minimo, modelo=model, alvo="winsorizado" if target == "y" else "bruto",
                                 n=len(q), datas=T, r2_fora=r2, clark_west_t=cw_t, clark_west_p_unilateral=0.5 * math.erfc(cw_t / math.sqrt(2)) if np.isfinite(cw_t) else np.nan,
                                 ic_medio=float(ic.mean()), ic_t=ic_t, ic_positivo_fracao=float((ic > 0).mean()),
                                 long_short_medio_pp=float(lsd["q5_menos_q1"].mean()), long_short_t=ls_t))
                quint.append(dict(conjunto=conjunto, minimo_treino=minimo, modelo=model, alvo="winsorizado" if target == "y" else "bruto",
                                  **{c: float(lsd[c].mean()) for c in ("q1", "q2", "q3", "q4", "q5", "q5_menos_q1")}, datas=len(lsd)))
    return pd.DataFrame(rows), pd.DataFrame(quint)


def vifs(b):
    rows = []
    for period, mask in (("completa", np.ones(len(b), bool)), ("desde_2012", ~b["formacao_2011"].astype(bool).to_numpy())):
        for conjunto in SETS:
            xs = E.SETS[conjunto]
            d = b[mask & b["complete_" + conjunto].astype(bool).to_numpy()].dropna(subset=xs)
            for label, x in (("nivel", d[xs]), ("dentro_da_data", by_date_demeaned(d, xs))):
                for v in xs:
                    others = x[[k for k in xs if k != v]].to_numpy(float)
                    design = np.column_stack([np.ones(len(x)), others])
                    yy = x[v].to_numpy(float)
                    beta = np.linalg.lstsq(design, yy, rcond=None)[0]
                    sst, sse = float(((yy - yy.mean()) ** 2).sum()), float(((yy - design @ beta) ** 2).sum())
                    rows.append(dict(periodo=period, conjunto=conjunto, transformacao=label, variavel=v, vif=sst / sse if sse > 0 else np.nan, n=len(d)))
    return pd.DataFrame(rows)


def main():
    OUT.mkdir(exist_ok=True)
    b = pd.read_parquet(BASE)
    b["formation_date"] = pd.to_datetime(b["formation_date"])
    grid = pd.read_csv(GRID / "dentro_da_amostra.csv")
    main = grid[np.logical_and.reduce([grid[k] == v for k, v in MAIN.items()]) & grid.conjunto.isin(SETS)].copy()
    cols = ["conjunto", "modelo", "variavel", "coef", "t", "t_duplo", "p_duplo_t", "p_t", "n", "companhias", "datas", "r2", "r2_tipo", "r2_incremental"]
    main = main[[c for c in cols if c in main.columns]]
    main["conjunto"] = pd.Categorical(main.conjunto, SETS)
    main["modelo"] = pd.Categorical(main.modelo, ["mqo_efeito_data", "efeitos_fixos_companhia_data", "fama_macbeth"])
    main = main.sort_values(["conjunto", "modelo", "variavel"])
    main["t_principal"] = np.where(main.modelo.astype(str) == "fama_macbeth", main.t, main.t_duplo)
    main["p_principal_student"] = np.where(main.modelo.astype(str) == "fama_macbeth", main.p_t, main.p_duplo_t)
    main.to_csv(OUT / "tabela_principal.csv", index=False)
    rng = np.random.default_rng(SEED)
    mags, boot, dk = [], [], []
    for conjunto in SETS:
        d, y, xs = sample(b, conjunto)
        sd = by_date_demeaned(d, [y] + xs).std()
        for r in main[main.conjunto == conjunto].itertuples():
            mags.append(dict(conjunto=conjunto, modelo=str(r.modelo), variavel=r.variavel, coef=r.coef, dp_dentro_da_data=float(sd[r.variavel]),
                             efeito_1dp_pp=float(r.coef * sd[r.variavel]), dp_retorno_dentro_da_data=float(sd[y]),
                             t_principal=r.t_principal, p_principal_student=r.p_principal_student))
        boot += [dict(conjunto=conjunto, **x) for x in wild_bootstrap(d, y, xs, rng)]
        dk += dk_rows(d, y, xs, conjunto)
        print(f"{conjunto}: n={len(d)}, bootstrap e Driscoll-Kraay feitos", flush=True)
    pd.DataFrame(mags).to_csv(OUT / "magnitudes.csv", index=False)
    pd.DataFrame(boot).to_csv(OUT / "bootstrap_selvagem.csv", index=False)
    pd.DataFrame(dk).to_csv(OUT / "driscoll_kraay.csv", index=False)
    pred = pd.read_parquet(GRID / "previsoes.parquet", filters=[("amostra", "==", MAIN["amostra"]), ("winsorizacao", "==", MAIN["winsorizacao"]),
                                                               ("variante", "==", MAIN["variante"]), ("dependente", "==", MAIN["dependente"])])
    pred["formation_date"] = pd.to_datetime(pred["formation_date"])
    raw = b[["company_id", "formation_date", "return_future_pct"]].rename(columns={"return_future_pct": "retorno_bruto"})
    tests, quint = oos_tests(pred, raw)
    tests.to_csv(OUT / "fora_da_amostra_testes.csv", index=False)
    quint.to_csv(OUT / "quintis.csv", index=False)
    v = vifs(b)
    v.to_csv(OUT / "vif_por_periodo.csv", index=False)
    t0 = tests[(tests.minimo_treino == 0) & (tests.alvo == "winsorizado")]
    summary = {
        "especificacao_principal": MAIN, "semente": SEED, "replicas_bootstrap": B_REPS,
        "linhas_por_conjunto": {c: int(sample(b, c)[0].shape[0]) for c in SETS},
        "tabela_principal_significativos_5pc_student": {c: sorted(main[(main.conjunto == c) & (main.p_principal_student < 0.05)]
                                                                  .apply(lambda r: f"{r.modelo}:{r.variavel}", axis=1).tolist()) for c in SETS},
        "bootstrap_p_menor_que_5pc": sorted(f"{r['conjunto']}:{r['variavel']}" for r in boot if r["p_bootstrap"] < 0.05),
        "r2_incremental_mqo": {c: float(main[(main.conjunto == c) & (main.modelo == "mqo_efeito_data")].r2_incremental.iloc[0]) for c in SETS},
        "fora_da_amostra_minimo_0_alvo_winsorizado": t0[["conjunto", "modelo", "r2_fora", "clark_west_t", "ic_medio", "ic_t", "long_short_medio_pp",
                                                        "long_short_t", "datas"]].round(4).to_dict("records"),
        "vif_maximo": {f"{r.periodo}|{r.conjunto}|{r.transformacao}": round(float(r.vif), 2)
                       for r in v.loc[v.groupby(["periodo", "conjunto", "transformacao"]).vif.idxmax()].itertuples()},
    }
    (OUT / "analises_v15_5.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps(summary, ensure_ascii=False, default=str)[:3000])


if __name__ == "__main__":
    main()
