"""v16, phase 4: Rumo Logística (BR_CVM_023450) in the universe and in the formation inputs (versionado/research/round19/montar_universo_v16.py,
versionado/audits/formacao_v16_20261028/preparar_insumos_formacao_v16.py). Synthetic tests of the rules; the checks on the project's data
skip when a local-only file is absent (a fresh clone)."""
import importlib.util
import os
from datetime import date
from pathlib import Path

import polars as pl
import pytest

from marketdata.services.instrument_candidates import candidate_instrument_id

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "versionado/audits/formacao_v16_20261028/preparar_insumos_formacao_v16.py"


@pytest.fixture(scope="module")
def inputs():
    previous = Path.cwd()
    os.chdir(ROOT)
    try:
        spec = importlib.util.spec_from_file_location("insumos_formacao_v16_teste", SCRIPT)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
    finally:
        os.chdir(previous)
    return m


def chain():
    rows = [("RAIL3.B3", date(2015, 3, 31), "ALLL3", 1, 10.0, 5), ("RAIL3.B3", date(2015, 4, 1), "RUMO3", 2, 1.4, 7),
            ("RAIL3.B3", date(2015, 4, 2), "RUMO3", 2, 1.7, 9), ("RAIL3.B3", date(2017, 3, 13), "RAIL3", 4, 8.7, 3), ("OTHER.B3", date(2015, 4, 2), "RUMO3", 1, 2.0, 1)]
    return pl.DataFrame(rows, schema={"provider_symbol": pl.String, "date": pl.Date, "source_ticker": pl.String, "adjustment_segment": pl.Int64,
                                      "adjusted_close": pl.Float64, "volume": pl.Int64}, orient="row").with_columns(
        pl.col("adjusted_close").alias("close"), (pl.col("volume") * 2.0).alias("financial_volume"), pl.lit(1, pl.Int64).alias("trades"))


def test_stretch_takes_one_ticker_of_the_chained_series_under_its_own_symbol(inputs):
    out = inputs.stretch(chain(), "RUMO3", "RUMO3.B3", ["provider_symbol", "date", "adjusted_close", "adjustment_segment"])
    assert out["provider_symbol"].unique().to_list() == ["RUMO3.B3"] and out["date"].to_list() == [date(2015, 4, 1), date(2015, 4, 2)]
    assert out["adjusted_close"].to_list() == [1.4, 1.7]  # the chained series' own adjustment, not recomputed
    vol = inputs.volumes(chain(), "RUMO3", "RUMO3.B3")
    assert vol.columns == ["provider_symbol", "date", "financial_volume", "quantity", "trades", "source_ticker", "bdi_code"]
    assert vol["quantity"].to_list() == [7, 9] and set(vol["bdi_code"]) == {"02"}
    with pytest.raises(ValueError, match="sem linhas"):
        inputs.stretch(chain(), "XXXX3", "XXXX3.B3", ["date"])


COSAN = ["2015-09-30", "2015-12-31", "2016-03-31", "2016-06-30", "2016-09-30", "2016-12-31", "2017-03-31"]


def alerts():
    rows = [dict(company_id="BR_CVM_023485", formation_date=d, quebra_comparabilidade_crescimento=True, quebra_comparabilidade_nivel=d <= "2016-06-30",
                 evento_conhecido_na_formacao=True, data_evento_economico="2015-04-01", evento_societario="Cosan", evento_ids="EVT023",
                 datas_eventos_economicos="", data_conhecimento_evento="2015-03-27", nota_crescimento="", origem="E13_verificador") for d in COSAN]
    rows.append(dict(rows[0], company_id="BR_CVM_099999", evento_ids="EVT099"))
    return pl.DataFrame(rows)


def test_alerts_are_mirrored_only_on_the_target_rows_with_the_same_values(inputs):
    keys = pl.DataFrame({"company_id": ["BR_CVM_023450"] * 4 + ["BR_CVM_023485"],
                         "formation_date": [date(2015, 9, 30), date(2016, 6, 30), date(2016, 9, 30), date(2016, 12, 31), date(2015, 12, 31)]})
    out = inputs.mirror_alerts(alerts(), keys)
    assert out["company_id"].unique().to_list() == ["BR_CVM_023450"]
    assert out["formation_date"].to_list() == ["2015-09-30", "2016-06-30", "2016-09-30", "2016-12-31"]  # only where the target has a row
    assert out["quebra_comparabilidade_nivel"].to_list() == [True, True, False, False] and out["quebra_comparabilidade_crescimento"].all()
    assert set(out["origem"]) == {"v16_espelho_EVT023_cosan_logistica"} and set(out["data_evento_economico"]) == {"2015-04-01"}
    with pytest.raises(ValueError, match="esperadas 7"):
        inputs.mirror_alerts(alerts().head(3), keys)


def test_the_real_precedent_has_seven_cosan_rows(inputs):
    if not inputs.ALERTS.exists():
        pytest.skip("alertas da v12.1 ausentes")
    real = pl.read_csv(inputs.ALERTS, try_parse_dates=False, infer_schema_length=0)
    every = [f"{y}-{m}" for y in range(2014, 2022) for m in ("03-31", "06-30", "09-30", "12-31")]
    out = inputs.mirror_alerts(real, pl.DataFrame({"company_id": "BR_CVM_023450", "formation_date": every}))
    assert out["formation_date"].to_list() == COSAN


@pytest.mark.parametrize("reference, expected", [("2015-03-31", (False, False)), ("2015-06-30", (True, True)), ("2016-03-31", (True, True)),
                                                 ("2016-06-30", (True, False)), ("2016-12-31", (True, False)), ("2017-03-31", (False, False))])
def test_event_breaks_rule(inputs, reference, expected):
    assert inputs.event_breaks(date.fromisoformat(reference)) == expected


def test_the_rule_reproduces_every_cosan_formation_presence_and_absence(inputs):
    """The written rule gives the 7 curated Cosan Logística rows and no alert on its other formations (v15.5 formation panel)."""
    panel = ROOT / "versionado/audits/formacao_v15_5_20261028/resultado/painel_formacao.parquet"
    if not (panel.exists() and inputs.ALERTS.exists()):
        pytest.skip("formação v15.5 só na máquina do projeto")
    rows = pl.read_parquet(panel, columns=["company_id", "formation_date", "reference_date"]).filter(pl.col("company_id") == "BR_CVM_023485")
    curated = pl.read_csv(inputs.ALERTS, try_parse_dates=False, infer_schema_length=0).filter(
        (pl.col("company_id") == "BR_CVM_023485") & (pl.col("evento_ids") == "EVT023"))
    expected = {r["formation_date"]: (r["quebra_comparabilidade_crescimento"] == "true", r["quebra_comparabilidade_nivel"] == "true")
                for r in curated.iter_rows(named=True)}
    for r in rows.iter_rows(named=True):
        rule = inputs.event_breaks(date.fromisoformat(r["reference_date"]))
        assert rule == expected.get(str(r["formation_date"]), (False, False)), r


def test_formation_inputs_reproduce_the_alll3_precedent_and_add_only_rumo3(inputs):
    out = inputs.OUT
    if not all(p.exists() for p in (inputs.CHAIN, inputs.SUPPLEMENTARY, inputs.VOLUMES, out / "series_b3_formacao_v16.parquet")):
        pytest.skip("séries da B3 só na máquina do projeto")
    chain_ = pl.read_parquet(inputs.CHAIN)
    sup = pl.read_parquet(inputs.SUPPLEMENTARY)
    assert inputs.same(inputs.stretch(chain_, "ALLL3", "ALLL3.B3", sup.columns), sup.filter(pl.col("provider_symbol") == "ALLL3.B3"))
    new = pl.read_parquet(out / "series_b3_formacao_v16.parquet")
    assert new.head(sup.height).equals(sup) and set(new.tail(new.height - sup.height)["provider_symbol"]) == {"RUMO3.B3"}
    candidates = pl.read_csv(out / "candidatos_v16.csv", infer_schema_length=0)
    rumo = candidates.filter(pl.col("company_id") == "BR_CVM_023450").row(0, named=True)
    assert rumo["instrument_id"] == candidate_instrument_id("BR_CVM_023450", "RUMO3", "BRRUMOACNOR3")
    assert (rumo["valid_from"], rumo["valid_to"], rumo["provider_symbol"]) == ("2015-04-01", "2017-03-10", "RUMO3.B3")


def test_universe_v16_adds_only_rumo_logistica():
    folder = ROOT / "versionado/research"
    new, old = folder / "round19/selecao_v16.parquet", folder / "round17/selecao_v12.parquet"
    if not new.exists():
        pytest.skip("seleção v16 ausente")
    a, b = pl.read_parquet(new), pl.read_parquet(old)
    assert a.height == b.height + 1 and a.filter(pl.col("company_id") != "BR_CVM_023450").equals(b.sort("company_id"))
    u = pl.read_parquet(folder / "round19/universo_v16.parquet")
    assert u.filter(pl.col("new_v16"))["company_id"].to_list() == ["BR_CVM_023450"]
    ref = pl.read_parquet(folder / "round19/companies_reference_v16.parquet").filter(pl.col("internal_company_id") == "BR_CVM_023450")
    assert ref.height == 1 and ref["source_sheet"][0] == "supplement_v16" and ref["tickers_observados"][0] == "RUMO3"
