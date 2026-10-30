"""Alertas de versão posterior no inventário PIT, com toda a política (v16.2 e entradas novas)."""
from sim import *
j = json.loads((OUT / "entradas_politica_v17.json").read_text("utf8"))
sp = policy_with(j["entradas_novas"])
docs = pl.read_parquet(A16 / "documents_v16.parquet").to_dicts()
obs = QuarterlyResearch.observations(docs)
for a in sp.later_version_alerts(docs, obs):
    print(a["document_key"], "fixada", a["observation_document"].split("|")[-1], a["entry_filing_version"], a["observation_filing_version"])
