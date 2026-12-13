"""Regenerate every selected company from local canonical caches, without downloads."""
import argparse
import hashlib
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import polars as pl

from marketdata.services.quarterly_research import QuarterlyResearch, dump, save_table
from marketdata.services.advanced_research import AdvancedResearch
from marketdata.services.research_conventions import ResearchConventions
from marketdata.services.analytical_export import integrate_analytical
from marketdata.utils.code_identity import code_identity, without_run_settings
from marketdata.utils.files import compute_file_sha256, replace_file
from marketdata.utils.portavel import digest_portavel_arquivo

PORTABLE_CATALOGS = ('disclosed_values', 'disclosed_ebitda_judge', 'documentary_accounts', 'documentary_metadata_catalog')

ENGINES = {'basic': QuarterlyResearch, 'advanced': AdvancedResearch, 'conventions': ResearchConventions}
KEYS = ['company_id', 'reference_date', 'variable']
_SERVICES = {}


def _service(engine, config, preserve_source=None):
    """One service per process and stage configuration. Building one re-reads and re-hashes
    every rule catalog and its evidence files (seconds per company); a stage's services are
    interchangeable across companies (the serial path already shares one), except for the
    preserved legacy variants of the conventions engine, which are swapped per company."""
    key = (engine, str(config), compute_file_sha256(Path(config)))
    service = _SERVICES.get(key)
    if service is None:
        _SERVICES.clear()
        service = ENGINES[engine](config, preserve_source=preserve_source) if engine == 'conventions' else ENGINES[engine](config)
        _SERVICES[key] = service
    elif engine == 'conventions':
        service.load_preserved(preserve_source)
    return service


class _Records:
    """A company's records gathered as they come out of the engine, in frames of up to ``chunk`` rows or
    ``chunk_bytes`` of lineage text, so that a company's records are never all held as Python dicts at once.
    The frames, concatenated diagonally (``frame``) or aligned to that schema and written in turn
    (``_save_parts``), give the frame of ``pl.DataFrame(records, infer_schema_length=None)``, as the
    chunks of ``_frame_from_rows`` do. In the round of 09/12/2026 (rodada4) the current stage of the
    largest companies reached 4.2 to 4.9 GB per process (conference of memory, 10/12/2026)."""
    def __init__(self, chunk=4096, chunk_bytes=64 * 2**20):
        self.chunk, self.chunk_bytes, self.parts, self.rows, self.bytes = chunk, chunk_bytes, [], [], 0

    def extend(self, records):
        for r in records:
            self.rows.append(r)
            # the lineage text is most of a record: a large company holds about 100 KB of it per record
            self.bytes += len(r.get('calculation_json') or '')
            if len(self.rows) >= self.chunk or self.bytes >= self.chunk_bytes:
                self.parts.append(pl.DataFrame(self.rows, infer_schema_length=None))
                self.rows, self.bytes = [], 0

    def take(self):
        """The frames (the last one with the records still pending), handed over and released here."""
        if self.rows:
            self.parts.append(pl.DataFrame(self.rows, infer_schema_length=None))
            self.rows, self.bytes = [], 0
        parts, self.parts = self.parts, []
        return parts

    def frame(self):
        parts = self.take()
        if not parts:
            return pl.DataFrame([], infer_schema_length=None)
        return parts[0] if len(parts) == 1 else pl.concat(parts, how='diagonal_relaxed')


def _save_partition(destination, result, company):
    """The company's records (a list, or ``_Records``) as a parquet file, with bounded memory: the frame is built in
    chunks that release their Python records (same frame as ``pl.DataFrame(result,
    infer_schema_length=None)``) and written in row-group slices instead of by the polars
    writer, which holds several copies of a large lineage frame. Same rows, columns and dtypes."""
    from marketdata.services.analytical_contract import _frame_from_rows, _write_frames
    if isinstance(result, _Records):
        return _save_parts(destination, result.take(), company)
    frame = _frame_from_rows(result)
    if not frame.height or frame.select(KEYS).is_duplicated().any():
        raise ValueError('Invalid analytical partition: ' + company)
    dest = Path(destination); dest.parent.mkdir(parents=True, exist_ok=True)
    temporary = dest.with_suffix('.partial.parquet')
    rows = _write_frames([frame], temporary)
    del frame
    replace_file(temporary, dest)
    return rows


def _save_parts(destination, parts, company):
    """``_save_partition`` of the frames of ``_Records`` without concatenating them: each frame is aligned to the
    schema ``pl.concat(parts, how='diagonal_relaxed')`` would have (missing columns as nulls, the same order and
    dtypes) and written in turn, so the whole frame never exists next to its parts (the copy of the concat held
    one more partition at the write: memory conference of 10/12/2026). Same rows, columns and dtypes; the row
    groups follow the frames (``_write_frames`` gathers small ones up to 2,048 rows)."""
    from marketdata.services.analytical_contract import _write_frames
    if not parts:
        raise ValueError('Invalid analytical partition: ' + company)
    schema = (pl.concat([p.head(0) for p in parts], how='diagonal_relaxed') if len(parts) > 1 else parts[0]).schema
    keys = pl.concat([p.select(KEYS) for p in parts], how='vertical_relaxed')
    if keys.is_duplicated().any():
        raise ValueError('Invalid analytical partition: ' + company)
    del keys

    def aligned():
        for i in range(len(parts)):
            part, parts[i] = parts[i], None
            if part.schema != schema:
                missing = [pl.lit(None, dtype=dtype).alias(name) for name, dtype in schema.items() if name not in part.columns]
                part = part.with_columns(missing).select(list(schema)).cast(dict(schema))
            yield part
    dest = Path(destination); dest.parent.mkdir(parents=True, exist_ok=True)
    temporary = dest.with_suffix('.partial.parquet')
    rows = _write_frames(aligned(), temporary)
    replace_file(temporary, dest)
    return rows


class _TaskPeak:
    """Largest resident memory of this process while one task runs (sampled; the process peak only grows across tasks)."""
    def __init__(self, interval=0.2):
        self.interval, self.peak, self._stop = interval, 0, None

    def __enter__(self):
        import threading
        try:
            import psutil
            process = psutil.Process()
        except Exception:
            return self
        self._stop = threading.Event()
        def sample():
            while True:
                self.peak = max(self.peak, process.memory_info().rss)
                if self._stop.wait(self.interval):
                    break
        self._thread = threading.Thread(target=sample, daemon=True)
        self._thread.start()
        return self

    def __exit__(self, *exc):
        if self._stop is not None:
            self._stop.set()
            self._thread.join()

    @property
    def gb(self):
        return round(self.peak / 1e9, 2) if self._stop is not None else None


def _process_peak_gb():
    try:
        import psutil
        info = psutil.Process().memory_info()
        return round(getattr(info, 'peak_wset', info.rss) / 1e9, 2)
    except Exception:
        return None


def _company_partition(engine, config, accounts, documents, company, destination, stage_signature, preserve_source=None):
    import time
    started=time.perf_counter()
    service=_service(engine,config,preserve_source)
    with _TaskPeak() as peak:
        docs=pl.scan_parquet(documents).filter(pl.col('company_id')==company).collect().to_dicts()
        if not docs:raise ValueError('No document metadata for selected company '+company)
        rows=pl.scan_parquet(accounts).filter(pl.col('company_id')==company).collect().to_dicts()
        result=_Records()
        for obs in getattr(service, "select_observations", service.observations)(docs):result.extend(service.transform(rows,docs,obs))
        count=_save_partition(destination,result,company)
        del result,rows
    dest=Path(destination)
    # seconds and the peaks (this task; the process so far) are diagnostics, outside the stage signature.
    return company,{'signature':stage_signature,'hash':compute_file_sha256(dest),'rows':count,
                    'seconds':round(time.perf_counter()-started,1),'process_peak_gb':_process_peak_gb(),'task_peak_gb':peak.gb}


def _schedule(cfg, stage_name, accounts, pending):
    """Pending (company, destination) pairs heaviest first, their weights and the memory budget.

    Weight of a company: its task peak in a previous run (``memory_weights``: that run's regeneration folder, read from
    <folder>/<stage>/regeneration_checkpoints.json) or, when absent, ``memory_factor`` GB per million account rows of the
    stage. Without ``memory_budget_gb`` only the order changes (largest first, so the long companies do not end the stage
    alone); with it, a company starts only while the summed weights of the running ones fit. Neither changes any output,
    only the order in which companies complete."""
    counts = dict(pl.scan_parquet(accounts).group_by('company_id').len().collect().iter_rows())
    peaks = {}
    if cfg.get('memory_weights'):
        path = Path(cfg['memory_weights']) / stage_name / 'regeneration_checkpoints.json'
        if path.exists():
            peaks = {c: r['task_peak_gb'] for c, r in json.loads(path.read_text()).items() if r.get('task_peak_gb')}
    budget = cfg.get('memory_budget_gb')
    factor = cfg.get('memory_factor')
    if budget is not None and factor is None and not peaks:
        raise ValueError('memory_budget_gb requires memory_weights or memory_factor')
    weight = lambda company: peaks.get(company, float(factor or 0) * counts.get(company, 0) / 1e6)
    ordered = sorted(pending, key=lambda item: (-weight(item[0]), -counts.get(item[0], 0)))
    return ordered, [weight(c) for c, _ in ordered], (float(budget) if budget is not None else None)


def signature(payload):
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


def regenerate(config_path, policy_path=None, scope_policy_path=None):
    config_path = Path(config_path)
    cfg = json.loads(config_path.read_text(encoding='utf8'))
    if policy_path is not None:
        cfg['comparability_policy'] = str(policy_path)
    if scope_policy_path is not None:
        cfg['scope_policy'] = str(scope_policy_path)
    root = Path(cfg['output'])
    inputs = [Path(cfg['selection']), Path(cfg['documents']), config_path]
    if cfg.get('integration',{}).get('dependency_contract'):
        inputs.append(Path(cfg['integration']['dependency_contract']))
    if cfg.get('comparability_policy'):
        from marketdata.analytics.comparability_policy import ComparabilityPolicy
        ComparabilityPolicy.load(cfg['comparability_policy'])
        inputs.append(Path(cfg['comparability_policy']))
    if cfg.get('scope_policy'):
        from marketdata.analytics.scope_policy import ScopePolicy
        ScopePolicy.load(cfg['scope_policy'])
        inputs.append(Path(cfg['scope_policy']))
    for stage in cfg['stages']:
        inputs.extend([Path(stage['config']), Path(stage['accounts'])])
        settings = json.loads(Path(stage['config']).read_text(encoding='utf8'))
        from marketdata.services.quarterly_research import mapping_source_paths
        if settings.get('dictionary'):
            inputs.extend(mapping_source_paths(json.loads(Path(settings['dictionary']).read_text(encoding='utf8'))))
        inputs.extend(Path(settings[k]) for k in ['dictionary', 'accounting_breaks', 'account_controls', 'documentary_evidence', 'comparability_policy', 'scope_policy','disclosed_values','disclosed_ebitda_judge','documentary_accounts','documentary_metadata_catalog'] if settings.get(k))
        if settings.get('documentary_metadata_catalog'):
            from marketdata.services.documentary_metadata import DocumentaryMetadata
            inputs.extend(DocumentaryMetadata(settings['documentary_metadata_catalog']).source_paths)
        if settings.get('documentary_accounts'):
            from marketdata.services.documentary_accounts import DocumentaryAccounts
            inputs.extend(DocumentaryAccounts(settings['documentary_accounts']).source_paths)
        if settings.get('disclosed_values'):
            from marketdata.analytics.disclosed_values import DisclosedValues
            inputs.extend(DisclosedValues.load(settings['disclosed_values']).source_paths)
        if settings.get('disclosed_ebitda_judge'):
            from marketdata.analytics.disclosed_values import DisclosedValues
            inputs.extend(DisclosedValues.load(settings['disclosed_ebitda_judge']).source_paths)
    if any(p.resolve() == root.resolve() or root.resolve() in p.resolve().parents for p in inputs if p != config_path):
        raise ValueError('Output must be separate from frozen inputs')
    root.mkdir(parents=True, exist_ok=True)
    # a documentary catalog enters by its identity without source.local_file (finding 8 of the audit of 08/12/2026): its sources are inputs
    # of their own, by sha256, and the path of each PDF on this machine does not change the run
    catalogs = {str(Path(settings[k])) for stage in cfg['stages'] for settings in [json.loads(Path(stage['config']).read_text(encoding='utf8'))]
                for k in PORTABLE_CATALOGS if settings.get(k)}
    hashes = {str(p): ('portable:' + digest_portavel_arquivo(p) if str(p) in catalogs else compute_file_sha256(p)) for p in inputs}
    selection = pl.read_parquet(cfg['selection'])
    if selection['company_id'].null_count() or selection['company_id'].is_duplicated().any():
        raise ValueError('Selection requires unique, non-null company identifiers')
    selected = sorted(selection['company_id'].to_list())
    documents = pl.read_parquet(cfg['documents']).partition_by('company_id', as_dict=True)
    # code: import closure of this module, independent of the working directory; workers and memory budget do not change results
    code = code_identity('marketdata.services.derived_regeneration')
    run_id = signature({'config': without_run_settings(cfg), 'inputs': hashes, 'code': code})
    identity_path = root / 'execution_identity.json'
    if identity_path.exists() and json.loads(identity_path.read_text())['run_id'] != run_id:
        raise ValueError('Execution inputs/code changed; choose a new output directory')
    dump(identity_path, {'run_id': run_id, 'inputs': hashes, 'code': code, 'config': cfg})
    finished = {}
    summaries = []
    for stage in cfg['stages']:
        name = stage['name']
        settings = json.loads(Path(stage['config']).read_text(encoding='utf8'))
        settings['output'] = str(root / name)
        if cfg.get('comparability_policy'):
            settings['comparability_policy'] = cfg['comparability_policy']
        if cfg.get('scope_policy'):
            settings['scope_policy'] = cfg['scope_policy']
        if cfg.get('deferred_knowledge'):
            settings['deferred_knowledge'] = cfg['deferred_knowledge']
        if cfg.get('observation_start'):
            settings['observation_start'] = cfg['observation_start']
        for key in ('vintage_mode', 'snapshot_cutoff', 'restated_start'):
            if cfg.get(key):
                settings[key] = cfg[key]
        if settings.get('preserve_variables'):
            dependency = stage.get('preserve_stage')
            if dependency not in finished:
                raise ValueError('Preserved variants require a freshly regenerated preceding stage')
            settings['preserve_from'] = str(finished[dependency])
        else:
            settings.pop('preserve_from', None)
        active_config = root / (name + '_config.json')
        dump(active_config, settings)
        workers=int(cfg.get('workers',1))
        if not 1<=workers<=8:raise ValueError('workers must be between 1 and 8')
        scoped_preservation=stage['engine']=='conventions' and bool(settings.get('preserve_variables'))
        service = ENGINES[stage['engine']](active_config) if workers==1 and not scoped_preservation else None
        stage_signature = signature({'run': run_id, 'stage': stage, 'config': settings,
            'preserved_hash': compute_file_sha256(Path(settings['preserve_from'])) if settings.get('preserve_from') else None})
        accounts = pl.read_parquet(stage['accounts']).filter(pl.col('company_id').is_in(selected)).partition_by('company_id', as_dict=True) if workers==1 else {}
        checkpoint = root / name / 'regeneration_checkpoints.json'
        state = json.loads(checkpoint.read_text()) if checkpoint.exists() else {}
        reused = 0
        pending=[]
        for n, company in enumerate(selected, 1):
            dest = root / name / 'companies' / (company + '.parquet')
            previous = state.get(company, {})
            if previous.get('signature') == stage_signature and dest.exists() and previous.get('hash') == compute_file_sha256(dest):
                reused += 1
                continue
            if workers>1:
                pending.append((company,dest))
                continue
            if (company,) not in documents:
                raise ValueError(f'No document metadata for selected company {company}')
            docs = documents[(company,)].to_dicts()
            rows = accounts.get((company,), pl.DataFrame()).to_dicts()
            if scoped_preservation:
                service=_service(stage['engine'],active_config,root/stage['preserve_stage']/'companies'/(company+'.parquet'))
            result = _Records()
            for obs in getattr(service, "select_observations", service.observations)(docs):
                result.extend(service.transform(rows, docs, obs))
            count = _save_partition(dest, result, company)
            state[company] = {'signature': stage_signature, 'hash': compute_file_sha256(dest), 'rows': count}
            dump(checkpoint, state)
            if n % 10 == 0 or n == len(selected):
                print(name, n, '/', len(selected), flush=True)
        if pending:
            from marketdata.services.bounded_pool import run_bounded
            pending,weights,budget=_schedule(cfg,name,stage['accounts'],pending)
            tasks=[(stage['engine'],active_config,stage['accounts'],cfg['documents'],company,str(dest),stage_signature,
                    str(root/stage['preserve_stage']/'companies'/(company+'.parquet')) if settings.get('preserve_variables') else None) for company,dest in pending]
            with ProcessPoolExecutor(max_workers=workers) as executor:
                for n,(_,(company,receipt)) in enumerate(run_bounded(executor,_company_partition,tasks,weights,budget),1):
                    state[company]=receipt;dump(checkpoint,state)
                    print(name,n+reused,'/',len(selected),company,flush=True)
        dest = root / name / 'full_fundamentals.parquet'
        # Lazy concatenation avoids holding all detailed lineage in RAM.
        scans = [pl.scan_parquet(root / name / 'companies' / (c + '.parquet')) for c in selected]
        tmp = dest.with_suffix('.partial.parquet')
        pl.concat(scans, how='diagonal_relaxed').sink_parquet(tmp, compression='zstd',
            row_group_size=2048, data_page_size=1024*1024)
        replace_file(tmp, dest)
        finished[name] = dest
        summaries.append({'stage': name, 'companies': len(selected), 'reused': reused,
            'recomputed': len(selected) - reused, 'sha256': compute_file_sha256(dest)})
        del accounts
    integration = cfg['integration']
    # v12 (integration.company_partitions_input): the contract pass reads each company's stage files, without an intermediate long file.
    sources = ({'current': root / integration['current'] / 'companies',
                **{label: root / name / 'companies' for label, name in integration['additional'].items()}}
               if integration.get('company_partitions_input') else None)
    result = integrate_analytical(finished[integration['current']],
        {label: finished[name] for label, name in integration['additional'].items()},
        root / 'analytical_long.parquet', root / 'analytical_wide.parquet', integration.get('dependency_contract'),
        workers=int(integration.get('workers', 1)), executor=ProcessPoolExecutor,
        memory_budget_gb=integration.get('memory_budget_gb'), memory_factor=float(integration.get('memory_factor', 3.0)),
        company_sources=sources)
    for p, h in hashes.items():
        if (('portable:' + digest_portavel_arquivo(Path(p))) if h.startswith('portable:') else compute_file_sha256(Path(p))) != h:
            raise ValueError(f'Frozen input changed during execution: {p}')
    for p, h in code_identity('marketdata.services.derived_regeneration').items():
        if code.get(p) != h:
            raise ValueError(f'Code changed during execution: {p}; choose a fresh signed run')
    manifest = {'run_id': run_id, 'inputs': hashes, 'code': code, 'stages': summaries,
        'integration': result, 'selection_count': len(selected), 'downloads': False, 'old_indicator_fallback': False}
    dump(root / 'regeneration_manifest.json', manifest)
    print(json.dumps({'stages': summaries, 'integration': {k:v for k,v in result.items() if k != 'legacy_catalog'}}), flush=True)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('config', type=Path)
    parser.add_argument('--policy', type=Path, help='Explicit external comparability policy for every stage')
    parser.add_argument('--scope-policy', type=Path, help='Explicit versioned scope inheritance policy for every stage')
    args = parser.parse_args()
    regenerate(args.config, args.policy, args.scope_policy)


if __name__ == '__main__':
    main()
