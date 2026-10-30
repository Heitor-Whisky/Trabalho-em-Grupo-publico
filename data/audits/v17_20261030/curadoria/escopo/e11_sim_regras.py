"""Caso 4: efeito das regras de zero por companhia. Injeta a marca documented_window_not_reported nas rule_rows (blocos confirmados em todas as contas) na data do documento,
com as entradas decididas, e compara células contra a simulação sem elas. Saída: simz_<company>.json e efeito_zero.csv (acumulado)."""
from sim import *
z = pl.read_parquet(OUT / "zerados_blocos_conferidos.parquet").filter(pl.col("c_nao_zero").fill_null(0) == 0)
lines = pl.read_parquet(OUT / "zerados_linhas.parquet")
keys = ["document_id", "statement_type", "start_date", "end_date", "exercise_order"]
lines = lines.join(z.select(keys).unique(), on=keys, how="semi", nulls_equal=True)


def with_rules(rows, ids, dates):
    out = []
    for r in rows:
        if r["canonical_id"] in ids:
            states = json.loads(r["treatment_timeline"]) if r.get("treatment_timeline") else []
            states.append({"available_date": dates[r["document_id"]], "analytic_value": None, "quality_status": "documented_window_not_reported", "applied_rule_ids": ["SIM_ZERO"],
                           "control_restrictions": ["documented_window_not_reported"]})
            r = r | {"treatment_timeline": json.dumps(states, ensure_ascii=False)}
        out.append(r)
    return out


companies = sys.argv[1:]
for c in companies:
    rows, docs = load(c)
    ids = set(lines.filter(pl.col("company_id") == c)["canonical_id"].to_list())
    present = {r["canonical_id"] for r in rows}
    d = {x["document_id"]: x["filing_date"] for x in docs}
    if not ids:
        print(c, "sem regra")
        continue
    affected = sorted({r["reference_date"] for r in rows if r["canonical_id"] in ids})
    lo = affected[0]
    all_refs = sorted({x["reference_date"] for x in docs})
    start = max(0, all_refs.index(lo) - 1) if lo in all_refs else 0
    last = all_refs.index(affected[-1])
    refs = all_refs[start:min(len(all_refs), last + 5)]
    # só as observações que existem
    obs = {o["reference_date"] for o in QuarterlyResearch.observations(docs)}
    refs = [r for r in refs if r in obs]
    a = table(rows, docs, policy_with(), refs)
    b = table(with_rules(rows, ids, d), docs, policy_with(), refs)
    print("=====", c, "regras", len(ids), "na etapa current", len(ids & present), "refs", refs[0], refs[-1], flush=True)
    res = []
    for ref in refs:
        for v in VARS:
            if a[ref][v] != b[ref][v]:
                res.append(dict(company_id=c, reference_date=ref, variable=v, antes=a[ref][v], depois=b[ref][v], razoes=";".join(b[ref][v + "|r"])))
                print("  ", ref, v, a[ref][v], "->", b[ref][v], b[ref][v + "|r"][:2], flush=True)
    (OUT / f"simz_{c}.json").write_text(json.dumps(res, ensure_ascii=False, indent=0), encoding="utf8")
