"""Coverage by company and the scenarios of a delivery, including the fallback of an earlier statement."""
import numpy as np
import pandas as pd
import polars as pl
from marketdata.services import quality_flags as qf
from marketdata.services.preparation.common import KEY, LIQUIDITY_STEPS, MATURITY_STEP, _day, return_steps
from marketdata.services.preparation.frame import prepare_frame
from marketdata.services.preparation.winsor import admissible


def company_coverage(audit,universe,cfg):
    """Descriptive coverage per company and per company x formation date; nothing is filtered.

    Stages per date (cumulative): statement known; accounting usable (every formation-information filter
    except liquidity and maturity); security eligible (liquidity); formation eligible (maturity too);
    return observed (security eligible and every return step); final row."""
    spec=cfg['company_coverage'] if isinstance(cfg['company_coverage'],dict) else {}
    steps=return_steps(cfg);h=cfg['horizon_months'];status=f'return_status_{h}m'
    a=audit.copy();r=a.exclusion_reasons.map(set)
    a['accounting_usable']=r.map(lambda x:not x-LIQUIDITY_STEPS-steps-{MATURITY_STEP})
    a['security_eligible']=a.accounting_usable&r.map(lambda x:not x&LIQUIDITY_STEPS)
    a['return_observed']=a.security_eligible&r.map(lambda x:not x&steps)
    if 'formation_eligible' not in a:a['formation_eligible']=a.security_eligible&r.map(lambda x:MATURITY_STEP not in x)
    stage=['has_statement','accounting_usable','security_eligible','formation_eligible','return_observed','included_main']
    a['has_statement']=True
    extra=[c for c in ['reference_date','selection_reason',status] if c in a]
    companies=pd.Index(list(dict.fromkeys(list(universe.company_id)+list(a.company_id))),name='company_id')
    dates=pd.Index(sorted(a.signal_date.dropna().unique()),name='formation_date')
    grid=pd.MultiIndex.from_product([companies,dates]).to_frame(index=False)
    state=grid.merge(a[['company_id','signal_date']+stage+['primary_exclusion']+extra].rename(columns={'signal_date':'formation_date'}),
                     on=['company_id','formation_date'],how='left',validate='one_to_one')
    for c in stage:state[c]=state[c].fillna(False).astype(bool)
    # no formation row: before the company's first statement there is none (sem_demonstracao); after it, the latest known
    # statement passed the age limit with nothing newer known (demonstracao_defasada, v15)
    seen=state.groupby('company_id').has_statement.cummax().groupby(state.company_id).shift(fill_value=False).astype(bool)
    state['primary_exclusion']=state.primary_exclusion.where(state.primary_exclusion.notna(),
                                                             np.where(seen,'demonstracao_defasada','sem_demonstracao'))
    order={d:i for i,d in enumerate(dates)}
    rows=[]
    for company,g in state.groupby('company_id',sort=False):
        final=sorted(order[d] for d in g.loc[g.included_main,'formation_date'])
        runs=[];run=0
        for i,k in enumerate(final):
            run=run+1 if i and k==final[i-1]+1 else 1;runs.append(run)
        known=g.loc[g.has_statement,'formation_date'];chosen=g.loc[g.included_main,'formation_date']
        lost=g.loc[g.has_statement&~g.included_main]
        row=dict(company_id=company,in_panel=bool(g.has_statement.any()),statement_dates=int(g.has_statement.sum()),accounting_usable_dates=int(g.accounting_usable.sum()),
                 security_eligible_dates=int(g.security_eligible.sum()),formation_eligible_dates=int(g.formation_eligible.sum()),
                 return_observed_dates=int(g.return_observed.sum()),final_rows=len(final),first_statement_date=known.min(),last_statement_date=known.max(),
                 first_date=chosen.min(),last_date=chosen.max(),longest_run=max(runs,default=0),segments=sum(1 for x in runs if x==1),
                 losses_delisting=int(lost[status].eq('adjusted_close_missing_at_endpoint').sum()) if status in lost else 0,
                 losses_b3_break=int(lost[status].eq('adjustment_break_in_window').sum()) if status in lost else 0)
        row.update({'losses_'+k:int(v) for k,v in lost.primary_exclusion.value_counts().items()})
        rows.append(row)
    cov=pd.DataFrame(rows)
    codes=[c for c in cov if c.startswith('losses_') and c not in ('losses_delisting','losses_b3_break')]
    cov[codes]=cov[codes].fillna(0).astype('int64')
    for k in spec.get('short_series_thresholds',[4,8,12]):cov[f'short_series_lt_{k}']=cov.final_rows.lt(k)
    u=universe.drop_duplicates('company_id').set_index('company_id')
    cov['in_universe']=cov.company_id.isin(u.index)
    for c in ['name','included','review_class','review_decision','review_reason','recovered']:
        if c in u:cov[c]=cov.company_id.map(u[c])
    if 'reasons' in u:cov['universe_reasons']=cov.company_id.map(u.reasons.map(lambda x:';'.join(x) if x is not None and len(x) else None))
    return cov,state


def auto_scenarios(cfg,labels):
    """Sensitivity scenarios implied by the new keys, unless the configuration already names them."""
    flags=cfg.get('exclusion_flags',[]);out=[]
    # v14: without a maturity rule (minimum_prior_usable_quarters null) the other basis changes nothing, so no scenario
    if cfg.get('maturity_basis')=='formation_eligible' and cfg.get('minimum_prior_usable_quarters'):out.append(('maturacao_v8',{'maturity_basis':'usable_rows'}))
    if 'window_alerts' in cfg['inputs']:
        out.append(('sem_janelas_com_alerta',{'exclusion_flags':flags+[dict(column='janela_com_alerta',code='janela_com_alerta',return_dependent=True,
                    explanation='Janela de retorno com alerta de fonte ou de provento')]}))
    if cfg.get('revenue_growth_period'):
        out.append(('crescimento_sem_base_pequena',{'exclusion_flags':flags+[dict(column='revenue_growth_small_base',code='revenue_growth_small_base',
                    explanation='Crescimento da receita sobre base do ano anterior pequena')]}))
    if cfg.get('recovered_company'):
        out.append(('sem_recuperadas',{'exclusion_flags':flags+[dict(column='recovered_company',code='recovered_company',
                    explanation='Companhia recuperada na revisão do universo (round14)')]}))
    if 'comparability_alerts' in cfg['inputs']:
        out.append(('sem_quebra_comparabilidade',{'exclusion_flags':flags+[dict(column='quebra_comparabilidade',code='quebra_comparabilidade',
                    explanation='Indicador com quebra de comparabilidade por evento societário')]}))
    for s in cfg.get('company_flags',[]):
        out.append((s.get('scenario','sem_'+s['name']),{'exclusion_flags':flags+[dict(column=s['name'],code=s['name'],explanation=s.get('explanation',s['name']))]}))
    for label,column,text in (cfg.get('scenario_flags') or []):
        out.append((label,{'exclusion_flags':flags+[dict(column=column,code=column,explanation=text)]}))
    return [(label,patch) for label,patch in out if label not in labels]


def quality_scenarios(cfg,labels):
    """Scenarios sem_<flag> of the v11.4 quality flags; computed after every older scenario, so their lines go at the end."""
    flags=cfg.get('exclusion_flags',[])
    return [(f.get('scenario','sem_'+f['name']),{'exclusion_flags':flags+[dict(column=f['name'],code=f['name'],explanation=f.get('explanation',f['name']))]})
            for f in (cfg.get('quality_flags') or {}).get('flags',[]) if f.get('scenario','sem_'+f['name']) not in labels]


def extra_row_scenarios(spec,audit,sample,state,bounds,cfg,inputs,groups=None):
    """Rows added to the main sample by each scenario (v11.4) and their lines of sensibilidade (counts of the main sample plus the
    added rows, the added rows and the mean return). The added rows keep their formation-time regressors, winsorized with the base's
    bounds; their return is the scenario's assumption."""
    features=[f['name'] for f in cfg['features']];by=(cfg.get('winsorization') or {}).get('by')
    keep=['estimation_id','company_id','name','sector']+([groups['column']] if groups else [])+['formation_date','reference_date','signal_period','signal_period_id',
          'firm_id','cvm_code','observation_document','provider_symbol','entry_date','exit_date','primary_exclusion']+['complete_'+k for k in cfg.get('feature_sets',{})]
    tables,lines=[],[]
    def add(label,rows,returns,note):
        t=qf.extra_rows_table(rows,label,np.asarray(returns,dtype=float),bounds,by,features,lambda frame,name:admissible(frame,name,cfg),keep)
        t['scenario_note']=note;tables.append(t)
        companies=set(sample.company_id)|set(t.company_id);refs=pd.concat([sample.reference_date.astype(str),t.reference_date.astype(str)])
        lines.append(dict(scenario=label,observations=len(sample)+len(t),companies=len(companies),reference_first=refs.min(),reference_last=refs.max(),
                          added_rows=len(t),mean_return_pct=float(np.mean(np.concatenate([sample.return_future_pct.to_numpy(dtype=float),np.asarray(returns,dtype=float)])))))
    last_trade=[]
    if spec.get('delisting'):
        if state is None:raise ValueError('extra_row_scenarios.delisting requer company_coverage')
        still=isinstance(spec['delisting'],dict) and spec['delisting'].get('exclude_still_trading',False)
        rows=qf.delisting_rows(state,audit,cfg['horizon_months']) if still else qf.delisting_rows(state,audit)
        for r in (spec['delisting'] if isinstance(spec['delisting'],dict) else {}).get('returns_pct',[-30,-100]):
            add(f"deslistagem_{'menos_' if r<0 else ''}{abs(int(r))}",rows,[float(r)]*len(rows),f'retorno de {r:g}% atribuído à janela do fim da negociação')
        # B1 of 08/12/2026: a main-sample window priced at the last trade (no documented terminal value) takes the assumed returns too.
        marked=sample.loc[sample.price_source.eq('last_trade_marked')] if 'price_source' in sample else sample.iloc[:0]
        for r in (spec['delisting'] if isinstance(spec['delisting'],dict) else {}).get('last_trade_returns_pct',[]):
            last_trade.append(dict(label=f"deslistagem_ultimo_negocio_{'menos_' if r<0 else ''}{abs(int(r))}",
                                   rows=marked[['company_id','formation_date']].assign(return_pct=float(r)).to_dict('records'),
                                   note=f'retorno de {r:g}% no lugar do último negócio nas janelas de saída sem valor documentado'))
    if spec.get('e10_bounds'):
        reconstructions=pl.read_csv(inputs['e10_reconstructions'],infer_schema_length=0).to_pandas()
        rows=qf.e10_rows(audit,reconstructions,cfg['horizon_months'],return_steps(cfg))
        both=rows.loc[rows.e10_lower_pct.notna()&rows.e10_upper_pct.notna()]
        add('e10_limite_inferior',both,both.e10_lower_pct.to_numpy(),'subscrição do E10 suspensa: direitos sem valor (retorno_sem_direito)')
        add('e10_limite_superior',both,both.e10_upper_pct.to_numpy(),'subscrição do E10 suspensa: direitos pelo preço observado ou a um tique (retorno_reconstruido)')
    for fixed in spec.get('fixed_rows') or []:  # v12: documented observations with the scenario's return
        keys=pd.DataFrame(fixed['rows'])[['company_id','formation_date','return_pct']]
        keys['_fd']=pd.to_datetime(keys.pop('formation_date'))
        rows=audit.assign(_fd=pd.to_datetime(audit.formation_date)).merge(keys,on=['company_id','_fd'],how='inner',validate='one_to_one')
        if len(rows)!=len(keys):raise ValueError(f"extra_row_scenarios.fixed_rows {fixed['label']}: observação ausente da auditoria")
        main=sample[['company_id']].assign(_fd=pd.to_datetime(sample.formation_date))
        if len(rows.merge(main,on=['company_id','_fd'])):raise ValueError(f"extra_row_scenarios.fixed_rows {fixed['label']}: observação já na amostra principal")
        add(fixed['label'],rows.drop(columns=['_fd']),rows.return_pct.to_numpy(dtype=float),fixed.get('note',''))
    for fixed in (spec.get('replaced_rows') or [])+last_trade:  # v17: a documented alternative return for rows that stay in the main sample
        keys=pd.DataFrame(fixed['rows']).reindex(columns=['company_id','formation_date','return_pct']).rename(columns={'return_pct':'_alternative'})
        keys['_fd']=pd.to_datetime(keys.pop('formation_date'))
        main=sample.assign(_fd=pd.to_datetime(sample.formation_date)).merge(keys,on=['company_id','_fd'],how='left',validate='one_to_one')
        if main._alternative.notna().sum()!=len(keys):raise ValueError(f"extra_row_scenarios.replaced_rows {fixed['label']}: observação fora da amostra principal")
        rows=audit.assign(_fd=pd.to_datetime(audit.formation_date)).merge(keys,on=['company_id','_fd'],how='inner',validate='one_to_one')
        if len(rows)!=len(keys):raise ValueError(f"extra_row_scenarios.replaced_rows {fixed['label']}: observação ausente da auditoria")
        t=qf.extra_rows_table(rows.drop(columns=['_fd']),fixed['label'],rows._alternative.to_numpy(dtype=float),bounds,by,features,lambda frame,name:admissible(frame,name,cfg),keep)
        t['scenario_note']=fixed.get('note','');t['replaces_main_row']=True;tables.append(t)
        refs=sample.reference_date.astype(str)
        lines.append(dict(scenario=fixed['label'],observations=len(sample),companies=sample.company_id.nunique(),reference_first=refs.min(),reference_last=refs.max(),
                          added_rows=0,replaced_rows=len(t),mean_return_pct=float(main._alternative.fillna(main.return_future_pct).mean())))
    return (pd.concat(tables,ignore_index=True) if tables else pd.DataFrame(columns=['scenario'])),lines


def gretl_restrictions(aliases,extra=None,note=None):
    """Ready restriction lines (one block per scenario) for the exported Gretl columns; ``extra`` (v11) adds
    (label, Gretl condition kept, text) blocks; ``note`` (v11.2, ``gretl_restrictions_note``) adds comment lines."""
    lines=['# Restrições prontas para os cenários; executar depois de abrir base_gretl.csv e definir o painel.']+['# '+x for x in (note or [])]
    for column,label,text in [('revenue_growth_small_base','crescimento_sem_base_pequena','retira o crescimento sobre base do ano anterior pequena'),
                              ('janela_com_alerta','sem_janelas_com_alerta','retira as janelas com alerta de fonte ou de provento'),
                              ('recovered_company','sem_recuperadas','retira as companhias recuperadas na round14')]:
        if column in aliases:lines+=[f'# Cenário {label}: {text}.',f'smpl {aliases[column]} == 0 --restrict','smpl full']
    for label,condition,text in (extra or []):lines+=[f'# Cenário {label}: {text}.',f'smpl {condition} --restrict','smpl full']
    return '\n'.join(lines)+'\n' if len(lines)>1 else None


FALLBACK_RULES={'R1':{'feature_not_known_at_signal'},
                'R2':{'feature_not_known_at_signal','missing_or_invalid_feature','mixed_scope_feature','invalid_denominator',
                      'inconsistent_feature_components','core_internal_gap_in_feature'}}


def fallback_panel(panel,meta,cfg,previous,rule,audit,reprocess):
    """Panel where rows whose latest statement fails a statement-level step of ``rule`` take the previous
    statement known at the same formation date (``demonstracoes_anteriores`` of the formation), with the
    same instrument and return window. R1: only when a component was not yet available by the formation date;
    R2: any statement-level failure. ``reprocess`` redoes the panel-level derivations (growth period, value
    corrections) on the substituted rows. Returns the panel, the lineage and the substituted keys."""
    if rule not in FALLBACK_RULES:raise ValueError('statement_fallback: regra desconhecida '+str(rule))
    okey=cfg.get('observation_key',KEY);steps=FALLBACK_RULES[rule]
    failing=audit.loc[audit.exclusion_reasons.map(lambda r:bool(set(r)&steps)),okey]
    prev=previous.copy();prev['_day']=_day(prev.formation_date)
    keys=failing.assign(_day=_day(failing.formation_date)).merge(prev[['company_id','_day']],on=['company_id','_day'])
    p=panel.copy();p['_day']=_day(p.formation_date)
    hit=p.set_index(['company_id','_day']).index.isin(keys.set_index(['company_id','_day']).index)
    columns=[c for c in prev if c not in ('company_id','formation_date','_day') and c in p]
    replacement=p.loc[hit,['company_id','_day']].merge(prev,on=['company_id','_day'],how='left',validate='one_to_one')
    for c in columns:
        values=replacement[c].to_numpy()
        if p[c].dtype!=object and replacement[c].dtype==object:p[c]=p[c].astype(object)
        p.loc[hit,c]=values
    p['statement_fallback_used']=hit
    p,m=reprocess(p.drop(columns='_day'),meta)
    return p,m,int(hit.sum())


def statement_fallback_rows(panel,meta,cfg,previous,audit,reprocess):
    """Sensitivity rows of the fallback rules (R1, R2) listed in ``statement_fallback.scenarios``."""
    spec=cfg.get('statement_fallback') or {};rows=[]
    for rule in spec.get('scenarios',[]):
        p,m,n=fallback_panel(panel,meta,cfg,previous,rule,audit,reprocess)
        _,s,_=prepare_frame(p,m,cfg)
        rows.append(dict(scenario='demonstracao_anterior_'+rule,observations=len(s),companies=s.company_id.nunique(),reference_first=s.reference_date.min(),
                         reference_last=s.reference_date.max(),substituted_rows=n,rows_with_fallback=int(s.statement_fallback_used.sum())))
    return rows


def minimum_observation_scenarios(sample,spec):
    """Counts per company in the final sample (ex post) and the sample kept by each threshold, in the main
    sample and, with ``common_set``, in the common sample counted on its own rows; nothing is filtered."""
    sets=spec.get('common_set');n=sample.groupby('company_id').company_id.transform('size')
    sample['company_rows_main']=n.astype('int64');rows=[];extra=[]
    if sets:
        common=sample['complete_'+sets].astype(bool)
        sample['company_rows_common']=sample.company_id.map(sample.loc[common].groupby('company_id').size()).fillna(0).astype('int64')
    for k in spec['thresholds']:
        keep=sample.company_rows_main.ge(k)
        rows.append(dict(scenario=f'minimo_{k}_obs',observations=int(keep.sum()),companies=int(sample.loc[keep,'company_id'].nunique()),
                         reference_first=sample.loc[keep,'reference_date'].min(),reference_last=sample.loc[keep,'reference_date'].max()))
        extra.append((f'minimo_{k}_obs',f'n_firm_main >= {k}',f'mantém as companhias com pelo menos {k} linhas na amostra principal (contagem ex post)'))
        if sets and spec.get('gretl_common'):  # v11.2: both ways of counting inside the common sample, ready for Gretl
            extra.append((f'minimo_{k}_obs_principal_na_comum',f'complete_common == 1 && n_firm_main >= {k}',
                          f'amostra comum das companhias com pelo menos {k} linhas na principal (contagem na principal, depois o recorte da comum)'))
            extra.append((f'minimo_{k}_obs_comum',f'complete_common == 1 && n_firm_common >= {k}',
                          f'amostra comum das companhias com pelo menos {k} linhas dentro da própria amostra comum (cenário minimo_{k}_obs_comum)'))
        if sets:
            keep=common&sample.company_rows_common.ge(k)
            rows.append(dict(scenario=f'minimo_{k}_obs_comum',observations=int(keep.sum()),companies=int(sample.loc[keep,'company_id'].nunique()),
                             reference_first=sample.loc[keep,'reference_date'].min(),reference_last=sample.loc[keep,'reference_date'].max()))
    return rows,extra
