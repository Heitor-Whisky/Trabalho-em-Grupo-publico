"""Hash the isolated A/B delivery and its reproducible commands."""
import argparse,hashlib,json,platform,subprocess
from datetime import datetime,timezone
from importlib.metadata import version
from pathlib import Path

def digest(path):
    with Path(path).open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()

def main(config):
    config=Path(config);cfg=json.loads(config.read_text(encoding='utf8'));out=Path(cfg['output']);root=out.parent
    runs={p:json.loads((Path(folder)/'regeneration_manifest.json').read_text(encoding='utf8')) for p,folder in cfg['scenarios'].items()}
    files=[]
    for folder in [root/'configs',out,*[Path(d) for d in cfg['scenarios'].values()],root/'documentary_checks']:
        files.extend(p for p in folder.rglob('*') if p.is_file() and '.partial' not in p.name)
    files.extend(p for p in root.iterdir() if p.is_file() and p.name not in {'MANIFESTO_ENTREGA.json','manifest_validation.log'})
    scripts=[Path('scripts')/(name+suffix) for name,suffix in [
        ('compare_comparability_policies','.py'),('verify_policy_samples','.py'),('document_policy_comparison','.py'),
        ('report_policy_evaluation','.py'),('render_documented_saved','.mjs'),('finalize_policy_manifest','.py'),('verify_documented_workbook','.py')]]
    files.extend(scripts+[Path('docs/COMPARABILITY_POLICIES.md'),Path('marketdata/cli.py'),Path('ui/app.py'),
        Path('ui/app_pages/5_exportacao.py'),Path('ui/app_pages/10_derivados.py'),Path('tests/test_comparability_policy.py'),Path('tests/test_documented_delivery.py')])
    status=subprocess.check_output(['git','--no-optional-locks','status','--short'],text=True,encoding='utf8')
    (root/'git_after.txt').write_text(status,encoding='utf8');files.append(root/'git_after.txt')
    hashes={str(p):{'sha256':digest(p),'bytes':p.stat().st_size} for p in sorted(set(files))}
    sources={p:h for run in runs.values() for p,h in run['inputs'].items()}
    for path,h in sources.items():assert digest(path)==h,('frozen execution input changed',path)
    for path,h in runs['A']['code'].items():assert digest(path)==h,('productive code changed',path)
    data={'schema_version':1,'status':'experimental_comparison_not_promoted','created_utc':datetime.now(timezone.utc).isoformat(),
        'code_head':subprocess.check_output(['git','rev-parse','HEAD'],text=True).strip(),'working_tree_has_preexisting_changes':True,
        'python':platform.python_version(),'packages':{p:version(p) for p in ['polars','openpyxl','pytest','streamlit']},
        'comparison_configuration':str(config),'comparison_configuration_sha256':digest(config),
        'policy_runs':{p:r['run_id'] for p,r in runs.items()},'productive_code':runs['A']['code'],'execution_inputs':sources,
        'source_catalogs':{p:digest(p) for p in [cfg['company_reference'],cfg['prior_documentary_baseline']]},
        'deliverables':{'report':str(root/'RELATORIO_POLITICAS_AB.md'),'excel':str(out/cfg['workbook']),
            'panels':{p:str(out/f'painel_{p}.parquet') for p in ['A','B']},
            'long':{p:str(Path(d)/'analytical_long.parquet') for p,d in cfg['scenarios'].items()},
            'cell_comparison':str(out/'comparacao_celulas.parquet'),'joint_coverage':str(out/'cobertura_conjunta.parquet')},
        'validation':json.loads((out/'comparison_validation.json').read_text(encoding='utf8')),
        'sampling':json.loads((out/'sampling_validation.json').read_text(encoding='utf8')),
        'preservation':json.loads((root/'preservation_validation.json').read_text(encoding='utf8')),
        'resume':{p:json.loads((root/f'resume_{p}_validation.json').read_text()) for p in ['A','B']},
        'earlier_attempts_not_used':['A','B','A_final','B_final','A_v3','B_v3'],
        'draft_workbook_not_for_sharing':'comparison/COMPARACAO_POLITICAS_AB.xlsx',
        'downloads':False,'returns_recalculated':False,'new_filters':False,'panel_promotion':False,'commits':False,
        'files':hashes}
    (root/'MANIFESTO_ENTREGA.json').write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf8')
    print(json.dumps({'hashed_files':len(hashes),'manifest':str(root/'MANIFESTO_ENTREGA.json'),'inputs_and_code_unchanged':True}))

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('config');main(parser.parse_args().config)
