from decimal import Decimal
from tests.test_knowledge_quarters import row, docs, engine, M
from marketdata.analytics.knowledge_quarters import KnowledgeQuarters, combine


def restatement_rows():
    return [row('2021-12-31','2021-01-01',100,'2022-03-01'),
            row('2022-09-30','2022-01-01',70,'2022-11-01'),
            row('2021-09-30','2021-01-01',65,'2022-11-01',ref='2022-09-30'),
            row('2022-12-31','2022-01-01',40,'2023-03-01'),
            row('2021-12-31','2021-01-01',35,'2023-03-01',ref='2022-12-31')]


def test_q4_rejects_restated_annual_minus_old_ytd_even_same_code_and_version():
    rows=restatement_rows();e=engine(rows)
    c=e.quarter(M,'2022-12-31')
    assert c.value is None
    assert 'accounting_basis_unproven_after_restatement' in c.reasons
    assert c.calculation['accounting_basis']['revisions']
    assert rows[1]['canonical_id'] in c.origins and rows[3]['canonical_id'] in c.origins


def test_earlier_cutoff_does_not_use_later_restatement_as_restriction():
    rows=restatement_rows()
    # Evidence already available at this cutoff; a later changed comparative
    # must not override this matching bridge retroactively.
    rows.append(row('2021-12-31','2021-01-01',100,'2022-11-01',ref='2022-09-30'))
    e=engine(rows,1)
    a=e.reported(M,'2021-01-01','2021-12-31');b=e.reported(M,'2021-01-01','2021-09-30')
    c=e.check_basis(M,[a,b],combine([a,b],[1,-1],'test'))
    assert c.value==35 and not c.reasons


def test_reported_negative_quarter_is_not_automatically_invalid():
    rows=[row('2022-03-31','2022-01-01',10),row('2022-06-30','2022-01-01',8),row('2022-06-30','2022-04-01',-2)]
    assert engine(rows).quarter(M,'2022-06-30').value==Decimal(-2)


def test_native_negative_q4_without_restatement_is_not_sign_filtered():
    rows=[row('2022-09-30','2022-01-01',70),row('2022-12-31','2022-01-01',65),
          row('2022-09-30','2022-01-01',70,ref='2022-12-31')]
    assert engine(rows).quarter(M,'2022-12-31').value==Decimal(-5)


def test_matching_document_periods_allow_reconciled_restatement():
    rows=restatement_rows()+[row('2022-09-30','2022-01-01',30,'2023-03-01',ref='2022-12-31')]
    # Both components explicitly restated in the same available document.
    assert engine(rows).quarter(M,'2022-12-31').value==10


def test_current_direct_quarter_survives_rejected_stale_derivation():
    rows=restatement_rows()+[row('2022-12-31','2022-10-01',10,'2023-03-01')]
    c=engine(rows).quarter(M,'2022-12-31')
    assert c.value==10 and not c.reasons
    assert 'rejected_derivation' in c.calculation


def test_no_bridge_from_one_matching_period_when_another_conflicts():
    rows=restatement_rows()+[row('2021-09-30','2021-01-01',65,'2023-03-01',ref='2022-12-31')]
    e=engine(rows);a=e.reported(M,'2022-01-01','2022-12-31');b=e.reported(M,'2022-01-01','2022-09-30')
    # The matching prior YTD bridges these documents on the available evidence.
    c=e.check_basis(M,[a,b],combine([a,b],[1,-1],'test'))
    assert c.value==-30
    rows += [row('2021-12-31','2021-01-01',100,'2022-11-01',ref='2022-09-30')]
    e=engine(rows,2);a=e.reported(M,'2022-01-01','2022-12-31');b=e.reported(M,'2022-01-01','2022-09-30')
    c=e.check_basis(M,[a,b],combine([a,b],[1,-1],'test'))
    assert c.value is None and 'incompatible_comparative_accounting_basis' in c.reasons


def test_sql_export_uses_same_guard_and_keeps_source_components(tmp_path):
    import polars as pl
    from tests.test_regressions import row as source_row
    from marketdata.analytics.statements import select_periods
    rows=[]
    for r in restatement_rows():
        rows.append(source_row(r['reference_date'],float(r['analytic_value']),
            start_date=r['start_date'],end_date=r['end_date'],filing_date=r['filing_date'],
            exercise_order='ÚLTIMO' if r['end_date']==r['reference_date'] else 'PENÚLTIMO'))
    source=pl.DataFrame(rows)
    result=select_periods(source,'quarterly').filter(pl.col('reference_date')=='2022-12-31')
    assert result['selected_value'][0] is None and result['value_quarter'][0] is None
    assert result['value_ytd'][0]==40 and result['prev_value'][0]==70
    assert 'restatement' in result['transformation'][0]
    assert 'old_value' in result['accounting_basis_evidence'][0]
    path=tmp_path/'derived.parquet';select_periods(source,'quarterly',destination=path)
    assert pl.read_parquet(path).equals(select_periods(source,'quarterly'))


def test_same_document_conflict_does_not_become_a_restatement_bridge():
    rows=[row('2023-03-31','2023-01-01',10),row('2023-06-30','2023-01-01',30),row('2023-06-30','2023-04-01',25),row('2023-03-31','2023-01-01',10,ref='2023-06-30')]
    assert 'direct_derived_disagreement' in engine(rows).quarter(M,'2023-06-30').reasons
