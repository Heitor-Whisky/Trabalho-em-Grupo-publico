"""Bounded documentary review. Research decisions live in this output/configuration.

Does not collect an annual census or calculate universe returns.
"""
from pathlib import Path
import hashlib,json,sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import polars as pl
from marketdata.services.structured_events import import_events,active_events
from marketdata.services.quarterly_research import dump
from marketdata.utils.files import compute_file_sha256

root=Path('data/research/round9'); prior=Path('data/research/round8')
read=lambda p:json.loads(p.read_text(encoding='utf8'))
original=read(prior/'event_candidates.json');plan=read(prior/'document_download_plan.json')
instruments=read(prior/'scope_v1.json')['windows']
# One record per reviewed PDF: page numbers are physical PDF page numbers.
decisions=[
 dict(pdf=1,announcement='2021-02-23',type='dividend',record='2021-02-26',ex='2021-03-01',payment='2021-03-10',gross='0.349357703'),
 dict(pdf=2,announcement='2021-03-23',type='jcp',record='2021-03-26',ex='2021-03-29',payment='2021-08-11',gross='0.033823529',net='0.028750000'),
 dict(pdf=3,announcement='2021-04-27',type='split',record='2021-04-27',ex='2021-04-28',payment=None,ratio='2',old_shares='2098658999',new_shares='4197317998'),
 dict(pdf=4,announcement='2021-06-22',type='jcp',record='2021-06-25',ex='2021-06-28',payment='2021-08-11',gross='0.020529412',net='0.017450000'),
 dict(pdf=5,announcement='2021-07-27',type='dividend',record='2021-07-30',ex='2021-08-02',payment='2021-08-11',gross='0.158175000'),
 dict(pdf=6,announcement='2021-09-21',type='jcp',record='2021-09-24',ex='2021-09-27',payment='2022-03-16',gross='0.020705882',net='0.017600000'),
 dict(pdf=7,announcement='2021-12-14',type='jcp',record='2021-12-17',ex='2021-12-20',payment='2022-03-16',gross='0.032000000',net='0.027200000'),
 dict(pdf=8,announcement='2023-11-21',type='rectification',record='2023-11-21',ex='2023-11-22',payment=None,
      amounts={'dividend:2024-02-20':'0.2432872','jcp:2024-02-20':'0.4293868','dividend:2024-03-20':'0.6726735'})]
dump(root/'event_documentary_decisions_v1.json',decisions)
updates=[];review=[]
for d in decisions:
    n=d['pdf'];source=prior/'sources'/f'cvm_document_{n}.pdf'
    evidence=dict(source_url=plan[n-1]['Link_Download'],source_sha256=compute_file_sha256(source),source_document=str(source),source_page=1,
        collection_mode='documentary_review_import',coverage_status='partial',association_status='validated_external_occurrence_CNPJ_and_class',
        status='confirmed',announcement_date=d['announcement'],record_date=d['record'],ex_date=d['ex'],cash_basis='old_share',
        cash_convention='gross',currency='BRL',parameter_status='document_verified',ocr=False,
        identity_evidence='Frozen occurrence and issuer CNPJ/class; PDF does not itself print the ISIN')
    if n<8:
        matches=[e for e in original if e['ticker']=='WEGE3' and e['announcement_date']==d['announcement'] and e['type']==d['type']]
        if d['type']=='split':
            inst=next(i for i in instruments if i['ticker']=='WEGE3')
            event={k:inst[k] for k in ('company_id','instrument_id','ticker','isin')}
            event.update(event_id=hashlib.sha256((evidence['source_sha256']+inst['instrument_id']).encode()).hexdigest(),type='split',version=1,
                quantity_ratio=d['ratio'],factor_orientation='new_shares_per_old_share',old_shares=d['old_shares'],new_shares=d['new_shares'])
            event.update(evidence);updates.append(event)
        else:
            assert len(matches)==1,(d,matches)
            e=matches[0];event=e|evidence|dict(version=2,supersedes_version=1,cash_per_unit=d['gross'],net_per_unit=d.get('net'),payment_date=d['payment'])
            updates.append(event)
    else:
        matches=[e for e in original if e['ticker'] in ('PETR3','PETR4') and e['announcement_date']=='2023-11-09' and e.get('payment_date','')>='2024-01-01']
        assert len(matches)==6
        supplement=root/'sources/petrobras_original_nov2023.pdf'
        for e in matches:
            event=e|evidence|dict(version=2,supersedes_version=1,cash_per_unit=d['amounts'][e['type']+':'+e['payment_date']],
                original_announcement_date=e['announcement_date'],net_paid_per_unit=None,
                retained_original_net_paid=e.get('net_paid_per_unit'),
                supplementary_document=str(supplement),supplementary_sha256=compute_file_sha256(supplement),supplementary_pages=[1,2],
                rectification_reason='Buyback changed treasury share count; gross per-unit amounts revised; original dates preserved',
                net_payment_limitation='RI paid values may include later monetary adjustment; not equated to declared gross or simple withholding')
            updates.append(event)
    review.append(dict(document=str(source),sha256=evidence['source_sha256'],page=1,text_file=f'pdf_reading/cvm_document_{n}_page_1.txt',
        reading='native_text_and_visual_page_inspection',ocr=False,findings=json.dumps(d,ensure_ascii=False),
        event_parameter_status='verified',annual_coverage='partial',isin_in_pdf=False,
        unsupported_or_unproven='No annual census, no Vale conversion/fractions/cancellation evidence in these PDFs'))
events=import_events(updates,instruments,original)
assert import_events(updates,instruments,events)==events
dump(root/'events_versions.json',events);dump(root/'events_active.json',active_events(events))
pl.DataFrame(review).write_csv(root/'pdf_reconciliation.csv')
coverage=[dict(instrument_id=i['instrument_id'],ticker=i['ticker'],start=i['window_start'],end=i['window_end'],status='partial',
    reason='Parameters reviewed for bounded documents; annual event census and cancellations not established') for i in instruments]
pl.DataFrame(coverage).write_csv(root/'event_window_coverage.csv')
summary=dict(preserved_pdfs_read=8,pages=sum(1 for _ in read(root/'pdf_reading/index.json')),ocr_used=False,supplementary_original_petrobras_read=True,
    reviewed_cash_versions=12,split_verified=1,preserved_candidate_versions=len(original),exported_versions=len(events),
    active_events=len(active_events(events)),annual_windows_with_sufficient_coverage=0,idempotent_import=True,
    reader='pypdfium2 5.13.0',renderer='Pillow 12.3.0',environment='round9/pdf_env; principal environment unchanged')
dump(root/'event_review_summary.json',summary);print(summary)
