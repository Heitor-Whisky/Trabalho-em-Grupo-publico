from decimal import Decimal
from marketdata.analytics.knowledge_quarters import KnowledgeQuarters, Cell, combine
from marketdata.analytics.comparability_policy import selected_evidence
from tests.test_knowledge_quarters import row, docs, M


def test_non_civil_position_preserved_without_releasing_flow():
    rows = [row('2023-02-28', None, -10)]
    e = KnowledgeQuarters(rows, docs(rows), docs(rows)[0])
    assert e.quarter(M | {'kind': 'stock'}, '2023-02-28').value == -10
    e = KnowledgeQuarters(rows, docs(rows), docs(rows)[0])
    assert e.quarter(M, '2023-02-28').value is None


def test_direct_quarter_survives_unused_break():
    rows = [row('2023-03-31','2023-01-01',100),
            row('2023-06-30','2023-01-01',220),
            row('2023-06-30','2023-04-01',120)]
    e = KnowledgeQuarters(rows, docs(rows), docs(rows)[-1], breaks=['2023-03-15'])
    c = e.quarter(M, '2023-06-30')
    assert c.value == 120 and not c.reasons
    assert 'rejected_derivation' in c.calculation
    assert c.origins == e.reported(M,'2023-04-01','2023-06-30').origins


def test_zero_weight_does_not_propagate_reasons_signatures_or_hypothesis():
    a = Cell(Decimal(0), origins={'a'}, signatures={'a'}, calculation={'method':'reported'})
    b = Cell(None, {'invalid'}, {'b'}, {'b'}, calculation={'continuity_assumption': {'id':'B'}})
    c = combine([a,b], [1,0], 'selection')
    assert c.value == 0 and not c.reasons and c.origins == {'a'} and c.signatures == {'a'}
    assert not any('continuity_assumption' in x for x in selected_evidence(c.calculation))
    assert c.calculation['operand_status'][1]['reasons'] == ['invalid']


def test_zero_weight_scope_check_remains_required_for_advanced_approval():
    from marketdata.analytics.advanced_indicators import arithmetic
    a=Cell(Decimal(10),calculation={'method':'reported'})
    proof=Cell(Decimal(0),calculation={'continuity_assumption': {'id':'B'}})
    result=arithmetic([a,proof],[1,0],'scope_checked_component')
    assert any('continuity_assumption' in n for n in selected_evidence(result.calculation))
    invalid=Cell(None,{'scope_unresolved'})
    assert arithmetic([a,invalid],[1,0],'scope_checked_component').value is None


def test_restricted_position_is_not_released_by_calendar_fix():
    r = row('2023-02-28',None,None,quality_status='value_conflict')
    e = KnowledgeQuarters([r],docs([r]),docs([r])[0])
    assert 'value_conflict' in e.quarter(M | {'kind':'stock'},r['end_date']).reasons


def test_reported_projection_preserves_original_rows_scope_and_zero():
    import polars as pl
    from marketdata.services.reported_fundamentals import ReportedFundamentals
    d=pl.DataFrame({'statement_type':['BPP']*4,'account_code':['2.03.01','2.01.04','2.01.04.03','2.01.04.03'],
        'account_name':['Capital social','Empréstimos e Financiamentos','Financiamento por Arrendamento Financeiro','Financiamento por Arrendamento Financeiro'],
        'consolidated':[True,True,True,False],'end_date':['2023-02-28']*4,'scale':['MIL']*4,
        'value':[1.,100.,0.,None]})
    svc=ReportedFundamentals();r=svc.project(d)
    assert r.select(d.columns).equals(d)
    assert 'equity_owners' not in r['reported_concepts'][0]
    assert r['value'].to_list()==[1.,100.,0.,None]  # no total plus child aggregation
    assert svc.query(d,regime='consolidated').height==3
    assert svc.query(d,regime='individual')['value'].to_list()==[None]


def test_dda_sources_never_added_or_sign_repaired():
    import polars as pl
    from marketdata.services.reported_fundamentals import ReportedFundamentals
    d=pl.DataFrame({'statement_type':['DVA','DFC_MI','DRE'],'account_code':['7.04.01','6.01.01.02','3.04.02.09'],
        'account_name':['Depreciação e Amortização','Depreciação e Amortização','Perda por impairment'],
        'consolidated':[True]*3,'end_date':['2023-06-30']*3,'scale':['MIL']*3,'value':[-100.,100.,50.]})
    r=ReportedFundamentals().project(d)
    assert r['value'].to_list()==[-100.,100.,50.]
    assert 'dda_combined' in r['reported_concepts'][0]
    assert not r['reported_concepts'][2].to_list()


def test_reviewed_placeholder_is_visible_without_labeling_it_published_zero():
    import polars as pl
    from marketdata.services.reported_fundamentals import ReportedFundamentals
    d=pl.DataFrame({'statement_type':['DRE'],'account_code':['3.11'],
        'account_name':['Lucro/Prejuízo Consolidado do Período'],'consolidated':[True],
        'end_date':['2023-06-30'],'start_date':['2023-04-01'],'value':[0.],
        'analytic_value':[None],'quality_status':['documented_window_not_reported']})
    r=ReportedFundamentals().project(d)
    assert r.select(d.columns).equals(d)
    assert r['reported_value_kind'][0]=='source_placeholder_not_reported_window'


def test_extraction_bundle_exposes_reported_and_csv_without_changing_statements(tmp_path):
    import io,zipfile,json
    from tests.test_extraction_service import cvm_archive
    from marketdata.services.extraction_service import ExtractionService,ExtractionBundle
    cvm_archive(tmp_path)
    b=ExtractionService(tmp_path/'out',[tmp_path]).run(dict(source='cvm',identifiers=['123'],start='2023-01-01',end='2023-12-31',versions='as_of',as_of_date='2024-04-01'),offline=True)
    r=b.tables['reported_fundamentals'];original=b.tables['statements']
    assert r.height==original.height==3
    assert r.select(original.columns).equals(original)
    assert r['filing_version'].unique().to_list()==[1]
    with zipfile.ZipFile(io.BytesIO(b.export_bytes('csv'))) as z:
        assert 'reported_fundamentals.csv' in z.namelist()
        assert json.loads(z.read('manifest.json'))['counts']['reported_fundamentals']==3
    loaded=ExtractionBundle.load(b.path)
    assert loaded.tables['reported_fundamentals'].equals(r)


def test_ui_uses_same_reported_service(tmp_path):
    from tests.test_extraction_service import cvm_archive
    from marketdata.services.extraction_service import ExtractionService
    from streamlit.testing.v1 import AppTest
    cvm_archive(tmp_path)
    b=ExtractionService(tmp_path/'out',[tmp_path]).run(dict(source='cvm',identifiers=['123'],start='2023-01-01',end='2023-12-31'),offline=True)
    from pathlib import Path
    app=AppTest.from_file(str(Path('ui/app_pages/0_extrair.py').resolve()),default_timeout=60).run()
    app.radio[0].set_value('Snapshot local').run()
    app.text_input[0].set_value(str(b.path)).run();app.button[0].click().run()
    selector=next(x for x in app.selectbox if x.label=='Amostra da tabela')
    selector.set_value('reported_fundamentals').run()
    assert not app.exception
    widget=next(x for x in app.multiselect if x.label.startswith('Conceitos prioritários'))
    widget.set_value(['net_income_total']).run()
    assert not app.exception and len(app.dataframe[-1].value)==2
