"""Comparador da rodada completa da v12 (fase 4) contra a v11.2: cada diferença do painel largo com a causa provada na trilha.

Executar da raiz, depois de rodar_v12.sh e fora de qualquer rodada pesada:
    python data/audits/v12_20261016/comparar_v12_v11_2.py [pit|restated ...]
A: painel da v11.2 (data/audits/v11_2_20261005/<rodada>/reintegrado; a v11.2 é o código anterior com as chaves desligadas: a rodada de
conferência de 16/10 deu conteúdo idêntico e o piloto da fase 1 deu A = A0). B: painel da v12 (C:/motor_execucoes/v12_20261016/<rodada>/
reintegrado, ou a pasta do projeto depois da cópia: --b <pasta>). Mesmas regras do comparador do piloto (piloto/comparar_piloto.py,
importado sem mudança: marcas na trilha de B, origens corrigidas nos controles v8, derivada, base_contabil e trilha_cita_corrigida),
com duas causas a mais, só de chave:
- companhia_nova: célula de companhia que não está no painel da v11.2 (as 59 da seleção v12; conferido contra round17/universo_v12);
- observacao_nova / observacao_removida: observação (companhia, data de referência) de companhia antiga só em B ou só em A, com a causa
  lida das linhas da trilha de B (ou "sem_trilha"); a Camil muda de data (28/02 → 29/02/2024) como no piloto.
"outra" tem de ser zero; o script grava a tabela de diferenças e o resumo e falha se houver "outra".
Saídas nesta pasta: comparacao_v12_v11_2.json e diferencas_v12_v11_2_<rodada>.csv.
"""
import argparse
import importlib.util
import json
from collections import Counter
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("comparar_piloto", HERE / "piloto/comparar_piloto.py")
P = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(P)
KEYS, POLICY_COLUMNS = P.KEYS, P.POLICY_COLUMNS
A_ROOT = ROOT / "data/audits/v11_2_20261005"
B_ROOT = Path("C:/motor_execucoes/v12_20261016")
UNIVERSE = ROOT / "data/research/round17/universo_v12.parquet"
BASIS = {"accounting_basis_unproven_after_restatement", "accounting_basis_context_insufficient", "accounting_basis_conflict",
         "restricted_overlapping_context", "direct_derived_disagreement", "valid_ttm_routes_disagree"}


def explain(run, b_root):
    a_dir, b_dir = A_ROOT / run / "reintegrado", b_root / run / "reintegrado"
    a = pl.read_parquet(a_dir / "analytical_wide.parquet")
    b = pl.read_parquet(b_dir / "analytical_wide.parquet")
    a = a.with_columns(pl.when(pl.col("company_id") == "BR_CVM_024228").then(pl.col("reference_date").replace({"2024-02-28": "2024-02-29"}))
                       .otherwise(pl.col("reference_date")).alias("reference_date"))
    new_ids = set(pl.read_parquet(UNIVERSE).filter(pl.col("new_v12"))["company_id"].to_list())
    old = set(a["company_id"].unique().to_list())
    b_new = b.filter(~pl.col("company_id").is_in(sorted(old)))
    unexpected_new = sorted(set(b_new["company_id"].unique().to_list()) - new_ids)
    if unexpected_new:
        raise ValueError(f"companhia só na v12 fora das 59 novas: {unexpected_new[:5]}")
    b_old = b.filter(pl.col("company_id").is_in(sorted(old)))
    only_a = a.join(b_old, on=KEYS, how="anti").select(KEYS)
    only_b = b_old.join(a, on=KEYS, how="anti").select(KEYS)
    joined = a.join(b_old, on=KEYS, suffix="__B")
    columns = [c for c in a.columns if c in b.columns and c not in KEYS]
    diffs = []
    for c in columns:
        d = joined.filter(~pl.col(c).eq_missing(pl.col(c + "__B"))).select(KEYS + [c, c + "__B"])
        for r in d.iter_rows(named=True):
            diffs.append({**{k: r[k] for k in KEYS}, "coluna": c, "A": None if r[c] is None else str(r[c]), "B": None if r[c + "__B"] is None else str(r[c + "__B"])})
    table = pl.DataFrame(diffs, schema={"company_id": pl.String, "reference_date": pl.String, "coluna": pl.String, "A": pl.String, "B": pl.String})
    variables = table.filter(~pl.col("coluna").is_in(list(POLICY_COLUMNS)))
    wanted = variables.select(KEYS + [pl.col("coluna").alias("variable")]).unique()
    long_b = pl.scan_parquet(b_dir / "analytical_long.parquet")
    lineage = (long_b.select(KEYS + ["variable", "calculation_warnings", "hypotheses_json", "calculation_json", "component_documents", "canonical_components"])
               .join(wanted.lazy(), on=KEYS + ["variable"], how="inner").collect())
    causes = {(r["company_id"], r["reference_date"], r["variable"]): P.cause(r) for r in lineage.iter_rows(named=True)}
    b_text = {(r["company_id"], r["reference_date"], r["variable"]): r["calculation_json"] or "" for r in lineage.iter_rows(named=True)}
    by_obs = {}
    for (c, ref, _), found in causes.items():
        by_obs.setdefault((c, ref), set()).update(found)
    orig = P.corrected_origins()
    docs = pl.concat([pl.scan_parquet(ROOT / f"data/audits/v12_20261016/{n}_candidate_accounts_v12.parquet").select("canonical_id", "document_key")
                      .filter(pl.col("canonical_id").is_in(list(orig))) for n in ("basic", "legacy", "current")]).unique("canonical_id").collect()
    corrected_docs = {}
    for cid, key in docs.iter_rows():
        corrected_docs.setdefault(key, set()).add(orig[cid])
    a_rows = {(r["company_id"], r["reference_date"], r["variable"]): r for r in pl.scan_parquet(a_dir / "analytical_long.parquet").select(
        KEYS + ["variable", "reasons", "calculation_json"]).with_columns(
        pl.when(pl.col("company_id") == "BR_CVM_024228").then(pl.col("reference_date").replace({"2024-02-28": "2024-02-29"}))
        .otherwise(pl.col("reference_date")).alias("reference_date")).join(wanted.lazy(), on=KEYS + ["variable"], how="inner").collect().iter_rows(named=True)}
    by_company = {}
    for cid, co in pl.read_parquet(P.CONTROLS_V8, columns=["canonical_id", "company_id"]).filter(pl.col("canonical_id").is_in(list(orig))).iter_rows():
        by_company.setdefault(co, set()).add(cid)

    def cited(key):
        text = ((a_rows.get(key) or {}).get("calculation_json") or "") + b_text.get(key, "")
        return {orig[c] for c in by_company.get(key[0], ()) if c in text}

    def basis_cause(key):
        row = a_rows.get(key)
        if not row or not set(row["reasons"] or []) & BASIS:
            return set()
        text = row["calculation_json"] or ""
        return {c for k, cs in corrected_docs.items() if k.startswith(key[0] + "|") and k in text for c in cs}

    labels = []
    for r in variables.iter_rows(named=True):
        key = (r["company_id"], r["reference_date"], r["coluna"])
        found = causes.get(key)
        if found:
            labels.append("+".join(sorted(found)))
        elif by_obs.get(key[:2]):
            labels.append("derivada:" + "+".join(sorted(by_obs[key[:2]])))
        elif key[:2] == ("BR_CVM_024228", "2024-02-29"):
            labels.append("camil")
        elif basis_cause(key):
            labels.append("base_contabil:" + "+".join(sorted(basis_cause(key))))
        elif cited(key):
            labels.append("trilha_cita_corrigida:" + "+".join(sorted(cited(key))))
        else:
            labels.append("outra")
    variables = variables.with_columns(pl.Series("causa", labels, dtype=pl.String))
    # observations of old companies only in one side: causes from B's trail rows of that observation (or of the company)
    obs_b = (long_b.select(KEYS + ["calculation_warnings", "hypotheses_json", "calculation_json", "component_documents", "canonical_components"])
             .join(only_b.lazy(), on=KEYS, how="inner").collect())
    obs_cause = {}
    for r in obs_b.iter_rows(named=True):
        obs_cause.setdefault((r["company_id"], r["reference_date"]), set()).update(P.cause(r))
    added = [{**k, "causa": "+".join(sorted(obs_cause.get((k["company_id"], k["reference_date"])) or [])) or "sem_trilha"} for k in only_b.to_dicts()]
    removed = [{**k, "causa": "camil" if k["company_id"] == "BR_CVM_024228" else "sem_trilha"} for k in only_a.to_dicts()]
    variables.write_csv(HERE / f"diferencas_v12_v11_2_{run}.csv")
    new_cells = b_new.height * len([c for c in b.columns if c not in KEYS])
    return {"companhias_A": len(old), "companhias_B": b["company_id"].n_unique(), "companhias_novas": b_new["company_id"].n_unique(),
            "observacoes_companhias_novas": b_new.height, "celulas_companhia_nova": new_cells,
            "observacoes_removidas": removed, "observacoes_novas_de_antigas": added,
            "celulas_de_politica": table.height - variables.height, "celulas_de_variavel": variables.height,
            "por_causa": dict(Counter(labels).most_common()), "por_companhia": dict(Counter(variables["company_id"]).most_common(40)),
            "na_para_valor": variables.filter(pl.col("A").is_null() & pl.col("B").is_not_null()).height,
            "valor_para_na": variables.filter(pl.col("A").is_not_null() & pl.col("B").is_null()).height,
            "valor_alterado": variables.filter(pl.col("A").is_not_null() & pl.col("B").is_not_null()).height,
            "outras": variables.filter(pl.col("causa") == "outra").head(50).to_dicts()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("runs", nargs="*", default=["pit", "restated"])
    parser.add_argument("--b", type=Path, default=B_ROOT)
    args = parser.parse_args()
    target = HERE / "comparacao_v12_v11_2.json"
    record = json.loads(target.read_text("utf8")) if target.exists() else {}
    for run in args.runs:
        record[run] = explain(run, args.b)
        record[run]["b"] = str(args.b / run / "reintegrado")
    target.write_text(json.dumps(record, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps({r: {k: v for k, v in x.items() if k not in ("outras", "observacoes_novas_de_antigas", "observacoes_removidas", "por_companhia")}
                      for r, x in record.items()}, ensure_ascii=False, indent=1, default=str)[:6000])
    bad = {r: x["por_causa"].get("outra", 0) for r, x in record.items()}
    if any(bad.values()):
        raise SystemExit(f"diferenças sem causa: {bad}")


if __name__ == "__main__":
    main()
