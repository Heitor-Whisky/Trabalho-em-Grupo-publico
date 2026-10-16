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
from marketdata.utils.files import compute_file_sha256, replace_file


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
    from marketdata.services.analytical_contract import apply_contract_to_parquet
    # The output is written as it is built (no whole output frame in memory); the input
    # frame is passed without a local reference so the contract can release it.
    import time
    started=time.perf_counter()
    path=Path(output);tmp=path.with_suffix('.partial.parquet')
    rows,_=apply_contract_to_parquet(pl.read_parquet(source),contract,tmp);replace_file(tmp,path)
    receipt=dict(path=str(path),sha256=compute_file_sha256(path),rows=rows,seconds=round(time.perf_counter()-started,1))
    try:  # process peak so far (per task when workers are recycled); calibrates the memory budget
        import psutil
        info=psutil.Process().memory_info();receipt['process_peak_gb']=round(getattr(info,'peak_wset',info.rss)/1e9,2)
    except Exception:
        pass
    return receipt


def consolidate_partitions(files, target):
    """Bound memory to one record batch, including large JSON lineage columns."""
    schema=pa.unify_schemas([pq.read_schema(p) for p in files],promote_options='permissive')
    target=Path(target);temp=target.with_suffix('.partial.parquet')
    with pq.ParquetWriter(temp,schema,compression='zstd') as writer:
        for path in files:
            missing=None
            for batch in pq.ParquetFile(path).iter_batches(batch_size=256):
                table=pa.Table.from_batches([batch])
                if missing is None:missing=[field for field in schema if field.name not in table.column_names]
                for field in missing:
                    table=table.append_column(field,pa.nulls(table.num_rows,type=field.type))
                writer.write_table(table.select(schema.names).cast(schema),row_group_size=256)
    replace_file(temp,target)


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
        tmp=state_path.with_suffix('.partial.json');tmp.write_text(json.dumps(state,indent=2),'utf8');replace_file(tmp,state_path)
    save();contract=json.loads(contract_path.read_text('utf8'))
    directory=out/'partitions';directory.mkdir(exist_ok=True)
    workers=cfg.get('workers',2)
    if not 1<=workers<=4:raise ValueError('workers must be between 1 and 4')
    pending=[];reused=0
    for f in files:
        dest=directory/f.name;old=state['completed'].get(f.name,{})
        if dest.exists() and old.get('sha256')==compute_file_sha256(dest):reused+=1
        else:pending.append((f,dest))
    # Optional memory-aware scheduling (heaviest first, estimated peaks within a budget) and
    # worker recycling; neither changes any output, only the order partitions complete in.
    from marketdata.services.bounded_pool import run_bounded, parquet_uncompressed_gb
    budget=cfg.get('memory_budget_gb');factor=float(cfg.get('memory_factor',2.0))
    weights=[factor*parquet_uncompressed_gb(f) for f,_ in pending] if budget is not None else None
    options={'max_tasks_per_child':cfg['max_tasks_per_child']} if cfg.get('max_tasks_per_child') else {}
    with ProcessPoolExecutor(max_workers=workers,**options) as pool:
        tasks=[(str(f),str(d),contract) for f,d in pending]
        for number,(task,result) in enumerate(run_bounded(pool,_one,tasks,weights,budget),1):
            name=Path(task[0]).name;state['completed'][name]=result;save()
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


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('config');args=parser.parse_args(argv)
    result=reintegrate(args.config);print(json.dumps({k:result[k] for k in ['signature','partitions','recomputed','reused']}))


if __name__=='__main__':main()
