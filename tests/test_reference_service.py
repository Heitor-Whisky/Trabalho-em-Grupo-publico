"""Small synthetic reference fixtures; never embed the research universe."""
from datetime import datetime
import io
import json
import openpyxl
import polars as pl
import pytest
from marketdata.services.reference_service import ReferenceService, boolean, iso_date
from marketdata.services.export_service import ExportService


def workbook(tmp_path, companies=None, instruments=None, events=None, links=None, extras=None):
    companies = companies if companies is not None else [dict(company_id="external-A", codigo_cvm="009512", cnpj_digits="33000167000101", incluir_amostra_principal=True)]
    instruments = instruments if instruments is not None else [dict(company_id="external-A", ticker="PETR4", isin="BRPETRACNPR6", primeiro_pregao="2023-01-01", ultimo_pregao="2023-12-31", incluir_amostra_principal=True)]
    events = events if events is not None else []
    w = openpyxl.Workbook(); w.remove(w.active)
    for name, rows in (("Empresas", companies), ("Tickers", instruments), ("Eventos", events)):
        s = w.create_sheet(name)
        headers = list(dict.fromkeys(k for r in rows for k in r)) if rows else ["event_id"]
        s.append(headers)
        for row in rows:
            s.append([row.get(k) for k in headers])
    extra_sheets = dict(extras or {})
    if links is not None:
        extra_sheets["Vinculos_Eventos"] = links
    for name, rows in extra_sheets.items():
        s = w.create_sheet(name)
        headers = list(dict.fromkeys(k for r in rows for k in r))
        s.append(headers)
        for row in rows:
            s.append([row.get(k) for k in headers])
    path = tmp_path / "arbitrary.xlsx"; w.save(path); w.close()
    return path


def test_text_and_id_mapping(md, tmp_path):
    r = ReferenceService(md).load(workbook(tmp_path))
    a = r["Empresas"][0]
    assert a["codigo_cvm"] == "009512" and a["cnpj_digits"] == "33000167000101"
    assert a["external_company_id"] == "external-A"
    assert a["internal_company_id"] == "BR_CVM_009512"
    assert json.loads(a["original_json"])["company_id"] == "external-A"


@pytest.mark.parametrize("value,expected", [(False,False),("FALSE",False),("0",False),("TRUE",True),(1,True),(None,False)])
def test_booleans(value, expected):
    assert boolean(value) is expected


def test_invalid_boolean_and_dates():
    with pytest.raises(ValueError): boolean("qualquer texto")
    assert iso_date(datetime(2020,1,2)) == "2020-01-02"
    assert iso_date("02/01/2020") == "2020-01-02"
    assert iso_date(None) is None
    with pytest.raises(ValueError): iso_date("2020-99-01")


def test_required_columns(md, tmp_path):
    p=workbook(tmp_path, companies=[{"company_id":"x"}])
    with pytest.raises(ValueError,match="Empresas: colunas obrigatórias"):
        ReferenceService(md).load(p)


def test_repeat_import_is_content_addressed(md, tmp_path):
    p=workbook(tmp_path); s=ReferenceService(md)
    a,b=s.load(p),s.load(p)
    assert a["manifest"]["reference_id"] == b["manifest"]["reference_id"]
    assert a["Tickers"][0]["reference_row_id"] == b["Tickers"][0]["reference_row_id"]
    assert len(a["Tickers"]) == len(b["Tickers"]) == 1


def test_official_id_conflict(md, tmp_path):
    p=md.config.storage.silver_dir/"companies.parquet"
    df=pl.read_parquet(p)
    other=df.head(1).with_columns(pl.lit("BR_CVM_000001").alias("company_id"),pl.lit("000001").alias("cd_cvm"),pl.lit("00000000000191").alias("cnpj"))
    pl.concat([df,other]).write_parquet(p)
    path=workbook(tmp_path, companies=[dict(company_id="x",codigo_cvm="009512",cnpj_digits="00000000000191",incluir_amostra_principal=True)])
    r=ReferenceService(md).load(path)
    assert r["Empresas"][0]["reconciliation_status"] == "conflict"
    assert r["Empresas"][0]["internal_company_id"] is None


def test_two_classes_never_multiply_statements_or_fundamentals(md):
    p=md.config.storage.silver_dir/"securities.parquet"; sec=pl.read_parquet(p)
    original=ExportService(md).export_statements_multi(["PETR4"])["DRE"]
    pl.concat([sec,sec.with_columns(pl.lit("PETR3").alias("ticker"))]).write_parquet(p)
    service=ExportService(md)
    assert len(service.export_statements_multi(["PETR3","PETR4"])["DRE"]) == len(original)
    assert len(service.export_panel_fundamentals(["PETR3","PETR4"])) == 1


def test_historical_ticker_and_observed_definition(md, tmp_path):
    rows=[dict(company_id="external-A",ticker=t,primeiro_pregao=s,ultimo_pregao=e,incluir_amostra_principal=True)
          for t,s,e in [("OLD3","2011-01-01","2019-01-01"),("PETR4","2019-01-02","2023-12-31")]]
    r=ReferenceService(md).load(workbook(tmp_path,instruments=rows))
    assert r["Tickers"][0]["reconciliation_status"] == "historical_complement"
    assert r["Tickers"][1]["reconciliation_status"] == "definition_difference"
    assert all(x["internal_company_id"] == "BR_CVM_009512" for x in r["Tickers"])


def test_ambiguous_overlapping_isins_are_blocked(md,tmp_path):
    rows=[dict(company_id="external-A",ticker="PETR4",isin=i,primeiro_pregao="2023-01-01",ultimo_pregao="2023-12-31",incluir_amostra_principal=True) for i in ["BRPETRACNPR6","BROTHER00001"]]
    s=ReferenceService(md); r=s.load(workbook(tmp_path,instruments=rows))
    assert all(x["reconciliation_status"] == "conflict" for x in r["Tickers"])
    assert s.extract_prices(r,"2023-01-01","2023-12-31").is_empty()


def test_excluded_counterparty_is_context_not_selection(md,tmp_path):
    companies=[dict(company_id=e,codigo_cvm=c,cnpj_digits=n,incluir_amostra_principal=b)
               for e,c,n,b in [("external-A","009512","33000167000101",True),("excluded","000001","00000000000191",False)]]
    events=[dict(event_id="event",company_ids_predecessores="excluded",company_ids_sucessores="external-A",quebra_contabil=True)]
    s=ReferenceService(md); r=s.load(workbook(tmp_path,companies=companies,events=events))
    assert len(r["Eventos"]) == 1
    assert r["Eventos"][0]["company_ids_predecessores"] == ["excluded"]
    assert s.plan(r,"2023-01-01","2023-12-31")["companies_selected"] == 1
    assert r["Eventos"][0]["reconciliation_status"] == "unresolved"


def test_legacy_event_dates_do_not_imply_termination(md,tmp_path):
    events=[dict(event_id="bad",company_ids_predecessores="external-A",tickers_predecessores="PETR4",
                 data_referencia_b3="2020-01-01",ultimo_pregao_predecessor="2023-12-31")]
    s=ReferenceService(md); r=s.load(workbook(tmp_path,events=events))
    assert r["Eventos"][0]["reconciliation_status"] == "unresolved"
    assert r["Eventos"][0]["link_coverage"] == "not_provided"
    assert not r["Eventos"][0]["instrument_reference_ids"]
    assert r["Tickers"][0]["reconciliation_status"] != "conflict"
    assert s.plan(r,"2023-01-01","2023-12-31")["companies_resolved"] == 1


def test_versions_and_cutoff_without_aliases(md):
    p=md.config.storage.silver_dir/"financial_statements.parquet"
    old=pl.read_parquet(p).with_columns(pl.lit(1).alias("filing_version"),pl.lit("2024-03-01").alias("filing_date"))
    new=old.with_columns(pl.lit(2).alias("filing_version"),pl.lit("2024-09-01").alias("filing_date"), (pl.col("value_normalized")+1).alias("value_normalized"))
    pl.concat([old,new]).write_parquet(p)
    svc=ExportService(md)
    assert len(svc.export_research_statements(version_mode="all")) == len(old)*2
    latest=svc.export_research_statements(version_mode="latest")
    assert latest["filing_version"].unique().to_list() == [2]
    cutoff=svc.export_research_statements(version_mode="as_of",as_of_date="2024-06-01")
    assert cutoff["filing_version"].unique().to_list() == [1]
    assert "ticker" not in cutoff.columns
    assert "export_version_mode" in cutoff.columns
    assert svc.export_research_statements([],version_mode="all").is_empty()


def test_export_bundle_and_local_price_interval(md,tmp_path):
    s=ReferenceService(md); r=s.load(workbook(tmp_path))
    tables=s.export(r,"2023-01-01","2023-12-31")
    assert {"Empresas","Instrumentos","Eventos","Demonstracoes","Reconciliacao","Manifesto","Cotacoes",
            "Vinculos_Eventos","Dicionario","Revisao","Fontes","Estatisticas_Intervalos"} == set(tables)
    for fmt in ("Parquet","CSV internacional"):
        payload,ext=ExportService.build_table_files(tables,fmt)
        assert ext == "zip" and payload.startswith(b"PK")
    payload=ExportService.build_multisheet_excel(tables)
    assert openpyxl.load_workbook(io.BytesIO(payload)).sheetnames


def test_disjoint_ticker_reuse_preserves_both_periods(md,tmp_path):
    # The current ISIN is only documented from 2023 in this synthetic case.
    # A contrary registry covering the old interval is tested separately.
    path=md.config.storage.silver_dir/"securities.parquet"
    pl.read_parquet(path).with_columns(pl.lit("2023-01-01").alias("start_date")).write_parquet(path)
    rows=[dict(company_id="external-A",ticker="PETR4",isin=i,primeiro_pregao=s,ultimo_pregao=e,incluir_amostra_principal=True)
          for i,s,e in [("OLDISIN00001","2010-01-01","2011-01-01"),("BRPETRACNPR6","2023-01-01","2023-12-31")]]
    r=ReferenceService(md).load(workbook(tmp_path,instruments=rows))
    assert all(x["reconciliation_status"] != "conflict" for x in r["Tickers"])


def test_unknown_numeric_or_formula_identifiers_rejected(md,tmp_path):
    p=workbook(tmp_path,companies=[dict(company_id="x",codigo_cvm="=1+2",cnpj_digits="00000000000191",incluir_amostra_principal=True)])
    with pytest.raises(ValueError,match="fórmulas"):
        ReferenceService(md).load(p)


def test_raw_scope_keeps_original_csv_line_numbers(md,tmp_path):
    import zipfile
    from marketdata.sources.cvm.parser_statements import FinancialStatementsParser
    root=md.config.storage.raw_dir/"cvm"/"dfp"; root.mkdir(parents=True,exist_ok=True)
    path=root/"dfp_cia_aberta_2023.zip"
    header="CNPJ_CIA;CD_CVM;DT_REFER;VERSAO;MOEDA;ESCALA_MOEDA;ORDEM_EXERC;DT_INI_EXERC;DT_FIM_EXERC;CD_CONTA;DS_CONTA;VL_CONTA\n"
    other="00000000000191;000001;2023-12-31;1;REAL;MIL;ÚLTIMO;2023-01-01;2023-12-31;3.01;Receita;100\n"
    wanted="33000167000101;009512;2023-12-31;1;REAL;MIL;ÚLTIMO;2023-01-01;2023-12-31;3.01;Receita;200\n"
    with zipfile.ZipFile(path,"w") as z:
        z.writestr("dfp_cia_aberta_DRE_con_2023.csv",(header+other+wanted).encode("latin1"))
    parser=FinancialStatementsParser()
    full=parser.parse(path)
    filtered=parser.parse(path,company_cvm_codes={"009512"},start_reference_date="2023-01-01",end_reference_date="2023-12-31")
    assert len(full)==2 and len(filtered)==1
    assert filtered["source_row"][0]==3
    s=ReferenceService(md); r=s.load(workbook(tmp_path))
    tables=s.export(r,"2023-01-01","2023-12-31",from_raw=True)
    assert len(tables["Demonstracoes"])==1
    assert tables["Demonstracoes"]["value_normalized"][0]==200000
    assert "itr_cia_aberta_2023.zip" in json.loads(tables["Manifesto"]["json"][0])["missing_local_files"]


def test_raw_quotes_do_not_require_existing_alias(md,tmp_path,sample_cotahist_zip):
    import shutil
    target=md.config.storage.raw_dir/"b3"/"cotahist"/sample_cotahist_zip.name
    target.parent.mkdir(parents=True,exist_ok=True); shutil.copyfile(sample_cotahist_zip,target)
    s=ReferenceService(md); r=s.load(workbook(tmp_path))
    financial,prices,inputs,missing=s.extract_raw(r,"2023-01-01","2023-01-03")
    assert len(prices)>0 and prices["reference_company_id"].unique().to_list()==["BR_CVM_009512"]
    assert prices["source_line"].min()>=1 and prices["source_sha256"].n_unique()==1


def test_current_quote_identity_conflict_is_reported_and_excluded(md,tmp_path):
    p=md.config.storage.silver_dir/"prices_daily.parquet"
    pl.read_parquet(p).with_columns(pl.lit("BR_CVM_WRONG").alias("company_id")).write_parquet(p)
    s=ReferenceService(md); r=s.load(workbook(tmp_path))
    plan=s.plan(r,"2023-01-01","2023-12-31")
    assert plan["local_identity_conflicts"] and plan["local_price_rows"]==0


def test_continuing_ticker_acquisition_is_not_reuse(md,tmp_path):
    events=[dict(event_id="acq",tipo_evento="incorporacao",company_ids_predecessores="external-A",company_ids_sucessores="external-A",
                 tickers_predecessores="PETR4",tickers_sucessores="PETR4",data_referencia_b3="2023-06-01",quebra_contabil=True)]
    r=ReferenceService(md).load(workbook(tmp_path,events=events))
    assert r["Tickers"][0]["reconciliation_status"] != "conflict"


def test_break_alone_never_reassigns_legal_identity(md,tmp_path):
    events=[dict(event_id="reuse",tipo_evento="ticker_reutilizado",company_ids_predecessores="external-A",company_ids_sucessores="external-A",
                 tickers_predecessores="PETR4",tickers_sucessores="PETR4",data_referencia_b3="2023-06-01",quebra_contabil=True)]
    r=ReferenceService(md).load(workbook(tmp_path,events=events))
    assert r["Tickers"][0]["reconciliation_status"] != "conflict"
    assert r["Tickers"][0]["internal_company_id"] == "BR_CVM_009512"
    assert r["Eventos"][0]["reconciliation_status"] == "unresolved"


def test_cnpj_only_reference_can_extract_financials(md,tmp_path):
    rows=[dict(company_id="external-A",cnpj="33.000.167/0001-01",incluir_amostra_principal=True)]
    r=ReferenceService(md).load(workbook(tmp_path,companies=rows))
    assert r["Empresas"][0]["resolved_cvm_code"] == "009512"


def test_same_identity_overlapping_evidence_does_not_multiply_prices(md,tmp_path):
    rows=[dict(company_id="external-A",ticker="PETR4",primeiro_pregao="2023-01-01",ultimo_pregao=e,incluir_amostra_principal=True) for e in ("2023-06-30","2023-12-31")]
    s=ReferenceService(md); r=s.load(workbook(tmp_path,instruments=rows))
    result=s.extract_prices(r,"2023-01-01","2023-12-31")
    assert len(result)==1
    assert all(x["reference_row_id"] in result["reference_interval_ids"][0] for x in r["Tickers"])
