"""Explicit external CVM aliases. Same legal identity never implies economic continuity."""
import hashlib
import json
from pathlib import Path

import polars as pl


def attach(reference, path=None):
    from marketdata.services.reference_service import identifier, iso_date
    rows = reference.get('Identificadores_CVM', [])
    if path:
        content = Path(path).read_bytes()
        payload = json.loads(content)
        rows = rows + payload['identifiers']
        reference['manifest']['historical_identifiers_sha256'] = hashlib.sha256(content).hexdigest()
    companies = {r['external_company_id']: r for r in reference['Empresas']}
    links = []
    for n, raw in enumerate(rows):
        r = dict(raw)
        external = r.get('company_id', r.get('external_company_id'))
        parent = companies.get(external)
        if not parent or not parent.get('internal_company_id'):
            raise ValueError(f'Identificadores_CVM linha {n+2}: companhia não resolvida')
        code, cnpj = identifier(r.get('codigo_cvm'), 6), identifier(r.get('cnpj_digits'), 14)
        status = r.get('status')
        if not code or not cnpj or not r.get('fonte') or status not in {'validated_identity', 'pending', 'rejected'}:
            raise ValueError('Vínculo histórico exige CVM, CNPJ, fonte e status válido')
        if cnpj != parent['cnpj_digits']:
            raise ValueError('Vínculo histórico não pode transferir dados para outro CNPJ')
        start, end = iso_date(r.get('valid_from')), iso_date(r.get('valid_to'))
        if start and end and start > end:
            raise ValueError('Vigência histórica invertida')
        if (start or end) and r.get('date_basis') != 'document_reference_date':
            raise ValueError('Limites devem documentar aplicabilidade à data de referência; validade cadastral não é DT_REFER')
        original = json.dumps(raw, sort_keys=True, ensure_ascii=False, default=str)
        r.update(external_company_id=external, internal_company_id=parent['internal_company_id'], codigo_cvm=code,
                 cnpj_digits=cnpj, valid_from=start, valid_to=end, status=status, selected=parent['selected'],
                 identity_link_id=hashlib.sha256(original.encode()).hexdigest(), original_json=original)
        links.append(r)
    # Different external entities must not claim the same official pair over overlapping periods.
    for i, a in enumerate(links):
        for b in links[:i]:
            if a['status'] == b['status'] == 'validated_identity' and a['codigo_cvm'] == b['codigo_cvm'] and a['cnpj_digits'] == b['cnpj_digits']:
                overlap = (a['valid_from'] or '') <= (b['valid_to'] or '9999') and (b['valid_from'] or '') <= (a['valid_to'] or '9999')
                if overlap and a['internal_company_id'] != b['internal_company_id']:
                    raise ValueError('Vínculos históricos contraditórios em período sobreposto')
    reference['Identificadores_CVM'] = list({r['identity_link_id']: r for r in links}.values())
    return reference


def bindings(reference):
    explicit = [r for r in reference.get('Identificadores_CVM', []) if r['selected'] and r['status'] == 'validated_identity']
    rows = list(explicit)
    for c in reference['Empresas']:
        if not c['selected'] or not c.get('internal_company_id') or not c.get('resolved_cvm_code'):
            continue
        if any(r['internal_company_id'] == c['internal_company_id'] and r['codigo_cvm'] == c['resolved_cvm_code'] for r in explicit):
            continue
        rows.append(dict(codigo_cvm=c['resolved_cvm_code'], cnpj_digits=c['cnpj_digits'], internal_company_id=c['internal_company_id'],
                         valid_from=None, valid_to=None, identity_link_id=c.get('reference_row_id', c['internal_company_id']), fonte='reference_current_official_identifiers'))
    return rows


def apply(df, reference):
    """Strict, one-to-one mapping with original source identifiers retained."""
    if df.is_empty():
        return df
    import duckdb
    rows = bindings(reference)
    with duckdb.connect() as con:
        con.register('raw', df.with_row_index('_identity_row').to_arrow())
        con.register('links', pl.DataFrame(rows, infer_schema_length=None).to_arrow())
        result = con.sql('''SELECT r.*, l.internal_company_id AS _target_company,
            l.identity_link_id, l.fonte AS identity_link_source,
            count(l.internal_company_id) OVER (PARTITION BY r._identity_row) AS _matches
            FROM raw r LEFT JOIN links l ON r.cd_cvm=l.codigo_cvm AND r.cnpj=l.cnpj_digits
            AND (l.valid_from IS NULL OR r.reference_date>=cast(l.valid_from AS VARCHAR))
            AND (l.valid_to IS NULL OR r.reference_date<=cast(l.valid_to AS VARCHAR))''').pl()
    if result.filter(pl.col('_matches') != 1).height:
        raise ValueError('Identidade histórica ausente/ambígua ou CVM/CNPJ fora da vigência; nenhuma associação silenciosa aplicada')
    return result.with_columns(pl.col('company_id').alias('source_company_id'), pl.col('cd_cvm').alias('source_cd_cvm'),
                               pl.col('_target_company').alias('company_id'), pl.lit(reference['manifest']['reference_id']).alias('identity_reference_id')).drop('_identity_row', '_matches', '_target_company')
