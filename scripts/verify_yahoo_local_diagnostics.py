"""Reexport latest existing pilot snapshots with diagnostics; no network."""
import argparse,json,sys
from pathlib import Path
import polars as pl
REPO=Path(__file__).resolve().parents[1];sys.path.insert(0,str(REPO))
from marketdata.services.extraction_service import ExtractionBundle
from marketdata.utils.files import compute_file_sha256
p=argparse.ArgumentParser(description=__doc__);p.add_argument('--snapshots',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
a=p.parse_args();a.output.mkdir(parents=True,exist_ok=True)
results=[]
for query in sorted(a.snapshots.iterdir()):
    manifests=sorted(query.glob('*/manifest.json'))
    if not manifests:continue
    path=manifests[-1].parent;m=json.loads(manifests[-1].read_text(encoding='utf8'))
    if m.get('query',{}).get('source')!='yahoo':continue
    hashes={str(f):compute_file_sha256(f) for f in path.iterdir() if f.is_file()}
    original=pl.read_parquet(path/'prices.parquet');b=ExtractionBundle.load(path)
    assert original.equals(b.tables['prices'])
    dest=a.output/(query.name+'.zip');dest.write_bytes(b.export_bytes())
    results.append({'snapshot':str(path),'export':str(dest),'query':m['query'],'rows':original.height,
        'diagnostics':b.tables['price_diagnostics'].height,'quality':b.tables['price_quality_summary'].to_dicts(),'inputs':hashes})
    for f,h in hashes.items():assert compute_file_sha256(Path(f))==h
(a.output/'validation.json').write_text(json.dumps({'snapshots':results,'prices_unchanged':True,'input_hashes_unchanged':True,'downloads':False},indent=2),encoding='utf8')
print(json.dumps([{k:r[k] for k in ['rows','diagnostics','quality']} for r in results],indent=2))
