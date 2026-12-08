"""The observation frame: one row per company and formation date, with features, marks of knowledge and scope, returns and the exclusion steps."""
import numpy as np
import pandas as pd
from marketdata.services.preparation.common import BRIDGE_MONTHS, GAP_MODES, KEY, KNOWLEDGE_RULES, MATURITY_BASES, RETURN_SOURCES, _date, _finite, _scope_column, feature_dependencies, lineage_dependencies, needs_formation_mask, return_steps
from marketdata.services.preparation.dictionary import LABELS, V12_4_LABELS, V13_LABELS


def predecessor_maturity(d,pool,mature,minimum,pairs):
    """Rows of each successor (v12.1, ``maturity_predecessors``: list of {company_id, predecessor}) that reach ``minimum`` earlier
    formation-eligible dates only when the predecessor issuer's dates are counted with the successor's own (distinct dates, all
    before the row's signal date). The predecessor is economically the same business under another issuer (issuer identity, D1);
    its rows are not touched. Returns a boolean Series, True only on those rows."""
    via=pd.Series(False,index=d.index)
    seen=set()
    for p in pairs:
        succ,pred=p['company_id'],p['predecessor']
        if succ==pred or succ in seen:raise ValueError('maturity_predecessors: par repetido ou companhia antecessora de si mesma: '+succ)
        seen.add(succ)
        for c in (succ,pred):
            if not d.company_id.eq(c).any():raise ValueError('maturity_predecessors: companhia ausente do painel: '+c)
    for rows,count in _successor_prior_counts(d,pool,pairs):
        keep=~mature.loc[rows].to_numpy()
        via.loc[rows[keep]]=count[keep]>=minimum
    return via


def prior_eligible_formations(d,pool,pairs=None):
    """Earlier formation dates on which the company already passed every formation-information filter (the count behind the maturity
    rule, known at the formation date; v12.2, ``prior_eligible_count``). For the successors of ``maturity_predecessors`` the predecessor's
    dates count too (distinct dates). Null on rows outside the pool."""
    count=_prior_count(d,pool,pool)
    for rows,n in _successor_prior_counts(d,pool,pairs or []):count.loc[rows]=n
    return count.astype('Int64')


def _successor_prior_counts(d,pool,pairs):
    """The one predecessor count (v16) behind the two functions above: per pair, the successor's pool rows and, for each, the distinct
    pool signal dates of successor and predecessor before the row's own. Pairs without pool rows of the successor are skipped."""
    for p in pairs:
        dates=np.unique(d.loc[pool&d.company_id.isin([p['company_id'],p['predecessor']]),'signal_date'].to_numpy())
        rows=d.index[pool&d.company_id.eq(p['company_id'])]
        if len(rows):yield rows,np.searchsorted(dates,d.loc[rows,'signal_date'].to_numpy(),side='left')


def _prior_count(d,rows,reference):
    """Per row in ``rows``: earlier signal dates of the same company among the ``reference`` rows."""
    count=pd.Series(np.nan,index=d.index)
    ref,query=d.loc[reference],d.loc[rows]
    if ref.signal_date.isna().any() or query.signal_date.isna().any():
        dates={c:np.sort(s.to_numpy()) for c,s in ref.groupby('company_id').signal_date}
        for c,g in query.groupby('company_id'):
            count.loc[g.index]=np.searchsorted(dates[c],g.signal_date.to_numpy(),side='left') if c in dates else 0
        return count
    # Same counts as a per-company searchsorted (side='left'): one sorted key per (company, date rank).
    codes,_=pd.factorize(pd.concat([ref.company_id,query.company_id],ignore_index=True))
    ranks=pd.concat([ref.signal_date,query.signal_date],ignore_index=True).rank(method='dense').astype('int64').to_numpy()
    width=int(ranks.max())+1 if len(ranks) else 1
    keys=codes.astype('int64')*width+ranks;n=len(ref)
    sorted_ref=np.sort(keys[:n]);q_codes=codes[n:].astype('int64')
    count.loc[query.index]=np.searchsorted(sorted_ref,keys[n:],side='left')-np.searchsorted(sorted_ref,q_codes*width,side='left')
    return count


def return_timing(d,h=3):
    """When each return becomes known (its exit) and whether the window formed at the previous date is
    known at this formation date. That window exits on the first trading day on or after this date, the
    same for every company: read from the panel's own exits, so the first date stays unknown. With the v15
    endpoint roll (exit_roll_sessions_<h>m > 0: an exit without a trade moved back to the last traded session),
    the window's exit is read from the rows whose exit did not move; a moved exit is never after it."""
    if 'next_formation_date' not in d or 'formation_date' not in d:raise ValueError('return_timing_columns requer formation_date e next_formation_date')
    day=lambda s:_date(s).dt.strftime('%Y-%m-%d')
    rolled=pd.to_numeric(d[f'exit_roll_sessions_{h}m'],errors='coerce').fillna(0).gt(0) if f'exit_roll_sessions_{h}m' in d else pd.Series(False,index=d.index)
    every=pd.DataFrame({'date':day(d.next_formation_date),'exit':d.exit_date,'rolled':rolled}).dropna(subset=['date','exit'])
    exits=every.loc[~every.rolled].groupby('date').exit.agg(['min','max'])
    if exits['min'].ne(exits['max']).any():raise ValueError('Saídas diferentes para a mesma data de formação')
    moved=every.loc[every.rolled]
    if moved.exit.gt(moved.date.map(exits['min'])).any():raise ValueError('Saída recuada depois da saída da janela')
    formation=_date(d.formation_date);previous=day(d.formation_date).map(exits['min'])
    d['return_known_date']=d.exit_date
    d['previous_window_exit_date']=previous
    d['previous_window_known_at_formation']=previous.le(formation).astype('boolean').mask(previous.isna())
    d['formation_is_trading_day']=previous.eq(formation).astype('boolean').mask(previous.isna())


def formation_known_dates(sample,cfg):
    """v17 (AI1, ``formation_known_date``): the day every return behind the bounds of the winsorized target is known, the latest
    return_known_date among the sample rows of the same date. The bounds of a return column come from the sample, not from the panel
    or the formation-eligible rows (``winsorize``), so an excluded row with a later exit does not count."""
    if 'return_known_date' not in sample:raise ValueError('formation_known_date requer return_timing_columns')
    w=cfg.get('winsorization');by=w.get('by') if w else 'formation_date'
    if not by:raise ValueError('formation_known_date requer limites por data (winsorization.by)')
    return sample.groupby(by).return_known_date.transform('max')


def bridge_rules(cfg):
    """The ttm_bridge checks (v17) of the regressors, those of the sensitivity scenarios included."""
    features=list(cfg['features'])+[f for _,patch in cfg.get('sensitivity_scenarios',[]) for f in patch.get('features',[])]
    return [rule for f in features for rule in f.get('checks',[]) if rule['operation']=='ttm_bridge']


def prior_fiscal_year(panel,source,column):
    """Value of ``column`` in the company's December DFP of the previous calendar year, on the ITR rows of March, June and September
    (a TTM is current YTD + previous fiscal year - comparative YTD only there), read from ``source`` (company_id, reference_date,
    document_type, column). Null on every other row and when that DFP is missing: a company whose fiscal year ends in another month
    has no December DFP, so it has no bridge."""
    day=_date(source.reference_date)
    dfp=source.loc[day.dt.month.eq(12)&source.document_type.eq('DFP')].assign(_year=day.dt.year).dropna(subset=[column])
    values=dfp.drop_duplicates(['company_id','_year'],keep='last').set_index(['company_id','_year'])[column]
    ref=_date(panel.reference_date)
    found=pd.to_numeric(values,errors='coerce').reindex(pd.MultiIndex.from_arrays([panel.company_id,ref.dt.year-1]))
    return pd.Series(found.to_numpy(dtype=float),index=panel.index).where(ref.dt.month.isin(BRIDGE_MONTHS)&panel.document_type.eq('ITR'))


def ttm_bridge_difference(frame,rule):
    """(TTM - bridge) / assets, a fraction of the assets: null when an operand is missing or the assets are not positive."""
    value=lambda column:pd.to_numeric(frame[column],errors='coerce')
    assets=value(rule['assets'])
    return (value(rule['target'])-(value(rule['current'])+value(rule['annual'])-value(rule['comparative'])))/assets.where(_finite(assets)&assets.gt(0))


def apply_sector_periods(panel,periods,signal_column):
    """v12.3 ``sector_periods``: sector of a company over a period of formation dates (``start``/``end``, both optional, inclusive),
    by the predominance of a segment in the documents; several periods per company, never overlapping, each with ``sector_evidence``.
    Applied after ``company_periods`` and before the macro-sector; rows are never removed."""
    if not periods:return
    day=pd.to_datetime(panel[signal_column]);seen={}
    for p in periods:
        if not p.get('company_id') or not p.get('sector') or not p.get('sector_evidence'):raise ValueError('sector_periods requer company_id, sector e sector_evidence')
        lo=pd.Timestamp(p['start']) if p.get('start') else pd.Timestamp.min;hi=pd.Timestamp(p['end']) if p.get('end') else pd.Timestamp.max
        if lo>hi:raise ValueError('sector_periods com início depois do fim: '+p['company_id'])
        for a,b in seen.get(p['company_id'],[]):
            if lo<=b and a<=hi:raise ValueError('sector_periods sobrepostos: '+p['company_id'])
        seen.setdefault(p['company_id'],[]).append((lo,hi))
        inside=panel.company_id.eq(p['company_id'])&day.ge(lo)&day.le(hi)
        panel.loc[inside,'sector']=p['sector']


def outside_company_period(d,periods):
    """Rows outside a company's reliable period: formation date before ``start`` or return window
    (exit; target when the exit is unknown; else the formation date) ending after ``end``."""
    if len(set(p.get('company_id') for p in periods))!=len(periods):raise ValueError('company_periods repete companhia')
    end=d.exit_date.fillna(d.target_date).fillna(d.signal_date);bad=pd.Series(False,index=d.index)
    for p in periods:
        if not p.get('company_id') or not (p.get('start') or p.get('end')):raise ValueError('company_periods requer company_id e start ou end')
        outside=pd.Series(False,index=d.index)
        if p.get('start'):outside|=d.signal_date.lt(pd.Timestamp(p['start']))
        if p.get('end'):outside|=end.gt(pd.Timestamp(p['end']))
        bad|=d.company_id.eq(p['company_id'])&outside
    return bad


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
        for source,label in RETURN_SOURCES.items():d.loc[d.price_source.eq(source),'return_source']=label
    d['return_direction']='future'
    d['horizon_months']=h
    d['return_available']=_finite(d.return_raw)&d[f'technical_available_{h}m'].eq(True)
    end=pd.Timestamp(cfg['market_coverage_end']);asof=pd.Timestamp(cfg['assessment_date'])
    d['horizon_state']='missing_within_coverage_or_unresolved'
    d.loc[d.target_date.isna(),'horizon_state']='dates_unavailable_to_assess'
    d.loc[d.target_date.gt(end)&d.target_date.le(asof),'horizon_state']='target_elapsed_outside_market_coverage'
    d.loc[d.target_date.gt(asof),'horizon_state']='horizon_not_matured'
    d.loc[d.return_available,'horizon_state']='observed_window'
    if cfg.get('return_timing_columns'):return_timing(d,h)
    missing=pd.Series(False,index=d.index);late=missing.copy();mixed=missing.copy()
    dates=[];inconsistent=missing.copy()
    lookup=pd.MultiIndex.from_frame(d[KEY]);metadata_cache={}
    if 'scope_equivalence_b3' in metadata:d['escopo_equivalente_b3']=False
    market=cfg.get('market_columns') or {}
    for v in dict.fromkeys(v for f in features for v in lineage_dependencies(f,cfg)):
        m=metadata.loc[metadata.variable.eq(v)].set_index(KEY).reindex(lookup).reset_index(drop=True)
        raw=pd.to_numeric(d[v],errors='coerce')
        if not np.isclose(raw,m.value,rtol=1e-12,atol=1e-8,equal_nan=True).all():raise ValueError('Panel/metadata mismatch: '+v)
        metadata_cache[v]=m
    # v11: "available_by_signal" drops the mark taken at the statement's own cutoff (deferred values and later
    # vintages enter when every component was available by the signal date); the old mark and the routes stay.
    knowledge_rule=cfg.get('feature_knowledge') or 'cutoff_and_signal'
    if knowledge_rule not in KNOWLEDGE_RULES:raise ValueError('feature_knowledge desconhecida: '+str(knowledge_rule))
    for f in features:
        v=f['source'];name=f['name'];operation=f['transform'];raw=pd.to_numeric(d[v],errors='coerce')
        if operation=='log_positive':d[name]=np.log(raw.where(raw>0))
        elif operation=='percent':d[name]=raw*100
        elif operation=='identity':d[name]=raw
        elif operation=='ratio_percent':
            denominator=pd.to_numeric(d[f['denominator']],errors='coerce')
            d[name]=100*raw.where(_finite(raw))/denominator.where(_finite(denominator)&denominator.gt(0))
        elif operation=='ratio':  # v12 (e.g. book-to-market)
            denominator=pd.to_numeric(d[f['denominator']],errors='coerce')
            numerator=raw.where(_finite(raw)&raw.gt(0)) if f.get('positive_numerator') else raw.where(_finite(raw))  # v12.3
            d[name]=numerator/denominator.where(_finite(denominator)&denominator.gt(0))
        elif operation=='log_ratio':  # v17 (ln_bm): both positive
            denominator=pd.to_numeric(d[f['denominator']],errors='coerce')
            d[name]=np.log(raw.where(_finite(raw)&raw.gt(0))/denominator.where(_finite(denominator)&denominator.gt(0)))
        else:raise ValueError('Unknown feature transform: '+operation)
        available=[];known=pd.Series(True,index=d.index);absent=~_finite(d[name]);scope_sets=[set() for _ in d.index]
        mark=pd.Series(True,index=d.index);routes=[set() for _ in d.index]
        for dep in feature_dependencies(f):
            if dep in market:  # v12: measured on the market at formation, known by its own date (or by construction)
                av=_date(d[market[dep]]) if market[dep] else d.signal_date
                av=av.where(_finite(d[dep]))
                available.append(av);known &= av.notna()&av.le(d.signal_date);absent |= ~_finite(d[dep])
                continue
            m=metadata_cache[dep];av=_date(m.result_available_from);available.append(av)
            mark &= m.result_known_at_observation_cutoff.eq(True)
            known &= (m.result_known_at_observation_cutoff.eq(True) if knowledge_rule=='cutoff_and_signal' else True)&av.notna()&av.le(d.signal_date)
            absent |= ~_finite(d[dep])
            # v15 B3 (inputs.scope_equivalence): a variable mixing both scopes whose quarters were proven equal across them counts
            # in the scope of its observation in the mixed-scope test, and the row is marked; a variable read in a single scope is untouched
            equivalent=m['scope_equivalence_b3'].fillna(False).astype(bool).to_numpy() if 'scope_equivalence_b3' in m else None
            own=list(m['consolidated']) if 'consolidated' in m else None
            for i,scope in enumerate(_scope_column(m)):
                if equivalent is not None and equivalent[i] and {'True','False'}<=scope:
                    scope={str(own[i] is not False) if own is not None and own[i] is not None and own[i]==own[i] else 'True'}
                    d.loc[d.index[i],'escopo_equivalente_b3']=True
                scope_sets[i].update(scope)
            if knowledge_rule!='cutoff_and_signal' and 'calculation_route' in m:
                for i,r in enumerate(m.calculation_route):
                    if isinstance(r,str):routes[i].add(r)
        d[name+'_available_from']=pd.concat(available,axis=1).max(axis=1)
        d[name+'_known_at_signal']=known
        if knowledge_rule!='cutoff_and_signal':
            d[name+'_cutoff_mark']=mark;d[name+'_routes']=[';'.join(sorted(r)) or None for r in routes]
        d[name+'_mixed_scope']=[len(s)>1 for s in scope_sets]
        bad=pd.Series(False,index=d.index)
        for component,unit in f.get('component_units',{}).items():
            if component in market:continue
            m=metadata_cache[component]
            bad |= _finite(d[component])&~m['unit'].eq(unit)
        for rule in f.get('checks',[]):
            if rule['operation']=='ttm_bridge':  # v17 (D2): the difference stays in a column; a missing operand never reaches the tolerance
                if rule['annual'] not in d:raise ValueError(f"features.{name}.checks: coluna {rule['annual']} ausente no painel")
                d[rule['difference']]=ttm_bridge_difference(d,rule)
                divergent=d[rule['difference']].abs().gt(rule['tolerance'])
                if rule.get('flag'):d[rule['flag']]=divergent
                bad |= divergent
                continue
            if rule['operation']=='ratio':expected=d[rule['numerator']]/d[rule['denominator']].where(d[rule['denominator']].gt(0))
            elif rule['operation']=='mean':expected=(d[rule['left']]+d[rule['right']])/2
            else:raise ValueError('Unknown component check')
            # Missing operands stay missing, never interpreted as a disagreement or zero.
            present=_finite(d[rule['target']])&_finite(expected)
            bad |= present&~np.isclose(d[rule['target']],expected,rtol=rule.get('rtol',1e-10),atol=rule.get('atol',1e-10),equal_nan=False)
        for flag in f.get('inconsistent_flags',[]):  # v15.5: alert columns that make the value inconsistent (revenue_growth_period_irregular)
            if flag not in d:raise ValueError(f'features.{name}.inconsistent_flags: coluna {flag} ausente no painel')
            bad |= _finite(d[name])&d[flag].eq(True)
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
        if cfg.get('revenue_growth_period') and col=='revenue_ttm':continue  # replaced by revenue_growth_small_base
        d[col+'_small_warning']=d[col].gt(0)&(d[col]/d.assets).lt(cfg.get('small_denominator_assets_fraction',.001))
    validprices=(_finite(d.entry_adjusted_close)&d.entry_adjusted_close.gt(0)&_finite(d.exit_adjusted_close)&d.exit_adjusted_close.gt(0))
    # v15 endpoint roll (B2): an exit without a trade moved back to the last traded session (the formation bounds the move) may fall
    # before the target session; it must still come after the entry
    rolled=pd.to_numeric(d[f'exit_roll_sessions_{h}m'],errors='coerce').fillna(0).gt(0) if f'exit_roll_sessions_{h}m' in d else pd.Series(False,index=d.index)
    validtimes=d.entry_date.gt(d.signal_date)&(d.exit_date.ge(d.target_date)|rolled&d.exit_date.gt(d.entry_date))&d.target_date.gt(d.entry_date)
    if cfg.get('horizon_mode','calendar_months')=='next_formation_date':
        validtimes &= d.target_date.eq(_date(d.next_formation_date))  # contiguous calendar quarters
    else:
        exact_target=d.entry_date.map(lambda t:t+pd.DateOffset(months=h) if pd.notna(t) else pd.NaT)
        validtimes &= d.target_date.eq(exact_target)
    inside=d.entry_date.ge(_date(d.occurrence_start))&d.exit_date.le(_date(d.occurrence_end))
    if 'price_source' in d:inside |= d.entry_date.ge(_date(d.occurrence_start))&d.price_source.eq('opa_cash_exit')  # paid after the last session
    if 'price_source' in d:inside |= d.entry_date.ge(_date(d.occurrence_start))&d.price_source.eq('documental_code_succession')  # exit on the successor code
    if 'price_source' in d:inside |= d.entry_date.ge(_date(d.occurrence_start))&d.price_source.isin(['documental_share_exchange','last_trade_marked'])  # delisting exits (B1, 08/12/2026)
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
    labels={**LABELS,**(V12_4_LABELS if cfg.get('diagnostic_labels') in ('v12.4','v13','v14') else {}),**(V13_LABELS if cfg.get('diagnostic_labels') in ('v13','v14') else {}),
            **{f['code']:f['explanation'] for f in flags}}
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
    if cfg.get('company_periods'):apply('fora_do_periodo_confiavel_da_companhia',outside_company_period(d,cfg['company_periods']))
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
    if cfg.get('diagnostic_labels') in ('v12.4','v13','v14') and 'selection_reason' in d:  # v12.4: same rows, the right label
        unlisted=d.selection_reason.eq('no_listed_candidate').fillna(False)
        apply('no_listed_candidate',unlisted)
        if 'window_end' in d:apply('invalid_liquidity_timing',~unlisted&(_date(d.window_end).isna()|_date(d.window_end).ge(d.signal_date)))
    elif 'window_end' in d:apply('invalid_liquidity_timing',_date(d.window_end).isna()|_date(d.window_end).ge(d.signal_date))
    if cfg.get('diagnostic_labels') in ('v13','v14'):  # v13: the liquidity step by its cause (same rows)
        reason=d.selection_reason if 'selection_reason' in d else pd.Series(None,index=d.index,dtype=object)
        unavailable=liquidity&reason.eq('no_yahoo_series').fillna(False)
        # v14: the history label follows the formation's selection reason (the measures are those of the best candidate, which may
        # lack history while another class with history failed only on presence: below_threshold)
        incomplete=liquidity&~unavailable&(reason.eq('history_incomplete').fillna(False) if cfg.get('diagnostic_labels')=='v14' and 'selection_reason' in d
                                           else ~d.full_history.eq(True))
        apply('no_provider_price_series',unavailable)
        apply('liquidity_history_incomplete',incomplete)
        apply('liquidity_below_threshold',liquidity&~unavailable&~incomplete)
    else:apply('liquidity_unavailable_or_below_threshold',liquidity)
    if f'return_suspension_{h}m' in d:apply('return_suspended',d[f'return_suspension_{h}m'].notna())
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
    minimum=cfg.get('minimum_prior_usable_quarters');basis=cfg.get('maturity_basis') or 'usable_rows'
    if basis not in MATURITY_BASES:raise ValueError('maturity_basis desconhecida: '+str(basis))
    steps=return_steps(cfg)
    pool=pd.Series([not set(r)-steps for r in reasons],index=d.index,dtype=bool)
    # Earlier dates on which the company already passed every formation-information filter, whether or
    # not their return was later observed: nothing known after the formation date.
    mature=_prior_count(d,pool,pool).ge(minimum) if minimum and needs_formation_mask(cfg) else pool
    via=None
    # v12.1: a successor's maturity also counts its predecessor issuer's formation dates; only under the formation_eligible rule
    # (a scenario with another maturity rule, e.g. maturacao_v8, keeps that rule as it was)
    if cfg.get('maturity_predecessors') and minimum and basis=='formation_eligible':
        via=predecessor_maturity(d,pool,mature,minimum,cfg['maturity_predecessors'])
        mature=mature|via
    if minimum and basis=='formation_eligible':apply('insufficient_prior_history',pool&~mature)
    elif minimum:
        prior=d.loc[active].groupby('company_id').signal_date.rank(method='first')-1
        bad=pd.Series(False,index=d.index);bad.loc[prior.index]=prior.lt(minimum)
        apply('insufficient_prior_history',bad)
    # Rows eligible on formation-time information, maturity included. The mask never depends on realized
    # returns: its maturity is the formation-eligible count whatever maturity_basis selects for the sample.
    if needs_formation_mask(cfg):d['formation_eligible']=pool&mature
    if via is not None:d['maturity_via_predecessor']=via
    elif cfg.get('maturity_predecessors') and not minimum:d['maturity_via_predecessor']=False  # v14: no maturity rule, no row matures that way
    if cfg.get('prior_eligible_count'):d['prior_eligible_formations']=prior_eligible_formations(d,pool,cfg.get('maturity_predecessors'))  # v12.2
    d['exclusion_reasons']=reasons;d['primary_exclusion']=[a[0] if a else 'included' for a in reasons]
    d['included_main']=active
    d['estimation_id']=d.company_id+'|'+d.signal_period.fillna('unknown')
    out=d.loc[active].sort_values(['company_id','signal_period']).copy()
    for label in cfg.get('feature_sets',{}):out['complete_'+label]=out['complete_'+label].astype(bool)
    for col in ['signal_period_id','signal_year','accounting_year']:out[col]=out[col].astype('int64')
    if cfg.get('formation_known_date'):out['formation_known_date']=formation_known_dates(out,cfg)  # v17
    columns=['return_future_pct']+[f['name'] for f in features if f.get('required',True)]
    if out.duplicated(['company_id','signal_period']).any():raise ValueError('Duplicate estimation key')
    if len(out) and not np.isfinite(out[columns].to_numpy()).all():raise ValueError('Invalid estimation values')
    if not out.model_all_known_at_signal.all():raise ValueError('Future information in selected features')
    return d,out,pd.DataFrame(losses)
