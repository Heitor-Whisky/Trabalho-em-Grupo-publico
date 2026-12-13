"""Conferência E2 (fase E, 13/12/2026), M1 estendido: células de receita trimestral negativa.

Lê ``<trilha>/<visao>/reintegrado/analytical_long.parquet`` um grupo de linhas por vez (como extrair_celulas.py) e guarda as células de
revenue_quarter e round7__revenue_quarter com valor negativo, com formula, reasons, status e documentos. Na junção, cada uma recebe as células
da rota em conflito (M1, receita) da mesma companhia cuja janela de doze meses contém o trimestre (data da célula TTM entre a data do trimestre
e nove meses depois): é aí que a escolha do acumulado carrega o trimestre negativo para a receita de doze meses.

Só leitura. Uso, uma visão por processo e depois a junção:
  python -m marketdata conferir --esperar --teto 4 m1c_receita_trimestral_negativa.py <trilha> <extracao> <saida_pequena> <saida_grande> pit|restated
  python -m marketdata conferir --esperar --teto 4 m1c_receita_trimestral_negativa.py <trilha> <extracao> <saida_pequena> <saida_grande> juntar
"""
import sys
from pathlib import Path

import polars as pl
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

sys.path.insert(0, str(Path(__file__).resolve().parent))
from m1_conflito_rotas import mais_meses  # noqa: E402

VARIAVEIS = ["revenue_quarter", "round7__revenue_quarter"]
COLUNAS = ["company_id", "reference_date", "knowledge_date", "observation_document", "document_type", "filing_version", "variable", "value",
           "status", "reasons", "formula", "calculation_route", "component_documents", "negative_value_flag"]

pa.set_memory_pool(pa.system_memory_pool())


def uma_visao(trilha: Path, grande: Path, visao: str) -> None:
    arquivo = pq.ParquetFile(trilha / visao / "reintegrado" / "analytical_long.parquet", pre_buffer=False, memory_map=False)
    partes = []
    for g in range(arquivo.metadata.num_row_groups):
        chave = arquivo.read_row_group(g, columns=["variable", "value"], use_threads=False)
        f = pc.fill_null(pc.and_(pc.is_in(chave.column("variable"), pa.array(VARIAVEIS)), pc.less(chave.column("value"), 0)), False)
        del chave
        if pc.any(f).as_py():
            grupo = arquivo.read_row_group(g, columns=COLUNAS, use_threads=False)
            partes.append(pl.from_arrow(grupo.filter(f).combine_chunks()))
            del grupo
    t = pl.concat(partes, how="diagonal_relaxed") if partes else pl.DataFrame()
    t = t.with_columns(pl.lit(visao).alias("visao"))
    t.write_parquet(grande / f"m1c_receita_trimestral_negativa_{visao}.parquet")
    print(f"{visao}: {t.height} células de receita trimestral negativa, {t['company_id'].n_unique() if t.height else 0} companhias")


def juntar(extracao: Path, saida: Path, grande: Path) -> None:
    t = pl.concat([pl.read_parquet(grande / f"m1c_receita_trimestral_negativa_{v}.parquet") for v in ("pit", "restated")], how="diagonal_relaxed")
    t = t.with_columns(pl.col("reference_date").str.slice(0, 10), pl.col("knowledge_date").cast(pl.Utf8).str.slice(0, 10),
                       pl.col("reasons").cast(pl.List(pl.Utf8)).list.join(" ").alias("reasons"),
                       pl.col("component_documents").cast(pl.List(pl.Utf8)).list.join(" ").alias("component_documents"))
    conflito = []
    for v in ("pit", "restated"):
        c = pl.read_parquet(extracao / f"m1_conflito_{v}.parquet", columns=["company_id", "reference_date", "variable", "value"])
        c = c.filter(pl.col("variable").is_in(["revenue_ttm", "round7__revenue_ttm"]))
        conflito += [(v, r["company_id"], r["reference_date"][:10], r["variable"], r["value"]) for r in c.iter_rows(named=True)]
    ligadas = []
    for r in t.iter_rows(named=True):
        fim = mais_meses(r["reference_date"], 9)
        par = "round7__revenue_ttm" if r["variable"].startswith("round7__") else "revenue_ttm"
        x = sorted(f"{d}={val:.0f}" for (v, cia, d, var, val) in conflito
                   if v == r["visao"] and cia == r["company_id"] and var == par and r["reference_date"] <= d <= fim)
        ligadas.append(" ".join(x))
    t = t.with_columns(pl.Series("ttm_em_conflito_que_contem", ligadas))
    t = t.select("visao", "company_id", "reference_date", "variable", "value", "formula", "status", "reasons", "observation_document",
                 "component_documents", "ttm_em_conflito_que_contem").sort("visao", "company_id", "reference_date", "variable")
    t.write_csv(saida / "m1c_receita_trimestral_negativa.csv")
    pl.Config.set_tbl_rows(200)
    pl.Config.set_tbl_cols(12)
    pl.Config.set_fmt_str_lengths(60)
    pl.Config.set_tbl_width_chars(260)
    print(t.group_by("visao", "variable").agg(pl.len(), pl.col("company_id").n_unique().alias("companhias"),
                                               (pl.col("ttm_em_conflito_que_contem") != "").sum().alias("com_ttm_em_conflito")).sort("visao", "variable"))
    print(t.group_by("visao", "formula").len().sort("visao", "len", descending=[False, True]))
    print(t.filter(pl.col("variable") == "revenue_quarter").select("visao", "company_id", "reference_date", "value", "formula", "ttm_em_conflito_que_contem"))


if __name__ == "__main__":
    trilha, extracao, saida, grande, modo = sys.argv[1:6]
    saida, grande = Path(saida), Path(grande)
    grande.mkdir(parents=True, exist_ok=True)
    if modo == "juntar":
        juntar(Path(extracao), saida, grande)
    else:
        uma_visao(Path(trilha), grande, modo)
