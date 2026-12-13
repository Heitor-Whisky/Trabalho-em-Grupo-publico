"""_scope_candidates por lotes de companhias (13/12/2026, prova do C1): o mesmo resultado da leitura inteira da trilha, sem guardar o calculation_json."""
import json

import polars as pl

from marketdata.live import base


def _antigo(trail):
    lin = pl.scan_parquet(trail).filter(pl.col("variable").is_in([v for v, _, _ in base.SCOPE_FEATURES.values()])
                                        & pl.col("calculation_json").str.contains('"accepted_quarters_candidate"')).select(
        "company_id", base._day("reference_date").alias("reference_date"), "variable", "observation_document", "knowledge_date", "calculation_json").collect()
    keep = {}
    for r in lin.iter_rows(named=True):
        comps = (json.loads(r["calculation_json"]).get("accepted_quarters_candidate") or {}).get("components") or []
        if {c.get("consolidated") for c in comps} >= {True, False}:
            keep[(r["company_id"], r["reference_date"], r["variable"])] = r
    return keep


def test_lotes_dao_o_mesmo_que_a_leitura_inteira(tmp_path, monkeypatch):
    monkeypatch.setattr(base, "SCOPE_BATCH", 3)
    rows = []
    for i in range(10):
        for j, var in enumerate(["revenue_ttm", "cfo_ttm", "net_income_total_ttm", "revenue"]):
            for versao in range(2):  # a mesma chave duas vezes: vale a última
                both = (i + j + versao) % 3 != 0
                comps = [{"consolidated": True, "value": 1.5 * i + versao, "reference_date": "2020-03-31"}] + (
                    [{"consolidated": False, "value": 2.0 * j, "reference_date": "2020-06-30", "component_documents": [f"d|{i}"]}] if both else [])
                rows.append({"company_id": f"C{9 - i:02d}", "reference_date": "2020-12-31", "variable": var, "observation_document": f"o|{i}|{versao}",
                             "knowledge_date": "2021-03-01", "calculation_json": json.dumps({"accepted_quarters_candidate": {"components": comps}})})
    rows.append({"company_id": "C00", "reference_date": "2019-12-31", "variable": "cfo_ttm", "observation_document": "x", "knowledge_date": "2020-03-01",
                 "calculation_json": json.dumps({"outra": 1})})
    trail = tmp_path / "analytical_long.parquet"
    pl.DataFrame(rows).write_parquet(trail)
    old, new = _antigo(trail), base._scope_candidates(trail)
    assert old and set(old) == set(new)
    for k, r in old.items():
        comps = json.loads(r.pop("calculation_json"))["accepted_quarters_candidate"]["components"]
        assert new[k] == r | {"components": comps}
