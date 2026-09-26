"""Read-only, partitioned audit of completed round-three artifacts; no downloads."""
import argparse
import hashlib
import io
import json
import zipfile
from decimal import Decimal
from pathlib import Path

import duckdb
import polars as pl

OLD = 'company_id reference_date document_type filing_version statement_type consolidated account_code start_date end_date exercise_order equity_column'.split()
EXTRA = 'document_id currency scale unit'.split()


def classify_group(group):
    refined = list(group.group_by(*(OLD + EXTRA)))
    conflicts = [g for _, g in refined if len({Decimal(v) if v is not None else None for v in g['value_original_text']}) > 1]
    metadata = any(g.select('account_name', 'fixed_account').unique().height > 1 for _, g in refined)
    status = 'conflito_real' if conflicts else 'dimensoes_legitimamente_distintas' if len(refined) > 1 else 'divergencia_metadados' if metadata else 'repeticao_identica'
    return status, len(refined), len(conflicts), metadata


def publish(root, name, rows):
    df = rows if isinstance(rows, pl.DataFrame) else pl.DataFrame(rows, infer_schema_length=None)
    df.write_parquet(root / (name + '.parquet'))
    nested = [c for c, t in df.schema.items() if t.is_nested()]
    if nested:
        df = df.with_columns([pl.col(c).map_elements(lambda x: json.dumps(x.to_list() if hasattr(x, 'to_list') else x, ensure_ascii=False, default=str), return_dtype=pl.String).alias(c) for c in nested])
    df.write_csv(root / (name + '.csv'))


def classify_quote(q, refs):
    same = [r for r in refs if r['ticker'] == q['ticker']]
    exact = [r for r in same if r['isin'] == q['isin'] and r['primeiro_pregao'] <= q['date'] <= r['ultimo_pregao']]
    candidates = exact or [r for r in same if r['isin'] == q['isin']]
    if len(exact) > 1:
        reason = 'associacao_ambigua'
    elif exact and not exact[0]['selected']:
        reason = 'instrumento_fora_selecao'
    elif exact:
        reason = 'correspondencia_exata_nao_atribuida'
    elif candidates:
        reason = 'data_fora_intervalo'
    elif any(r['primeiro_pregao'] <= q['date'] <= r['ultimo_pregao'] for r in same):
        reason = 'isin_divergente'
    else:
        reason = 'ocorrencia_historica_nao_contemplada'
    return reason, sorted({r['internal_company_id'] for r in candidates if r.get('internal_company_id')})


def audit(source, output):
    output.mkdir(parents=True, exist_ok=True)
    manifest = json.loads((source / 'manifest.json').read_text(encoding='utf8'))
    files = [Path(p) for k, v in manifest['partitions'].items() if k.startswith('full:') and v.get('status') == 'complete' for p in v['outputs']]
    refs = pl.read_parquet(source / 'full/instrumentos.parquet').to_dicts()
    previous = pl.read_parquet(source / 'full/duplicidades_contabeis_origem.parquet').with_row_index('audit_group_id')
    details = []
    con = duckdb.connect(config={'memory_limit': '1GB', 'threads': 2, 'temp_directory': str(output / 'tmp')})
    con.register('oldkeys', previous.select('audit_group_id', *OLD).to_arrow())
    condition = ' AND '.join(f's.{k} IS NOT DISTINCT FROM k.{k}' for k in OLD)
    for p in files:
        if p.parent.name != 'demonstracoes':
            continue
        con.from_parquet(str(p)).create_view('part', replace=True)
        rows = con.sql('SELECT k.audit_group_id,s.* FROM part s JOIN oldkeys k ON ' + condition).pl()
        if len(rows):
            details.append(rows.with_columns(pl.lit(str(p)).alias('audit_partition')))
    rows = pl.concat(details, how='diagonal_relaxed')
    groups = []
    for key, group in rows.group_by('audit_group_id', maintain_order=True):
        status, refined_count, conflict_count, metadata = classify_group(group)
        groups.append({'audit_group_id': key[0], 'classification': status, 'refined_groups': refined_count, 'conflicting_refined_groups': conflict_count, 'metadata_difference': metadata, 'rows': len(group), **{k: group[k][0] for k in OLD}})
    classified = pl.DataFrame(groups, infer_schema_length=None)
    publish(output, 'duplicidades_classificadas', classified)
    annotated = rows.join(classified.select('audit_group_id', 'classification'), on='audit_group_id')
    publish(output, 'duplicidades_linhagem', annotated)
    publish(output, 'conflitos_reais', annotated.filter(pl.col('classification') == 'conflito_real'))
    publish(output, 'diagnostico_32_grupos', annotated.filter(pl.col('audit_group_id').is_in(previous.filter(pl.col('value_conflict'))['audit_group_id'].to_list())))
    publish(output, 'impacto_contabil', classified.group_by('company_id', 'reference_date', 'statement_type', 'classification').len())
    outside = []
    distributions = []
    for p in files:
        if p.parent.name not in ('cotacoes', 'cotacoes_fora_intervalo'):
            continue
        df = pl.read_parquet(p)
        distributions.append(df.group_by('bdi_code', 'market_type_code').agg(pl.len().alias('records'), pl.col('volume').sum(), pl.col('trades_count').sum()).with_columns(pl.lit(p.stem).alias('partition'), pl.lit(p.parent.name).alias('scope')))
        if p.parent.name == 'cotacoes_fora_intervalo':
            for q in df.to_dicts():
                reason, candidates = classify_quote(q, refs)
                outside.append({**q, 'reason': reason, 'candidate_companies': candidates, 'candidate_basis': 'ticker_and_isin_only_no_assignment', 'year': int(q['date'][:4]), 'audit_partition': str(p)})
    outside = pl.DataFrame(outside, infer_schema_length=None)
    publish(output, 'cotacoes_classificadas', outside)
    publish(output, 'cotacoes_resumo', outside.group_by('reason', 'candidate_companies', 'ticker', 'isin', 'year', 'bdi_code', 'market_type_code').len())
    publish(output, 'distribuicao_bdi_mercado', pl.concat(distributions))
    # Read only one raw CSV member at a time, using all-text columns. Search both official identifiers.
    prio = []
    raw_conflicts = []
    conflict_rows = annotated.filter(pl.col('classification') == 'conflito_real')
    for k, f in manifest['files'].items():
        if not k.startswith(('itr_', 'dfp_')) or manifest['partitions'].get('full:' + k, {}).get('status') != 'complete':
            continue
        print('raw identity audit', k, flush=True)
        with zipfile.ZipFile(f['path']) as z:
            for member in z.namelist():
                if not member.endswith('.csv'):
                    continue
                content = z.read(member)
                try:
                    df = pl.read_csv(io.BytesIO(content), separator=';', encoding='latin1', infer_schema=False)
                except pl.exceptions.ComputeError:
                    lines = content.decode('latin1').splitlines()
                    width = len(lines[0].split(';'))
                    if any(len(line.split(';')) != width for line in lines if line):
                        raise ValueError('Invalid CSV width: ' + member)
                    df = pl.read_csv(io.BytesIO(content), separator=';', encoding='latin1', infer_schema=False, quote_char=None).with_columns(pl.all().str.strip_prefix('"').str.strip_suffix('"'))
                df = df.with_row_index('source_row', offset=2)
                expected_rows = conflict_rows.filter((pl.col('source_sha256') == f['sha256']) & (pl.col('source_csv') == member))
                if len(expected_rows):
                    for original in df.filter(pl.col('source_row').is_in(expected_rows['source_row'].to_list())).to_dicts():
                        expected = expected_rows.filter(pl.col('source_row') == original['source_row']).to_dicts()
                        for er in expected:
                            raw_conflicts.append({**original, 'audit_group_id': er['audit_group_id'], 'source_csv': member, 'source_path': f['path'], 'source_sha256': f['sha256'], 'extracted_value': er['value_original_text'], 'raw_value_matches': Decimal(original['VL_CONTA']) == Decimal(er['value_original_text'])})
                if 'CNPJ_CIA' not in df.columns:
                    continue
                match = pl.col('CNPJ_CIA').str.replace_all(r'\D', '') == '08926302000105'
                if 'CD_CVM' in df.columns:
                    match = match | (pl.col('CD_CVM').str.strip_chars_start('0') == '27740')
                for row in df.filter(match).to_dicts():
                    prio.append({**row, 'archive': k, 'source_csv': member, 'source_sha256': f['sha256'], 'source_path': f['path']})
    raw = pl.DataFrame(prio, infer_schema_length=None)
    publish(output, 'conflitos_verificacao_csv', raw_conflicts)
    publish(output, 'prio_forte_linhagem_bruta', raw)
    keys = [k for k in ['archive', 'CD_CVM', 'CNPJ_CIA', 'DENOM_CIA', 'DT_REFER', 'VERSAO', 'ORDEM_EXERC', 'DT_INI_EXERC', 'DT_FIM_EXERC', 'source_csv', 'source_sha256'] if k in raw.columns]
    publish(output, 'prio_forte_diagnostico', raw.group_by(keys).agg(pl.len().alias('records'), pl.col('source_row').min().alias('first_source_row')))
    eligibility = pl.read_parquet(source / 'full/elegibilidade_observada.parquet').to_dicts()
    for e in eligibility:
        c = classified.filter((pl.col('company_id') == e['company_id']) & pl.col('classification').is_in(['conflito_real', 'divergencia_metadados']))
        q = outside.filter(pl.col('candidate_companies').list.contains(e['company_id']))
        e.update(accounting_groups=len(c), affected_periods=sorted(c['reference_date'].unique().to_list()), possible_unassigned_quotes=len(q), proposed_status='historico_insuficiente' if e['proposal'] == 'below_minimum_observed' else 'revisao_pendente' if len(c) or len(q) else 'elegivel', evidence='eligibilidade_observada (round3); impacto_contabil; cotacoes_classificadas', selection_changed=False)
        if e['company_id'] == 'BR_CVM_027740':
            e['proposed_status'] = 'revisao_pendente'
            e['evidence'] += '; prio_forte_diagnostico: same CNPJ under CVM023493 omitted by current CVM filter; no historical merge applied'
    publish(output, 'elegibilidade_pendencias', eligibility)
    summary = {'duplicates': dict(classified.group_by('classification').len().iter_rows()), 'outside': dict(outside.group_by('reason').len().iter_rows()), 'eligibility': dict(pl.DataFrame(eligibility).group_by('proposed_status').len().iter_rows()), 'source_manifest_sha256': hashlib.sha256((source / 'manifest.json').read_bytes()).hexdigest(), 'selected_complete_outputs': [str(p) for p in files], 'old_key': OLD, 'added_dimensions': EXTRA}
    (output / 'summary.json').write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding='utf8')
    con.close()
    print(json.dumps(summary, ensure_ascii=False), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--source', type=Path, default=Path('data/research/round3'))
    parser.add_argument('--output', type=Path, default=Path('data/research/round4_audit'))
    args = parser.parse_args()
    if args.output.resolve() == args.source.resolve() or args.source.resolve() in args.output.resolve().parents:
        raise SystemExit('Audit output must be separate from round3')
    audit(args.source, args.output)
