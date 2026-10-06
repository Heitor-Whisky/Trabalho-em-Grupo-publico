"""Universo v11.2 (round16): a v11 mais a Smiles S.A. original (CVM 023140, tema E21).

Executar da raiz, depois do passo "fontes" de preparar_v11_2.py: python data/audits/v11_2_20261005/montar_universo_v11_2.py
Nada da v11, da aba de referência nem dos rounds anteriores é alterado: a pasta data/research/round16 acrescenta linhas.
Regra escrita aplicada à Smiles (a mesma da v11): pelo menos 5 anos com ITR e 5 com DFP originais entre 2011 e 2025, recontados aqui
sobre as linhas extraídas (data/research/round16/contabil_2011_2025), mais o lucro presente em cada documento contado (conta 3.11).
Saídas: selecao_v11_2.parquet (as 368 da v11 intactas mais a Smiles), universo_v11_2.parquet (esquema do universo v11 mais new_v11_2),
companies_reference_v11_2.parquet (o round5 mais o registro da 023140, em memória no passo "fontes" e gravado aqui) e motivos_v11_2.csv.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = ROOT / "data/research/round16"
R15 = ROOT / "data/research/round15"
FOLDER = O / "contabil_2011_2025/accounting_released"
SMILES = "BR_CVM_023140"
TEMPLATE = "BR_CVM_024252"
LIMIT = "filing_date_from_stored_CVM_metadata_not_reference_date; no_intraday_timestamp; no_missing_versions_reconstruction"
E21 = ROOT / "data/audits/revisao_v11_2_20261005/evidencias/E21_smiles_sa"


def recount():
    rows = pl.concat([pl.read_parquet(p, columns=["company_id", "document_type", "reference_date", "document_id", "account_code", "analytic_value", "filing_version"])
                      for p in sorted(FOLDER.glob("*.parquet"))]).filter(pl.col("company_id") == SMILES)
    docs = rows.select("document_type", "reference_date", "document_id", "filing_version").unique()
    profit = rows.filter(pl.col("account_code").str.starts_with("3.11") & pl.col("analytic_value").is_not_null()).select("document_type", "reference_date").unique()
    years = lambda kind: sorted({str(d)[:4] for d in profit.filter(pl.col("document_type") == kind)["reference_date"].to_list() if 2011 <= int(str(d)[:4]) <= 2025})
    return years("ITR"), years("DFP"), docs.select("reference_date").n_unique(), docs.height


def main():
    O.mkdir(parents=True, exist_ok=True)
    itr, dfp, periods, documents = recount()
    if len(itr) < 5 or len(dfp) < 5:
        raise SystemExit(f"a Smiles não passa na regra escrita (5 anos de ITR e de DFP com lucro): ITR {itr}, DFP {dfp}")
    selection = pl.read_parquet(R15 / "selecao_v11.parquet")
    universe = pl.read_parquet(R15 / "universo_v11.parquet")
    reference = pl.read_parquet(ROOT / "data/research/round5/companies_reference.parquet")
    if SMILES in selection["company_id"].to_list() or reference.filter(pl.col("internal_company_id") == SMILES).height:
        raise SystemExit("a Smiles S.A. já está na seleção ou na referência")
    name, cnpj, code = "SMILES S.A.", "15912764000120", "023140"
    row = dict(company_id=SMILES, external_company_id="CVM023140", name=name, itr_years=itr, dfp_years=dfp, minimum_history_met=True, company_identity="confirmed",
               instrument_identity="curated_interval_v11_2_e21", restricted_accounts_versions=0, price_coverage="within_declared_intervals",
               dated_original_periods=periods, original_periods=periods, disclosure_limit=LIMIT, included=True, reasons=["recovered_round16_original_issuer"],
               codigo_cvm=code, cnpj_digits=cnpj)
    sel = pl.concat([selection, pl.DataFrame([row], schema=selection.schema)]).sort("company_id")
    uni_row = {k: row[k] for k in universe.columns if k in row} | dict(
        review_class="emissor_original", review_decision="incluir", reliable_start=None, reliable_end=None, recovered=False, new_v11=False,
        review_round15=None, review_reason="Emissor original com registro próprio (CVM 023140, CNPJ 15.912.764/0001-20), distinto da Smiles Fidelidade (024252): "
                                           f"{len(itr)} anos de ITR e {len(dfp)} de DFP originais com lucro entre 2011 e 2025 (tema E21 da revisão v11.2).")
    uni = pl.concat([universe.with_columns(pl.lit(False).alias("new_v11_2")),
                     pl.DataFrame([uni_row | {"new_v11_2": True}], schema={**universe.schema, "new_v11_2": pl.Boolean})]).sort("company_id")
    template = reference.filter(pl.col("internal_company_id") == TEMPLATE).row(0, named=True)
    record = dict(template, cnpj="15.912.764/0001-20", cnpj_digits=cnpj, codigo_cvm=code, nome_empresarial=name, nome_anterior_cvm=None,
                  tickers_observados="SMLE3", quantidade_tickers=1, situacao_registro_cvm="Cancelada", external_company_id="CVM023140",
                  internal_company_id=SMILES, resolved_cvm_code=code, reference_row_id="v11_2_e21_" + code, reconciliation_rule="supplement_v11_2_e21",
                  reconciliation_status="confirmed", reconciliation_note="Complemento da revisão v11.2 (tema E21); a planilha de referência não foi editada",
                  selected=True, source_sheet="supplement_v11_2")
    identity = json.loads((E21 / "identidade.json").read_text("utf8")) if (E21 / "identidade.json").exists() else {}
    record.update({k: identity[k] for k in ("nome_empresarial", "setor_atividade_cvm", "data_registro_cvm") if k in identity})
    ref = pl.concat([reference, pl.DataFrame([record], schema=reference.schema)], how="vertical_relaxed")
    sel.write_parquet(O / "selecao_v11_2.parquet")
    uni.write_parquet(O / "universo_v11_2.parquet")
    ref.write_parquet(O / "companies_reference_v11_2.parquet")
    reasons = pl.DataFrame([dict(company_id=SMILES, name=name, motivo_original="fora da aba de referência (o SMLE3 estava ligado à Smiles Fidelidade, 024252)",
                                 motivo_v11_2=uni_row["review_reason"], itr_years=",".join(itr), dfp_years=",".join(dfp), periodos=periods, documentos=documents)])
    reasons.write_csv(O / "motivos_v11_2.csv")
    manifest = {"companhia": SMILES, "itr_anos": itr, "dfp_anos": dfp, "periodos": periods, "documentos": documents,
                "saidas": {p.name: compute_file_sha256(p) for p in [O / "selecao_v11_2.parquet", O / "universo_v11_2.parquet", O / "companies_reference_v11_2.parquet"]},
                "insumos": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [R15 / "selecao_v11.parquet", R15 / "universo_v11.parquet",
                                                                                         ROOT / "data/research/round5/companies_reference.parquet"]},
                "linhas": {"selecao": sel.height, "universo": uni.height, "referencia": ref.height}}
    (O / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(manifest, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
