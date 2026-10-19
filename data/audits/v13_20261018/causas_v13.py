"""Causa de cada célula diferente entre dois painéis largos (A: insumos da v12; B: insumos e chaves da v13), lida das trilhas.

Usado pelo piloto (piloto/comparar_piloto_v13.py) e pelo comparador da rodada completa (comparar_v13_v12.py). As trilhas (painéis
longos) são lidas uma companhia por vez. Causas, na ordem de precedência:
- controles_v9: a trilha de A ou de B cita uma linha de controle substituída na v13 (controles_v9_substituidos.csv: regras v5 da
  BrasilAgro e da PetroRecôncavo e equação do balanço pelo código vigente) ou o documento dessa linha (a comparação que passa a valer
  não é registrada linha a linha na trilha);
- metadados_v5: um componente vem de um documento com regra de data da v13 (Camil 147180, Jalles 106100 e 117098);
- waiver: a trilha de B traz operands_postdate_restatement ou waived_operand_revisions_all_operands_postdate (operando reapresentado
  aceito porque todos os operandos são posteriores; numa rota que diverge da outra, a célula fica nula);
- waiver_rota_exposta: A rejeitou uma derivação por operand_period_restated e, com o waiver, essa rota passa a valer e diverge da que A
  aceitou (B nulo por rotas divergentes ou base não provada) ou a substitui;
- waiver_adiada: A obteve o valor no corte adiado (conhecimento tardio) e B não, com reapresentação de operando na trilha;
- waiver_operando_aceito: A era nula por accounting_basis_unproven_after_restatement com operando reapresentado na trilha
  (operand_period_restated) e B é válida;
- invariancia_dfc: um componente de A ou de B é total do DFC pelo método direto (com a chave, os dois métodos formam uma série);
- derivada:<causas>: outra célula da mesma observação tem causa (indicadores montados de células alteradas);
- ano_anterior:<causas>: variável de crescimento ou do ano anterior, com causa na observação de um ano antes;
- trimestre_aceito:<causas>: o valor de B vem da rota dos trimestres aceitos nas observações anteriores (accepted_quarter_* na trilha), e a
  companhia tem célula com causa numa das quatro observações anteriores (o trimestre aceito lá passou a existir ou mudou);
- outra: nenhuma das anteriores (o comparador falha).
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
V13 = ROOT / "data/audits/v13_20261018"
KEYS = ["company_id", "reference_date"]
POLICY_COLUMNS = {"scope_policy_version", "scope_policy_sha256", "comparability_policy_version", "comparability_policy_sha256", "comparison_allowance_json"}
LINEAGE = KEYS + ["variable", "reasons", "calculation_warnings", "deferred_cutoff", "canonical_components", "component_documents", "calculation_json"]


def references():
    """Sets used by the causes: replaced control rows, documents with v13 date rules, cash-flow totals by the direct method."""
    replaced = pl.read_csv(V13 / "controles_v9_substituidos.csv", infer_schema_length=0).filter(pl.col("causa") != "mantido_v8_so_aviso")
    meta = json.loads((V13 / "documentary_metadata_v5.json").read_text("utf8"))
    docs = {r["match"]["document_key"] for r in meta["rules"] if r["rule_id"].startswith("v13-")}
    md = pl.concat([pl.scan_parquet(ROOT / f"data/audits/v12_20261016/{s}_candidate_accounts_v12.parquet").filter(
        (pl.col("statement_type") == "DFC_MD") & pl.col("account_code").is_in(["6.01", "6.02", "6.03", "6.05"])).select("canonical_id").collect()
        for s in ("basic", "legacy", "current")])["canonical_id"].unique()
    ids = replaced["canonical_id"].implode()
    control_docs = pl.concat([pl.scan_parquet(ROOT / f"data/audits/v12_20261016/{s}_candidate_accounts_v12.parquet").filter(
        pl.col("canonical_id").is_in(ids)).select("document_key").collect() for s in ("basic", "legacy", "current")])["document_key"].unique()
    return {"controls": set(replaced["canonical_id"].to_list()), "control_docs": set(control_docs.to_list()), "meta_docs": docs, "md": set(md.to_list())}


def differences(a, b):
    """Cells that differ (full join on the keys; floats within 1e-9 relative are equal)."""
    j = a.join(b, on=KEYS, how="full", suffix="__b", coalesce=True)
    rows = []
    for c in [c for c in a.columns if c in b.columns and c not in KEYS]:
        x, y = pl.col(c), pl.col(c + "__b")
        diff = (x != y).fill_null(True) & ~(x.is_null() & y.is_null())
        if a.schema[c] in (pl.Float64, pl.Float32):
            diff = diff & ~((x - y).abs() <= 1e-9 * (1 + x.abs())).fill_null(False)
        hit = j.filter(diff).select(KEYS + [pl.col(c).cast(pl.String).alias("a"), pl.col(c + "__b").cast(pl.String).alias("b")])
        if hit.height:
            rows.append(hit.with_columns(pl.lit(c).alias("variable")))
    schema = {"company_id": pl.String, "reference_date": pl.String, "a": pl.String, "b": pl.String, "variable": pl.String}
    d = pl.concat(rows, how="vertical_relaxed") if rows else pl.DataFrame(schema=schema)
    return d.with_columns(pl.when(pl.col("a").is_null()).then(pl.lit("na_para_valor")).when(pl.col("b").is_null()).then(pl.lit("valor_para_na"))
                          .otherwise(pl.lit("valor_alterado")).alias("sentido"))


def _lineage(path, company, variables):
    scan = pl.scan_parquet(path)
    names = scan.collect_schema().names()
    cols = [c if c in names else pl.lit(None, pl.String).alias(c) for c in LINEAGE]  # the restated trail has no deferred_cutoff
    return {(r["reference_date"], r["variable"]): r for r in scan.filter(
        (pl.col("company_id") == company) & pl.col("variable").is_in(variables)).select(cols).collect().iter_rows(named=True)}


def _prior(ref):
    return f"{int(ref[:4]) - 1}{ref[4:]}"


def cell_cause(ra, rb, refs):
    ra, rb = ra or {}, rb or {}
    text = (ra.get("calculation_json") or "") + (rb.get("calculation_json") or "")
    comps = set(ra.get("canonical_components") or []) | set(rb.get("canonical_components") or [])
    docs = set(ra.get("component_documents") or []) | set(rb.get("component_documents") or [])
    wa, wb = set(ra.get("calculation_warnings") or []), set(rb.get("calculation_warnings") or [])
    found = []
    if (comps & refs["controls"] or docs & refs["control_docs"] or any(c in text for c in ("V13-BRASILAGRO", "V13-PETRO"))
            or any(k in text for k in refs["control_docs"] if k.split("|")[0] in text)):
        found.append("controles_v9")
    if docs & refs["meta_docs"] or "v13-period-" in text or "v13-start-" in text:
        found.append("metadados_v5")
    if "operands_postdate_restatement" in wb or "waived_operand_revisions_all_operands_postdate" in (rb.get("calculation_json") or ""):
        found.append("waiver")
    elif "rejected_derivation:operand_period_restated" in wa and (rb.get("reasons") or "rejected_derivation:operand_period_restated" not in wb):
        found.append("waiver_rota_exposta")
    elif ra.get("deferred_cutoff") and not rb.get("deferred_cutoff") and "operand_period_restated" in text:
        found.append("waiver_adiada")
    elif ("accounting_basis_unproven_after_restatement" in (ra.get("reasons") or []) and not rb.get("reasons")
          and "operand_period_restated" in (ra.get("calculation_json") or "")):
        found.append("waiver_operando_aceito")  # A null by a restated operand, B valid: the policy change is the only one that lifts it
    if comps & refs["md"]:
        found.append("invariancia_dfc")
    return found


def _accepted(ra, rb):
    return any(w.startswith("accepted_quarter") for r in (ra or {}, rb or {}) for w in (r.get("calculation_warnings") or []))


def _earlier(by_obs, ref):
    """Causes found in the four previous reference dates (the window of a TTM of accepted quarters)."""
    import datetime as dt
    end = dt.date.fromisoformat(ref)
    start = end.replace(year=end.year - 1)
    return {c for r, cs in by_obs.items() if start <= dt.date.fromisoformat(r) < end for c in cs}


def classify(diffs, long_a, long_b, refs):
    """diffs with a 'causa' column; trails read one company at a time."""
    out = []
    for (company,), g in diffs.partition_by("company_id", as_dict=True, maintain_order=True).items():
        variables = g["variable"].unique().to_list()
        la, lb = _lineage(long_a, company, variables), _lineage(long_b, company, variables)
        direct = {}
        for r in g.iter_rows(named=True):
            key = (r["reference_date"], r["variable"])
            direct[key] = cell_cause(la.get(key), lb.get(key), refs)
        by_obs = {}
        for (ref, _), f in direct.items():
            by_obs.setdefault(ref, set()).update(f)
        for _ in range(3):  # derived causes feed the observation map (a growth over a TTM changed by an accepted quarter)
            causes = label(g, direct, by_obs, la, lb)
            before = {k: set(v) for k, v in by_obs.items()}
            for r, c in zip(g.iter_rows(named=True), causes):
                if c not in ("outra", "politica"):
                    by_obs.setdefault(r["reference_date"], set()).update(x.split(":")[-1] for x in c.split("+"))
            if by_obs == before:
                break
        out.append(g.with_columns(pl.Series("causa", causes, dtype=pl.String)))
    return pl.concat(out) if out else diffs.with_columns(pl.lit(None, pl.String).alias("causa"))


def label(g, direct, by_obs, la, lb):
        causes = []
        for r in g.iter_rows(named=True):
            key = (r["reference_date"], r["variable"])
            if r["variable"] in POLICY_COLUMNS:
                causes.append("politica")
            elif direct[key]:
                causes.append("+".join(direct[key]))
            elif by_obs.get(r["reference_date"]):
                causes.append("derivada:" + "+".join(sorted(by_obs[r["reference_date"]])))
            elif ("_yoy" in r["variable"] or "prior_year" in r["variable"]) and by_obs.get(_prior(r["reference_date"])):
                causes.append("ano_anterior:" + "+".join(sorted(by_obs[_prior(r["reference_date"])])))
            elif _accepted(la.get(key), lb.get(key)) and _earlier(by_obs, r["reference_date"]):
                causes.append("trimestre_aceito:" + "+".join(sorted(_earlier(by_obs, r["reference_date"]))))
            else:
                causes.append("outra")
        return causes
