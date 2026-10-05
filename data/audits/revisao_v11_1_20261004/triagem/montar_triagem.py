"""v11.1: lista das janelas da base v11 com quebra da série B3 e sem decisão de nenhum tema (mais as quatro janelas da auditoria
independente), por tipo de quebra, para a triagem E17.

Executar da raiz: python data/audits/revisao_v11_1_20261004/triagem/montar_triagem.py
Janelas: base v11 (data/exports/mestrado_didatico_v11_20261004) com return_cross_check = sem_comparacao_b3_quebra e sem linha em
data/audits/revisao_v11_20261004/retornos/decisoes_retorno_v11.csv nem em E10/reconstrucoes.csv; mais CVCB3 2023-03-31 (inconclusiva
da v9), IFCM3 2024-12-31, ONCO3 2025-09-30 e VVEO3 2026-06-30 (auditoria independente de 04/10/2026). Para cada janela: pontas,
símbolo, retorno do provedor e as quebras da série B3 do papel dentro da janela (data, motivo, marcas ex, eventos).
Grupos: acoes (evento em ações sem registro), dinheiro (provento sem registro), subscricao (cisão ou subscrição; inclui as da auditoria).
Saída: janelas_triagem.csv e resumo.json.
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
KEY = ["company_id", "formation_date"]
SERIES = ["data/research/serie_b3_20261002/series_b3.parquet", "data/research/serie_b3_recuperadas_20261003/series_b3.parquet",
          "data/research/serie_b3_v11_20261004/series_b3.parquet", "data/research/serie_b3_sucessoes_v11_20261004/series_b3.parquet",
          "data/research/serie_b3_fictor_v11_20261004/series_b3.parquet"]
AUDIT = [("BR_CVM_023310", "2023-03-31"), ("BR_CVM_025747", "2024-12-31"), ("BR_CVM_026123", "2025-09-30"), ("BR_CVM_025682", "2026-06-30")]
GROUP = {"unrecorded_stock_event": "acoes", "unrecorded_cash_event": "dinheiro", "spinoff_or_subscription": "subscricao"}


def main():
    b = pl.read_parquet(ROOT / "data/exports/mestrado_didatico_v11_20261004/base_principal.parquet").with_columns(pl.col("formation_date").cast(pl.Date))
    dec = pl.read_csv(ROOT / "data/audits/revisao_v11_20261004/retornos/decisoes_retorno_v11.csv", infer_schema_length=0).select(
        "company_id", pl.col("formation_date").str.to_date())
    e10 = pl.read_csv(ROOT / "data/audits/revisao_v11_20261004/evidencias/E10_subscricoes_direitos/reconstrucoes.csv", infer_schema_length=0).select(
        "company_id", pl.col("formation_date").str.to_date())
    x = b.filter(pl.col("return_cross_check") == "sem_comparacao_b3_quebra").join(dec, on=KEY, how="anti").join(e10, on=KEY, how="anti")
    audit = pl.DataFrame({"company_id": [c for c, _ in AUDIT], "formation_date": [d for _, d in AUDIT]}).with_columns(pl.col("formation_date").str.to_date())
    x = pl.concat([x.select(KEY), b.join(audit, on=KEY, how="semi").select(KEY)]).unique()
    w = pl.read_parquet(ROOT / "data/audits/formacao_v11_20261004/resultado/retornos_formacao.parquet",
                        columns=KEY + ["provider_symbol", "entry", "exit", "return_yahoo_adj"])
    p = pl.read_parquet(ROOT / "data/audits/formacao_v11_20261004/resultado/painel_formacao.parquet", columns=KEY + ["ticker", "predecessor_ticker"])
    x = x.join(w, on=KEY, how="left").join(p, on=KEY, how="left").join(b.select(KEY + [pl.col("name").alias("company_name"), "new_v11", "return_cross_check"]), on=KEY, how="left")
    x = x.with_columns(pl.when(pl.col("provider_symbol").str.ends_with(".SA")).then(pl.col("ticker") + ".B3").otherwise(pl.col("provider_symbol")).alias("b3_symbol"))
    bars = pl.concat([pl.scan_parquet(ROOT / s).select("provider_symbol", "date", "break_reason", "ex_marks", "events", "close", "source_ticker")
                      .filter(pl.col("provider_symbol").is_in(x["b3_symbol"].unique().to_list())).collect() for s in SERIES]).unique(["provider_symbol", "date"])
    br = (x.join(bars.filter(pl.col("break_reason").is_not_null()), left_on="b3_symbol", right_on="provider_symbol", how="inner")
          .filter((pl.col("date") > pl.col("entry")) & (pl.col("date") <= pl.col("exit")))
          .group_by(KEY).agg(pl.col("date").cast(pl.String).str.join("; ").alias("datas_quebra"), pl.col("break_reason").unique().sort().str.join("; ").alias("motivos_quebra"),
                             pl.col("ex_marks").fill_null("").str.join("; ").alias("marcas_ex"), pl.col("events").fill_null("").str.join("; ").alias("eventos_b3")))
    x = x.join(br, on=KEY, how="left")
    audit_keys = set(AUDIT)
    x = x.with_columns(pl.struct(KEY + ["motivos_quebra"]).map_elements(
        lambda s: "subscricao" if (s["company_id"], str(s["formation_date"])) in audit_keys else
        next((GROUP[k] for k in ["spinoff_or_subscription", "unrecorded_stock_event", "unrecorded_cash_event"] if s["motivos_quebra"] and k in s["motivos_quebra"]), "sem_quebra_na_janela"),
        return_dtype=pl.String).alias("grupo"),
        pl.struct(KEY).map_elements(lambda s: (s["company_id"], str(s["formation_date"])) in audit_keys, return_dtype=pl.Boolean).alias("auditoria"))
    x = x.sort("grupo", *KEY)
    x.write_csv(O / "janelas_triagem.csv")
    summary = {"janelas": x.height, "por_grupo": {r["grupo"]: r["len"] for r in x.group_by("grupo").len().sort("grupo").iter_rows(named=True)},
               "novas_v11": int(x["new_v11"].sum()), "auditoria": int(x["auditoria"].sum())}
    (O / "resumo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
