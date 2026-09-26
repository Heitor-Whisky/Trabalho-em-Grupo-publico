import json
import zipfile
from pathlib import Path
import polars as pl
import pytest

from marketdata.services.research_run import ResearchRun, intersection
from marketdata.services.reference_service import ReferenceService
from marketdata.sources.cvm.parser_statements import FinancialStatementsParser
from conftest import make_cotahist_line
from test_reference_service import workbook


def run_fixture(md,tmp_path,start="2023-01-01",end="2023-12-31",instruments=None):
    return ResearchRun(workbook(tmp_path,instruments=instruments),tmp_path/"run",start,end,ReferenceService(md))


def test_intersections():
    assert intersection("2023-01-01","2023-12-31","2011-01-01","2020-12-31")== (None,None)
    assert intersection("2023-01-01","2023-12-31","2020-01-01","2025-12-31")== ("2023-01-01","2023-12-31")


def test_local_reuse_and_idempotent_checkpoint(md,tmp_path,monkeypatch):
    r=run_fixture(md,tmp_path)
    raw=md.config.storage.raw_dir/"b3/cotahist/COTAHIST_A2023.ZIP";raw.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(raw,"w") as z:z.writestr("data.TXT",make_cotahist_line())
    r.download(enabled=False)
    assert r.manifest['files']['b3_2023']['download_status']=='reused_valid'
    r.process()
    p=r.tables('full','cotacoes')[0];original=Path(p).read_bytes()
    monkeypatch.setattr(r,'_prices',lambda *args:pytest.fail('checkpoint was not reused'))
    r.process()
    assert Path(p).read_bytes()==original
    assert pl.read_parquet(p).height==1
    summary=r.report()
    assert summary['price_rows']==1 and summary['source_gaps']==2
    assert r.manifest['files']['itr_2023']['download_status']=='not_performed'


def test_corrupt_checkpoint_reprocesses_without_duplicate(md,tmp_path):
    r=run_fixture(md,tmp_path)
    raw=md.config.storage.raw_dir/"b3/cotahist/COTAHIST_A2023.ZIP";raw.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(raw,"w") as z:z.writestr("data.TXT",make_cotahist_line())
    r.download(enabled=False);r.process();p=Path(r.tables('full','cotacoes')[0]);p.write_bytes(b'broken')
    r.process();assert pl.read_parquet(p).height==1


def test_no_applicable_interval_has_no_query_missing_years(md,tmp_path):
    rows=[dict(company_id="external-A",ticker="PETR4",isin="BRPETRACNPR6",primeiro_pregao="2011-01-01",ultimo_pregao="2020-12-31",incluir_amostra_principal=True)]
    r=run_fixture(md,tmp_path,instruments=rows);r.download(enabled=False);r.report()
    c=pl.read_parquet(r.output/'full/cobertura_precos.parquet').row(0,named=True)
    assert c['requested_status']=='not_applicable' and c['unprocessed_requested_years']==[]
    assert c['unverified_historical_years']


def test_outside_declared_dates_preserved_as_evidence(md,tmp_path):
    rows=[dict(company_id="external-A",ticker="PETR4",isin="BRPETRACNPR6",primeiro_pregao="2023-01-03",ultimo_pregao="2023-12-31",incluir_amostra_principal=True)]
    r=run_fixture(md,tmp_path,instruments=rows)
    raw=md.config.storage.raw_dir/"b3/cotahist/COTAHIST_A2023.ZIP";raw.parent.mkdir(parents=True,exist_ok=True)
    with zipfile.ZipFile(raw,"w") as z:z.writestr('data.TXT',make_cotahist_line(data='20230102')+'\n'+make_cotahist_line(data='20230103'))
    r.download(enabled=False);r.process()
    assert pl.read_parquet(r.tables('full','cotacoes')[0]).height==1
    assert pl.read_parquet(r.tables('full','cotacoes_fora_intervalo')[0])['date'][0]=='2023-01-02'


def financial_zip(path,duplicate=False):
    path.parent.mkdir(parents=True,exist_ok=True)
    columns='CNPJ_CIA;DT_REFER;VERSAO;CD_CVM;GRUPO_DFP;MOEDA;ESCALA_MOEDA;ORDEM_EXERC;DT_INI_EXERC;DT_FIM_EXERC;CD_CONTA;DS_CONTA;VL_CONTA;COLUNA_DF;ST_CONTA_FIXA\n'
    with zipfile.ZipFile(path,'w') as z:
        z.writestr('dfp_cia_aberta_2025.csv','CNPJ_CIA;DT_REFER;VERSAO;DT_RECEB;ID_DOC;LINK_DOC\n33.000.167/0001-01;2025-12-31;2;2026-03-10;doc;https://example.invalid\n')
        for kind in ('DRA','DMPL','DVA'):
            content=columns
            for col in ('Capital','Reservas') if kind=='DMPL' else ('Total',):
                content+=f'33.000.167/0001-01;2025-12-31;2;009512;Consolidado;REAL;MIL;ÚLTIMO;2025-01-01;2025-12-31;1;Conta;10;{col};S\n'
                content+=f'33.000.167/0001-01;2025-12-31;2;009512;Consolidado;REAL;MIL;PENÚLTIMO;2024-01-01;2024-12-31;1;Conta;9;{col};S\n'
            if duplicate and kind=='DVA':
                content+=content.splitlines()[-1].replace(';9;',';0;')+'\n'
            z.writestr(f'dfp_cia_aberta_{kind}_con_2025.csv',content.encode('latin1'))


def test_additional_statements_equity_axis_and_next_year_filing(md,tmp_path):
    raw=md.config.storage.raw_dir/'cvm/dfp/dfp_cia_aberta_2025.zip';financial_zip(raw)
    df=FinancialStatementsParser().parse(raw,start_reference_date='2025-01-01',end_reference_date='2025-12-31')
    assert set(df['statement_type'])=={'DRA','DMPL','DVA'} and df.height==8
    assert set(df.filter(pl.col('statement_type')=='DMPL')['equity_column'])=={'Capital','Reservas'}
    assert df['filing_date'].unique().to_list()==['2026-03-10']
    r=run_fixture(md,tmp_path,'2025-01-01','2025-12-31');r.download(enabled=False);r.process();r.report()
    cov=pl.read_parquet(r.output/'full/cobertura_financeira_periodos.parquet')
    assert cov.height==1 and cov['reference_date'][0]=='2025-12-31'
    eligibility=pl.read_parquet(r.output/'full/elegibilidade_observada.parquet').row(0,named=True)
    assert eligibility['observed_dfp_accounting_years']==[2025]


def test_manifest_rejects_changed_parameters(md,tmp_path):
    r=run_fixture(md,tmp_path)
    with pytest.raises(ValueError,match='parameters changed'):
        ResearchRun(tmp_path/'arbitrary.xlsx',r.output,'2022-01-01','2023-12-31',ReferenceService(md))


def test_original_duplicates_are_preserved_and_reported(md,tmp_path):
    raw=md.config.storage.raw_dir/'cvm/dfp/dfp_cia_aberta_2025.zip';financial_zip(raw,duplicate=True)
    r=run_fixture(md,tmp_path,'2025-01-01','2025-12-31');r.download(enabled=False);r.process();r.report()
    assert pl.read_parquet(r.tables('full','demonstracoes')[0]).height==9
    duplicated=pl.read_parquet(r.output/'full/duplicidades_contabeis_origem.parquet')
    assert duplicated.height==1 and duplicated['value_conflict'][0]


def test_failed_pilot_blocks_full_stage(md,tmp_path,monkeypatch):
    r=run_fixture(md,tmp_path)
    r.manifest['partitions']['pilot:b3_2023']={'status':'failed','error':'identity mismatch'}
    result=r.validate_pilot({'cases':[]})
    assert not result['application_gate_passed']
