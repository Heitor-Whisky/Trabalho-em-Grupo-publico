"""Alertas de comparabilidade da base v17: alertas_comparabilidade_v16.csv mais curadoria/comparabilidade/alertas_novos.csv.
Executar da raiz: python data/audits/didatico_v17_20261030/gerar_alertas_comparabilidade_v17.py
Saída: alertas_comparabilidade_v17.csv. Falha se as colunas diferirem, se a contagem não for 483 + 30 ou se a chave se repetir. Com --conferir-formacao, depois da
formação v17, roda join_window_alerts (a função da preparação) sobre o painel da formação: nenhum alerta sem linha.
"""
import json
import sys

import polars as pl

from _v17 import CURADORIA, D16, FORMATION, O

KEY = ["company_id", "formation_date"]
EXPECTED = {"v16": 483, "novos": 30, "v17": 513}


def main():
    old = pl.read_csv(D16 / "alertas_comparabilidade_v16.csv", infer_schema_length=0)
    new = pl.read_csv(CURADORIA / "comparabilidade/alertas_novos.csv", infer_schema_length=0)
    if old.columns != new.columns:
        raise SystemExit(f"colunas diferentes: {set(old.columns) ^ set(new.columns)}")
    out = pl.concat([old, new])
    assert (old.height, new.height, out.height) == (EXPECTED["v16"], EXPECTED["novos"], EXPECTED["v17"]), (old.height, new.height, out.height)
    assert not out.select(KEY).is_duplicated().any(), "chave repetida nos alertas"
    out.write_csv(O / "alertas_comparabilidade_v17.csv")
    res = {"v16": old.height, "novos": new.height, "v17": out.height, "chaves": out.select(KEY).unique().height}
    if "--conferir-formacao" in sys.argv:
        panel = pl.read_parquet(FORMATION, columns=KEY).with_columns(pl.col("formation_date").cast(pl.String).str.slice(0, 10))
        orphans = out.join(panel, on=KEY, how="anti")
        if orphans.height:
            raise SystemExit(f"alerta sem linha no painel da formação: {orphans.select(KEY).rows()[:10]}")
        res["sem_linha_na_formacao"] = 0
    print(json.dumps(res, ensure_ascii=False))


if __name__ == "__main__":
    main()
