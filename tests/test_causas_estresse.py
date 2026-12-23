"""The causes read on the v17 enter the registry only when the new base still has the same case with the same value."""
import importlib.util
import json

import polars as pl

from marketdata.utils.paths import localizar
from marketdata.validation.stress_controls import load_causes

SCRIPT = localizar("versionado/audits/causas_estresse_20261223/registrar_causas.py")
spec = importlib.util.spec_from_file_location("registrar_causas", SCRIPT)
rc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rc)


def _cases(rows):
    return pl.DataFrame(rows, schema={"controle": pl.String, "company_id": pl.String, "data": pl.String, "valor": pl.String, "causa": pl.String}, orient="row")


def test_a_cause_enters_only_with_the_same_case_and_value():
    proposed = pl.DataFrame([("queda_extrema", c, "2020-03-31", v, "1", "queda", "COTAHIST") for c, v in (("A", "-60.0"), ("B", "-60.0"), ("C", "-60.0"))]
                            + [("versao_tardia", "D", "2020-03-31", "2020-02-10", "0", "reapresentada", "RAD")],
                            schema=["controle", "company_id", "data", "valor", "tolerancia", "causa", "documento"], orient="row")
    cases = _cases([("queda_extrema", "A", "2020-03-31", "-60.4", None), ("queda_extrema", "B", "2020-03-31", "-64.1", None),
                    ("versao_tardia", "D", "2020-03-31", "2020-02-10", None), ("queda_extrema", "E", "2020-03-31", "-70.0", None)])
    good, bad, still_open = rc.separar(proposed, cases)
    assert good["company_id"].to_list() == ["A", "D"]
    assert dict(bad.select("company_id", "motivo").iter_rows()) == {"B": "o valor mudou", "C": "o caso não existe mais"}
    assert sorted(still_open["company_id"]) == ["B", "E"]


def test_the_proposed_causes_are_a_valid_registry(tmp_path):
    proposed = pl.read_csv(rc.PROPOSTAS, infer_schema=False)
    path = tmp_path / "r.json"
    path.write_text(json.dumps({"version": "t", "causas": proposed.select("controle", "company_id", "data", "causa", "documento").to_dicts()}), encoding="utf8")
    assert len(load_causes(path)) == proposed.height == 373
