"""Simulação final: entradas e regras decididas, companhia a companhia, contra a política v16.2. Grava simfinal_<company>.json e imprime toda célula que muda.
Rio: entrada de saldo; Méliuz: correção da entrada 107957."""
from sim import *
from decisoes_def import *
from e6c_finos_lib import growth_inputs
import e11_regras as R

VARS.extend(["assets", "equity_total", "cash"])
names = sys.argv[1:] or list(FINAL)
for c in names:
    rows, docs = load(c)
    K = {d["document_id"]: d for d in docs}
    ents, drop = [], []
    if c == "BR_CVM_025232":
        old = next(e for e in POL["operand_level_individual_equivalent"] if e["document_key"].endswith("|107957"))
        new = copy.deepcopy(old)
        next(x for x in new["restricted_windows"] if x["start_date"] == "2020-01-01")["statements"] = "DFC_MD:17,DFC_MI:0,DRA:6,DRE:38,DVA:40"
        ents, drop = [new], [old["document_key"]]
    elif c == "BR_CVM_018368":
        ents = [entry(c, K["134350"]["document_key"], [dict(exercise_order="ÚLTIMO", start_date=None, end_date="2023-12-31", statements="BPA:0,BPP:0")], K["134350"]["filing_date"])]
    else:
        s = FINAL.get(c, dict(ult=[], pen=[]))
        ents = [entry(c, K[d]["document_key"], flow_windows(rows, d, "ÚLTIMO", DFC), ev) for d, ev in s["ult"]]
        ents += [entry(c, K[d]["document_key"], flow_windows(rows, d, "PENÚLTIMO", FLOWS), K[d]["filing_date"]) for d in s["pen"]]
    ids = R.ids(c)
    treated = R.with_rules(rows, ids, {x["document_id"]: x["filing_date"] for x in docs})
    obs = sorted(o["reference_date"] for o in QuarterlyResearch.observations(docs))
    if not ents and not ids:
        continue
    docs_ref = sorted({K[e["document_key"].split("|")[-1]]["reference_date"] for e in ents} | {r["reference_date"] for r in rows if r["canonical_id"] in ids})
    i, j = obs.index(next(o for o in obs if o >= docs_ref[0])), obs.index(next(o for o in obs if o >= docs_ref[-1]))
    refs = obs[max(0, i - 1):j + 6]
    a = table(rows, docs, policy_with(), refs)
    b = table(treated, docs, policy_with(ents, drop), refs)
    res = []
    print("=====", c, "entradas", [e["document_key"].split("|", 1)[1] for e in ents], "regras", len(ids), "refs", refs[0], refs[-1], flush=True)
    sa, sb = policy_with(), policy_with(ents, drop)
    for ref in refs:
        ga, gb = growth_inputs(rows, docs, sa, ref), growth_inputs(treated, docs, sb, ref)
        for v in VARS:
            if a[ref].get(v) != b[ref].get(v):
                res.append(dict(company_id=c, reference_date=ref, variable=v, antes=a[ref].get(v), depois=b[ref].get(v), razoes=";".join(b[ref].get(v + "|r") or [])))
        if ga[1] != gb[1]:
            res.append(dict(company_id=c, reference_date=ref, variable="revenue_ytd_same_doc_prior_year", antes=ga[1], depois=gb[1], razoes=";".join(gb[2])))
        if "refused" in b[ref]["log"]:
            print("  RECUSADA", ref)
    for r in res:
        print("  ", r["reference_date"], r["variable"], r["antes"], "->", r["depois"], r["razoes"][:60], flush=True)
    (OUT / f"simfinal_{c}.json").write_text(json.dumps(res, ensure_ascii=False, indent=0), encoding="utf8")
