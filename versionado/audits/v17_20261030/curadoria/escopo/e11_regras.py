"""Regras de zero confirmadas: leitura e injeção em memória."""
from comum import *
_z = pl.read_parquet(OUT / "zerados_blocos_conferidos.parquet").filter(pl.col("c_nao_zero").fill_null(0) == 0)
_keys = ["document_id", "statement_type", "start_date", "end_date", "exercise_order"]
LINES = pl.read_parquet(OUT / "zerados_linhas.parquet").join(_z.select(_keys).unique(), on=_keys, how="semi", nulls_equal=True)


def ids(c):
    return set(LINES.filter(pl.col("company_id") == c)["canonical_id"].to_list())


def with_rules(rows, chosen, dates):
    out = []
    for r in rows:
        if r["canonical_id"] in chosen:
            states = json.loads(r["treatment_timeline"]) if r.get("treatment_timeline") else []
            states.append({"available_date": dates[r["document_id"]], "analytic_value": None, "quality_status": "documented_window_not_reported", "applied_rule_ids": ["SIM_ZERO"],
                           "control_restrictions": ["documented_window_not_reported"]})
            r = r | {"treatment_timeline": json.dumps(states, ensure_ascii=False)}
        out.append(r)
    return out
