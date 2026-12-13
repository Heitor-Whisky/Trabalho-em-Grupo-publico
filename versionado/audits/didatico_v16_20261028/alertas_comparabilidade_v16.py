"""Alertas de comparabilidade da base v16: os da v12.1 com curadoria (data/audits/didatico_v12_1_20261017/comparabilidade/
alertas_comparabilidade_v12_1_com_curadoria.csv), sem mudança, mais os da Rumo Logística: o evento EVT023 da Cosan Logística
(incorporação das ações da ALL em 01/04/2015, de que a Rumo Logística é a adquirente direta), espelhado nas formações v16 da Rumo
Logística por mirror_alerts (data/audits/formacao_v16_20261028/preparar_insumos_formacao_v16.py, Fase 4).
Conferência: em cada formação da Rumo Logística, event_breaks(reference_date) (a regra escrita que reproduz as 27 formações da Cosan
Logística) tem de dar as mesmas quebras de crescimento e de nível do alerta espelhado, e nenhuma quebra onde não há alerta.
Executar da raiz, depois da formação v16: python data/audits/didatico_v16_20261028/alertas_comparabilidade_v16.py
Saída: alertas_comparabilidade_v16.csv nesta pasta.
"""
import json
from datetime import date

import polars as pl

from _v16 import FORMATION, O, ROOT, RUMO, load

I = load("data/audits/formacao_v16_20261028/preparar_insumos_formacao_v16.py")
SOURCE = ROOT / "data/audits/didatico_v12_1_20261017/comparabilidade/alertas_comparabilidade_v12_1_com_curadoria.csv"


def main():
    alerts = pl.read_csv(SOURCE, infer_schema_length=0)
    if alerts.filter(pl.col("company_id") == RUMO).height:
        raise SystemExit("a Rumo Logística já tem alerta")
    keys = pl.read_parquet(FORMATION, columns=["company_id", "formation_date", "reference_date"]).filter(pl.col("company_id") == RUMO).with_columns(
        pl.col("formation_date").cast(pl.String).str.slice(0, 10), pl.col("reference_date").cast(pl.String).str.slice(0, 10))
    mirrored = I.mirror_alerts(alerts, keys)
    by_date = {r["formation_date"]: r for r in mirrored.iter_rows(named=True)}
    checks, bad = [], []
    for r in keys.sort("formation_date").iter_rows(named=True):
        growth, level = I.event_breaks(date.fromisoformat(r["reference_date"]))
        a = by_date.get(r["formation_date"])
        got = (a["quebra_comparabilidade_crescimento"] == "true", a["quebra_comparabilidade_nivel"] == "true") if a else (False, False)
        checks.append({"formation_date": r["formation_date"], "reference_date": r["reference_date"], "regra": [growth, level], "alerta": list(got)})
        if (growth, level) != got:
            bad.append(r["formation_date"])
    if bad:
        raise SystemExit(f"alerta espelhado diferente da regra event_breaks nas formações {bad}")
    out = pl.concat([alerts, mirrored.select(alerts.columns)])
    out.write_csv(O / "alertas_comparabilidade_v16.csv")
    print(json.dumps({"v12_1": alerts.height, "v16": out.height, "rumo": mirrored.height, "formacoes_da_rumo": keys.height, "conferencia": checks},
                     ensure_ascii=False))


if __name__ == "__main__":
    main()
