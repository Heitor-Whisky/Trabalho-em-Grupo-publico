from sim import *
REV = next(m for m in json.load(open(json.load(open(A16 / "basic_config_v16.json", encoding="utf8"))["dictionary"], encoding="utf8"))["accounts"] if m["variable"] in ("revenue", "net_revenue"))
def growth_inputs(rows, docs, sp, ref):
    o = observation(docs, ref)
    e = engine(rows, docs, o, sp)
    prior = quarter_end(ref, -4)
    ys, ps = ref[:4] + "-01-01", prior[:4] + "-01-01"
    cur, pri = e.same_document(REV, ys, ref), e.same_document(REV, ps, prior)
    return (None if cur.value is None else float(cur.value), None if pri.value is None else float(pri.value), sorted(pri.reasons)[:2], [x for x in e.scope_operand_log if x["status"] != "substituted"])
