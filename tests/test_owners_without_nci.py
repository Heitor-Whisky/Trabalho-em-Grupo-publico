"""v12 owners_total_without_nci: zero attribution with zero non-controlling equity in the same document resolves owners = total."""
import json
from decimal import Decimal

import polars as pl
import pytest

from marketdata.services.accounting_controls import AccountingControls
from test_accounting_controls import row, attribution

RULE = {'owners_total_without_nci': {'version': 'teste-v12'}}


def nci(value, **extra):
    return {**row('2.03.09', value, 'BPP'), 'account_name': 'Participação dos Acionistas Não Controladores', **extra}


def run(rows, policy=None):
    return AccountingControls(None, policy).transform(pl.DataFrame(rows))


def account(out, code):
    return out['accounts'].filter(pl.col('account_code') == code).row(0, named=True)


def test_zero_attribution_with_zero_nci_gives_owners_equal_total():
    out = run(attribution(70, 0, 0) + [nci(0)], RULE)
    total, owners, minority = account(out, '3.11'), account(out, '3.11.01'), account(out, '3.11.02')
    assert total['analytic_value'] == 70 and owners['analytic_value'] == 70 and minority['analytic_value'] == 0
    assert owners['raw_analytic_value'] == 0
    assert all('owners_equal_total_no_nci_proven' in r['control_warnings'] for r in (total, owners, minority))
    check = out['controls'].filter(pl.col('control') == 'income_attribution').row(0, named=True)
    assert check['status'] == 'divergence' and check['resolution'] == 'owners_equal_total_no_nci_proven'
    assert check['supporting_canonical_ids'] == ['BPP2.03.09']
    state = json.loads(owners['treatment_timeline'])[-1]
    assert Decimal(state['analytic_value']) == 70 and 'owners_equal_total_no_nci_proven' in state['control_warnings']


@pytest.mark.parametrize('rows', [attribution(70, 0, 0) + [nci(5)],              # minority interests exist
                                  attribution(70, 0, 0),                          # no balance proof in the document
                                  attribution(70, 0, 0) + [nci(0, end_date='2020-12-31')],  # other date
                                  attribution(70, 0, 0) + [nci(0, document_id='other')],     # other document
                                  attribution(70, 0, 0) + [nci(0, consolidated=False)],      # other scope
                                  attribution(70, 60, 0) + [nci(0)]])             # attribution not zero
def test_without_proof_the_attribution_stays_restricted(rows):
    out = run(rows, RULE)
    assert account(out, '3.11.01')['analytic_value'] is None and account(out, '3.11')['analytic_value'] is None


def test_default_is_unchanged_and_the_rule_needs_a_version():
    rows = attribution(70, 0, 0) + [nci(0)]
    assert account(run(rows), '3.11.01')['analytic_value'] is None
    with pytest.raises(ValueError):
        AccountingControls(None, {'owners_total_without_nci': {}})


def test_engine_labels_the_hypothesis():
    from marketdata.analytics.knowledge_quarters import KnowledgeQuarters
    from marketdata.analytics.comparability_policy import result_metadata
    out = run(attribution(70, 0, 0) + [nci(0)], RULE)['accounts'].with_columns(pl.lit('doc|1').alias('document_key'))
    rows = out.to_dicts()
    docs = [{'document_key': 'doc|1', 'company_id': 'X', 'reference_date': '2021-06-30', 'document_type': 'ITR', 'filing_date': '2021-08-01',
             'filing_version': 1, 'has_original': True}]
    e = KnowledgeQuarters(rows, docs, docs[0])
    mapping = {'variable': 'owners', 'kind': 'flow', 'statements': ['DRE'], 'code': '3.11.01', 'names': ['Atribuído a Sócios da Empresa Controladora']}
    cell = e.reported(mapping, '2021-01-01', '2021-06-30')
    assert cell.value == Decimal(70) and cell.calculation['control_assumption']['hypothesis'] == 'owners_equal_total_no_nci_proven'
    metadata = result_metadata(cell, e)
    assert metadata['evidence_class'] == 'control_hypothesis' and 'owners_equal_total_no_nci_proven' in metadata['calculation_warnings']
    assert metadata['hypothesis_dependent']
