from decimal import Decimal
from tests.test_knowledge_quarters import row, docs, M
from marketdata.analytics.knowledge_quarters import KnowledgeQuarters
from marketdata.services.accounting_controls import AccountingControls
from tests.test_accounting_controls import row as controlled_row, rule, run


def engine(status, value):
    rows=[row('2023-03-31','2023-01-01',100,'2023-05-01'),
          row('2023-06-30','2023-01-01',220,'2023-08-01'),
          row('2023-03-31','2023-01-01',100,'2023-08-01',ref='2023-06-30'),
          row('2023-06-30','2023-04-01',value,'2023-08-01',quality_status=status,
              applied_rule_ids=['documentary-window-review'],canonical_id='placeholder')]
    return KnowledgeQuarters(rows,docs(rows),docs(rows)[-1])


def test_documented_not_reported_window_allows_independently_valid_difference():
    c=engine('documented_window_not_reported',None).quarter(M,'2023-06-30')
    assert c.value==120 and 'placeholder' not in c.origins
    assert c.calculation['unselected_direct_placeholder_evidence']['excluded_source_placeholders'][0]['canonical_id']=='placeholder'


def test_real_zero_and_other_source_conflicts_cannot_be_discarded():
    assert engine('available',0).quarter(M,'2023-06-30').value is None
    assert engine('value_conflict',None).quarter(M,'2023-06-30').value is None


def test_missing_ytd_does_not_become_zero_or_valid_quarter():
    e=engine('documented_window_not_reported',None)
    for r in e.rows:
        if r['start_date']=='2023-01-01' and r['end_date']=='2023-06-30':
            r['quality_status']='value_conflict';r['analytic_value']=None
    assert e.quarter(M,'2023-06-30').value is None


def test_documentary_action_is_exact_idempotent_and_cutoff_aware():
    a=controlled_row('3.11',0)
    r=rule(a);r.pop('corrected_value',None);r.pop('factor',None)
    r.update(action='mark_not_reported_window',expected_normalized_value='0',evidence_available_date='2021-09-01')
    result=run([a],{'rules':[r]})['accounts']
    late=AccountingControls.at_cutoff(result.to_dicts(),'2021-09-01')[0]
    early=AccountingControls.at_cutoff(result.to_dicts(),'2021-08-01')[0]
    assert early['analytic_value']==Decimal(0)
    assert late['analytic_value'] is None and late['quality_status']=='documented_window_not_reported'
    assert late['raw_analytic_value']==Decimal(0)
    repeat=AccountingControls({'rules':[r]}).transform(result)['accounts']
    assert repeat['treatment_timeline'].to_list()==result['treatment_timeline'].to_list()


def test_documented_stock_placeholder_does_not_conflict_with_original_annex():
    original=row('2023-05-31',None,42,'2023-08-01',statement_type='BPA',canonical_id='annex')
    placeholder=original|dict(canonical_id='structured',analytic_value=None,
        quality_status='documented_window_not_reported',raw_analytic_value=Decimal(0))
    e=KnowledgeQuarters([original,placeholder],docs([original]),docs([original])[0])
    c=e.quarter(M|dict(kind='stock',statements=['BPA']),'2023-05-31')
    assert c.value==42 and c.origins=={'annex'}
    assert c.calculation['excluded_source_placeholders'][0]['canonical_id']=='structured'


def test_first_quarter_placeholder_lineage_is_not_self_referential():
    import json
    r=row('2023-03-31','2023-01-01',None,'2023-05-01',
          quality_status='documented_window_not_reported',canonical_id='structured')
    e=KnowledgeQuarters([r],docs([r]),docs([r])[0])
    c=e.quarter(M,'2023-03-31')
    assert c.value is None and c.reasons=={'documented_window_not_reported'}
    restored=json.loads(json.dumps(c.calculation))
    assert restored['excluded_source_placeholders'][0]['canonical_id']=='structured'
    assert 'unselected_direct_placeholder_evidence' not in restored
