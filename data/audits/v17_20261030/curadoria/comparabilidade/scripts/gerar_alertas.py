"""Alertas de comparabilidade novos da v17 (4Bio e quebras de apresentação do FCO), no formato de alertas_comparabilidade_v16.csv. Não muda dado.

Nível: quatro documentos a partir do evento (dicionário de quebra_comparabilidade_nivel; event_breaks de preparar_insumos_formacao_v16.py).
Crescimento da 4Bio: cinco documentos, porque revenue_growth_pct é YTD contra o comparativo do mesmo documento, e o comparativo só fica todo depois do evento a partir de 1T17
(mesmo desenho de EVT037 e E13b-MATD-2021). Confere as duas falhas de join_window_alerts: chave repetida e alerta sem linha no painel."""
import calendar
import sys
from datetime import date
from pathlib import Path

import pandas as pd
import polars as pl

ROOT = Path(__file__).resolve().parents[6]
HERE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from marketdata.services import estimation_preparation as ep

V16 = ROOT / "data/audits/didatico_v16_20261028/alertas_comparabilidade_v16.csv"
old = pl.read_csv(V16, infer_schema_length=0)
panel = pl.read_parquet(ROOT / "data/audits/formacao_v16_2_20261030/resultado/painel_formacao.parquet").select("company_id", pl.col("formation_date").cast(pl.Date), pl.col("reference_date").cast(pl.String).str.slice(0, 10).str.to_date().alias("ref"), "ticker", "last_component_available_from")
COLS = old.columns


def months_before(d, n):
    y, m = divmod(d.year * 12 + d.month - 1 - n, 12)
    return date(y, m + 1, calendar.monthrange(y, m + 1)[1])


def add_months(d, n):
    return months_before(d, -n)


def rows(cid, event, text, eid, known, n_level=4, n_growth=0, origem="curadoria_v17_fco"):
    """Linhas do painel cuja demonstração cai nos documentos a partir de ``event`` (trimestre de referência). ``first_ref``: primeiro documento no período do evento."""
    first = event if event.month % 3 == 0 and event.day == calendar.monthrange(event.year, event.month)[1] else months_before(date(event.year, ((event.month - 1) // 3 + 1) * 3, 1), 0)
    last = add_months(first, 3 * (max(n_level, n_growth) - 1))
    p = panel.filter((pl.col("company_id") == cid) & (pl.col("ref") >= first) & (pl.col("ref") <= last)).sort("formation_date")
    out = []
    for r in p.iter_rows(named=True):
        lvl = r["ref"] <= add_months(first, 3 * (n_level - 1))
        gro = n_growth > 0 and r["ref"] <= add_months(first, 3 * (n_growth - 1))
        out.append(dict(company_id=cid, formation_date=str(r["formation_date"]), quebra_comparabilidade_crescimento="true" if gro else "false", quebra_comparabilidade_nivel="true" if lvl else "false",
                        evento_conhecido_na_formacao="true" if known <= r["formation_date"] else "false", data_evento_economico=str(event), evento_societario=text, evento_ids=eid, datas_eventos_economicos=str(event),
                        data_conhecimento_evento=str(known), nota_crescimento="", origem=origem))
    return out


AV = pl.read_parquet(ROOT / "data/exports/mestrado_didatico_v16_2_20261030/base_principal.parquet", columns=["company_id", "formation_date", "reference_date", "cfo_assets_pct_available_from"]).with_columns(
    pl.col("formation_date").cast(pl.Date), pl.col("reference_date").cast(pl.String).str.slice(0, 10).str.to_date().alias("ref"))


def first_doc(cid, ref):
    """Data em que o primeiro documento na base nova ficou disponível: a do componente do FCO na base; sem linha na base no documento, a primeira formação depois dele."""
    r = AV.filter((pl.col("company_id") == cid) & (pl.col("ref") == ref) & pl.col("cfo_assets_pct_available_from").is_not_null()).sort("formation_date")
    if r.height and r["cfo_assets_pct_available_from"][0] is not None:
        return date.fromisoformat(str(r["cfo_assets_pct_available_from"][0])[:10])
    return panel.filter((pl.col("company_id") == cid) & (pl.col("ref") >= ref)).sort("formation_date")["formation_date"][0]


novos = rows("BR_CVM_005258", date(2015, 10, 1), "Raia Drogasil: aquisição de 55% da 4Bio (01/10/2015)", "V17-RADL-2015", date(2015, 10, 1), n_level=4, n_growth=5, origem="curadoria_v17")
EV = [("BR_CVM_022470", date(2024, 12, 31), "Magazine Luiza: FCO reapresentado, fornecedores passam ao operacional (DFP 2024)", "V17-FCO-MGLU-2024"),
      ("BR_CVM_006505", date(2024, 12, 31), "Casas Bahia: FCO reapresentado, fornecedores passam ao operacional (DFP 2024)", "V17-FCO-BHIA-2024"),
      ("BR_CVM_025330", date(2022, 3, 31), "Allied: FCO reapresentado, fornecedores passam ao operacional (ITR 1T22)", "V17-FCO-ALLD-2022"),
      ("BR_CVM_024716", date(2024, 12, 31), "Vamos: compra de ativo operacional entra no FCO (DFP 2024)", "V17-FCO-VAMO-2024"),
      ("BR_CVM_024716", date(2025, 12, 31), "Vamos: compra de ativo operacional sai do FCO (DFP 2025)", "V17-FCO-VAMO-2025"),
      ("BR_CVM_020605", date(2017, 12, 31), "JHSF: contas a receber passam do FCO ao investimento (DFP 2017)", "V17-FCO-JHSF-2017"),
      ("BR_CVM_014346", date(2018, 12, 31), "Whirlpool: FCO reapresentado na linha de clientes contra financiamento (DFP 2018)", "V17-FCO-WHRL-2018")]
for cid, ev, text, eid in EV:
    novos += rows(cid, ev, text, eid, first_doc(cid, ev))
new = pl.DataFrame(novos, schema={c: pl.String for c in COLS}).select(COLS)
# VAMO3: as duas janelas não se sobrepõem, mas a checagem abaixo recusa chave repetida
pk = ["company_id", "formation_date"]
clash = new.join(old, on=pk, how="semi")
print("novos", new.height, "por evento", new.group_by("evento_ids").len().sort("evento_ids").to_dicts())
print("chaves já no arquivo da v16:", clash.height, "| repetidas entre os novos:", new.select(pl.struct(pk).is_duplicated().sum()).item())
keys = panel.select("company_id", pl.col("formation_date").cast(pl.String))
print("novos sem linha no painel:", new.join(keys, on=pk, how="anti").height, "| v16 sem linha no painel:", old.join(keys, on=pk, how="anti").height)
final = pl.concat([old.join(new, on=pk, how="anti"), new]).sort(pk)
print("arquivo combinado", final.height, "chaves únicas", final.select(pk).unique().height)
# a própria função da preparação sobre o painel inteiro: levanta erro nos dois casos
p = panel.with_columns(pl.col("formation_date").cast(pl.String)).select("company_id", "formation_date").to_pandas()
out, cols = ep.join_window_alerts(p, final.to_pandas(), {"flag_columns": [c for c in ep.COMPARABILITY_COLUMNS], "neutral_values": []}, flag_name="quebra_comparabilidade")
print("join_window_alerts ok; flagged", int(out.quebra_comparabilidade.sum()))
new.write_csv(HERE / "alertas_novos.csv")
base = pl.read_parquet(ROOT / "data/exports/mestrado_didatico_v16_2_20261030/base_principal.parquet", columns=["company_id", "formation_date", "complete_ampliado", "complete_mercado"]).with_columns(pl.col("formation_date").cast(pl.String).str.slice(0, 10))
j = new.join(base, on=pk, how="left")
print("na base", j.filter(pl.col("complete_ampliado").is_not_null()).height, "ampliado", j["complete_ampliado"].sum(), "mercado", j["complete_mercado"].sum(), "por ev", j.filter(pl.col("complete_ampliado").is_not_null()).group_by("evento_ids").len().sort("evento_ids").to_dicts())
print(new.filter(pl.col("evento_ids").is_in(["V17-RADL-2015", "V17-FCO-VAMO-2025"])).select("formation_date", "quebra_comparabilidade_crescimento", "quebra_comparabilidade_nivel", "data_conhecimento_evento", "evento_ids"))
print(new.select("evento_ids", "data_conhecimento_evento", "evento_conhecido_na_formacao").unique().sort("evento_ids").to_dicts())
for cid, names in {"BR_CVM_005258": ["2012-03-31", "2012-06-30", "2012-09-30", "2012-12-31", "2013-03-31"], "BR_CVM_025690": ["2022-03-31", "2022-06-30", "2022-09-30", "2022-12-31", "2023-03-31"]}.items():
    a = old.filter((pl.col("company_id") == cid) & pl.col("formation_date").is_in(names)).height
    print(cid, "alertas v16 nas formações pedidas", a, "de", len(names), "no painel", panel.filter((pl.col("company_id") == cid) & pl.col("formation_date").cast(pl.String).is_in(names)).height)
