"""Caso 6: a primeira versão (fixada pela observação) precisa de entrada? Simula a mesma janela da entrada existente na versão fixada; confere também, em todas as entradas, se o método do DFC da janela existe no individual."""
from sim import *
from e6c_finos_lib import growth_inputs
P = {"64774": "63891", "38137": "32655", "99878": "99174"}
for later, first in P.items():
    old = next(e for e in POL["operand_level_individual_equivalent"] if e["document_key"].endswith("|" + later))
    c = old["company_id"]
    rows, docs = load(c)
    K = {d["document_id"]: d for d in docs}
    new = copy.deepcopy(old)
    new["document_key"] = K[first]["document_key"]
    new["evidence_available_date"] = K[first]["filing_date"]
    ref = K[first]["reference_date"]
    refs = sorted({d["reference_date"] for d in docs if d["reference_date"] >= ref})[:6]
    print("=====", later, "->", first, c, new["restricted_windows"])
    a, b = compare(rows, docs, [new], refs)
    sp = policy_with([new])
    for r in refs[:5]:
        print("   cresc", r, growth_inputs(rows, docs, policy_with(), r)[:3], growth_inputs(rows, docs, sp, r)[:3])
    obs = {o["reference_date"]: o["document_key"] for o in QuarterlyResearch.observations(docs)}
    print("   fixada", obs[ref])
