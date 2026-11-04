"""Universo de 03/11/2026 (round20): o v16 (round19) mais a Brisanet Serviços de Telecomunicações (BR_CVM_027693), pela regra D1, decisão do
pesquisador de 02/11/2026 (PENDENCIAS_PROXIMA_VERSAO.md, §0j).

Executar da raiz: python data/research/round20/montar_universo_20261103.py

A Brisanet Participações (BR_CVM_026085, BRIT3) foi incorporada pela Brisanet Serviços de Telecomunicações: o cadastro da CVM cancela o registro
da 026085 em 04/12/2024 ("elisão por incorporação"), e a 027693, registrada em 05/11/2024, passa a negociar BRST3 em 05/12/2024. Pela regra D1,
como Ambev, AES Tietê e IMC, a sucessora com documentos e ações próprios entra como companhia nova a partir da estreia, sem herdar o histórico,
e cada emissor fica com o seu papel: BRIT3 com a 026085 até o último pregão, BRST3 com a 027693 desde o primeiro. Evidência local, sem internet:
- documentos da 027693 nos ZIPs: DFP 2023, entregue no registro, ITR 2024-06-30 e 2024-09-30 e DFP 2024 (data/research/round3/raw), ITR de 2025, DFP 2025 e ITR de 2026
  (data/raw/safras/20261102);
- papéis no COTAHIST: BRIT3 (BRBRITACNOR0) de 2021-07-29 a 2024-12-04 e BRST3 (BRBRSTACNOR9) de 2024-12-05 em diante, ambos no lote padrão.
A planilha de referência atribui BRIT3 e BRST3 à 026085, como fazia com a Ambev antes da D1. As janelas abaixo separam os dois; a renovação do
mercado (Bloco 8) é que passa a usá-las.
Saídas nesta pasta: selecao_20261103.parquet, universo_20261103.parquet (coluna new_20261103), companies_reference_20261103.parquet,
janelas_ticker_20261103.csv (as da v16 mais BRIT3 e BRST3) e manifest.json.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
ROUND19 = ROOT / "data/research/round19"
CAD = ROOT / "data/raw/cvm/cad/cad_cia_aberta.csv"
COMPANY, CODE, TEMPLATE = "BR_CVM_027693", "027693", "BR_CVM_026085"
ITR_YEARS, DFP_YEARS = ["2024", "2025", "2026"], ["2023", "2024", "2025"]
WINDOWS = [(TEMPLATE, "BRIT3", "BRBRITACNOR0", "2021-07-29", "2024-12-04"), (COMPANY, "BRST3", "BRBRSTACNOR9", "2024-12-05", None)]
LIMIT = "filing_date_from_stored_CVM_metadata_not_reference_date; no_intraday_timestamp; no_missing_versions_reconstruction"
SHEET = "supplement_20261103"
REASON = ("03/11/2026 (pesquisador, 02/11/2026, regra D1): Brisanet Serviços de Telecomunicações, sucessora da Brisanet Participações (026085), "
          "incorporada em 04/12/2024; DFP 2023 em diante e ITR 2024-06-30 em diante próprios; BRST3 desde 05/12/2024. Entra como companhia nova a "
          "partir da estreia, sem herdar o histórico da antecessora")
OUTPUTS = ("selecao_20261103.parquet", "universo_20261103.parquet", "companies_reference_20261103.parquet", "janelas_ticker_20261103.csv")


def cad_row():
    cad = pl.read_csv(CAD, separator=";", encoding="latin1", infer_schema_length=0).with_columns(pl.col("CD_CVM").str.zfill(6).alias("cd"))
    rows = cad.filter(pl.col("cd") == CODE).unique("cd", keep="last")
    if rows.height != 1:
        raise SystemExit(f"cadastro da CVM: {rows.height} linhas para {CODE}")
    return rows.row(0, named=True)


def main():
    c = cad_row()
    cnpj = "".join(ch for ch in c["CNPJ_CIA"] if ch.isdigit())
    if c["SIT"] != "ATIVO" or c["CATEG_REG"] != "Categoria A" or c["DT_REG"] != "2024-11-05":
        raise SystemExit(f"cadastro diferente do esperado: {c['SIT']}, {c['CATEG_REG']}, {c['DT_REG']}")
    selection = pl.read_parquet(ROUND19 / "selecao_v16.parquet")
    universe = pl.read_parquet(ROUND19 / "universo_v16.parquet")
    reference = pl.read_parquet(ROUND19 / "companies_reference_v16.parquet")
    if COMPANY in set(selection["company_id"]) | set(universe["company_id"]) | set(reference["internal_company_id"].drop_nulls()):
        raise SystemExit(f"{COMPANY} já está na seleção, no universo ou na referência")
    if TEMPLATE not in set(selection["company_id"]):
        raise SystemExit(f"a antecessora {TEMPLATE} não está na seleção")
    row = dict(company_id=COMPANY, external_company_id="CVM" + CODE, name=c["DENOM_SOCIAL"], itr_years=ITR_YEARS, dfp_years=DFP_YEARS,
               minimum_history_met=False, company_identity="confirmed", instrument_identity="curated_interval_20261103", restricted_accounts_versions=0,
               price_coverage="within_declared_intervals", dated_original_periods=len(ITR_YEARS) + len(DFP_YEARS),
               original_periods=len(ITR_YEARS) + len(DFP_YEARS), disclosure_limit=LIMIT, included=True,
               reasons=["new_20261103_d1_successor"], codigo_cvm=CODE, cnpj_digits=cnpj)
    uni_row = {k: row[k] for k in universe.columns if k in row} | dict(
        review_class="sucessora_d1_20261103", review_decision="incluir", review_reason=REASON, reliable_start=None, reliable_end=None,
        recovered=False, new_v11=False, review_round15=None, new_v11_2=False, new_v12=False, new_v16=False)
    template = reference.filter(pl.col("internal_company_id") == TEMPLATE).row(0, named=True)
    ref_row = dict(template, cnpj=c["CNPJ_CIA"], cnpj_digits=cnpj, codigo_cvm=CODE, nome_empresarial=c["DENOM_SOCIAL"], nome_anterior_cvm=None,
                   setor_atividade_cvm=c["SETOR_ATIV"], descricao_atividade=None, data_registro_cvm="2024-11-05T00:00:00",
                   primeiro_pregao_observado="2024-12-05T00:00:00", ultimo_pregao_observado=None, tickers_observados="BRST3", quantidade_tickers=1,
                   itr_primeiro_ano=2024, itr_ultimo_ano=2026, itr_anos_com_dados=3, dfp_primeiro_ano=2023, dfp_ultimo_ano=2025, dfp_anos_com_dados=3,
                   situacao_registro_cvm="Ativo", external_company_id="CVM" + CODE, internal_company_id=COMPANY, resolved_cvm_code=CODE,
                   reference_row_id="20261103_brisanet_" + CODE, reconciliation_rule=SHEET, reconciliation_status="confirmed",
                   reconciliation_note="Complemento de 03/11/2026 (sucessora da Brisanet, regra D1); a planilha de referência não foi editada",
                   selected=True, source_sheet=SHEET, source_row=None, original_json=None, motivo_exclusao=None, status_elegibilidade="incluida",
                   incluir_amostra_principal=True)
    sel = pl.concat([selection, pl.DataFrame([row], schema=selection.schema)]).sort("company_id")
    uni = pl.concat([universe.with_columns(pl.lit(False).alias("new_20261103")),
                     pl.DataFrame([uni_row | {"new_20261103": True}], schema={**universe.schema, "new_20261103": pl.Boolean})]).sort("company_id")
    ref = pl.concat([reference, pl.DataFrame([ref_row], schema=reference.schema)], how="vertical_relaxed")
    windows = pl.concat([pl.read_csv(ROUND19 / "janelas_ticker_v16.csv", infer_schema_length=0),
                         pl.DataFrame(WINDOWS, schema=["company_id", "ticker", "isin", "valid_from", "valid_to"], orient="row")])
    unchanged = (sel.filter(pl.col("company_id") != COMPANY).equals(selection.sort("company_id"))
                 and uni.filter(pl.col("company_id") != COMPANY).drop("new_20261103").equals(universe.sort("company_id"))
                 and ref.head(reference.height).equals(reference))
    if not unchanged:
        raise SystemExit("as linhas da v16 mudaram")
    for name, frame in zip(OUTPUTS[:3], (sel, uni, ref)):
        frame.write_parquet(HERE / name)
    windows.write_csv(HERE / OUTPUTS[3])
    manifest = {"linhas": {"selecao": sel.height, "universo": uni.height, "referencia": ref.height, "janelas": windows.height},
                "nova": COMPANY, "linhas_da_v16_iguais": unchanged, "janelas": [dict(zip(["company_id", "ticker", "isin", "valid_from", "valid_to"], w)) for w in WINDOWS],
                "saidas": {name: compute_file_sha256(HERE / name) for name in OUTPUTS},
                "insumos": {p.relative_to(ROOT).as_posix(): compute_file_sha256(p) for p in [ROUND19 / "selecao_v16.parquet", ROUND19 / "universo_v16.parquet",
                                                                                           ROUND19 / "companies_reference_v16.parquet", ROUND19 / "janelas_ticker_v16.csv", CAD]}}
    (HERE / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({k: v for k, v in manifest.items() if k not in ("saidas", "insumos")}, ensure_ascii=False))


if __name__ == "__main__":
    main()
