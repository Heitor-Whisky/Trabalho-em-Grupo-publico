"""E9d: as células da 003190 com fórmula operand_surviving_version_filed_after_cutoff (em qualquer coluna de texto: fórmula, cálculo ou hipóteses; todas as variáveis), nas duas visões da rodada5, com o
calculation_json inteiro. Uso: python e9d_003190.py <trilha> <saida>"""
import sys
from pathlib import Path
import polars as pl
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq
pa.set_memory_pool(pa.system_memory_pool())
trilha, saida = Path(sys.argv[1]), Path(sys.argv[2])
CID, F = "BR_CVM_003190", "operand_surviving_version_filed_after_cutoff"
out = []
for v in ("pit", "restated"):
    arq = pq.ParquetFile(trilha / v / "reintegrado" / "analytical_long.parquet", pre_buffer=False, memory_map=False)
    nomes = arq.schema_arrow.names
    for g in range(arq.metadata.num_row_groups):
        k = arq.read_row_group(g, columns=["company_id"], use_threads=False)
        f = pc.fill_null(pc.equal(k.column("company_id"), CID), False)
        del k
        if pc.any(f).as_py():
            t = pl.from_arrow(arq.read_row_group(g, use_threads=False).filter(f).combine_chunks())
            texto = [x for x, d in t.schema.items() if d == pl.Utf8]
            t = t.filter(pl.any_horizontal([pl.col(x).str.contains(F, literal=True).fill_null(False) for x in texto]))
            if t.height:
                out.append(t.with_columns(pl.lit(v).alias("visao")))
t = pl.concat(out, how="diagonal_relaxed")
print("colunas com a hipótese:", [x for x, d in t.schema.items() if d == pl.Utf8 and t[x].str.contains(F, literal=True).any()])
lst = [c for c, d in t.schema.items() if isinstance(d, pl.List)]
t = t.with_columns([pl.col(c).cast(pl.List(pl.Utf8)).list.join(" ") for c in lst])
t.write_parquet(saida / "e9d_003190_celulas.parquet")
for r in t.sort("visao", "reference_date", "variable").iter_rows(named=True):
    print({k: r.get(k) for k in ("visao", "reference_date", "knowledge_date", "variable", "value", "status", "reasons", "observation_document", "component_documents")})
    print("  calc:", (r.get("calculation_json") or "")[:1500])
    print("  hyp:", (r.get("hypotheses_json") or "")[:600])
