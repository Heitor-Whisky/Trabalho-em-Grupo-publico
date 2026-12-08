"""Read-only export of a configured analytical dataset, retaining restrictions."""
import argparse
from datetime import date
import io
import json
from pathlib import Path
import polars as pl
from marketdata.utils.files import replace_file


def read_analytical(path, companies=None, variables=None, start=None, end=None, definition_kinds=None, tax_methods=None, definition_ids=None, policies=None):
    if start:date.fromisoformat(start)
    if end:date.fromisoformat(end)
    if start and end and start>end:raise ValueError('Período invertido')
    scan=pl.scan_parquet(path)
    if not {'company_id','reference_date','variable','value','status','reasons'}.issubset(scan.collect_schema().names()):
        raise ValueError('Arquivo não segue o esquema analítico de valores e restrições')
    if companies:scan=scan.filter(pl.col('company_id').is_in(companies))
    if variables:scan=scan.filter(pl.col('variable').is_in(variables))
    if start:scan=scan.filter(pl.col('reference_date')>=start)
    if end:scan=scan.filter(pl.col('reference_date')<=end)
    for field,values in [('definition_kind',definition_kinds),('research_tax_method',tax_methods),('definition_id',definition_ids),('comparability_policy',policies)]:
        if values:
            if field not in scan.collect_schema().names():raise ValueError(f'Arquivo sem metadado de definição: {field}')
            scan=scan.filter(pl.col(field).is_in(values))
    if 'comparability_policy_sha256' in scan.collect_schema().names():
        if scan.select('comparability_policy_sha256').unique().collect().height > 1:
            raise ValueError('Selecione uma única política/versão; exportação não mistura cenários')
    if 'scope_policy_sha256' in scan.collect_schema().names():
        if scan.select('scope_policy_sha256').unique().collect().height > 1:
            raise ValueError('Exportação não mistura políticas de herança de escopo')
    if 'ttm_policy_sha256' in scan.collect_schema().names():
        if scan.select('ttm_policy_sha256').unique().collect().height > 1:
            raise ValueError('Exportação não mistura convenções de TTM')
    return scan.collect().sort('company_id','reference_date','variable')


def export_bytes(frame,format='parquet'):
    if format=='parquet':
        buffer=io.BytesIO();frame.write_parquet(buffer,compression='zstd');return buffer.getvalue()
    if format!='csv':raise ValueError('Formato deve ser parquet ou csv')
    flat=frame
    for name,dtype in frame.schema.items():
        if dtype.is_nested():
            flat=flat.with_columns(pl.col(name).map_elements(lambda x:json.dumps(x.to_list() if hasattr(x,'to_list') else x,ensure_ascii=False),return_dtype=pl.String).alias(name))
    return flat.write_csv().encode('utf-8-sig')


WRITE = dict(compression='zstd', row_group_size=2048, data_page_size=1024*1024)


def _write_by_company(frame, companies, path):
    """Write a lazy frame one company at a time, in the given company order (each company's rows
    keep their order). Detailed lineage is tens of GB uncompressed and the streaming sink holds
    much of it in memory; here memory is bounded by the largest company. Same rows and columns."""
    import pyarrow.parquet as pq
    schema = frame.collect_schema()
    dictionary = [c for c, t in schema.items() if isinstance(t, (pl.Categorical, pl.Enum))]
    if dictionary:
        raise ValueError('Dictionary-encoded columns are not written by company: ' + ', '.join(dictionary))
    if frame.select(pl.col('company_id').is_null().any()).collect().item():
        raise ValueError('Analytical rows without company_id')
    writer = None
    try:
        for company in companies:
            part = frame.filter(pl.col('company_id') == company).collect()
            if not part.height:
                continue
            table = part.select(list(schema)).cast(dict(schema)).to_arrow(compat_level=pl.CompatLevel.oldest())
            if writer is None:
                writer = pq.ParquetWriter(path, table.schema, compression=WRITE['compression'], data_page_size=WRITE['data_page_size'])
            writer.write_table(table, row_group_size=WRITE['row_group_size'])
    finally:
        if writer is not None:
            writer.close()
    if writer is None:
        frame.head(0).collect().write_parquet(path, compression=WRITE['compression'])


def _write_partitions(paths, path):
    """Concatenate per-company files in order, one file in memory at a time: the same rows,
    columns and dtypes as ``_write_by_company`` over their diagonal-relaxed concatenation
    (missing columns become nulls of the unified type), without filtering every file per company."""
    import pyarrow.parquet as pq
    schema = pl.concat([pl.scan_parquet(p) for p in paths], how='diagonal_relaxed').collect_schema()
    dictionary = [c for c, t in schema.items() if isinstance(t, (pl.Categorical, pl.Enum))]
    if dictionary:
        raise ValueError('Dictionary-encoded columns are not written by company: ' + ', '.join(dictionary))
    writer = None
    try:
        for p in paths:
            part = pl.read_parquet(p)
            if part['company_id'].null_count():
                raise ValueError('Analytical rows without company_id')
            if not part.height:
                continue
            missing = [pl.lit(None, dtype=t).alias(c) for c, t in schema.items() if c not in part.columns]
            table = part.with_columns(missing).select(list(schema)).cast(dict(schema)).to_arrow(compat_level=pl.CompatLevel.oldest())
            del part
            if writer is None:
                writer = pq.ParquetWriter(path, table.schema, compression=WRITE['compression'], data_page_size=WRITE['data_page_size'])
            writer.write_table(table, row_group_size=WRITE['row_group_size'])
            del table
    finally:
        if writer is not None:
            writer.close()
    if writer is None:
        pl.DataFrame(schema=schema).write_parquet(path, compression=WRITE['compression'])


def _predecessors(contract, company, load):
    """Rows of the documented predecessors of ``company`` (contract key vehicle_prior_year_stock), read before the contract pass;
    None when the contract names none."""
    from marketdata.services.analytical_contract import _load_contract
    from marketdata.services import vehicle_stock
    ids = vehicle_stock.predecessor_companies(_load_contract(contract).get(vehicle_stock.KEY), [company])
    return load(ids) if ids else None


def _integrate_company(long_path, company, contract, destination):
    """One company's contract pass, read from the integrated long file and streamed to its partition."""
    from marketdata.services.analytical_contract import apply_contract_to_parquet
    destination = Path(destination); temporary = destination.with_suffix('.partial.parquet')
    others = _predecessors(contract, company, lambda ids: pl.scan_parquet(long_path).filter(pl.col('company_id').is_in(ids)).collect())
    _, changes = apply_contract_to_parquet(pl.scan_parquet(long_path).filter(pl.col('company_id') == company).collect(), contract, temporary,
                                           predecessors=others)
    replace_file(temporary, destination)
    return changes


def _company_frame(sources, company, renames, schema):
    """One company's rows of the integrated long frame, built from the per-company stage files: the same rows, order,
    columns and dtypes as filtering the concatenation of the whole stage files (``combined`` in integrate_analytical)."""
    frames = []
    for label, directory in sources.items():
        path = Path(directory) / f'{company}.parquet'
        if not path.exists():
            continue
        part = pl.read_parquet(path)
        if label == 'current':
            part = part.with_columns(pl.lit('current').alias('integration_source'))
        else:
            part = part.with_columns(pl.col('variable').alias('original_variable'), pl.col('variable').replace_strict(renames[label]).alias('variable'),
                                     pl.lit(label).alias('integration_source'), pl.lit('preserved_legacy').alias('definition_kind'),
                                     pl.concat_str(pl.lit(label + ':'), pl.col('variable')).alias('definition_id'))
        frames.append(part)
    frame = pl.concat(frames, how='diagonal_relaxed') if frames else pl.DataFrame()
    missing = [pl.lit(None, dtype=t).alias(c) for c, t in schema.items() if c not in frame.columns]
    return frame.with_columns(missing).select(list(schema)).cast(dict(schema))


def _integrate_company_from_parts(sources, company, renames, schema, contract, destination):
    """``_integrate_company`` reading the company's stage files instead of the integrated long file."""
    from marketdata.services.analytical_contract import apply_contract_to_parquet
    destination = Path(destination); temporary = destination.with_suffix('.partial.parquet')
    others = _predecessors(contract, company, lambda ids: pl.concat([_company_frame(sources, c, renames, schema) for c in ids], how='diagonal_relaxed'))
    _, changes = apply_contract_to_parquet(_company_frame(sources, company, renames, schema), contract, temporary, predecessors=others)
    replace_file(temporary, destination)
    return changes


def integrate_analytical(current, previous, long_output, wide_output, dependency_contract=None, workers=1, executor=None,
                         memory_budget_gb=None, memory_factor=3.0, company_sources=None):
    """Join observations only with matching cutoff/document; namespace collisions.

    previous is a mapping {external_scenario_label: parquet_path}. No values
    are selected from a different scenario merely because another is missing.

    With a dependency contract, companies are independent: ``workers`` > 1 runs them in an
    ``executor`` pool (a ProcessPoolExecutor by default), optionally heaviest first within
    ``memory_budget_gb`` (estimated as ``memory_factor`` x the company's uncompressed rows).
    Results are assembled in company order, so outputs do not depend on the worker count.

    ``company_sources`` (v12, with a dependency contract): {'current': <dir>, <label>: <dir>} folders of per-company stage
    files. Each company's contract pass then reads its own files (same rows, columns and dtypes as the integrated frame),
    and the intermediate long file is not written: only the final one, from the partitions.
    """
    keys=['company_id','reference_date'];contract=keys+['knowledge_date','observation_document','consolidated']
    inputs=[Path(current),*[Path(p) for p in previous.values()]]
    outputs=[Path(long_output),Path(wide_output)]
    if len({p.resolve() for p in outputs})!=2 or any(o.resolve()==i.resolve() for o in outputs for i in inputs):
        raise ValueError('Outputs must be distinct from each other and from inputs')
    main=pl.scan_parquet(current)
    policy_fields = ['comparability_policy','comparability_policy_version','comparability_policy_sha256']
    present = [c for c in policy_fields if c in main.collect_schema().names()]
    if present:
        if len(present) != len(policy_fields) or main.select(present).unique().collect().height != 1:
            raise ValueError('Current analytical policy is missing or mixed')
        contract += policy_fields
    scope_fields = ['scope_policy_version','scope_policy_sha256','requested_consolidated','source_consolidated','scope_inherited','scope_reason']
    scope_present = [c for c in scope_fields if c in main.collect_schema().names()]
    if scope_present:
        if len(scope_present) != len(scope_fields) or main.select('scope_policy_sha256').unique().collect().height != 1:
            raise ValueError('Scope inheritance policy is missing or mixed')
        contract += scope_fields
    mainkeys=main.select(*keys,'variable').collect()
    if mainkeys.is_duplicated().any():raise ValueError('Current analytical key is not unique')
    observations=main.select(contract).unique().collect()
    if observations.select(keys).is_duplicated().any():raise ValueError('Current observation has inconsistent cutoffs/documents')
    occupied=set(mainkeys['variable']);frames=[main.with_columns(pl.lit('current').alias('integration_source'))];catalog=[];renames={}
    for label,path in previous.items():
        old=pl.scan_parquet(path);oldkeys=old.select(*keys,'variable').collect()
        if any((c in old.collect_schema().names()) != (c in scope_present) for c in scope_fields):
            raise ValueError('Previous scope inheritance policy metadata does not match current data')
        if any((c in old.collect_schema().names()) != (c in present) for c in policy_fields):
            raise ValueError('Previous analytical policy metadata does not match current data')
        if oldkeys.is_duplicated().any():raise ValueError('Previous analytical key is not unique')
        oldobs=old.select(contract).unique().collect()
        if oldobs.select(keys).is_duplicated().any() or oldobs.join(observations,on=contract,how='anti').height:
            raise ValueError('Previous observation cutoff/document/regime does not match current data')
        rename={v:(label+'__'+v if v in occupied else v) for v in set(oldkeys['variable'])}
        if len(set(rename.values()))!=len(rename) or set(rename.values())&occupied:raise ValueError('Analytical namespace collision')
        occupied.update(rename.values());renames[label]=rename
        for oldname,newname in rename.items():catalog.append(dict(source=label,source_file=str(path),original_variable=oldname,variable=newname))
        old=old.with_columns(pl.col('variable').alias('original_variable'),pl.col('variable').replace_strict(rename).alias('variable'),
            pl.lit(label).alias('integration_source'),pl.lit('preserved_legacy').alias('definition_kind'),
            pl.concat_str(pl.lit(label+':'),pl.col('variable')).alias('definition_id'))
        frames.append(old)
    combined=pl.concat(frames,how='diagonal_relaxed')
    for p in outputs:p.parent.mkdir(parents=True,exist_ok=True)
    companies=observations['company_id'].unique().sort().to_list()
    from_parts=bool(company_sources) and bool(dependency_contract)
    if from_parts:
        if set(company_sources)!={'current',*previous}:raise ValueError('company_sources must name current and every previous label')
        schema=dict(combined.collect_schema())
    else:
        temporary=outputs[0].with_suffix('.partial.parquet');_write_by_company(combined,companies,temporary);replace_file(temporary,outputs[0])
    if dependency_contract:
        from marketdata.services.analytical_contract import apply_contract
        directory=outputs[0].parent/'integration_partitions'
        directory.mkdir(exist_ok=True)
        contract=str(dependency_contract) if isinstance(dependency_contract,(str,Path)) else dependency_contract
        sources={k:str(v) for k,v in (company_sources or {}).items()}
        tasks=([(sources,company,renames,schema,contract,str(directory/(company+'.parquet'))) for company in companies] if from_parts
               else [(str(outputs[0]),company,contract,str(directory/(company+'.parquet'))) for company in companies])
        function=_integrate_company_from_parts if from_parts else _integrate_company
        if workers>1:
            from concurrent.futures import ProcessPoolExecutor
            from marketdata.services.bounded_pool import run_bounded, parquet_uncompressed_gb, parquet_uncompressed_gb_by
            if memory_budget_gb is None:sizes=None
            elif from_parts:sizes={c:sum(parquet_uncompressed_gb(Path(d)/f'{c}.parquet') for d in sources.values() if (Path(d)/f'{c}.parquet').exists()) for c in companies}
            else:sizes=parquet_uncompressed_gb_by(outputs[0],'company_id')
            weights=[memory_factor*(sizes or {}).get(company,0.0) for company in companies] if sizes else None
            with (executor or ProcessPoolExecutor)(max_workers=workers) as pool:
                done={task[1]:changes for task,changes in run_bounded(pool,function,tasks,weights,memory_budget_gb if weights else None)}
        else:
            done={task[1]:function(*task) for task in tasks}
        # Bounded pages: one company's lineage can exceed the 2 GiB Parquet page limit.
        receipts=[done[company] for company in companies];partitions=[directory/(company+'.parquet') for company in companies]
        temporary=outputs[0].with_suffix('.partial.parquet')
        _write_partitions(partitions,temporary)
        replace_file(temporary,outputs[0])
        pl.concat(receipts,how='diagonal_relaxed').write_parquet(outputs[0].parent/'integration_recipe_changes.parquet')
    values=pl.read_parquet(outputs[0],columns=keys+['variable','value'])
    if values.select(*keys,'variable').is_duplicated().any():raise ValueError('Integrated analytical key is not unique')
    wide=values.pivot(on='variable',index=keys,values='value').sort(keys)
    # maintain_order keeps the sorted rows: a plain join returns them in a varying order.
    if present:
        wide=wide.join(observations.select(keys+present),on=keys,validate='1:1',maintain_order='left')
    if scope_present:
        wide=wide.join(observations.select(keys+scope_present),on=keys,validate='1:1',maintain_order='left')
    temporary=outputs[1].with_suffix('.partial.parquet');wide.write_parquet(temporary,compression='zstd');replace_file(temporary,outputs[1])
    return dict(observations=wide.height,variables=values['variable'].n_unique(),rows=values.height,legacy_catalog=catalog)


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('source');p.add_argument('output')
    p.add_argument('--company',action='append');p.add_argument('--variable',action='append');p.add_argument('--start');p.add_argument('--end')
    p.add_argument('--definition-kind',action='append');p.add_argument('--tax-method',action='append');p.add_argument('--definition-id',action='append')
    p.add_argument('--policy',action='append')
    p.add_argument('--format',choices=['parquet','csv'],default='parquet');a=p.parse_args()
    destination=Path(a.output)
    if destination.resolve()==Path(a.source).resolve():raise ValueError('Saída não pode substituir a origem')
    frame=read_analytical(a.source,a.company,a.variable,a.start,a.end,a.definition_kind,a.tax_method,a.definition_id,a.policy)
    from marketdata.utils.files import atomic_write_bytes
    atomic_write_bytes(destination,export_bytes(frame,a.format));print(json.dumps(dict(rows=frame.height,companies=frame['company_id'].n_unique())))


if __name__=='__main__':main()
