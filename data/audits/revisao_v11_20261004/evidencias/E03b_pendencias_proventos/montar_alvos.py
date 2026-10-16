"""E03b: monta a lista das janelas pendentes do E03 e os proventos de cada uma (somente leitura fora desta pasta).

Pendências (verificacao.json do E03):
  E03-16b  5 omissões totais em que a série B3 não fecha (EUCA4 2011, PETR3 2013, EVEN3 2016, CLSC4 2021 e 2023);
  E03-V01/V02/V03  proventos marcados na COTAHIST sem registro na B3 e omitidos pelo Yahoo (CSNA3 2018, EUCA3 2020, DASA3 2022);
  E03-17b  omissões parciais com |dif| >= 1 pp ou sem retorno B3 comparável (37), menos as 5 decididas no E04
           (LEVE3 2014, CYRE3 2015, GRND3 2017, TPIS3 2023 e HBOR3 2025, correcoes.csv do E04) = 32.

Saídas (nesta pasta): alvos.csv (uma linha por janela) e eventos_alvo.csv (uma linha por provento registrado na B3 em
(entrada, saída], com o fator implícito do Yahoo no trecho do evento e o valor por ação que ele equivale).

Uso (da raiz do projeto, P314): python data/audits/revisao_v11_20261004/evidencias/E03b_pendencias_proventos/montar_alvos.py
"""
import json
import math
from pathlib import Path

import polars as pl

PASTA = Path(__file__).resolve().parent
E03 = PASTA.parent / "E03_omissoes_proventos"
E04 = PASTA.parent / "E04_inconclusivos_parciais_lupa"

TOTAIS_16B = [("BR_CVM_005770", "2011-09-30"), ("BR_CVM_009512", "2013-03-31"), ("BR_CVM_020524", "2016-03-31"),
              ("BR_CVM_002461", "2021-12-31"), ("BR_CVM_002461", "2023-06-30")]
SEM_REGISTRO = {("BR_CVM_004030", "2018-06-30"): ("E03-V01", "2018-08-23", "ED"),
                ("BR_CVM_005770", "2020-12-31"): ("E03-V02", "2021-01-07", "EJ"),
                ("BR_CVM_019623", "2022-09-30"): ("E03-V03", "2022-12-27", "EJ")}


def main():
    om = pl.read_csv(E03 / "omissoes.csv", infer_schema_length=0).with_columns(
        [pl.col(c).cast(pl.Float64) for c in ["dif_pp", "retorno_b3", "retorno_yahoo", "residuo_log"]])
    e04 = pl.read_csv(E04 / "correcoes.csv", infer_schema_length=0).select("company_id", "formation_date")
    e04_keys = set(map(tuple, e04.rows()))
    parciais = om.filter((pl.col("omissao") == "parcial") & (pl.col("decisao") != "ja_corrigida_v9")).filter(
        (pl.col("dif_pp").abs() >= 1) | pl.col("retorno_b3").is_null())
    assert parciais.height == 37, parciais.height
    sobrepostas = [k for k in map(tuple, parciais.select("company_id", "formation_date").rows()) if k in e04_keys]
    assert len(sobrepostas) == 5, sobrepostas
    parciais = parciais.filter(~pl.struct("company_id", "formation_date").map_elements(
        lambda s: (s["company_id"], s["formation_date"]) in e04_keys, return_dtype=pl.Boolean))
    totais = om.filter(pl.struct("company_id", "formation_date").map_elements(
        lambda s: (s["company_id"], s["formation_date"]) in set(TOTAIS_16B), return_dtype=pl.Boolean))
    assert totais.height == 5
    cols = ["company_id", "formation_date", "empresa", "ticker", "provider_symbol", "b3_symbol", "na_base_v9", "entry", "exit",
            "retorno_yahoo", "retorno_b3", "dif_pp", "residuo_log", "omissao", "criterios_falhos", "entry_segment", "exit_segment",
            "entry_volume_b3", "exit_volume_b3"]
    a = pl.concat([totais.select(cols).with_columns(pl.lit("E03-16b").alias("pendencia")),
                   parciais.select(cols).with_columns(pl.lit("E03-17b").alias("pendencia"))])
    # Os três casos sem registro na B3 (janelas da formação, retorno Yahoo do E03).
    jm = pl.read_parquet(E03 / "tmp/janelas_metricas.parquet")
    extra = []
    for (cid, fd), (pid, ex, marca) in SEM_REGISTRO.items():
        r = jm.filter((pl.col("company_id") == cid) & (pl.col("formation_date") == pl.lit(fd).str.to_date())).to_dicts()[0]
        extra.append({"company_id": cid, "formation_date": fd, "empresa": None, "ticker": r["ticker"], "provider_symbol": r["provider_symbol"],
                      "b3_symbol": r["b3_symbol"], "na_base_v9": str(r["na_base_v9"]).lower(), "entry": str(r["entry"]), "exit": str(r["exit"]),
                      "retorno_yahoo": r["retorno_yahoo"], "retorno_b3": None, "dif_pp": None, "residuo_log": None, "omissao": "sem_registro_b3",
                      "criterios_falhos": None, "entry_segment": str(r["entry_segment"]), "exit_segment": str(r["exit_segment"]),
                      "entry_volume_b3": str(r["entry_volume_b3"]), "exit_volume_b3": str(r["exit_volume_b3"]), "pendencia": pid})
    a = pl.concat([a, pl.DataFrame(extra, schema=a.schema)]).with_columns(
        (pl.col("company_id").str.replace("BR_CVM_", "").cast(pl.Int64)).alias("codigo_cvm")).sort("formation_date", "ticker")
    a.write_csv(PASTA / "alvos.csv")

    # Proventos registrados na B3 em (entrada, saída] e o fator do Yahoo no trecho.
    ev = pl.read_parquet(E03 / "tmp/eventos_metricas.parquet")
    tr = pl.read_parquet(E03 / "tmp/trechos_evento.parquet")
    linhas = []
    for r in a.to_dicts():
        en, ex = pl.Series([r["entry"]]).str.to_date()[0], pl.Series([r["exit"]]).str.to_date()[0]
        e = ev.filter((pl.col("provider_symbol") == r["b3_symbol"]) & (pl.col("date") > en) & (pl.col("date") <= ex) & (pl.col("kind") == "cash"))
        t = tr.filter((pl.col("company_id") == r["company_id"]) & (pl.col("formation_date") == pl.lit(r["formation_date"]).str.to_date()))
        cy = {d: v for d, v in zip(t["data_evento"].to_list(), t["c_y"].to_list())}
        for x in e.to_dicts():
            c_y = cy.get(x["date"])
            linhas.append({"company_id": r["company_id"], "formation_date": r["formation_date"], "ticker": r["ticker"], "pendencia": r["pendencia"],
                           "com_date": str(x["com_date"]), "data_ex": str(x["date"]), "label": x["label"], "valor_b3": x["value_per_share"],
                           "registros_b3": x["registros_b3"], "k_mesmo_codigo": x["k_mesmo_codigo"], "contagem_serie": x["contagem_serie"],
                           "fech_pre_ex_cotahist": x["prev_close"], "data_pre_ex": str(x["prev_date"]), "marca_ex": x["ex_marks"],
                           "c_b3_dia": x["c_b3"], "c_y_trecho": c_y,
                           "valor_yahoo_equivalente": (x["prev_close"] * (1 - math.exp(-c_y))) if c_y is not None else None,
                           "data_aprovacao_b3": x["b3_data_aprovacao"], "source_ticker": x["source_ticker"]})
    pl.DataFrame(linhas).write_csv(PASTA / "eventos_alvo.csv")
    print(a.group_by("pendencia").len().sort("pendencia"))
    print("eventos:", len(linhas))


if __name__ == "__main__":
    main()
