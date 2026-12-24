"""A variante "só B3" medida na última janela fechada da v17 (30/06/2026): o preço do Yahoo é cortado no meio da janela e segue pela série da B3.

    python versionado/audits/so_b3_20261224/medir.py <series_b3.parquet canônica> <pasta de saída>

O corte de 25/08/2026 fica tão longe do começo da janela quanto o de 25/11/2026 fica do da janela de 30/09/2026. Compara o retorno com o do Yahoo inteiro, e o
que a base usaria depois de ``b3_window_corrections`` nos dois casos.
"""
import sys
from datetime import date
from pathlib import Path

import polars as pl

from marketdata.live.mercado_estendido import b3_prices
from marketdata.services.formation_panel import market_calendar
from marketdata.services.return_rules import b3_window_corrections

RAIZ = Path(__file__).resolve().parents[3]
CORTE, FORMACAO = date(2026, 8, 25), "2026-06-30"
KEY = ["company_id", "formation_date"]


def main():
    serie, saida = Path(sys.argv[1]), Path(sys.argv[2])
    saida.mkdir(parents=True, exist_ok=True)
    painel = pl.read_parquet(RAIZ / "versionado/audits/formacao_v17_20261030/resultado/painel_formacao.parquet")
    w = painel.with_columns(pl.col("formation_date").cast(pl.String).str.slice(0, 10)).filter(
        (pl.col("formation_date") == FORMACAO) & (pl.col("entry_price_source_3m") == "yahoo_chart_adjusted_close")).select(
        *KEY, "provider_symbol", pl.col("entry_3m").alias("entry"), pl.col("exit_3m").alias("exit"), pl.col("return_yahoo_adj_3m").alias("yahoo"))
    precos = pl.read_parquet(RAIZ / "versionado/research/precos_yahoo_v12_20261017/precos.parquet")
    barras, congelado = pl.read_parquet(serie), precos.filter(pl.col("date") <= CORTE)
    cauda, rel = b3_prices(congelado, barras, CORTE, precos["date"].max())
    novo = pl.concat([congelado, cauda])
    um = novo.select("provider_symbol", "date", "adjusted_close")
    r = (w.join(um.rename({"date": "entry", "adjusted_close": "a"}), on=["provider_symbol", "entry"], how="left")
         .join(um.rename({"date": "exit", "adjusted_close": "b"}), on=["provider_symbol", "exit"], how="left").with_columns((pl.col("b") / pl.col("a") - 1).alias("emendado")))
    final = {}
    for nome in ("yahoo", "emendado"):
        c, fica = b3_window_corrections(r.rename({nome: "return_yahoo_adj"}), barras)
        final[nome] = c.select(*KEY, pl.col("return").alias("final_" + nome))
        print(nome, "corrigidas pela B3:", c.height, "| marcadas sem série da B3:", fica.height)
    r = r.join(final["yahoo"], on=KEY, how="left").join(final["emendado"], on=KEY, how="left").with_columns(
        pl.coalesce("final_yahoo", "yahoo").alias("base_com_yahoo"), pl.coalesce("final_emendado", "emendado").alias("base_so_b3"))
    r = r.with_columns((pl.col("base_so_b3") - pl.col("base_com_yahoo")).alias("diferenca_na_base"), (pl.col("emendado") - pl.col("yahoo")).alias("diferenca_antes_da_regra"),
                       (pl.col("base_com_yahoo") - pl.col("yahoo")).alias("efeito_da_regra_da_b3"))
    dias = [set(market_calendar(p, 20).filter(pl.col("date") > CORTE)["date"]) for p in (precos, novo)]
    falta = r.filter(pl.col("emendado").is_null())
    resumo = {"janelas": r.height, "com_retorno": r["base_so_b3"].is_not_null().sum(), "sem_retorno": falta["provider_symbol"].to_list(),
              "iguais_na_base": r.filter(pl.col("diferenca_na_base").abs() <= 1e-9).height,
              "acima_de_0_1pp_na_base": r.filter(pl.col("diferenca_na_base").abs() > .001).height, "acima_de_1pp_na_base": r.filter(pl.col("diferenca_na_base").abs() > .01).height,
              "acima_de_1pp_antes_da_regra": r.filter(pl.col("diferenca_antes_da_regra").abs() > .01).height, "calendario_igual": dias[0] == dias[1], "pregoes_novos": len(dias[1]),
              "param_na_quebra": len(rel["stopped_at_break"]), "sem_serie": len(rel["without_capture"]), "sem_sobreposicao": len(rel["without_overlap"])}
    print(resumo)
    r.sort(pl.col("diferenca_na_base").abs().fill_null(9), descending=True).write_csv(saida / "janelas.csv")
    pl.DataFrame(rel["stopped_at_break"]).write_csv(saida / "quebras.csv")
    with pl.Config(tbl_rows=30, tbl_cols=20, tbl_width_chars=220):
        print(r.filter((pl.col("diferenca_na_base").abs() > .001) | (pl.col("diferenca_antes_da_regra").abs() > .01) | pl.col("emendado").is_null() | (pl.col("efeito_da_regra_da_b3").abs() > .01)).select(
            "company_id", "provider_symbol", "yahoo", "emendado", "base_com_yahoo", "base_so_b3", "efeito_da_regra_da_b3"))


if __name__ == "__main__":
    main()
