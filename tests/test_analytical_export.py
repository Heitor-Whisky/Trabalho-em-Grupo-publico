import io,json
import polars as pl
import pytest
from marketdata.services.analytical_export import read_analytical,export_bytes


def test_analytical_filters_nulls_decimal_and_nested_provenance(tmp_path):
    frame=pl.DataFrame(dict(company_id=['a','a','b'],reference_date=['2023-03-31','2023-06-30','2023-03-31'],
        variable=['roic','roic_proxy','roic'],value=[None,.2,None],value_decimal=[None,'0.20000000000000001',None],
        status=['restricted','proxy','restricted'],reasons=[['missing_tax'],[],['missing_tax']]))
    source=tmp_path/'source.parquet';frame.write_parquet(source)
    selected=read_analytical(source,['a'],start='2023-03-31',end='2023-06-30')
    assert selected.height==2 and selected['value'].null_count()==1
    assert pl.read_parquet(io.BytesIO(export_bytes(selected))).equals(selected)
    csv=pl.read_csv(io.BytesIO(export_bytes(selected,'csv')))
    assert json.loads(csv['reasons'][0])==['missing_tax']
    assert '0.20000000000000001' in export_bytes(selected,'csv').decode('utf-8-sig')
    with pytest.raises(ValueError,match='invertido'):read_analytical(source,start='2024-01-01',end='2023-01-01')
    with pytest.raises(ValueError):export_bytes(frame,'invalid')


def test_rejects_incompatible_schema(tmp_path):
    source=tmp_path/'source.parquet';pl.DataFrame({'x':[1]}).write_parquet(source)
    with pytest.raises(ValueError,match='esquema'):read_analytical(source)


def test_explicit_definition_and_tax_method_filters(tmp_path):
    source=tmp_path/'variants.parquet'
    pl.DataFrame(dict(company_id=['a']*3,reference_date=['2023-12-31']*3,variable=['roic','roic_proxy','roic_research'],
        value=[None,.2,.3],status=['restricted','proxy','estimate'],reasons=[['unknown'],[],[]],
        definition_kind=['preserved_legacy','preserved_legacy','research_estimate'],research_tax_method=[None,None,'effective_total'],
        definition_id=['r9strict','r9proxy','r10research'])).write_parquet(source)
    assert read_analytical(source,tax_methods=['effective_total'])['variable'].to_list()==['roic_research']
    assert read_analytical(source,definition_kinds=['preserved_legacy']).height==2
    assert read_analytical(source,definition_ids=['r9proxy'])['value'][0]==.2


def test_integration_preserves_both_definitions_and_checks_observation_key(tmp_path):
    from marketdata.services.analytical_export import integrate_analytical
    current=tmp_path/'current.parquet';old=tmp_path/'old.parquet'
    f=pl.DataFrame(dict(company_id=['C'],reference_date=['2023-12-31'],knowledge_date=['2024-02-01'],observation_document=['D'],
        consolidated=[True],variable=['ebit'],value=[None],status=['restricted'],reasons=[['scope']]))
    f.write_parquet(current);f.with_columns(pl.lit(10).alias('value')).write_parquet(old)
    result=integrate_analytical(current,{'previous':old},tmp_path/'long.parquet',tmp_path/'wide.parquet')
    wide=pl.read_parquet(tmp_path/'wide.parquet')
    assert result['observations']==1 and wide['ebit'][0] is None and wide['previous__ebit'][0]==10
    f.with_columns(pl.lit('2025-01-01').alias('knowledge_date')).write_parquet(old)
    with pytest.raises(ValueError,match='cutoff'):integrate_analytical(current,{'previous':old},tmp_path/'bad.parquet',tmp_path/'badwide.parquet')


def test_integration_bounds_lineage_row_groups_without_truncating(tmp_path):
    import pyarrow.parquet as pq
    from marketdata.services.analytical_export import integrate_analytical
    n=5000
    frame=pl.DataFrame({'company_id':[str(i) for i in range(n)],
        'reference_date':['2023-12-31']*n,'knowledge_date':['2024-02-01']*n,
        'observation_document':['D']*n,'consolidated':[True]*n,
        'variable':['flow']*n,'value':[1.0]*n,'calculation_json':['{"evidence":"'+('x'*1500)+'"}']*n})
    source=tmp_path/'source.parquet';frame.write_parquet(source)
    output=tmp_path/'long.parquet'
    integrate_analytical(source,{},output,tmp_path/'wide.parquet')
    meta=pq.ParquetFile(output).metadata
    assert max(meta.row_group(i).num_rows for i in range(meta.num_row_groups))<=2048
    assert pl.read_parquet(output).select(frame.columns).sort('company_id').equals(frame.sort('company_id'))


def test_write_by_company_refuses_null_company_and_dictionary_columns(tmp_path):
    import polars as pl
    import pytest
    from marketdata.services.analytical_export import _write_by_company
    frame = pl.DataFrame({"company_id": ["A", None], "v": [1, 2]}).lazy()
    with pytest.raises(ValueError, match="without company_id"):
        _write_by_company(frame, ["A"], tmp_path / "x.parquet")
    frame = pl.DataFrame({"company_id": ["A"], "c": ["x"]}).with_columns(pl.col("c").cast(pl.Categorical)).lazy()
    with pytest.raises(ValueError, match="Dictionary-encoded"):
        _write_by_company(frame, ["A"], tmp_path / "y.parquet")


def _contract_inputs(tmp_path):
    import json
    rows = []
    for company in ['A', 'B', 'C']:
        for ref in ['2023-03-31', '2023-06-30', '2023-09-30', '2023-12-31']:
            for variable, value in [('ebit', 10.0), ('revenue', 100.0), ('margin', None)]:
                rows.append(dict(company_id=company, reference_date=ref, knowledge_date=ref, observation_document=company + ref,
                                 consolidated=True, variable=variable, value=value,
                                 value_decimal=None if value is None else str(value), status='available',
                                 reasons=[], formula='old', canonical_components=[ref], component_documents=[company + ref],
                                 calculation_json='{"x": "' + company + ref + variable + '"}'))
    current = tmp_path / 'current.parquet'
    pl.DataFrame(rows).write_parquet(current)
    contract = tmp_path / 'contract.json'
    contract.write_text(json.dumps({'schema_version': 1, 'version': 'c1', 'recipes': [
        {'variable': 'margin', 'components': ['ebit', 'revenue'], 'operation': 'ratio', 'formula': 'ebit/revenue'}]}), 'utf8')
    return current, contract


def test_parallel_integration_writes_the_same_outputs(tmp_path):
    from concurrent.futures import ThreadPoolExecutor
    from marketdata.services.analytical_export import integrate_analytical
    current, contract = _contract_inputs(tmp_path)
    serial, parallel = tmp_path / 'serial', tmp_path / 'parallel'
    a = integrate_analytical(current, {}, serial / 'long.parquet', serial / 'wide.parquet', contract)
    b = integrate_analytical(current, {}, parallel / 'long.parquet', parallel / 'wide.parquet', contract,
                             workers=2, executor=ThreadPoolExecutor, memory_budget_gb=1e-12)
    assert a == b
    for name in ['long.parquet', 'wide.parquet', 'integration_recipe_changes.parquet',
                 'integration_partitions/A.parquet', 'integration_partitions/C.parquet']:
        assert pl.read_parquet(serial / name).equals(pl.read_parquet(parallel / name)), name
    margins = pl.read_parquet(serial / 'long.parquet').filter(pl.col('variable') == 'margin')['value'].unique().to_list()
    assert margins == [0.1]


def test_write_partitions_matches_the_concatenated_frame(tmp_path):
    from marketdata.services.analytical_export import _write_by_company, _write_partitions
    a, b = tmp_path / 'A.parquet', tmp_path / 'B.parquet'
    pl.DataFrame({'company_id': ['A', 'A'], 'v': [1, 2], 'note': [None, None]}).write_parquet(a)
    pl.DataFrame({'company_id': ['B'], 'v': [3.5], 'note': ['x'], 'only_b': [True]}).write_parquet(b)
    _write_by_company(pl.concat([pl.scan_parquet(a), pl.scan_parquet(b)], how='diagonal_relaxed'), ['A', 'B'], tmp_path / 'old.parquet')
    _write_partitions([a, b], tmp_path / 'new.parquet')
    old, new = pl.read_parquet(tmp_path / 'old.parquet'), pl.read_parquet(tmp_path / 'new.parquet')
    assert new.schema == old.schema and new.equals(old)
