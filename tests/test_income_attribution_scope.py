"""A total is not interchangeable with its attribution or another window."""
from decimal import Decimal
import polars as pl
from test_accounting_controls import row, attribution, run, rule

def bridge(total=70):
    return [row('3.07',100),row('3.08',total-100),row('3.09',total),row('3.10',0)]

def value(out,code):
    return out['accounts'].filter(pl.col('account_code')==code)['analytic_value'][0]

def test_supported_reported_total_not_replaced_and_owners_not_invented():
    out=run(attribution(70,0,0)+bridge())
    assert value(out,'3.11')==70
    assert value(out,'3.11.01') is None and value(out,'3.11.02') is None
    rows=out['accounts'];assert rows.filter(pl.col('account_code')=='3.11.01')['raw_analytic_value'][0]==0
    c=out['controls'].filter(pl.col('control')=='income_attribution').row(0,named=True)
    assert c['status']=='divergence' and c['resolution']=='reported_total_supported_attribution_unresolved'
    assert len(c['supporting_control_ids'])==3

def test_nonzero_mismatch_does_not_identify_wrong_attribution():
    out=run(attribution(70,65,7)+bridge())
    assert value(out,'3.11')==70 and value(out,'3.11.01') is None

def test_conflicting_total_and_missing_bridge_remain_restricted():
    assert value(run(attribution(71,0,0)+bridge()),'3.11') is None
    assert value(run(attribution(70,0,0)+bridge()[:-1]),'3.11') is None

def test_negative_and_zero_reported_values_preserved():
    assert value(run(attribution(-70,0,0)+bridge(-70)),'3.11')==Decimal(-70)
    assert value(run(attribution(0,2,3)+bridge(0)),'3.11')==0

def test_documentary_restriction_not_overridden():
    rows=attribution(70,0,0)+bridge();r=rule(rows[0]);r.pop('corrected_value');r['action']='restrict'
    assert value(run(rows,{'rules':[r]}),'3.11') is None

def test_source_value_conflict_not_overridden_by_arithmetic():
    rows=attribution(70,0,0)+bridge()
    rows[0]['quality_status']='value_conflict'
    rows[0]['analytic_value']=None
    assert value(run(rows),'3.11') is None

def test_same_document_current_window_not_infected_by_bad_comparative():
    current=attribution(70,68,2)+bridge()
    comparative=[r|{'canonical_id':r['canonical_id']+'prior','start_date':'2020-01-01','end_date':'2020-06-30','exercise_order':'PENÚLTIMO'} for r in attribution(71,0,0)+bridge()]
    out=run(current+comparative)['accounts']
    assert out.filter((pl.col('account_code')=='3.11') & (pl.col('exercise_order')=='ÚLTIMO'))['analytic_value'][0]==70
    assert out.filter((pl.col('account_code')=='3.11') & (pl.col('exercise_order')=='PENÚLTIMO'))['analytic_value'][0] is None

def test_other_window_scope_version_cannot_support_total():
    for key,v in [('start_date','2021-04-01'),('consolidated',False),('filing_version',2),('document_id','other')]:
        rows=bridge();rows[0][key]=v
        assert value(run(attribution(70,0,0)+rows),'3.11') is None

def test_later_evidence_and_repeated_transformation():
    from marketdata.services.accounting_controls import AccountingControls
    rows=attribution(70,0,0)+bridge(71)
    rules=[]
    for r in rows:
        if r['account_code'] in ['3.08','3.09']:
            q=rule(r);q.update(rule_id=r['account_code'],corrected_value='-30' if r['account_code']=='3.08' else '70',evidence_available_date='2021-09-01');rules.append(q)
    svc=AccountingControls({'rules':rules});one=svc.transform(pl.DataFrame(rows));two=svc.transform(one['accounts'])
    assert one['accounts']['analytic_value'].to_list()==two['accounts']['analytic_value'].to_list()
    before=svc.at_cutoff(one['accounts'].to_dicts(),'2021-08-01')
    after=svc.at_cutoff(one['accounts'].to_dicts(),'2021-09-01')
    assert next(r for r in before if r['account_code']=='3.11')['analytic_value'] is None
    assert next(r for r in after if r['account_code']=='3.11')['analytic_value']==70

def test_cli_and_interface_export_same_treated_and_original_values(tmp_path,monkeypatch):
    import io,json,zipfile,subprocess,sys
    import streamlit as st
    from streamlit.testing.v1 import AppTest
    rows=pl.DataFrame(attribution(70,0,0)+bridge())
    source=tmp_path/'source.parquet';rows.write_parquet(source)
    target=tmp_path/'cli'
    subprocess.run([sys.executable,'-B','-X','utf8','-m','marketdata.services.accounting_controls',str(source),str(target)],check=True,capture_output=True)
    monkeypatch.setattr(st,'file_uploader',lambda *a,**k:io.BytesIO(source.read_bytes()) if k.get('key')=='controls_source' else None)
    captured={};original=st.download_button
    def download(label,data,*args,**kwargs):
        if label=='Baixar contas, controles e evidências':captured['zip']=data
        return original(label,data,*args,**kwargs)
    monkeypatch.setattr(st,'download_button',download)
    from pathlib import Path
    app=AppTest.from_file(str(Path('ui/app.py').resolve()),default_timeout=60).run()
    app.switch_page('app_pages/9_controles_contabeis.py').run()
    next(b for b in app.button if b.label=='Validar e preparar exportação').click().run()
    assert not app.exception and not app.error
    with zipfile.ZipFile(io.BytesIO(captured['zip'])) as z:
        ui=pl.read_parquet(io.BytesIO(z.read('accounts.parquet')))
        assert ui.equals(pl.read_parquet(target/'accounts.parquet'))
        assert pl.read_parquet(io.BytesIO(z.read('raw_accounts.parquet'))).equals(rows)
        assert json.loads(z.read('manifest.json'))['service_sha256']
