"""Insumos da formação v16 (plano v16, fase 4): o papel RUMO3 da Rumo Logística (BR_CVM_023450) nos candidatos, nos preços suplementares
da B3 e nos volumes de liquidez, e a regra dos alertas de comparabilidade dela (aplicada à formação v16 na Fase 5).

Executar da raiz: python data/audits/formacao_v16_20261028/preparar_insumos_formacao_v16.py

O trecho RUMO3 (ISIN BRRUMOACNOR3, 01/04/2015 a 10/03/2017) está dentro da série RAIL3.B3 da B3
(data/research/serie_b3_v15_20261024/serie_b3_20261002/series_b3.parquet), encadeada ALLL3 -> RUMO3 -> RAIL3 e atribuída à Rumo S.A.
(BR_CVM_017450), cujos candidatos usam só a ALLL3 (até 31/03/2015) e a RAIL3 (a partir de 13/03/2017). O precedente é a ALLL3: as
linhas ALLL3.B3 dos preços suplementares (series_b3_formacao_v15) e dos volumes (volumes_liquidez_v14) são as do trecho ALLL3 da
RAIL3.B3, com o símbolo trocado. A mesma função (stretch) tem de reproduzir a ALLL3.B3 nos dois arquivos, em todas as colunas, antes de
ser aplicada à RUMO3. Quebras do trecho: 03/08/2015 (evento de ações não registrado, marca G) e 28/12/2015 (subscrição, marca S); a
passagem RUMO3 -> RAIL3 em 13/03/2017 é contínua na série (segmento 4), o que é coerente com uma conversão de 1 para 1, mas vem dos
preços e não de documento: sem documento local, não há emenda dos papéis (a RAIL3 continua sem os meses da RUMO3 no beta).
Saídas nesta pasta: candidatos_v16.csv (os da v14 mais a RUMO3), series_b3_formacao_v16.parquet (os da v15 mais a RUMO3.B3),
volumes_liquidez_v16.parquet (os da v14 mais a RUMO3.B3) e insumos_formacao_v16.json (recibo, com as conferências).

Alertas de comparabilidade (mirror_alerts): a Rumo Logística é a adquirente direta das ações da ALL em 01/04/2015, o mesmo evento
(EVT023) que a curadoria registrou para a controladora Cosan Logística (BR_CVM_023485) em
data/audits/didatico_v12_1_20261017/comparabilidade/alertas_comparabilidade_v12_1_com_curadoria.csv, com o mesmo calendário
trimestral. Os alertas são espelhados literalmente (as mesmas formações e os mesmos valores: 7 formações, de 30/09/2015 a 31/03/2017,
crescimento em todas e nível nas quatro primeiras), nas formações em que a Rumo Logística tem linha. A regra do verificador original
(E13) não está escrita; event_breaks é a regra que reproduz as 7 linhas da Cosan Logística e a ausência de alerta nas demais formações
dela (conferido no teste), e serve de conferência do espelho na Fase 5:
- nível: o balanço de 12 meses antes da referência R é anterior ao evento E (R - 12 meses < E <= R; ativo médio e TTM);
- crescimento: a janela TTM comparativa do ano anterior começa antes do evento ((R - 24 meses) + 1 dia < E <= R).
"""
import calendar
import json
from datetime import date, timedelta
from pathlib import Path

import polars as pl

from marketdata.services.instrument_candidates import candidate_instrument_id
from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
OUT = Path(__file__).resolve().parent
CHAIN = ROOT / "data/research/serie_b3_v15_20261024/serie_b3_20261002/series_b3.parquet"
SUPPLEMENTARY = ROOT / "data/research/serie_b3_v15_20261024/series_b3_formacao_v15.parquet"
VOLUMES = ROOT / "data/audits/formacao_v14_20261019/volumes_liquidez_v14.parquet"
CANDIDATES = ROOT / "data/audits/formacao_v14_20261019/candidatos_v14.csv"
ALERTS = ROOT / "data/audits/didatico_v12_1_20261017/comparabilidade/alertas_comparabilidade_v12_1_com_curadoria.csv"
COMPANY, PARENT, CHAINED = "BR_CVM_023450", "BR_CVM_023485", "RAIL3.B3"
CANDIDATE = dict(company_id=COMPANY, ticker="RUMO3", isin="BRRUMOACNOR3", share_class="ON", valid_from="2015-04-01", valid_to="2017-03-10",
                 left_censored="false", provider_symbol="RUMO3.B3", predecessor_ticker=None, issuer_name="RUMO LOG",
                 price_source="b3_cotahist_total_return")
EVENT_TEXT = "Rumo Logística: incorporação de ações da ALL (01/04/2015), o evento EVT023 da controladora Cosan Logística"


def stretch(chain, source_ticker, symbol, columns):
    """The rows of one ticker inside a chained B3 series, under its own symbol, with ``columns``."""
    part = chain.filter((pl.col("provider_symbol") == CHAINED) & (pl.col("source_ticker") == source_ticker)).sort("date")
    if not part.height:
        raise ValueError(f"{source_ticker} sem linhas em {CHAINED}")
    return part.with_columns(pl.lit(symbol).alias("provider_symbol")).select(columns)


def volumes(chain, source_ticker, symbol):
    """Liquidity volumes of a stretch, in the shape of volumes_liquidez (B3 lot standard, BDI 02)."""
    part = stretch(chain, source_ticker, symbol, ["provider_symbol", "date", "financial_volume", "volume", "trades", "source_ticker"])
    return part.rename({"volume": "quantity"}).with_columns(pl.lit("02").alias("bdi_code")).select(
        "provider_symbol", "date", "financial_volume", "quantity", "trades", "source_ticker", "bdi_code")


def same(a, b):
    a, b = a.sort("date"), b.sort("date").select(a.columns)
    return a.schema == b.schema and a.equals(b)


def mirror_alerts(alerts, formation_keys, source=PARENT, target=COMPANY, text=EVENT_TEXT):
    """The EVT023 alert rows of ``source`` copied to ``target`` on the formation dates where ``target`` has a row (``formation_keys``:
    company_id and formation_date of the formation panel), with the event text and origin of v16."""
    rows = alerts.filter((pl.col("company_id") == source) & (pl.col("evento_ids") == "EVT023"))
    if rows.height != 7:
        raise ValueError(f"esperadas 7 linhas EVT023 de {source}, há {rows.height}")
    dates = formation_keys.filter(pl.col("company_id") == target).select(pl.col("formation_date").cast(pl.String).str.slice(0, 10))
    out = rows.with_columns(pl.lit(target).alias("company_id"), pl.lit(text).alias("evento_societario"),
                            pl.lit("v16_espelho_EVT023_cosan_logistica").alias("origem"))
    return out.join(dates, on="formation_date", how="semi")


def months_before(d, n):
    y, m = divmod(d.year * 12 + d.month - 1 - n, 12)
    return date(y, m + 1, calendar.monthrange(y, m + 1)[1])


def event_breaks(reference, event=date(2015, 4, 1)):
    """(crescimento, nível) of a statement with reference date ``reference`` (a quarter end) for an event on ``event``."""
    level = months_before(reference, 12) < event <= reference
    growth = months_before(reference, 24) + timedelta(days=1) < event <= reference
    return growth, level


def main():
    chain = pl.read_parquet(CHAIN)
    sup, vol = pl.read_parquet(SUPPLEMENTARY), pl.read_parquet(VOLUMES)
    receipt = {"conferencia_alll3": {
        "precos_suplementares": same(stretch(chain, "ALLL3", "ALLL3.B3", sup.columns), sup.filter(pl.col("provider_symbol") == "ALLL3.B3")),
        "volumes": same(volumes(chain, "ALLL3", "ALLL3.B3"), vol.filter(pl.col("provider_symbol") == "ALLL3.B3"))}}
    if not all(receipt["conferencia_alll3"].values()):
        raise SystemExit(f"a extração não reproduz a ALLL3.B3: {receipt['conferencia_alll3']}")
    for frame, name in ((sup, "precos"), (vol, "volumes")):
        if frame.filter(pl.col("provider_symbol") == CANDIDATE["provider_symbol"]).height:
            raise SystemExit(f"{CANDIDATE['provider_symbol']} já está nos {name}")
    new_sup = pl.concat([sup, stretch(chain, "RUMO3", "RUMO3.B3", sup.columns)])
    new_vol = pl.concat([vol, volumes(chain, "RUMO3", "RUMO3.B3")])
    rumo = new_sup.filter(pl.col("provider_symbol") == "RUMO3.B3")
    receipt["rumo3"] = dict(pregoes=rumo.height, primeiro=str(rumo["date"].min()), ultimo=str(rumo["date"].max()),
                            segmentos=rumo.group_by("adjustment_segment").agg(pl.col("date").min().cast(pl.String).alias("inicio"), pl.len().alias("pregoes"))
                            .sort("adjustment_segment").to_dicts(),
                            quebras=rumo.filter(pl.col("break_reason").is_not_null()).select(pl.col("date").cast(pl.String), "break_reason", "ex_marks").to_dicts())
    if (receipt["rumo3"]["primeiro"], receipt["rumo3"]["ultimo"]) != (CANDIDATE["valid_from"], CANDIDATE["valid_to"]):
        raise SystemExit(f"o trecho RUMO3 não coincide com a janela do candidato: {receipt['rumo3']}")
    candidates = pl.read_csv(CANDIDATES, infer_schema_length=0)
    if candidates.filter(pl.col("company_id") == COMPANY).height:
        raise SystemExit("a companhia já tem candidato")
    row = CANDIDATE | {"instrument_id": candidate_instrument_id(COMPANY, CANDIDATE["ticker"], CANDIDATE["isin"])}
    new_candidates = pl.concat([candidates, pl.DataFrame([row]).select(candidates.columns).cast(pl.String)])
    new_sup.write_parquet(OUT / "series_b3_formacao_v16.parquet")
    new_vol.write_parquet(OUT / "volumes_liquidez_v16.parquet")
    new_candidates.write_csv(OUT / "candidatos_v16.csv")
    receipt["candidato"] = row
    receipt["linhas"] = dict(candidatos=[candidates.height, new_candidates.height], precos=[sup.height, new_sup.height], volumes=[vol.height, new_vol.height])
    receipt["insumos"] = {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in (CHAIN, SUPPLEMENTARY, VOLUMES, CANDIDATES)}
    receipt["saidas"] = {p: compute_file_sha256(OUT / p) for p in ("candidatos_v16.csv", "series_b3_formacao_v16.parquet", "volumes_liquidez_v16.parquet")}
    (OUT / "insumos_formacao_v16.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: receipt[k] for k in ("conferencia_alll3", "rumo3", "linhas")}, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
