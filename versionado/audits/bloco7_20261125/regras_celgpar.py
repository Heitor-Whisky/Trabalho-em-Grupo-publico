"""Regras de liquidação da Celgpar (021393) para o ITR 3T26 (doc 162684), iguais às que a v17 aprovou para o 1T26 e o 2T26 (158087 e 160580).

Desde 2026 a Celgpar segue o pronunciamento para entidades em liquidação: os quadros padrão do ITR vão zerados na coluna ÚLTIMO, com a justificativa
do item 35, e as demonstrações de liquidação ficam nas notas. A v17 marcou essas janelas como não reportadas (NA), pela decisão D4/D11: extinção real
fica, modelo zerado sai. Mesmo critério de data/audits/v17_20261030/curadoria/escopo/e13_montar.py: toda linha ÚLTIMO com valor zero do documento,
nas seis contas candidatas, cada canonical_id uma vez.

Controle: o mesmo critério aplicado ao 160580, com as entradas da rodada, tem de devolver exatamente as regras do catálogo v8 para ele.
Executar da raiz, depois de `atualizar preparar bloco7`: python data/audits/bloco7_20261125/regras_celgpar.py
Saída: data/live/regras_curadas.json (as regras da curadoria das atualizações vivas, fora do catálogo da v17).
"""
import json
from pathlib import Path

import polars as pl

from marketdata.services.accounting_controls import zero_window_rule

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
INPUTS = Path("C:/motor_execucoes/vivo_bloco7/insumos")
FILES = [INPUTS / f"{s}_candidate_accounts_v17{r}.parquet" for s in ("basic", "current", "legacy") for r in ("", "_reapresentado")]
CATALOG = ROOT / "data/audits/v17_20261030/documentary_control_rules_v8.json"
TARGET = ROOT / "data/live/regras_curadas.json"
COMPANY = "BR_CVM_021393"
RAD = "https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={}"
REVIEW = "2026-11-25"
COLS = ["canonical_id", "company_id", "document_id", "filing_version", "filing_date", "statement_type", "account_code", "consolidated", "start_date",
        "end_date", "exercise_order", "equity_column", "currency", "scale", "analytic_value"]


def zero_rows(document: str) -> list:
    parts = [pl.scan_parquet(f).filter((pl.col("company_id") == COMPANY) & (pl.col("document_id").cast(pl.String) == document)).select(COLS)
             .with_columns(pl.lit("reapresentado" not in f.name).alias("pit")).collect() for f in FILES]
    rows = pl.concat(parts).sort("pit", descending=True).unique("canonical_id", keep="first", maintain_order=True)
    return rows.filter((pl.col("exercise_order") == "ÚLTIMO") & (pl.col("analytic_value").cast(pl.Float64) == 0)).with_columns(pl.col("document_id").cast(pl.String)).to_dicts()


def rule(row: dict, sha: str, location: str) -> dict:
    evidence = dict(source_url=RAD.format(row["document_id"]), source_sha256=sha, source_location=location, evidence_available_date=str(row["filing_date"]), review_date=REVIEW)
    return zero_window_rule(row, evidence) | {"reason": "liquidation_statement_form_zero", "category": "documentary_scope_review"}


def main() -> None:
    catalog = [r for r in json.loads(CATALOG.read_text("utf8"))["rules"] if r["rule_id"].startswith("MECHANICAL_ZERO_WINDOW_160580_")]
    control = {r["rule_id"]: r["match"] for r in (rule(x, "", "") for x in zero_rows("160580"))}
    same = control == {r["rule_id"]: r["match"] for r in catalog}
    if not same:
        raise SystemExit(f"o critério não reproduz as regras da v17 para o 160580: {len(control)} contra {len(catalog)}")
    source = json.loads((HERE / "fontes/celgpar/fontes.json").read_text("utf8"))
    sha = next(e["sha256"] for e in source if e["documento"] == "162684")
    location = ("formulário zerado de entidade em liquidação; peças nas notas. Justificativa do item 35 do pronunciamento para entidades em liquidação "
                "(Resolução CVM 28/2021) nos quadros do ITR, a mesma do 158087 e do 160580; texto em data/audits/bloco7_20261125/fontes/celgpar/162684.txt")
    rules = [rule(x, sha, location) for x in zero_rows("162684")]
    if not rules or len({r["rule_id"] for r in rules}) != len(rules):
        raise SystemExit("regras vazias ou repetidas")
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    TARGET.write_text(json.dumps({"version": "live-curated-rules-20261125", "decisao": "pesquisador, 25/11/2026: Celgpar 3T26 como o 1T26 e o 2T26 (D4/D11 da v17)",
                                  "rules": sorted(rules, key=lambda r: r["rule_id"])}, ensure_ascii=False, indent=1), encoding="utf8")
    counts = pl.DataFrame([r["match"] for r in rules]).group_by("statement_type").len().sort("statement_type").to_dicts()
    print(json.dumps({"controle_160580": {"regras": len(control), "iguais_a_v17": same}, "regras_162684": len(rules), "por_demonstracao": counts}, ensure_ascii=False))


if __name__ == "__main__":
    main()
