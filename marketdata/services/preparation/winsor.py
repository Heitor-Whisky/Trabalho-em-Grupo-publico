"""Winsorization of the estimation columns, by date, with the admissibility mask."""
import numpy as np
import pandas as pd
from marketdata.services.preparation.common import _finite


def return_columns(cfg):
    """Winsorized columns measured over the return window (known only at the exit)."""
    w=cfg.get('winsorization') or {}
    if 'return_columns' in w:return set(w['return_columns'])
    return {'return_future_pct','excess_return_pct','benchmark_return_pct'}|{a['name'] for a in cfg.get('alternative_returns',[])}


def admissible(frame,name,cfg):
    """A regressor value usable for estimation: finite, known at the signal, consistent with its components and,
    when mixed scopes are excluded, not mixing individual and consolidated statements (the complete_* rule)."""
    ok=pd.Series(_finite(frame[name]),index=frame.index)
    for suffix in ['_known_at_signal','_components_consistent']:
        if name+suffix in frame:ok &= frame[name+suffix].eq(True)
    if cfg.get('exclude_mixed_scope_features') and name+'_mixed_scope' in frame:ok &= ~frame[name+'_mixed_scope'].eq(True)
    return ok


def winsorize(sample,cfg,names,suffix='_winsor',population=None):
    """Clip configured columns in place; returns the bounds table rows and dictionary notes.

    With ``population`` (rows eligible on formation-time information, ``winsorization.population``)
    the bounds of the indicator columns come from that population; return columns keep their bounds
    on the sample, whose returns are realized. With ``winsorization.admissible_only`` (v11) the bounds
    of an indicator use only its admissible values (``admissible``); with ``na_inadmissible`` its
    winsorized copy is NA where the value is not admissible, and ``<name>_admissible`` records it."""
    bounds=[];winsor_notes=[]
    if cfg.get('winsorization'):
        lo,hi=cfg['winsorization']['quantiles'];by=cfg['winsorization'].get('by')
        returns=return_columns(cfg) if population is not None else set()
        mask=bool(cfg['winsorization'].get('admissible_only'));na=bool(cfg['winsorization'].get('na_inadmissible'))
        for name in cfg['winsorization'].get('columns',names):
            feature=mask and name+'_known_at_signal' in sample and name not in return_columns(cfg)
            ok=admissible(sample,name,cfg) if feature else None
            if population is not None and name not in returns:
                view=population.assign(**{name:population[name].where(admissible(population,name,cfg))}) if feature else population
                _winsorize_on_population(sample,view,name,lo,hi,by,suffix,bounds,winsor_notes)
            else:
                _winsorize_on_sample(sample,name,lo,hi,by,suffix,bounds,winsor_notes,valid=ok)
            if feature:
                if na:sample.loc[~ok,name+suffix]=np.nan
                sample[name+'_admissible']=ok
                winsor_notes[-1]['limitation']+=(' Limites só com valores admissíveis (finitos, conhecidos na formação, consistentes e sem escopo misto).'
                                                 +(' Valores não admissíveis ficam NA na cópia winsorizada.' if na else ''))
        if population is not None:
            for b in bounds:b.setdefault('population','realized_returns')
            for w in winsor_notes:
                if w['variable'] in returns:w['limitation']+=' Retorno: limites nas linhas com retorno realizado, conhecido só na saída da janela.'
    return bounds,winsor_notes


def _winsorize_on_sample(sample,name,lo,hi,by,suffix,bounds,winsor_notes,valid=None):
    """Bounds from the sample itself (per ``by`` date when given); with ``valid``, only those values set the bounds."""
    values=sample[name] if valid is None else sample[name].where(valid)
    if by:
        # Cross-sectional bounds inside each signal date: nothing from later dates.
        groups=values.groupby(sample[by])
        sample[name+suffix]=sample[name].clip(groups.transform(lambda s:s.quantile(lo)),groups.transform(lambda s:s.quantile(hi)))
        changed=sample[name].ne(sample[name+suffix])&sample[name].notna()
        for key,g in values.groupby(sample[by]):
            bounds.append({'variable':name,by:str(key)[:10],'lower':float(g.quantile(lo)),'upper':float(g.quantile(hi)),'n':int(g.notna().sum()),'changed':int(changed.loc[g.index].sum()),'scope':f'cross-section at each {by}; past-only'})
        winsor_notes.append(dict(variable=name,suffix=suffix,formula=f'min(max(original, p{lo*100:g}(t)), p{hi*100:g}(t)) dentro de cada {by}',limitation=f'Limites calculados só com as observações da mesma data ({by}); com poucas companhias por data, os percentis cortam cerca de uma observação por lado. Original preservado.'))
        return
    a,b=values.quantile([lo,hi]);sample[name+suffix]=sample[name].clip(a,b)
    bounds.append(dict(variable=name,lower=float(a),upper=float(b),changed=int(sample[name].ne(sample[name+suffix]).sum()),scope='full retrospective estimation sample; not out-of-sample'))
    winsor_notes.append(dict(variable=name,suffix=suffix,formula=f"min(max(original, {float(a)}), {float(b)})",limitation='Percentis calculados retrospectivamente na amostra final. Original preservado; não é validação preditiva fora da amostra.'))


def _winsorize_on_population(sample,population,name,lo,hi,by,suffix,bounds,notes):
    """Bounds of an indicator from the formation-eligible population (per ``by`` date when given), applied to the sample."""
    changed=lambda:sample[name].ne(sample[name+suffix])&sample[name].notna()
    if not by:
        a,b=population[name].quantile([lo,hi]);sample[name+suffix]=sample[name].clip(a,b)
        bounds.append(dict(variable=name,lower=float(a),upper=float(b),n=int(population[name].notna().sum()),n_sample=int(sample[name].notna().sum()),
                           changed=int(changed().sum()),scope='full formation-eligible population',population='formation_eligible'))
        notes.append(dict(variable=name,suffix=suffix,formula=f"min(max(original, {float(a)}), {float(b)})",
                          limitation='Percentis na população elegível na formação (todas as datas). Original preservado.'))
        return
    groups=population.groupby(by)[name]
    lower=groups.agg(lambda s:s.quantile(lo));upper=groups.agg(lambda s:s.quantile(hi))
    sample[name+suffix]=sample[name].clip(sample[by].map(lower),sample[by].map(upper))
    flag=changed()
    for key,g in population.groupby(by):
        at=sample[by].eq(key)
        bounds.append({'variable':name,by:str(key)[:10],'lower':float(lower[key]),'upper':float(upper[key]),'n':int(g[name].notna().sum()),
                       'n_sample':int(sample.loc[at,name].notna().sum()),'changed':int(flag[at].sum()),
                       'scope':f'cross-section of formation-eligible rows at each {by}; known at formation','population':'formation_eligible'})
    notes.append(dict(variable=name,suffix=suffix,formula=f'min(max(original, p{lo*100:g}(t)), p{hi*100:g}(t)) dentro de cada {by}, percentis da população elegível na formação',
                      limitation=f'Limites calculados, em cada data ({by}), sobre as linhas que passam em todos os filtros de informação da formação, inclusive a maturação, sem exigir retorno observado. Original preservado.'))


def winsorization_changes(sample,cfg,names,population):
    """Bounds and winsorized values under the formation-eligible population against the v8 rule
    (bounds on the final sample), by variable, date and winsorization variant."""
    w=cfg['winsorization'];by=w.get('by');rows=[]
    for suffix,q in [('_winsor',w['quantiles'])]+[('_winsor_'+a['label'],a['quantiles']) for a in cfg.get('winsorization_alternatives',[])]:
        c={**cfg,'winsorization':{**w,'quantiles':q}};old=sample.copy();new=sample.copy()
        previous={(b['variable'],b.get(by)):b for b in winsorize(old,c,names,suffix=suffix)[0]}
        day=sample[by].astype(str).str[:10] if by else None
        for b in winsorize(new,c,names,suffix=suffix,population=population)[0]:
            name=b['variable'];o=previous.get((name,b.get(by)),{})
            at=day.eq(b[by]) if by else pd.Series(True,index=sample.index)
            diff=(new.loc[at,name+suffix]-old.loc[at,name+suffix]).abs()
            rows.append(dict(variable=name,suffix=suffix,date=b.get(by),population=b['population'],old_lower=o.get('lower'),old_upper=o.get('upper'),
                             new_lower=b['lower'],new_upper=b['upper'],n_population=b.get('n'),n_sample=b.get('n_sample',b.get('n')),
                             values_changed=int(diff.gt(0).sum()),max_abs_change=float(diff.max()) if diff.notna().any() else 0.0))
    return pd.DataFrame(rows)
