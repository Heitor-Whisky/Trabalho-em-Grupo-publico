"""Raia e Mater Dei: lucro TTM (roa) com as entradas, pelo mapeamento básico; e receita, FCO. Saída no terminal."""
from sim import *
from decisoes_def import *
BASIC = {m["variable"]: m for m in json.load(open(json.load(open(A16 / "basic_config_v16.json", encoding="utf8"))["dictionary"], encoding="utf8"))["accounts"]}
for c, refs in [("BR_CVM_005258", ["2012-03-31", "2012-06-30", "2012-09-30"]), ("BR_CVM_025690", ["2021-09-30", "2021-12-31", "2022-03-31", "2022-06-30"])]:
    rows, docs = load(c, "basic")
    K = {d["document_id"]: d for d in docs}
    s = FINAL[c]
    ents = [entry(c, K[d]["document_key"], flow_windows(rows, d, "PENÚLTIMO", FLOWS), K[d]["filing_date"]) for d in s["pen"]]
    for ref in refs:
        o = observation(docs, ref)
        for name, sp in (("antes", policy_with()), ("depois", policy_with(ents))):
            e = engine(rows, docs, o, sp)
            ni, assets = e.ttm(BASIC["net_income_total"], ref), e.quarter(BASIC["assets"], quarter_end(ref, -4))
            print(c, ref, name, "lucro_ttm", ni.value, sorted(ni.reasons)[:3], "ativo_t-4", assets.value, sorted(assets.reasons)[:2], flush=True)
