"""Reproduce bounded evidence inventory from frozen downloads; never infer ex dates."""
from pathlib import Path
import csv
from decimal import Decimal
from datetime import datetime
import hashlib
import io
import json
import re
import sys
from zipfile import ZipFile
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from marketdata.services.cvm_event_catalog import query_catalog, BASE
from marketdata.services.structured_events import Tables
from marketdata.services.quarterly_research import dump

ROOT=Path('data/research/round8')


def main():
    scope=json.loads((ROOT/'scope_v1.json').read_text(encoding='utf8'))
    sources=json.loads((ROOT/'sources/access_log.json').read_text(encoding='utf8'))
    events=[];coverage=[];documents=[];tables={}
    config={'WEGE3':('weg_dividends.html',0,'5410',2021),
            'PETR3':('petrobras_distributions.html',0,'9512',2023),
            'PETR4':('petrobras_distributions.html',0,'9512',2023),
            'VALE3':('vale_dividends_corrected.html',12,'4170',2017),
            'VALE5':('vale_dividends_corrected.html',12,'4170',2017)}
    for window in scope['windows']:
        ticker=window['ticker'];name,table,code,year=config[ticker]
        source=next(x for x in reversed(sources) if x['name']==name and x['status']=='downloaded')
        parsed=Tables();parsed.feed((ROOT/'sources'/name).read_text(encoding='utf8'))
        tables[name]=parsed.tables
        result=query_catalog(ROOT/'sources'/f'ipe_cia_aberta_{year}.zip',code,
            start=f'{year}-01-01',end=f'{year}-12-31',source_url=BASE+f'ipe_cia_aberta_{year}.zip')
        dump(ROOT/f'catalog_{code}_{year}.json',result)
        documents.extend([d|{'requested_instrument_id':window['instrument_id'],'requested_ticker':ticker}
                          for d in result['documents']])
        candidates=[];section=None
        for index,row in enumerate(parsed.tables[table],1):
            if any('ON – PETR3' in x for x in row):section='PETR3'
            if any('PN – PETR4' in x for x in row):section='PETR4'
            item=None
            if ticker=='WEGE3' and len(row)==5 and row[0] in ('Dividendos','JSCP'):
                item=dict(type='dividend' if row[0]=='Dividendos' else 'jcp',announcement_date=row[1],payment_date=row[2],cash_per_unit=row[3],net_per_unit=row[4])
            elif ticker.startswith('PETR') and section==ticker:
                dates=[i for i,c in enumerate(row) if re.fullmatch(r'\d{2}/\d{2}/\d{4}',c)]
                if len(dates)==3:
                    p,a,r=dates
                    item=dict(type='jcp' if 'JCP' in row else 'dividend',payment_date=row[p],announcement_date=row[a],record_date=row[r],cash_per_unit=row[r+1],net_paid_per_unit=row[r+2])
            elif ticker.startswith('VALE') and len(row)==8 and re.fullmatch(r'\d{2}/\d{2}/\d{4}',row[1]):
                item=dict(type='jcp' if row[6]=='JCP' else 'dividend',announcement_date=row[1],payment_date=row[3],cash_per_unit=row[4])
            if not item:continue
            try:
                for field in ['announcement_date','record_date','payment_date']:
                    if field in item:item[field]=datetime.strptime(item[field],'%d/%m/%Y').date().isoformat()
            except ValueError:continue
            # Boundary candidates are retained, without pretending these are ex-date filters.
            if not any(window['window_start']<=v<=window['window_end'] for k,v in item.items() if k.endswith('_date')):continue
            for field in ['cash_per_unit','net_per_unit','net_paid_per_unit']:
                if field in item:item[field]=item[field].replace('R$','').strip().replace('.','').replace(',','.')
            item.update({k:window[k] for k in ['instrument_id','company_id','isin','ticker']})
            item.update(ex_date=None,cash_convention='gross',cash_basis=None,currency='BRL',version=1,
                source_url=source['url'],source_sha256=source['sha256'],queried_at=source['queried_at'],
                source_row=index,source_table=table,source_file=name,raw_row=row,
                collection_mode='automatic_html_table',status='needs_documentary_review',
                association_status='external_binding_pending_source_scope_review',coverage_status='partial',
                window_start=window['window_start'],window_end=window['window_end'],
                filter_basis='announcement_or_record_or_payment_not_ex_date')
            if item.get('announcement_date','')>window['valid_to']:
                item['association_status']='document_scope_after_instrument_end_not_associated'
            item['event_id']=hashlib.sha256(json.dumps([item['instrument_id'],source['sha256'],table,index]).encode()).hexdigest()
            candidates.append(item)
        events.extend(candidates)
        coverage.append(dict(ticker=ticker,instrument_id=window['instrument_id'],start=window['window_start'],end=window['window_end'],
            status='parcial',association='occurrence_known_document_scope_pending',parameters='ex_dates_and_share_basis_not_fully_verified',
            b3_status='acesso indisponível',cvm_status='parcial',ri_status='parcial',
            documents=len(result['documents']),cash_candidates=len(candidates),
            sufficient_coverage=False,adjustment_allowed=False,
            restriction='conversion_fractions_and_withdrawal_not_supported' if ticker.startswith('VALE') else 'annual_census_and_corrections_not_established',
            pagination='full_annual_bulk_CVM_and_all_downloaded_HTML_rows; dynamic_or_omitted_content_not_certified',
            boundary='delivery_year_is_not_ex_year; adjacent_delivery_years_not_censused'))
    dump(ROOT/'ri_tables.json',tables)
    dump(ROOT/'event_candidates.json',events)
    dump(ROOT/'instrument_document_candidates.json',documents)
    dump(ROOT/'event_window_coverage.json',coverage)
    dump(ROOT/'adjustment_decisions.json',[dict(ticker=r['ticker'],start=r['start'],end=r['end'],
        generated=False,reason=r['restriction'],quantity_series='not_expanded',total_return='not_released') for r in coverage])
    with (ROOT/'event_window_coverage.csv').open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=coverage[0]);w.writeheader();w.writerows(coverage)
    with ZipFile(ROOT/'sources/b3_corporate_action_sample.zip') as z:
        sample=[];matches=[]
        for name in z.namelist():
            if not name.endswith('.csv'):continue
            raw=z.read(name)
            try:text=raw.decode('utf-8-sig')
            except UnicodeDecodeError:text=raw.decode('latin1')
            lines=text.splitlines()
            sample.append(dict(member=name,bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),rows=max(0,len(lines)-1),header=lines[0] if lines else None,first_row=lines[1] if len(lines)>1 else None))
            if 'V2' in name:
                for line,row in enumerate(csv.DictReader(io.StringIO(text),delimiter=';'),2):
                    if row.get('TckrSymb') in config:
                        matches.append(dict(member=name,line=line,raw=row))
        dump(ROOT/'b3_sample_inventory.json',sample)
        dump(ROOT/'b3_sample_matches.json',matches)
    checks=[];seen=set()
    for entry in matches:
        r=entry['raw']
        if '/CorporateAction/' not in entry['member']:continue
        key=tuple(r.get(k) for k in ['CorpActnId','ISINPdct','SpclExDt','PmtDt','EvtVal'])
        if key in seen:continue
        seen.add(key)
        for candidate in events:
            if candidate['isin']!=r.get('ISINPdct') or candidate['payment_date']!=r.get('PmtDt'):continue
            cash_type='jcp' if r.get('CorpActnTpDesc')=='JUROS SOBRE CAPITAL PRÓPRIO' else 'dividend' if r.get('CorpActnTpDesc')=='DIVIDENDO' else None
            if candidate['type']!=cash_type:continue
            equal=Decimal(candidate['cash_per_unit'])==Decimal(r['EvtVal'])
            checks.append(dict(ticker=candidate['ticker'],isin=candidate['isin'],type=cash_type,
                b3_event_id=r['CorpActnId'],ex_date=r.get('SpclExDt'),payment_date=r.get('PmtDt'),
                ri_amount=candidate['cash_per_unit'],b3_amount=r['EvtVal'],amount_equal=equal,
                b3_member=entry['member'],b3_row=entry['line'],ri_event_id=candidate['event_id'],
                conclusion='parameters_corroborated_not_annual_coverage' if equal else 'divergent'))
    dump(ROOT/'b3_ri_parameter_checks.json',checks)
    for candidate in events:
        corroboration=[c for c in checks if c['ri_event_id']==candidate['event_id'] and c['amount_equal']]
        if corroboration:
            ex_dates={c['ex_date'] for c in corroboration}
            if len(ex_dates)==1:
                candidate['ex_date']=next(iter(ex_dates))
                candidate['parameter_corroboration']=corroboration
                candidate['parameter_status']='cash_ex_and_payment_corroborated_B3_RI; share_basis_review_pending'
    dump(ROOT/'event_candidates.json',events)
    for row in coverage:
        row['b3_proxy_status']='acesso indisponível'
        row['b3_sample_status']='parcial' if any(x['ticker']==row['ticker'] for x in checks) else 'não consultado para janela (amostra de 2023)'
        row['b3_status']=row['b3_sample_status']
    dump(ROOT/'event_window_coverage.json',coverage)
    with (ROOT/'event_window_coverage.csv').open('w',encoding='utf8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=coverage[0]);w.writeheader();w.writerows(coverage)
    print('B3/RI parameter checks',len(checks),'equal',sum(x['amount_equal'] for x in checks))
    print(json.dumps(dict(windows=len(coverage),cash_candidates=len(events),document_window_associations=len(documents),sufficient_windows=0)))


if __name__=='__main__':main()
