from decimal import Decimal
import pytest
from marketdata.analytics.account_labels import label_matches, MODE
from marketdata.analytics.knowledge_quarters import KnowledgeQuarters
from marketdata.analytics.comparability_policy import ComparabilityPolicy
from tests.test_knowledge_quarters import row,docs,M


def test_orthography_is_opt_in_and_not_fuzzy_semantics():
    rule={'description_normalization':MODE}
    assert label_matches('  Aquisição de\nIMOBILIZADO ',['Aquisição de Imobilizado'],rule)
    assert not label_matches('Aquisição de empresas',['Aquisição de Imobilizado'],rule)
    assert not label_matches('Aquisição de imobilizado líquido',['Aquisição de imobilizado'],rule)
    assert not label_matches('Aquisição de IMOBILIZADO',['Aquisição de Imobilizado'],{})
    with pytest.raises(ValueError):label_matches('x',['x'],{'description_normalization':'fuzzy'})


def test_only_orthographic_change_can_bridge_same_account():
    rows=[row('2023-03-31','2023-01-01',100,account_name='Receita'),row('2023-06-30','2023-01-01',220,account_name='RECEITA')]
    mapping=M|{'names':['Receita'],'description_normalization':MODE}
    policy=ComparabilityPolicy(dict(schema_version=1,id='B',version='test',mode='continuity_hypothesis',conflict_search='local_structured_and_scoped_catalog',notes_review='only_explicit_catalog_scopes'))
    documents=docs(rows);engine=KnowledgeQuarters(rows,documents,documents[-1],comparability_policy=policy)
    result=engine.quarter(mapping,'2023-06-30')
    assert result.value==Decimal(120)
    assert rows[1]['account_name']=='RECEITA'


def test_policy_b_never_enables_individual_implicitly():
    # Public default, used explicitly by the productive research services.
    rows=[row('2023-03-31','2023-01-01',100,consolidated=False)]
    policy=ComparabilityPolicy(dict(schema_version=1,id='B',version='test',mode='continuity_hypothesis',conflict_search='local_structured_and_scoped_catalog',notes_review='only_explicit_catalog_scopes'))
    d=docs(rows);engine=KnowledgeQuarters(rows,d,d[0],comparability_policy=policy)
    assert engine.consolidated is True and engine.quarter(M,'2023-03-31').value is None


def test_optional_accent_equivalence_preserves_economic_words_and_projection():
    import polars as pl
    from marketdata.analytics.account_labels import ACCENT_MODE, normalized_label, normalized_label_expression
    rule={'description_normalization':ACCENT_MODE}
    labels=['Aquisição de Imobilizado','Depreciação e Amortização']
    values=['  AQUISICAO de IMOBILIZADO ','Depreciac\u0327a\u0303o e AMORTIZACAO','Aquisição de empresas','Aquisição de imobilizado líquido','(-) Depreciação e Amortização']
    assert [label_matches(v,labels,rule) for v in values]==[True,True,False,False,False]
    assert not label_matches(values[0],labels,{'description_normalization':MODE})
    projected=pl.DataFrame({'name':values}).select(normalized_label_expression(pl.col('name'),ACCENT_MODE))['name'].to_list()
    assert projected==[normalized_label(v,ACCENT_MODE) for v in values]
