"""Document-backed events and explicit, non-exhaustive source collection.

Identity binding is external and exact (occurrence + company + ISIN).
Collection and documentary import remain separately labelled.
"""
from datetime import date, datetime, timezone
from decimal import Decimal, InvalidOperation
from html.parser import HTMLParser
from pathlib import Path
import hashlib
import json
import time
import httpx
import polars as pl
from marketdata.utils.files import atomic_write_bytes


class Tables(HTMLParser):
    def __init__(self):
        super().__init__(); self.tables=[];self.table=None;self.row=None;self.cell=None
    def handle_starttag(self,tag,attrs):
        if tag=='table': self.table=[]
        elif tag=='tr' and self.table is not None:self.row=[]
        elif tag in ('td','th') and self.row is not None:self.cell=[]
    def handle_data(self,data):
        if self.cell is not None:self.cell.append(data)
    def handle_endtag(self,tag):
        if tag in ('td','th') and self.cell is not None:
            self.row.append(' '.join(' '.join(self.cell).split()));self.cell=None
        elif tag=='tr' and self.row is not None:
            self.table.append(self.row);self.row=None
        elif tag=='table' and self.table is not None:
            self.tables.append(self.table);self.table=None


def collect_html(url, destination, timeout=30, attempts=3):
    """Bounded HTTP acquisition, atomic after validation; no implicit coverage claim."""
    destination=Path(destination); error=None
    for attempt in range(attempts):
        try:
            with httpx.Client(timeout=timeout,follow_redirects=True) as client:
                response=client.get(url);response.raise_for_status()
            content=response.content
            if not content or b'<html' not in content.lower():raise ValueError('Resposta sem HTML')
            parser=Tables()
            try:text=content.decode('utf-8-sig')
            except UnicodeDecodeError:text=response.text
            parser.feed(text)
            if not parser.tables:raise ValueError('Resposta sem tabelas; não prova ausência de eventos')
            destination.parent.mkdir(parents=True,exist_ok=True);atomic_write_bytes(destination,content)
            return {'url':url,'queried_at':datetime.now(timezone.utc).isoformat(),'sha256':hashlib.sha256(content).hexdigest(),
                'path':str(destination),'collection_mode':'automatic_html_table','coverage_status':'unknown',
                'tables':parser.tables,'http_status':response.status_code}
        except (httpx.HTTPError,ValueError) as exc:
            error=exc
            if attempt+1<attempts:time.sleep(min(2**attempt,4))
    raise RuntimeError(f'Coleta falhou após {attempts} tentativas: {error}')


def normalize_table(collection, table_index, columns, binding, date_format='%d/%m/%Y', decimal_comma=True):
    """Column map is supplied by the source adapter configuration.

    No date is fabricated and no ticker-only binding is accepted. Header/other
    rows are returned as rejected evidence rather than silently discarded.
    """
    for key in ('instrument_id','company_id','isin'):
        if not binding.get(key):raise ValueError('Vínculo externo deve conter ocorrência, companhia e ISIN')
    accepted,rejected=[],[]
    for index,row in enumerate(collection['tables'][table_index]):
        try:
            item={field:row[int(column)] for field,column in columns.items()}
            for field in ('announcement_date','record_date','ex_date','payment_date'):
                if item.get(field):item[field]=datetime.strptime(item[field],date_format).date().isoformat()
            if item.get('cash_per_unit'):
                amount=item['cash_per_unit'].replace('R$','').strip()
                if decimal_comma:amount=amount.replace('.','').replace(',','.')
                value=Decimal(amount)
                if not value.is_finite():raise ValueError('Valor monetário não finito')
                item['cash_per_unit']=str(value)
            item.update(binding,source_url=collection['url'],source_sha256=collection['sha256'],queried_at=collection['queried_at'],
                collection_mode='automatic_html_table',source_row=index+1,association_status='external_binding_pending_source_scope_review',
                coverage_status='unknown',version=1,status='needs_documentary_review')
            item['event_id']=hashlib.sha256(json.dumps([binding, row],sort_keys=True).encode()).hexdigest()
            accepted.append(item)
        except (IndexError,ValueError,InvalidOperation) as exc:rejected.append({'source_row':index+1,'raw_row':row,'reason':str(exc)})
    return accepted,rejected


def import_events(records, instruments, existing=()):
    lookup={r['instrument_id']:r for r in instruments}
    if len(lookup)!=len(instruments):raise ValueError('Ocorrência instrumental ambígua')
    events={}
    for original in [*existing,*records]:
        r=dict(original)
        for key in ('event_id','instrument_id','company_id','isin','type','status','source_url','source_sha256','collection_mode','version'):
            if not r.get(key):raise ValueError(f'Evento sem campo obrigatório: {key}')
        inst=lookup.get(r['instrument_id'])
        if not inst or any(inst[k]!=r[k] for k in ('company_id','isin')):
            raise ValueError('Identidade/ISIN incompatível com ocorrência instrumental')
        for field in ('announcement_date','record_date','ex_date','payment_date'):
            if r.get(field):date.fromisoformat(r[field])
        if r.get('ex_date') and not (inst['valid_from']<=r['ex_date']<=inst['valid_to']):
            raise ValueError('Data ex fora do intervalo associado')
        if not isinstance(r['version'],int) or r['version']<1:raise ValueError('Versão inválida')
        key=(r['event_id'],r['version'])
        if key in events and events[key]!=r:raise ValueError('Mesmo evento/versão com conteúdo divergente')
        events[key]=r
    for r in events.values():
        if r['version']>1:
            prev=(r['event_id'],r['version']-1)
            if prev not in events or r.get('supersedes_version')!=prev[1]:raise ValueError('Retificação sem vínculo com versão anterior')
    return sorted(events.values(),key=lambda r:(r['event_id'],r['version']))


def active_events(events):
    chosen={}
    for r in events:
        if r['event_id'] not in chosen or r['version']>chosen[r['event_id']]['version']:chosen[r['event_id']]=r
    return [r for r in chosen.values() if r['status']!='cancelled']
