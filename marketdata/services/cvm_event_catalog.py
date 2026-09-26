"""CVM IPE evidence catalogue, not an automatic corporate-action interpreter.

Annual archives partition delivery year, not ex-date. Every version and raw field
is retained. An empty query never establishes absence of corporate actions.
"""
import csv
from datetime import date, datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import re
import time
from zipfile import ZipFile, BadZipFile

import httpx
from marketdata.utils.files import atomic_write_bytes

BASE = 'https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/IPE/DADOS/'
REQUIRED = {'Codigo_CVM', 'CNPJ_Companhia', 'Data_Referencia', 'Data_Entrega',
            'Protocolo_Entrega', 'Versao', 'Link_Download', 'Assunto', 'Categoria'}


def digits(value):
    return re.sub(r'\D', '', str(value))


def official_code(value):
    raw = str(value).strip()
    if not raw.isdigit():
        raise ValueError('Código CVM deve conter somente dígitos')
    return raw.lstrip('0') or '0'


def read_archive(path):
    """Validate CRC, schema and text identifiers without extracting ZIP paths."""
    with ZipFile(path) as archive:
        names = [n for n in archive.namelist() if n.lower().endswith('.csv')]
        if len(names) != 1:
            raise ValueError('IPE: esperado um CSV no ZIP')
        text = archive.read(names[0]).decode('latin1')
    reader = csv.DictReader(io.StringIO(text, newline=None), delimiter=';')
    if not REQUIRED.issubset(reader.fieldnames or []):
        raise ValueError('IPE: colunas obrigatórias ausentes')
    return list(reader)


def obtain_archive(year, cache, *, refresh=False, attempts=3, client=None):
    """Hash-addressed immutable responses; bounded retry and explicit refresh.

    Refreshed snapshots coexist. Offline callers should supply an archive to
    query_catalog directly. No authentication or alternative provider is used.
    """
    year = int(year)
    if year < 1900 or year > date.today().year:
        raise ValueError('Ano de entrega inválido')
    if not 1 <= attempts <= 5:
        raise ValueError('Tentativas devem estar entre 1 e 5')
    cache = Path(cache); cache.mkdir(parents=True, exist_ok=True)
    pointer = cache / f'ipe_{year}.json'
    if pointer.exists() and not refresh:
        meta = json.loads(pointer.read_text(encoding='utf8'))
        path = cache / (meta['sha256'] + '.zip')
        if hashlib.sha256(path.read_bytes()).hexdigest() != meta['sha256']:
            raise ValueError('Cache IPE com hash divergente; não reutilizado')
        read_archive(path)
        return path, meta | {'cache_reused': True}
    url = BASE + f'ipe_cia_aberta_{year}.zip'
    owned = client is None
    if owned:
        client = httpx.Client(timeout=httpx.Timeout(60, connect=20), follow_redirects=True)
    failures = []
    try:
        for attempt in range(attempts):
            try:
                response = client.get(url); response.raise_for_status()
                content = response.content
                rows = read_archive(io.BytesIO(content))
                digest = hashlib.sha256(content).hexdigest()
                path = cache / (digest + '.zip')
                if not path.exists():
                    atomic_write_bytes(path, content)
                meta = dict(url=url, sha256=digest, bytes=len(content), delivery_year=year,
                            queried_at=datetime.now(timezone.utc).isoformat(),
                            http_status=response.status_code, headers=dict(response.headers),
                            catalogue_rows=len(rows), attempts=attempt+1, failures=failures,
                            coverage_status='partial', collection_mode='automatic_cvm_ipe_catalog')
                encoded = json.dumps(meta, ensure_ascii=False, indent=2).encode('utf8')
                atomic_write_bytes(cache / f'{year}_{digest}.json', encoded)
                atomic_write_bytes(pointer, encoded)
                return path, meta | {'cache_reused': False}
            except (httpx.HTTPError, ValueError, OSError, EOFError, BadZipFile) as exc:
                failures.append({'attempt': attempt+1, 'error': str(exc)})
                if attempt+1 < attempts:
                    time.sleep(min(2**attempt, 4))
    finally:
        if owned:
            client.close()
    atomic_write_bytes(cache / f'ipe_{year}_failure.json', json.dumps(failures).encode('utf8'))
    raise RuntimeError(f'IPE indisponível após {attempts} tentativas: {failures[-1]}')


def query_catalog(path, codigo_cvm, *, cnpj=None, start=None, end=None,
                  date_field='Data_Entrega', source_url=None):
    """Filter an already acquired catalogue; no ticker/class association guessed."""
    if date_field not in ('Data_Entrega', 'Data_Referencia'):
        raise ValueError('Filtro temporal não é data ex: use entrega ou referência')
    start = date.fromisoformat(start) if start else None
    end = date.fromisoformat(end) if end else None
    if start and end and start > end:
        raise ValueError('Intervalo invertido')
    code = official_code(codigo_cvm)
    cnpj_key = digits(cnpj) if cnpj is not None else None
    if cnpj_key is not None and len(cnpj_key) != 14:
        raise ValueError('CNPJ deve preservar 14 dígitos')
    path = Path(path); digest = hashlib.sha256(path.read_bytes()).hexdigest()
    accepted, unresolved, seen = [], [], {}
    duplicates = 0
    for line, row in enumerate(read_archive(path), 2):
        if official_code(row['Codigo_CVM']) != code:
            continue
        base = dict(raw=row, source_row=line, source_sha256=digest,
                    source_archive=str(path), source_url=source_url,
                    collection_mode='automatic_cvm_ipe_catalog', coverage_status='partial')
        if cnpj_key and digits(row['CNPJ_Companhia']) != cnpj_key:
            unresolved.append(base | {'reason': 'official_identifier_conflict'}); continue
        try:
            when = date.fromisoformat(row[date_field][:10])
        except (ValueError, TypeError):
            unresolved.append(base | {'reason': 'unparseable_date'}); continue
        if (start and when < start) or (end and when > end):
            continue
        record_id = hashlib.sha256(json.dumps(row, sort_keys=True).encode()).hexdigest()
        if record_id in seen:
            seen[record_id]['source_rows'].append(line)
            duplicates += 1; continue
        accepted.append(base | dict(document_id=record_id, codigo_cvm_original=row['Codigo_CVM'],
            cnpj_original=row['CNPJ_Companhia'], protocol=row['Protocolo_Entrega'], version=row['Versao'],
            delivery_date=row['Data_Entrega'], reference_date=row['Data_Referencia'],
            document_url=row['Link_Download'], subject=row['Assunto'], category=row['Categoria'],
            association_status='company_only_instrument_scope_not_reviewed',
            status='document_requires_review', supersedes=None, source_rows=[line]))
        seen[record_id] = accepted[-1]
    identities = {}
    for row in accepted:
        identities.setdefault((row['protocol'], row['version']), []).append(row)
    for group in identities.values():
        if len(group) > 1:
            for row in group:
                row['status'] = 'metadata_conflict'
                unresolved.append(row | {'reason': 'same_protocol_version_different_payload'})
    return dict(documents=accepted, unresolved=unresolved, exact_duplicates=duplicates,
                parameters=dict(codigo_cvm=str(codigo_cvm), cnpj=cnpj, start=str(start) if start else None,
                                end=str(end) if end else None, date_field=date_field),
                coverage_status='partial', pagination='single_annual_bulk_archive_all_rows_read',
                limitation='Delivery-year archive; not an ex-date event census; no inferred cancellation or supersession')
