"""Versioned, reviewed exact reported accounts from official document annexes.

This is an explicitly curated source, not automatic PDF extraction. It augments
structured accounts without replacing or reconciling competing values silently.
"""
from pathlib import Path
from datetime import date
from decimal import Decimal
import hashlib,json
import polars as pl

from marketdata.utils.portavel import digest_portavel, sem_caminho_local

class DocumentaryAccounts:
    def __init__(self,path=None):
        self.catalog=json.loads(Path(path).read_text(encoding='utf8')) if path else {'schema_version':1,'version':'empty','records':[]}
        c=self.catalog
        if c.get('schema_version')!=1 or not c.get('version'):raise ValueError('Invalid documentary account catalog version')
        # identity without source.local_file (finding 8 of the audit of 08/12/2026): the same catalog in another folder gives the same digest
        self.digest=digest_portavel(c)
        self.source_paths=[];self.rows=[];seen=set();digests={}
        fields=('id','company_id','document_key','filing_version','filing_date','start_date','end_date',
                'statement_type','account_code','account_name','consolidated','currency','scale',
                'value_original','factor_to_brl','available_date','reviewed_at','status','definition','source')
        for r in c['records']:
            if any(k not in r for k in fields) or r['id'] in seen:raise ValueError('Missing or duplicate documentary account identity')
            seen.add(r['id']);key=r['document_key'].split('|')
            if len(key)!=5 or key[0]!=r['company_id'] or int(key[3])!=r['filing_version']:
                raise ValueError('Documentary account document identity disagrees')
            for k in ('end_date','filing_date','available_date','reviewed_at'):date.fromisoformat(r[k])
            if r['start_date']:date.fromisoformat(r['start_date'])
            if r['start_date'] and r['start_date']>r['end_date']:raise ValueError('Invalid reported window')
            if not r['filing_date']<=r['available_date']<=r['reviewed_at']:raise ValueError('Invalid historical availability')
            scales={'UNIDADE':1,'MIL':1000,'MILHAO':1000000}
            if r['currency'] not in ('REAL','BRL') or r['scale'] not in scales:
                raise ValueError('Unsupported documentary currency/scale')
            factor=Decimal(str(r['factor_to_brl']));value=Decimal(str(r['value_original']))
            if factor!=scales[r['scale']] or not value.is_finite():raise ValueError('Invalid value/normalization factor')
            if not isinstance(r['consolidated'],bool) or r['status'] not in ('validated','pending','conflicting'):
                raise ValueError('Explicit scope and review status required')
            source=r['source']
            if any(not source.get(k) for k in ('uri','local_file','sha256','locator','availability_basis')):
                raise ValueError('Documentary source hash, locator and availability evidence required')
            p=Path(source['local_file'])
            if str(p) not in digests:  # one hash per source file (v15: the RAD version archive has many accounts per file)
                with p.open('rb') as f:digests[str(p)]=hashlib.file_digest(f,'sha256').hexdigest()
                self.source_paths.append(p)
            if digests[str(p)]!=source['sha256']:raise ValueError('Documentary source hash mismatch')
            # the canonical id keeps the whole record, local_file included: dictionaries and controls key their decisions by it (v17 configs);
            # a portable id needs a migration of those keys, registered in pendencias/ebitda_divulgado.md
            cid='documentary:'+hashlib.sha256(json.dumps(r,sort_keys=True).encode()).hexdigest()
            self.rows.append(dict(canonical_id=cid,company_id=r['company_id'],cd_cvm=r.get('cd_cvm'),cnpj=r.get('cnpj'),
                document_id=key[4],document_key=r['document_key'],document_type=key[1],reference_date=key[2],
                filing_version=r['filing_version'],filing_date=r['filing_date'],
                available_date=r['available_date'],statement_type=r['statement_type'],account_code=r['account_code'],
                account_name=r['account_name'],consolidated=r['consolidated'],currency=r['currency'],scale=r['scale'],
                analytical_scale=r['scale'],start_date=r['start_date'],end_date=r['end_date'],equity_column=r.get('equity_column',''),
                exercise_order=r.get('exercise_order','ÚLTIMO'),analytic_value=value*factor if r['status']=='validated' else None,
                value_original_canonical=value,factor_to_brl=factor,quality_status='available' if r['status']=='validated' else 'documentary_account_'+r['status'],
                source_file=[str(p)],source_csv=[source['locator']],source_row=[],source_sha256=[source['sha256']],
                source_kind='reviewed_documentary_reported',documentary_account_id=r['id'],
                documentary_catalog_version=c['version'],documentary_catalog_sha256=self.digest,
                documentary_source_json=json.dumps(sem_caminho_local({'source':source})['source'],ensure_ascii=False),documentary_definition=r['definition'],
                documentary_scope_json=json.dumps(r.get('scope_details',{}),ensure_ascii=False),
                source_account_code=r.get('source_account_code',r['account_code']),
                account_code_kind=r.get('conta_code_kind','CVM_correspondence_reviewed'),
                period_type=key[1],flow_basis='reported_documentary_exact_window',analytic_unit='BRL',
                origin_count=1,period_days=(date.fromisoformat(r['end_date'])-date.fromisoformat(r['start_date'])).days+1 if r['start_date'] else None))

    def augment(self,rows):
        if not rows:return rows
        companies={r['company_id'] for r in rows};known={r['canonical_id']:r for r in rows}
        result=list(rows)
        for r in self.rows:
            if r['company_id'] not in companies:continue
            if r['canonical_id'] in known:
                if any(known[r['canonical_id']].get(k)!=r[k] for k in ('document_key','analytic_value','start_date','end_date')):
                    raise ValueError('Conflicting repeated documentary account')
            else:result.append(r.copy())
        return result

    def frame(self):return pl.DataFrame(self.rows,infer_schema_length=None)

    def augment_documents(self, documents, company_id, cutoff=None):
        """Add reviewed historical context, never the observation schedule.

        A formerly missing stored version can supply an operand after its own
        receipt/availability date. Existing observation keys and receipt dates
        remain fixed by the caller. A partial documentary source is identified
        explicitly and never described as extraction of its complete filing.
        """
        result=[d.copy() for d in documents]
        known={d['document_key']:d for d in result}
        groups={}
        for r in self.rows:
            if r['company_id']==company_id and (cutoff is None or r['available_date'] <= cutoff):
                groups.setdefault(r['document_key'],[]).append(r)
        for key,rows in groups.items():
            r=rows[0]
            fields=('company_id','document_type','reference_date','filing_version','filing_date')
            if any(any(x[k]!=r[k] for k in fields) for x in rows):
                raise ValueError('Conflicting documentary document metadata: '+key)
            if key in known:
                if any(known[key].get(k)!=r[k] for k in fields):
                    raise ValueError('Documentary source disagrees with stored document metadata: '+key)
                # A confirmed annex in the same protocol can add a scope that
                # was absent from structured CSVs. Do not infer absence from
                # stale inventory after importing these reported accounts.
                known[key]['regimes']=sorted(set(known[key].get('regimes',[]))|{x['consolidated'] for x in rows})
                known[key]['statements']=sorted(set(known[key].get('statements',[]))|{x['statement_type'] for x in rows})
                continue
            d={k:r[k] for k in fields} | {'document_key':key,'document_id':r['document_id'],
                'has_original':any(x['end_date']==x['reference_date'] and x['exercise_order']=='ÚLTIMO' for x in rows),
                'statements':sorted({x['statement_type'] for x in rows}),
                'regimes':sorted({x['consolidated'] for x in rows}),
                'economic_starts':sorted({x['start_date'] for x in rows if x['start_date']}),
                'economic_ends':sorted({x['end_date'] for x in rows}),
                'document_context_source':'reviewed_partial_documentary_accounts',
                'documentary_catalog_sha256':self.digest}
            result.append(d)
        return result


def main():
    import argparse
    from marketdata.services.reported_fundamentals import ReportedFundamentals
    from marketdata.services.analytical_export import export_bytes
    parser=argparse.ArgumentParser(description='Export reviewed documentary source accounts separately from structured CVM files')
    parser.add_argument('catalog',type=Path)
    parser.add_argument('output',type=Path)
    args=parser.parse_args()
    if args.output.exists():raise ValueError('Choose a new output file; existing sources are protected')
    frame=ReportedFundamentals().project(DocumentaryAccounts(args.catalog).frame())
    args.output.parent.mkdir(parents=True,exist_ok=True)
    if args.output.suffix.lower()=='.parquet':frame.write_parquet(args.output,compression='zstd')
    elif args.output.suffix.lower()=='.csv':args.output.write_bytes(export_bytes(frame,'csv'))
    else:raise ValueError('Choose Parquet or CSV')
    print(json.dumps({'rows':frame.height,'output':str(args.output),'source':'reviewed_documentary_reported','automatic_pdf_extraction':False}))

if __name__=='__main__':main()
