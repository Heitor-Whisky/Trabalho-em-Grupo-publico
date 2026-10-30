"""Resultados da v16.1 contra os da v16, o agrupamento com valores-p pela t de Student e o resumo fora da amostra.

Executar da raiz, depois da estimação v16.1: python data/audits/didatico_v16_1_20261029/comparar_resultados_v16_1_v16.py
É o script da v16 (data/audits/didatico_v16_20261028/comparar_resultados_v16_v15_5.py) com a leitura trocada: a versão anterior é a v16
(data/audits/estimacao_v16_20261028/v16) e a atual a v16.1 (data/audits/estimacao_v16_1_20261029/v16_1), as duas pelo módulo. Nos
rótulos herdados, "v15_5" é a v16 e "v16" é a v16.1. A decomposição da v16 (sem a Rumo contra a v15.5) dá lugar à completa da v16.1
contra a completa da v16: o efeito só da extensão das 12 entradas de equivalência.
Saídas: comparacao_resultados_v16_1_v16.json e t_agrupamentos_principais_v16_1.csv nesta pasta.
"""
import json

import polars as pl

from _v16_1 import O, ROOT, load

CR = load("data/audits/didatico_v16_20261028/comparar_resultados_v16_v15_5.py")
E16, E161 = ROOT / "data/audits/estimacao_v16_20261028/v16", ROOT / "data/audits/estimacao_v16_1_20261029/v16_1"
CR.FOLDERS.update({"v15_3": {"": E16 / "grade", "_mesma_amostra": E16 / "mesma_amostra"},
                   "v15_5": {"": E161 / "grade", "_mesma_amostra": E161 / "mesma_amostra"}})
CR.O = O
C = CR.C


def decomposition():
    """completa of v16.1 against completa of v16: the effect of the extended equivalence entries only."""
    read = CR.read
    a = read("v15_3", "", "dentro_da_amostra.csv").filter(pl.col("amostra") == "completa").drop("amostra")
    b = read("v15_5", "", "dentro_da_amostra.csv").filter(pl.col("amostra") == "completa").drop("amostra")
    key = [k for k in C.IN if k != "amostra"]
    cols = ["coef", "t", "t_duplo", "n"]
    a, b = (x.with_columns([pl.col(c).cast(pl.Float64, strict=False) for c in cols]) for x in (a, b))
    j = a.join(b, on=key, suffix="__b")
    main = j.filter(C.MAIN)
    gap = lambda f, v: round(float(f.select((pl.col(v) - pl.col(v + "__b")).abs().max()).item() or 0.0), 6) if f.height else 0.0
    return {"especificacoes": j.height, "maior_diferenca": {c: gap(j, c) for c in cols},
            "por_conjunto": {s: {c: gap(j.filter(pl.col("conjunto") == s), c) for c in cols} for s in ("basico", "ampliado", "mercado")},
            "n_principal": {f"{r['conjunto']}|{r['modelo']}": [int(r["n"]), int(r["n__b"])] for r in main.unique(["conjunto", "modelo"]).iter_rows(named=True)}}


CR.decomposition = decomposition


def main():
    try:
        CR.main()
    finally:
        for a, b in (("comparacao_resultados_v16_v15_5.json", "comparacao_resultados_v16_1_v16.json"),
                     ("t_agrupamentos_principais_v16.csv", "t_agrupamentos_principais_v16_1.csv")):
            if (O / a).exists():
                (O / a).replace(O / b)
    path = O / "comparacao_resultados_v16_1_v16.json"
    res = json.loads(path.read_text("utf8"))
    res["completa_v16_1_contra_completa_v16"] = res.pop("sem_novas_v16_contra_completa_v15_5")
    res["mudancas_contra_a_v16"] = res.pop("mudancas_contra_a_v15_5")
    path.write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf8")


if __name__ == "__main__":
    main()
