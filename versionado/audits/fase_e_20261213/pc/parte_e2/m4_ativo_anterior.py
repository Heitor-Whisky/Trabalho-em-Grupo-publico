"""Conferência E2 (fase E, 13/12/2026), M4: companhia-veículo sem ativo de doze meses antes (achado 7).

No painel da rodada5 (``<trilha>/<visao>/reintegrado/analytical_wide.parquet``), as linhas com algum fluxo de doze meses preenchido (receita, EBIT,
lucro, FCO TTM, nas duas famílias de colunas) e ``assets_prior_year_at_current_cutoff`` vazio ou zero. Para cada uma, o ativo do fim do exercício
anterior (31/12 do ano anterior) conhecido no corte da linha: a célula ``assets`` da mesma companhia nessa data, no painel longo, com
knowledge_date até o corte da linha (o knowledge_date da célula assets_prior_year_at_current_cutoff da linha; sem ela, o da célula assets).

Classes: anterior_zero; vazio_fim_exercicio_abaixo_1_20 (o fim do exercício conhecido é menor que 1/20 do ativo atual); vazio_fim_exercicio_ok (é
conhecido e não é tão menor); vazio_sem_fim_exercicio (nenhuma célula assets de 31/12 do ano anterior conhecida no corte).

Lê o painel longo um grupo de linhas por vez, só as colunas variable, company_id, reference_date, knowledge_date e value. Só leitura.
Uso: python -m marketdata conferir --esperar --teto 4 m4_ativo_anterior.py <trilha> <visao> <saida_pequena>
"""
import sys
from pathlib import Path

import polars as pl
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.parquet as pq

pa.set_memory_pool(pa.system_memory_pool())
FLUXOS = ["revenue_ttm", "round7__revenue_ttm", "ebit_ttm", "round7__ebit_ttm", "net_income_total_ttm", "net_income_owners_ttm", "cfo_ttm", "round7__cfo_ttm"]
VARIAVEIS = ["assets", "assets_prior_year_at_current_cutoff"]


def longo(caminho: Path) -> pl.DataFrame:
    arquivo = pq.ParquetFile(caminho, pre_buffer=False)
    partes = []
    for g in range(arquivo.metadata.num_row_groups):
        t = arquivo.read_row_group(g, columns=["variable", "company_id", "reference_date", "knowledge_date", "value"], use_threads=False)
        f = pc.is_in(t.column("variable"), value_set=pa.array(VARIAVEIS, pa.large_string()))
        if pc.any(f).as_py():
            partes.append(t.filter(f).combine_chunks())
    return pl.from_arrow(pa.concat_tables(partes))


def main(trilha: str, visao: str, saida: str) -> None:
    base = Path(trilha) / visao / "reintegrado"
    largo = pl.read_parquet(base / "analytical_wide.parquet", columns=["company_id", "reference_date", "assets", "assets_prior_year_at_current_cutoff",
                                                                         *FLUXOS])
    celulas = longo(base / "analytical_long.parquet").with_columns(pl.col("reference_date").str.slice(0, 10), pl.col("knowledge_date").str.slice(0, 10))
    duplas = celulas.group_by("company_id", "reference_date", "variable").len().filter(pl.col("len") > 1).height
    corte = (celulas.filter(pl.col("variable") == "assets_prior_year_at_current_cutoff").select("company_id", "reference_date", pl.col("knowledge_date").alias("k1"))
             .unique(["company_id", "reference_date"], keep="first")
             .join(celulas.filter(pl.col("variable") == "assets").select("company_id", "reference_date", pl.col("knowledge_date").alias("k2"))
                   .unique(["company_id", "reference_date"], keep="first"), on=["company_id", "reference_date"], how="full", coalesce=True)
             .select("company_id", "reference_date", pl.coalesce("k1", "k2").alias("corte")))
    linhas = (largo.with_columns(pl.col("reference_date").str.slice(0, 10))
              .filter(pl.any_horizontal([pl.col(c).is_not_null() for c in FLUXOS]))
              .filter(pl.col("assets_prior_year_at_current_cutoff").is_null() | (pl.col("assets_prior_year_at_current_cutoff") == 0))
              .join(corte, on=["company_id", "reference_date"], how="left")
              .with_columns((pl.col("reference_date").str.slice(0, 4).cast(pl.Int32) - 1).cast(pl.String).alias("ano_anterior"))
              .with_columns((pl.col("ano_anterior") + "-12-31").alias("fim_exercicio_anterior")))
    fins = celulas.filter((pl.col("variable") == "assets") & pl.col("reference_date").str.ends_with("-12-31")).select(
        "company_id", pl.col("reference_date").alias("fim_exercicio_anterior"), pl.col("knowledge_date").alias("k_fim"), pl.col("value").alias("ativo_fim"))
    # o ativo do fim do exercício conhecido no corte: entre as células conhecidas até o corte, a de knowledge_date mais recente
    conhecidos = (linhas.select("company_id", "reference_date", "fim_exercicio_anterior", "corte").join(fins, on=["company_id", "fim_exercicio_anterior"])
                  .filter(pl.col("k_fim").is_not_null() & pl.col("corte").is_not_null() & (pl.col("k_fim") <= pl.col("corte")) & pl.col("ativo_fim").is_not_null())
                  .sort("k_fim").group_by("company_id", "reference_date", maintain_order=True).last()
                  .select("company_id", "reference_date", "k_fim", "ativo_fim"))
    linhas = linhas.join(conhecidos, on=["company_id", "reference_date"], how="left").with_columns(
        pl.when(pl.col("assets_prior_year_at_current_cutoff") == 0).then(pl.lit("anterior_zero"))
        .when(pl.col("ativo_fim").is_null()).then(pl.lit("vazio_sem_fim_exercicio"))
        .when(pl.col("assets").is_not_null() & (pl.col("ativo_fim").abs() < pl.col("assets").abs() / 20)).then(pl.lit("vazio_fim_exercicio_abaixo_1_20"))
        .otherwise(pl.lit("vazio_fim_exercicio_ok")).alias("classe"))
    colunas = ["company_id", "reference_date", "corte", "classe", "assets", "assets_prior_year_at_current_cutoff", "fim_exercicio_anterior", "k_fim",
               "ativo_fim", *FLUXOS]
    Path(saida).mkdir(parents=True, exist_ok=True)
    linhas.select(colunas).sort("classe", "company_id", "reference_date").write_csv(Path(saida) / f"m4_linhas_{visao}.csv")
    resumo = linhas.with_columns(pl.col("reference_date").str.slice(0, 4).alias("ano")).group_by("classe", "ano").len().sort("classe", "ano")
    resumo.write_csv(Path(saida) / f"m4_resumo_{visao}.csv")
    pl.Config.set_tbl_rows(80)
    print(visao, "linhas do painel:", largo.height, "| células (companhia, data, variável) repetidas no longo:", duplas)
    print(linhas.group_by("classe").len().sort("classe"))
    print(linhas.filter(pl.col("classe") != "vazio_sem_fim_exercicio").select(colunas[:9]))
    print(resumo)


if __name__ == "__main__":
    main(*sys.argv[1:4])
