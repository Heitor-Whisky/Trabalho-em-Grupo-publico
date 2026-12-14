"""E9g, passo 3: as células do painel longo da rodada5 (PIT e reapresentada) que usam um zero de coluna comparativa não confirmado pelo
documento do próprio período (passo 2: desmentido ou sem_proprio), pelo canonical_components da célula. Lê um grupo de linhas por vez; o
calculation_json só dos grupos com célula atingida, para ver se um controle existente já marcou a célula (hipóteses de zero comparativo).
Saídas: e9g_celulas_<visao>.parquet e e9g_celulas.json. Uso: python e9g_3_celulas.py <trilha> <saida>"""
import json, sys
from pathlib import Path
import polars as pl
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
pa.set_memory_pool(pa.system_memory_pool())
c = pl.col
trilha, saida = Path(sys.argv[1]), Path(sys.argv[2])
MARCAS = ["prior_year_balance_individual_scope", "zero_comparative_placeholder", "zero_comparative_replaced_by_prior_document",
          "documented_window_not_reported", "MECHANICAL_ZERO_WINDOW_"]
COLS = ["company_id", "reference_date", "knowledge_date", "variable", "value", "formula", "canonical_components"]
res = {}
for visao in ("pit", "restated"):
    z = pl.read_parquet(saida / f"e9g_zeros_{visao}.parquet").filter(c("confirmacao") != "confirmado")
    conf = dict(z.select("canonical_id", "confirmacao").iter_rows())
    alvo = pa.array(list(conf))
    arq = pq.ParquetFile(trilha / visao / "reintegrado" / "analytical_long.parquet", pre_buffer=False, memory_map=False)
    partes = []
    for g in range(arq.metadata.num_row_groups):
        t = arq.read_row_group(g, columns=["canonical_components"], use_threads=False)
        cc = t.column("canonical_components").combine_chunks()
        flat = pc.list_flatten(cc)
        if not len(flat) or not pc.any(pc.is_in(flat, alvo)).as_py():
            continue
        idx = pc.list_parent_indices(cc)
        linhas = pc.unique(pc.filter(idx, pc.is_in(flat, alvo)))
        grupo = arq.read_row_group(g, columns=COLS + ["calculation_json"], use_threads=False).take(linhas)
        d = pl.from_arrow(grupo)
        d = d.with_columns(c("canonical_components").list.eval(pl.element().filter(pl.element().is_in(list(conf)))).alias("zeros"),
                           *[c("calculation_json").str.contains(m, literal=True).alias(m) for m in MARCAS]).drop("calculation_json", "canonical_components")
        partes.append(d)
    d = pl.concat(partes).with_columns(c("reference_date").cast(pl.Utf8).str.slice(0, 10), c("knowledge_date").cast(pl.Utf8).str.slice(0, 10))
    d = d.with_columns(c("zeros").list.eval(pl.element().replace_strict(conf, default=None)).alias("tipos"))
    d = d.with_columns(c("tipos").list.contains("desmentido").alias("algum_desmentido"),
                       pl.any_horizontal(*[c(m) for m in MARCAS]).alias("controle_existente_marcou"))
    d.write_parquet(saida / f"e9g_celulas_{visao}.parquet")
    ult = d.sort("knowledge_date").group_by("company_id", "reference_date", "variable").last()
    alvo_cias = {"BR_CVM_020540", "BR_CVM_023140"}
    res[visao] = {
        "celulas_longas": d.height, "chaves_companhia_data_variavel": ult.height, "companhias": d["company_id"].n_unique(),
        "com_algum_zero_desmentido": int(d["algum_desmentido"].sum()), "so_sem_proprio": int((~d["algum_desmentido"]).sum()),
        "valor_nulo": int(d["value"].is_null().sum()), "valor_zero": int((d["value"] == 0).sum()),
        "controle_existente_marcou": int(d["controle_existente_marcou"].sum()),
        "por_marca": {m: int(d[m].sum()) for m in MARCAS},
        "desmentido_chaves_fora_de_020540_e_023140": ult.filter(c("algum_desmentido") & ~c("company_id").is_in(alvo_cias)).height,
        "desmentido_companhias": ult.filter(c("algum_desmentido"))["company_id"].n_unique(),
        "variaveis_mais_frequentes_desmentido": dict(ult.filter(c("algum_desmentido")).group_by("variable").len().sort("len", descending=True).head(15).iter_rows()),
        "por_ano_desmentido": dict(sorted(ult.filter(c("algum_desmentido")).group_by(c("reference_date").str.slice(0, 4)).len().iter_rows()))}
    print(visao, json.dumps(res[visao], ensure_ascii=False))
(saida / "e9g_celulas.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), "utf8")
