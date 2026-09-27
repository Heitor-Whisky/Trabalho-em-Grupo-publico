import json
from pathlib import Path
import polars as pl
import pytest
from marketdata.services.reintegrate_panel import reintegrate


def test_bounded_consolidation_preserves_schema_and_nulls(tmp_path):
    from marketdata.services.reintegrate_panel import consolidate_partitions
    a=tmp_path/'a.parquet';b=tmp_path/'b.parquet';out=tmp_path/'all.parquet'
    pl.DataFrame({'key':['a'],'value':[None],'lineage':['x'*10000]}).write_parquet(a)
    pl.DataFrame({'key':['b'],'value':[4.],'lineage':['y'],'warning':['known']}).write_parquet(b)
    consolidate_partitions([a,b],out)
    result=pl.read_parquet(out)
    assert result['value'].to_list()==[None,4.]
    assert result['warning'].to_list()==[None,'known']
    assert result['lineage'][0]=='x'*10000


def test_reintegration_resumes_only_signed_partitions(tmp_path):
    source=tmp_path/'source';source.mkdir()
    dates=['2022-12-31','2023-03-31','2023-06-30','2023-09-30']
    rows=[]
    for d in dates:
        for var,value in [('f_quarter',1.),('f_ttm',None)]:
            rows.append(dict(company_id='C',reference_date=d,variable=var,value=value,
                knowledge_date=d,consolidated=True,unit='BRL',comparability_policy_sha256='B',
                canonical_components=[d],component_documents=[d],calculation_json='{}',
                reasons=[],hypotheses_json='[]',pending_checks=[]))
    pl.DataFrame(rows).write_parquet(source/'C.parquet')
    contract=dict(schema_version=1,version='v1',accepted_quarters=dict(schema_version=1,
        version='v1',mode='accepted_series_complete',flows=[dict(quarter='f_quarter',ttm='f_ttm',kind='additive_flow')]))
    (tmp_path/'contract.json').write_text(json.dumps(contract),'utf8')
    config=tmp_path/'config.json';config.write_text(json.dumps(dict(source_partitions='source',output='out',contract='contract.json',workers=1)),'utf8')
    assert reintegrate(config)['recomputed']==1
    assert reintegrate(config)['reused']==1
    frame=pl.read_parquet(tmp_path/'out/analytical_wide.parquet')
    assert frame['f_ttm'].to_list()==[None,None,None,4.]
    contract['version']='v2';(tmp_path/'contract.json').write_text(json.dumps(contract),'utf8')
    with pytest.raises(ValueError,match='Changed inputs/code/contract'):reintegrate(config)


def test_reintegration_ui_exposes_same_contract(tmp_path):
    from streamlit.testing.v1 import AppTest
    (tmp_path/'contract.json').write_text(json.dumps(dict(version='v2',accepted_quarters={'mode':'accepted_series_complete'})),'utf8')
    config=tmp_path/'cfg.json';config.write_text(json.dumps(dict(contract='contract.json',output='out',source_partitions='source')),'utf8')
    at=AppTest.from_file(str(Path(__file__).resolve().parents[1]/'ui/pages/10_derivados.py'),default_timeout=20).run()
    at.text_input(key='reintegrate_config').set_value(str(config)).run()
    assert not at.exception
    assert any('disponibilidade' in x.value for x in at.info)
    assert at.button(key='reintegrate_run')
