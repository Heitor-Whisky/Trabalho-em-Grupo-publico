"""Auditoria independente v12.3 - área 3: regra do B/M (nulo com patrimônio <= 0) e efeito no conjunto mercado.

Executar da raiz do projeto:
    PYTHONUTF8=1 MKL_THREADING_LAYER=sequential python data/audits/auditoria_independente_v12_3_20261018/auditar_bm.py
Lê as bases v12.3 e v12.2 e os limites de winsorização da v12.3; grava resultado_bm.json e bm_saidas_mercado.csv nesta pasta.
A winsorização 1%/99% e 2,5%/97,5% por data é refeita aqui (quantil linear, como o pandas), na população com B/M finito.
"""
import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path.cwd()
OUT = ROOT / "data/audits/auditoria_independente_v12_3_20261018"
D3 = ROOT / "data/exports/mestrado_didatico_v12_3_20261018"
B3 = D3 / "base_principal.parquet"
B2 = ROOT / "data/exports/mestrado_didatico_v12_2_20261017/base_principal.parquet"
KEY = ["company_id", "formation_date"]
COLS = KEY + ["market_value", "equity_total", "bm", "bm_winsor", "bm_winsor_w25", "bm_admissible", "complete_mercado", "complete_ampliado",
              "complete_basico", "ln_me", "mom_pct_winsor", "beta_capm_winsor", "patrimonio_negativo", "return_future_pct_winsor", "roa_pct_winsor"]


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def main():
    b = pd.read_parquet(B3, columns=COLS)
    o = pd.read_parquet(B2, columns=COLS).add_suffix("_v2").rename(columns={"company_id_v2": "company_id", "formation_date_v2": "formation_date"})
    m = b.merge(o, on=KEY, validate="1:1")
    res = {"inputs": {str(p.relative_to(ROOT)): sha(p) for p in [B3, B2]}}
    eq_np = m["equity_total"] <= 0
    me_na = m["market_value"].isna() | ~(m["market_value"] > 0)
    expected_null = eq_np | me_na | m["equity_total"].isna()
    res["linhas_pl_nao_positivo"] = int(eq_np.sum())
    res["linhas_pl_igual_zero"] = int((m["equity_total"] == 0).sum())
    res["linhas_pl_nulo"] = int(m["equity_total"].isna().sum())
    res["linhas_me_nulo"] = int(m["market_value"].isna().sum())
    res["bm_nulo"] = int(m["bm"].isna().sum())
    res["bm_nulo_esperado"] = int(expected_null.sum())
    res["bm_nulo_sem_motivo"] = int((m["bm"].isna() & ~expected_null).sum())
    res["bm_presente_com_motivo_de_nulo"] = int((m["bm"].notna() & expected_null).sum())
    calc = m["equity_total"] / m["market_value"]
    res["bm_difere_de_pl_sobre_me"] = int(((m["bm"] - calc).abs() > 1e-9 * (1 + calc.abs())).sum())
    res["bm_winsor_nulo_onde_bm_presente"] = int((m["bm"].notna() & m["bm_winsor"].isna()).sum())
    res["bm_winsor_presente_onde_bm_nulo"] = int((m["bm"].isna() & m["bm_winsor"].notna()).sum())
    res["bm_admissible_igual_bm_presente"] = bool((m["bm_admissible"].astype(bool) == m["bm"].notna()).all())
    res["patrimonio_negativo_vs_pl_menor_0"] = {"marca": int(m["patrimonio_negativo"].fillna(False).astype(bool).sum()), "pl_menor_0": int((m["equity_total"] < 0).sum()),
                                               "divergem": int((m["patrimonio_negativo"].fillna(False).astype(bool) != (m["equity_total"] < 0)).sum())}
    # v12.2 kept bm with PL <= 0
    res["v12_2_bm_presente_com_pl_nao_positivo"] = int((m["bm_v2"].notna() & eq_np).sum())
    # independent per-date winsorization on the base rows (the population with finite bm); compare to the exported copies
    lim = pd.read_parquet(D3 / "limites_winsorizacao.parquet")
    res["limites_colunas"] = list(lim.columns)
    for q, col in [((0.01, 0.99), "bm_winsor"), ((0.025, 0.975), "bm_winsor_w25")]:
        g = m.groupby("formation_date")["bm"]
        w = m["bm"].clip(g.transform(lambda s: s.quantile(q[0])), g.transform(lambda s: s.quantile(q[1])))
        d = (w - m[col]).abs()
        res[f"{col}_recalculado_na_base_max_dif"] = float(d.max())
        res[f"{col}_recalculado_na_base_linhas_dif"] = int((d > 1e-9).sum())
    # complete_mercado rebuilt
    rebuilt = m["complete_ampliado"].astype(bool) & np.isfinite(m["ln_me"]) & np.isfinite(m["bm_winsor"]) & np.isfinite(m["mom_pct_winsor"]) & np.isfinite(m["beta_capm_winsor"])
    res["complete_mercado_reconstruido_difere"] = int((rebuilt != m["complete_mercado"].astype(bool)).sum())
    res["complete_basico_igual_v12_2"] = bool((m["complete_basico"] == m["complete_basico_v2"]).all())
    res["complete_ampliado_igual_v12_2"] = bool((m["complete_ampliado"] == m["complete_ampliado_v2"]).all())
    # 8,530 -> 8,005 by cause
    was, now = m["complete_mercado_v2"].astype(bool), m["complete_mercado"].astype(bool)
    left = m[was & ~now].copy()
    newnull_me = left["market_value"].isna() & left["market_value_v2"].notna()
    left["causa"] = np.where(newnull_me & (left["equity_total"] <= 0), "me_restrito_e_pl_nao_positivo",
                             np.where(newnull_me, "me_restrito", np.where(left["equity_total"] <= 0, "pl_nao_positivo", "outra")))
    res["mercado_v12_2"] = int(was.sum())
    res["mercado_v12_3"] = int(now.sum())
    res["mercado_entram"] = int((~was & now).sum())
    res["mercado_saem"] = int(len(left))
    res["mercado_saem_por_causa"] = left["causa"].value_counts().to_dict()
    left[KEY + ["causa", "equity_total", "market_value_v2", "bm_v2"]].to_csv(OUT / "bm_saidas_mercado.csv", index=False)
    res["mercado_saem_companhias_pl_nao_positivo"] = int(left.loc[left["causa"] == "pl_nao_positivo", "company_id"].nunique())
    # PL<=0 rows outside mercado in v12.2 (why 691 PL<=0 but fewer leave)
    res["pl_nao_positivo_ja_fora_do_mercado_v12_2"] = int((eq_np & ~was).sum())
    # effect on bm distribution (main and old) in the mercado set
    q = [0, 0.01, 0.05, 0.25, 0.5, 0.75, 0.95, 0.99, 1]
    res["bm_winsor_quantis_mercado_v12_3"] = m.loc[now, "bm_winsor"].quantile(q).round(4).to_dict()
    res["bm_winsor_quantis_mercado_v12_2"] = m.loc[was, "bm_winsor_v2"].quantile(q).round(4).to_dict()
    res["bm_winsor_v12_2_negativos_no_mercado"] = int((m.loc[was, "bm_winsor_v2"] < 0).sum())
    res["variancia_bm_winsor_mercado"] = {"v12_2": float(m.loc[was, "bm_winsor_v2"].var()), "v12_3": float(m.loc[now, "bm_winsor"].var())}
    # mean outcome by PL sign in v12.2 mercado: the indicator effect
    g = m[was].assign(pl_neg=lambda x: x["equity_total"] <= 0)
    res["retorno_winsor_medio_mercado_v12_2_por_pl"] = g.groupby("pl_neg")["return_future_pct_winsor"].agg(["count", "mean"]).round(3).reset_index().to_dict("records")
    (OUT / "resultado_bm.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps(res, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
