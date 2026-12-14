"""Lê do painel longo de uma visão as células de algumas variáveis e companhias, um grupo de linhas por vez (como parte_e2/extrair_celulas.py).
Uso: celulas(trilha, visao, variaveis, companhias) -> DataFrame."""
from pathlib import Path
import polars as pl
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

pa.set_memory_pool(pa.system_memory_pool())
COLUNAS = ["company_id", "reference_date", "knowledge_date", "observation_document", "document_type", "filing_version", "variable", "value",
           "status", "reasons", "formula", "calculation_route", "component_documents", "calculation_json"]


def celulas(trilha: Path, visao: str, variaveis: list, companhias: list) -> pl.DataFrame:
    arquivo = pq.ParquetFile(Path(trilha) / visao / "reintegrado" / "analytical_long.parquet", pre_buffer=False, memory_map=False)
    nomes = arquivo.schema_arrow.names
    cols = [x for x in COLUNAS if x in nomes]
    partes = []
    for g in range(arquivo.metadata.num_row_groups):
        chave = arquivo.read_row_group(g, columns=["variable", "company_id"], use_threads=False)
        f = pc.fill_null(pc.and_(pc.is_in(chave.column("variable"), pa.array(variaveis)), pc.is_in(chave.column("company_id"), pa.array(companhias))), False)
        del chave
        if pc.any(f).as_py():
            grupo = arquivo.read_row_group(g, columns=cols, use_threads=False)
            partes.append(pl.from_arrow(grupo.filter(f).combine_chunks()))
            del grupo
    t = pl.concat(partes, how="diagonal_relaxed") if partes else pl.DataFrame()
    if t.height:
        t = t.with_columns(pl.col("reference_date").cast(pl.Utf8).str.slice(0, 10), pl.col("knowledge_date").cast(pl.Utf8).str.slice(0, 10),
                           pl.col("reasons").cast(pl.List(pl.Utf8)).list.join(" ").alias("reasons"),
                           pl.col("component_documents").cast(pl.List(pl.Utf8)).list.join(" ").alias("component_documents"))
    return t.with_columns(pl.lit(visao).alias("visao"))
