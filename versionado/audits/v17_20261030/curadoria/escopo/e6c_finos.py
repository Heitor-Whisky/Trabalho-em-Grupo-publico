"""Casos 1-3 e 6: variantes finas (Locamerica 1T18, Méliuz, Raia, Mater Dei), com o comparativo do mesmo documento usado no crescimento."""
from sim import *
from marketdata.analytics.knowledge_quarters import quarter_start

FLOWS = ("DRE", "DFC_MI", "DFC_MD", "DVA", "DRA")
REV = next(m for m in json.load(open(json.load(open(A16 / "basic_config_v16.json", encoding="utf8"))["dictionary"], encoding="utf8"))["accounts"] if m["variable"] in ("revenue", "net_revenue"))


def growth_inputs(rows, docs, sp, ref):
    o = observation(docs, ref)
    e = engine(rows, docs, o, sp)
    prior = quarter_end(ref, -4)
    ys, ps = ref[:4] + "-01-01", prior[:4] + "-01-01"
    cur, pri = e.same_document(REV, ys, ref), e.same_document(REV, ps, prior)
    return (None if cur.value is None else float(cur.value), None if pri.value is None else float(pri.value), sorted(pri.reasons)[:2], [x for x in e.scope_operand_log if x["status"] != "substituted"])


def run(name, c, rows, docs, ents, refs, drop=()):
    print("=====", name, [(e["document_key"].split("|", 1)[1], [(w["exercise_order"][:3], w["start_date"], w["end_date"], w["statements"]) for w in e["restricted_windows"]]) for e in ents])
    a, b = compare(rows, docs, ents, refs, drop)
    sp = policy_with(ents, drop)
    for ref in refs:
        print("   cresc", ref, "antes", growth_inputs(rows, docs, policy_with(), ref)[:3], "depois", growth_inputs(rows, docs, sp, ref))
        for v in VARS:
            if a[ref][v] is not None and a[ref][v] != b[ref][v]:
                print("   ALTERA", ref, v, a[ref][v], "->", b[ref][v], b[ref][v + "|r"])
    return a, b


which = sys.argv[1:]
if "loc" in which:
    c = "BR_CVM_022691"
    rows, docs = load(c)
    K = {d["document_id"]: d for d in docs}
    fy = entry(c, K["65995"]["document_key"], flow_windows(rows, "65995", "ÚLTIMO", ("DFC_MI", "DFC_MD")), "2017-07-24")
    pen = entry(c, K["73882"]["document_key"], flow_windows(rows, "73882", "PENÚLTIMO", FLOWS), K["73882"]["filing_date"])
    run("locamerica_fy+73882", c, rows, docs, [fy, pen], ["2017-06-30", "2017-09-30", "2017-12-31", "2018-03-31", "2018-06-30", "2018-09-30"])
if "mel" in which:
    c = "BR_CVM_025232"
    rows, docs = load(c)
    K = {d["document_id"]: d for d in docs}
    old = next(e for e in POL["operand_level_individual_equivalent"] if e["document_key"].endswith("|107957"))
    new = copy.deepcopy(old)
    w = next(x for x in new["restricted_windows"] if x["end_date"] == "2020-06-30" and x["start_date"] == "2020-01-01")
    w["statements"] = "DFC_MD:17,DFC_MI:0,DRA:6,DRE:38,DVA:40"
    run("meliuz_corrige_107957", c, rows, docs, [new], ["2021-03-31", "2021-06-30", "2021-09-30", "2021-12-31"], drop=[old["document_key"]])
if "raia" in which:
    c = "BR_CVM_005258"
    rows, docs = load(c)
    K = {d["document_id"]: d for d in docs}
    ents = [entry(c, K[d]["document_key"], flow_windows(rows, d, "PENÚLTIMO", FLOWS), K[d]["filing_date"]) for d in ("17279", "20228", "22453")]
    run("raia", c, rows, docs, ents, ["2012-03-31", "2012-06-30", "2012-09-30", "2012-12-31", "2013-03-31", "2013-06-30"])
if "md" in which:
    c = "BR_CVM_025690"
    rows, docs = load(c)
    K = {d["document_id"]: d for d in docs}
    ents = [entry(c, K[d]["document_key"], flow_windows(rows, d, "PENÚLTIMO", FLOWS), K[d]["filing_date"]) for d in ("113222", "114849", "119460")]
    run("mater_dei_so_comparativos", c, rows, docs, ents, ["2021-09-30", "2021-12-31", "2022-03-31", "2022-06-30", "2022-09-30", "2022-12-31"])
