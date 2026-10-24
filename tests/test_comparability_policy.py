from copy import deepcopy
from decimal import Decimal
import hashlib
import json
from pathlib import Path

import polars as pl
import pytest
from marketdata.analytics.comparability_policy import ComparabilityPolicy, DEFAULT, result_metadata
from marketdata.analytics.documentary_evidence import DocumentaryEvidence
from marketdata.analytics.knowledge_quarters import KnowledgeQuarters, Cell
from marketdata.analytics.disclosed_values import DisclosedValues
from marketdata.services.quarterly_research import ratio
from tests.test_documentary_evidence import fixture
from tests.test_knowledge_quarters import M, row, docs


def policy():
    return ComparabilityPolicy(DEFAULT | {'id':'B','version':'experiment-1','mode':'continuity_hypothesis'})


def engine(rows=None, catalog=None):
    r,d,o,c=fixture()
    if rows is not None:r=rows;d=docs(r)
    return KnowledgeQuarters(r,d,o,comparability_policy=policy(),
        documentary_evidence=DocumentaryEvidence(catalog) if catalog else None)


def test_b_releases_only_missing_bridge_and_propagates_label():
    r,d,o,_=fixture();a=KnowledgeQuarters(r,d,o);b=engine()
    assert a.ttm(M,'2023-09-30').value is None
    t=b.ttm(M,'2023-09-30');assert t.value==130
    meta=result_metadata(ratio(t,Cell(Decimal(10)),'margin'),b)
    assert meta['hypothesis_dependent'] and meta['evidence_class']=='continuity_hypothesis'
    assert 'exhaustive_notes_review' in meta['pending_checks']
    assert json.loads(meta['hypotheses_json'])[0]['positive_evidence_of_continuity'] is False


@pytest.mark.parametrize('fault',['restated','conflict','restricted','missing','date','currency','regime','version_metadata','external_inconclusive','external_conflict'])
def test_b_keeps_mandatory_blocks(fault):
    r,d,o,c=fixture()
    if fault=='restated':r.append(row('2022-09-30','2022-01-01',50,'2022-11-01'))
    elif fault=='conflict':r.append(row('2022-09-30','2022-01-01',50,'2023-03-01',ref='2022-12-31'))
    elif fault=='restricted':r[0]['quality_status']='documentary_restriction'
    elif fault=='missing':r.pop(0)
    elif fault=='date':r[0]['filing_date']=None
    elif fault=='currency':r[0]['currency']='USD'
    elif fault=='regime':r[0]['consolidated']=False
    elif fault=='version_metadata':r[0]['filing_version']=None
    elif fault=='external_inconclusive':c['findings'][0]['conclusion']='inconclusive'
    else:c['findings'][0]['conflicts']=['unresolved definition']
    # Missing manifest metadata must not be fabricated by the test helper.
    e=KnowledgeQuarters(r,d,o,comparability_policy=policy(),
        documentary_evidence=DocumentaryEvidence(c) if fault.startswith('external') else None)
    assert e.ttm(M,'2023-09-30').value is None


def test_unusable_context_row_is_not_evidence_of_absence_of_conflict():
    r,_,_,_=fixture();extra=deepcopy(r[0]);extra.update(canonical_id='bad',quality_status='value_conflict',analytic_value=None)
    r.append(extra);assert engine(r).ttm(M,'2023-09-30').value is None


def test_positive_documentary_evidence_is_not_labeled_as_hypothesis():
    _,_,_,cat=fixture();e=engine(catalog=cat);c=e.ttm(M,'2023-09-30')
    assert c.value==130
    assert result_metadata(c,e)['evidence_class']=='documentary_supported_derivation'
    assert not result_metadata(c,e)['hypothesis_dependent']


def test_reported_annual_does_not_inherit_rejected_routes():
    r,d,o,_=fixture();e=engine();c=e.ttm(M,'2022-12-31')
    assert c.value==100
    assert result_metadata(c,e)['evidence_class']=='reported'
    assert not result_metadata(c,e)['hypothesis_dependent']


def test_negative_legitimate_q4_and_growth_labeled():
    r=[row('2022-09-30','2022-01-01',70,'2022-11-01'),row('2022-12-31','2022-01-01',65,'2023-03-01')]
    d=docs(r);o=next(x for x in d if x['reference_date']=='2022-12-31');e=KnowledgeQuarters(r,d,o,comparability_policy=policy())
    c=e.quarter(M,'2022-12-31');assert c.value==-5
    assert result_metadata(c,e)['hypothesis_dependent']


def test_d_and_a_scope_is_never_waived():
    from marketdata.analytics.advanced_indicators import unavailable
    e=engine();flow=e.ttm(M,'2023-09-30');blocked=unavailable('own_construction_capitalized_DDA_scope_unresolved',[flow])
    assert blocked.value is None and result_metadata(blocked,e)['hypothesis_dependent']


def test_inconclusive_exact_window_cannot_be_bypassed_by_quarter_sum():
    from marketdata.analytics.knowledge_quarters import combine
    r,d,o,cat=fixture();cat['findings'][0]['conclusion']='inconclusive'
    e=KnowledgeQuarters(r,d,o,comparability_policy=policy(),documentary_evidence=DocumentaryEvidence(cat))
    cells=[e.reported(M,x['start_date'],x['end_date']) for x in r]
    result=combine(cells,[1,1,-1],'sum_four_consecutive_quarters_at_current_cutoff')
    result.calculation.update(window_start='2022-10-01',window_end='2023-09-30')
    blocked=e.check_basis(M,cells,result)
    assert blocked.value is None
    assert blocked.calculation['accounting_basis']['continuity_not_applied']=='scoped_issue_cannot_be_bypassed_by_alternative_route'


def test_hypothetical_subtraction_conflict_keeps_valid_reported_quarter():
    rows=[row('2023-03-31','2023-01-01',100,'2023-05-01'),
          row('2023-06-30','2023-01-01',230,'2023-08-01'),
          row('2023-06-30','2023-04-01',120,'2023-08-01')]
    dd=docs(rows);obs=next(d for d in dd if d['reference_date']=='2023-06-30')
    e=KnowledgeQuarters(rows,dd,obs,comparability_policy=policy())
    c=e.quarter(M,'2023-06-30')
    assert c.value==120 and not result_metadata(c,e)['hypothesis_dependent']
    rejected=c.calculation['rejected_derivation']['accounting_basis']
    assert rejected['continuity_not_applied']=='reported_period_reconciliation_conflict'
    assert rejected['period_reconciliation_conflicts'][0]['difference']=='-10'


def test_hypothetical_four_quarter_sum_cannot_invalidate_exact_reported_window():
    rows=[row('2022-12-31','2022-10-01',10,document_type='ITR'),
          row('2023-03-31','2023-01-01',20),row('2023-06-30','2023-04-01',30),
          row('2023-09-30','2023-07-01',40),row('2023-09-30','2022-10-01',110)]
    dd=docs(rows);obs=next(d for d in dd if d['reference_date']=='2023-09-30')
    e=KnowledgeQuarters(rows,dd,obs,comparability_policy=policy())
    t=e.ttm(M,'2023-09-30');assert t.value==110 and not result_metadata(t,e)['hypothesis_dependent']
    assert result_metadata(t,e)['calculation_warnings']==['hypothetical_route_contradicted_by_valid_reported_window']
    rejected=t.calculation['rejected_hypothetical_alternatives']
    assert rejected[0]['value']=='100' and rejected[0]['rejection']=='continuity_hypothesis_contradicted_by_valid_reported_window'


def disclosure(tmp_path):
    _,_,o,_=fixture();p=tmp_path/'source.pdf';p.write_bytes(b'%PDF synthetic test evidence')
    r={'id':'test','company_id':o['company_id'],'document_key':o['document_key'],'filing_version':o['filing_version'],
       'filing_date':o['filing_date'],'period_start':'2022-10-01','period_end':'2023-09-30','measure':'ebitda_disclosed',
       'definition':'issuer defined measure','consolidated':True,'currency':'BRL','scale':'MIL','value_original':'-1.5','factor_to_brl':1000,
       'available_date':o['filing_date'],'reviewed_at':'2026-09-18','status':'validated','limitations':['no rolling reconstruction'],
       'source':{'uri':'https://issuer.example/doc','locator':'p1','local_file':str(p),'sha256':hashlib.sha256(p.read_bytes()).hexdigest(),'availability_basis':'registry'}}
    return {'schema_version':1,'version':'1','records':[r]}


def test_disclosed_exact_period_negative_separate_idempotent(tmp_path):
    e=engine();cat=disclosure(tmp_path);s=DisclosedValues(cat)
    a=s.for_observation(e,{});b=s.for_observation(e,{})
    assert set(a)=={'ebitda_disclosed_ttm'} and a['ebitda_disclosed_ttm'].value==b['ebitda_disclosed_ttm'].value==-1500
    assert result_metadata(a['ebitda_disclosed_ttm'],e)['evidence_class']=='externally_reported'
    assert not result_metadata(a['ebitda_disclosed_ttm'],e)['hypothesis_dependent']


@pytest.mark.parametrize('fault',['future','version','period','regime','company','unvalidated','duplicate_conflict','hash','scale','overwrite_calculated'])
def test_disclosed_scope_and_source_guards(tmp_path,fault):
    cat=disclosure(tmp_path);r=cat['records'][0];e=engine()
    if fault=='future':r['available_date']='2026-01-01'
    elif fault=='version':r['filing_version']+=1
    elif fault=='period':r['period_start']='2023-01-01'
    elif fault=='regime':r['consolidated']=False
    elif fault=='company':r['company_id']='OTHER'
    elif fault=='unvalidated':r['status']='pending'
    elif fault=='duplicate_conflict':cat['records'].append(r|{'id':'different','value_original':'2'})
    elif fault=='hash':r['source']['sha256']='wrong'
    elif fault=='scale':r['factor_to_brl']=1
    else:r['measure']='ebitda'
    if fault in ['hash','scale','overwrite_calculated']:
        with pytest.raises(ValueError):DisclosedValues(cat)
    else:
        result=DisclosedValues(cat).for_observation(e,{})
        assert all(c.value is None for c in result.values())


def test_policy_export_filter_and_no_cross_policy_join(tmp_path):
    from marketdata.services.analytical_export import read_analytical,integrate_analytical
    f=pl.DataFrame({'company_id':['C'],'reference_date':['2023-09-30'],'knowledge_date':['2023-11-01'],
      'observation_document':['D'],'consolidated':[True],'variable':['v'],'value':[1.], 'status':['available'],'reasons':[[]],
      'comparability_policy':['A'],'comparability_policy_version':['1'],'comparability_policy_sha256':['a']})
    a=tmp_path/'a.parquet';b=tmp_path/'b.parquet';f.write_parquet(a);f.with_columns(pl.lit('B').alias('comparability_policy'),pl.lit('b').alias('comparability_policy_sha256')).write_parquet(b)
    with pytest.raises(ValueError):integrate_analytical(a,{'other':b},tmp_path/'l',tmp_path/'w')
    mixed=tmp_path/'mixed.parquet';pl.concat([f,pl.read_parquet(b)]).write_parquet(mixed)
    with pytest.raises(ValueError):read_analytical(mixed)
    assert read_analytical(mixed,policies=['B'])['comparability_policy'].to_list()==['B']


def test_growth_inherits_explicit_continuity_and_versions_are_separate():
    r=[row('2022-12-31','2022-01-01',100,'2023-03-01'),
       row('2023-12-31','2023-01-01',120,'2024-03-01')]
    d=docs(r);o=next(x for x in d if x['reference_date']=='2023-12-31')
    e=KnowledgeQuarters(r,d,o,comparability_policy=policy())
    from marketdata.analytics.knowledge_quarters import combine
    a=e.ttm(M,'2023-12-31');b=e.ttm(M,'2022-12-31')
    growth=e.check_basis(M,[a,b],ratio(combine([a,b],[1,-1],'difference'),b,'growth'))
    assert growth.value==Decimal('0.2') and result_metadata(growth,e)['hypothesis_dependent']
    strict=KnowledgeQuarters(r,d,o)
    assert strict.check_basis(M,[a,b],growth).value is None


def test_cli_and_interface_use_same_regeneration_service(tmp_path, monkeypatch, inline_jobs):
    from marketdata.services import derived_regeneration as dr
    from marketdata.cli import main
    import sys
    calls=[]
    monkeypatch.setattr(dr,'regenerate',lambda c,p=None: calls.append((str(c),str(p))) or {'selection_count':1})
    p=tmp_path/'policy.json';p.write_text(json.dumps(policy().settings))
    c=tmp_path/'run.json';c.write_text(json.dumps({'output':str(tmp_path/'out'),'comparability_policy':str(p)}))
    monkeypatch.setattr(sys,'argv',['marketdata','regenerate-derived',str(c),'--policy',str(p)])
    main()
    from streamlit.testing.v1 import AppTest
    app=AppTest.from_file(str(Path('ui/app_pages/10_derivados.py').resolve())).run()
    app.text_input(key='derived_config').input(str(c)).run()
    assert not app.exception and len(app.warning)==1
    app.text_input(key='derived_policy').input(str(p)).run()
    app.button(key='derived_run').click().run()
    assert not app.exception and len(app.success)==1  # the page launches the CLI command as a background job
    assert inline_jobs==[['regenerate-derived',str(c.resolve()),'--policy',str(p.resolve())]]
    assert calls==[(str(c),str(p)),(str(c.resolve()),str(p.resolve()))]


def test_policy_b_waives_prior_year_revision_to_derive_q4():
    rows = [
        row('2021-12-31', '2021-01-01', 100, '2022-03-01'),
        row('2022-09-30', '2022-01-01', 70, '2022-11-01'),
        row('2021-09-30', '2021-01-01', 65, '2022-11-01', ref='2022-09-30'),
        row('2022-12-31', '2022-01-01', 100, '2023-03-01'),
        row('2021-12-31', '2021-01-01', 98, '2023-03-01', ref='2022-12-31'),
    ]
    d = docs(rows)
    o = next(x for x in d if x['reference_date'] == '2022-12-31')
    # Policy A (strict) rejects Q4 because of 2021 restatement
    strict = KnowledgeQuarters(rows, d, o)
    q_strict = strict.quarter(M, '2022-12-31')
    assert q_strict.value is None
    assert 'accounting_basis_unproven_after_restatement' in q_strict.reasons

    # Policy B (continuity hypothesis) waives prior-year non-operand restatement and derives Q4
    e = KnowledgeQuarters(rows, d, o, comparability_policy=policy())
    q_b = e.quarter(M, '2022-12-31')
    assert q_b.value == Decimal(30)  # 100 - 70 = 30
    assert not q_b.reasons
    assert result_metadata(q_b, e)['hypothesis_dependent']
    assert 'waived_non_operand_revisions' in q_b.calculation['accounting_basis']['continuity_assumption']


def test_policy_threshold_customizable():
    # 21% restatement: from 100 to 79
    rows = [
        row('2021-12-31', '2021-01-01', 100, '2022-03-01'),
        row('2022-09-30', '2022-01-01', 70, '2022-11-01'),
        row('2021-09-30', '2021-01-01', 65, '2022-11-01', ref='2022-09-30'),
        row('2022-12-31', '2022-01-01', 100, '2023-03-01'),
        row('2021-12-31', '2021-01-01', 79, '2023-03-01', ref='2022-12-31'),
    ]
    d = docs(rows)
    o = next(x for x in d if x['reference_date'] == '2022-12-31')
    # Under 20% threshold: 21% > 20%, so rejected
    pol_20 = ComparabilityPolicy(DEFAULT | {'id': 'B', 'version': 'exp-20', 'mode': 'continuity_hypothesis', 'material_revision_threshold': '0.20'})
    e_20 = KnowledgeQuarters(rows, d, o, comparability_policy=pol_20)
    assert e_20.quarter(M, '2022-12-31').value is None

    # Under default 22% threshold: 21% <= 22%, so accepted
    pol_22 = ComparabilityPolicy(DEFAULT | {'id': 'B', 'version': 'exp-22', 'mode': 'continuity_hypothesis'})
    e_22 = KnowledgeQuarters(rows, d, o, comparability_policy=pol_22)
    assert e_22.quarter(M, '2022-12-31').value == Decimal(30)


def test_non_operand_revision_can_be_warning_without_relaxing_operand_conflicts():
    rows = [row('2021-12-31','2021-01-01',100,'2022-03-01'),
            row('2022-09-30','2022-01-01',70,'2022-11-01'),
            row('2021-09-30','2021-01-01',65,'2022-11-01',ref='2022-09-30'),
            row('2022-12-31','2022-01-01',100,'2023-03-01'),
            row('2021-12-31','2021-01-01',50,'2023-03-01',ref='2022-12-31')]
    dd=docs(rows);obs=next(d for d in dd if d['reference_date']=='2022-12-31')
    assert KnowledgeQuarters(rows,dd,obs,comparability_policy=policy()).quarter(M,'2022-12-31').value is None
    p=ComparabilityPolicy(policy().settings|{'version':'warn-v1','non_operand_revision_action':'warn'})
    e=KnowledgeQuarters(rows,dd,obs,comparability_policy=p);q=e.quarter(M,'2022-12-31')
    assert q.value==30
    assert 'non_operand_comparative_revision_continuity_assumed' in result_metadata(q,e)['calculation_warnings']
    rows.append(row('2022-09-30','2022-01-01',60,'2022-12-01'))
    dd=docs(rows)
    assert KnowledgeQuarters(rows,dd,obs,comparability_policy=p).quarter(M,'2022-12-31').value is None
