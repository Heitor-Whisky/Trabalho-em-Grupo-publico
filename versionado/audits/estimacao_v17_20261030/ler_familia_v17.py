"""Aplica a regra de leitura de docs/pesquisa/ESPECIFICACAO_V17.md à família de 8 testes da estimação v17.

Executar da raiz, depois da estimação: python data/audits/estimacao_v17_20261030/ler_familia_v17.py
Um coeficiente só é resultado do trabalho se, ao mesmo tempo:
1. p ajustado de Benjamini-Hochberg abaixo de 5% na família;
2. sinal e significância a 10% com a dependente bruta;
3. sinal mantido na robustez do conjunto: no mercado, a especificação anterior (mercado_anterior, com bm_pl_total_winsor no lugar de ln_bm_winsor); no ampliado, os limites refeitos no
   conjunto e macrossetor × data, nas duas.
Saída: leitura_familia_v17.csv, com uma linha por hipótese, e a condição em que cada uma falhou.
"""
from pathlib import Path

import numpy as np
import pandas as pd

O = Path(__file__).resolve().parent
G = O / "v17/grade/dentro_da_amostra.csv"
T = O / "v17/analises/tabela_principal.csv"
HYPOTHESES = [("H1", "ampliado", "mqo_efeito_data", "roa_pct_winsor"), ("H2", "ampliado", "fama_macbeth", "roa_pct_winsor"),
              ("H3", "ampliado", "mqo_efeito_data", "cfo_assets_pct_winsor"), ("H4", "ampliado", "fama_macbeth", "cfo_assets_pct_winsor"),
              ("H5", "mercado", "mqo_efeito_data", "mom_pct_winsor"), ("H6", "mercado", "fama_macbeth", "mom_pct_winsor"),
              ("H7", "mercado", "mqo_efeito_data", "ln_bm_winsor"), ("H8", "mercado", "fama_macbeth", "ln_bm_winsor")]
SINCE = "desde_2012"


def p_main(r):
    return r["p_t"] if r["modelo"] == "fama_macbeth" else r["p_duplo_t"]


def pick(g, amostra, variante, dependente, conjunto, modelo, variavel):
    x = g[(g.amostra == amostra) & (g.winsorizacao == "1_99") & (g.variante == variante) & (g.dependente == dependente) & (g.conjunto == conjunto) & (g.modelo == modelo) & (g.variavel == variavel)]
    if len(x) != 1:
        raise SystemExit(f"{len(x)} linhas para {amostra}, {variante}, {dependente}, {conjunto}, {modelo}, {variavel}")
    return x.iloc[0]


def main():
    g, t = pd.read_csv(G), pd.read_csv(T)
    rows = []
    for h, conjunto, modelo, variavel in HYPOTHESES:
        main_row = t[(t.conjunto == conjunto) & (t.modelo == modelo) & (t.variavel == variavel)].iloc[0]
        sign = np.sign(main_row.coef)
        raw = pick(g, SINCE, "base", "bruto", conjunto, modelo, variavel)
        c1 = main_row.p_bh < 0.05
        c2 = np.sign(raw.coef) == sign and p_main(raw) < 0.10
        if conjunto == "mercado":
            other = "bm_pl_total_winsor" if variavel == "ln_bm_winsor" else variavel
            checks = {"anterior": pick(g, SINCE, "base", "retorno", "mercado_anterior", modelo, other).coef}
        else:
            checks = {"limites": pick(g, SINCE, "limites_no_conjunto", "retorno", conjunto, modelo, variavel).coef,
                      "macrossetor": pick(g, SINCE, "macrossetor_data", "retorno", conjunto, modelo, variavel).coef}
        c3 = all(np.sign(v) == sign for v in checks.values())
        failed = [n for n, ok in (("bh", c1), ("bruta", c2), ("robustez", c3)) if not ok]
        rows.append({"hipotese": h, "conjunto": conjunto, "modelo": modelo, "variavel": variavel, "coef": main_row.coef, "t": main_row.t_principal, "p": main_row.p_principal_student,
                     "p_bh": main_row.p_bh, "p_holm": main_row.p_holm, "coef_bruta": raw.coef, "p_bruta": p_main(raw), **{f"coef_{k}": v for k, v in checks.items()},
                     "n": main_row.n, "condicao_1_bh": c1, "condicao_2_bruta": c2, "condicao_3_robustez": c3, "leitura": "resultado" if not failed else "sensivel: " + ", ".join(failed)})
    out = pd.DataFrame(rows)
    out.to_csv(O / "leitura_familia_v17.csv", index=False)
    print(out.drop(columns=["conjunto"]).round(4).to_string())


if __name__ == "__main__":
    main()
