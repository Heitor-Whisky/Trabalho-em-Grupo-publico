"""Auditoria independente v12.3 - área 5: reestimação dentro da amostra e coerência da grade de robustez.

Executar da raiz do projeto (MKL_THREADING_LAYER=sequential é obrigatório neste computador):
    PYTHONUTF8=1 MKL_THREADING_LAYER=sequential python data/audits/auditoria_independente_v12_3_20261018/auditar_estimacao.py
Código próprio (numpy/pandas), sem importar o estimador oficial. Convenções usadas:
- MQO agrupado com efeito de data (dummies) e erro-padrão agrupado por companhia, CR1: G/(G-1)·(N-1)/(N-K), K com as dummies;
- efeitos fixos de companhia e data por projeções alternadas (tolerância 1e-12), erro agrupado por companhia com K = regressoras;
- Fama-MacBeth: MQO por data (com constante, datas com mais de K+2 linhas), média das inclinações, Newey-West com 1 defasagem
  (peso de Bartlett 1/2); também o erro sem correção, como referência.
Saídas nesta pasta: estimacao_reestimada.csv, estimacao_comparacao_oficial.csv, estimacao_grade_robustez.csv, resultado_estimacao.json.
"""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path.cwd()
OUT = ROOT / "data/audits/auditoria_independente_v12_3_20261018"
B3 = ROOT / "data/exports/mestrado_didatico_v12_3_20261018/base_principal.parquet"
EST3 = ROOT / "data/audits/estimacao_v12_3_20261018/v12_3/dentro_da_amostra.csv"
EST2 = ROOT / "data/audits/estimacao_v12_2_20261017/v12_2/dentro_da_amostra.csv"
SAME3 = ROOT / "data/audits/estimacao_v12_3_20261018/v12_3_mesma_amostra/comparacao_mesma_amostra.csv"
SAME2 = ROOT / "data/audits/estimacao_v12_2_20261017/v12_2_mesma_amostra/comparacao_mesma_amostra.csv"
Y = "return_future_pct_winsor"
BASIC = ["roa_pct_winsor", "equity_assets_pct_winsor", "ln_assets"]
EXP = BASIC + ["cfo_assets_pct_winsor", "revenue_growth_pct_winsor", "debt_assets_pct_winsor"]
MKT = EXP + ["ln_me", "bm_winsor", "mom_pct_winsor", "beta_capm_winsor"]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def cluster_cov(X, e, g):
    n, k = X.shape
    XtX_inv = np.linalg.inv(X.T @ X)
    codes, uniq = pd.factorize(g)
    G = len(uniq)
    S = np.zeros((G, k))
    np.add.at(S, codes, X * e[:, None])
    meat = S.T @ S
    c = G / (G - 1) * (n - 1) / (n - k)
    return c * XtX_inv @ meat @ XtX_inv


def pooled(d, y, xs):
    D = pd.get_dummies(d["formation_date"], drop_first=True, dtype=float).to_numpy()
    X = np.column_stack([np.ones(len(d)), d[xs].to_numpy(float), D])
    yv = d[y].to_numpy(float)
    b = np.linalg.solve(X.T @ X, X.T @ yv)
    e = yv - X @ b
    V = cluster_cov(X, e, d["company_id"].to_numpy())
    se = np.sqrt(np.diag(V))
    return {x: (b[i + 1], se[i + 1]) for i, x in enumerate(xs)}


def two_way(d, y, xs):
    W = d[[y] + xs].astype(float).copy()
    f, t = d["company_id"].to_numpy(), d["formation_date"].to_numpy()
    for _ in range(500):
        old = W.to_numpy().copy()
        W = W - W.groupby(f).transform("mean")
        W = W - W.groupby(t).transform("mean")
        if np.max(np.abs(W.to_numpy() - old)) < 1e-12:
            break
    X, yv = W[xs].to_numpy(), W[y].to_numpy()
    b = np.linalg.solve(X.T @ X, X.T @ yv)
    e = yv - X @ b
    V = cluster_cov(X, e, f)
    se = np.sqrt(np.diag(V))
    return {x: (b[i], se[i]) for i, x in enumerate(xs)}


def fama_macbeth(d, y, xs):
    slopes = []
    for _, g in d.groupby("formation_date"):
        if len(g) > len(xs) + 2:
            X = np.column_stack([np.ones(len(g)), g[xs].to_numpy(float)])
            b = np.linalg.lstsq(X, g[y].to_numpy(float), rcond=None)[0]
            slopes.append(b[1:])
    S = np.array(slopes)
    T = len(S)
    m = S.mean(0)
    e = S - m
    g0 = (e * e).sum(0) / T
    g1 = (e[1:] * e[:-1]).sum(0) / T
    se_nw = np.sqrt((g0 + 2 * 0.5 * g1) / T)
    se_plain = S.std(0, ddof=1) / np.sqrt(T)
    return {x: (m[i], se_nw[i], se_plain[i], T) for i, x in enumerate(xs)}


def estimate(d, xs, label):
    d = d.dropna(subset=[Y] + xs)
    rows = []
    for name, fn in [("mqo_efeito_data", pooled), ("efeitos_fixos_companhia_data", two_way)]:
        for x, (b, s) in fn(d, Y, xs).items():
            rows.append(dict(conjunto=label, modelo=name, variavel=x, coef=b, ep=s, t=b / s, n=len(d), companhias=d["company_id"].nunique()))
    for x, (b, s, sp, T) in fama_macbeth(d, Y, xs).items():
        rows.append(dict(conjunto=label, modelo="fama_macbeth", variavel=x, coef=b, ep=s, t=b / s, t_sem_nw=b / sp, n=len(d), companhias=d["company_id"].nunique(), datas=T))
    return rows


def main():
    res = {"inputs": {str(p.relative_to(ROOT)): sha(p) for p in [B3, EST3, EST2, SAME3]}}
    cols = ["company_id", "formation_date", Y, "complete_basico", "complete_ampliado", "complete_mercado", "equity_total", "market_value",
            "preco_abaixo_1"] + list(dict.fromkeys(MKT)) + [c + "_w25" for c in MKT if c.endswith("_winsor")] + [Y + "_w25"]
    b = pd.read_parquet(B3, columns=list(dict.fromkeys(cols)))
    rows = []
    rows += estimate(b[b["complete_basico"]], BASIC, "basico")
    rows += estimate(b[b["complete_ampliado"]], EXP, "ampliado")
    rows += estimate(b[b["complete_mercado"]], MKT, "mercado")
    mine = pd.DataFrame(rows)
    mine.to_csv(OUT / "estimacao_reestimada.csv", index=False)
    off = pd.read_csv(EST3)
    main_off = off[(off.winsorizacao == "1_99") & (off.variante == "base") & (off.amostra == "completa") & (off.dependente == "retorno")]
    cmp_ = mine.merge(main_off[["conjunto", "modelo", "variavel", "coef", "t", "n"]], on=["conjunto", "modelo", "variavel"], suffixes=("", "_oficial"), how="left")
    cmp_["dif_t"] = cmp_["t"] - cmp_["t_oficial"]
    cmp_["dif_coef_rel"] = (cmp_["coef"] - cmp_["coef_oficial"]).abs() / cmp_["coef_oficial"].abs().clip(lower=1e-12)
    cmp_.to_csv(OUT / "estimacao_comparacao_oficial.csv", index=False)
    res["max_abs_dif_t_vs_oficial"] = float(cmp_["dif_t"].abs().max())
    res["max_dif_coef_relativa_vs_oficial"] = float(cmp_["dif_coef_rel"].max())
    res["n_confere"] = bool((cmp_["n"] == cmp_["n_oficial"]).all())
    res["t_reestimados"] = {f"{r.conjunto}|{r.modelo}|{r.variavel}": round(r.t, 2) for r in cmp_.itertuples()}
    res["fm_t_sem_newey_west_mercado"] = {r.variavel: round(r.t_sem_nw, 2) for r in mine[(mine.conjunto == "mercado") & (mine.modelo == "fama_macbeth")].itertuples()}

    # independent robustness: w25 basic, sem_preco_abaixo_1 basic, bm with negative equity (v12.2 rule) on the mercado set
    w = b[b["complete_basico"]].rename(columns={Y + "_w25": "_y"})
    r25 = []
    d25 = w.dropna(subset=["_y"] + [c + "_w25" if c.endswith("_winsor") else c for c in BASIC]).copy()
    d25[Y] = d25["_y"]
    for c in BASIC:
        if c.endswith("_winsor"):
            d25[c] = d25[c + "_w25"]
    r25 = {f"{x['modelo']}|{x['variavel']}": round(x["t"], 2) for x in estimate(d25, BASIC, "basico_w25")}
    res["basico_w25_t"] = r25
    sp = b[b["complete_basico"] & ~b["preco_abaixo_1"].fillna(False).astype(bool)]
    res["basico_sem_preco_abaixo_1_t"] = {f"{x['modelo']}|{x['variavel']}": round(x["t"], 2) for x in estimate(sp, BASIC, "sp")}
    res["basico_sem_preco_abaixo_1_linhas"] = int(len(sp))
    v = b.copy()
    v["bm_neg"] = v["equity_total"] / v["market_value"].where(v["market_value"] > 0)
    g = v.groupby("formation_date")["bm_neg"]
    v["bm_neg_w"] = v["bm_neg"].clip(g.transform(lambda s: s.quantile(0.01)), g.transform(lambda s: s.quantile(0.99)))
    ok = v["complete_ampliado"] & np.isfinite(v["ln_me"]) & np.isfinite(v["bm_neg_w"]) & np.isfinite(v["mom_pct_winsor"]) & np.isfinite(v["beta_capm_winsor"])
    xs = [c if c != "bm_winsor" else "bm_neg_w" for c in MKT]
    res["bm_com_pl_negativo_linhas"] = int(ok.sum())
    res["bm_com_pl_negativo_t"] = {f"{x['modelo']}|{x['variavel']}": round(x["t"], 2) for x in estimate(v[ok], xs, "bmneg")}
    ml = b[b["complete_mercado"]]
    res["mesmas_linhas_mercado_basico_t"] = {f"{x['modelo']}|{x['variavel']}": round(x["t"], 2) for x in estimate(ml, BASIC, "ml")}

    # sensitivity to the two capitalization findings of this audit (requires auditar_capitalizacao.py run first)
    conf = OUT / "cap_cotahist_conferencia.csv"
    if conf.exists():
        cc = pd.read_csv(conf)
        ig = cc[(cc.company_id == "BR_CVM_008672") & cc.ano_mes.isin(["2021-12", "2022-03", "2022-06"])]
        lim = pd.read_parquet(ROOT / "data/exports/mestrado_didatico_v12_3_20261018/limites_winsorizacao.parquet")
        lim = lim[lim.variable == "bm"].assign(formation_date=lambda x: pd.to_datetime(x.signal_date))[["formation_date", "lower", "upper"]]
        s = b[b["complete_mercado"]].copy()
        s["_am"] = pd.to_datetime(s["formation_date"]).dt.strftime("%Y-%m")
        s = s.merge(lim, on="formation_date", how="left")
        for r in ig.itertuples():
            i = (s.company_id == r.company_id) & (s._am == r.ano_mes)
            s.loc[i, "ln_me"] = np.log(r.me_cotahist)
            s.loc[i, "bm_winsor"] = np.clip(s.loc[i, "equity_total"] / r.me_cotahist, s.loc[i, "lower"], s.loc[i, "upper"])
        alt = pd.DataFrame(estimate(s, MKT, "mercado_iguatemi_unit"))
        base_m = mine[mine.conjunto == "mercado"].set_index(["modelo", "variavel"])["t"]
        res["sensibilidade_iguatemi_unit_linhas"] = int(len(ig))
        res["sensibilidade_iguatemi_unit_max_abs_dif_t"] = float((alt.set_index(["modelo", "variavel"])["t"] - base_m).abs().max())
    od = b[b["complete_basico"] & ~((b.company_id == "BR_CVM_020125") & (pd.to_datetime(b.formation_date) == "2026-06-30"))]
    alt = pd.DataFrame(estimate(od, BASIC, "basico_sem_odontoprev_2026_06"))
    base_b = mine[mine.conjunto == "basico"].set_index(["modelo", "variavel"])["t"]
    res["sensibilidade_odontoprev_2026_06_max_abs_dif_t_basico"] = float((alt.set_index(["modelo", "variavel"])["t"] - base_b).abs().max())

    # basic/expanded identical to v12.2
    o2 = pd.read_csv(EST2)
    k = ["modelo", "variavel", "amostra", "dependente", "conjunto"]
    a3 = off[(off.winsorizacao == "1_99") & (off.variante == "base") & off.conjunto.isin(["basico", "ampliado"])]
    a2 = o2[o2.conjunto.isin(["basico", "ampliado"])]
    m = a3.merge(a2, on=k, suffixes=("_3", "_2"))
    res["basico_ampliado_linhas_comparadas_v12_2"] = int(len(m))
    res["basico_ampliado_linhas_v12_3_sem_par"] = int(len(a3) - len(m))
    res["basico_ampliado_amostras_sem_par"] = sorted(set(a3.amostra) - set(a2.amostra))
    res["basico_ampliado_max_abs_dif_t"] = float((m["t_3"] - m["t_2"]).abs().max())
    res["basico_ampliado_max_abs_dif_coef"] = float((m["coef_3"] - m["coef_2"]).abs().max())
    # mercado v12.2 vs v12.3 (main)
    mk = off[(off.winsorizacao == "1_99") & (off.variante == "base") & (off.amostra == "completa") & (off.dependente == "retorno") & (off.conjunto == "mercado")]
    mk2 = o2[(o2.amostra == "completa") & (o2.dependente == "retorno") & (o2.conjunto == "mercado")]
    mm = mk.merge(mk2, on=["modelo", "variavel"], suffixes=("_v12_3", "_v12_2"))
    res["mercado_t_v12_2_vs_v12_3"] = {f"{r.modelo}|{r.variavel}": [round(r.t_v12_2, 2), round(r.t_v12_3, 2)] for r in mm.itertuples()}
    res["mercado_n"] = {"v12_2": int(mk2["n"].iloc[0]), "v12_3": int(mk["n"].iloc[0])}

    # robustness grid
    grid = off.groupby(["winsorizacao", "variante", "conjunto", "dependente", "amostra"]).agg(linhas=("t", "size"), n=("n", "max"), n_min=("n", "min"),
                                                                                       t_nulos=("t", lambda s: int(s.isna().sum()))).reset_index()
    grid.to_csv(OUT / "estimacao_grade_robustez.csv", index=False)
    need = ["base", "mesmas_linhas_mercado", "bm_com_pl_negativo", "convencao_ff3", "limiar_3pp", "limiar_5pp_recalculado", "limiar_10pp"]
    res["variantes_presentes"] = sorted(off.variante.unique())
    res["variantes_ausentes"] = [x for x in need if x not in set(off.variante)]
    res["w25_conjuntos"] = sorted(off[off.winsorizacao == "2_5_97_5"].conjunto.unique())
    res["grade_t_nulos"] = int(grid["t_nulos"].sum())
    ret = off[(off.dependente == "retorno") & (off.amostra == "completa") & (off.winsorizacao == "1_99")]
    res["n_por_variante_retorno"] = ret.groupby(["variante", "conjunto"])["n"].max().astype(int).reset_index().to_dict("records")
    piv = ret[ret.conjunto == "mercado"].pivot_table(index=["modelo", "variavel"], columns="variante", values="t").round(2)
    piv.to_csv(OUT / "estimacao_variantes_mercado_t.csv")
    res["variantes_mercado_max_abs_dif_t_vs_base"] = {c: float((piv[c] - piv["base"]).abs().max()) for c in piv.columns if c != "base"}
    # same-sample comparison numbers quoted in the LEIA_ME
    s3 = pd.read_csv(SAME3)
    sel = s3[(s3.amostra == "completa") & (s3.dependente == "retorno") & (s3.minimo_treino == 0)]
    res["mesma_amostra_retorno_min0"] = sel[["modelo", "par", "n", "dm_p", "delta_r2"]].round(4).to_dict("records")
    if SAME2.exists():
        s2 = pd.read_csv(SAME2)
        sel2 = s2[(s2.amostra == "completa") & (s2.dependente == "retorno") & (s2.minimo_treino == 0)]
        res["mesma_amostra_v12_2_retorno_min0"] = sel2[["modelo", "par", "n", "dm_p"]].round(4).to_dict("records")
    (OUT / "resultado_estimacao.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in res.items() if k not in ("inputs", "t_reestimados")}, ensure_ascii=False, indent=1, default=str))
    print(cmp_[["conjunto", "modelo", "variavel", "t", "t_oficial", "dif_t"]].round(3).to_string())


if __name__ == "__main__":
    main()
