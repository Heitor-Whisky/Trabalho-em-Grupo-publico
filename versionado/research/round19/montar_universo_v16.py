"""Universo v16 (round19): o v12 (round17) mais a Rumo Logística (BR_CVM_023450), decisão do pesquisador de 28/10/2026 (plano v16).

Executar da raiz: python data/research/round19/montar_universo_v16.py

A Rumo Logística Operadora Multimodal S.A. absorveu a ALL (BR_CVM_017450, depois Rumo S.A.) por incorporação de ações em 01/04/2015 e
foi incorporada por ela no fim de 2016 (cadastro da CVM: cancelada em 19/12/2016, "elisão por incorporação"). Ela não estava na aba de
referência nem na seleção: entra como emissora antecessora, no molde das antecessoras D1 da v12 (montar_universo_v12.py), com o
registro a partir do cadastro da CVM e a linha da Rumo S.A. como modelo. Evidência local, sem internet:
- documentos originais (versão 1) nas ZIPs anuais: DFP 2013, 2014 e 2015; ITR dos três primeiros trimestres de 2014, 2015 e 2016;
- papel: RUMO3 (ISIN BRRUMOACNOR3), de 01/04/2015 a 10/03/2017 na COTAHIST (o trecho RUMO3 da série RAIL3.B3 da B3). A janela vai
  até o último pregão do ISIN, como as janelas D1 da v12 (AMBV3, IMCH3); o cancelamento do registro (19/12/2016) fica como limite.
Saídas nesta pasta: selecao_v16.parquet, universo_v16.parquet (coluna new_v16), companies_reference_v16.parquet,
janelas_ticker_v16.csv (as da v12 mais a RUMO3) e manifest.json.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
ROUND17 = ROOT / "data/research/round17"
CAD = ROOT / "data/raw/cvm/cad/cad_cia_aberta.csv"
COMPANY, CODE, TEMPLATE = "BR_CVM_023450", "023450", "BR_CVM_017450"
ITR_YEARS, DFP_YEARS = ["2014", "2015", "2016"], ["2013", "2014", "2015"]
WINDOW = (COMPANY, "RUMO3", "BRRUMOACNOR3", "2015-04-01", "2017-03-10")
LIMIT = "filing_date_from_stored_CVM_metadata_not_reference_date; no_intraday_timestamp; no_missing_versions_reconstruction"
REASON = ("v16 (pesquisador, 28/10/2026): Rumo Logística, antecessora da Rumo S.A.; DFP 2013-2015 e ITR 2014-2016 próprios; RUMO3 de "
          "01/04/2015 a 10/03/2017 (último pregão do ISIN). Limite: registro cancelado na CVM em 19/12/2016 (elisão por incorporação), "
          "antes do último pregão. Conversão RUMO3 -> RAIL3 de 1 para 1 documentada no IPE da CVM (Fase 4, sucessao_rumo3_rail3.json): "
          "emenda só nos betas da Rumo S.A. (signal_previous_selection_predecessors), não nas janelas de liquidez")


def cad_row():
    cad = pl.read_csv(CAD, separator=";", encoding="latin1", infer_schema_length=0).with_columns(pl.col("CD_CVM").str.zfill(6).alias("cd"))
    rows = cad.filter(pl.col("cd") == CODE).unique("cd", keep="last")
    if rows.height != 1:
        raise SystemExit(f"cadastro da CVM: {rows.height} linhas para {CODE}")
    return rows.row(0, named=True)


def main():
    c = cad_row()
    cnpj = "".join(ch for ch in c["CNPJ_CIA"] if ch.isdigit())
    if c["SIT"] != "CANCELADA" or c["CATEG_REG"] != "Categoria A":
        raise SystemExit(f"cadastro diferente do esperado: {c['SIT']}, {c['CATEG_REG']}")
    selection = pl.read_parquet(ROUND17 / "selecao_v12.parquet")
    universe = pl.read_parquet(ROUND17 / "universo_v12.parquet")
    reference = pl.read_parquet(ROUND17 / "companies_reference_v12.parquet")
    if COMPANY in set(selection["company_id"]) | set(universe["company_id"]) | set(reference["internal_company_id"].drop_nulls()):
        raise SystemExit(f"{COMPANY} já está na seleção, no universo ou na referência")
    row = dict(company_id=COMPANY, external_company_id="CVM" + CODE, name=c["DENOM_SOCIAL"], itr_years=ITR_YEARS, dfp_years=DFP_YEARS,
               minimum_history_met=False, company_identity="confirmed", instrument_identity="curated_interval_v16", restricted_accounts_versions=0,
               price_coverage="within_declared_intervals", dated_original_periods=len(ITR_YEARS) + len(DFP_YEARS),
               original_periods=len(ITR_YEARS) + len(DFP_YEARS), disclosure_limit=LIMIT, included=True,
               reasons=["new_v16_predecessor_issuer"], codigo_cvm=CODE, cnpj_digits=cnpj)
    uni_row = {k: row[k] for k in universe.columns if k in row} | dict(
        review_class="emissor_antecessor_v16", review_decision="incluir", review_reason=REASON, reliable_start=None, reliable_end=None,
        recovered=False, new_v11=False, review_round15=None, new_v11_2=False, new_v12=False)
    template = reference.filter(pl.col("internal_company_id") == TEMPLATE).row(0, named=True)
    ref_row = dict(template, cnpj=c["CNPJ_CIA"], cnpj_digits=cnpj, codigo_cvm=CODE, nome_empresarial=c["DENOM_SOCIAL"], nome_anterior_cvm=None,
                   tickers_observados=WINDOW[1], quantidade_tickers=1, situacao_registro_cvm="Cancelada", external_company_id="CVM" + CODE,
                   internal_company_id=COMPANY, resolved_cvm_code=CODE, reference_row_id="v16_rumo_" + CODE, reconciliation_rule="supplement_v16",
                   reconciliation_status="confirmed", reconciliation_note="Complemento da v16 (Rumo Logística); a planilha de referência não foi editada",
                   selected=True, source_sheet="supplement_v16", motivo_exclusao=None)
    sel = pl.concat([selection, pl.DataFrame([row], schema=selection.schema)]).sort("company_id")
    uni = pl.concat([universe.with_columns(pl.lit(False).alias("new_v16")),
                     pl.DataFrame([uni_row | {"new_v16": True}], schema={**universe.schema, "new_v16": pl.Boolean})]).sort("company_id")
    ref = pl.concat([reference, pl.DataFrame([ref_row], schema=reference.schema)], how="vertical_relaxed")
    windows = pl.concat([pl.read_csv(ROUND17 / "janelas_ticker_v12.csv", infer_schema_length=0),
                         pl.DataFrame([WINDOW], schema=["company_id", "ticker", "isin", "valid_from", "valid_to"], orient="row")])
    for name, frame in (("selecao_v16", sel), ("universo_v16", uni), ("companies_reference_v16", ref)):
        frame.write_parquet(HERE / f"{name}.parquet")
    windows.write_csv(HERE / "janelas_ticker_v16.csv")
    unchanged = (sel.filter(pl.col("company_id") != COMPANY).equals(selection.sort("company_id"))
                 and uni.filter(pl.col("company_id") != COMPANY).drop("new_v16").equals(universe.sort("company_id"))
                 and ref.head(reference.height).equals(reference))
    if not unchanged:
        raise SystemExit("as linhas da v12 mudaram")
    outputs = [HERE / f for f in ("selecao_v16.parquet", "universo_v16.parquet", "companies_reference_v16.parquet", "janelas_ticker_v16.csv")]
    manifest = {"linhas": {"selecao": sel.height, "universo": uni.height, "referencia": ref.height, "janelas": windows.height},
                "nova": COMPANY, "linhas_da_v12_iguais": unchanged, "janela": dict(zip(["company_id", "ticker", "isin", "valid_from", "valid_to"], WINDOW)),
                "saidas": {p.name: compute_file_sha256(p) for p in outputs},
                "insumos": {str(p.relative_to(ROOT)): compute_file_sha256(p) for p in [ROUND17 / "selecao_v12.parquet", ROUND17 / "universo_v12.parquet",
                                                                                       ROUND17 / "companies_reference_v12.parquet", ROUND17 / "janelas_ticker_v12.csv", CAD]}}
    (HERE / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({k: v for k, v in manifest.items() if k not in ("saidas", "insumos")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
