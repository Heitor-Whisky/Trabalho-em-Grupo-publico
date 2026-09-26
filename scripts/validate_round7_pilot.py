"""Independent holdings reconstruction over externally configured pilot windows."""
import argparse
from datetime import date,timedelta
from decimal import Decimal
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import polars as pl
from marketdata.services.market_tools import event_product
from marketdata.services.structured_events import import_events
from marketdata.services.quarterly_research import dump,save_table


def main():
    p=argparse.ArgumentParser();p.add_argument('bundle');p.add_argument('config');a=p.parse_args()
    root=Path(a.bundle);cfg=json.loads(Path(a.config).read_text(encoding='utf8'))
    events=import_events(json.loads(Path(cfg['events']).read_text(encoding='utf8')),pl.read_parquet(root/'instruments.parquet').to_dicts())
    save_table(root/'pilot_events.parquet',pl.DataFrame(events,infer_schema_length=None))
    checks=[]
    for w in cfg['windows']:
        result,status=event_product(root,events,w['instrument_id'],w['start'],w['end'])
        save_table(root/(w['label']+'_series.parquet'),result)
        first=result.row(0,named=True);units=Decimal(100)/Decimal(str(first['close_per_unit']))
        local=[e for e in events if e['instrument_id']==w['instrument_id']]
        for n,row in enumerate(result.iter_rows(named=True)):
            d=str(row['date']);price=Decimal(str(row['close_per_unit']));old_units=units;cash=Decimal(0)
            if n:
                for e in local:
                    if e['ex_date']!=d:continue
                    if e['type'] in ('split','reverse_split'):units*=Decimal(e['quantity_ratio'])
                for e in local:
                    if e['ex_date']==d and e['type'] in ('dividend','jcp'):
                        cash+=Decimal(e['cash_per_unit'])*(old_units if e['cash_basis']=='old_share' else units)
                units+=cash/price
            expected=float(units*price);observed=row['total_return_index']
            checks.append(dict(pilot=w['label'],date=d,price_raw=float(price),holdings_after_reinvestment=str(units),
                independent_wealth=expected,engine_index=observed,absolute_error=abs(expected-observed) if observed is not None else None,
                passed=observed is not None and abs(expected-observed)<1e-10,status=status['status']))
        dump(root/(w['label']+'_status.json'),status)
    check=pl.DataFrame(checks);save_table(root/'pilot_independent_checks.parquet',check);check.write_csv(root/'pilot_independent_checks.csv')
    assert check['passed'].all(), 'Independent reconstruction failed'
    # Exchange holiday schedule is independent of the observed market archive.
    holidays=['01-01','03-03','03-04','04-18','04-21','05-01','06-19','11-20','12-24','12-25','12-31']
    days=[date(2025,1,1)+timedelta(days=i) for i in range(365)]
    expected={d.isoformat() for d in days if d.weekday()<5 and d.strftime('%m-%d') not in holidays}
    actual=set(pl.read_parquet(root/'calendar.parquet').filter(pl.col('date').str.starts_with('2025'))['date'])
    dump(root/'calendar_official_check.json',dict(year=2025,source='https://www.b3.com.br/pt_br/noticias/calendario-de-feriados-2025.htm',
        expected_sessions=len(expected),observed_sessions=len(actual),missing=sorted(expected-actual),unexpected=sorted(actual-expected),
        status='matched' if expected==actual else 'divergence',other_years='exchange-wide complete annual COTAHIST observed sessions; not independent holiday-by-holiday validation'))
    assert actual==expected
    print(json.dumps(dict(independent_checks=check.height,passed=int(check['passed'].sum()),calendar_sessions=len(actual))))


if __name__=='__main__':main()
