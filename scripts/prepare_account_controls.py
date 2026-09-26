"""Validate frozen selected accounts and materialize document-specific evidence rules."""
from pathlib import Path
from decimal import Decimal
import json,hashlib
import polars as pl
from marketdata.services.accounting_controls import AccountingControls,EQUATIONS,SELECTORS
from marketdata.utils.files import compute_file_sha256
OUT=Path('data/exports/mestrado_20260916_200025/painel_validado_v3')
BASE=OUT.parent/'painel_corrigido_v2'
def dump(p,x):p.write_text(json.dumps(x,ensure_ascii=False,indent=2,default=str),encoding='utf8')

def main():
    selected=pl.read_parquet(BASE/'empresas_277.parquet')['company_id'].to_list()
    source=pl.read_parquet('data/research/round5/canonical/itr_2021.parquet')
    docs=source.filter(pl.col('document_id').is_in(['109865','107648','106749']))
    docs.write_parquet(OUT/'documentos_piloto_originais.parquet')
    rules=[];evidence=[]
    # Curated exact tuples supported by pages visually checked in this run.
    definitions=[('109865','DRE','3.11','2021-07-01','2021-09-30',True,'421477000','109865_anexo1.pdf','p.5, lucro consolidado'),
                 ('109865','DRE','3.11.01','2021-07-01','2021-09-30',True,'421051000','109865_anexo1.pdf','p.5, controladores'),
                 ('107648','BPA','1.01.01',None,'2021-06-30',True,'102453000','107648_anexo0.pdf','p.5, caixa consolidado 2T21'),
                 ('107648','BPA','1.01.02',None,'2021-06-30',True,'233520000','107648_anexo0.pdf','p.5, aplicações de curto prazo 2T21'),
                 ('106749','BPA','1.01.01',None,'2021-06-30',True,'20482000','106749_anexo2.pdf','p.16, nota 5, caixa consolidado'),
                 ('106749','BPA','1.01.01',None,'2021-06-30',False,'19460000','106749_anexo2.pdf','p.16, nota 5, caixa controladora'),
                 ('106749','BPA','1.01.02',None,'2021-06-30',True,'462708000','106749_anexo2.pdf','p.16, nota 6, aplicações circulantes consolidado')]
    for seq,stmt,code,start,end,con,value,pdf,location in definitions:
        rows=docs.filter((pl.col('document_id')==seq)&(pl.col('statement_type')==stmt)&(pl.col('account_code')==code)&(pl.col('start_date').is_null() if start is None else pl.col('start_date')==start)&(pl.col('end_date')==end)&(pl.col('consolidated')==con)&(pl.col('filing_version')==1))
        assert rows.height==1,(seq,code,start,rows.height)
        r=rows.row(0,named=True);path=OUT/'evidencias'/pdf
        rule={'rule_id':'DOC-'+seq+'-'+r['canonical_id'][:14],'match':{k:r[k] for k in SELECTORS},'review_status':'approved','reason':'Exact monetary figure and column independently corroborated in original filing attachment; source structured value or metadata inconsistent.','source_url':f'https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={seq}','source_path':str(path),'source_sha256':compute_file_sha256(path),'source_location':location,'review_date':'2026-09-17','evidence_available_date':r['filing_date'],'availability_basis':'attachment within same original document and version; retrospective curation, no later restated number','category':'source_metadata_scale_error' if seq!='109865' else 'source_value_inconsistency','expected_normalized_value':str(r['analytic_value']),'corrected_value':value}
        if seq!='109865':rule['corrected_scale']='MIL'
        rules.append(rule);evidence.append({'canonical_id':r['canonical_id'],'original':str(r['analytic_value']),'corroborated':value,'document':seq,'page':location,'pdf_sha256':rule['source_sha256']})
    # The metadata conflict is confirmed in both documents. Other nonzero
    # monetary rows with the same suspect declaration are quarantined, NOT
    # multiplied. Explicit zeros and per-share values remain untouched.
    corrected={x['canonical_id'] for x in evidence}
    pending=docs.filter(pl.col('document_id').is_in(['107648','106749'])&(pl.col('scale')=='UNIDADE')&(pl.col('analytic_value')!=0)&~pl.col('account_code').str.starts_with('3.99')&~pl.col('canonical_id').is_in(list(corrected)))
    for r in pending.to_dicts():
        seq=r['document_id'];pdf='107648_anexo1.pdf' if seq=='107648' else '106749_anexo2.pdf';path=OUT/'evidencias'/pdf
        rules.append({'rule_id':'PENDING-SCALE-'+r['canonical_id'],'match':{k:r[k] for k in SELECTORS},'review_status':'approved','action':'restrict','reason':'Document-wide monetary unit declaration conflicts with structured metadata, confirmed on multiple monetary lines. Exact scope/value for this row not yet corroborated; no factor inferred.','source_url':f'https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={seq}','source_path':str(path),'source_sha256':compute_file_sha256(path),'source_location':'p.1 monetary unit declaration; corroborated cash/application rows listed separately','review_date':'2026-09-17','evidence_available_date':r['filing_date'],'category':'documentary_scope_unresolved','expected_normalized_value':str(r['analytic_value'])})
    cfg={'version':'documentary_controls_v1','rules':rules};dump(OUT/'correcoes_documentadas_v1.json',cfg);dump(OUT/'validacao_documental_piloto.json',evidence)
    svc=AccountingControls(cfg)
    control_codes={c for terms in EQUATIONS.values() for s,c,w in terms}|{'1.01','1.02','1.01.01','1.01.02'}
    affected_ids=set(pending['canonical_id'].to_list())|corrected
    folder=OUT/'controles';folder.mkdir(exist_ok=True);index=[];allchecks=[];allcorrections=[];stock=[];states=[]
    for path in sorted(Path('data/research/round5/canonical').glob('*.parquet')):
        # Validate actual source rows, not a research mapping projection.
        frame=pl.scan_parquet(path).filter(pl.col('company_id').is_in(selected)&(pl.col('account_code').is_in(list(control_codes))|pl.col('canonical_id').is_in(list(affected_ids)))).collect()
        result=svc.transform(frame)
        for name,df in result.items():df.write_parquet(folder/(path.stem+'_'+name+'.parquet'))
        accounts=result['accounts'];allchecks.append(result['controls']);allcorrections.append(result['corrections'])
        changed=accounts.filter((pl.col('quality_status')!=pl.col('raw_quality_status'))|(pl.col('analytic_value')!=pl.col('raw_analytic_value')).fill_null(False)|pl.col('applied_rule_ids').list.len().gt(0))
        index.append(changed);stock.append(accounts.filter(pl.col('statement_type').is_in(['BPA','BPP'])))
        states.append({'file':str(path),'sha256':compute_file_sha256(path),'rows_checked':frame.height,'changed_accounts':changed.height})
        print(path.name,frame.height,changed.height,flush=True)
    def concat(frames):return pl.concat([f for f in frames if f.height],how='diagonal_relaxed') if any(f.height for f in frames) else pl.DataFrame({'status':[]})
    changed=concat(index);changed.write_parquet(OUT/'account_controls.parquet')
    checks=concat(allchecks);checks.write_parquet(OUT/'conciliacoes.parquet');concat(allcorrections).write_parquet(OUT/'correcoes_aplicadas.parquet')
    stock=concat(stock);alerts=svc.scale_alerts(stock);alerts.write_parquet(OUT/'alertas_escala.parquet')
    audit=json.loads((OUT/'auditoria_recebida.json').read_text(encoding='utf8'));reviews=[]
    for entry in audit['Escala'][5:]:
        cid,name,old_date,new_date,_,oldval,newval,ratio,status=entry
        old_date=old_date[:10];new_date=new_date[:10]
        cur=stock.filter((pl.col('company_id')==cid)&(pl.col('reference_date')==new_date)&(pl.col('account_code')=='1')&pl.col('consolidated')&(pl.col('end_date')==new_date))
        if cur.height:
            r=cur.sort('filing_version').row(0,named=True)
            reviews.append({'company_id':cid,'name':name,'prior_date':old_date,'reference_date':new_date,'document_id':r['document_id'],'scale':r['scale'],'original_normalized':str(r['raw_analytic_value']),'audit_value':newval,'local_value_matches_audit':r['raw_analytic_value']==Decimal(str(newval)),'classification':'documentary_scale_conflict_confirmed' if cid in {'BR_CVM_020125','BR_CVM_025399'} else 'inconclusive_documentary_scope; structured_scale_transition_reproduced','decision':'Only exact verified rules; no automatic multiplication','multiline_alerts':alerts.filter(pl.col('company_id')==cid).height})
    pl.DataFrame(reviews).write_parquet(OUT/'revisao_dez_companhias.parquet')
    dump(OUT/'controles_manifesto.json',{'inputs':states,'selected_companies':len(selected),'changed_accounts':changed.height,'controls':checks.group_by('status').len().to_dicts(),'rules_hash':compute_file_sha256(OUT/'correcoes_documentadas_v1.json')})

if __name__=='__main__':main()
