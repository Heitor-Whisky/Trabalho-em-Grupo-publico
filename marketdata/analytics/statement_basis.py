"""Bind the common accounting-basis check to SQL quarterly exports."""
from collections import defaultdict
from decimal import Decimal
from functools import lru_cache
import json
from marketdata.analytics.accounting_basis import AccountingBasis


def register_basis_check(con, source='financial_statements'):
    if source not in {'financial_statements', 'basis_history'}:
        raise ValueError('Invalid internal basis relation')
    # Absence of a detected revision is not proof. Keep reported flow context
    # for the requested account identities, including equal-period bridges.
    rows=con.sql(f'''WITH relevant AS (
        SELECT company_id,statement_type,account_code,consolidated,currency,scale,coalesce(equity_column,'') equity_column
        FROM financial_statements WHERE start_date IS NOT NULL
        AND statement_type NOT IN ('BPA','BPP')
        GROUP BY company_id,statement_type,account_code,consolidated,currency,scale,coalesce(equity_column,'')
    ) SELECT DISTINCT s.company_id,s.statement_type,s.account_code,s.account_name,
        s.consolidated,s.currency,s.scale,cast(s.reference_date AS VARCHAR) reference_date,
        cast(s.start_date AS VARCHAR) start_date,cast(s.end_date AS VARCHAR) end_date,
        cast(s.filing_date AS VARCHAR) filing_date,s.filing_version,s.period_type,
        s.value_normalized,s.source_file,s.source_csv,s.source_row,s.value_conflict,coalesce(s.equity_column,'') equity_column
        FROM {source} s SEMI JOIN relevant USING
        (company_id,statement_type,account_code,consolidated,currency,scale)''').pl().to_dicts()
    catalog=defaultdict(list)
    for r in rows:
        r['document_key']='|'.join(str(r[k]) for k in ['company_id','reference_date','filing_version','filing_date','source_file'])
        r['canonical_id']='|'.join(str(r[k]) for k in ['document_key','start_date','end_date','account_code','equity_column','source_csv','source_row'])
        r['analytic_value']=None if r['value_normalized'] is None else Decimal(str(r['value_normalized']))
        r['quality_status']='value_conflict' if r['value_conflict'] else 'available'
        key=tuple(r[k] for k in ['company_id','statement_type','account_code','consolidated','currency','scale','equity_column'])
        catalog[key].append(r)

    @lru_cache(maxsize=256)
    def context(key,cutoff):
        history=[r for r in catalog[key] if r['filing_date'] and r['filing_date']<=cutoff]
        mapping=dict(statements=[key[1]],code=key[2],names=sorted({r['account_name'] for r in history}),require_same_description=True)
        return history,AccountingBasis(history,mapping,Decimal('0.01'))

    def check(company:str,statement:str,account:str,regime:bool,currency:str,scale:str,
              reference:str,previous_end:str,version:int,previous_version:int,cutoff:str,fiscal_start:str,equity_column:str)->str:
        key=(company,statement,account,regime,currency,scale,equity_column)
        if key not in catalog:return json.dumps(dict(status='missing_account_context',compatibility='insufficient_context',reasons=['accounting_basis_context_insufficient'],required_context='reported source rows for the selected account dimensions'))
        if not cutoff:return json.dumps(dict(status='availability_unknown',compatibility='insufficient_context',reasons=['accounting_basis_availability_unknown'],required_context='known filing/receipt dates for both components'))
        history,basis=context(key,cutoff)
        origins={r['canonical_id'] for r in history if r['start_date']==fiscal_start and
            ((r['reference_date']==reference and r['end_date']==reference and r['filing_version']==version) or
             (r['reference_date']==previous_end and r['end_date']==previous_end and r['filing_version']==previous_version))}
        ends={r['end_date'] for r in history if r['canonical_id'] in origins}
        if not {reference,previous_end}.issubset(ends):
            return json.dumps(dict(status='missing_selected_component_context',compatibility='insufficient_context',
                reasons=['accounting_basis_context_insufficient'],missing_period_ends=sorted({reference,previous_end}-ends),
                required_context='selected version and exact-period components available at cutoff'))
        reasons,evidence=basis.check(origins)
        return json.dumps(evidence|{'reasons':sorted(reasons)},default=str)
    con.create_function('check_accounting_basis',check,null_handling='special')
