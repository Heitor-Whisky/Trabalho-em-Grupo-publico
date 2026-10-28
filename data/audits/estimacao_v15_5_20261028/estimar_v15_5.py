"""Estimação da base v15.5: a da v15.3 (data/audits/estimacao_v15_3_20261027/estimar_v15_3.py: modelos, grade, amostras, variantes,
t agrupado por companhia, por data e pelos dois), sem mudança de regra, com a formação v15.5 e as suas variantes de limiar, e três
colunas a mais (revisão geral de 28/10/2026):
- p_t, p_data_t e p_duplo_t: o valor-p bilateral pela t de Student com G − 1 graus de liberdade, G o número de grupos do agrupamento
  (companhias para o t por companhia; datas para o t por data e para o duplo, o menor dos dois; datas para o Fama-MacBeth). Com cerca
  de 58 datas o valor crítico a 5% é 2,00, e não 1,96. As colunas p, p_data e p_duplo (normal) continuam as de antes;
- r2_tipo: "total" no MQO com efeito de data e "within" nos efeitos fixos (o r2 dos efeitos fixos é o da regressão transformada);
- r2_datas e r2_incremental: no MQO com efeito de data, o R² só das dummies de data e o que as regressoras acrescentam a ele (o r2 de
  0,31 do conjunto mercado é quase todo efeito de data).
A formação é a v15.5 (beta das sucessões ELPL3 e PCAR3 com cada mês uma vez) e as variantes de limiar são as dela (as da v15.1, que a
v15.3 lia, não tinham nem essa correção nem a escala da capitalização v15.3).

Executar da raiz, com MKL_THREADING_LAYER=sequential:
    python data/audits/estimacao_v15_5_20261028/estimar_v15_5.py data/exports/mestrado_didatico_v15_5_20261028 data/audits/estimacao_v15_5_20261028/v15_5
Mesmas observações (básico × ampliado × mercado), com o script da v12:
    python data/audits/estimacao_v12_20261017/comparar_mesma_amostra_v12.py data/exports/mestrado_didatico_v15_5_20261028 data/audits/estimacao_v15_5_20261028/v15_5_mesma_amostra
"""
import importlib.util
import math
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path.cwd()
spec = importlib.util.spec_from_file_location("estimar_v15_3", ROOT / "data/audits/estimacao_v15_3_20261027/estimar_v15_3.py")
M3 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M3)
V, E = M3.V, M3.E
V.VARIANTS = ROOT / "data/audits/formacao_v15_5_20261028/variantes"
V.MAIN_FORMATION = ROOT / "data/audits/formacao_v15_5_20261028/resultado/painel_formacao.parquet"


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


def in_sample(d, y, xs):
    """in_sample of v15.3 with the Student p-values, the R² type and, in OLS with date effects, the R² of the date dummies alone."""
    rows = M3.in_sample(d, y, xs)
    companies, dates = d["company_id"].nunique(), d["formation_date"].nunique()
    yv = d[y].to_numpy(float)
    resid = yv - pd.Series(yv).groupby(d["formation_date"].to_numpy()).transform("mean").to_numpy()
    r2_dates = 1 - float(resid @ resid) / float(((yv - yv.mean()) ** 2).sum())
    for r in rows:
        if r["modelo"] == "fama_macbeth":
            r["p_t"] = student_p(r["t"], r.get("datas", dates) - 1)
            r["r2_tipo"] = None
            continue
        r["p_t"] = student_p(r["t"], companies - 1)
        r["p_data_t"] = student_p(r["t_data"], dates - 1)
        r["p_duplo_t"] = student_p(r["t_duplo"], min(companies, dates) - 1)
        if r["modelo"] == "mqo_efeito_data":
            r["r2_tipo"], r["r2_datas"], r["r2_incremental"] = "total", r2_dates, r["r2"] - r2_dates
        else:
            r["r2_tipo"] = "within"
    return rows


def main():
    base_dir = Path(sys.argv[1])
    b = pd.read_parquet(base_dir / "base_principal.parquet")
    b["formation_date"] = pd.to_datetime(b["formation_date"])
    y, xs = E.DEPENDENT["retorno"], E.SETS["mercado"]
    d = b[b["complete_mercado"].astype(bool)].dropna(subset=[y] + xs).copy()
    rows, largest = M3.same_as_v11(d, y, xs)
    print(f"in_sample da v15.3 igual ao da v11 ({rows} linhas, conjunto mercado da amostra completa; maior diferença relativa {largest:.1e})")
    E.in_sample = in_sample
    V.main()


if __name__ == "__main__":
    main()
