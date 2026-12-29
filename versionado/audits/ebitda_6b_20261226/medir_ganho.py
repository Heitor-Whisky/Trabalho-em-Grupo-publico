"""Quantas células de EBITDA de 12 meses a coleta 6b preenche num painel publicado. Só leitura; aproxima a regra do motor, não a substitui.

Uso: python medir_ganho.py --painel <painel.parquet> [<outro.parquet> ...] --documentos <documentos.parquet> --saida <ganho.csv>

--documentos  saída de extrair_cvm.py (auditoria da Base 4.0): a data em que cada DFP foi recebida

Um valor entra se a célula está vazia, o escopo é o da célula (o individual só onde a base lê o individual, porque a companhia não tem
consolidado; a visão da época, primeiro painel, é que diz) e a D&A implícita (divulgado menos EBIT) bate a 1% do valor com a DVA ou com a DFC,
ou fica entre metade da menor e o dobro da maior. Na visão da época, o documento também precisa ter sido entregue até a primeira DFP do
exercício. Na reapresentada, o motor ainda descarta o divulgado mais velho que a reapresentação lida, o que aqui não se vê.
"""
import argparse
from pathlib import Path

import polars as pl

K = ["company_id", "reference_date"]
PASTA = Path(__file__).resolve().parent
FONTES = ["dda_dva_ttm", "dda_dfc_candidate_ttm"]


def dia(c):
    return pl.col(c).cast(pl.String).str.slice(0, 10)


def coleta():
    c = pl.read_csv(PASTA / "coleta_final/coleta.csv", infer_schema=False).filter(pl.col("cvm_valor_reais").is_not_null())
    d = pl.read_csv(PASTA / "documentos_candidatos.csv", infer_schema=False).select("company_id", "exercicio", "sha256", "entrega")
    c = c.join(d, on=["company_id", "exercicio", "sha256"], how="left", validate="1:1")
    return c.select("company_id", "companhia", "tipo_documento", "escopo", "entrega", reference_date=pl.col("exercicio") + "-12-31",
                    divulgado=pl.col("cvm_valor_reais").cast(pl.Float64))


def medir(c, painel, dfp, regime):
    p = pl.read_parquet(painel, columns=K + ["ebit_ttm", "ebitda_ttm", *FONTES]).with_columns(dia("reference_date"))
    x = c.join(p, on=K, how="left").join(dfp, on=K, how="left").join(regime, on=K, how="left").with_columns(implicita=pl.col("divulgado") - pl.col("ebit_ttm"))
    menor, maior = pl.min_horizontal(FONTES), pl.max_horizontal(FONTES)
    par = pl.any_horizontal([((pl.col("implicita") - pl.col(f)).abs() <= 0.01 * pl.col("divulgado").abs()).fill_null(False) for f in FONTES])
    faixa = ((menor >= 0) & (pl.col("implicita") >= 0.5 * menor) & (pl.col("implicita") <= 2 * maior)).fill_null(False)
    x = x.with_columns(resultado=pl.when((pl.col("escopo") == "consolidado") != pl.col("source_consolidated")).then(pl.lit("escopo_diferente_da_base"))
                       .when(pl.col("ebit_ttm").is_null()).then(pl.lit("sem_ebit")).when(pl.col("ebitda_ttm").is_not_null()).then(pl.lit("ja_tem_ebitda"))
                       .when(par).then(pl.lit("entra_bate_a_1%")).when(faixa).then(pl.lit("entra_na_faixa")).otherwise(pl.lit("fora_da_faixa")),
                       ate_a_dfp=(pl.col("entrega") <= pl.col("dfp")).fill_null(False))
    return x.drop("source_consolidated").with_columns(painel=pl.lit(Path(painel).stem))


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--painel", required=True, nargs="+")
    a.add_argument("--documentos", required=True)
    a.add_argument("--saida", required=True)
    a = a.parse_args()
    dfp = pl.read_parquet(a.documentos).select("company_id", reference_date=dia("DT_REFER"), r=dia("DT_RECEB")).group_by(K).agg(dfp=pl.col("r").min())
    regime = pl.read_parquet(a.painel[0], columns=K + ["source_consolidated"]).with_columns(dia("reference_date"))
    x = pl.concat([medir(coleta(), p, dfp, regime) for p in a.painel]).sort("painel", *K)
    x.write_csv(a.saida)
    for linha in x.group_by("painel", "resultado", "ate_a_dfp").len().sort("painel", "resultado", "ate_a_dfp").iter_rows():
        print(*linha)


if __name__ == "__main__":
    main()
