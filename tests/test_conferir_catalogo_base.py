"""conferir_catalogo.py confere os múltiplos contra a base que o próprio release publica (formation_rows), e não contra uma base fixa: a base viva pode trazer
correções que a v17 não tem (auditoria de 28/11/2026, 22 linhas de valor de mercado)."""
import importlib.util
import math
from pathlib import Path
from types import SimpleNamespace

import polars as pl

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "versionado/audits/instrumento_20261031/conferir_catalogo.py"


def _module():
    spec = importlib.util.spec_from_file_location("conferir_catalogo_teste", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _release(tmp_path, market_value):
    """Um release falso: a base com uma linha por data e os múltiplos lidos dessa mesma base, com o valor de mercado dado."""
    module = _module()
    days = module.FORMATIONS
    base = pl.DataFrame({"company_id": ["A"] * len(days), "formation_date": pl.Series(days).str.to_datetime(), "market_value": [market_value] * len(days),
                         "ln_me": [math.log(market_value)] * len(days), "bm": [500.0 / market_value] * len(days), "net_income_owners_ttm": [50.0] * len(days),
                         "net_debt_identified": [100.0] * len(days), "ebit_ttm": [40.0] * len(days), "dda_dva_ttm": [10.0] * len(days)})
    path = tmp_path / "observacoes_auditadas.parquet"
    base.write_parquet(path)
    read = pl.DataFrame({"company_id": ["A"], "market_value": [market_value], "pvp": [market_value / 500.0], "pl": [market_value / 50.0],
                         "ev_ebitda": [(market_value + 100.0) / 50.0]})
    f = SimpleNamespace(release=SimpleNamespace(path=lambda name: path if name == "formation_rows" else None), multiples=lambda day: SimpleNamespace(data=read))
    return module, f, path


def test_multiples_are_checked_against_the_release_base(tmp_path):
    module, f, _ = _release(tmp_path, 356_803_787.5)  # o valor corrigido da linha de 30/06/2024 da auditoria
    out = module.multiples(f)
    assert set(out) == set(module.FORMATIONS)
    assert all(v[k][1] < module.TOLERANCE for v in out.values() for k in ("pvp", "ln_me", "pl", "ev_ebitda"))


def test_a_base_other_than_the_release_one_fails(tmp_path):
    module, f, path = _release(tmp_path, 356_803_787.5)
    pl.read_parquet(path).with_columns(pl.col("ln_me") + 0.0188).write_parquet(path)  # a base da v17 nessa linha: o valor antigo
    out = module.multiples(f)
    assert max(v["ln_me"][1] for v in out.values()) > module.TOLERANCE


def test_the_v17_release_reads_the_same_file_as_before():
    from marketdata.fundamentals.release import ANCHORS
    assert ANCHORS["v17"]["formation_rows"] == "data/exports/mestrado_didatico_v17_20261030/observacoes_auditadas.parquet"


def test_the_ebitda_identity_accepts_the_gap_between_the_two_dda_and_catches_a_wrong_sum():
    """014869 em 31/03/2026 (rodada 3): a D&A da DRE (592.581) e a da DVA (592.582) diferem em R$ 1 mil porque leem versões diferentes do 1T25; os dois EBITDA seguem cada um a sua D&A."""
    module = _module()
    c = pl.DataFrame({"ebitda_approx_ttm": [2_232_385.0, 100.0], "ebitda_ttm": [2_232_384.0, 100.0], "dda_dva_ttm": [592_582.0, 10.0], "dda_income_ttm": [592_581.0, None]})
    assert module.gap(*module.ebitda_pair(c))[1] < module.TOLERANCE
    wrong = c.with_columns(pl.col("ebitda_ttm") + pl.Series([1.0, 0.0]))  # um EBITDA somado errado em R$ 1 mil
    assert module.gap(*module.ebitda_pair(wrong))[1] > module.TOLERANCE
    assert module.gap(c["ebitda_approx_ttm"], c["ebitda_ttm"])[1] > module.TOLERANCE  # a conferência antiga acusava o arredondamento


def test_the_ebitda_a_company_printed_is_listed_apart_and_a_number_that_is_not_the_printed_one_is_still_caught():
    """018660 em 12/2017 (ensaio de 25/12/2026): sem a D&A da DRE, ebitda_ttm é o EBITDA impresso, que não precisa ser EBIT mais a D&A da DVA."""
    from types import SimpleNamespace

    module = _module()
    c = pl.DataFrame({"company_id": ["A", "B"], "reference_date": ["2017-12-31"] * 2, "ebit_ttm": [3_334_224.0] * 2, "dda_dva_ttm": [1_247_819.0] * 2, "dda_income_ttm": [None, None],
                      "ebitda_ttm": [4_863_856.0, 4_863_857.0], "ebitda_disclosed_ttm": [4_863_856.0] * 2}, schema_overrides={"dda_income_ttm": pl.Float64})
    assert module.from_disclosed(c).to_list() == [True, False]
    out = module.ebitda_everywhere(SimpleNamespace(_panel=c.lazy))
    assert [r["company_id"] for r in out["divulgado_pela_companhia"]] == ["A"] and out["sem_ser_pela_dda"] == 1 and out["divulgado_longe_da_soma"] == 0
    for wrong in (4_863_856_000.0, 4_863.856, -4_863_856.0):  # escala trocada, para mais e para menos, e sinal trocado
        far = c.head(1).with_columns(pl.lit(wrong).alias("ebitda_ttm"), pl.lit(wrong).alias("ebitda_disclosed_ttm"))
        assert module.ebitda_everywhere(SimpleNamespace(_panel=far.lazy))["divulgado_longe_da_soma"] == 1
    pair = module.ebitda_pair(c.with_columns((pl.col("ebit_ttm") + pl.col("dda_dva_ttm")).alias("ebitda_approx_ttm")))
    assert len(pair[0]) == 1 and module.gap(*pair)[1] > module.TOLERANCE
    before = module.ebitda_everywhere(SimpleNamespace(_panel=c.drop("ebitda_disclosed_ttm").lazy))  # release sem a coluna: como sempre
    assert before["sem_ser_pela_dda"] == 2 and "divulgado_pela_companhia" not in before
