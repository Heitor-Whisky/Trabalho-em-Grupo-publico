"""Configurable, local-only preparation of an estimation sample from a frozen panel.

Does not extract accounts, repair prices, estimate return regressions or choose
features using significance. Original panel values remain in the audit table.
"""
from pathlib import Path
import argparse
import hashlib
import json
import math
import numpy as np
import pandas as pd
import polars as pl
from marketdata.services.research_preparation import table
from marketdata.utils.files import compute_file_sha256

KEY = ['company_id', 'reference_date']
LABELS = {
 'outside_reference_period':'Referência contábil fora do período configurado',
 'invalid_signal_date':'Data do sinal ausente ou anterior à referência',
 'ambiguous_reference':'Data contábil ambígua identificada na auditoria',
 'repeated_investment_window':'Mesma janela de retorno: mantida referência contábil mais recente',
 'another_signal_in_quarter':'Mais de um sinal no trimestre: mantida divulgação mais recente',
 'stale_statement':'Demonstração ultrapassa a defasagem máxima configurada',
 'liquidity_unavailable_or_below_threshold':'Presença ou cobertura de liquidez insuficiente/desconhecida',
 'instrument_or_return_unavailable':'Instrumento ou retorno tecnicamente indisponível',
 'invalid_prices_or_dates':'Extremos inválidos, datas incompatíveis ou vínculo fora da ocorrência',
 'b3_endpoint_not_observed':'Negócio B3 não observado em pelo menos um extremo',
 'missing_or_invalid_feature':'Regressora ausente ou transformação numericamente inválida',
 'feature_not_known_at_signal':'Regressora sem comprovação de disponibilidade até o sinal',
 'mixed_scope_feature':'Regressora utilizada mistura escopos individual/consolidado',
 'invalid_denominator':'Denominador necessário não positivo ou não finito',
 'invalid_liquidity_timing':'Data final da janela de liquidez ausente ou não anterior ao sinal',
 'inconsistent_feature_components':'Indicador canônico diverge dos componentes da definição configurada',
 'core_internal_gap_in_feature':'Variável configurada em lacuna interna da série (causa mapeada no painel)',
 'endpoint_not_observed':'Negociação não observada no provedor em pelo menos um extremo',
 'insufficient_prior_history':'Companhia ainda sem o mínimo de observações anteriores utilizáveis',
 'benchmark_unavailable':'Retorno do índice de referência indisponível na mesma janela',
}
GAP_MODES = {'flag', 'exclude'}


def _date(values):
    return pd.to_datetime(values,errors='coerce')


def _finite(values):
    return np.isfinite(pd.to_numeric(values,errors='coerce'))


def feature_dependencies(feature):
    return list(dict.fromkeys([feature['source']]+([feature['denominator']] if 'denominator' in feature else [])+feature.get('dependencies',[])))


def _scopes(row):
    values=row.get('accepted_series_source_scopes')
    values=set(str(v) for v in values if v is not None) if isinstance(values,(list,np.ndarray)) else set()
    if not values:
        for col in ['source_consolidated','consolidated']:
            value=row.get(col)
            if pd.notna(value):
                values.add(str(bool(value)));break
    return values


def prepare_frame(panel, metadata, cfg):
    """Pure selection/transform function; deterministic, with every loss retained."""
    d=panel.copy().reset_index(drop=True)
    # One row per observation key; metadata stays keyed by the statement (company, reference),
    # which may serve more than one observation under common formation dates.
    observation_key=cfg.get('observation_key',KEY)
    if d.duplicated(observation_key).any():raise ValueError('Duplicate company/reference keys')
    if metadata.duplicated(KEY+['variable']).any():raise ValueError('Duplicate variable metadata keys')
    h=int(cfg['horizon_months']);features=cfg['features'];vars=[x['source'] for x in features]
    if len(set(x['name'] for x in features))!=len(features):raise ValueError('Duplicate feature output names')
    d['signal_date']=_date(d[cfg.get('signal_column','knowledge_date')]);ref=_date(d.reference_date)
    d['signal_period']=d.signal_date.dt.to_period('Q').astype('string')
    d['signal_period_id']=d.signal_date.dt.year*4+d.signal_date.dt.quarter-1
    d['accounting_year']=ref.dt.year;d['signal_year']=d.signal_date.dt.year
    d['non_civil_accounting_end']=~ref.dt.is_quarter_end
    d['statement_age_days']=(d.signal_date-ref).dt.days
    for out,src in [('entry_date',f'entry_{h}m'),('target_date',f'target_{h}m'),('exit_date',f'exit_{h}m')]:d[out]=_date(d[src])
    d['return_raw']=d[f'return_yahoo_adj_{h}m']
    d['return_future_pct']=d.return_raw*100
    bench=cfg.get('benchmark')
    if bench:
        # Index return over the same entry/exit dates; the excess return is an alternative dependent variable.
        d['benchmark_symbol']=bench['symbol']
        d['benchmark_return_pct']=pd.to_numeric(d[f"{bench['return_column']}_{h}m"],errors='coerce')*100
        d['excess_return_pct']=d.return_future_pct-d.benchmark_return_pct
        d['benchmark_available']=_finite(d.benchmark_return_pct)
    # Alternative returns carried by the panel (e.g. another share of the same company), in percent;
    # they never select rows: the sample is defined by the main return.
    for alt in cfg.get('alternative_returns',[]):
        d[alt['name']]=pd.to_numeric(d[f"{alt['column']}_{h}m"],errors='coerce')*100
    d['entry_adjusted_close']=d[f'entry_adjusted_{h}m'];d['exit_adjusted_close']=d[f'exit_adjusted_{h}m']
    endpoints=cfg.get('endpoint_observed_columns')
    if endpoints:d['endpoints_observed']=d[endpoints[0]].eq(True)&d[endpoints[1]].eq(True)
    else:d['b3_both_endpoints']=d[f'entry_b3_business_observed_{h}m'].eq(True)&d[f'exit_b3_business_observed_{h}m'].eq(True)
    d['return_source']='Yahoo Adjusted Close; cash distributions not added again'
    if f'entry_price_source_{h}m' in d.columns:
        # Panels with supplementary series (B3 total return for instruments without a provider series).
        d['price_source']=d[f'entry_price_source_{h}m']
        d.loc[d.price_source.eq('b3_cotahist_total_return'),'return_source']='B3 COTAHIST close with B3 cash and share events (total return)'
    d['return_direction']='future'
    d['horizon_months']=h
    d['return_available']=_finite(d.return_raw)&d[f'technical_available_{h}m'].eq(True)
    end=pd.Timestamp(cfg['market_coverage_end']);asof=pd.Timestamp(cfg['assessment_date'])
    d['horizon_state']='missing_within_coverage_or_unresolved'
    d.loc[d.target_date.isna(),'horizon_state']='dates_unavailable_to_assess'
    d.loc[d.target_date.gt(end)&d.target_date.le(asof),'horizon_state']='target_elapsed_outside_market_coverage'
    d.loc[d.target_date.gt(asof),'horizon_state']='horizon_not_matured'
    d.loc[d.return_available,'horizon_state']='observed_window'
    missing=pd.Series(False,index=d.index);late=missing.copy();mixed=missing.copy()
    dates=[];inconsistent=missing.copy()
    lookup=pd.MultiIndex.from_frame(d[KEY]);metadata_cache={}
    for v in dict.fromkeys(v for f in features for v in feature_dependencies(f)):
        m=metadata.loc[metadata.variable.eq(v)].set_index(KEY).reindex(lookup).reset_index(drop=True)
        raw=pd.to_numeric(d[v],errors='coerce')
        if not np.isclose(raw,m.value,rtol=1e-12,atol=1e-8,equal_nan=True).all():raise ValueError('Panel/metadata mismatch: '+v)
        metadata_cache[v]=m
    for f in features:
        v=f['source'];name=f['name'];operation=f['transform'];raw=pd.to_numeric(d[v],errors='coerce')
        if operation=='log_positive':d[name]=np.log(raw.where(raw>0))
        elif operation=='percent':d[name]=raw*100
        elif operation=='identity':d[name]=raw
        elif operation=='ratio_percent':
            denominator=pd.to_numeric(d[f['denominator']],errors='coerce')
            d[name]=100*raw.where(_finite(raw))/denominator.where(_finite(denominator)&denominator.gt(0))
        else:raise ValueError('Unknown feature transform: '+operation)
        available=[];known=pd.Series(True,index=d.index);absent=~_finite(d[name]);scope_sets=[set() for _ in d.index]
        for dep in feature_dependencies(f):
            m=metadata_cache[dep];av=_date(m.result_available_from);available.append(av)
            known &= m.result_known_at_observation_cutoff.eq(True)&av.notna()&av.le(d.signal_date)
            absent |= ~_finite(d[dep])
            for i,scope in enumerate(m.apply(_scopes,axis=1)):scope_sets[i].update(scope)
        d[name+'_available_from']=pd.concat(available,axis=1).max(axis=1)
        d[name+'_known_at_signal']=known
        d[name+'_mixed_scope']=[len(s)>1 for s in scope_sets]
        bad=pd.Series(False,index=d.index)
        for component,unit in f.get('component_units',{}).items():
            m=metadata_cache[component]
            bad |= _finite(d[component])&~m['unit'].eq(unit)
        for rule in f.get('checks',[]):
            if rule['operation']=='ratio':expected=d[rule['numerator']]/d[rule['denominator']].where(d[rule['denominator']].gt(0))
            elif rule['operation']=='mean':expected=(d[rule['left']]+d[rule['right']])/2
            else:raise ValueError('Unknown component check')
            # Missing operands stay missing, never interpreted as a disagreement or zero.
            present=_finite(d[rule['target']])&_finite(expected)
            bad |= present&~np.isclose(d[rule['target']],expected,rtol=rule.get('rtol',1e-10),atol=rule.get('atol',1e-10),equal_nan=False)
        d[name+'_components_consistent']=~bad
        if f.get('required',True):
            missing |= absent;late |= ~known;mixed |= d[name+'_mixed_scope'];inconsistent |= bad
            dates.append(d[name+'_available_from'])
    # Internal ("sandwich") gaps of configured panel variables: always flagged
    # with their mapped cause; optionally a dedicated, earlier exclusion step.
    gap=pd.Series(False,index=d.index);policy=cfg.get('internal_gap_policy')
    if policy:
        if policy.get('mode') not in GAP_MODES or not policy.get('variables'):raise ValueError('internal_gap_policy requer mode flag/exclude e variables')
        causes=[[] for _ in d.index]
        for v in policy['variables']:
            state,cause=v+'__gap',v+'__gap_cause'
            if state not in d or cause not in d:raise ValueError('Painel sem sinalização de lacuna para '+v)
            flag=d[state].eq('internal').fillna(False);d[v+'__internal_gap']=flag;gap|=flag
            for i in d.index[flag]:causes[i].append(v+':'+str(d.at[i,cause]))
        d['feature_internal_gap']=gap;d['feature_internal_gap_causes']=[';'.join(c) for c in causes]
    d['model_available_from']=pd.concat(dates,axis=1).max(axis=1)
    d['model_all_known_at_signal']=~late;d['model_any_mixed_scope']=mixed
    # Named feature sets (e.g. basic/expanded): a row is complete for a set when every
    # feature is finite, known at the signal and consistent, whether required or not.
    for label,names in cfg.get('feature_sets',{}).items():
        unknown=[n for n in names if n not in {f['name'] for f in features}]
        if unknown:raise ValueError('feature_sets cita regressoras não configuradas: '+', '.join(unknown))
        complete=pd.Series(True,index=d.index)
        for n in names:
            complete &= _finite(d[n])&d[n+'_known_at_signal']&d[n+'_components_consistent']
            if cfg['exclude_mixed_scope_features']:complete &= ~d[n+'_mixed_scope']
        d['complete_'+label]=complete
    if cfg.get('evaluation_split'):
        d['split']=np.where(d.signal_date.le(pd.Timestamp(cfg['evaluation_split']['construction_end'])),'construction','test')
    denom=pd.Series(False,index=d.index)
    for col in cfg.get('positive_denominators',[]):denom |= ~_finite(d[col])|d[col].le(0)
    # Relative size is only a warning; never an outcome-selected filter.
    for col in cfg.get('small_denominator_fields',[]):
        d[col+'_small_warning']=d[col].gt(0)&(d[col]/d.assets).lt(cfg.get('small_denominator_assets_fraction',.001))
    validprices=(_finite(d.entry_adjusted_close)&d.entry_adjusted_close.gt(0)&_finite(d.exit_adjusted_close)&d.exit_adjusted_close.gt(0))
    validtimes=d.entry_date.gt(d.signal_date)&d.exit_date.ge(d.target_date)&d.target_date.gt(d.entry_date)
    if cfg.get('horizon_mode','calendar_months')=='next_formation_date':
        validtimes &= d.target_date.eq(_date(d.next_formation_date))  # contiguous calendar quarters
    else:
        exact_target=d.entry_date.map(lambda t:t+pd.DateOffset(months=h) if pd.notna(t) else pd.NaT)
        validtimes &= d.target_date.eq(exact_target)
    inside=d.entry_date.ge(_date(d.occurrence_start))&d.exit_date.le(_date(d.occurrence_end))
    identity=d.instrument_id.notna()&d.provider_symbol.notna()&d.selection_status.eq('selected')
    recomputed=d.exit_adjusted_close/d.entry_adjusted_close-1
    numericmatch=np.isclose(d.return_raw,recomputed,rtol=1e-10,atol=1e-10,equal_nan=False)
    invalid=~(validprices&validtimes&inside&identity&numericmatch)
    if cfg.get('maximum_statement_age_days') is None:stale=pd.Series(False,index=d.index)
    else:stale=d.statement_age_days.gt(cfg['maximum_statement_age_days'])
    liquidity=~(d.presence.ge(cfg['minimum_presence'])&d.coverage_fraction.ge(cfg['minimum_liquidity_coverage'])&d.full_history.eq(True)&d.calculable.eq(True))
    ambiguous=set((x['company_id'],x['reference_date']) for x in cfg.get('ambiguous_references',[]))
    d['ambiguous_reference']=[tuple(x) in ambiguous for x in d[KEY].itertuples(index=False,name=None)]
    checks=[('outside_reference_period',~ref.between(pd.Timestamp(cfg['reference_start']),pd.Timestamp(cfg['reference_end']))),
      ('invalid_signal_date',d.signal_date.isna()|ref.isna()|d.statement_age_days.lt(0)),
      ('ambiguous_reference',d.ambiguous_reference)]
    active=pd.Series(True,index=d.index);losses=[];reasons=[[] for _ in range(len(d))]
    # Optional row exclusions by panel flags (e.g. a growth whose prior year was restated):
    # a row is removed when any listed column holds one of `values` (default: True).
    flags=cfg.get('exclusion_flags',[])
    for flag in flags:
        if not flag.get('column') or not flag.get('code') or not flag.get('explanation'):raise ValueError('exclusion_flags requer column, code e explanation')
        if flag['code'] in LABELS:raise ValueError('Código de exclusão já existe: '+flag['code'])
        for column in ([flag['column']] if isinstance(flag['column'],str) else flag['column']):
            if column not in d:raise ValueError('Coluna de exclusão ausente no painel: '+column)
    if len(set(f['code'] for f in flags))!=len(flags):raise ValueError('Códigos de exclusão repetidos')
    labels={**LABELS,**{f['code']:f['explanation'] for f in flags}}
    def flagged(flag):
        hit=pd.Series(False,index=d.index)
        for column in ([flag['column']] if isinstance(flag['column'],str) else flag['column']):
            hit |= d[column].isin(flag.get('values',[True])).fillna(False).astype(bool)
        return hit
    def apply(code,bad):
        nonlocal active
        bad=pd.Series(bad,index=d.index).fillna(True).astype(bool)
        for i in d.index[bad]:reasons[i].append(code)
        removed=active&bad;active &= ~bad
        losses.append(dict(step=code,explanation=labels[code],removed=int(removed.sum()),remaining=int(active.sum()),companies=int(d.loc[active,'company_id'].nunique())))
    for code,bad in checks:apply(code,bad)
    # Deduplicate first: missing features never make an older release replace a newer one.
    candidates=d.loc[active].sort_values(['reference_date','signal_date','filing_version','observation_document'],ascending=[False]*4,kind='stable')
    window=candidates.loc[candidates.entry_date.notna()&candidates.exit_date.notna()]
    duplicated=window.duplicated(['company_id','entry_date','exit_date'],keep='first')
    bad=pd.Series(False,index=d.index);bad.loc[window.index]=duplicated
    apply('repeated_investment_window',bad)
    candidates=d.loc[active].sort_values(['signal_date','reference_date','filing_version','observation_document'],ascending=[False]*4,kind='stable')
    bad=pd.Series(False,index=d.index);bad.loc[candidates.index]=candidates.duplicated(['company_id','signal_period'],keep='first')
    apply('another_signal_in_quarter',bad)
    apply('stale_statement',stale)
    if 'window_end' in d:apply('invalid_liquidity_timing',_date(d.window_end).isna()|_date(d.window_end).ge(d.signal_date))
    apply('liquidity_unavailable_or_below_threshold',liquidity)
    apply('instrument_or_return_unavailable',~d.return_available)
    if bench and bench.get('require'):apply('benchmark_unavailable',~d.benchmark_available)
    apply('invalid_prices_or_dates',invalid)
    if endpoints:apply('endpoint_not_observed',~d.endpoints_observed if cfg.get('require_endpoints_observed',True) else pd.Series(False,index=d.index))
    else:apply('b3_endpoint_not_observed',~d.b3_both_endpoints if cfg['require_b3_endpoints'] else pd.Series(False,index=d.index))
    if policy and policy['mode']=='exclude':apply('core_internal_gap_in_feature',gap)
    apply('missing_or_invalid_feature',missing)
    apply('feature_not_known_at_signal',late)
    apply('mixed_scope_feature',mixed if cfg['exclude_mixed_scope_features'] else pd.Series(False,index=d.index))
    for flag in flags:apply(flag['code'],flagged(flag))
    apply('invalid_denominator',denom)
    if any(f.get('checks') or f.get('component_units') for f in features):apply('inconsistent_feature_components',inconsistent)
    # Last step, past-only: a company enters a date after N earlier usable observations.
    # Ranks count rows active before this step, so removing early rows never shifts later ones.
    minimum=cfg.get('minimum_prior_usable_quarters')
    if minimum:
        prior=d.loc[active].groupby('company_id').signal_date.rank(method='first')-1
        bad=pd.Series(False,index=d.index);bad.loc[prior.index]=prior.lt(minimum)
        apply('insufficient_prior_history',bad)
    d['exclusion_reasons']=reasons;d['primary_exclusion']=[a[0] if a else 'included' for a in reasons]
    d['included_main']=active
    d['estimation_id']=d.company_id+'|'+d.signal_period.fillna('unknown')
    out=d.loc[active].sort_values(['company_id','signal_period']).copy()
    for label in cfg.get('feature_sets',{}):out['complete_'+label]=out['complete_'+label].astype(bool)
    for col in ['signal_period_id','signal_year','accounting_year']:out[col]=out[col].astype('int64')
    columns=['return_future_pct']+[f['name'] for f in features if f.get('required',True)]
    if out.duplicated(['company_id','signal_period']).any():raise ValueError('Duplicate estimation key')
    if len(out) and not np.isfinite(out[columns].to_numpy()).all():raise ValueError('Invalid estimation values')
    if not out.model_all_known_at_signal.all():raise ValueError('Future information in selected features')
    return d,out,pd.DataFrame(losses)


def sample_gaps(audit,sample):
    """Signal quarters missing inside each company's selected span, with the reason."""
    rows=[]
    audit=audit.sort_values(['signal_date','reference_date'],ascending=False,kind='stable')
    for company,group in sample.groupby('company_id'):
        present=set(group.signal_period_id.astype(int))
        candidates=audit.loc[audit.company_id.eq(company)]
        for p in range(min(present),max(present)+1):
            if p in present:continue
            found=candidates.loc[candidates.signal_period_id.eq(p)]
            first=found.iloc[0] if len(found) else None
            rows.append(dict(company_id=company,signal_period_id=p,signal_period=f'{p//4}Q{p%4+1}',
                reason=first.primary_exclusion if first is not None else 'no_disclosure_in_signal_quarter',
                reference_date=first.reference_date if first is not None else None,
                feature_internal_gap_causes=first.get('feature_internal_gap_causes') if first is not None else None))
    return pd.DataFrame(rows,columns=['company_id','signal_period_id','signal_period','reason','reference_date','feature_internal_gap_causes'])


def descriptive_tables(sample,features,names=None):
    names=names or ['return_future_pct']+[f['name'] for f in features]
    stats=sample[names].describe(percentiles=[.01,.05,.5,.95,.99]).T.reset_index(names='variable')
    corr=sample[names].corr().rename_axis('variable').reset_index()
    within=[];vifs=[]
    for name in names:
        by=sample.groupby('company_id')[name].agg(['count','std','nunique'])
        within.append(dict(variable=name,companies=len(by),single_observation_companies=int(by['count'].eq(1).sum()),
          no_within_variation_companies=int((by['count'].gt(1)&by['nunique'].le(1)).sum())))
    xs=names[1:]
    # Optional features may be missing; collinearity uses complete cases (n is reported).
    complete=sample.dropna(subset=xs)
    for label,x in [('levels',complete[xs]),('demeaned_company',complete[xs]-complete.groupby('company_id')[xs].transform('mean'))]:
        for v in xs:
            y=x[v].to_numpy();others=x[[k for k in xs if k!=v]].to_numpy()
            design=np.column_stack([np.ones(len(x)),others]);beta=np.linalg.lstsq(design,y,rcond=None)[0]
            sst=float(((y-y.mean())**2).sum());sse=float(((y-design@beta)**2).sum())
            vif=sst/sse if sst>0 and sse>1e-20 else None
            vifs.append(dict(variable=v,transformation=label,vif=vif,n=len(x)))
    return stats,corr,pd.DataFrame(within),pd.DataFrame(vifs)


def sector_groups(sectors,spec):
    """Explicit grouping of sector labels (e.g. CVM activity sectors into macro-sectors); unmapped labels fail."""
    mapping=spec['mapping']
    unmapped=sorted(set(sectors.dropna())-set(mapping))
    if unmapped and spec.get('unmapped','error')=='error':raise ValueError('Setores sem grupo: '+'; '.join(unmapped))
    return sectors.map(mapping)


def winsorize(sample,cfg,names,suffix='_winsor'):
    """Clip configured columns in place; returns the bounds table rows and dictionary notes."""
    bounds=[];winsor_notes=[]
    if cfg.get('winsorization'):
        lo,hi=cfg['winsorization']['quantiles'];by=cfg['winsorization'].get('by')
        for name in cfg['winsorization'].get('columns',names):
            if by:
                # Cross-sectional bounds inside each signal date: nothing from later dates.
                groups=sample.groupby(by)[name]
                sample[name+suffix]=sample[name].clip(groups.transform(lambda s:s.quantile(lo)),groups.transform(lambda s:s.quantile(hi)))
                changed=sample[name].ne(sample[name+suffix])&sample[name].notna()
                for key,g in sample.groupby(by):
                    bounds.append({'variable':name,by:str(key)[:10],'lower':float(g[name].quantile(lo)),'upper':float(g[name].quantile(hi)),'n':int(g[name].notna().sum()),'changed':int(changed.loc[g.index].sum()),'scope':f'cross-section at each {by}; past-only'})
                winsor_notes.append(dict(variable=name,suffix=suffix,formula=f'min(max(original, p{lo*100:g}(t)), p{hi*100:g}(t)) dentro de cada {by}',limitation=f'Limites calculados só com as observações da mesma data ({by}); com poucas companhias por data, os percentis cortam cerca de uma observação por lado. Original preservado.'))
                continue
            a,b=sample[name].quantile([lo,hi]);sample[name+suffix]=sample[name].clip(a,b)
            bounds.append(dict(variable=name,lower=float(a),upper=float(b),changed=int(sample[name].ne(sample[name+suffix]).sum()),scope='full retrospective estimation sample; not out-of-sample'))
            winsor_notes.append(dict(variable=name,suffix=suffix,formula=f"min(max(original, {float(a)}), {float(b)})",limitation='Percentis calculados retrospectivamente na amostra final. Original preservado; não é validação preditiva fora da amostra.'))
    return bounds,winsor_notes


def execute(config_path):
    config_path=Path(config_path).resolve();cfg=json.loads(config_path.read_text('utf8'));resolve=lambda p:(config_path.parent/p).resolve()
    inputs={k:resolve(v) for k,v in cfg['inputs'].items()}
    hashes={str(p):compute_file_sha256(p) for p in inputs.values()}
    code_hash=compute_file_sha256(Path(__file__));config_hash=compute_file_sha256(config_path)
    signature=hashlib.sha256(json.dumps(dict(cfg=cfg,inputs=hashes,code=code_hash),sort_keys=True).encode()).hexdigest()
    out=resolve(cfg['output']);manifest=out/'manifest.json'
    if manifest.exists():
        old=json.loads(manifest.read_text('utf8'))
        if old['signature']!=signature:raise ValueError('Changed configuration/code/inputs; choose a new output directory')
        if all((out/p).exists() and compute_file_sha256(out/p)==v for p,v in old['outputs'].items()):
            print('Verified existing delivery; no duplication');return old
        raise ValueError('Existing delivery changed; choose a new output directory')
    if out in inputs.values():raise ValueError('Output collides with input')
    out.mkdir(parents=True,exist_ok=True)
    def save(name,df):table(out,name,pl.from_pandas(df) if isinstance(df,pd.DataFrame) else df)
    panel=pl.read_parquet(inputs['panel']).to_pandas()
    variables=list(dict.fromkeys(v for f in cfg['features'] for v in feature_dependencies(f)))
    # Scenario feature sets need their own lineage; the main sample uses only its features.
    scenario_features=[f for _,patch in cfg.get('sensitivity_scenarios',[]) for f in patch.get('features',[])]
    lineage_variables=list(dict.fromkeys(variables+[v for f in scenario_features for v in feature_dependencies(f)]))
    lineage=pl.scan_parquet(inputs['lineage'])
    meta= lineage.filter(pl.col('variable').is_in(lineage_variables)).select(KEY+['variable','value','result_available_from','result_known_at_observation_cutoff','accepted_series_source_scopes']+[c for c in ['unit','consolidated','source_consolidated','component_documents','calculation_route','reasons'] if c in lineage.collect_schema()]).collect().to_pandas()
    universe=pl.read_parquet(inputs['universe']).to_pandas()
    registry=pl.read_parquet(inputs['registry']).select(pl.col('internal_company_id').alias('company_id'),pl.col('setor_atividade_cvm').alias('sector'),pl.col('codigo_cvm').alias('cvm_code'),'cnpj_digits').to_pandas()
    registry=registry.drop_duplicates('company_id')
    panel=panel.merge(registry,on='company_id',validate='many_to_one',how='left')
    groups=cfg.get('sector_groups')
    if groups:panel[groups['column']]=sector_groups(panel.sector,groups)
    if cfg.get('gretl_export'):
        ids=registry.loc[registry.company_id.isin(panel.company_id),['company_id','cvm_code']].copy()
        codes=pd.to_numeric(ids.cvm_code,errors='coerce')
        valid=codes.notna().all() and codes.gt(0).all() and codes.mod(1).eq(0).all() and codes.nunique()==len(ids)
        if not valid:raise ValueError('CVM codes are not unique numeric company identifiers; supply an explicit stable mapping')
        panel['firm_id']=pd.to_numeric(panel.cvm_code).astype('int64')
        save('identificadores_empresas',ids.assign(firm_id=codes.astype('int64')))
    market=pl.read_parquet(inputs['returns']).filter(pl.col('horizon_months')==cfg['horizon_months']).to_pandas()
    okey=cfg.get('observation_key',KEY)
    mcols=okey+['instrument_id','provider_symbol','entry','exit','return_yahoo_adj','entry_snapshot','exit_snapshot','entry_chart_sha256','exit_chart_sha256','entry_price_source','exit_price_source']
    market=market[mcols].rename(columns={c:'source_'+c for c in mcols if c not in okey})
    panel=panel.merge(market,on=okey,validate='one_to_one',how='left')
    h=cfg['horizon_months'];available=panel[f'return_yahoo_adj_{h}m'].notna()
    for a,b in [(f'return_yahoo_adj_{h}m','source_return_yahoo_adj'),('instrument_id','source_instrument_id'),('provider_symbol','source_provider_symbol')]:
        if not panel.loc[available,a].eq(panel.loc[available,b]).all():raise ValueError('Frozen market join mismatch: '+a)
    for a,b in [(f'entry_{h}m','source_entry'),(f'exit_{h}m','source_exit')]:
        if not _date(panel.loc[available,a]).eq(_date(panel.loc[available,b])).all():raise ValueError('Frozen date join mismatch')
    audit,sample,losses=prepare_frame(panel,meta,cfg)
    names=['return_future_pct']+[f['name'] for f in cfg['features']]
    bounds,winsor_notes=winsorize(sample,cfg,names)
    alternatives={}
    for alt in cfg.get('winsorization_alternatives',[]):
        b,n=winsorize(sample,{**cfg,'winsorization':{**cfg['winsorization'],'quantiles':alt['quantiles']}},names,suffix='_winsor_'+alt['label'])
        alternatives[alt['label']]=b;winsor_notes+=n
    sample['return_extreme_review']=sample.return_raw.abs().gt(cfg['extreme_return_abs_flag'])
    cols=['estimation_id','company_id','name','cvm_code','cnpj_digits','sector','signal_period','signal_period_id','signal_year','accounting_year','reference_date','signal_date','model_available_from','statement_age_days','non_civil_accounting_end','observation_document','document_type','filing_version','first_version_missing_alert','source_scope_label','scope_inherited','comparability_policy','instrument_id','ticker','isin','provider_symbol','occurrence_start','occurrence_end','entry_date','target_date','exit_date','entry_adjusted_close','exit_adjusted_close','horizon_months','return_source','return_direction','return_raw','return_future_pct','return_extreme_review','b3_both_endpoints','presence','expected_sessions','covered_sessions','traded_sessions','window_start','window_end','coverage_fraction','full_history','mean_daily_volume']
    cols+=list(dict.fromkeys(variables+[f['name'] for f in cfg['features']]+cfg.get('positive_denominators',[])+cfg.get('export_columns',[])))
    cols+=[c for c in sample if c.endswith(('_available_from','_known_at_signal','_mixed_scope','_small_warning','_winsor','_components_consistent')) or c.startswith(('source_entry_','source_exit_')) or '_winsor_' in c]
    cols+=['model_all_known_at_signal','model_any_mixed_scope',f'quality_alerts_{h}m',f'off_calendar_rows_in_path_{h}m','feature_internal_gap','feature_internal_gap_causes',
           'formation_date','next_formation_date','instrument_carried_from','endpoints_observed','split']+['complete_'+k for k in cfg.get('feature_sets',{})]
    if cfg.get('benchmark'):cols+=['benchmark_symbol','benchmark_return_pct','excess_return_pct','benchmark_available']
    cols+=[a['name'] for a in cfg.get('alternative_returns',[])]
    if groups:cols+=[groups['column']]
    cols=list(dict.fromkeys(c for c in cols if c in sample));sample=sample[cols]
    save('base_principal',sample);save('observacoes_auditadas',audit);save('filtros_perdas',losses)
    if cfg.get('gretl_export'):
        import re
        aliases=cfg['gretl_export']['columns']
        if len(set(aliases.values()))!=len(aliases) or any(not re.fullmatch(r'[A-Za-z][A-Za-z0-9_]{0,30}',x) for x in aliases.values()):raise ValueError('Invalid or duplicate Gretl variable names')
        g=sample[list(aliases)].rename(columns=aliases)
        if cfg['gretl_export'].get('booleans_as_integers'):  # Gretl codes text booleans as 1/2; export 0/1
            for c in g.columns:
                if g[c].dtype==bool:g[c]=g[c].astype('int64')
        if g.duplicated([aliases['firm_id'],aliases['signal_period_id']]).any():raise ValueError('Duplicate numeric panel keys')
        save('base_gretl',g)
    save('metadados_regressoras',meta);save('limites_winsorizacao',pd.DataFrame(bounds))
    for label,b in alternatives.items():save('limites_winsorizacao_'+label,pd.DataFrame(b))
    coverage=[]
    for f in cfg['features']:
        coverage.append(dict(variable=f['source'],observations=len(audit),available=int(_finite(audit[f['name']]).sum()),known_and_present=int((_finite(audit[f['name']])&audit[f['name']+'_known_at_signal']).sum()),selected=int(_finite(sample[f['name']]).sum())))
    save('cobertura_variaveis',pd.DataFrame(coverage))
    save('descritivas_originais',descriptive_tables(sample,cfg['features'])[0])
    for name,df in zip(['descritivas','correlacoes','variacao_interna','colinearidade'],descriptive_tables(sample,cfg['features'],cfg.get('estimation_columns'))):save(name,df)
    for label in alternatives:
        if cfg.get('estimation_columns'):
            alt_cols=[c+'_'+label if c.endswith('_winsor') else c for c in cfg['estimation_columns']]
            save('descritivas_'+label,descriptive_tables(sample,cfg['features'],alt_cols)[0])
    save('por_ano',sample.groupby('accounting_year').agg(observations=('company_id','size'),companies=('company_id','nunique')).reset_index())
    save('por_ano_sinal',sample.groupby('signal_year').agg(observations=('company_id','size'),companies=('company_id','nunique')).reset_index())
    by=sample.groupby(['company_id','name'],dropna=False).agg(observations=('signal_period_id','size'),first_reference=('reference_date','min'),last_reference=('reference_date','max'),first_signal_period=('signal_period_id','min'),last_signal_period=('signal_period_id','max')).reset_index()
    by['possible_signal_quarters']=by.last_signal_period-by.first_signal_period+1;by['within_span_density']=by.observations/by.possible_signal_quarters
    save('por_empresa',by)
    sectors=universe.merge(registry,on='company_id',validate='one_to_one',how='left').groupby('sector',dropna=False).agg(original_companies=('company_id','size'),previously_released=('included','sum')).reset_index()
    sectors=sectors.merge(sample.groupby('sector',dropna=False).agg(selected_companies=('company_id','nunique'),selected_observations=('company_id','size')).reset_index(),on='sector',how='left').fillna({'selected_companies':0,'selected_observations':0})
    save('composicao_setorial',sectors)
    if groups:
        save('composicao_macrossetor',sample.groupby(groups['column'],dropna=False).agg(companies=('company_id','nunique'),observations=('company_id','size'),
             sectors=('sector','nunique')).reset_index())
    repeated=audit.loc[audit.primary_exclusion.isin(['repeated_investment_window','another_signal_in_quarter'])]
    save('janelas_removidas',repeated[KEY+['signal_date','signal_period','entry_date','exit_date','primary_exclusion']])
    overlap=sample.sort_values(['company_id','entry_date']).copy()
    overlap['previous_max_exit']=overlap.groupby('company_id').exit_date.transform(lambda s:s.cummax().shift())
    overlap['overlaps_previous_return']=overlap.entry_date.le(overlap.previous_max_exit)
    save('sobreposicoes',overlap[['estimation_id','company_id','entry_date','exit_date','previous_max_exit','overlaps_previous_return']])
    holes=sample_gaps(audit,sample);save('lacunas_amostra',holes)
    # Alternatives are counts, not competing exported panels.
    sensitivity=[]
    default_scenarios=[('main',{}),('without_b3_endpoint_requirement',{'require_b3_endpoints':False}),('without_age_limit',{'maximum_statement_age_days':None}),('without_growth',{'features':[f for f in cfg['features'] if f['source'] not in {'revenue_ttm_yoy','revenue_ttm_yoy_panel'}],'positive_denominators':[x for x in cfg['positive_denominators'] if x!='revenue_ttm_prior_year_at_current_cutoff']}),('references_2012_2024',{'reference_start':'2012-01-01','reference_end':'2024-12-31'}),('references_2015_2024',{'reference_start':'2015-01-01','reference_end':'2024-12-31'})]
    for label,patch in cfg.get('sensitivity_scenarios',default_scenarios):
        _,s,_=prepare_frame(panel,meta,{**cfg,**patch});sensitivity.append(dict(scenario=label,observations=len(s),companies=s.company_id.nunique(),reference_first=s.reference_date.min(),reference_last=s.reference_date.max()))
    save('sensibilidade',pd.DataFrame(sensitivity))
    horizons=[]
    for horizon in cfg.get('horizon_alternatives',[3,6,12]):
        if f'entry_{horizon}m' not in panel:continue  # the panel carries only the configured windows
        a,s,_=prepare_frame(panel,meta,{**cfg,'horizon_months':horizon})
        save('estado_horizonte_'+str(horizon),a[KEY+['signal_date','entry_date','target_date','exit_date','horizon_state','included_main','primary_exclusion']])
        horizons.append(dict(horizon_months=horizon,available_returns=int(a.return_available.sum()),selected_rows=len(s),selected_companies=s.company_id.nunique()))
    save('cobertura_horizontes',pd.DataFrame(horizons))
    endpoint_column='endpoints_observed' if cfg.get('endpoint_observed_columns') else 'b3_both_endpoints'
    save('extremos_inspecao',audit.loc[audit.return_raw.notna()].assign(abs_return=lambda x:x.return_raw.abs()).nlargest(15,'abs_return')[KEY+['name','ticker','entry_date','exit_date','entry_adjusted_close','exit_adjusted_close','return_raw','included_main','primary_exclusion','exclusion_reasons',endpoint_column,'presence','source_entry_snapshot','source_exit_snapshot']])
    comparison=universe.merge(by[['company_id','observations']],on='company_id',how='left',validate='one_to_one');comparison['observations']=comparison.observations.fillna(0).astype(int)
    comparison['used_in_main']=comparison.observations.gt(0);save('universo_amostra',comparison)
    dictionary=[dict(variable='return_future_pct',definition='Retorno futuro percentual absoluto (não relativo a benchmark) com Adjusted Close Yahoo',formula='100 × (preço ajustado de saída / entrada − 1)',unit='pontos percentuais',limitation='Não é retorno total auditado nem garantia de execução'),
       dict(variable='signal_period_id',definition='Trimestre civil do recebimento CVM, usado como índice temporal da estimação; não altera referência fiscal',formula='ano do sinal × 4 + trimestre − 1',unit='inteiro',limitation='Sinais em dias diferentes do mesmo trimestre não têm janelas idênticas')]
    for f in cfg['features']:dictionary.append(dict(variable=f['name'],definition=f['definition'],formula=f['formula'],unit=f['unit'],limitation=f['limitation']))
    for w in winsor_notes:dictionary.append(dict(variable=w['variable']+w.get('suffix','_winsor'),definition='Versão tratada de '+w['variable'],formula=w['formula'],unit='pontos percentuais',limitation=w['limitation']))
    dictionary+=cfg.get('dictionary',[])
    aliases=cfg.get('gretl_export',{}).get('columns',{})
    for item in dictionary:item['gretl_name']=aliases.get(item['variable'],'')
    save('dicionario',pd.DataFrame(dictionary))
    summary=dict(observations=len(sample),companies=sample.company_id.nunique(),reference_start=sample.reference_date.min(),reference_end=sample.reference_date.max(),signal_start=str(sample.signal_date.min().date()),signal_end=str(sample.signal_date.max().date()),original_companies=len(universe),operational_companies=panel.company_id.nunique(),additional_companies=0,operational_observations=len(panel),median_observations_per_company=float(by.observations.median()),min_observations_per_company=int(by.observations.min()),max_observations_per_company=int(by.observations.max()),single_observation_companies=int(by.observations.eq(1).sum()),overlapping_windows=int(overlap.overlaps_previous_return.sum()),inherited_individual=int(sample.scope_inherited.eq(True).sum()),first_version_missing=int(sample.first_version_missing_alert.eq(True).sum()),non_civil_references=int(sample.non_civil_accounting_end.sum()),sample_gap_companies=int(holes.company_id.nunique()),sample_gap_positions=len(holes),sample_gap_reasons=holes.reason.value_counts().to_dict(),internal_gap_policy=cfg.get('internal_gap_policy'),by_year=sample.groupby('accounting_year').size().to_dict(),sensitivity=sensitivity)
    if cfg.get('feature_sets'):summary['complete_by_feature_set']={k:int(sample['complete_'+k].sum()) for k in cfg['feature_sets']}
    if 'split' in sample:summary['split']=sample.split.value_counts().to_dict()
    if cfg.get('minimum_prior_usable_quarters'):summary['minimum_prior_usable_quarters']=cfg['minimum_prior_usable_quarters']
    (out/'summary.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2,default=str),'utf8')
    (out/'config_used.json').write_text(json.dumps(cfg,ensure_ascii=False,indent=2),'utf8')
    for p,hsh in hashes.items():
        if compute_file_sha256(Path(p))!=hsh:raise ValueError('Protected input changed: '+p)
    if compute_file_sha256(config_path)!=config_hash or compute_file_sha256(Path(__file__))!=code_hash:raise ValueError('Configuration or code changed during preparation')
    result=dict(signature=signature,inputs=hashes,configuration_sha256=config_hash,code_sha256=code_hash,summary=summary,outputs={str(p.relative_to(out)):compute_file_sha256(p) for p in out.iterdir() if p.is_file() and p!=manifest})
    manifest.write_text(json.dumps(result,ensure_ascii=False,indent=2,default=str),'utf8');return result


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('config',type=Path)
    print(json.dumps(execute(parser.parse_args().config)['summary'],ensure_ascii=False,default=str))


if __name__=='__main__':main()
