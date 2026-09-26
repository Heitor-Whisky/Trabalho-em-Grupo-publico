"""External, approved relaxed scenario. Existing definitions and v4 stay intact."""
from pathlib import Path
import json,copy
import polars as pl
from marketdata.analytics.account_labels import ACCENT_MODE
from marketdata.services.advanced_research import AdvancedResearch
O=Path(__file__).resolve().parent;P=O.parent/'recuperacao_cobertura_B_20260926'
def dump(path,obj):path.write_text(json.dumps(obj,ensure_ascii=False,indent=2),encoding='utf8')
def main():
    run=json.loads((P/'run_complete_reproduce_v2.json').read_text('utf8'))
    policy=json.loads(Path(run['comparability_policy']).read_text('utf8'))
    policy['version']+='-scale4-v1'
    policy['comparison_allowance']={'mode':'source_scale_absolute','version':'research-scale4-20260926-v1','source_units':4,
        'meaning':'Research tolerance, not proof of source rounding. Four coarsest original monetary units per comparison; not per operand; no display-format inference.',
        'authorization':'User 2026-09-26: up to four monetary units of the source scale, and a separate estimated EBITDA.'}
    policy['estimated_ebitda_separate']=True
    pp=O/'policy_B_scale4.json';dump(pp,policy);run['comparability_policy']=str(pp)
    for stage in run['stages']:
        cfg=json.loads(Path(stage['config']).read_text('utf8'))
        dictionary=json.loads(Path(cfg['dictionary']).read_text('utf8'))
        dictionary['version']+='-scale4-accents-estimated-v1'
        for rule in dictionary.get('accounts',[])+list(dictionary.get('components',{}).values()):
            rule['description_normalization']=ACCENT_MODE
        for override in dictionary.get('overrides',[]):override['rule']['description_normalization']=ACCENT_MODE
        if stage['engine']=='conventions':
            dictionary['estimated_ebitda']={'enabled':True,'version':'reported-dda-scope-estimate-v1',
                'source_priority':['dda_dva','dda_dfc_candidate'],
                'historical_plausibility':'diagnostic_only_no_automatic_filter',
                'limitation':'Reported D&A may include capitalized amounts or different operating coverage; not a replacement for validated EBITDA.'}
        dp=O/(stage['name']+'_dictionary.json');dump(dp,dictionary);cfg['dictionary']=str(dp)
        cfg['comparability_policy']=str(pp)
        # Only the exact existing documentary evidence explicitly corroborated
        # in millions receives a display-scale override. No new numeric value.
        for ev in cfg.get('precision_evidence',{}).values():
            if ev.get('supporting_note_sha256') and ev.get('quantum_brl')=='1000000':
                ev['display_unit_brl']='1000000'
        cp=O/(stage['name']+'_config.json');cfg['output']=str(O/(stage['name']+'_projection'))
        preserved={k:cfg.pop(k) for k in ['preserve_from','preserve_variables'] if k in cfg}
        dump(cp,cfg)
        if stage['engine']!='basic':
            service=AdvancedResearch(cp);service.prepare();stage['accounts']=str(service.root/'candidate_accounts.parquet')
        cfg.update(preserved);dump(cp,cfg);stage['config']=str(cp)
    run['output']=str(O/'regenerated_v2');run['workers']=6;dump(O/'run.json',run)
    sel=pl.read_parquet(run['selection'])
    names=pl.read_parquet(P/'painel_fundamentos.parquet').select('company_id','name').unique()
    ids=names.filter(pl.col('name').str.contains('(?i)WEG|VALE S.A.|RAIA DROGASIL|PETROLEO BRASILEIRO|SUZANO|PANATLANTICA|GUARARAPES|BRASILEIRA DE DISTRIBUI'))['company_id'].to_list()
    sel.filter(pl.col('company_id').is_in(ids)).write_parquet(O/'pilot_selection.parquet')
    pilot=copy.deepcopy(run);pilot.update(output=str(O/'pilot_v3'),selection=str(O/'pilot_selection.parquet'),workers=4);dump(O/'pilot_run.json',pilot)
    print('Configured',len(ids),'pilot companies; full',sel.height,flush=True)
if __name__=='__main__':main()
