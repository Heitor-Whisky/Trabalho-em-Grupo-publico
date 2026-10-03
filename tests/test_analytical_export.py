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
