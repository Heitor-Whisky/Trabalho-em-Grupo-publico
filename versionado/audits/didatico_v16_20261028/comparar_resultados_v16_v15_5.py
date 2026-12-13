"""Resultados da v16 contra os da v15.5, o agrupamento com valores-p pela t de Student e o resumo fora da amostra.

Executar da raiz, depois da estimação v16: python data/audits/didatico_v16_20261028/comparar_resultados_v16_v15_5.py
As funções são as da v15.5 (data/audits/didatico_v15_5_20261028/comparar_resultados_v15_5_v15_3.py), com a leitura trocada: o que lá é
"v15_3" aqui é a v15.5 (data/audits/estimacao_v15_5_20261028, pelos scripts) e o que lá é "v15_5" é a v16 (data/audits/
estimacao_v16_20261028/v16, pelo módulo: grade/ e mesma_amostra/). Na v16 nenhuma especificação precisa ser idêntica: a Rumo Logística
entra em todas as amostras salvo sem_novas_v16, e as correções contábeis mudam linhas das 428 companhias. Por isso a comparação mede e
não trava, com uma decomposição: a amostra sem_novas_v16 da v16 contra a completa da v15.5 isola as correções contábeis (sem a Rumo).
Saídas: comparacao_resultados_v16_v15_5.json e t_agrupamentos_principais_v16.csv nesta pasta.
"""
import json

import polars as pl

from _v16 import O, ROOT, load

C = load("data/audits/didatico_v15_5_20261028/comparar_resultados_v15_5_v15_3.py")
FOLDERS = {"v15_3": {"": ROOT / "data/audits/estimacao_v15_5_20261028/v15_5",
                     "_mesma_amostra": ROOT / "data/audits/estimacao_v15_5_20261028/v15_5_mesma_amostra"},
           "v15_5": {"": ROOT / "data/audits/estimacao_v16_20261028/v16/grade",
                     "_mesma_amostra": ROOT / "data/audits/estimacao_v16_20261028/v16/mesma_amostra"}}


def read(version, sub, file):
    """'v15_3' (the previous version in the v15.5 functions) is v15.5; 'v15_5' is v16."""
    return pl.read_csv(FOLDERS[version][sub] / file, infer_schema_length=0)


C.read = read


def decomposition():
    """sem_novas_v16 of v16 against completa of v15.5: the effect of the accounting corrections without Rumo Logística."""
    a = read("v15_3", "", "dentro_da_amostra.csv").filter(pl.col("amostra") == "completa").drop("amostra")
    b = read("v15_5", "", "dentro_da_amostra.csv").filter(pl.col("amostra") == "sem_novas_v16").drop("amostra")
    key = [k for k in C.IN if k != "amostra"]
    cols = ["coef", "t", "t_duplo", "n"]
    a, b = (x.with_columns([pl.col(c).cast(pl.Float64, strict=False) for c in cols]) for x in (a, b))
    j = a.join(b, on=key, suffix="__b")
    main = j.filter(C.MAIN)
    gap = lambda f, v: round(float(f.select((pl.col(v) - pl.col(v + "__b")).abs().max()).item() or 0.0), 6) if f.height else 0.0
    return {"especificacoes": j.height, "maior_diferenca": {c: gap(j, c) for c in cols},
            "por_conjunto": {s: {c: gap(j.filter(pl.col("conjunto") == s), c) for c in cols} for s in ("basico", "ampliado", "mercado")},
            "n_principal": {f"{r['conjunto']}|{r['modelo']}": [int(r["n"]), int(r["n__b"])] for r in main.unique(["conjunto", "modelo"]).iter_rows(named=True)}}


def main():
    res = {"dentro_da_amostra": C.compare("dentro_da_amostra.csv", C.IN, ["coef", "ep", "t", "t_duplo", "n"], "", pl.lit(False)),
           "fora_da_amostra": C.compare("fora_da_amostra.csv", C.OUT, ["r2_fora", "eqm", "eqm_media", "acerto_sinal", "n"], "", pl.lit(False)),
           "mesma_amostra": C.compare("comparacao_mesma_amostra.csv", C.SAME, ["r2_fora_menor", "r2_fora_maior", "n"], "_mesma_amostra", pl.lit(False))}
    res["mudancas_contra_a_v15_5"] = C.changes()
    res["sem_novas_v16_contra_completa_v15_5"] = decomposition()
    res["agrupamento_v15_5"], _ = C.clustering("v15_3")
    res["agrupamento_v16"], d = C.clustering("v15_5")
    table = (d.filter(pl.col("amostra").is_in(["desde_2012", "completa"]) & C.MAIN)
             .select(["amostra", "conjunto", "modelo", "variavel", "coef", "t", "t_data", "t_duplo", "p_duplo", "p_duplo_t", "n", "r2", "r2_incremental"])
             .with_columns((pl.col("t").abs() >= C.Z).alias("sig_5pc_companhia"), (pl.col("p_duplo_t") < 0.05).alias("sig_5pc_duplo_student"))
             .with_columns((pl.col("sig_5pc_companhia") & ~pl.col("sig_5pc_duplo_student")).alias("perde_5pc_com_duplo"),
                           (~pl.col("sig_5pc_companhia") & pl.col("sig_5pc_duplo_student")).alias("ganha_5pc_com_duplo"))
             .sort("amostra", "conjunto", "modelo", "variavel", descending=[True, False, False, False]))
    for amostra in ("desde_2012", "completa"):
        t = table.filter(pl.col("amostra") == amostra)
        res["agrupamento_v16"].setdefault("principais_por_amostra", {})[amostra] = {
            "coeficientes": t.height, "significativos_companhia": t.filter(pl.col("sig_5pc_companhia")).height,
            "significativos_duplo": t.filter(pl.col("sig_5pc_duplo_student")).height,
            "perdem_5pc_com_duplo": [f"{r['conjunto']}|{r['modelo']}|{r['variavel']}" for r in t.filter(pl.col("perde_5pc_com_duplo")).iter_rows(named=True)]}
    res["agrupamento_v16"]["principais"] = res["agrupamento_v16"]["principais_por_amostra"]["desde_2012"]
    table.write_csv(O / "t_agrupamentos_principais_v16.csv")
    res["resumo_fora_da_amostra_v16"] = C.out_of_sample("v15_5")
    res["resumo_fora_da_amostra_v15_5"] = {k: v for k, v in C.out_of_sample("v15_3").items() if k != "principais"}
    for k in ("dentro_da_amostra", "fora_da_amostra", "mesma_amostra"):  # the v15.5 functions name the versions v15_3 and v15_5
        r = res[k]
        r["so_na_v15_5"], r["so_na_v16"] = r.pop("so_na_v15_3"), r.pop("so_na_v15_5")
        for x in ("devem_ser_identicas", "maior_diferenca_nas_identicas", "ok"):
            r.pop(x, None)
    res["chaves_iguais"] = all(not res[k]["so_na_v15_5"] for k in ("dentro_da_amostra", "fora_da_amostra", "mesma_amostra"))
    (O / "comparacao_resultados_v16_v15_5.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in res.items() if not k.startswith("resumo_fora")}, ensure_ascii=False, default=str)[:4000])
    if not res["chaves_iguais"]:
        raise SystemExit("especificação da v15.5 ausente da v16 (comparacao_resultados_v16_v15_5.json)")


if __name__ == "__main__":
    main()
