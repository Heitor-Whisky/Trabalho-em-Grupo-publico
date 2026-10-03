"""v10f: acrescenta o ITR 2026 aos insumos congelados, sem editar os anteriores (mesmo método da v10b com o DFP 2010).

Executar da raiz: python data/audits/v10f_20261002/preparar_2026.py

- Mesmo parser, identidade histórica e tratamento contábil do round5, aplicados ao ITR 2026
  (sha256 fixado) -> data/research/round13 (só as 277 companhias).
- Projeção de contas de cada etapa com as configurações v10d (`prepare()` do serviço) e anexação às
  contas usadas pela v10d; documentos e controles contábeis automáticos anexados aos da v10b.
- Configurações novas das etapas e das rodadas (PIT, reapresentada e ICPC 09) apontando para os anexos.
Saídas nesta pasta: *_candidate_accounts_v10f.parquet, documents_v10f.parquet,
account_controls_reviewed_v4.parquet, *_config_v10f.json, run_*.json e preparacao_2026.json.
"""
import json
import shutil
from pathlib import Path

import polars as pl

from marketdata.services.accounting_controls import AccountingControls, EQUATIONS
from marketdata.services.accounting_treatment import AccountingTreatment
from marketdata.services.derived_regeneration import ENGINES
from marketdata.services.historical_identity import apply as apply_identity, bindings
from marketdata.services.reference_service import ReferenceService
from marketdata.sources.cvm.parser_statements import FinancialStatementsParser
from marketdata.utils.files import atomic_write_parquet, compute_file_sha256

ROOT = Path.cwd()
OUT = Path(__file__).resolve().parent
ZIP = ROOT / "data/raw/cvm/itr/itr_cia_aberta_2026.zip"
ZIP_SHA = "8d055a5ab316a47dba67d306ab4742b643810b14beb783192c3ed5edb329c23b"
POLICY = json.loads((ROOT / "data/research/round5/research_policy_v1.json").read_text(encoding="utf8"))
ROUND5, ROUND13 = ROOT / "data/research/round5", ROOT / "data/research/round13"
V10D, V10B, V10C = ROOT / "data/audits/v10d_20261001", ROOT / "data/audits/v10b_20260930", ROOT / "data/audits/v10c_20261001"
RUN = json.loads((V10D / "run_pit_completo.json").read_text(encoding="utf8"))
RESTATED = json.loads((V10D / "run_restated_completo.json").read_text(encoding="utf8"))
SELECTION = pl.read_parquet(ROOT / RUN["selection"])["company_id"].to_list()


def parse():
    assert compute_file_sha256(ZIP) == ZIP_SHA, "ITR 2026 alterado"
    svc = ReferenceService()
    try:
        ref = svc.load(ROOT / POLICY["reference"], historical_path=ROOT / POLICY["historical_identifiers"])
    finally:
        svc.md.close()
    ids = sorted({x["codigo_cvm"] for x in bindings(ref)})
    df = FinancialStatementsParser().parse(ZIP, company_cvm_codes=ids, start_reference_date="2026-01-01", end_reference_date="2026-12-31")
    expected = {x["resolved_cvm_code"]: x["cnpj_digits"] for x in ref["Empresas"] if x["selected"] and x.get("resolved_cvm_code")}
    if any(expected.get(c) and n != expected[c] for c, n in df.select("cd_cvm", "cnpj").unique().iter_rows()):
        raise ValueError("Identidade CVM/CNPJ divergente")
    df = apply_identity(df, ref).with_columns(pl.lit("ITR").alias("document_type"), pl.lit(2026).alias("source_archive_year"),
                                            pl.lit("all").alias("export_version_mode"))
    canonical = AccountingTreatment().transform(df)["canonical"]
    return canonical.filter(pl.col("company_id").is_in(SELECTION))


def rewrite(cfg, replacements):
    """Replace input paths (exact string values) in a config, recursively."""
    if isinstance(cfg, dict):
        return {k: rewrite(v, replacements) for k, v in cfg.items()}
    if isinstance(cfg, list):
        return [rewrite(v, replacements) for v in cfg]
    return replacements.get(cfg, cfg) if isinstance(cfg, str) else cfg


def main():
    released = parse()
    (ROUND13 / "accounting_released").mkdir(parents=True, exist_ok=True)
    atomic_write_parquet(ROUND13 / "accounting_released/itr_2026.parquet", released)
    for name in ["included_companies.parquet", "delivery_manifest.json"]:
        shutil.copyfile(ROUND5 / name, ROUND13 / name)
    (ROUND13 / "LEIA_ME.md").write_text("ITR 2026 (dados abertos CVM, baixado em 02/10/2026, sha256 " + ZIP_SHA + ") tratado com o parser, a "
        "identidade histórica e o AccountingTreatment do round5; somente as 277 companhias do painel. Gerado por "
        "data/audits/v10f_20261002/preparar_2026.py. Não substitui o round5.\n", encoding="utf8")
    print("2026:", released.height, "linhas,", released["company_id"].n_unique(), "companhias, referências",
          sorted(released["reference_date"].cast(pl.String).unique().to_list()), flush=True)
    receipt = {"zip_sha256": ZIP_SHA, "released_rows": released.height, "companies": released["company_id"].n_unique(), "stages": {}}
    documents_2026, accounts = None, {}
    for stage in RUN["stages"]:
        cfg = json.loads(Path(stage["config"]).read_text(encoding="utf8"))
        cfg.pop("preserve_from", None)
        cfg.update(input=str(ROUND13), output=str(OUT / "projecao_2026" / stage["name"]))
        tmp = OUT / "projecao_2026" / f"{stage['name']}_config.json"
        tmp.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf8")
        cache, docs = ENGINES[stage["engine"]](tmp).prepare()
        if stage["engine"] == "basic":
            documents_2026 = docs
        old = pl.read_parquet(stage["accounts"])
        merged = pl.concat([old, cache.select(old.columns)], how="vertical_relaxed")
        if merged["canonical_id"].is_duplicated().any():
            raise ValueError("canonical_id repetido ao anexar 2026: " + stage["name"])
        target = OUT / f"{stage['name']}_candidate_accounts_v10f.parquet"
        atomic_write_parquet(target, merged)
        accounts[stage["accounts"]] = str(target)
        receipt["stages"][stage["name"]] = {"original_rows": old.height, "added_2026": cache.height, "sha256": compute_file_sha256(target)}
        print(stage["name"], "+", cache.height, flush=True)
    documents = pl.read_parquet(RUN["documents"])
    documents_2026 = documents_2026.select(documents.columns).cast(documents.schema)
    merged_docs = pl.concat([documents, documents_2026]).sort("company_id", "reference_date", "filing_version")
    if merged_docs["document_key"].is_duplicated().any():
        raise ValueError("Documento repetido ao anexar 2026")
    docs_path = OUT / "documents_v10f.parquet"
    atomic_write_parquet(docs_path, merged_docs)
    receipt.update(documents_added=documents_2026.height, documents_max_filing_date=str(merged_docs["filing_date"].max()),
                   documents_2026_references=sorted(documents_2026["reference_date"].cast(pl.String).unique().to_list()))
    # Automatic accounting identities for the 2026 rows (same catalog and tolerance policy).
    basic_cfg = json.loads(Path(RUN["stages"][0]["config"]).read_text(encoding="utf8"))
    controls_old = pl.read_parquet(basic_cfg["account_controls"])
    catalog = json.loads((ROOT / "data/audits/heranca_escopo_final_B_20260926/documentary_control_rules_v2.json").read_text(encoding="utf8"))
    policy = {"precision_evidence": basic_cfg.get("precision_evidence", {}),
              "comparison_allowance": json.loads(Path(RUN["comparability_policy"]).read_text(encoding="utf8"))["comparison_allowance"]}
    codes = {c for terms in EQUATIONS.values() for _, c, _ in terms} | {"1.01", "1.02", "1.01.01", "1.01.02"}
    treated = AccountingControls(catalog, policy).transform(released.filter(pl.col("account_code").is_in(sorted(codes))))["accounts"]
    added = treated.select(controls_old.columns)
    controls = pl.concat([controls_old, added]).sort("canonical_id")
    if controls["canonical_id"].is_duplicated().any():
        raise ValueError("Controle repetido ao anexar 2026")
    controls_path = OUT / "account_controls_reviewed_v4.parquet"
    atomic_write_parquet(controls_path, controls)
    changed = treated.filter((pl.col("quality_status") != pl.col("raw_quality_status")) | (pl.col("analytic_value") != pl.col("raw_analytic_value")).fill_null(False))
    receipt.update(controls_added=added.height, controls_changed_2026=changed.height,
                   controls_changed_statuses=changed.group_by("quality_status").len().to_dicts())
    # New stage and run configurations: same as v10d, pointing to the appended inputs.
    replacements = {RUN["documents"]: str(docs_path), basic_cfg["account_controls"]: str(controls_path), **accounts}
    configs = {}
    for stage in RUN["stages"]:
        cfg = rewrite(json.loads(Path(stage["config"]).read_text(encoding="utf8")), replacements)
        target = OUT / f"{stage['name']}_config_v10f.json"
        target.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
        configs[stage["config"]] = str(target)
    replacements |= configs
    for name, run, scope in [("pit_completo", RUN, None), ("restated_completo", RESTATED, None)]:
        cfg = rewrite(run, replacements) | {"output": str(OUT / name / "regeneracao")}
        if name.startswith("restated"):
            cfg["snapshot_cutoff"] = str(merged_docs["filing_date"].max())[:10]
        (OUT / f"run_{name}.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
    icpc = json.loads((V10C / "run_icpc09_completo.json").read_text(encoding="utf8"))
    icpc = rewrite(icpc, replacements) | {"output": str(OUT / "icpc09_completo" / "regeneracao")}
    (OUT / "run_icpc09_completo.json").write_text(json.dumps(icpc, ensure_ascii=False, indent=2), encoding="utf8")
    receipt["configs"] = {Path(k).name: Path(v).name for k, v in replacements.items()}
    (OUT / "preparacao_2026.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in receipt.items() if k not in ("stages", "configs")}, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
