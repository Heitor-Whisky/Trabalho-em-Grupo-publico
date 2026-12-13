"""Resultados da v17 contra os da v16.2, o agrupamento com valores-p pela t de Student e o resumo fora da amostra.

Executar da raiz, depois da estimação v17: python data/audits/didatico_v17_20261030/comparar_resultados_v17_v16_2.py
É o script da v16 (data/audits/didatico_v16_20261028/comparar_resultados_v16_v15_5.py) com a leitura trocada, como na v16.2: a versão anterior é a v16.2
(data/audits/estimacao_v16_2_20261030/v16_2) e a atual a v17 (data/audits/estimacao_v17_20261030/v17). Nos rótulos herdados, "v15_5" é a v16.2 e "v16" é a v17. A decomposição compara a
completa das duas nos conjuntos básico e ampliado, de mesma definição; o mercado da v17 tem outra especificação, e o efeito dela sai de mercado_anterior na Fase 6.
Saídas: comparacao_resultados_v17_v16_2.json e t_agrupamentos_principais_v17.csv nesta pasta.
"""
import json

import polars as pl

from _v17 import O, ROOT, load

CR = load("data/audits/didatico_v16_20261028/comparar_resultados_v16_v15_5.py")
E162, E17 = ROOT / "data/audits/estimacao_v16_2_20261030/v16_2", ROOT / "data/audits/estimacao_v17_20261030/v17"
CR.FOLDERS.update({"v15_3": {"": E162 / "grade", "_mesma_amostra": E162 / "mesma_amostra"},
                   "v15_5": {"": E17 / "grade", "_mesma_amostra": E17 / "mesma_amostra"}})
CR.O = O
C = CR.C


def decomposition():
    """completa of v17 against completa of v16.2, the cells with the same specification on both sides."""
    read = CR.read
    a = read("v15_3", "", "dentro_da_amostra.csv").filter(pl.col("amostra") == "completa").drop("amostra")
    b = read("v15_5", "", "dentro_da_amostra.csv").filter(pl.col("amostra") == "completa").drop("amostra")
    key = [k for k in C.IN if k != "amostra"]
    cols = ["coef", "t", "t_duplo", "n"]
    a, b = (x.with_columns([pl.col(c).cast(pl.Float64, strict=False) for c in cols]) for x in (a, b))
    j = a.join(b, on=key, suffix="__b").filter(pl.col("conjunto") != "mercado")
    main = j.filter(C.MAIN)
    gap = lambda f, v: round(float(f.select((pl.col(v) - pl.col(v + "__b")).abs().max()).item() or 0.0), 6) if f.height else 0.0
    return {"especificacoes": j.height, "maior_diferenca": {c: gap(j, c) for c in cols},
            "por_conjunto": {s: {c: gap(j.filter(pl.col("conjunto") == s), c) for c in cols} for s in ("basico", "ampliado")},
            "n_principal": {f"{r['conjunto']}|{r['modelo']}": [int(r["n"]), int(r["n__b"])] for r in main.unique(["conjunto", "modelo"]).iter_rows(named=True)}}


CR.decomposition = decomposition


def absent_outside_market():
    """Keys of v16.2 missing in v17 outside the market set. The market set changed by declaration (ln_bm, one size, level B/M variants in mercado_anterior); anything else stops."""
    out = {}
    for name in ("dentro_da_amostra.csv", "fora_da_amostra.csv"):
        a, b = CR.read("v15_3", "", name), CR.read("v15_5", "", name)
        key = [k for k in (C.IN if name.startswith("dentro") else C.OUT) if k in a.columns and k in b.columns]
        only = a.join(b, on=key, how="anti", nulls_equal=True)
        out[name] = {"ausentes": only.height, "fora_do_mercado": only.filter(pl.col("conjunto") != "mercado").height}
    return out


def main():
    try:
        CR.main()
    except SystemExit as stop:
        if "ausente da v16" not in str(stop):
            raise
    finally:
        for a, b in (("comparacao_resultados_v16_v15_5.json", "comparacao_resultados_v17_v16_2.json"),
                     ("t_agrupamentos_principais_v16.csv", "t_agrupamentos_principais_v17.csv")):
            if (O / a).exists():
                (O / a).replace(O / b)
    path = O / "comparacao_resultados_v17_v16_2.json"
    res = json.loads(path.read_text("utf8"))
    res["completa_v17_contra_completa_v16_2"] = res.pop("sem_novas_v16_contra_completa_v15_5")
    res["mudancas_contra_a_v16_2"] = res.pop("mudancas_contra_a_v15_5")
    res["chaves_da_v16_2_ausentes"] = absent_outside_market()
    if any(v["fora_do_mercado"] for v in res["chaves_da_v16_2_ausentes"].values()):
        raise SystemExit(f"especificação da v16.2 ausente fora do conjunto mercado: {res['chaves_da_v16_2_ausentes']}")
    path.write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf8")


if __name__ == "__main__":
    main()
