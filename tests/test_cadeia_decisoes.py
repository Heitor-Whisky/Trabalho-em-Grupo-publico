"""B3 da fase F (cartão de 19/12/2026, "Dois passos, cada um com controle"): as decisões da base entram depois da trava, num passo com controle próprio."""
import pytest
import polars as pl

from marketdata.cadeia_base import decisoes

CFG = {"inputs": {"fca_archives": ["fca_2020.zip"]}, "output": "x",
       "features": [{"name": "debt_assets_pct", "source": "financial_debt_identified", "denominator": "assets", "definition": "d"}],
       "sensitivity_scenarios": [["s", {"features": [{"name": "debt_assets_pct", "source": "financial_debt_identified", "denominator": "assets"}]}]]}


class C:
    def __init__(self, raw):
        self.raw = raw


def test_as_decisoes_ligadas_e_a_configuracao_que_elas_mudam():
    assert decisoes.ligadas(C({})) == [] and decisoes.ligadas(C({"decisoes_da_base": {"fca_situation": True, "debt_without_leases": False}})) == ["fca_situation"]
    with pytest.raises(SystemExit, match="não sabe ligar"):
        decisoes.ligadas(C({"decisoes_da_base": {"outra": True}}))
    new = decisoes.apply(CFG, ["debt_without_leases", "fca_situation"])
    assert new["features"][0]["source"] == "gross_debt_without_leases" and new["sensitivity_scenarios"][0][1]["features"][0]["source"] == "gross_debt_without_leases"
    assert new["quality_flags"] == {"fca_situation": True} and decisoes.changed_keys(CFG, new) == ["features", "quality_flags", "sensitivity_scenarios"]
    with pytest.raises(SystemExit, match="fca_archives"):
        decisoes.apply({"inputs": {}}, ["fca_situation"])


def _base(rows, debt, extra=None, winsor=None):
    data = {"company_id": [r[0] for r in rows], "formation_date": [r[1] for r in rows], "debt_assets_pct": debt, "roa_pct": [1.0] * len(rows),
            "roa_pct_winsor": winsor or [1.0] * len(rows)}
    return pl.DataFrame(data | (extra or {}))


def test_a_conferencia_aceita_so_o_que_as_decisoes_explicam():
    rows = [("A", "2020-03-31"), ("B", "2020-03-31")]
    a = _base(rows, [10.0, 20.0])
    b = _base(rows, [8.0, 20.0], {"situacao_emissor_fca_na_data": ["x", "y"]})
    out = decisoes.compare(a, b, ["debt_without_leases", "fca_situation"])
    assert out["tudo_ok"] and out["colunas_mudadas"] == {"debt_assets_pct": 1} and out["colunas_novas"] == ["situacao_emissor_fca_na_data"]
    # outra coluna que muda reprova; a coluna nova sem a decisão ligada também
    bad = decisoes.compare(a, _base(rows, [8.0, 20.0]).with_columns(pl.lit(2.0).alias("roa_pct")), ["debt_without_leases"])
    assert not bad["tudo_ok"] and bad["colunas_mudadas_fora_das_decisoes"] == ["roa_pct"]
    assert not decisoes.compare(a, b, ["debt_without_leases"])["tudo_ok"]


def test_linha_que_sai_da_amostra_so_com_a_divida_que_ficou_vazia():
    rows = [("A", "2020-03-31"), ("B", "2020-03-31")]
    a = _base(rows, [10.0, 20.0])
    b = _base(rows[:1], [8.0], winsor=[1.5])  # B saiu; a winsorização da população nova muda
    audited_a = _base(rows, [10.0, 20.0])
    audited_b = _base(rows, [8.0, None])
    out = decisoes.compare(a, b, ["debt_without_leases"], audited_a, audited_b)
    assert out["tudo_ok"] and out["linhas"]["sairam"] == 1 and "roa_pct_winsor" in out["colunas_mudadas"]
    out = decisoes.compare(a, b, ["debt_without_leases"], audited_a, _base(rows, [8.0, 20.0]))
    assert not out["tudo_ok"] and out["linhas"]["sem_prova"] == [["B", "2020-03-31"]]
    assert not decisoes.compare(a, b, ["fca_situation"], audited_a, audited_b)["tudo_ok"]  # a situação do FCA só marca: nenhuma linha sai
