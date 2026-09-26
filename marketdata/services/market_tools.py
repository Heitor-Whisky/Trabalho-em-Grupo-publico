"""Shared CLI/UI entry points for generic market-data bundles."""
import argparse
import json
from pathlib import Path
import polars as pl
from marketdata.services.liquidity import LiquidityService
from marketdata.services.structured_events import import_events, collect_html, normalize_table
from marketdata.analytics.event_adjustments import adjust_window
from marketdata.services.quarterly_research import dump, save_table


def calculate_liquidity(bundle, policy, companies=None):
    root=Path(bundle);cfg=json.loads((root/'market_bundle.json').read_text(encoding='utf8'))
    instruments=pl.read_parquet(root/'instruments.parquet');obs=pl.read_parquet(root/'observations.parquet')
    if companies:
        instruments=instruments.filter(pl.col('company_id').is_in(companies));obs=obs.filter(pl.col('company_id').is_in(companies))
    quotes=pl.scan_parquet(root/'raw_quotes.parquet').filter(pl.col('instrument_id').is_in(instruments['instrument_id'].to_list())).collect()
    service=LiquidityService(quotes,instruments,pl.read_parquet(root/'calendar.parquet'),cfg['coverage_start'],cfg['coverage_end'],cfg['allowed_bdi'])
    return service.select(obs,policy,allow_partial=policy.get('allow_partial',False))


def raw_window(bundle,instrument_id,start,end):
    if start>end:raise ValueError('Início posterior ao fim')
    return pl.scan_parquet(Path(bundle)/'raw_quotes.parquet').filter((pl.col('instrument_id')==instrument_id) & pl.col('date').cast(pl.String).is_between(pl.lit(start),pl.lit(end))).collect().sort('date')


def event_product(bundle, records, instrument_id, start, end, convention='gross'):
    root=Path(bundle);inst=pl.read_parquet(root/'instruments.parquet').to_dicts()
    records=import_events(records,inst)
    q=raw_window(root,instrument_id,start,end)
    calendar=pl.read_parquet(root/'calendar.parquet')
    if calendar.filter(pl.col('date').cast(pl.String).is_between(pl.lit(start),pl.lit(end)) & ~pl.col('source_complete')).height:
        raise ValueError('Janela com cobertura da fonte não comprovada')
    return adjust_window(q,records,instrument_id,convention,expected_sessions=calendar['date'].cast(pl.String).to_list())


def main():
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='command',required=True)
    liq=sub.add_parser('liquidity');liq.add_argument('bundle');liq.add_argument('output');liq.add_argument('--company',action='append');liq.add_argument('--presence',type=float,default=0);liq.add_argument('--volume',type=float,default=0);liq.add_argument('--coverage',type=float,default=1);liq.add_argument('--history-days',type=int,default=365);liq.add_argument('--max-no-trade',type=int)
    imp=sub.add_parser('import-events');imp.add_argument('bundle');imp.add_argument('events');imp.add_argument('output')
    adj=sub.add_parser('adjust');adj.add_argument('bundle');adj.add_argument('events');adj.add_argument('instrument');adj.add_argument('start');adj.add_argument('end');adj.add_argument('output');adj.add_argument('--convention',choices=['gross','net'],default='gross')
    col=sub.add_parser('collect');col.add_argument('config');col.add_argument('output')
    ipe=sub.add_parser('ipe-catalog',help='Catálogo documental CVM; não comprova censo de eventos')
    ipe.add_argument('archive');ipe.add_argument('codigo_cvm');ipe.add_argument('output')
    ipe.add_argument('--cnpj');ipe.add_argument('--start');ipe.add_argument('--end')
    ipe.add_argument('--date-field',choices=['Data_Entrega','Data_Referencia'],default='Data_Entrega')
    fetch=sub.add_parser('ipe-fetch',help='Download oficial pontual com cache; ano de entrega')
    fetch.add_argument('year',type=int);fetch.add_argument('output');fetch.add_argument('--refresh',action='store_true');fetch.add_argument('--attempts',type=int,default=3)
    a=parser.parse_args();out=Path(a.output);out.mkdir(parents=True,exist_ok=True)
    if a.command=='ipe-fetch':
        from marketdata.services.cvm_event_catalog import obtain_archive
        path,meta=obtain_archive(a.year,out,refresh=a.refresh,attempts=a.attempts)
        print(json.dumps(dict(path=str(path),sha256=meta['sha256'],cache_reused=meta['cache_reused'],coverage=meta['coverage_status'])))
    elif a.command=='ipe-catalog':
        from marketdata.services.cvm_event_catalog import query_catalog
        result=query_catalog(a.archive,a.codigo_cvm,cnpj=a.cnpj,start=a.start,end=a.end,date_field=a.date_field)
        dump(out/'catalog.json',result)
        print(json.dumps(dict(documents=len(result['documents']),unresolved=len(result['unresolved']),coverage=result['coverage_status'])))
    elif a.command=='liquidity':
        policy=dict(minimum_presence=a.presence,minimum_daily_volume=a.volume,minimum_coverage=a.coverage,minimum_history_days=a.history_days,maximum_no_trade_run=a.max_no_trade)
        c,s=calculate_liquidity(a.bundle,policy,a.company);save_table(out/'candidates.parquet',c);save_table(out/'selected.parquet',s);dump(out/'parameters.json',policy)
        print(json.dumps(dict(candidates=c.height,selected=s.filter(pl.col('status')=='selected').height)))
    elif a.command=='import-events':
        inst=pl.read_parquet(Path(a.bundle)/'instruments.parquet').to_dicts();events=json.loads(Path(a.events).read_text(encoding='utf8'))
        records=import_events(events,inst);dump(out/'events.json',records);save_table(out/'events.parquet',pl.DataFrame(records,infer_schema_length=None));print(len(records))
    elif a.command=='adjust':
        events=json.loads(Path(a.events).read_text(encoding='utf8'));frame,status=event_product(a.bundle,events,a.instrument,a.start,a.end,a.convention)
        save_table(out/'series.parquet',frame);dump(out/'status.json',status);print(json.dumps(status))
    else:
        cfg=json.loads(Path(a.config).read_text(encoding='utf8'));result=collect_html(cfg['url'],out/'source.html');dump(out/'collection.json',result)
        # Explicit source adapter defines table/columns/binding; no ticker guesses.
        if cfg.get('columns'):
            if cfg.get('source_sha256')!=result['sha256'] or not cfg.get('row_scope'):
                raise ValueError('Normalização exige hash do documento e intervalo de linhas revisado; tabelas brutas foram preservadas')
            table=cfg.get('table',0);lo,hi=cfg['row_scope'];scoped=result|{'tables':[result['tables'][table][lo:hi]]}
            accepted,rejected=normalize_table(scoped,0,cfg['columns'],cfg['binding'])
            for r in accepted:r['source_row']+=lo
            dump(out/'candidates.json',accepted);dump(out/'rejected.json',rejected)


if __name__=='__main__':main()
