"""Estimação e avaliação fora da amostra sobre uma base didática congelada (fase 9 do plano v11).

Executar da raiz: python data/audits/estimacao_v11_20261004/estimar.py <pasta_da_base> <pasta_de_saida>
Ex.: python data/audits/estimacao_v11_20261004/estimar.py data/exports/mestrado_didatico_v11_20261004 data/audits/estimacao_v11_20261004/v11
Só lê a base (base_principal.parquet); não muda nada nela. Especificação aprovada no plano v11 (contraponto 9):
- variável dependente: retorno de 3 meses winsorizado (return_future_pct_winsor); robustez: excesso sobre o Ibovespa
  (excess_return_pct_winsor);
- regressoras: conjuntos 'basico' (ROA, PL/ativo, ln ativo) e 'ampliado' (+ FCO/ativo, crescimento da receita, dívida/ativo),
  nas versões winsorizadas, só nas linhas completas do conjunto (complete_<conjunto>);
- dentro da amostra (descritivo): MQO agrupado com efeito de data (erro-padrão agrupado por companhia), efeitos fixos de
  companhia e de data (within, erro-padrão agrupado por companhia) e Fama-MacBeth (média das inclinações por data, erro-padrão
  de Newey-West com 1 defasagem);
- fora da amostra: janela expansiva; em cada data de teste t (formações a partir de 2020-03-31), o treino usa só as linhas cujo
  retorno já era conhecido (return_known_date <= t). Modelos: MQO agrupado (intercepto comum), efeitos fixos (intercepto da
  companhia estimado no treino; sem histórico, o comum) e Fama-MacBeth (média das inclinações das datas já conhecidas). Referência:
  a média histórica do treino. Medidas: R² fora da amostra (Campbell e Thompson), EQM, EAM e acerto do sinal; por ano também;
- mínimo de observações contado com a informação até t (0, 16 e 20 linhas da companhia no treino conhecido até t). Ele define QUAIS
  companhias têm previsão avaliada (só as linhas de teste são filtradas); o treino, os coeficientes e a média histórica usam todo o
  treino elegível, sem o mesmo corte. Não é, portanto, a versão preditiva exata dos cenários minimo_16_obs e minimo_20_obs da base,
  que retiram a companhia também do treino. A versão que restringe treino e teste está em comparar_mesma_amostra.py
  (aplicacao_minimo = treino_e_teste). Errata da v11.2 (reavaliação independente de 05/10/2026);
- amostras: a completa e a sem as companhias novas da v11 (coluna new_v11; contraponto 10 do plano), porque as 32 entram quase
  só no período de teste e mudam a composição do teste.
Sem bibliotecas além de numpy/pandas (o ambiente do projeto não tem statsmodels/scipy); p-valores pela normal.
Saídas: dentro_da_amostra.csv, fora_da_amostra.csv, fora_da_amostra_por_ano.csv, previsoes.parquet, resumo.json e LEIA_ME.md.
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

SETS = {"basico": ["roa_pct_winsor", "equity_assets_pct_winsor", "ln_assets"],
        "ampliado": ["roa_pct_winsor", "equity_assets_pct_winsor", "ln_assets", "cfo_assets_pct_winsor", "revenue_growth_pct_winsor", "debt_assets_pct_winsor"]}
DEPENDENT = {"retorno": "return_future_pct_winsor", "excesso_ibov": "excess_return_pct_winsor"}
TEST_START = pd.Timestamp("2020-03-31")
MINIMUMS = [0, 16, 20]  # the minimum-observation scenarios of the base, counted on the training set only
SAMPLES = {"completa": None, "sem_novas_v11": "new_v11"}  # counterpoint 10: the 32 new companies fall mostly in the test period


def normal_p(t):
    return math.erfc(abs(t) / math.sqrt(2))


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


def in_sample(d, y, xs):
    rows = []
    # Pooled OLS with date effects.
    dates = pd.get_dummies(d["formation_date"], drop_first=True, dtype=float)
    X = np.column_stack([np.ones(len(d)), d[xs].to_numpy(float), dates.to_numpy()])
    beta, resid = ols(d[y].to_numpy(float), X)
    se = cluster_se(X, resid, d["company_id"].to_numpy())
    r2 = 1 - (resid @ resid) / ((d[y] - d[y].mean()) ** 2).sum()
    rows += [dict(modelo="mqo_efeito_data", variavel=v, coef=beta[i + 1], ep=se[i + 1], t=beta[i + 1] / se[i + 1], p=normal_p(beta[i + 1] / se[i + 1]),
                  n=len(d), companhias=d["company_id"].nunique(), r2=r2) for i, v in enumerate(xs)]
    # Two-way fixed effects (company and date).
    W = demean(d, [y] + xs, ["company_id", "formation_date"])
    beta, resid = ols(W[y].to_numpy(), W[xs].to_numpy())
    se = cluster_se(W[xs].to_numpy(), resid, d["company_id"].to_numpy())
    r2w = 1 - (resid @ resid) / (W[y] ** 2).sum()
    rows += [dict(modelo="efeitos_fixos_companhia_data", variavel=v, coef=beta[i], ep=se[i], t=beta[i] / se[i], p=normal_p(beta[i] / se[i]),
                  n=len(d), companhias=d["company_id"].nunique(), r2=r2w) for i, v in enumerate(xs)]
    # Fama-MacBeth with Newey-West (1 lag).
    slopes = []
    for _, g in d.groupby("formation_date"):
        if len(g) > len(xs) + 2:
            b, _ = ols(g[y].to_numpy(float), np.column_stack([np.ones(len(g)), g[xs].to_numpy(float)]))
            slopes.append(b[1:])
    S = np.array(slopes)
    mean = S.mean(axis=0)
    e = S - mean
    T = len(S)
    var = (e * e).sum(axis=0) / T
    if T > 1:
        var += 2 * (1 - 1 / 2) * (e[1:] * e[:-1]).sum(axis=0) / T
    se = np.sqrt(var / T)
    rows += [dict(modelo="fama_macbeth", variavel=v, coef=mean[i], ep=se[i], t=mean[i] / se[i], p=normal_p(mean[i] / se[i]), n=len(d),
                  companhias=d["company_id"].nunique(), datas=T) for i, v in enumerate(xs)]
    return rows


def out_of_sample(d, y, xs, minimum):
    preds = []
    dates = sorted(d["formation_date"].unique())
    for t in [x for x in dates if x >= TEST_START]:
        train = d[d["return_known_date"] <= t]
        test = d[d["formation_date"] == t]
        if len(train) < 50 or test.empty:
            continue
        counts = train.groupby("company_id").size()
        if minimum:
            test = test[test["company_id"].map(counts).fillna(0) >= minimum]
            if test.empty:
                continue
        base = train[y].mean()
        Xtr = np.column_stack([np.ones(len(train)), train[xs].to_numpy(float)])
        b_pool, _ = ols(train[y].to_numpy(float), Xtr)
        Xte = np.column_stack([np.ones(len(test)), test[xs].to_numpy(float)])
        W = train[[y] + xs] - train.groupby("company_id")[[y] + xs].transform("mean")
        b_fe, _ = ols(W[y].to_numpy(float), W[xs].to_numpy(float))
        alpha = (train.groupby("company_id")[y].mean() - train.groupby("company_id")[xs].mean() @ b_fe)
        common = train[y].mean() - train[xs].mean().to_numpy() @ b_fe
        fe = test["company_id"].map(alpha).fillna(common).to_numpy() + test[xs].to_numpy(float) @ b_fe
        slopes = []
        for _, g in train.groupby("formation_date"):
            if len(g) > len(xs) + 2:
                slopes.append(ols(g[y].to_numpy(float), np.column_stack([np.ones(len(g)), g[xs].to_numpy(float)]))[0])
        b_fm = np.mean(slopes, axis=0)
        preds.append(pd.DataFrame({"company_id": test["company_id"].to_numpy(), "formation_date": t, "y": test[y].to_numpy(float),
                                   "media_historica": base, "mqo_agrupado": Xte @ b_pool, "efeitos_fixos": fe, "fama_macbeth": Xte @ b_fm,
                                   "linhas_treino": len(train), "datas_treino_fm": len(slopes)}))
    return pd.concat(preds, ignore_index=True) if preds else pd.DataFrame()


def scores(p, label):
    rows = []
    for model in ["mqo_agrupado", "efeitos_fixos", "fama_macbeth"]:
        err, ref = p["y"] - p[model], p["y"] - p["media_historica"]
        rows.append(dict(modelo=model, r2_fora=1 - (err ** 2).sum() / (ref ** 2).sum(), eqm=(err ** 2).mean(), eqm_media=(ref ** 2).mean(),
                         eam=err.abs().mean(), acerto_sinal=(np.sign(p[model]) == np.sign(p["y"])).mean(), n=len(p),
                         datas=p["formation_date"].nunique(), companhias=p["company_id"].nunique(), **label))
    return rows


def main():
    base_dir, out = Path(sys.argv[1]), Path(sys.argv[2])
    out.mkdir(parents=True, exist_ok=True)
    b = pd.read_parquet(base_dir / "base_principal.parquet")
    b["formation_date"] = pd.to_datetime(b["formation_date"])
    b["return_known_date"] = pd.to_datetime(b["return_known_date"])
    inside, oos, by_year, all_preds = [], [], [], []
    for amostra, flag in SAMPLES.items():
        sample = b if flag is None or flag not in b else b[~b[flag].fillna(False).astype(bool)]
        for yname, y in DEPENDENT.items():
            if y not in sample:
                continue
            for sname, xs in SETS.items():
                d = sample[sample[f"complete_{sname}"].astype(bool)].dropna(subset=[y] + xs).copy()
                inside += [dict(r, amostra=amostra, dependente=yname, conjunto=sname) for r in in_sample(d, y, xs)]
                for minimum in MINIMUMS:
                    p = out_of_sample(d, y, xs, minimum)
                    if p.empty:
                        continue
                    label = dict(amostra=amostra, dependente=yname, conjunto=sname, minimo_treino=minimum)
                    oos += scores(p, label)
                    for year, g in p.groupby(p["formation_date"].dt.year):
                        by_year += scores(g, {**label, "ano": year})
                    all_preds.append(p.assign(**label))
    pd.DataFrame(inside).to_csv(out / "dentro_da_amostra.csv", index=False)
    pd.DataFrame(oos).to_csv(out / "fora_da_amostra.csv", index=False)
    pd.DataFrame(by_year).to_csv(out / "fora_da_amostra_por_ano.csv", index=False)
    pd.concat(all_preds).to_parquet(out / "previsoes.parquet", index=False)
    summary = {"base": str(base_dir), "linhas_base": len(b), "inicio_teste": str(TEST_START.date()), "minimos_treino": MINIMUMS,
               "fora_da_amostra": pd.DataFrame(oos).round(4).to_dict("records")}
    (out / "resumo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(pd.DataFrame(oos).round(4).to_string())


if __name__ == "__main__":
    main()
