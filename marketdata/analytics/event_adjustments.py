"""Limited ex-date reinvestment index from RAW unit prices, never cash-adjusted.

Quantity ratio = new shares / old shares. TR gross factor on ex date is
(raw_close * quantity_ratio + cash entitlement per OLD share) / previous_close.
Cash per NEW share is multiplied by the ratio. Gross JCP is the default;
net requires an explicit documented net amount, never an assumed tax rate.
Reinvestment at ex close is a receivable convention, not payment-date wealth.
"""
from decimal import Decimal
import polars as pl
from marketdata.services.structured_events import active_events


def adjust_window(quotes, events, instrument_id, convention='gross', coverage=None, expected_sessions=None):
    if convention not in ('gross','net'):raise ValueError('Convenção deve ser gross ou net')
    q=quotes.filter(pl.col('instrument_id')==instrument_id).sort('date')
    if q.is_empty():raise ValueError('Janela sem cotações')
    if q['date'].n_unique()!=q.height:raise ValueError('Múltiplas cotações por instrumento/dia')
    if 'price_basis' in q.columns and set(q['price_basis'])!={'raw_unadjusted'}:raise ValueError('O motor exige preços brutos')
    if q.filter(pl.col('close_per_unit').is_null() | (pl.col('close_per_unit')<=0)).height:raise ValueError('Preço bruto ausente ou inválido')
    dates=q['date'].cast(pl.String).to_list();lo,hi=dates[0],dates[-1]
    applied=[];issues=[];daily={}
    if expected_sessions is None:issues.append('quote_calendar_not_verified')
    elif sorted(d for d in expected_sessions if lo<=d<=hi)!=dates:issues.append('missing_quote_on_expected_session')
    if not coverage or coverage.get('status')!='complete' or coverage.get('instrument_id')!=instrument_id or coverage.get('start','9999')>lo or coverage.get('end','')<hi or not coverage.get('source_sha256'):
        issues.append('event_census_not_proven_complete')
    for e in active_events(events):
        if e['instrument_id']!=instrument_id:continue
        if 'isin' in q.columns and set(q['isin'].drop_nulls())!={e['isin']}:
            raise ValueError('ISIN do evento não corresponde às cotações')
        if 'reference_company_id' in q.columns and set(q['reference_company_id'].drop_nulls())!={e['company_id']}:
            raise ValueError('Companhia do evento não corresponde às cotações')
        if not e.get('ex_date'):
            issues.append('event_missing_ex_date:'+e['event_id']);continue
        if not lo<e['ex_date']<=hi:continue
        if e['status']!='confirmed':issues.append('unconfirmed_event:'+e['event_id']);continue
        if e['type'] not in ('split','reverse_split','dividend','jcp'):
            issues.append('unsupported_event:'+e['event_id']);continue
        if e['ex_date'] not in dates:issues.append('event_without_quote:'+e['event_id']);continue
        day=daily.setdefault(e['ex_date'],{'ratio':Decimal(1),'cash_old':Decimal(0),'cash_new':Decimal(0),'quantity_events':0,'ids':[]})
        if e['type'] in ('split','reverse_split'):
            ratio=Decimal(str(e.get('quantity_ratio','NaN')))
            if not ratio.is_finite() or ratio<=0 or e.get('ratio_orientation')!='new_per_old':raise ValueError('Fator/orientação inválida')
            if (e['type']=='split' and ratio<=1) or (e['type']=='reverse_split' and ratio>=1):raise ValueError('Tipo incompatível com fator')
            day['quantity_events']+=1
            if day['quantity_events']>1:raise ValueError('Múltiplos eventos de quantidade simultâneos exigem composição externa explícita')
            day['ratio']=ratio
        else:
            if e.get('currency')!='BRL' or e.get('cash_basis') not in ('old_share','new_share'):raise ValueError('Moeda/base por ação não documentada')
            if e.get('cash_convention')!=convention:raise ValueError('Provento incompatível com convenção solicitada')
            cash=Decimal(str(e.get('cash_per_unit','NaN')))
            if not cash.is_finite() or cash<0:raise ValueError('Provento inválido')
            day['cash_old' if e['cash_basis']=='old_share' else 'cash_new']+=cash
        day['ids'].append(e['event_id']);applied.append(e['event_id'])
    # Duplicate independent IDs with same economic entitlement are ambiguous.
    fingerprints=set()
    for e in active_events(events):
        if e['event_id'] not in applied:continue
        fp=tuple(str(e.get(k)) for k in ('instrument_id','type','ex_date','payment_date','quantity_ratio','cash_per_unit'))
        if fp in fingerprints:raise ValueError('Possível evento econômico duplicado')
        fingerprints.add(fp)
    index=Decimal(100);previous=None;output=[]
    for row in q.to_dicts():
        d=str(row['date']);price=Decimal(str(row['close_per_unit']));event=daily.get(d,{})
        ratio=event.get('ratio',Decimal(1));cash=event.get('cash_old',Decimal(0))+event.get('cash_new',Decimal(0))*ratio
        if previous is not None:index*= (price*ratio+cash)/previous
        factor=Decimal(1)
        for ex,values in daily.items():
            if d<ex:factor/=values['ratio']
        output.append(row | {'quantity_adjustment_factor':float(factor),'close_quantity_adjusted':float(price*factor),
            'quantity_ratio_on_date':float(ratio),'cash_per_old_share':float(cash),'total_return_index':float(index),
            'applied_events_on_date':event.get('ids',[]),'product_status':'complete' if not issues else 'experimental_incomplete',
            'limitations':sorted(set(issues)),'convention':convention+'_receivable_reinvested_at_ex_close',
            'normalization_date':hi,'index_base_date':lo})
        previous=price
    # Unknown missing quotes or unsupported actions invalidate full-path indices.
    blocking=any(not x.startswith('event_census_not_proven') for x in issues)
    frame=pl.DataFrame(output,infer_schema_length=None)
    if blocking:
        frame=frame.with_columns(pl.lit(None,dtype=pl.Float64).alias('total_return_index'))
    return frame,{'status':'complete' if not issues else 'experimental_incomplete','applied_events':sorted(set(applied)),'limitations':sorted(set(issues))}
