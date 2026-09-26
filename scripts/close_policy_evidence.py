"""Bounded evidence-priority rerun; immutable parent partitions, signed reuse proof."""
import argparse
import json
import shutil
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import polars as pl
from marketdata.analytics.comparability_policy import selected_evidence
from marketdata.services.derived_regeneration import regenerate, signature
from marketdata.services.analytical_export import integrate_analytical, export_bytes
from marketdata.utils.files import compute_file_sha256 as sha


def dump(path, obj):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding='utf8')


def affected(calculation):
    # Inspect every retained alternative too. This over-approximates the change
    # footprint, so even an unused subroute's new lineage gets regenerated.
    if isinstance(calculation, list): return any(affected(v) for v in calculation)
    if not isinstance(calculation, dict): return False
    if calculation.get('selected_route') == 'sum_four_consecutive_quarters_at_current_cutoff':
        q = calculation.get('quarter_sum_route', {})
        a = calculation.get('accumulated_route', {})
        if q.get('value') is not None and a.get('value') is not None:
            def hyp(c): return any('continuity_assumption' in n for n in selected_evidence(c.get('calculation', {})))
            if hyp(q) and not hyp(a): return True
    return any(affected(v) for v in calculation.values() if isinstance(v, (dict, list)))


def execute(parent, output, phase):
    output.mkdir(parents=True, exist_ok=True)
    certificate = output / 'reuse_certificate.json'
    changed_module = Path('marketdata/analytics/knowledge_quarters.py')
    old_module = output / 'knowledge_quarters_before.py'
    manifests = {p: json.loads((parent/f'{p}_release/regeneration_manifest.json').read_text()) for p in ['A','B']}
    old_code = manifests['A']['code']
    assert old_code == manifests['B']['code']
    differences = [p for p,h in old_code.items() if sha(Path(p)) != h]
    assert len(differences) == 1 and Path(differences[0]).resolve() == changed_module.resolve(), differences
    assert sha(old_module) == old_code[differences[0]]
    code = {p: sha(Path(p)) for p in old_code}
    if phase == 'inventory':
        findings = []; partitions = []
        for policy in ['A','B']:
            for stage in ['basic','legacy','current']:
                folder = parent/f'{policy}_release'/stage
                checkpoint = json.loads((folder/'regeneration_checkpoints.json').read_text())
                for i, (company, expected) in enumerate(sorted(checkpoint.items()), 1):
                    path = folder/'companies'/f'{company}.parquet'
                    digest = sha(path); assert digest == expected['hash']
                    df = pl.read_parquet(path, columns=['company_id','reference_date','variable','calculation_json'])
                    candidates = df.filter(pl.col('calculation_json').str.contains('continuity_assumption', literal=True)
                        & pl.col('calculation_json').str.contains('accumulated_route', literal=True))
                    hit = False
                    for r in candidates.iter_rows(named=True):
                        if affected(json.loads(r['calculation_json'])):
                            findings.append({k:v for k,v in r.items() if k!='calculation_json'} | {'policy':policy,'stage':stage})
                            hit = True
                    partitions.append({'policy':policy,'stage':stage,'company_id':company,'source':str(path),'hash':digest,'affected':hit})
                    if i % 50 == 0: print('inventory',policy,stage,i,flush=True)
        dump(certificate, {'parent':str(parent),'old_code':old_code,'new_code':code,
            'proof':'Only TTM ranking changed; exhaustively inspected retained calculation trees in every stage and company. Any possible changed subtree triggers all stages for that company.',
            'partitions':partitions,'findings':findings})
        if findings: pl.DataFrame(findings).write_csv(output/'affected_dependencies.csv')
        print('affected', sorted({x['company_id'] for x in findings}), flush=True)
        return
    cert = json.loads(certificate.read_text()); assert cert['new_code'] == code
    configs = output/'configs'; configs.mkdir(exist_ok=True)
    for policy in ['A','B']:
        selected = sorted({x['company_id'] for x in cert['findings'] if x['policy']==policy})
        original_cfg = json.loads((parent/f'configs/run_{policy}.json').read_text())
        cfg = original_cfg | {'output':str(output/f'{policy}_release')}
        dump(configs/f'run_{policy}.json',cfg)
        if selected:
            selection = pl.read_parquet(cfg['selection']).filter(pl.col('company_id').is_in(selected))
            selection.write_parquet(configs/f'selection_{policy}.parquet')
            subcfg = cfg | {'output':str(output/f'{policy}_affected'), 'selection':str(configs/f'selection_{policy}.parquet')}
            dump(configs/f'affected_{policy}.json',subcfg)
            regenerate(configs/f'affected_{policy}.json')
        root=Path(cfg['output']); root.mkdir(exist_ok=True)
        signed_inputs=dict(manifests[policy]['inputs'])
        signed_inputs.pop(str(parent/f'configs/run_{policy}.json'),None)
        # Windows input paths in the original manifest are normalized by Path.
        for k in list(signed_inputs):
            if Path(k).resolve()==(parent/f'configs/run_{policy}.json').resolve(): del signed_inputs[k]
        signed_inputs[str(configs/f'run_{policy}.json')] = sha(configs/f'run_{policy}.json')
        for p,h in signed_inputs.items(): assert sha(Path(p))==h, p
        run_id=signature({'inputs':signed_inputs,'code':code,'certificate':sha(certificate)})
        identity={'run_id':run_id,'inputs':signed_inputs,'code':code,'config':cfg,'reuse_certificate':str(certificate)}
        identity_path=root/'execution_identity.json'
        if identity_path.exists(): assert json.loads(identity_path.read_text())==identity
        dump(identity_path,identity)
        finished={}; summaries=[]
        for stage in ['basic','legacy','current']:
            state={}
            for part in cert['partitions']:
                if part['policy']!=policy or part['stage']!=stage: continue
                assert sha(Path(part['source']))==part['hash']
                company=part['company_id']; recomputed=company in selected
                source=(output/f'{policy}_affected'/stage/'companies'/f'{company}.parquet') if recomputed else Path(part['source'])
                dest=root/stage/'companies'/source.name; dest.parent.mkdir(parents=True,exist_ok=True)
                source_hash=sha(source)
                if dest.exists(): assert sha(dest)==source_hash
                else: shutil.copyfile(source,dest)
                state[company]={'signature':run_id,'hash':source_hash,'source':str(source),
                    'disposition':'recomputed' if recomputed else 'verified_unaffected_parent_partition'}
            dump(root/stage/'regeneration_checkpoints.json',state)
            dest=root/stage/'full_fundamentals.parquet'
            pl.concat([pl.scan_parquet(root/stage/'companies'/f'{c}.parquet') for c in sorted(state)],how='diagonal_relaxed').sink_parquet(dest,compression='zstd')
            finished[stage]=dest
            summaries.append({'stage':stage,'companies':len(state),'recomputed':len(selected),'verified_parent_reused':len(state)-len(selected),'sha256':sha(dest)})
        integration=integrate_analytical(finished['current'],{'round7':finished['basic']},root/'analytical_long.parquet',root/'analytical_wide.parquet')
        dump(root/'regeneration_manifest.json',identity|{'stages':summaries,'integration':integration,
            'selection_count':len(state),'downloads':False,'old_indicator_fallback':False,
            'reuse_scope':'Unaffected complete partitions only; no old value fills a recalculated null.'})
    print('completed',str(output),flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('parent',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--phase',choices=['inventory','run'],required=True);a=p.parse_args();execute(a.parent,a.output,a.phase)
