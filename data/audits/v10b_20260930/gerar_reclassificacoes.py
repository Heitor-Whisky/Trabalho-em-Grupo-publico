"""Reclassificações documentadas da v10b contra a v10a (entrada da trava de lacunas).

Uso (da raiz): python data/audits/v10b_20260930/gerar_reclassificacoes.py ANTES.parquet DEPOIS.parquet SAIDA.csv

Somente três classes, verificadas célula a célula; qualquer outra mudança
continua reprovando a trava:
R1 recuperação parcial: a célula era inicial/final/nunca e virou interna porque
   outra célula da mesma série (companhia × variável) passou a ter valor.
R2 refinamento do diagnóstico: a causa era source_window_never_published e o
   documento conhecido publica só o outro escopo (scope_transition_blocked entre
   as causas atuais); a causa principal passa à seguinte da precedência.
R3 operando passou a existir: a causa era de ausência na fonte e agora é outra,
   em companhia com data de início corrigida pelo catálogo v2 ou em 2011-2012
   (histórico do DFP 2010); a restrição remanescente fica visível.
"""
import sys
from pathlib import Path

import polars as pl

KEY = ["company_id", "reference_date", "variable"]
ABSENCE = ["source_window_never_published", "source_document_absent", "source_refiled_after_cutoff", "source_first_filed_after_cutoff"]
DECISIONS = Path(__file__).resolve().parent / "decisoes_datas_inicio.parquet"


def main(before_path, after_path, output):
    before = pl.read_parquet(before_path).select(KEY + [pl.col("gap_state").alias("estado_anterior"), pl.col("primary_cause").alias("causa_anterior")])
    after = pl.read_parquet(after_path).select(KEY + [pl.col("gap_state").alias("estado"), pl.col("primary_cause").alias("causa"), "causes"])
    j = before.join(after, on=KEY, how="inner")
    recovered = j.filter((pl.col("estado_anterior") != "available") & (pl.col("estado") == "available")).select("company_id", "variable").unique()
    r1 = j.filter((pl.col("estado") == "internal") & (pl.col("estado_anterior") != "internal")).join(recovered, on=["company_id", "variable"], how="semi").with_columns(
        pl.lit("R1 recuperação parcial: outra célula da mesma série passou a ter valor; a ausência, antes inicial/final, ficou interna e sinalizada").alias("justification"))
    r2 = j.filter((pl.col("estado") == "internal") & (pl.col("causa_anterior") == "source_window_never_published")
                  & (pl.col("causa") != "source_window_never_published") & pl.col("causes").list.contains("scope_transition_blocked")).with_columns(
        pl.lit("R2 refinamento do diagnóstico: o documento conhecido publica só o outro escopo; causa principal passa à seguinte").alias("justification"))
    corrected = pl.read_parquet(DECISIONS).filter(pl.col("decision") == "correct_start").select("company_id").unique()
    r3 = j.filter((pl.col("estado") == "internal") & pl.col("causa_anterior").is_in(ABSENCE) & ~pl.col("causa").is_in(ABSENCE)
                  & (pl.col("company_id").is_in(corrected["company_id"].implode()) | (pl.col("reference_date") < "2013-01-01"))).with_columns(
        pl.lit("R3 operando passou a existir (data de início corrigida ou histórico 2010); restrição remanescente agora visível").alias("justification"))
    out = pl.concat([r1, r2, r3]).drop("causes").unique(KEY, keep="first").sort(KEY)
    out.write_csv(output)
    print({"R1": r1.height, "R2": r2.height, "R3": r3.height, "total": out.height})


if __name__ == "__main__":
    main(*sys.argv[1:4])
