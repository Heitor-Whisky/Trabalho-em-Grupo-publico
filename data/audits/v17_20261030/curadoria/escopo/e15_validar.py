"""Valida as saídas: carrega as entradas e regras nas classes do motor, sem gravar nada fora desta pasta, e reproduz a simulação com o JSON final em três companhias."""
from sim import *
from marketdata.services.accounting_controls import AccountingControls
j = json.loads((OUT / "entradas_politica_v17.json").read_text("utf8"))
new = j["entradas_novas"]
keys = {e["document_key"] for e in POL["operand_level_individual_equivalent"]}
print("entradas novas", len(new), "colisão com v16.2", sorted(keys & {e["document_key"] for e in new}))
fix = copy.deepcopy(next(e for e in POL["operand_level_individual_equivalent"] if e["document_key"] == j["correcoes"][0]["document_key"]))
next(w for w in fix["restricted_windows"] if w["start_date"] == "2020-01-01")["statements"] = j["correcoes"][0]["statements"]
sp = policy_with(new + [fix], [fix["document_key"]])
print("política carregada", len(sp.operand_equivalents), sp.digest[:12])
docs = documents().filter(pl.col("company_id").is_in(sorted({e["company_id"] for e in new}))).to_dicts()
obs = QuarterlyResearch.observations(docs)
alerts = sp.later_version_alerts(docs, obs)
print("alertas de versão posterior", [(a["document_key"].split("|")[-1], a["observation_document"].split("|")[-1]) for a in alerts])
rz = json.loads((OUT / "regras_zero_v17.json").read_text("utf8"))
rf = json.loads((OUT / "regras_fator_v17.json").read_text("utf8"))
cat = json.loads(CATALOG.read_text("utf8"))
old = {r["rule_id"] for r in cat["rules"]}
print("regras", len(rz["rules"]), len(rf["rules"]), "colisão de id", len(old & {r["rule_id"] for r in rz["rules"] + rf["rules"]}))
ids = {r["match"].get("canonical_id") for r in cat["rules"]}
print("linhas já com regra no v7", len(ids & {r["match"]["canonical_id"] for r in rz["rules"] + rf["rules"]}))
AccountingControls({"rules": rz["rules"] + rf["rules"]}, {"mechanical_zero_windows": {"version": "v17"}})
print("catálogo carregado")
d = pl.read_csv(OUT / "decisoes.csv", infer_schema_length=0)
print(d.columns, d.height, d["decisao"].value_counts().to_dicts(), "entrada/regra sem disponibilidade", d.filter(pl.col("disponibilidade").is_null()).height)
print(d.filter(pl.col("decisao") == "entrada").select(pl.col("linhas_base_afetadas").cast(pl.Int32).sum()))
for c, refs in [("BR_CVM_022691", ["2017-06-30", "2017-09-30", "2018-03-31"]), ("BR_CVM_005258", ["2012-03-31", "2012-09-30"]), ("BR_CVM_018368", ["2023-12-31"])]:
    rows, ds = load(c)
    t = table(rows, ds, sp, refs)
    print(c, [(r, t[r]["cfo_ttm"], t[r]["revenue_ttm"], t[r]["cash"] if "cash" in t[r] else None, t[r]["log"]) for r in refs])
