"""Apply externally reviewed exact document rules, preserving the prior layer."""
from pathlib import Path
from decimal import Decimal
import json,re
import polars as pl
from marketdata.services.accounting_controls import AccountingControls,SELECTORS
from marketdata.utils.files import compute_file_sha256 as sha
OUT=Path('data/exports/mestrado_20260916_200025/painel_validado_v4');BASE=OUT.parent/'painel_validado_v3'
def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2,default=str),encoding='utf8')
def main():
    review=json.loads((OUT/'curadoria_documental_v1.json').read_text(encoding='utf8'))
    prior=json.loads((BASE/'correcoes_documentadas_v1.json').read_text(encoding='utf8'))
    raw=pl.read_parquet(OUT/'documentos_originais.parquet');newrules=[];register=[]
    for doc in review['documents']:
        rows=raw.filter((pl.col('document_id')==doc['document_id'])&(pl.col('company_id')==doc['company_id'])&(pl.col('filing_version')==doc['filing_version']))
        assert rows.height,doc
        evidence=OUT/'evidencias'/doc['pdf'];assert evidence.exists()
        corrected={}
        for correction in doc.get('corrections',[]):
            keys=['statement_type','account_code','consolidated','start_date','end_date']
            match=[r for r in rows.to_dicts() if all(r[k]==correction[k] for k in keys)]
            assert len(match)==1,(doc['document_id'],correction,len(match))
            row=match[0];assert row['value_original_canonical']==Decimal(correction['expected_original'])
            corrected[row['canonical_id']]=correction
        for row in rows.to_dicts():
            correction=corrected.get(row['canonical_id']);scope=doc.get('restriction_statements')
            monetary=row['statement_type'] in ['BPA','BPP','DRE','DRA','DFC_MD','DFC_MI','DMPL','DVA'] and not row['account_code'].startswith('3.99') and not re.search(r'quantidade|número de ações|percentual|por ação|por acao|%',row['account_name'] or '',re.I)
            exact_scope=doc.get('restrict_matches')
            confirmed=doc['status']=='monetary_unit_conflict_confirmed' and monetary and (not scope or row['statement_type'] in scope) and (not exact_scope or any(all(row.get(k)==v for k,v in match.items()) for match in exact_scope))
            restricted=confirmed and row['scale']=='UNIDADE' and row['analytic_value'] not in (None,0) and not correction
            decision='corrected_exact_documentary_value' if correction else 'restricted_confirmed_unit_scope_value_unverified' if restricted else 'pending_documentary_scope' if doc['status'].startswith('inconclusive') or (exact_scope and not confirmed) else 'preserved_not_numerically_corrected'
            register.append({k:row.get(k) for k in ['canonical_id','company_id','document_id','filing_version','statement_type','account_code','account_name','consolidated','start_date','end_date','currency','scale','analytic_value']}|{'document_status':doc['status'],'decision':decision,'evidence_pdf':str(evidence),'evidence_sha256':sha(evidence),'note':doc['review_note'],'page':str(correction['page']) if correction else str(doc.get('unit_page',''))})
            if not correction and not restricted:continue
            rule={'rule_id':'SCALE-V4-'+row['canonical_id'],'match':{k:row[k] for k in SELECTORS},'review_status':'approved','reason':correction['label'] if correction else doc['review_note']+' Monetary unit conflict confirmed; exact corrected amount not independently corroborated.','source_url':f"https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={doc['document_id']}",'source_path':str(evidence),'source_sha256':sha(evidence),'source_location':f"PDF p.{correction['page'] if correction else doc.get('unit_page','?')}; unit p.{doc.get('unit_page','?')}",'review_date':review['review_date'],'evidence_available_date':row['filing_date'],'availability_basis':'same original protocol/version attachment; retrospective curation only','category':'source_metadata_scale_error' if correction else 'documentary_scope_unresolved','expected_normalized_value':str(row['analytic_value'])}
            if correction:
                factor=Decimal(correction['corrected_value'])/row['analytic_value']
                rule.update(action='correct',factor=str(factor),documentary_value=correction['corrected_value'],corrected_scale=doc['unit'])
            else:rule['action']='restrict'
            newrules.append(rule)
    config={'version':'documentary_controls_v2','parent_sha256':sha(BASE/'correcoes_documentadas_v1.json'),'rules':prior['rules']+newrules}
    dump(OUT/'correcoes_documentadas_v2.json',config)
    result=AccountingControls(config).transform(raw)
    for name,frame in result.items():frame.write_parquet(OUT/(name+'.parquet'))
    previous=pl.read_parquet(BASE/'account_controls.parquet')
    treated=result['accounts'];changed=treated.filter((pl.col('quality_status')!=pl.col('raw_quality_status'))|(pl.col('analytic_value')!=pl.col('raw_analytic_value')).fill_null(False)|(pl.col('applied_rule_ids').list.len()>0))
    merged=pl.concat([previous.filter(~pl.col('canonical_id').is_in(treated['canonical_id'].implode())),changed],how='diagonal_relaxed')
    assert not merged['canonical_id'].is_duplicated().any();merged.write_parquet(OUT/'account_controls.parquet')
    pl.DataFrame(register,infer_schema_length=None).write_parquet(OUT/'revisao_documento_conta.parquet')
    dump(OUT/'aplicacao_manifesto.json',{'new_rules':len(newrules),'exact_corrections':sum(r['action']=='correct' for r in newrules),'raw_sha256':sha(OUT/'documentos_originais.parquet'),'prior_layer_sha256':sha(BASE/'account_controls.parquet'),'rules_sha256':sha(OUT/'correcoes_documentadas_v2.json'),'new_layer_sha256':sha(OUT/'account_controls.parquet')})
if __name__=='__main__':main()
