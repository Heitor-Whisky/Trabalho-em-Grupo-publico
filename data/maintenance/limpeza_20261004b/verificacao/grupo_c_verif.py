"""Read-only verification for group C (Excel exporter work folders). Writes nothing in the project."""
import hashlib, json, subprocess, sys
from pathlib import Path
ROOT = Path(r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo")
sys.path.insert(0, str(ROOT))
from marketdata.exporting.documented import build_payload

def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()

out = {}
src_mjs = ROOT / 'marketdata/exporting/documented.mjs'
out['documented.mjs (working tree)'] = sha(src_mjs)
head = subprocess.run(['git', 'show', 'HEAD:marketdata/exporting/documented.mjs'], cwd=ROOT, capture_output=True).stdout
out['documented.mjs (git HEAD)'] = hashlib.sha256(head).hexdigest()
for v, cfgrel in [('v10g', 'data/exports/v10g_20261003/exportacao_documentada.json'), ('v10c', 'data/exports/v10c_20261001/exportacao_documentada.json')]:
    r = {}
    work = ROOT / f'PAINEL_FUNDAMENTOS_MESTRADO_{v}_export'
    man = json.loads((ROOT / f'PAINEL_FUNDAMENTOS_MESTRADO_{v}.manifest.json').read_text('utf8'))
    r['work_mjs_sha'] = sha(work / 'documented.mjs')
    r['manifest_builder_hash'] = man['builder_hash']
    r['manifest_engine'] = man.get('engine')
    r['tables_json_sha'] = sha(work / 'tables.json')
    cfgp = ROOT / cfgrel
    r['config_sha'] = sha(cfgp); r['manifest_configuration_hash'] = man['configuration_hash']
    xlsx = ROOT / f'PAINEL_FUNDAMENTOS_MESTRADO_{v}.xlsx'
    r['xlsx_exists'] = xlsx.exists()
    if xlsx.exists():
        r['xlsx_sha'] = sha(xlsx); r['manifest_output_hash'] = man['output_hash']
    srcs = {}
    for p, h in man['sources'].items():
        pp = Path(p)
        srcs[pp.name] = {'exists': pp.exists(), 'match': pp.exists() and sha(pp) == h}
    r['sources'] = srcs
    # Does any manifest value equal the tables.json hash?
    r['tables_hash_in_manifest'] = r['tables_json_sha'] in json.dumps(man)
    # Rebuild payload in memory (read-only) and compare bytes with tables.json
    cfg, payload, sources = build_payload(cfgp)
    data = json.dumps(payload, ensure_ascii=False, allow_nan=False).encode('utf8')
    r['rebuilt_payload_sha'] = hashlib.sha256(data).hexdigest()
    r['rebuilt_equals_tables_json'] = r['rebuilt_payload_sha'] == r['tables_json_sha']
    r['rows_match_manifest'] = {s['name']: len(s['rows']) for s in payload['sheets']} == man['rows']
    out[v] = r
print(json.dumps(out, indent=2, ensure_ascii=False))
