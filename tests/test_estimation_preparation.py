import copy
import pandas as pd
import numpy as np
import pytest
from marketdata.services.estimation_preparation import prepare_frame,descriptive_tables


@pytest.fixture
def inputs():
    rows=[];metadata=[]
    for company in ['A','B']:
        for date in ['2022-03-31','2022-06-30','2022-09-30','2022-12-31']:
            ref=pd.Timestamp(date);signal=ref+pd.Timedelta(days=40);entry=signal+pd.Timedelta(days=1);target=entry+pd.DateOffset(months=3)
            row=dict(company_id=company,reference_date=date,knowledge_date=str(signal.date()),observation_document=company+date,
             filing_version=1,assets=100.,ratio=-.2,presence=.99,coverage_fraction=1.,full_history=True,calculable=True,
             instrument_id=company+'I',provider_symbol=company+'.SA',selection_status='selected',occurrence_start='2020-01-01',occurrence_end='2025-12-31',
             return_yahoo_adj_3m=0.,entry_3m=entry,target_3m=target,exit_3m=target,entry_adjusted_3m=10.,exit_adjusted_3m=10.,
             technical_available_3m=True,entry_b3_business_observed_3m=True,exit_b3_business_observed_3m=True)
            rows.append(row)
            for v in ['assets','ratio']:
                metadata.append(dict(company_id=company,reference_date=date,variable=v,value=row[v],result_available_from=str(signal.date()),result_known_at_observation_cutoff=True,accepted_series_source_scopes=['True']))
    cfg=dict(horizon_months=3,reference_start='2011-01-01',reference_end='2025-12-31',market_coverage_end='2025-12-30',assessment_date='2026-09-26',
      maximum_statement_age_days=365,minimum_presence=.95,minimum_liquidity_coverage=1.,require_b3_endpoints=True,exclude_mixed_scope_features=True,
      positive_denominators=['assets'],features=[dict(source='assets',name='ln_assets',transform='log_positive'),dict(source='ratio',name='ratio_pct',transform='percent')])
    return pd.DataFrame(rows),pd.DataFrame(metadata),cfg


def test_originals_zero_returns_and_negative_features_preserved(inputs):
    d,m,cfg=inputs;before=d.copy(deep=True)
    audit,s,loss=prepare_frame(d,m,cfg)
    pd.testing.assert_frame_equal(d,before)
    assert len(s)==8 and not s.duplicated(['company_id','signal_period']).any()
    assert (s.return_future_pct==0).all() and (s.ratio_pct==-20).all()
    assert np.allclose(s.ln_assets,np.log(100))


def test_field_specific_timing_and_scope_only_used_features(inputs):
    d,m,cfg=inputs
    # An unused late/mixed variable must not eliminate any observation.
    unused=m.iloc[[0]].assign(variable='unused',result_available_from='2030-01-01',result_known_at_observation_cutoff=False)
    unused['accepted_series_source_scopes']=[['False','True']]
    assert len(prepare_frame(d,pd.concat([m,unused]),cfg)[1])==8
    m.loc[0,'result_available_from']='2030-01-01' # Date wins even if flag claims known.
    a,s,_=prepare_frame(d,m,cfg)
    assert len(s)==7 and 'feature_not_known_at_signal' in a.exclusion_reasons.iloc[0]
    m.loc[0,'result_available_from']=d.knowledge_date.iloc[0]
    m.at[1,'accepted_series_source_scopes']=['False','True']
    assert len(prepare_frame(d,m,cfg)[1])==7


def test_dedup_keeps_latest_reference_before_feature_selection(inputs):
    d,m,cfg=inputs
    for col in ['knowledge_date','entry_3m','target_3m','exit_3m']:d.loc[0,col]=d.loc[1,col]
    # Latest reference has a missing feature; do not substitute the older row.
    d.loc[1,'ratio']=np.nan;m.loc[(m.company_id=='A')&(m.reference_date==d.reference_date.iloc[1])&(m.variable=='ratio'),'value']=np.nan
    a,s,_=prepare_frame(d,m,cfg)
    assert len(s)==6
    assert a.primary_exclusion.iloc[0]=='repeated_investment_window'
    assert a.primary_exclusion.iloc[1]=='missing_or_invalid_feature'


def test_invalid_price_does_not_become_zero_and_endpoint_policy(inputs):
    d,m,cfg=inputs;d.loc[0,'entry_adjusted_3m']=0
    d.loc[1,'entry_b3_business_observed_3m']=False
    a,s,_=prepare_frame(d,m,cfg)
    assert len(s)==6 and 'invalid_prices_or_dates' in a.exclusion_reasons.iloc[0]
    assert len(prepare_frame(d,m,{**cfg,'require_b3_endpoints':False})[1])==7


def test_2025_fundamentals_retained_and_horizon_classified(inputs):
    d,m,cfg=inputs
    d.loc[0,'entry_3m']=pd.Timestamp('2025-11-01');d.loc[0,'target_3m']=pd.Timestamp('2026-02-01');d.loc[0,'exit_3m']=pd.NaT
    d.loc[0,'return_yahoo_adj_3m']=np.nan;d.loc[0,'technical_available_3m']=False
    a,s,_=prepare_frame(d,m,cfg)
    assert a.horizon_state.iloc[0]=='target_elapsed_outside_market_coverage'
    assert len(a)==8 and len(s)==7
    assert prepare_frame(d,m,{**cfg,'assessment_date':'2026-01-01'})[0].horizon_state.iloc[0]=='horizon_not_matured'


def test_duplicate_keys_and_metadata_conflict_fail(inputs):
    d,m,cfg=inputs
    with pytest.raises(ValueError,match='Duplicate company'):prepare_frame(pd.concat([d,d.iloc[[0]]]),m,cfg)
    with pytest.raises(ValueError,match='Duplicate variable'):prepare_frame(d,pd.concat([m,m.iloc[[0]]]),cfg)
    m.loc[0,'value']=999
    with pytest.raises(ValueError,match='metadata mismatch'):prepare_frame(d,m,cfg)


def test_fiscal_reference_is_not_shifted_and_signal_quarter_is_explicit(inputs):
    d,m,cfg=inputs;old=d.reference_date.iloc[0];d.loc[0,'reference_date']='2022-02-28'
    m.loc[(m.company_id=='A')&(m.reference_date==old),'reference_date']='2022-02-28'
    a,s,_=prepare_frame(d,m,cfg)
    assert a.reference_date.iloc[0]=='2022-02-28' and a.non_civil_accounting_end.iloc[0]
    assert a.signal_period.iloc[0]=='2022Q2'


def test_liquidity_missing_or_future_window_and_age_limit(inputs):
    d,m,cfg=inputs
    d['window_end']=pd.to_datetime(d.knowledge_date)-pd.Timedelta(days=1)
    d.loc[0,'window_end']=pd.NaT
    d.loc[1,'window_end']=pd.Timestamp(d.knowledge_date.iloc[1])
    audit,s,_=prepare_frame(d,m,cfg)
    assert len(s)==6
    assert audit.primary_exclusion.iloc[:2].eq('invalid_liquidity_timing').all()
    d.loc[:1,'window_end']=pd.to_datetime(d.loc[:1,'knowledge_date'])-pd.Timedelta(days=1)
    assert len(prepare_frame(d,m,{**cfg,'maximum_statement_age_days':30})[1])==0
    assert len(prepare_frame(d,m,{**cfg,'maximum_statement_age_days':None})[1])==8


def test_presence_unknown_is_not_zero_and_threshold_is_inclusive(inputs):
    d,m,cfg=inputs
    d.loc[0,'presence']=.95;d.loc[1,'presence']=np.nan;d.loc[2,'presence']=.94999
    audit,s,_=prepare_frame(d,m,cfg)
    assert len(s)==6 and audit.included_main.iloc[0]
    assert pd.isna(audit.presence.iloc[1])
    assert audit.primary_exclusion.iloc[1:3].eq('liquidity_unavailable_or_below_threshold').all()


def test_resume_requires_matching_signature_and_unchanged_outputs(tmp_path):
    import hashlib
    import json
    from pathlib import Path
    from marketdata.services import estimation_preparation as service
    out=tmp_path/'out';out.mkdir()
    config=tmp_path/'config.json';cfg={'inputs':{},'output':'out'}
    config.write_text(json.dumps(cfg),encoding='utf8')
    product=out/'example.csv';product.write_text('value\n1\n',encoding='utf8')
    signature=hashlib.sha256(json.dumps(dict(cfg=cfg,inputs={},code=service.code_signature('marketdata.services.estimation_preparation')),sort_keys=True).encode()).hexdigest()
    manifest={'signature':signature,'outputs':{'example.csv':service.compute_file_sha256(product)},'summary':{}}
    (out/'manifest.json').write_text(json.dumps(manifest),encoding='utf8')
    assert service.execute(config)==manifest
    product.write_text('value\n2\n',encoding='utf8')
    with pytest.raises(ValueError,match='delivery changed'):service.execute(config)
    cfg['minimum_presence']=.8;config.write_text(json.dumps(cfg),encoding='utf8')
    with pytest.raises(ValueError,match='Changed configuration'):service.execute(config)


def test_public_cli_uses_same_preparation_service(monkeypatch,capsys):
    import sys
    from marketdata import cli
    from marketdata.services import estimation_preparation as service
    called=[]
    def fake(config):
        called.append(str(config));return {'summary':{'observations':1}}
    monkeypatch.setattr(service,'execute',fake)
    monkeypatch.setattr(sys,'argv',['marketdata','prepare-estimation','example.json'])
    cli.main()
    assert called==['example.json']
    assert 'observations' in capsys.readouterr().out


@pytest.fixture
def profit_inputs(inputs):
    d,m,c=inputs
    d['profit']=10.;d['prior_assets']=80.;d['avg_assets']=90.;d['roa']=d.profit/d.avg_assets;d['debt']=40.
    records=[]
    for row in d.to_dict('records'):
        for variable in ['profit','prior_assets','avg_assets','roa','debt','assets','ratio']:
            records.append(dict(company_id=row['company_id'],reference_date=row['reference_date'],variable=variable,value=row[variable],result_available_from=row['knowledge_date'],result_known_at_observation_cutoff=True,accepted_series_source_scopes=['True'],source_consolidated=True,unit='ratio' if variable in ['roa','ratio'] else 'BRL'))
    m=pd.DataFrame(records)
    c['features']=[dict(source='roa',name='roa_pct',transform='percent',dependencies=['profit','avg_assets','assets','prior_assets'],checks=[dict(operation='ratio',target='roa',numerator='profit',denominator='avg_assets'),dict(operation='mean',target='avg_assets',left='assets',right='prior_assets')]),dict(source='debt',denominator='assets',name='debt_pct',transform='ratio_percent',component_units={'debt':'BRL','assets':'BRL'}),dict(source='ratio',name='optional_pct',transform='percent',required=False)]
    c['positive_denominators']=['assets','avg_assets']
    return d,m,c


def set_component(d,m,i,variable,value):
    d.loc[i,variable]=value
    m.loc[(m.company_id==d.company_id.iloc[i])&(m.reference_date==d.reference_date.iloc[i])&(m.variable==variable),'value']=value


def test_profit_losses_zero_debt_and_optional_absence(profit_inputs):
    d,m,c=profit_inputs
    for i,profit in enumerate([-9.,0.]):
        set_component(d,m,i,'profit',profit);set_component(d,m,i,'roa',profit/90)
    set_component(d,m,0,'debt',0.)
    set_component(d,m,1,'debt',200.)
    set_component(d,m,2,'ratio',np.nan)
    a,s,_=prepare_frame(d,m,c)
    assert len(s)==8
    assert s.roa_pct.iloc[0]==-10 and s.roa_pct.iloc[1]==0
    assert s.debt_pct.iloc[0]==0 and s.debt_pct.iloc[1]==200
    assert pd.isna(s.optional_pct.iloc[2])
    assert d.profit.iloc[0]==-9


def test_missing_profit_invalid_assets_and_formula_mismatch(profit_inputs):
    d,m,c=profit_inputs
    set_component(d,m,0,'profit',np.nan)
    set_component(d,m,1,'assets',0.)
    set_component(d,m,2,'roa',.99)
    a,s,_=prepare_frame(d,m,c)
    assert len(s)==5
    assert 'missing_or_invalid_feature' in a.exclusion_reasons.iloc[0]
    assert 'invalid_denominator' in a.exclusion_reasons.iloc[1]
    assert 'inconsistent_feature_components' in a.exclusion_reasons.iloc[2]


def test_component_temporal_unit_and_scope_propagation(profit_inputs):
    d,m,c=profit_inputs
    pick=lambda i,v:(m.company_id==d.company_id.iloc[i])&(m.reference_date==d.reference_date.iloc[i])&(m.variable==v)
    m.loc[pick(0,'debt'),'result_available_from']='2030-01-01'
    m.loc[pick(1,'profit'),'result_available_from']='2030-01-01'
    m.loc[pick(2,'prior_assets'),'result_available_from']='2030-01-01'
    # Optional future information is flagged but does not eliminate the row.
    m.loc[pick(3,'ratio'),'result_available_from']='2030-01-01'
    m.loc[pick(4,'debt'),'unit']='USD'
    ix=m.index[pick(5,'debt')][0];m.at[ix,'accepted_series_source_scopes']=[];m.at[ix,'source_consolidated']=False
    a,s,_=prepare_frame(d,m,c)
    assert len(s)==3 and a.included_main.iloc[3]
    assert not a.optional_pct_known_at_signal.iloc[3]
    assert a.debt_pct_available_from.iloc[0]==pd.Timestamp('2030-01-01')
    assert a.debt_pct_mixed_scope.iloc[5]


def test_ratio_unit_guard_without_other_formula_checks(profit_inputs):
    d,m,c=profit_inputs;c['features']=[c['features'][1]]
    m.loc[(m.company_id=='A')&(m.reference_date==d.reference_date.iloc[0])&(m.variable=='debt'),'unit']='USD'
    a,s,_=prepare_frame(d,m,c)
    assert len(s)==7 and a.primary_exclusion.iloc[0]=='inconsistent_feature_components'


def with_gap_flags(d, states):
    d = d.copy()
    d['ratio__gap'] = states
    d['ratio__gap_cause'] = ['source_refiled_after_cutoff' if s == 'internal' else None for s in states]
    return d


def test_internal_gap_policy_flags_or_excludes_with_cause(inputs):
    from marketdata.services.estimation_preparation import sample_gaps
    d,m,cfg=inputs
    # A-2022-06-30 is a sandwich gap of the feature: value missing, cause mapped.
    d.loc[1,'ratio']=np.nan;m.loc[(m.company_id=='A')&(m.reference_date=='2022-06-30')&(m.variable=='ratio'),'value']=np.nan
    d=with_gap_flags(d,['available','internal']+['available']*6)
    a,s,loss=prepare_frame(d,m,{**cfg,'internal_gap_policy':{'mode':'flag','variables':['ratio']}})
    assert len(s)==7 and a.primary_exclusion.iloc[1]=='missing_or_invalid_feature'
    assert a.feature_internal_gap_causes.iloc[1]=='ratio:source_refiled_after_cutoff'
    a,s,loss=prepare_frame(d,m,{**cfg,'internal_gap_policy':{'mode':'exclude','variables':['ratio']}})
    assert len(s)==7 and a.primary_exclusion.iloc[1]=='core_internal_gap_in_feature'
    assert loss.set_index('step').loc['core_internal_gap_in_feature','removed']==1
    holes=sample_gaps(a,s)
    assert holes.to_dict('records')[0]['reason']=='core_internal_gap_in_feature' and len(holes)==1


def test_internal_gap_policy_requires_flag_columns(inputs):
    d,m,cfg=inputs
    with pytest.raises(ValueError,match='sinalização'):
        prepare_frame(d,m,{**cfg,'internal_gap_policy':{'mode':'flag','variables':['ratio']}})
    with pytest.raises(ValueError,match='internal_gap_policy'):
        prepare_frame(with_gap_flags(d,['available']*8),m,{**cfg,'internal_gap_policy':{'mode':'drop','variables':['ratio']}})


def test_collinearity_uses_complete_cases_with_optional_missing():
    rng=np.random.default_rng(1)
    s=pd.DataFrame({'company_id':['A']*10+['B']*10,'y':rng.normal(size=20),'x1':rng.normal(size=20),'x2':rng.normal(size=20)})
    s.loc[3,'x2']=np.nan
    stats,corr,within,vifs=descriptive_tables(s,[],['y','x1','x2'])
    assert set(vifs.n)=={19} and vifs.vif.notna().all()
    assert set(vifs.transformation)=={'levels','demeaned_company'} and 'set' not in vifs  # the table of earlier versions


def test_collinearity_sets_use_the_rows_complete_in_each_set():
    """v15.5 collinearity_sets: one VIF table per regressor set, on its complete rows, without the dependents."""
    rng=np.random.default_rng(2)
    s=pd.DataFrame({'company_id':['A']*10+['B']*10,'signal_date':list(pd.date_range('2020-03-31',periods=10,freq='QE'))*2,
                    'y':rng.normal(size=20),'ret_alt':rng.normal(size=20),'x1':rng.normal(size=20),'x2':rng.normal(size=20),'x3':rng.normal(size=20)})
    s['complete_a']=True;s['complete_b']=[True]*15+[False]*5
    vifs=descriptive_tables(s,[],['y','ret_alt','x1','x2','x3'],{'a':['x1','x2'],'b':['x1','x2','x3']})[3]
    assert set(vifs.variable)=={'x1','x2','x3'} and set(vifs.set)=={'a','b'}  # ret_alt, a dependent, is not a regressor
    assert set(vifs.loc[vifs.set.eq('a'),'n'])=={20} and set(vifs.loc[vifs.set.eq('b'),'n'])=={15}
    assert set(vifs.transformation)=={'levels','demeaned_date','demeaned_company'}


def test_exclusion_flag_removes_only_flagged_rows_with_its_own_code(inputs):
    d,m,cfg=inputs
    d['growth__prior_restated']=[True,None,False,False,False,False,False,False]
    flag=dict(column='growth__prior_restated',code='prior_year_restated',explanation='Ano anterior reapresentado depois')
    audit,s,loss=prepare_frame(d,m,{**cfg,'exclusion_flags':[flag]})
    assert len(s)==7 and audit.primary_exclusion.iloc[0]=='prior_year_restated'
    assert loss[loss.step=='prior_year_restated'].iloc[0].explanation=='Ano anterior reapresentado depois'
    with pytest.raises(ValueError,match='ausente'):prepare_frame(d,m,{**cfg,'exclusion_flags':[flag|{'column':'nope'}]})
    with pytest.raises(ValueError,match='já existe'):prepare_frame(d,m,{**cfg,'exclusion_flags':[flag|{'code':'stale_statement'}]})


def test_exclusion_flag_values_and_column_lists(inputs):
    d,m,cfg=inputs
    d['route_a']=['accepted_vintages']+['reported']*7
    d['route_b']=['reported']*3+['accepted_vintages']+['continuity_hypothesis']*3+[None]
    flag=dict(column=['route_a','route_b'],values=['accepted_vintages'],code='accepted_series',explanation='Série aceita de outra safra')
    audit,s,_=prepare_frame(d,m,{**cfg,'exclusion_flags':[flag]})
    assert len(s)==6 and set(audit.index[audit.primary_exclusion.eq('accepted_series')])=={0,3}
    with pytest.raises(ValueError,match='repetidos'):prepare_frame(d,m,{**cfg,'exclusion_flags':[flag,flag]})


def test_v13_labels_split_the_liquidity_step_by_cause_with_the_same_rows(inputs):
    d,m,cfg=inputs
    d['selection_reason']='on_selected'
    d.loc[0,'selection_reason']='no_yahoo_series';d.loc[0,'presence']=np.nan;d.loc[0,'calculable']=False
    d.loc[1,'full_history']=False
    d.loc[2,'presence']=.5
    d.loc[3,'selection_reason']='no_listed_candidate'
    d['window_end']=pd.to_datetime(d.knowledge_date)-pd.Timedelta(days=1);d.loc[3,'window_end']=pd.NaT
    old,s_old,_=prepare_frame(d,m,cfg)
    new,s_new,_=prepare_frame(d,m,{**cfg,'diagnostic_labels':'v13'})
    assert len(s_old)==len(s_new) and old.included_main.equals(new.included_main)
    assert list(new.primary_exclusion.iloc[:4])==['no_provider_price_series','liquidity_history_incomplete','liquidity_below_threshold','no_listed_candidate']
    assert old.primary_exclusion.iloc[:3].eq('liquidity_unavailable_or_below_threshold').all()
    assert old.primary_exclusion.iloc[3]=='invalid_liquidity_timing'


def test_v14_history_label_follows_the_formation_reason(inputs):
    d,m,cfg=inputs
    d['selection_reason']='on_selected'
    d.loc[0,'selection_reason']='below_threshold';d.loc[0,'full_history']=False;d.loc[0,'presence']=.5
    d.loc[1,'selection_reason']='history_incomplete';d.loc[1,'full_history']=False
    v13,_,_=prepare_frame(d,m,{**cfg,'diagnostic_labels':'v13'})
    v14,_,_=prepare_frame(d,m,{**cfg,'diagnostic_labels':'v14'})
    assert list(v13.primary_exclusion.iloc[:2])==['liquidity_history_incomplete','liquidity_history_incomplete']
    assert list(v14.primary_exclusion.iloc[:2])==['liquidity_below_threshold','liquidity_history_incomplete']
    assert v13.included_main.equals(v14.included_main)
