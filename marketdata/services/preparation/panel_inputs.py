"""Curated inputs joined to the panel before the frame: window alerts, row flags, value corrections, recovered companies and the revenue growth period."""
import numpy as np
import pandas as pd
from marketdata.services.preparation.common import GROWTH_DEFAULTS, KEY, _date, _day, _finite, _is_boolean


def join_window_alerts(panel,alerts,spec=None,flag_name='janela_com_alerta'):
    """Per-window alerts keyed by (company_id, formation_date) joined to the panel. Boolean alerts absent
    from the table are False; text alerts stay null. ``janela_com_alerta`` (or ``flag_name``): any boolean
    alert, or any text alert outside ``neutral_values`` (default: concordante); numeric columns never flag."""
    spec=spec or {}
    if not {'company_id','formation_date'}<=set(alerts):raise ValueError('Alertas de janela requerem company_id e formation_date')
    a=alerts.copy();a['_day']=_day(a.formation_date);a=a.drop(columns='formation_date')
    if a.duplicated(['company_id','_day']).any():raise ValueError('Alertas de janela repetidos para a mesma companhia e data')
    columns=[c for c in a if c not in ('company_id','_day')]
    clash=[c for c in columns+[flag_name] if c in panel]
    if clash:raise ValueError('Colunas de alerta já existem no painel: '+', '.join(clash))
    keys=panel[['company_id']].assign(_day=_day(panel.formation_date))
    lost=a.merge(keys,on=['company_id','_day'],how='left',indicator=True).query("_merge=='left_only'")
    if len(lost):raise ValueError('Alertas de janela sem linha no painel: '+str(lost[['company_id','_day']].head(5).values.tolist()))
    booleans=[c for c in columns if _is_boolean(a[c])]
    joined=keys.merge(a,on=['company_id','_day'],how='left',validate='one_to_one')
    out=panel.copy()
    for c in columns:out[c]=joined[c].fillna(False).astype(bool).to_numpy() if c in booleans else joined[c].to_numpy()
    neutral=set(spec.get('neutral_values',['concordante']))
    flag=pd.Series(False,index=out.index)
    for c in spec.get('flag_columns',[c for c in columns if c in booleans or not pd.api.types.is_numeric_dtype(a[c])]):
        flag|=out[c].astype(bool) if c in booleans else out[c].notna()&~out[c].isin(neutral)
    out[flag_name]=flag
    return out,columns


def join_row_flags(panel,flags):
    """Boolean marks per row (v11.1, inputs.row_flags) keyed by (company_id, formation_date); rows absent from the
    table are False. They only feed scenario_flags and the Gretl export, never the main sample."""
    columns=[c for c in flags if c not in ('company_id','formation_date')]
    if not columns or any(not _is_boolean(flags[c]) for c in columns):raise ValueError('Marcas por linha devem ser booleanas')
    out,columns=join_window_alerts(panel,flags,{'flag_columns':[]},flag_name='_row_flag')
    return out.drop(columns='_row_flag'),columns


VALUE_CORRECTION_COLUMNS=['company_id','reference_date','variable','action','reason','evidence']


def apply_value_corrections(panel,metadata,corrections):
    """Documented corrections of panel values (v11), keyed by statement (company, reference) and variable.

    ``action`` = ``na``: the value becomes missing in the panel (every formation row of that statement) and in
    the lineage, with the reason appended; nothing is ever imputed. ``action`` = ``documented_value`` (v17): the
    value becomes ``new_value``, read from documents known at the formation (the same-document bridge of the
    FCO after a cash flow reclassification, D2), with the same trail. ``value_corrections`` lists
    ``variable:reason`` per row. Every correction must hit at least one panel row."""
    missing=[c for c in VALUE_CORRECTION_COLUMNS if c not in corrections]
    if missing:raise ValueError('Correções de valor sem as colunas: '+', '.join(missing))
    bad=corrections.loc[~corrections.action.isin(['na','documented_value'])]
    if len(bad):raise ValueError('Correção de valor só admite action=na ou documented_value (sem imputação): '+str(bad[['company_id','reference_date','variable']].head(3).values.tolist()))
    documented=corrections.action.eq('documented_value')
    if documented.any():
        values=pd.to_numeric(corrections['new_value'],errors='coerce') if 'new_value' in corrections else pd.Series(np.nan,index=corrections.index)
        if not np.isfinite(values[documented]).all():raise ValueError('Correção documented_value sem new_value numérico')
    if corrections.evidence.fillna('').str.strip().eq('').any():raise ValueError('Correção de valor sem evidência')
    p=panel.copy();meta=metadata.copy();notes=[[] for _ in range(len(p))]
    pday=_day(p.reference_date);mday=_day(meta.reference_date)
    for c in corrections.itertuples(index=False):
        if c.variable not in p:raise ValueError('Correção de valor para variável ausente no painel: '+c.variable)
        hit=p.company_id.eq(c.company_id)&pday.eq(_day(pd.Series([c.reference_date])).iloc[0])
        if not hit.any():raise ValueError(f'Correção de valor sem linha no painel: {c.company_id} {c.reference_date} {c.variable}')
        new=float(c.new_value) if c.action=='documented_value' else np.nan
        p.loc[hit,c.variable]=new
        for i in np.flatnonzero(hit.to_numpy()):notes[i].append(f'{c.variable}:{c.reason}')
        rows=meta.company_id.eq(c.company_id)&mday.eq(_day(pd.Series([c.reference_date])).iloc[0])&meta.variable.eq(c.variable)
        meta.loc[rows,'value']=new
        label='correcao_documental_valor:' if c.action=='documented_value' else 'correcao_documental_na:'
        if 'reasons' in meta:meta.loc[rows,'reasons']=meta.loc[rows,'reasons'].map(lambda x:list(x if x is not None else [])+[label+c.reason])
    p['value_corrections']=[';'.join(n) if n else None for n in notes]
    return p,meta


def recovered_flags(panel,universe,column='recovered'):
    """Company-level flag from a universe file (e.g. round14/universo_v9.parquet); absent companies are False."""
    if universe.company_id.duplicated().any():raise ValueError('Universo com companhia repetida')
    if column not in universe:raise ValueError('Universo sem a coluna '+column)
    return panel.company_id.map(universe.set_index('company_id')[column].astype(bool)).fillna(False).astype(bool)


def _fiscal_start(end,month):
    first=month%12+1
    return pd.Timestamp(end.year if end.month>=first else end.year-1,first,1)


def _months(start,end):
    return float(np.rint(((end-start).days+1)/30.4375)) if pd.notna(start) and pd.notna(end) else np.nan


def revenue_growth_period(panel,documents,metadata,spec=None):
    """Compared periods and alerts of the year-to-date revenue growth (no exclusions).

    Document: the one that supplied the current year-to-date revenue in the lineage, else the
    observation's. Expected months: from the fiscal year start given by the month of the company's
    latest DFP reference on or before the row's reference (as ``KnowledgeQuarters.fiscal_year_end_month``,
    so a change of fiscal year end is followed); without an earlier DFP, its most frequent DFP month,
    else December. Compared months: from the
    document's economic periods, the earliest start in the twelve months up to the reference date
    (current) and, for the comparative, the earliest start and the latest end in the twelve months
    before. A reported zero current revenue is an alert; a zero that the lineage does not report
    (another route or reasons) is an absence: the growth is nulled in panel and lineage, documented in
    ``revenue_growth_correction``. Returns the panel and the lineage, both copies."""
    s={**GROWTH_DEFAULTS,**(spec if isinstance(spec,dict) else {})}
    if not {'formation_date','next_formation_date','observation_document'}<=set(panel):raise ValueError('revenue_growth_period requer datas de formação comuns e observation_document')
    p=panel.copy();meta=metadata.copy()
    docs=documents.copy();docs['_starts']=docs.economic_starts.map(lambda x:tuple(sorted(x)) if x is not None else ());docs['_ends']=docs.economic_ends.map(lambda x:tuple(sorted(x)) if x is not None else ())
    conflict=docs.drop_duplicates(['document_key','_starts','_ends']).document_key.duplicated()
    if conflict.any():raise ValueError('Documento com períodos econômicos diferentes entre tabelas: '+str(docs.drop_duplicates(['document_key','_starts','_ends']).document_key[conflict].iloc[0]))
    docs=docs.drop_duplicates('document_key',keep='last').set_index('document_key')
    dfp=docs.loc[docs.document_type.eq('DFP'),['company_id','reference_date']].assign(reference_date=lambda x:_date(x.reference_date)).dropna()
    modal=dfp.groupby('company_id').reference_date.agg(lambda r:int(r.dt.month.mode().iloc[0]))
    closes={c:np.sort(g.reference_date.to_numpy()) for c,g in dfp.groupby('company_id')}
    def year_end(company,ref):
        i=np.searchsorted(closes[company],ref.to_datetime64(),side='right') if company in closes else 0
        return pd.Timestamp(closes[company][i-1]).month if i else int(modal.get(company,12))
    review=bool(s['review_starts']);day=pd.Timedelta(days=1);one_year=pd.DateOffset(years=1)
    itr_periods,itr_ytd={},{}
    if review:  # v17 (D10): the ITRs of each company and their year-to-date revenue, also of the statements no formation date used
        for company,g in docs.loc[docs.document_type.eq('ITR')].groupby('company_id'):
            itr_periods[company]=[(pd.Timestamp(r),{pd.Timestamp(x) for x in st}) for r,st in zip(g.reference_date,g._starts)]
        ytd=meta.loc[meta.variable.eq(s['current'])]
        itr_ytd=dict(zip(zip(ytd.company_id,_day(ytd.reference_date)),pd.to_numeric(ytd.value,errors='coerce')))
    def itr_confirms(company,fiscal,end,value):
        """The last ITR before ``end`` of the fiscal year started at ``fiscal`` has that start and a positive year-to-date revenue not above ``value``."""
        inside=[(r,st) for r,st in itr_periods.get(company,[]) if fiscal<r<end]
        if not inside:return False
        last=max(r for r,_ in inside);starts=set().union(*(st for r,st in inside if r==last))
        return bool(starts&{fiscal,fiscal-day}) and 0<itr_ytd.get((company,last.strftime('%Y-%m-%d')),np.nan)<=value
    current=meta.loc[meta.variable.eq(s['current'])].set_index(KEY).reindex(pd.MultiIndex.from_frame(p[KEY]))
    # A key without a lineage row reindexes to NaN (a float), not to a list.
    lineage_doc=current.component_documents.map(lambda x:x[0] if isinstance(x,(list,tuple,np.ndarray)) and len(x) else None).to_numpy() if 'component_documents' in current else [None]*len(p)
    p['revenue_growth_document']=[a if isinstance(a,str) else b for a,b in zip(lineage_doc,p.observation_document)]
    months,comparative,expected,reviewed=[],[],[],[]
    values=zip(pd.to_numeric(p[s['current']],errors='coerce'),pd.to_numeric(p[s['prior']],errors='coerce'))
    for doc,ref,company,(now_value,prior_value) in zip(p.revenue_growth_document,_date(p.reference_date),p.company_id,values):
        expected.append(_months(_fiscal_start(ref,year_end(company,ref)),ref) if pd.notna(ref) else np.nan)
        if doc not in docs.index or pd.isna(ref):months.append(np.nan);comparative.append(np.nan);reviewed.append(False);continue
        starts=[pd.Timestamp(x) for x in docs.at[doc,'_starts']];ends=[pd.Timestamp(x) for x in docs.at[doc,'_ends']]
        changed=False
        if review:  # v17: a start on the eve of the fiscal year, or of the comparative one, is that year's first day
            fiscal=_fiscal_start(ref,year_end(company,ref));eve={fiscal-day,fiscal-one_year-day}
            changed=bool(eve&set(starts));starts=[x+day if x in eve else x for x in starts]
        year=ref-pd.DateOffset(months=12)+pd.offsets.MonthEnd(0);two=year-pd.DateOffset(months=12)+pd.offsets.MonthEnd(0)
        now=[x for x in starts if year<x<=ref];before=[x for x in starts if two<x<=year];last=[x for x in ends if two<x<=year]
        current_months=_months(min(now),ref) if now else np.nan
        comparative_months=_months(min(before),max(last)) if before and last else np.nan
        if review and docs.at[doc,'document_type']=='DFP':  # v17: the typed start of a DFP against the ITRs of the same fiscal year
            if current_months!=expected[-1] and itr_confirms(company,fiscal,ref,now_value):current_months=expected[-1];changed=True
            if comparative_months!=expected[-1] and itr_confirms(company,fiscal-one_year,fiscal,prior_value):comparative_months=expected[-1];changed=True
        months.append(current_months);comparative.append(comparative_months);reviewed.append(changed)
    p['revenue_growth_months']=months;p['revenue_growth_comparative_months']=comparative;p['revenue_growth_expected_months']=expected
    if review:p['revenue_growth_start_reviewed']=reviewed
    growth=pd.to_numeric(p[s['growth']],errors='coerce');now=pd.to_numeric(p[s['current']],errors='coerce');prior=pd.to_numeric(p[s['prior']],errors='coerce')
    regular=p.revenue_growth_months.isin([3,6,9,12])&p.revenue_growth_months.eq(p.revenue_growth_comparative_months)&p.revenue_growth_months.eq(p.revenue_growth_expected_months)
    p['revenue_growth_period_irregular']=_finite(growth)&~regular
    assets=pd.to_numeric(p[s['assets']],errors='coerce')
    p['revenue_growth_prior_base_assets_pct']=100*prior*12/p.revenue_growth_comparative_months/assets.where(assets.gt(0))
    p['revenue_growth_small_base']=_finite(p.revenue_growth_prior_base_assets_pct)&p.revenue_growth_prior_base_assets_pct.lt(s['small_base_annual_pct'])
    p['revenue_current_zero']=now.eq(0)
    route=current.calculation_route.to_numpy() if 'calculation_route' in current else ['reported']*len(p)
    why=current.reasons.map(lambda x:len(x) if isinstance(x,(list,np.ndarray)) else 0).to_numpy() if 'reasons' in current else [0]*len(p)
    traced=current.variable.notna().to_numpy()
    absent=p.revenue_current_zero&pd.Series([t and (r!='reported' or n>0) for t,r,n in zip(traced,route,why)],index=p.index)
    p['revenue_growth_correction']=np.where(absent,'receita_atual_zero_por_ausencia',None)
    if absent.any():
        p.loc[absent,s['growth']]=np.nan
        hit=set(map(tuple,p.loc[absent,KEY].values));rows=meta.variable.eq(s['growth'])&pd.Series([k in hit for k in map(tuple,meta[KEY].values)],index=meta.index)
        meta.loc[rows,'value']=np.nan
        if 'reasons' in meta:meta.loc[rows,'reasons']=meta.loc[rows,'reasons'].map(lambda x:list(x if x is not None else [])+['correcao_receita_zero_por_ausencia'])
    # Previous formation date of the same company (its next formation date is this one).
    prev=p[['company_id','observation_document']].assign(_day=_day(p.next_formation_date)).rename(columns={'observation_document':'_previous'})
    p['same_statement_as_previous_date']=(p[['company_id']].assign(_day=_day(p.formation_date)).merge(prev,on=['company_id','_day'],how='left',validate='one_to_one')
                                          ._previous.eq(p.observation_document.to_numpy()).to_numpy())
    return p,meta


def growth_extremes(sample,spec=None):
    """Growth above the high cut or below the low cut, classified by the first mechanical cause."""
    s={**GROWTH_DEFAULTS,**(spec if isinstance(spec,dict) else {})};g=sample[s['feature']]
    x=sample.loc[g.gt(s['extreme_high_pct'])|g.lt(s['extreme_low_pct'])].copy()
    x['classification']=np.select([x.revenue_current_zero.eq(True),x.revenue_growth_period_irregular.eq(True),x.revenue_growth_small_base.eq(True)],
                                  ['receita_atual_zero','periodo_irregular','base_anterior_pequena'],'sem_causa_mecanica')
    keep=['estimation_id','company_id','name','formation_date','reference_date','revenue_growth_document',s['current'],s['prior'],s['feature'],
          'revenue_growth_months','revenue_growth_comparative_months','revenue_growth_expected_months','revenue_growth_prior_base_assets_pct',
          'revenue_growth_small_base','revenue_growth_period_irregular','revenue_current_zero','same_statement_as_previous_date','classification']
    return x[[c for c in keep if c in x]].sort_values(s['feature'])
