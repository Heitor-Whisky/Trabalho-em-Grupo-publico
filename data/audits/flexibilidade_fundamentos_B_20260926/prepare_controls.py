"""Apply the authorized tolerance to reproducible statement-control groups.

The frozen treatment is never discarded merely because a partial context fails
to reproduce it. Both old and new decisions use the same complete local group,
rules and cutoff. No company-specific rule is created here.
"""
from pathlib import Path
from decimal import Decimal
import json,hashlib
import polars as pl
from marketdata.services.accounting_controls import AccountingControls,GROUP
O=Path(__file__).parent.resolve();P=O.parent/'consistencia_mestrado_20260926/document_control_v1'

def signature(text):
    out=[]
    for r in json.loads(text):
        value=None if r['analytic_value'] is None else str(Decimal(r['analytic_value']).normalize())
        state=(value,r['quality_status'],tuple(sorted(r.get('control_restrictions',[]))),
               tuple(sorted(r.get('applied_rule_ids',[]))),r.get('analytical_scale'))
        if not out or out[-1][1]!=state:out.append((r['available_date'],state))
    return out

def explained_stale_scope(frozen, current):
    """Existing generic revenue rule; never release unrelated cache differences."""
    if frozen.get('statement_type')!='DRE' or frozen.get('account_code')!='3.01':return False
    a=json.loads(frozen['treatment_timeline']);b=json.loads(current['treatment_timeline'])
    if len(a)!=len(b):return False
    for x,y in zip(a,b):
        if x['available_date']!=y['available_date'] or x.get('applied_rule_ids',[])!=y.get('applied_rule_ids',[]):return False
        if x.get('analytical_scale')!=y.get('analytical_scale'):return False
        if x['quality_status']!='accounting_reconciliation_divergence' or x.get('control_restrictions')!=['gross_profit']:return False
        if y['quality_status']!='available' or y.get('control_restrictions'):return False
        if 'gross_profit_unresolved_revenue_preserved' not in y.get('control_warnings',[]):return False
        if Decimal(str(y['analytic_value']))!=Decimal(str(frozen['raw_analytic_value'])):return False
    return True

def main():
    source=P/'account_controls.parquet'
    frame=pl.read_parquet(source)
    rules=json.loads((P/'documentary_control_rules.json').read_text('utf8'))
    prior_manifest=json.loads((P/'manifest.json').read_text('utf8'))
    precision=json.loads(Path(prior_manifest['precision_path']).read_text('utf8'))
    allowance=json.loads((O/'policy_B_scale4.json').read_text('utf8'))['comparison_allowance']
    a=AccountingControls(rules,{'precision_evidence':precision})
    b=AccountingControls(rules,{'precision_evidence':precision,'comparison_allowance':allowance})
    rows=[];comparisons=[];checks=[];changed=[];mismatches=[];counts={'groups':0,'baseline_reproduced':0,'baseline_not_reproduced_preserved':0,'stale_scope_groups_corrected':0,'stale_scope_rows_corrected':0,'changed_rows':0}
    groups=frame.partition_by(GROUP)
    for n,group in enumerate(groups):
        counts['groups']+=1
        old=a.transform(group)['accounts']
        index={r['canonical_id']:r for r in old.to_dicts()}
        matches=all(signature(r['treatment_timeline'])==signature(index[r['canonical_id']]['treatment_timeline']) for r in group.to_dicts())
        differing=[r for r in group.to_dicts() if signature(r['treatment_timeline'])!=signature(index[r['canonical_id']]['treatment_timeline'])]
        stale=bool(differing) and all(explained_stale_scope(r,index[r['canonical_id']]) for r in differing)
        if not matches and not stale:
            counts['baseline_not_reproduced_preserved']+=1
            rows.extend(group.to_dicts())
            for r in group.to_dicts():
                if signature(r['treatment_timeline'])!=signature(index[r['canonical_id']]['treatment_timeline']):
                    mismatches.append({k:r.get(k) for k in ['canonical_id','company_id','document_id','reference_date','filing_version','account_code','start_date','end_date']}|
                        {'frozen_timeline':r['treatment_timeline'],'reproduced_timeline':index[r['canonical_id']]['treatment_timeline'],
                         'action':'preserved_frozen_treatment; no new allowance release'})
        else:
            counts['baseline_reproduced' if matches else 'stale_scope_groups_corrected']+=1
            new=b.transform(group)
            target={r['canonical_id']:r for r in new['accounts'].to_dicts()}
            checks.extend(new['controls'].to_dicts())
            for r in group.to_dicts():
                newer=target[r['canonical_id']]
                if signature(r['treatment_timeline'])!=signature(newer['treatment_timeline']):
                    counts['changed_rows']+=1
                    changed.append({k:r.get(k) for k in ['canonical_id','company_id','document_id','reference_date','filing_version','consolidated','statement_type','account_code','start_date','end_date']}|
                        {'before':r['treatment_timeline'],'after':newer['treatment_timeline'],
                         'reason':'existing_revenue_scope_rule_missing_from_frozen_cache' if explained_stale_scope(r,index[r['canonical_id']]) else 'same_rules_and_source_group_reconciled_under_authorized_scale_allowance'})
                    if explained_stale_scope(r,index[r['canonical_id']]):counts['stale_scope_rows_corrected']+=1
                    r['treatment_timeline']=newer['treatment_timeline']
                rows.append(r)
        comparisons.append({k:group[0,k] for k in GROUP}|{'baseline_reproduced':matches,'rows':group.height,
            'action':'same_group_compared_with_new_allowance' if matches else 'existing_generic_revenue_scope_rule_reapplied' if stale else 'frozen_treatment_preserved_no_automatic_release'})
        if n%200==0:print('Controls',n,'/',len(groups),counts,flush=True)
    out=O/'statement_controls_scale4';out.mkdir(exist_ok=True)
    result=pl.DataFrame(rows,infer_schema_length=None)
    fields=['canonical_id','company_id','raw_analytic_value','raw_quality_status','treatment_timeline']
    assert result.height==frame.height and not result['canonical_id'].is_duplicated().any()
    target=out/'account_controls.parquet';result.select(fields).write_parquet(target,compression='zstd')
    for name,items in [('groups',comparisons),('changes',changed),('checks',checks),('baseline_mismatches',mismatches)]:
        pl.DataFrame(items,infer_schema_length=None).write_parquet(out/(name+'.parquet'),compression='zstd')
    manifest={'counts':counts,'allowance':allowance,'source':str(source),'source_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),
              'rules_source':str(P/'documentary_control_rules.json'),'original_rows_unchanged':True,
              'output_sha256':hashlib.sha256(target.read_bytes()).hexdigest()}
    (out/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),'utf8')
    for stage in ['basic','legacy','current']:
        p=O/(stage+'_config.json');cfg=json.loads(p.read_text('utf8'));cfg['account_controls']=str(target)
        p.write_text(json.dumps(cfg,ensure_ascii=False,indent=2),'utf8')
    print(manifest,flush=True)
if __name__=='__main__':main()
