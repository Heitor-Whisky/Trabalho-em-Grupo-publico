"""Reapply a versioned dependency contract to immutable analytical partitions.

No extraction, document selection, quarterly reconstruction or market operation
is performed. CLI and other callers use the same analytical contract service.
"""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor, as_completed
import argparse
import hashlib
import json
import polars as pl
import pyarrow as pa
import pyarrow.parquet as pq
from marketdata.utils.files import compute_file_sha256


def _write_bounded(frame, path, rows=2048):
    """Write in row-group slices: the polars writer holds about three times a large lineage
    frame in memory, this one the frame plus one slice. Same rows, columns and types."""
    if not frame.height:
        frame.write_parquet(path,compression='zstd');return
    writer=None
    try:
        for start in range(0,frame.height,rows):
            table=frame.slice(start,rows).to_arrow(compat_level=pl.CompatLevel.oldest())
            if writer is None:writer=pq.ParquetWriter(path,table.schema,compression='zstd',data_page_size=1024*1024)
            writer.write_table(table,row_group_size=rows)
    finally:
        if writer is not None:writer.close()


def _one(source, output, contract):
    from marketdata.services.analytical_contract import apply_contract
    # No local reference to the input frame: apply_contract can release it.
    result,changes=apply_contract(pl.read_parquet(source),contract)
    path=Path(output);tmp=path.with_suffix('.partial.parquet')
    _write_bounded(result,tmp);tmp.replace(path)
    return dict(path=str(path),sha256=compute_file_sha256(path),rows=result.height)


def consolidate_partitions(files, target):
    """Bound memory to one record batch, including large JSON lineage columns."""
    schema=pa.unify_schemas([pq.read_schema(p) for p in files],promote_options='permissive')
    target=Path(target);temp=target.with_suffix('.partial.parquet')
    with pq.ParquetWriter(temp,schema,compression='zstd') as writer:
        for path in files:
            for batch in pq.ParquetFile(path).iter_batches(batch_size=256):
                table=pa.Table.from_batches([batch])
                for field in schema:
                    if field.name not in table.column_names:
                        table=table.append_column(field,pa.nulls(table.num_rows,type=field.type))
                writer.write_table(table.select(schema.names).cast(schema),row_group_size=256)
    temp.replace(target)


def reintegrate(config_path):
    config_path=Path(config_path).resolve();cfg=json.loads(config_path.read_text('utf8'))
    resolve=lambda v:(config_path.parent/v).resolve()
    source=resolve(cfg['source_partitions']);out=resolve(cfg['output']);contract_path=resolve(cfg['contract'])
    if source==out or out.is_relative_to(source):raise ValueError('Output must be isolated from source partitions')
    files=sorted(source.glob('*.parquet'))
    if not files:raise ValueError('No source partitions')
    inputs={str(f):compute_file_sha256(f) for f in files}
    code={str(p.resolve()):compute_file_sha256(p) for p in [Path(__file__),Path(__file__).with_name('accepted_quarters.py'),Path(__file__).with_name('analytical_contract.py'),Path(__file__).with_name('panel_growth.py')]}
    identity=dict(config=cfg,inputs=inputs,code=code,contract=compute_file_sha256(contract_path))
    signature=hashlib.sha256(json.dumps(identity,sort_keys=True).encode()).hexdigest()
    out.mkdir(parents=True,exist_ok=True);state_path=out/'checkpoints.json';state={}
    if state_path.exists():
        state=json.loads(state_path.read_text('utf8'))
        if state['signature']!=signature:raise ValueError('Changed inputs/code/contract: choose a new output directory')
    state.setdefault('signature',signature);state.setdefault('completed',{})
    def save():
        tmp=state_path.with_suffix('.partial.json');tmp.write_text(json.dumps(state,indent=2),'utf8');tmp.replace(state_path)
    save();contract=json.loads(contract_path.read_text('utf8'))
    directory=out/'partitions';directory.mkdir(exist_ok=True)
    workers=cfg.get('workers',2)
    if not 1<=workers<=4:raise ValueError('workers must be between 1 and 4')
    pending=[];reused=0
    for f in files:
        dest=directory/f.name;old=state['completed'].get(f.name,{})
        if dest.exists() and old.get('sha256')==compute_file_sha256(dest):reused+=1
        else:pending.append((f,dest))
    with ProcessPoolExecutor(max_workers=workers) as pool:
        jobs={pool.submit(_one,str(f),str(d),contract):f.name for f,d in pending}
        for number,job in enumerate(as_completed(jobs),1):
            name=jobs[job];state['completed'][name]=job.result();save()
            print(f'{number+reused}/{len(files)} {name}',flush=True)
    scans=[pl.scan_parquet(directory/f.name) for f in files]
    long=pl.concat(scans,how='diagonal_relaxed')
    consolidate_partitions([directory/f.name for f in files],out/'analytical_long.parquet')
    values=long.select('company_id','reference_date','variable','value').collect()
    if values.select('company_id','reference_date','variable').is_duplicated().any():raise ValueError('Duplicate analytical keys')
    values.pivot(on='variable',index=['company_id','reference_date'],values='value').sort('company_id','reference_date').write_parquet(out/'analytical_wide.parquet',compression='zstd')
    for path,h in {**inputs,**code}.items():
        if compute_file_sha256(Path(path))!=h:raise ValueError('Source or code changed while processing')
    identity.update(signature=signature,partitions=len(files),recomputed=len(pending),reused=reused,
                    long_sha256=compute_file_sha256(out/'analytical_long.parquet'))
    (out/'manifest.json').write_text(json.dumps(identity,indent=2),'utf8')
    return identity


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('config');args=parser.parse_args()
    result=reintegrate(args.config);print(json.dumps({k:result[k] for k in ['signature','partitions','recomputed','reused']}))


if __name__=='__main__':main()
