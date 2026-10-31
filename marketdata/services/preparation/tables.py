"""Descriptive tables of a sample: gaps, statistics, collinearity and sector groups."""
import numpy as np
import pandas as pd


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
            # inside the span a statement was already known, so a quarter without a formation row means that statement
            # passed the age limit with nothing newer known (v15; it was labelled no_disclosure_in_signal_quarter before)
            rows.append(dict(company_id=company,signal_period_id=p,signal_period=f'{p//4}Q{p%4+1}',
                reason=first.primary_exclusion if first is not None else 'latest_statement_older_than_limit',
                reference_date=first.reference_date if first is not None else None,
                feature_internal_gap_causes=first.get('feature_internal_gap_causes') if first is not None else None))
    return pd.DataFrame(rows,columns=['company_id','signal_period_id','signal_period','reason','reference_date','feature_internal_gap_causes'])


def _vifs(x,xs,label,n,extra=None):
    out=[]
    for v in xs:
        y=x[v].to_numpy();others=x[[k for k in xs if k!=v]].to_numpy()
        design=np.column_stack([np.ones(len(x)),others]);beta=np.linalg.lstsq(design,y,rcond=None)[0]
        sst=float(((y-y.mean())**2).sum());sse=float(((y-design@beta)**2).sum())
        out.append(dict(variable=v,transformation=label,vif=sst/sse if sst>0 and sse>1e-20 else None,n=n,**(extra or {})))
    return out


def descriptive_tables(sample,features,names=None,collinearity_sets=None):
    """Descriptive statistics, correlations, within-company variation and variance inflation factors. ``collinearity_sets`` (v15.5,
    {set: [columns]}): one VIF table per regressor set, on the rows complete in that set (complete_<set> when present), with a ``set``
    column; without it, the VIFs of every column after the first in ``names`` on their complete cases (dependents included, as before)."""
    names=names or ['return_future_pct']+[f['name'] for f in features]
    stats=sample[names].describe(percentiles=[.01,.05,.5,.95,.99]).T.reset_index(names='variable')
    corr=sample[names].corr().rename_axis('variable').reset_index()
    within=[];vifs=[]
    for name in names:
        by=sample.groupby('company_id')[name].agg(['count','std','nunique'])
        within.append(dict(variable=name,companies=len(by),single_observation_companies=int(by['count'].eq(1).sum()),
          no_within_variation_companies=int((by['count'].gt(1)&by['nunique'].le(1)).sum())))
    groups=collinearity_sets.items() if collinearity_sets else [(None,names[1:])]
    for group,xs in groups:
        # Optional features may be missing; collinearity uses complete cases (n is reported).
        rows=sample['complete_'+group].astype(bool) if group and 'complete_'+group in sample else pd.Series(True,index=sample.index)
        complete=sample.loc[rows].dropna(subset=xs)
        demean=lambda by:complete[xs]-complete.groupby(by)[xs].transform('mean')
        # the table of earlier versions keeps its two transformations; the sets add the within-date one
        steps=[('levels',complete[xs])]+([('demeaned_date',demean('signal_date'))] if group else [])+[('demeaned_company',demean('company_id'))]
        for label,x in steps:
            vifs+=_vifs(x,xs,label,len(x),dict(set=group) if group else None)
    return stats,corr,pd.DataFrame(within),pd.DataFrame(vifs)


def sector_groups(sectors,spec):
    """Explicit grouping of sector labels (e.g. CVM activity sectors into macro-sectors); unmapped labels fail."""
    mapping=spec['mapping']
    unmapped=sorted(set(sectors.dropna())-set(mapping))
    if unmapped and spec.get('unmapped','error')=='error':raise ValueError('Setores sem grupo: '+'; '.join(unmapped))
    return sectors.map(mapping)
