"""Comparações do piloto da fase 1 da v12 (rodar_piloto.sh). Executar da raiz: python data/audits/v12_20261016/piloto/comparar_piloto.py

1. A contra A0 (código novo com as chaves desligadas contra o código do commit beaf48e, mesmos insumos): todas as tabelas Parquet
   da regeneração (etapas por companhia, fundamentos, integração e painéis longo e largo) devem ser iguais.
2. B contra B2 (as mesmas chaves e insumos da v12, com PYTHONHASHSEED 0 e 12345): todas iguais.
3. B contra A: diferenças célula a célula do painel largo, cada uma com a causa lida da trilha de B (painel longo):
   escopo_operando, controladores, tolerancia_relativa, rota_fiscal_marco, escala, cemig, camil, mills_consistencia, datacao_e2;
   sem marca na célula: a origem corrigida nos controles v8, "derivada:<causa>" quando outra célula da mesma observação traz a
   marca, "base_contabil:<causa>" quando a célula era NA em A só pela base contábil e a trilha de A cita um documento corrigido,
   ou "trilha_cita_corrigida:<causa>" quando a trilha de A ou de B cita o canonical_id de uma linha corrigida da companhia. As colunas de identificação das políticas
   (versão e sha256 das políticas de escopo e de comparabilidade) são esperadas em todas as linhas. "outra" deve ser zero.
Saída nesta pasta: comparacao_piloto.json e diferencas_B_contra_A.csv.
"""
import json
from collections import Counter
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
EXEC = Path("C:/motor_execucoes/v12_piloto")
KEYS = ["company_id", "reference_date"]
POLICY_COLUMNS = {"scope_policy_version", "scope_policy_sha256", "comparability_policy_version", "comparability_policy_sha256",
                  "comparison_allowance_json"}
E07 = json.loads((ROOT / "data/audits/v12_20261016/e07/montagem.json").read_text("utf8"))
E2_DOCS = {c["document_key"] for c in E07["e2_redatadas"]}
CAMIL_DOC = "BR_CVM_024228|DFP|2024-02-28|1|136924"
CONTROLS_V8 = ROOT / "data/audits/v12_20261016/account_controls_reviewed_v8.parquet"
MARKS = [("escopo_operando", ("scope_operand_individual_equivalent", "scope_operand_route_contradicted_by_consolidated_route")),
         ("controladores", ("owners_equal_total_no_nci_proven",)), ("tolerancia_relativa", ("immaterial_route_difference_accepted",)),
         ("rota_fiscal_marco", ("document_derived_quarter_end_year",)), ("escala", ("V12-SCALE-",)), ("cemig", ("V12-E07-109865",)),
         ("camil", ("v12-e07-period-136924", "e07-period-136924")),
         ("mills_consistencia", ("individual_equivalent_for_series_consistency",))]


def tables(folder):
    return sorted(p.relative_to(folder).as_posix() for p in folder.rglob("*.parquet") if ".partial" not in p.name)


def same_tables(a, b):
    ta, tb = tables(a), tables(b)
    result = {"so_em_" + a.parent.name: sorted(set(ta) - set(tb)), "so_em_" + b.parent.name: sorted(set(tb) - set(ta)), "diferentes": []}
    for name in sorted(set(ta) & set(tb)):
        if not pl.read_parquet(a / name).equals(pl.read_parquet(b / name)):
            result["diferentes"].append(name)
    result["iguais"] = not result["diferentes"] and not result["so_em_" + a.parent.name] and not result["so_em_" + b.parent.name]
    result["tabelas"] = len(set(ta) & set(tb))
    return result


def corrected_origins():
    """canonical_id -> cause of the rows changed by the v12 controls (scale, controllers, Cemig)."""
    c = pl.read_parquet(CONTROLS_V8, columns=["canonical_id", "treatment_timeline"])
    t = pl.col("treatment_timeline")
    c = c.with_columns(pl.when(t.str.contains("V12-SCALE-")).then(pl.lit("escala")).when(t.str.contains("owners_equal_total_no_nci_proven"))
                       .then(pl.lit("controladores")).when(t.str.contains("V12-E07-109865")).then(pl.lit("cemig")).otherwise(None).alias("c"))
    return dict(c.filter(pl.col("c").is_not_null()).select("canonical_id", "c").iter_rows())


ORIGINS = None


def cause(row):
    global ORIGINS
    text = " ".join(str(row.get(k) or "") for k in ("calculation_warnings", "hypotheses_json", "calculation_json"))
    found = [name for name, marks in MARKS if any(m in text for m in marks)]
    if not found:
        # a cell that reads a corrected row without carrying the mark in its trail (e.g. the prior-year TTM at the current cutoff)
        ORIGINS = corrected_origins() if ORIGINS is None else ORIGINS
        found = sorted({ORIGINS[o] for o in (row.get("canonical_components") or []) if o in ORIGINS})
    docs = set(row.get("component_documents") or [])
    if docs & E2_DOCS and not found:
        found.append("datacao_e2")
    return found


def explain(run):
    a = pl.read_parquet(EXEC / f"{run}_A/regeneracao/analytical_wide.parquet")
    b = pl.read_parquet(EXEC / f"{run}_B/regeneracao/analytical_wide.parquet")
    long = pl.scan_parquet(EXEC / f"{run}_B/regeneracao/analytical_long.parquet")
    a = a.with_columns(pl.when(pl.col("company_id") == "BR_CVM_024228").then(pl.col("reference_date").replace({"2024-02-28": "2024-02-29"}))
                       .otherwise(pl.col("reference_date")).alias("reference_date"))  # Camil: a observação muda de data
    only_a = a.join(b, on=KEYS, how="anti").select(KEYS).to_dicts()
    only_b = b.join(a, on=KEYS, how="anti").select(KEYS).to_dicts()
    joined = a.join(b, on=KEYS, suffix="__B")
    columns = [c for c in a.columns if c in b.columns and c not in KEYS]
    diffs = []
    for c in columns:
        d = joined.filter(~pl.col(c).eq_missing(pl.col(c + "__B"))).select(KEYS + [c, c + "__B"])
        for r in d.iter_rows(named=True):
            diffs.append({**{k: r[k] for k in KEYS}, "coluna": c, "A": None if r[c] is None else str(r[c]), "B": None if r[c + "__B"] is None else str(r[c + "__B"])})
    table = pl.DataFrame(diffs, schema={"company_id": pl.String, "reference_date": pl.String, "coluna": pl.String, "A": pl.String, "B": pl.String})
    variables = table.filter(~pl.col("coluna").is_in(list(POLICY_COLUMNS)))
    wanted = variables.select(KEYS + [pl.col("coluna").alias("variable")]).unique()
    lineage = (long.select(KEYS + ["variable", "calculation_warnings", "hypotheses_json", "calculation_json", "component_documents", "canonical_components"])
               .join(wanted.lazy(), on=KEYS + ["variable"], how="inner").collect())
    causes = {(r["company_id"], r["reference_date"], r["variable"]): cause(r) for r in lineage.iter_rows(named=True)}
    b_text = {(r["company_id"], r["reference_date"], r["variable"]): r["calculation_json"] or "" for r in lineage.iter_rows(named=True)}
    by_obs = {}
    for (c, ref, _), found in causes.items():
        by_obs.setdefault((c, ref), set()).update(found)
    # Companies whose history rows the v12 controls changed: a cell NA in A only by the accounting basis (an apparent
    # restatement or conflict between documents) that B can compute, with no mark in its own trail, is a consequence of
    # those corrected rows (comparisons that pass are not recorded in the trail).
    ORIG = corrected_origins()
    # documents of the corrected rows (candidate accounts of the v12): the evidence that a basis reason in A came from them
    docs = pl.concat([pl.scan_parquet(ROOT / f"data/audits/v12_20261016/{n}_candidate_accounts_v12.parquet").select("canonical_id", "document_key")
                      .filter(pl.col("canonical_id").is_in(list(ORIG))) for n in ("basic", "legacy", "current")]).unique("canonical_id").collect()
    corrected_docs = {}
    for cid, key in docs.iter_rows():
        corrected_docs.setdefault(key, set()).add(ORIG[cid])
    a_rows = {(r["company_id"], r["reference_date"], r["variable"]): r for r in pl.scan_parquet(
        EXEC / f"{run}_A/regeneracao/analytical_long.parquet").select(KEYS + ["variable", "reasons", "calculation_json"]).join(
        wanted.lazy(), on=KEYS + ["variable"], how="inner").collect().iter_rows(named=True)}

    by_company = {}
    for cid, co in pl.read_parquet(CONTROLS_V8, columns=["canonical_id", "company_id"]).filter(
            pl.col("canonical_id").is_in(list(ORIG))).iter_rows():
        by_company.setdefault(co, set()).add(cid)

    def cited(key):
        """Causes of the corrected rows of the company whose canonical_id appears in A's or B's trail (e.g. an overlapping
        context that A restricted and B accepted: the comparison that passes is not recorded, the context row is)."""
        text = ((a_rows.get(key) or {}).get("calculation_json") or "") + b_text.get(key, "")
        return {ORIG[c] for c in by_company.get(key[0], ()) if c in text}

    def basis_cause(key):
        """Causes of the corrected documents cited in A's trail, when A failed only on the accounting basis."""
        row = a_rows.get(key)
        if not row or not set(row["reasons"] or []) & basis:
            return set()
        text = row["calculation_json"] or ""
        return {c for k, cs in corrected_docs.items() if k.startswith(key[0] + "|") and k in text for c in cs}
    basis = {"accounting_basis_unproven_after_restatement", "accounting_basis_context_insufficient", "accounting_basis_conflict",
             "restricted_overlapping_context", "direct_derived_disagreement", "valid_ttm_routes_disagree"}
    labels = []
    for r in variables.iter_rows(named=True):
        found = causes.get((r["company_id"], r["reference_date"], r["coluna"]))
        if found:
            labels.append("+".join(sorted(found)))
        elif by_obs.get((r["company_id"], r["reference_date"])):
            labels.append("derivada:" + "+".join(sorted(by_obs[(r["company_id"], r["reference_date"])])))
        elif r["company_id"] == "BR_CVM_024228" and r["reference_date"] == "2024-02-29":
            labels.append("camil")
        elif basis_cause((r["company_id"], r["reference_date"], r["coluna"])):
            labels.append("base_contabil:" + "+".join(sorted(basis_cause((r["company_id"], r["reference_date"], r["coluna"])))))
        elif cited((r["company_id"], r["reference_date"], r["coluna"])):
            labels.append("trilha_cita_corrigida:" + "+".join(sorted(cited((r["company_id"], r["reference_date"], r["coluna"])))))
        else:
            labels.append("outra")
    variables = variables.with_columns(pl.Series("causa", labels, dtype=pl.String))
    variables.write_csv(HERE / f"diferencas_B_contra_A_{run}.csv")
    return {"observacoes_so_em_A": only_a, "observacoes_so_em_B": only_b,
            "celulas_de_politica": table.height - variables.height, "celulas_de_variavel": variables.height,
            "por_causa": dict(Counter(labels).most_common()), "por_companhia": dict(Counter(variables["company_id"]).most_common()),
            "na_para_valor": variables.filter(pl.col("A").is_null() & pl.col("B").is_not_null()).height,
            "valor_para_na": variables.filter(pl.col("A").is_not_null() & pl.col("B").is_null()).height,
            "valor_alterado": variables.filter(pl.col("A").is_not_null() & pl.col("B").is_not_null()).height,
            "outras": variables.filter(pl.col("causa") == "outra").head(30).to_dicts()}


def main():
    record = {}
    for run in ("pit", "restated"):
        record[run] = {"A_contra_A0": same_tables(EXEC / f"{run}_A0/regeneracao", EXEC / f"{run}_A/regeneracao")}
        if (EXEC / f"{run}_B2/regeneracao").exists():
            record[run]["B_contra_B2"] = same_tables(EXEC / f"{run}_B/regeneracao", EXEC / f"{run}_B2/regeneracao")
        record[run]["B_contra_A"] = explain(run)
    (HERE / "comparacao_piloto.json").write_text(json.dumps(record, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps({r: {k: ({kk: vv for kk, vv in v.items() if kk not in ("outras",)} if isinstance(v, dict) else v)
                          for k, v in x.items()} for r, x in record.items()}, ensure_ascii=False, indent=1, default=str)[:6000])


if __name__ == "__main__":
    main()
