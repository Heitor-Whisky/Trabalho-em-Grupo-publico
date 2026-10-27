"""Estimação da base v15.3: a da v15.2 (data/audits/estimacao_v15_2_20261026/estimar_v15_2.py e, por ela, as regras da v15.1, da v15, da
v14.1, da v14, da v13, da v12.4, da v12.3 e da v11: modelos, grade, winsorização, amostras e variantes), sem mudança de regra, com dois
erros-padrão a mais por coeficiente no MQO com efeito de data e nos efeitos fixos de companhia e data (achado da auditoria da base v15.2
de 27/10/2026: os t publicados agrupam só por companhia, e os retornos de um mesmo trimestre andam juntos):
- por data (ep_data, t_data, p_data): Liang-Zeger com as datas de formação como grupos e o fator de amostra pequena do cluster_se da v11,
  g/(g − 1) · (n − 1)/(n − k), com g = número de datas;
- por companhia e por data (ep_duplo, t_duplo, p_duplo): Cameron, Gelbach e Miller (2011), V = Vc + Vd − Vcd, cada parte com o fator do
  seu número de grupos (na interseção companhia × data cada grupo é uma linha). Quando o elemento da diagonal sai menor ou igual a zero,
  usa-se a maior das duas variâncias de um só agrupamento, e ep_duplo_ajustado fica verdadeiro.
O coef, o ep, o t e o p de antes (agrupados por companhia) não mudam: in_sample abaixo é o da v11 com as colunas novas, e main confere, antes
da grade, que ele reproduz o in_sample da v11 numa especificação (conjunto mercado da amostra completa): as mesmas chaves, os mesmos inteiros
e textos e os mesmos números até a tolerância relativa de 1e-9. A tolerância é a da comparação com a v15.2; a MKL do Windows não garante os
mesmos últimos algarismos em duas chamadas iguais (na primeira rodada, um ep diferiu no 14º algarismo). As colunas novas vêm logo depois de
r2 em dentro_da_amostra.csv; no Fama-MacBeth (Newey-West com 1 defasagem) ficam vazias. Nada muda fora da amostra.
Formação: as variantes de limiar continuam as da formação v15.1 (momento e beta não dependem da capitalização), e a de 5 pp lê a formação
v15.3, que só troca o valor de mercado (data/audits/formacao_v15_3_20261027).

Executar da raiz, com MKL_THREADING_LAYER=sequential:
    python data/audits/estimacao_v15_3_20261027/estimar_v15_3.py data/exports/mestrado_didatico_v15_3_20261027 data/audits/estimacao_v15_3_20261027/v15_3
Mesmas observações (básico × ampliado × mercado), com o script da v12:
    python data/audits/estimacao_v12_20261017/comparar_mesma_amostra_v12.py data/exports/mestrado_didatico_v15_3_20261027 data/audits/estimacao_v15_3_20261027/v15_3_mesma_amostra
"""
import importlib.util
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path.cwd()
spec = importlib.util.spec_from_file_location("estimar_v15_2", ROOT / "data/audits/estimacao_v15_2_20261026/estimar_v15_2.py")
V152 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(V152)
V = V152.V
E = V.E
ORIGINAL_IN_SAMPLE = E.in_sample
V.MAIN_FORMATION = ROOT / "data/audits/formacao_v15_3_20261027/resultado/painel_formacao.parquet"
REL_TOL = 1e-9  # same_as_v11: the tolerance of comparar_resultados_v15_3_v15_2.py


def cluster_cov(X, resid, groups):
    """Liang-Zeger covariance (whole matrix) with the small-sample factor of cluster_se of v11."""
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


def _extra(coef, se_date, se_two, adjusted):
    t_date, t_two = coef / se_date, coef / se_two
    return dict(ep_data=se_date, t_data=t_date, p_data=E.normal_p(t_date), ep_duplo=se_two, t_duplo=t_two, p_duplo=E.normal_p(t_two),
                ep_duplo_ajustado=bool(adjusted))


def in_sample(d, y, xs):
    """in_sample of v11 (same operations, same order) with the date-clustered and two-way standard errors of the two panel models."""
    rows = []
    company, date = d["company_id"].to_numpy(), d["formation_date"].to_numpy()
    # Pooled OLS with date effects.
    dates = pd.get_dummies(d["formation_date"], drop_first=True, dtype=float)
    X = np.column_stack([np.ones(len(d)), d[xs].to_numpy(float), dates.to_numpy()])
    beta, resid = E.ols(d[y].to_numpy(float), X)
    se = E.cluster_se(X, resid, company)
    se_d, se_2, adj = two_way(X, resid, company, date, slice(1, len(xs) + 1))
    r2 = 1 - (resid @ resid) / ((d[y] - d[y].mean()) ** 2).sum()
    rows += [dict(modelo="mqo_efeito_data", variavel=v, coef=beta[i + 1], ep=se[i + 1], t=beta[i + 1] / se[i + 1], p=E.normal_p(beta[i + 1] / se[i + 1]),
                  n=len(d), companhias=d["company_id"].nunique(), r2=r2, **_extra(beta[i + 1], se_d[i], se_2[i], adj[i])) for i, v in enumerate(xs)]
    # Two-way fixed effects (company and date).
    W = E.demean(d, [y] + xs, ["company_id", "formation_date"])
    Xw = W[xs].to_numpy()
    beta, resid = E.ols(W[y].to_numpy(), Xw)
    se = E.cluster_se(Xw, resid, company)
    se_d, se_2, adj = two_way(Xw, resid, company, date, slice(0, len(xs)))
    r2w = 1 - (resid @ resid) / (W[y] ** 2).sum()
    rows += [dict(modelo="efeitos_fixos_companhia_data", variavel=v, coef=beta[i], ep=se[i], t=beta[i] / se[i], p=E.normal_p(beta[i] / se[i]),
                  n=len(d), companhias=d["company_id"].nunique(), r2=r2w, **_extra(beta[i], se_d[i], se_2[i], adj[i])) for i, v in enumerate(xs)]
    # Fama-MacBeth with Newey-West (1 lag), as in v11.
    slopes = []
    for _, g in d.groupby("formation_date"):
        if len(g) > len(xs) + 2:
            b, _ = E.ols(g[y].to_numpy(float), np.column_stack([np.ones(len(g)), g[xs].to_numpy(float)]))
            slopes.append(b[1:])
    S = np.array(slopes)
    mean = S.mean(axis=0)
    e = S - mean
    T = len(S)
    var = (e * e).sum(axis=0) / T
    if T > 1:
        var += 2 * (1 - 1 / 2) * (e[1:] * e[:-1]).sum(axis=0) / T
    se = np.sqrt(var / T)
    rows += [dict(modelo="fama_macbeth", variavel=v, coef=mean[i], ep=se[i], t=mean[i] / se[i], p=E.normal_p(mean[i] / se[i]), n=len(d),
                  companhias=d["company_id"].nunique(), datas=T) for i, v in enumerate(xs)]
    return rows


def same_as_v11(d, y, xs):
    """The new in_sample reproduces every value of v11's in_sample: same keys, same integers and strings, floats equal up to REL_TOL.
    Returns the number of rows and the largest relative difference of a float."""
    old, new = ORIGINAL_IN_SAMPLE(d, y, xs), in_sample(d, y, xs)
    if len(old) != len(new):
        raise SystemExit("in_sample da v15.3 com outro número de linhas que o da v11")
    largest = 0.0
    for o, n in zip(old, new):
        for key, value in o.items():
            other = n[key]
            if isinstance(value, float) and not isinstance(value, bool):
                if math.isnan(value) and math.isnan(other):
                    continue
                if value != other:
                    largest = max(largest, abs(value - other) / max(abs(value), abs(other)))
                if math.isclose(value, other, rel_tol=REL_TOL, abs_tol=0.0):
                    continue
            elif value == other:
                continue
            raise SystemExit(f"in_sample da v15.3 difere do da v11: {o['modelo']} {o['variavel']} {key} {value} != {other}")
    return len(old), largest


def main():
    base_dir = Path(sys.argv[1])
    b = pd.read_parquet(base_dir / "base_principal.parquet")
    b["formation_date"] = pd.to_datetime(b["formation_date"])
    y, xs = E.DEPENDENT["retorno"], E.SETS["mercado"]
    d = b[b["complete_mercado"].astype(bool)].dropna(subset=[y] + xs).copy()
    rows, largest = same_as_v11(d, y, xs)
    print(f"in_sample da v15.3 igual ao da v11 ({rows} linhas, conjunto mercado da amostra completa; maior diferença relativa {largest:.1e})")
    E.in_sample = in_sample
    V.main()


if __name__ == "__main__":
    main()
