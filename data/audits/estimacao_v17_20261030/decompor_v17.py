"""Decomposição da família da v17: efeito dos dados e efeito da especificação, além das leituras complementares.

Executar da raiz, depois das três estimações: python data/audits/estimacao_v17_20261030/decompor_v17.py
Três colunas por variável e modelo do conjunto mercado: v16.2 (especificação antiga, base v16.2), antiga_base_v17 (especificação antiga, base v17) e v17 (especificação nova, base v17). A
primeira diferença é o efeito dos dados, e a segunda, o da especificação. Não troca a especificação principal.
Saídas: decomposicao_v17.csv, fco_antes_ponte_v17.csv e resumo_leituras_v17.json.
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd

O = Path(__file__).resolve().parent
OLD = O.parent / "estimacao_v16_2_20261030/v16_2"
SINCE = {"amostra": "desde_2012", "winsorizacao": "1_99", "variante": "base", "dependente": "retorno"}


def main_rows(path, conjunto):
    g = pd.read_csv(path / "grade/dentro_da_amostra.csv")
    for k, v in SINCE.items():
        g = g[g[k] == v]
    g = g[g.conjunto == conjunto].copy()
    g["t_principal"] = np.where(g.modelo == "fama_macbeth", g.t, g.t_duplo)
    return g.set_index(["modelo", "variavel"])[["coef", "t_principal", "n"]]



def main():
    a, b, c = main_rows(OLD, "mercado"), main_rows(O / "especificacao_antiga", "mercado"), main_rows(O / "v17", "mercado")
    rows = []
    for model in ("mqo_efeito_data", "efeitos_fixos_companhia_data", "fama_macbeth"):
        for label, old_a, old_b, new in (("ROA", "roa_pct_winsor", "roa_pct_winsor", "roa_pct_winsor"), ("FCO/ativo", "cfo_assets_pct_winsor", "cfo_assets_pct_winsor", "cfo_assets_pct_winsor"),
                                         ("momento", "mom_pct_winsor", "mom_pct_winsor", "mom_pct_winsor"), ("B/M", "bm_winsor", "bm_pl_total_winsor", "ln_bm_winsor"), ("ln_me", "ln_me", "ln_me", "ln_me")):
            rows.append({"modelo": model, "variavel": label, "v16_2_coef": a.loc[(model, old_a), "coef"], "v16_2_t": a.loc[(model, old_a), "t_principal"],
                         "antiga_base_v17_coef": b.loc[(model, old_b), "coef"], "antiga_base_v17_t": b.loc[(model, old_b), "t_principal"],
                         "v17_coef": c.loc[(model, new), "coef"], "v17_t": c.loc[(model, new), "t_principal"]})
    d = pd.DataFrame(rows)
    d.to_csv(O / "decomposicao_v17.csv", index=False)
    print(d.round(3).to_string())
    x, y = main_rows(O / "v17", "ampliado"), main_rows(O / "fco_antes_ponte", "ampliado")
    f = pd.DataFrame({"coef_v17": x.coef, "t_v17": x.t_principal, "coef_fco_antigo": y.coef, "t_fco_antigo": y.t_principal}).reset_index()
    f = f[f.variavel.isin(["roa_pct_winsor", "cfo_assets_pct_winsor"])]
    f.to_csv(O / "fco_antes_ponte_v17.csv", index=False)
    print(f.round(3).to_string())
    analyses = pd.read_csv(O / "v17/analises/fora_da_amostra_testes.csv")
    main_oos = analyses[(analyses.minimo_treino == 0) & (analyses.alvo == "winsorizado")]
    keep = ["conjunto", "modelo", "n", "datas", "r2_fora", "clark_west_t", "clark_west_p_unilateral", "ic_medio", "ic_t", "r2_transversal", "r2_transversal_p", "long_short_bruto_medio_pp", "long_short_bruto_t"]
    print(main_oos[keep].round(4).to_string())
    past = pd.read_csv(O / "v17/analises/media_do_passado.csv")
    fe = pd.read_csv(O / "v17/grade/dentro_da_amostra.csv")
    fe = fe[(fe.amostra == "desde_2012") & (fe.winsorizacao == "1_99") & (fe.dependente == "retorno") & (fe.modelo == "efeitos_fixos_companhia_data") & (fe.conjunto == "mercado") & (fe.variante.isin(["base", "efeitos_fixos_sem_tamanho"]))]
    print(fe[fe.variavel.isin(["roa_pct_winsor", "cfo_assets_pct_winsor", "mom_pct_winsor", "ln_bm_winsor", "ln_me"])].pivot(index="variavel", columns="variante", values="coef").round(3).to_string())
    print(past.round(3).head(12).to_string())
    (O / "resumo_leituras_v17.json").write_text(json.dumps({"fora_da_amostra": main_oos[keep].round(6).to_dict("records")}, ensure_ascii=False, indent=1), encoding="utf8")


if __name__ == "__main__":
    main()
