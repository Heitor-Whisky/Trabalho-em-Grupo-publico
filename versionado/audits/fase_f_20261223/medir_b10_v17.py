"""B10 da fase F, o que se lê sem as séries da B3: em quais janelas da v17 com preço direto da B3 a fórmula do dia-ex pode mudar o retorno.

O ajuste da janela é (ajustado na saída / na entrada) / (fechamento na saída / na entrada). Com ajuste 1 não houve evento, e as duas fórmulas dão o mesmo
retorno. Com um provento de fração d do preço, a antiga dá P / (P anterior - D) e a canônica (P + D) / P anterior: a diferença na janela é d x G x r / (1 + r),
com G o retorno bruto da janela e r o retorno do dia-ex. A coluna ``dia_ex_necessario`` é o menor |r| que leva a diferença a 0,1 ponto percentual, tratando o
ajuste como um provento só. Ajuste abaixo de 1 ou acima de 1,5 é grupamento ou desdobramento: fica à parte, porque o provento não se separa dele aqui.

Uso: python versionado/audits/fase_f_20261223/medir_b10_v17.py   (grava b10_janelas_diretas_v17.csv ao lado)
"""
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parent
RETURNS = HERE.parents[1] / "audits/formacao_v17_20261030/resultado/retornos_formacao.parquet"
LIMIT = 0.001
BANDS = (0.01, 0.02, 0.05, 0.10)


def windows() -> pl.DataFrame:
    r = pl.read_parquet(RETURNS).filter((pl.col("horizon_months") == 3) & pl.col("provider_symbol").str.ends_with(".B3")
                                        & pl.col("return_correction_type").is_null() & pl.col("return_yahoo_adj").is_not_null())
    gross = pl.col("exit_adjusted") / pl.col("entry_adjusted")
    r = r.with_columns((gross / (pl.col("exit_close") / pl.col("entry_close"))).alias("ajuste"), gross.alias("_g"))
    share = 1 - 1 / pl.col("ajuste")
    need = LIMIT / (share * pl.col("_g"))
    kind = (pl.when((pl.col("ajuste") - 1).abs() <= 1e-6).then(pl.lit("sem_evento")).when((pl.col("ajuste") < 1) | (pl.col("ajuste") > 1.5)).then(pl.lit("evento_de_quantidade"))
            .otherwise(pl.lit("provento")))
    # with r < 0 the move needed is u / (1 + u), the smaller of the two signs
    return r.with_columns(kind.alias("situacao")).with_columns(pl.when(pl.col("situacao") == "provento").then(need / (1 + need)).alias("dia_ex_necessario")).select(
        "company_id", "formation_date", "provider_symbol", "return_yahoo_adj", "ajuste", "situacao", "dia_ex_necessario").sort("company_id", "formation_date")


if __name__ == "__main__":
    w = windows()
    w.filter(pl.col("situacao") != "sem_evento").write_csv(HERE / "b10_janelas_diretas_v17.csv", float_precision=6)
    print(w.height, dict(sorted(w.group_by("situacao").len().iter_rows())))
    for b in BANDS:
        print(f"dia-ex de até {b:.0%} já basta:", w.filter(pl.col("dia_ex_necessario") <= b).height)
