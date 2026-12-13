"""Simulação em memória de UMA companhia (derivada de revisao_geral_v16_2_20261030/agentes/motor/harness.py). Nada é gravado no repositório."""
from comum import *
import copy
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8")
from marketdata.analytics.semantic_accounts import SemanticKnowledgeQuarters
from marketdata.analytics.research_indicators import ResearchIndicators
from marketdata.analytics.scope_policy import ScopePolicy
from marketdata.analytics.comparability_policy import ComparabilityPolicy
from marketdata.analytics.documentary_evidence import DocumentaryEvidence
from marketdata.analytics.knowledge_quarters import quarter_end
from marketdata.services.documentary_accounts import DocumentaryAccounts
from marketdata.services.documentary_metadata import DocumentaryMetadata
from marketdata.services.quarterly_research import drop_superseded_warmup, QuarterlyResearch

cfg = json.load(open(A16 / "current_config_v16.json", encoding="utf8"))
run = json.load(open(A162 / "configs/run_pit_v16_2.json", encoding="utf8"))
dictionary = json.load(open(cfg["dictionary"], encoding="utf8"))
POL = json.load(open(run["scope_policy"], encoding="utf8"))
policy = ComparabilityPolicy.load(run["comparability_policy"])
docev = DocumentaryEvidence.load(cfg["documentary_evidence"]) if cfg.get("documentary_evidence") else None
da = DocumentaryAccounts(cfg.get("documentary_accounts"))
dm = DocumentaryMetadata(cfg.get("documentary_metadata_catalog"))
breaks_all = json.load(open(cfg["accounting_breaks"], encoding="utf8"))


def load(c, stage="current"):
    acc = pl.scan_parquet(A16 / f"{stage}_candidate_accounts_v16.parquet").filter(pl.col("company_id") == c).collect()
    ctrl = (pl.scan_parquet(cfg["account_controls"]).filter(pl.col("company_id") == c).select("canonical_id", "raw_analytic_value", "raw_quality_status", "treatment_timeline")
            .join(acc.lazy().select("canonical_id"), on="canonical_id", how="semi").collect())
    ci = {r["canonical_id"]: r for r in ctrl.to_dicts()}
    rows = [r | ci.get(r["canonical_id"], {}) for r in acc.to_dicts()]
    rows = dm.attach(da.augment(rows))
    docs = pl.scan_parquet(A16 / "documents_v16.parquet").filter(pl.col("company_id") == c).collect().to_dicts()
    return rows, docs


def observation(docs, ref):
    return [o for o in QuarterlyResearch.observations(docs) if o["reference_date"] == ref][0]


def engine(rows, docs, obs, sp):
    rr = [r.copy() for r in rows]
    d2 = da.augment_documents(docs, obs["company_id"], obs["filing_date"])
    rr = drop_superseded_warmup(rr, obs.get("filing_date"), run.get("observation_start"))
    br = [b["date"] for b in breaks_all if b["company_id"] == obs["company_id"]]
    return SemanticKnowledgeQuarters(rr, d2, obs, True, "0.01", br, cfg.get("precision_evidence", {}), docev, policy, allow_individual_fallback=False, scope_policy=sp,
                                     method_invariant=cfg.get("method_invariant_cash_flow_totals", False))


def policy_with(extra=(), drop=()):
    p = copy.deepcopy(POL)
    p["operand_level_individual_equivalent"] = [e for e in p["operand_level_individual_equivalent"] if e["document_key"] not in set(drop)] + list(extra)
    return ScopePolicy(p)


def flow_windows(rows, doc, order, statements=("DRE", "DFC_MI", "DFC_MD", "DVA", "DRA")):
    """restricted_windows of a document: every flow window of ``order`` with its individual rows."""
    mine = [r for r in rows if r["document_id"] == doc and r["exercise_order"] == order and r["statement_type"] in statements and r.get("start_date")]
    out = {}
    for r in mine:
        k = (r["start_date"], r["end_date"])
        s = out.setdefault(k, {})
        s[r["statement_type"]] = s.get(r["statement_type"], 0) + (1 if r["consolidated"] else 0)
        if not r["consolidated"]:
            s.setdefault("_i", {}).setdefault(r["statement_type"], 0)
            s["_i"][r["statement_type"]] += 1
    w = []
    for (a, b), s in sorted(out.items()):
        ind = s.pop("_i", {})
        sts = ",".join(f"{k}:{v}" for k, v in sorted(s.items()) if k in ind)
        if sts:
            w.append({"exercise_order": order, "start_date": a, "end_date": b, "statements": sts})
    return w


def entry(c, key, windows, ev):
    return {"document_key": key, "company_id": c, "restricted_windows": windows, "equivalence": "equivalente", "basis": "simulacao", "evidence_available_date": ev}


VARS = ["cfo_ttm", "cfo_quarter", "revenue_ttm", "revenue_quarter", "ebit_ttm", "net_income_total_ttm", "net_income_owners_ttm", "cash"]


def table(rows, docs, sp, refs):
    res = {}
    for ref in refs:
        o = observation(docs, ref)
        e = engine(rows, docs, o, sp)
        calc = ResearchIndicators(e, dictionary)
        out = calc.calculate(ref)
        res[ref] = {"cons": e.consolidated, "doc": o["document_key"], "log": [x["status"] for x in e.scope_operand_log if x.get("status") != "substituted"]}
        for v in VARS:
            cell = out.get(v)
            res[ref][v] = None if cell is None or cell.value is None else float(cell.value)
            res[ref][v + "|r"] = sorted(cell.reasons)[:3] if cell is not None else []
    return res


def compare(rows, docs, entries, refs, drop=()):
    a, b = table(rows, docs, policy_with(), refs), table(rows, docs, policy_with(entries, drop), refs)
    for ref in refs:
        changed = [f"{v}: {a[ref][v]} -> {b[ref][v]}" for v in VARS if a[ref][v] != b[ref][v]]
        print(ref, "cons", a[ref]["cons"], b[ref]["cons"], "cfo_ttm", a[ref]["cfo_ttm"], "->", b[ref]["cfo_ttm"], (b[ref]["cfo_ttm|r"] if b[ref]["cfo_ttm"] is None else ""), "| outras:", [c for c in changed if not c.startswith("cfo_ttm")], "refused" if "refused" in b[ref]["log"] else "")
    return a, b
