"""Rio: ativo e PL de 31/12/2023 com a entrada de saldo, pelo mapeamento básico. IGB: capital 2.03.01 do formulário nas linhas liberadas de 9734 e 10485; grava a prova em ajustes_regras_igb.json."""
from sim import *
BASIC = {m["variable"]: m for m in json.load(open(json.load(open(A16 / "basic_config_v16.json", encoding="utf8"))["dictionary"], encoding="utf8"))["accounts"]}
c = "BR_CVM_018368"
rows, docs = load(c, "basic")
K = {d["document_id"]: d for d in docs}
e0 = entry(c, K["134350"]["document_key"], [dict(exercise_order="ÚLTIMO", start_date=None, end_date="2023-12-31", statements="BPA:0,BPP:0")], K["134350"]["filing_date"])
o = observation(docs, "2023-12-31")
for name, sp in (("antes", policy_with()), ("depois", policy_with([e0]))):
    e = engine(rows, docs, o, sp)
    a, q = e.quarter(BASIC["assets"], "2023-12-31"), e.quarter(BASIC["equity_total"], "2023-12-31")
    print("Rio", name, "ativo", a.value, sorted(a.reasons)[:2], "PL", q.value, sorted(q.reasons)[:2], flush=True)
parts = []
for path in sorted(ROOT.glob("data/research/round*/**/accounting_released/*.parquet")):
    lf = pl.scan_parquet(path)
    if "canonical_id" not in lf.collect_schema().names():
        continue
    parts.append(lf.filter(pl.col("document_id").cast(pl.String).is_in(["9734", "10485"]) & (pl.col("account_code") == "2.03.01") & (pl.col("exercise_order") == "ÚLTIMO")).select(pl.col("document_id").cast(pl.String), "consolidated", "scale", pl.col("analytic_value").cast(pl.Float64)).collect())
x = pl.concat(parts, how="vertical_relaxed").unique()
print(x)
vals = sorted(set(x["analytic_value"].to_list()))
p = OUT / "ajustes_regras_igb.json"
j = json.loads(p.read_text("utf8"))
j["descricao"] = ("Em cada regra V12-SCALE listada, trocar evidence_available_date e também source_location e reason, sem criar regra nova (duas regras na mesma linha viram correction_rule_conflict).")
j["source_location_nova"] = (f"próprio documento: conta 2.03.01 do formulário = {vals} sob escala declarada UNIDADE; nota de capital social: 'R$ 41.000' e, no histórico da mesma nota, aumento para 'R$ 41.000.000,00': valores em milhares (fontes/escala/<doc>.txt)")
j["reason_novo"] = "Escala declarada UNIDADE contradiz o próprio documento: capital social de R$ 41.000 mil na conta 2.03.01 e na nota; fator 1000 em todas as contas monetárias do documento."
p.write_text(json.dumps(j, ensure_ascii=False, indent=0), encoding="utf8")
