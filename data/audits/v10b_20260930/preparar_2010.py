"""v10b: acrescenta o DFP 2010 aos insumos congelados, sem editar os anteriores.

Executar da raiz: python data/audits/v10b_20260930/preparar_2010.py

Mesmo parser, identidade histórica e tratamento contábil do round5; mesmas
projeções de contas das etapas (``prepare()`` de cada serviço) e mesmos
controles contábeis automáticos. Saídas novas: data/research/round12 e, nesta
pasta, caches por etapa, documentos e controles v10b (originais + 2010).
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
ZIP = ROOT / "data/raw/cvm/dfp/dfp_cia_aberta_2010.zip"
ZIP_SHA = "c6a9c95c2510e8a71bb583084492e9c52c3f423a3be56f1c5d2dd4f6960677ff"
POLICY = json.loads((ROOT / "data/research/round5/research_policy_v1.json").read_text(encoding="utf8"))
ROUND5, ROUND12 = ROOT / "data/research/round5", ROOT / "data/research/round12"
V10A = ROOT / "data/audits/v10a_20260929"
RUN = json.loads((V10A / "run_completo.json").read_text(encoding="utf8"))
ACTIVE = V10A / "completo/regeneracao"
SELECTION = pl.read_parquet(ROOT / RUN["selection"])["company_id"].to_list()


def parse():
    assert compute_file_sha256(ZIP) == ZIP_SHA, "DFP 2010 alterado"
    svc = ReferenceService()
    try:
        ref = svc.load(ROOT / POLICY["reference"], historical_path=ROOT / POLICY["historical_identifiers"])
    finally:
        svc.md.close()
    ids = sorted({x["codigo_cvm"] for x in bindings(ref)})
    df = FinancialStatementsParser().parse(ZIP, company_cvm_codes=ids, start_reference_date="2010-01-01", end_reference_date="2010-12-31")
    expected = {x["resolved_cvm_code"]: x["cnpj_digits"] for x in ref["Empresas"] if x["selected"] and x.get("resolved_cvm_code")}
    if any(expected.get(c) and n != expected[c] for c, n in df.select("cd_cvm", "cnpj").unique().iter_rows()):
        raise ValueError("Identidade CVM/CNPJ divergente")
    df = apply_identity(df, ref).with_columns(pl.lit("DFP").alias("document_type"), pl.lit(2010).alias("source_archive_year"),
                                            pl.lit("all").alias("export_version_mode"))
    canonical = AccountingTreatment().transform(df)["canonical"]
    return canonical.filter(pl.col("company_id").is_in(SELECTION))


def main():
    released = parse()
    (ROUND12 / "accounting_released").mkdir(parents=True, exist_ok=True)
    atomic_write_parquet(ROUND12 / "accounting_released/dfp_2010.parquet", released)
    for name in ["included_companies.parquet", "delivery_manifest.json"]:
        shutil.copyfile(ROUND5 / name, ROUND12 / name)
    (ROUND12 / "LEIA_ME.md").write_text("DFP 2010 (dados abertos CVM, sha256 " + ZIP_SHA + ") tratado com o parser, a identidade "
        "histórica e o AccountingTreatment do round5; somente as 277 companhias do painel. Gerado por "
        "data/audits/v10b_20260930/preparar_2010.py. Não substitui o round5.\n", encoding="utf8")
    print("2010:", released.height, "linhas,", released["company_id"].n_unique(), "companhias", flush=True)
    receipt = {"zip_sha256": ZIP_SHA, "released_rows": released.height, "companies": released["company_id"].n_unique(), "stages": {}}
    documents_2010 = None
    for stage in RUN["stages"]:
        cfg = json.loads((ACTIVE / f"{stage['name']}_config.json").read_text(encoding="utf8"))
        cfg.pop("preserve_from", None)
        cfg.update(input=str(ROUND12), output=str(OUT / "projecao_2010" / stage["name"]))
        tmp = OUT / "projecao_2010" / f"{stage['name']}_config.json"
        tmp.parent.mkdir(parents=True, exist_ok=True)
        tmp.write_text(json.dumps(cfg, ensure_ascii=False), encoding="utf8")
        service = ENGINES[stage["engine"]](tmp)
        cache, docs = service.prepare()
        if stage["engine"] == "basic":
            documents_2010 = docs
        old = pl.read_parquet(stage["accounts"])
        merged = pl.concat([old, cache.select(old.columns)], how="vertical_relaxed")
        if merged["canonical_id"].is_duplicated().any():
            raise ValueError("canonical_id repetido ao anexar 2010: " + stage["name"])
        target = OUT / f"{stage['name']}_candidate_accounts_v10b.parquet"
        atomic_write_parquet(target, merged)
        receipt["stages"][stage["name"]] = {"original_rows": old.height, "added_2010": cache.height, "sha256": compute_file_sha256(target)}
        print(stage["name"], "+", cache.height, flush=True)
    documents = pl.read_parquet(ROOT / RUN["documents"])
    documents_2010 = documents_2010.select(documents.columns).cast(documents.schema)
    merged_docs = pl.concat([documents, documents_2010]).sort("company_id", "reference_date", "filing_version")
    if merged_docs["document_key"].is_duplicated().any():
        raise ValueError("Documento repetido ao anexar 2010")
    atomic_write_parquet(OUT / "documents_v10b.parquet", merged_docs)
    receipt["documents_added"] = documents_2010.height
    # Automatic accounting identities for the 2010 rows (same catalog and tolerance policy).
    basic_cfg = json.loads((ACTIVE / "basic_config.json").read_text(encoding="utf8"))
    controls_old = pl.read_parquet(basic_cfg["account_controls"])
    catalog_path = ROOT / "data/audits/heranca_escopo_final_B_20260926/documentary_control_rules_v2.json"
    catalog = json.loads(catalog_path.read_text(encoding="utf8"))
    policy = {"precision_evidence": basic_cfg.get("precision_evidence", {}),
              "comparison_allowance": json.loads(Path(RUN["comparability_policy"]).read_text(encoding="utf8"))["comparison_allowance"]}
    codes = {c for terms in EQUATIONS.values() for _, c, _ in terms} | {"1.01", "1.02", "1.01.01", "1.01.02"}
    treated = AccountingControls(catalog, policy).transform(released.filter(pl.col("account_code").is_in(sorted(codes))))["accounts"]
    added = treated.select(controls_old.columns)
    controls = pl.concat([controls_old, added]).sort("canonical_id")
    if controls["canonical_id"].is_duplicated().any():
        raise ValueError("Controle repetido ao anexar 2010")
    atomic_write_parquet(OUT / "account_controls_reviewed_v3.parquet", controls)
    changed = treated.filter((pl.col("quality_status") != pl.col("raw_quality_status")) | (pl.col("analytic_value") != pl.col("raw_analytic_value")).fill_null(False))
    receipt.update(controls_added=added.height, controls_changed_2010=changed.height,
                   controls_changed_statuses=changed.group_by("quality_status").len().to_dicts())
    (OUT / "preparacao_2010.json").write_text(json.dumps(receipt, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in receipt.items() if k != "stages"}, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
