"""Read-only structural and record-level diagnostics, without granting coverage."""
from collections import Counter
import hashlib
from pathlib import Path
from zipfile import ZipFile
import polars as pl


def records(path):
    with ZipFile(path) as archive:
        members=[m for m in archive.namelist() if m.upper().endswith('.TXT')]
        if len(members)!=1:raise ValueError('Expected one COTAHIST TXT')
        with archive.open(members[0]) as stream:
            yield from stream


def audit(path, duplicates=True):
    path=Path(path);types=Counter();lengths=Counter();endings=Counter();dates=Counter();seen=set();examples=[]
    count=empty=duplicate_count=0;declared=None;headers=[];trailers=[];lf=cr=byte_count=0;digest=hashlib.sha256();detail_digest=hashlib.sha256()
    for raw in records(path):
        count+=1;byte_count+=len(raw);lf+=raw.count(b'\n');cr+=raw.count(b'\r');digest.update(raw)
        ending='CRLF' if raw.endswith(b'\r\n') else 'LF' if raw.endswith(b'\n') else 'none';endings[ending]+=1
        line=raw[:-2] if ending=='CRLF' else raw[:-1] if ending=='LF' else raw
        if not line:empty+=1;continue
        lengths[len(line)]+=1;kind=line[:2].decode('ascii',errors='replace');types[kind]+=1
        if kind=='00':headers.append(dict(line=count,content=line.decode('latin1')))
        elif kind=='99':
            trailers.append(dict(line=count,content=line.decode('latin1')))
            try:declared=int(line[31:42])
            except ValueError:declared=None
        elif kind=='01':
            detail_digest.update(line);dates[line[2:10].decode('ascii')]+=1
            if duplicates:
                h=hashlib.sha256(line).digest()
                if h in seen:
                    duplicate_count+=1
                    if len(examples)<20:examples.append(dict(line=count,record=line.decode('latin1'),sha256=h.hex()))
                seen.add(h)
    return dict(path=str(path),zip_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),zip_bytes=path.stat().st_size,
        zip_crc='verified_by_full_stream_read',uncompressed_sha256=digest.hexdigest(),details_ordered_sha256=detail_digest.hexdigest(),
        uncompressed_bytes=byte_count,physical_records=count,lf_separators=lf,cr_bytes=cr,line_endings=dict(endings),
        blank_lines=empty,length_distribution=dict(lengths),record_types=dict(types),unknown_types={k:v for k,v in types.items() if k not in ('00','01','99')},
        header=headers,trailer=trailers,declared_records=declared,delta_vs_all=count-declared if declared is not None else None,
        delta_vs_details=types['01']-declared if declared is not None else None,duplicates_checked=duplicates,
        duplicate_detail_records=duplicate_count if duplicates else None,duplicate_examples=examples,records_by_date=dict(sorted(dates.items())))


def compare_records(annual, monthly):
    """Exact multiset of raw 245-byte detail records; order/newlines irrelevant."""
    other=Counter(raw.rstrip(b'\r\n') for raw in records(monthly) if raw.startswith(b'01'))
    days={r[2:10] for r in other}
    selected=Counter(raw.rstrip(b'\r\n') for raw in records(annual) if raw.startswith(b'01') and raw[2:10] in days)
    missing=other-selected;extra=selected-other
    return dict(annual=str(annual),comparison=str(monthly),dates=sorted(d.decode() for d in days),
        annual_records=sum(selected.values()),comparison_records=sum(other.values()),
        missing_from_annual=sum(missing.values()),extra_in_annual=sum(extra.values()),
        missing_examples=[r.decode('latin1') for r in list(missing)[:10]],extra_examples=[r.decode('latin1') for r in list(extra)[:10]],
        method='exact_multiset_245_byte_detail_records_including_multiplicity',equal=not missing and not extra)


FIELDS=[('date',2,10,False),('bdi',10,12,False),('ticker',12,24,False),('market',24,27,False),('name',27,39,False),('spec',39,49,False),('term',49,52,True),('currency',52,56,False),('open',56,69,True),('high',69,82,True),('low',82,95,True),('average',95,108,True),('close',108,121,True),('bid',121,134,True),('ask',134,147,True),('trades',147,152,True),('quantity',152,170,True),('volume',170,188,True),('strike',188,201,True),('option_indicator',201,202,True),('expiry',202,210,False),('quote_factor',210,217,True),('strike_points',217,230,True),('isin',230,242,False),('distribution',242,245,True)]


def compare_fields(annual,monthly):
    def decoded(line):
        return {name:((int(line[a:b].strip()) if line[a:b].strip() else None) if numeric else line[a:b].decode('latin1').strip()) for name,a,b,numeric in FIELDS}
    def key(row):return tuple(row[k] for k in ['date','bdi','ticker','market','term','expiry','isin'])
    other={};ambiguous=set();days=set()
    for raw in records(monthly):
        if raw[:2]!=b'01':continue
        r=decoded(raw);k=key(r);days.add(raw[2:10])
        if k in other:ambiguous.add(k)
        other[k]=r
    seen=set();diffs=Counter();cashdiffs=Counter();examples=[];missing=[];duplicates=0
    for raw in records(annual):
        if raw[:2]!=b'01' or raw[2:10] not in days:continue
        r=decoded(raw);k=key(r)
        if k in seen:duplicates+=1
        seen.add(k)
        if k not in other:
            if len(missing)<10:missing.append(r)
            continue
        if k in ambiguous:continue
        changed=[f for f in r if r[f]!=other[k][f]]
        for field in changed:
            diffs[field]+=1
            if r['market']=='010':cashdiffs[field]+=1
        if changed and len(examples)<20:examples.append(dict(key=list(k),changed=changed,annual={f:r[f] for f in changed},monthly={f:other[k][f] for f in changed}))
    return dict(comparison=str(monthly),key_fields=['date','bdi','ticker','market','term','expiry','isin'],annual_keys=len(seen),monthly_keys=len(other),annual_only_keys=len(seen-set(other)),monthly_only_keys=len(set(other)-seen),ambiguous_monthly_keys=len(ambiguous),duplicate_annual_keys=duplicates,field_differences=dict(diffs),cash_market_field_differences=dict(cashdiffs),examples=examples,annual_only_examples=missing,dates=sorted(d.decode() for d in days))


def corroborate_sessions(calendar,annual,control):
    """Promote only dates exactly corroborated by a structurally valid control.

    Never waive a trailer mismatch globally, by year, or by an allowlisted hash.
    Source hashes bind the evidence to the calendar and the compared file.
    """
    report=audit(control)
    valid=(report['delta_vs_all']==0 and report['record_types'].get('00')==1 and report['record_types'].get('99')==1
        and not report['unknown_types'] and report['blank_lines']==0 and report['length_distribution']=={245:report['physical_records']}
        and report['duplicate_detail_records']==0 and report['header'][0]['line']==1
        and report['trailer'][0]['line']==report['physical_records'])
    if not valid:raise ValueError('Control archive is not structurally validated')
    annual_hash=hashlib.sha256(Path(annual).read_bytes()).hexdigest()
    comparison=compare_fields(annual,control)
    if any(comparison[k] for k in ['annual_only_keys','monthly_only_keys','ambiguous_monthly_keys','duplicate_annual_keys','field_differences']):
        raise ValueError('Control contents disagree; no coverage promoted')
    dates=[d[:4]+'-'+d[4:6]+'-'+d[6:] for d in comparison['dates']]
    matching=(pl.col('source_sha256')==annual_hash) & pl.col('date').cast(pl.String).is_in(dates)
    if 'corroborating_source_sha256' not in calendar.columns:calendar=calendar.with_columns(pl.lit(None,dtype=pl.String).alias('corroborating_source_sha256'))
    updated=calendar.with_columns(pl.when(matching).then(True).otherwise(pl.col('source_complete')).alias('source_complete'),
        pl.when(matching).then(pl.lit('independent_period_file_normalized_records_match')).otherwise(pl.col('source_status')).alias('source_status'),
        pl.when(matching).then(pl.lit(report['zip_sha256'])).otherwise(pl.col('corroborating_source_sha256')).alias('corroborating_source_sha256'))
    return updated,dict(control=report,comparison=comparison,promoted_dates=dates,annual_sha256=annual_hash,scope='dates_in_comparison_only')
