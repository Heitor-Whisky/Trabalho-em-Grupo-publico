"""Caso 7: regras factor de Springer ITR 1T20 (94368), no molde V12-SCALE do catálogo v7, sobre todas as linhas liberadas do documento (DMPL inclusive, sem as linhas por ação 3.99.xx.xx).
Saída: regras_fator_v17.json. IGB: as regras já existem (V12-SCALE, datadas de 2013-08-01): ver ajustes_regras_igb.json."""
from comum import *
sys.path.insert(0, str(ROOT))
from marketdata.services.accounting_controls import SELECTORS
DOC, COMPANY = "94368", "BR_CVM_010960"
src = json.loads((OUT / "fontes/escala/fontes.json").read_text("utf8"))
sha = next(e["sha256"] for e in src if e["documento"] == DOC)
parts = []
for path in sorted(ROOT.glob("data/research/round*/**/accounting_released/*.parquet")):
    lf = pl.scan_parquet(path)
    names = lf.collect_schema().names()
    if "canonical_id" not in names:
        continue
    parts.append(lf.filter(pl.col("document_id").cast(pl.String) == DOC).collect())
r = pl.concat(parts, how="diagonal_relaxed").unique("canonical_id")
print(r.height, r["scale"].unique().to_list(), r["statement_type"].value_counts().to_dicts(), r.schema["analytic_value"])
per_share = pl.col("account_code").str.starts_with("3.99.")
rules = []
for x in r.filter(~per_share & pl.col("analytic_value").is_not_null() & (pl.col("quality_status") == "available")).sort("canonical_id").to_dicts():
    m = {k: x.get(k) for k in SELECTORS}
    for k in ("start_date", "end_date"):
        m[k] = str(x[k])[:10] if x.get(k) is not None else None
    m["document_id"] = str(x["document_id"])
    rules.append({"rule_id": f"V17-SCALE-{DOC}-{x['canonical_id'][:20]}", "match": m | {"canonical_id": x["canonical_id"]}, "action": "correct", "factor": "1000", "corrected_scale": "MIL",
                  "review_status": "approved",
                  "reason": "Escala declarada UNIDADE contradiz o próprio documento: a nota 'Base de preparação' diz que a demonstração é apresentada em milhares e o comparativo 31/12/2019 do formulário (37.102) é o da DFP 2019 em MIL; fator 1000 em todas as contas monetárias do documento.",
                  "source_url": RAD.format(DOC), "source_sha256": sha, "source_location": "fontes/escala/94368.pdf: nota de apresentação ('apresentada em milhares'), BPA do formulário",
                  "evidence_available_date": "2020-06-29", "review_date": "2026-10-30", "category": "documented_scale_correction_v17", "expected_normalized_value": str(x["analytic_value"])})
(OUT / "regras_fator_v17.json").write_text(json.dumps({"rules": rules}, ensure_ascii=False, indent=0), encoding="utf8")
print(len(rules))
cat = json.loads(CATALOG.read_text("utf8"))
igb = [x for x in cat["rules"] if x["match"].get("document_id") in ("9734", "10485")]
from collections import Counter
print(Counter((x["match"]["document_id"], x["evidence_available_date"]) for x in igb))
(OUT / "ajustes_regras_igb.json").write_text(json.dumps({"descricao": "Trocar evidence_available_date destas regras V12-SCALE, sem criar regra nova (duas regras na mesma linha viram correction_rule_conflict).",
    "ajustes": [{"document_id": "9734", "de": "2013-08-01", "para": "2011-06-15"}, {"document_id": "10485", "de": "2013-08-01", "para": "2011-08-03"}],
    "rule_ids": {d: sorted(x["rule_id"] for x in igb if x["match"]["document_id"] == d) for d in ("9734", "10485")}}, ensure_ascii=False, indent=0), encoding="utf8")
