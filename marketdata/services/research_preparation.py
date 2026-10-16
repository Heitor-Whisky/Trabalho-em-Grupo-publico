"""Prepare an isolated research dataset from complete, fingerprinted local partitions."""
import json
from pathlib import Path

import polars as pl

from marketdata.services.accounting_treatment import AccountingTreatment, price_policy
from marketdata.services.historical_identity import apply as apply_identity
from marketdata.services.reference_service import ReferenceService
from marketdata.sources.cvm.parser_statements import FinancialStatementsParser
from marketdata.utils.files import atomic_write_bytes, atomic_write_parquet, compute_file_sha256


def save(path, value):
    atomic_write_bytes(path, json.dumps(value, ensure_ascii=False, indent=2, default=str).encode('utf8'))


def table(root, name, df, csv=True):
    atomic_write_parquet(root / (name + '.parquet'), df)
    if not csv:  # Parquet only (csv_outputs of the estimation base, v11.4)
        return
    flat = df.with_columns([pl.col(c).map_elements(lambda x: json.dumps(x.to_list() if hasattr(x, 'to_list') else x, ensure_ascii=False, default=str), return_dtype=pl.String).alias(c) for c, t in df.schema.items() if t.is_nested()])
    atomic_write_bytes(root / (name + '.csv'), flat.write_csv().encode('utf-8-sig'))


class ResearchPreparation:
    def __init__(self, config_path):
        self.config_path = Path(config_path)
        self.cfg = json.loads(self.config_path.read_text(encoding='utf8'))
        self.root = Path(self.cfg['output']).resolve()
        self.source = Path(self.cfg['input_manifest']).resolve()
        if self.root == self.source.parent or self.source.parent in self.root.parents or self.root in self.source.parents:
            raise ValueError('A saída deve ser separada dos dados de origem')
        self.root.mkdir(parents=True, exist_ok=True)
        self.inputs = json.loads(self.source.read_text(encoding='utf8'))
        self.state_path = self.root / 'preparation_manifest.json'
        signature = compute_file_sha256(self.config_path) + compute_file_sha256(self.source)
        self.state = json.loads(self.state_path.read_text(encoding='utf8')) if self.state_path.exists() else {'signature': signature, 'partitions': {}}
        if self.state['signature'] != signature:
            raise ValueError('Configuração/fontes mudaram; use nova saída')
        self.code_hash = compute_file_sha256(Path(__file__)) + compute_file_sha256(Path(__file__).with_name('accounting_treatment.py')) + compute_file_sha256(Path(__file__).with_name('historical_identity.py'))
        self.recovery_hash = compute_file_sha256(Path(__file__).with_name('historical_identity.py')) + compute_file_sha256(Path(__file__).parents[1] / 'sources/cvm/parser_statements.py') + compute_file_sha256(Path(self.cfg['historical_identifiers'])) if self.cfg.get('historical_identifiers') else ''

    def execute(self):
        svc = ReferenceService()
        try:
            ref = svc.load(self.cfg['reference'], historical_path=self.cfg.get('historical_identifiers'))
        finally:
            svc.md.close()
        table(self.root, 'historical_identifiers', pl.DataFrame(ref.get('Identificadores_CVM', []), infer_schema_length=None))
        table(self.root, 'companies_reference', pl.DataFrame(ref['Empresas'], infer_schema_length=None))
        table(self.root, 'instruments_reference', pl.DataFrame(ref['Tickers'], infer_schema_length=None))
        recovered = {}
        for task in self.cfg.get('recovery_tasks', []):
            key = task['partition']
            source = self.inputs['files'][key]
            if self.inputs['partitions'].get('full:' + key, {}).get('status') != 'complete':
                raise ValueError('Recuperação exige partição completa: ' + key)
            if compute_file_sha256(Path(source['path'])) != source['sha256']:
                raise ValueError('Arquivo bruto alterado: ' + key)
            target = self.root / 'recovered_raw' / (key + '.parquet')
            fingerprint = source['sha256'] + json.dumps(task, sort_keys=True) + self.recovery_hash
            checkpoint = self.state.get('recovery', {}).get(key, {})
            if target.exists() and checkpoint.get('fingerprint') == fingerprint and compute_file_sha256(target) == checkpoint.get('sha256'):
                recovered[key] = target
                continue
            df = FinancialStatementsParser().parse(Path(source['path']), company_cvm_codes=task['cvm_codes'], start_reference_date=self.cfg['start'], end_reference_date=self.cfg['end'])
            df = apply_identity(df, ref).with_columns(pl.lit(key.split('_')[0].upper()).alias('document_type'), pl.lit(int(key.split('_')[1])).alias('source_archive_year'), pl.lit('all').alias('export_version_mode'))
            atomic_write_parquet(target, df)
            self.state.setdefault('recovery', {})[key] = {'fingerprint': fingerprint, 'sha256': compute_file_sha256(target), 'rows': len(df)}
            recovered[key] = target
            save(self.state_path, self.state)
            print('recovered', key, len(df), flush=True)
        coverage = []
        quality = []
        price_frames = []
        for key, part in self.inputs['partitions'].items():
            if not key.startswith('full:') or part.get('status') != 'complete':
                continue
            for raw_path, expected_hash in part['outputs'].items():
                path = Path(raw_path)
                if path.parent.name not in {'demonstracoes', 'cotacoes'}:
                    continue
                if compute_file_sha256(path) != expected_hash:
                    raise ValueError('Partição alterada: ' + raw_path)
                if path.parent.name == 'cotacoes':
                    prices = price_policy(pl.read_parquet(path), self.cfg['price_policy'])
                    prices = prices.filter(pl.col('date').is_between(pl.lit(self.cfg['start']), pl.lit(self.cfg['end'])))
                    out = self.root / 'price_candidates' / path.name
                    atomic_write_parquet(out, prices)
                    price_frames.append(out)
                    continue
                recovery = recovered.get(path.stem)
                fingerprint = expected_hash + (compute_file_sha256(recovery) if recovery else '') + self.code_hash
                result_paths = {k: self.root / k / path.name for k in ['canonical', 'lineage', 'restrictions']}
                done = self.state['partitions'].get(key, {})
                reuse = done.get('fingerprint') == fingerprint and all(p.exists() and compute_file_sha256(p) == done.get('hashes', {}).get(k) for k, p in result_paths.items())
                if not reuse:
                    df = pl.read_parquet(path)
                    if recovery:
                        old = pl.read_parquet(recovery)
                        # Recovered provenance must not already exist in the original partition.
                        provenance = ['source_sha256', 'source_csv', 'source_row']
                        old = old.join(df.select(provenance), on=provenance, how='anti')
                        df = pl.concat([df, old], how='diagonal_relaxed')
                    df = df.filter(pl.col('reference_date').is_between(pl.lit(self.cfg['start']), pl.lit(self.cfg['end'])))
                    result = AccountingTreatment().transform(df)
                    for k, p in result_paths.items():
                        atomic_write_parquet(p, result[k])
                    self.state['partitions'][key] = {'fingerprint': fingerprint, 'status': 'complete', 'raw_rows': len(df), 'canonical_rows': len(result['canonical']), 'hashes': {k: compute_file_sha256(p) for k, p in result_paths.items()}}
                    save(self.state_path, self.state)
                    del df, result
                canonical = pl.read_parquet(result_paths['canonical'])
                coverage.append(canonical.filter(pl.col('exercise_order') == 'ÚLTIMO').group_by('company_id', 'reference_date', 'document_type').agg(pl.len().alias('accounts_versions'), pl.col('filing_date').is_not_null().sum().alias('dated_accounts')))
                quality.append(canonical.group_by('company_id', 'quality_status').len())
                print('treated', path.stem, len(canonical), 'reused' if reuse else '', flush=True)
        periods = pl.concat(coverage).unique(subset=['company_id', 'reference_date', 'document_type'])
        table(self.root, 'original_document_coverage', periods)
        qual = pl.concat(quality).group_by('company_id', 'quality_status').agg(pl.col('len').sum())
        table(self.root, 'accounting_quality', qual)
        unresolved = pl.read_parquet(self.cfg['unassigned_quote_diagnostics'])
        candidates = set(unresolved.explode('candidate_companies', empty_as_null=True)['candidate_companies'].drop_nulls().to_list())
        excluded_identity = self.cfg.get('identity_review_exclusions', {})
        selections = []
        for c in ref['Empresas']:
            if not c['selected']:
                continue
            cid = c['internal_company_id']
            p = periods.filter(pl.col('company_id') == cid)
            years = {doc: sorted(p.filter(pl.col('document_type') == doc)['reference_date'].str.slice(0, 4).unique().to_list()) for doc in ['ITR', 'DFP']}
            history_ok = all(len(years[doc]) >= self.cfg['minimum_original_years'] for doc in years)
            pending_price = cid in candidates and self.cfg['exclude_unverified_price_boundaries']
            reason = []
            if not history_ok: reason.append('insufficient_original_history')
            if c['reconciliation_status'] != 'confirmed': reason.append('unresolved_company_identity')
            if pending_price: reason.append('unverified_price_interval_boundaries')
            if cid in excluded_identity: reason.append(excluded_identity[cid])
            q = qual.filter((pl.col('company_id') == cid) & (pl.col('quality_status') != 'available'))
            selections.append({'company_id': cid, 'external_company_id': c['external_company_id'], 'name': c.get('nome_empresarial'), 'itr_years': years['ITR'], 'dfp_years': years['DFP'], 'minimum_history_met': history_ok, 'company_identity': c['reconciliation_status'], 'instrument_identity': 'review_pending' if pending_price else 'curated_intervals_only', 'restricted_accounts_versions': int(q['len'].sum()), 'price_coverage': 'boundary_review' if pending_price else 'within_declared_intervals', 'dated_original_periods': p.filter(pl.col('dated_accounts') > 0).height, 'original_periods': len(p), 'disclosure_limit': 'filing_date_from_stored_CVM_metadata_not_reference_date; no_intraday_timestamp; no_missing_versions_reconstruction', 'included': not reason, 'reasons': reason})
        selection = pl.DataFrame(selections, infer_schema_length=None)
        table(self.root, 'selection', selection)
        table(self.root, 'included_companies', selection.filter(pl.col('included')))
        table(self.root, 'excluded_companies', selection.filter(~pl.col('included')))
        ids = selection.filter(pl.col('included'))['company_id'].to_list()
        released_financial, released_prices = 0, 0
        for key, entry in self.state['partitions'].items():
            name = key.split(':')[1] + '.parquet'
            df = pl.read_parquet(self.root / 'canonical' / name).filter(pl.col('company_id').is_in(ids))
            # Restricted observations stay visible with null analytical value and explicit reason.
            atomic_write_parquet(self.root / 'accounting_released' / name, df)
            released_financial += len(df)
        for p in price_frames:
            df = pl.read_parquet(p)
            company_column = 'reference_company_id' if 'reference_company_id' in df.columns else 'company_id'
            df = df.filter(pl.col(company_column).is_in(ids) & (pl.col('research_price_status') == 'eligible_category'))
            atomic_write_parquet(self.root / 'prices_released' / p.name, df)
            released_prices += len(df)
        table(self.root, 'unassigned_quote_restrictions', unresolved)
        self.state['summary'] = {'selected_input': len(selection), 'included': len(ids), 'excluded': len(selection)-len(ids), 'recovered_rows': sum(x['rows'] for x in self.state.get('recovery', {}).values()), 'raw_financial_rows': sum(x['raw_rows'] for x in self.state['partitions'].values()), 'canonical_rows': sum(x['canonical_rows'] for x in self.state['partitions'].values()), 'released_financial_rows': released_financial, 'released_price_rows': released_prices, 'minimum_history_met': selection['minimum_history_met'].sum()}
        self.state['version_mode'] = 'all'
        self.state['source_manifest_sha256'] = compute_file_sha256(self.source)
        save(self.state_path, self.state)
        print(self.state['summary'], flush=True)
        return self.state['summary']
