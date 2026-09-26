"""Non-mutating field diagnostics for provider prices; no economic repairs."""
import math
import polars as pl

VERSION = 'yahoo-field-quality-v1'
FIELDS = ('open','high','low','close','adjusted_close','volume')
SCHEMA = {'provider_symbol':pl.String,'instrument_id':pl.String,'date':pl.Date,
          'timestamp_utc':pl.Int64,'field':pl.String,'classification':pl.String,
          'reason':pl.String,'original_value':pl.String,'diagnostic_version':pl.String}


def price_diagnostics(prices):
    """Return only findings; absence from findings is not economic certification.

    Volume zero is valid. Price zero/negative and non-finite numeric values are
    objective failures. Open/close outside finite positive low/high are suspects,
    not corrected values. No jump threshold or event factor is inferred.
    """
    findings=[];counts={}
    for r in prices.iter_rows(named=True):
        symbol=r.get('provider_symbol');c=counts.setdefault(symbol,dict(provider_symbol=symbol,rows=0,
            rows_objectively_invalid=0,rows_with_absence=0,rows_suspect=0,
            adjusted_close_valid=0,adjusted_close_missing=0,adjusted_close_invalid=0))
        c['rows']+=1;states=set()
        def emit(field,classification,reason):
            states.add(classification)
            findings.append({k:r.get(k) for k in ['provider_symbol','instrument_id','date','timestamp_utc']}|
                dict(field=field,classification=classification,reason=reason,original_value=str(r[field]) if r.get(field) is not None else None,diagnostic_version=VERSION))
        valid={}
        for field in FIELDS:
            v=r.get(field)
            if v is None:
                emit(field,'absence','not_returned_or_null');valid[field]=False
            elif not isinstance(v,(int,float)) or not math.isfinite(v):
                emit(field,'objective_invalid','non_finite_or_non_numeric');valid[field]=False
            elif v<0 or (v==0 and field!='volume'):
                emit(field,'objective_invalid','negative_volume' if field=='volume' else 'nonpositive_price');valid[field]=False
            else:valid[field]=True
        if valid['low'] and valid['high']:
            if r['low']>r['high']:
                emit('low','objective_invalid','low_greater_than_high');emit('high','objective_invalid','low_greater_than_high')
            else:
                for field in ['open','close']:
                    if valid[field] and not r['low']<=r[field]<=r['high']:
                        emit(field,'suspect','outside_reported_low_high_requires_evidence')
        c['rows_objectively_invalid']+=int('objective_invalid' in states)
        c['rows_with_absence']+=int('absence' in states)
        c['rows_suspect']+=int('suspect' in states)
        key='adjusted_close_valid' if valid['adjusted_close'] else 'adjusted_close_missing' if r.get('adjusted_close') is None else 'adjusted_close_invalid'
        c[key]+=1
    diagnostics=pl.DataFrame(findings,schema=SCHEMA) if findings else pl.DataFrame(schema=SCHEMA)
    summary=pl.DataFrame(list(counts.values())) if counts else pl.DataFrame(schema={'provider_symbol':pl.String})
    return diagnostics,summary


def attach_yahoo_diagnostics(tables):
    result=dict(tables)
    diagnostics,summary=price_diagnostics(result['prices'])
    result.update(price_diagnostics=diagnostics,price_quality_summary=summary)
    if summary.height and 'coverage' in result:
        fields=[c for c in summary.columns if c not in ('provider_symbol','rows')]
        coverage=result['coverage'].drop([c for c in fields if c in result['coverage'].columns])
        result['coverage']=coverage.join(summary.select('provider_symbol',*fields),on='provider_symbol',how='left',validate='m:1')
    return result
