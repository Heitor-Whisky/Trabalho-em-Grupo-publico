"""Doze meses que somam trimestres de duas bases do mesmo exercício (marketdata/services/mixed_basis.py) e o roic_proxy da própria linha."""
import json
from decimal import Decimal
from pathlib import Path

import pytest

from marketdata.live import update, versao
from marketdata.services import gap_diagnostics, mixed_basis, profit_identity
from marketdata.services.analytical_contract import apply_contract
from test_accepted_quarters import fixture, last

ROOT = Path(__file__).resolve().parents[1]
END = "2023-09-30"
RULE = {"version": "t", "limit": 0.05, "mark_from": 0.001, "tolerance_units": 0, "variables": ["ebit_ttm", "revenue_ttm"], "empty": ["ebit_ttm"],
        "followers": {"copy_ttm": "ebit_ttm"}}


def cell(quarters, wrapped=False, **change):
    """Uma célula de doze meses na soma dos trimestres aceitos."""
    total = sum(quarters.values())
    candidate = {"components": [{"reference_date": d, "value": v, "value_decimal": str(v)} for d, v in quarters.items()], **change}
    return {"value": float(total), "value_decimal": str(total), "consolidated": True, "reasons": [], "formula": profit_identity.ROUTE_NAMES["S"],
            "calculation_json": json.dumps({"accepted_quarters_candidate": candidate})}


def ytd(value, window=("2023-01-01", END), wrapped=False, **change):
    calculation = {"method": "same_document_exact_window", "window": list(window)}
    return {"value": value, "value_decimal": str(value), "consolidated": True, "reasons": [], "calculation_json": json.dumps({"inputs": [calculation]} if wrapped else calculation), **change}


QUARTERS = {"2022-12-31": 400, "2023-03-31": 100, "2023-06-30": 200, "2023-09-30": 300}


def apply(row, own, rule=RULE, name="ebit", **others):
    group = {name + "_ttm": row, name + "_ytd_same_doc": own, **others}
    return mixed_basis.apply("C", END, group, rule, "v"), row


@pytest.mark.parametrize("published,value,warned", [(600, 1000, False), (601, 1000, False), (602, 1000, True), (650, 1000, True), (651, None, False), (540, None, False)])
def test_a_diferenca_se_mede_contra_os_doze_meses(published, value, warned):
    changes, row = apply(cell(QUARTERS), ytd(published, wrapped=True))
    assert row["value"] == value and (mixed_basis.WARNING in (row.get("calculation_warnings") or [])) == warned
    assert [c["previous_value"] for c in changes] == ([1000] if value is None else [])
    if value is None:
        assert row["reasons"] == [mixed_basis.CAUSE] and row["value_decimal"] is None
        assert json.loads(row["calculation_json"])[mixed_basis.KEY]["withdrawn_value_decimal"] == "1000"


def test_a_receita_so_leva_o_aviso_e_a_copia_segue_a_principal():
    _, row = apply(cell(QUARTERS), ytd(900), name="revenue")
    assert row["value"] == 1000 and mixed_basis.WARNING in row["calculation_warnings"]
    copy, other_route = cell(QUARTERS), {**cell(QUARTERS), "formula": "outra", "calculation_json": "{}"}
    changes, _ = apply(cell(QUARTERS), ytd(900), copy_ttm=copy)
    assert copy["value"] is None and [c["variable"] for c in changes] == ["ebit_ttm", "copy_ttm"]
    apply(cell(QUARTERS), ytd(900), copy_ttm=other_route)
    assert other_route["value"] == 1000


def test_vale_o_exercicio_do_documento_e_o_trimestre_relido():
    # exercício que começa em julho: só o terceiro trimestre é dele, e um trimestre só não tem o que misturar
    assert apply(cell(QUARTERS), ytd(900, window=("2023-07-01", END)))[1]["value"] == 1000
    # exercício que começa em outubro: os quatro são dele
    assert apply(cell(QUARTERS), ytd(1000, window=("2022-10-01", END)))[1]["value"] == 1000
    assert apply(cell(QUARTERS), ytd(600, window=("2022-10-01", END)))[1]["value"] is None
    # o trimestre relido na versão em vigor conta pelo número que a soma usou
    row = cell(QUARTERS, reread_in_version_in_force=[{"reference_date": "2023-03-31", "value_decimal": "400"}])
    assert apply(row, ytd(900))[1].get("calculation_warnings") is None and row["value"] == 1000


@pytest.mark.parametrize("own", [None, ytd(900, reasons=["x"]), ytd(900, consolidated=False), {**ytd(900), "calculation_json": "{}"}, ytd(900, window=("2023-01-01", "2023-06-30"))])
def test_sem_o_acumulado_do_proprio_documento_nada_muda(own):
    changes, row = apply(cell(QUARTERS), own)
    assert not changes and row["value"] == 1000 and "calculation_warnings" not in row


def test_a_celula_que_o_documento_prova_fica_com_a_prova():
    proof = {"company_id": "C", "consolidated": True, "reference_date": END, "variable": "ebit_ttm", "proof": "ITR 1"}
    changes, row = apply(cell(QUARTERS), ytd(900), {**RULE, "exceptions": [proof]})
    assert not changes and row["value"] == 1000 and mixed_basis.PROVEN in row["calculation_warnings"]
    assert json.loads(row["calculation_json"])[mixed_basis.KEY]["proof"] == "ITR 1"


@pytest.mark.parametrize("mode", ["accepted_observation_quarters", "accepted_series_complete"])
def test_no_contrato_a_razao_segue_a_celula_vazia_e_a_segunda_passagem_da_o_mesmo(mode):
    import polars as pl

    rows, contract = fixture()
    own = {**rows[-1], "variable": "flow_ytd_same_doc", "value": 90, "value_decimal": "90", "reasons": [],
           "calculation_json": json.dumps({"method": "same_document_exact_window", "window": ["2023-01-01", END]})}
    contract["accepted_quarters"] |= {"mode": mode, "mixed_basis_guard": {**RULE, "variables": ["flow_ttm"], "empty": ["flow_ttm"], "followers": {}}}
    out, changes = apply_contract(pl.DataFrame([*rows, own]), contract)
    assert last(out)["value"] is None and last(out)["reasons"] == [mixed_basis.CAUSE] and last(out, "margin")["value"] is None
    again, _ = apply_contract(out, contract)
    assert last(again)["value"] is None and mixed_basis.CAUSE in last(again)["reasons"] and last(again, "margin")["value"] is None
    contract["accepted_quarters"].pop("mixed_basis_guard")
    assert last(apply_contract(pl.DataFrame([*rows, own]), contract)[0])["value"] == 60


def test_a_regra_registrada_vale_e_a_mal_escrita_e_recusada():
    rule = update._mixed_basis_settings(ROOT)
    assert rule["limit"] == 0.05 and rule["empty"] == ["ebit_ttm", "net_income_total_ttm", "cfo_ttm"] and "revenue_ttm" in rule["variables"]
    assert update.MIXED_BASIS in update.CONTRACT_RULES and {update.MIXED_BASIS.as_posix(), update.ROW_RATIOS.as_posix()} <= set(versao.RULE_FILES)
    assert gap_diagnostics.REASON_CAUSE[mixed_basis.CAUSE] in gap_diagnostics.CAUSES
    release = json.loads((ROOT / "versionado/live/regras_release/bases_misturadas_20261229.json").read_text("utf8"))
    assert {rule["version"], mixed_basis.CAUSE, mixed_basis.WARNING} == set(release["marcas"])
    for bad in ({"version": ""}, {"limit": 2}, {"mark_from": 0.5}, {"empty": ["x_ttm"]}, {"followers": {"a": "x"}}, {"variables": ["x"]}, {"exceptions": [{"company_id": "C"}]}):
        with pytest.raises(ValueError):
            mixed_basis.validate({**rule, **bad})


def test_a_medicao_e_a_regra_dao_o_mesmo_resultado():
    import csv

    with open(ROOT / "versionado/audits/regras_versao_seguinte_20261229/bases_misturadas.csv", encoding="utf8", newline="") as f:
        rows = list(csv.DictReader(f))
    rule = update._mixed_basis_settings(ROOT)
    for r in rows:
        above = abs(Decimal(r["diferenca_mil"])) > Decimal("0.05") * abs(Decimal(r["doze_meses_mil"]))
        assert (r["resultado"] == "vazio") == (above and r["variavel"] in rule["empty"]), r
    assert (len(rows), sum(r["resultado"] == "vazio" for r in rows)) == (159, 39)


def test_o_roic_proxy_deixa_de_ser_copiado_da_etapa_antiga(tmp_path):
    from types import SimpleNamespace

    run = SimpleNamespace(root=tmp_path, configs=tmp_path / "configs")
    run.configs.mkdir()
    assert update._row_ratios(run) is None
    (tmp_path / update.ROW_RATIOS).parent.mkdir(parents=True)
    (tmp_path / update.ROW_RATIOS).write_text((ROOT / update.ROW_RATIOS).read_text("utf8"), encoding="utf8")
    for view in update.VARIANTS.values():
        (run.configs / f"current_config_v17{view}.json").write_text(json.dumps({"preserve_variables": ["roic", "roic_proxy"], "x": 1}), encoding="utf8")
    for removed in (["roic_proxy"], []):  # a safra copia as configurações da rodada anterior, já sem ele
        receipt = update._row_ratios(run)
        assert all(c == {"preservadas": ["roic"], "retiradas": removed} for c in receipt["configuracoes"].values())
    assert json.loads((run.configs / "current_config_v17.json").read_text("utf8")) == {"preserve_variables": ["roic"], "x": 1}
