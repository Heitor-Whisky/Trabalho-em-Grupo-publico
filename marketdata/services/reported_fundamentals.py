"""Lossless reported-account projection; never reconstruct quarters or EBITDA.

Concept tags are discovery metadata, not authority to sum accounts or approve
the scope of D&A. Original columns and rows are preserved, including conflicts.
"""
import json
from datetime import date
from pathlib import Path
import polars as pl
from marketdata.utils.files import compute_file_sha256

DEFAULT_CATALOG = Path(__file__).parents[1] / 'resources' / 'reported_concepts_v1.json'


class ReportedFundamentals:
    def __init__(self, catalog=None):
        self.path = Path(catalog or DEFAULT_CATALOG)
        self.catalog = json.loads(self.path.read_text(encoding='utf8'))
        self.digest = compute_file_sha256(self.path)
        self.document_layouts = self.catalog.get('document_layouts', [])
        concepts = {r['concept'] for r in self.catalog['concepts']}
        seen_ids, seen_scopes = set(), set()
        for layout in self.document_layouts:
            required = {'layout_id', 'status', 'match', 'available_date', 'reviewed_at', 'source', 'mappings'}
            if required - layout.keys() or layout['layout_id'] in seen_ids:
                raise ValueError('Layout documental exige identificação única e metadados completos')
            seen_ids.add(layout['layout_id'])
            match = layout['match']
            if set(match) != {'company_id', 'document_key', 'consolidated'} or not isinstance(match['consolidated'], bool):
                raise ValueError('Layout exige companhia, documento/versionamento e escopo exatos')
            document = match['document_key'].split('|')
            if len(document) != 5 or document[0] != match['company_id'] or not document[3].isdigit():
                raise ValueError('Identidade ou versão do documento incompatível com o layout')
            window = layout.get('window', {})
            if set(window) - {'start_date', 'end_date'} or ('window' in layout and not window.get('end_date')):
                raise ValueError('Janela de layout exige data final exata e data inicial opcional')
            for field, value in window.items():
                if value is not None:
                    date.fromisoformat(value)
                elif field != 'start_date':
                    raise ValueError('Data final da janela não pode ser nula')
            if window.get('start_date') and window['start_date'] > window['end_date']:
                raise ValueError('Janela de layout invertida')
            base_scope = tuple(match[k] for k in ('company_id', 'document_key', 'consolidated'))
            scope = base_scope + (json.dumps(window, sort_keys=True),)
            if scope in seen_scopes:
                raise ValueError('Conflito de layouts para o mesmo documento e escopo')
            for previous in self.document_layouts[:len(seen_ids)-1]:
                if previous['match'] == match:
                    other = previous.get('window', {})
                    if not window or not other or (window['end_date'] == other['end_date'] and (
                        'start_date' not in window or 'start_date' not in other or window['start_date'] == other['start_date'])):
                        raise ValueError('Conflito de layouts com janelas sobrepostas')
            seen_scopes.add(scope)
            if layout['status'] not in {'validated', 'pending'}:
                raise ValueError('Situação do layout deve ser validated ou pending')
            date.fromisoformat(layout['available_date']); date.fromisoformat(layout['reviewed_at'])
            if layout['available_date'] > layout['reviewed_at']:
                raise ValueError('Disponibilidade documental posterior à revisão')
            source = layout['source']
            if any(not source.get(k) for k in ('uri', 'local_file', 'sha256', 'locator', 'availability_basis')):
                raise ValueError('Layout exige fonte preservada, hash, localização e disponibilidade')
            source_path = Path(source['local_file'])
            if not source_path.is_absolute() and not source_path.exists():
                source_path = self.path.parent / source_path
            if compute_file_sha256(source_path) != source['sha256']:
                raise ValueError('Hash da evidência do layout divergente')
            seen_accounts = set()
            for mapping in layout['mappings']:
                if not {'statement_type', 'account_code', 'concepts'} <= mapping.keys():
                    raise ValueError('Conta de layout exige demonstração, código textual e conceitos')
                if not isinstance(mapping['account_code'], str) or not isinstance(mapping['concepts'], list):
                    raise ValueError('Código deve permanecer textual e conceitos devem ser uma lista')
                if set(mapping['concepts']) - concepts or len(set(mapping['concepts'])) != len(mapping['concepts']):
                    raise ValueError('Conceito desconhecido ou duplicado no layout')
                account = (mapping['statement_type'], mapping['account_code'])
                if account in seen_accounts:
                    raise ValueError('Mapeamento conflitante da mesma conta no layout')
                seen_accounts.add(account)
                if 'account_names' in mapping and (not isinstance(mapping['account_names'], list) or not mapping['account_names']):
                    raise ValueError('Descrições aprovadas devem ser uma lista não vazia')

    def _apply_layouts(self, frame):
        if not self.document_layouts:
            return frame
        if {'company_id', 'document_key', 'consolidated'} - set(frame.columns):
            raise ValueError('Identidade exata ausente para aplicar layout documental')
        cutoff_field = 'knowledge_date' if 'knowledge_date' in frame.columns else 'filing_date' if 'filing_date' in frame.columns else None
        cutoff = pl.col(cutoff_field).cast(pl.String).str.slice(0, 10) if cutoff_field else pl.lit(None, dtype=pl.String)
        result = frame.with_columns(
            pl.col('reported_concepts').alias('reported_generic_concepts'),
            pl.lit(None, dtype=pl.String).alias('reported_layout_id'),
            pl.lit('generic_account_tags').alias('reported_layout_status'),
            pl.lit(None, dtype=pl.String).alias('reported_layout_source_json'),
            pl.lit(None, dtype=pl.String).alias('reported_layout_available_date'),
        )
        for layout in self.document_layouts:
            match = pl.lit(True)
            for field, expected in layout['match'].items():
                match &= pl.col(field) == expected
            for field, expected in layout.get('window', {}).items():
                if field not in result.columns:
                    raise ValueError('Dimensão de janela ausente para aplicar layout: ' + field)
                match &= pl.col(field).is_null() if expected is None else pl.col(field).cast(pl.String).str.slice(0, 10) == expected
            match = match.fill_null(False)
            known = (cutoff >= layout['available_date']).fill_null(False)
            approved = known & pl.lit(layout['status'] == 'validated')
            tags = []
            for mapping in layout['mappings']:
                account = (pl.col('statement_type') == mapping['statement_type']) & (pl.col('account_code') == mapping['account_code'])
                if mapping.get('account_names'):
                    account &= pl.col('account_name').is_in(mapping['account_names'])
                for concept in mapping['concepts']:
                    tags.append(pl.when(account.fill_null(False)).then(pl.lit(concept)).otherwise(None))
            mapped = pl.concat_list(tags).list.drop_nulls() if tags else pl.lit([], dtype=pl.List(pl.String))
            selected = pl.when(approved).then(mapped).otherwise(pl.lit([], dtype=pl.List(pl.String)))
            status = pl.when(~known).then(pl.lit('document_layout_evidence_not_available_at_cutoff')).when(
                pl.lit(layout['status'] != 'validated')).then(pl.lit('document_layout_pending_review')).when(
                mapped.list.len() == 0).then(pl.lit('unmapped_in_document_layout')).otherwise(pl.lit('document_layout_validated'))
            result = result.with_columns(
                pl.when(match).then(selected).otherwise(pl.col('reported_concepts')).alias('reported_concepts'),
                pl.when(match).then(pl.lit(layout['layout_id'])).otherwise(pl.col('reported_layout_id')).alias('reported_layout_id'),
                pl.when(match).then(status).otherwise(pl.col('reported_layout_status')).alias('reported_layout_status'),
                pl.when(match).then(pl.lit(json.dumps(layout['source'], ensure_ascii=False))).otherwise(pl.col('reported_layout_source_json')).alias('reported_layout_source_json'),
                pl.when(match).then(pl.lit(layout['available_date'])).otherwise(pl.col('reported_layout_available_date')).alias('reported_layout_available_date'),
            )
        return result

    def project(self, frame):
        if frame.is_empty():
            return frame
        required = {'statement_type', 'account_code', 'account_name', 'consolidated', 'end_date'}
        if required - set(frame.columns):
            raise ValueError('Colunas de contas reportadas ausentes: ' + ', '.join(sorted(required-set(frame.columns))))
        expressions = []
        for rule in self.catalog['concepts']:
            match = pl.col('statement_type').is_in(rule['statements'])
            if rule.get('code'):
                match &= pl.col('account_code') == rule['code']
            if rule.get('description_pattern'):
                match &= pl.col('account_name').str.contains(rule['description_pattern'])
            expressions.append(pl.when(match.fill_null(False)).then(pl.lit(rule['concept'])).otherwise(None))
        source = 'value' if 'value' in frame.columns else 'analytic_value'
        if source not in frame.columns:
            raise ValueError('Valor normalizado ausente; preserve a extração antes da projeção')
        own_status = pl.col('quality_status') if 'quality_status' in frame.columns else pl.lit('not_analytically_validated')
        status = pl.when(pl.col(source).is_null()).then(pl.lit('missing_or_restricted_value')).when(
            ~pl.col(source).cast(pl.Float64).is_finite()).then(pl.lit('non_finite_value')).otherwise(own_status)
        result = frame.with_columns(
            pl.concat_list(expressions).list.drop_nulls().alias('reported_concepts'),
            pl.when(own_status == 'documented_window_not_reported')
              .then(pl.lit('source_placeholder_not_reported_window'))
              .otherwise(pl.lit('directly_reported_account')).alias('reported_value_kind'),
            pl.lit(self.catalog['version']).alias('reported_catalog_version'),
            pl.lit(self.digest).alias('reported_catalog_sha256'),
            status.alias('reported_status'),
            pl.when(pl.col('statement_type').is_in(['BPA','BPP'])).then(pl.lit('position_at_end_date'))
              .otherwise(pl.lit('exact_reported_window_not_derived')).alias('reported_window_kind'),
            pl.when(pl.col('scale')=='MILHAO').then(pl.lit(1000000)).when(pl.col('scale')=='MIL').then(pl.lit(1000)).when(pl.col('scale')=='UNIDADE').then(pl.lit(1))
              .otherwise(None).alias('reported_scale_factor') if 'scale' in frame.columns else pl.lit(None).alias('reported_scale_factor'),
            pl.lit('Classificação para consulta; não autoriza soma, equivalência entre demonstrações ou uso no EBITDA. Ausência não é zero.').alias('reported_scope_warning'),
        )
        # Expose the exact source window independently of any TTM/quarter
        # derivation. A row can be both first-quarter and fiscal YTD; neither
        # label authorizes summing it with another reported window.
        start = (pl.col('start_date').cast(pl.String).str.to_date(strict=False)
                 if 'start_date' in frame.columns else pl.lit(None, dtype=pl.Date))
        end = pl.col('end_date').cast(pl.String).str.to_date(strict=False)
        position = pl.col('statement_type').is_in(['BPA','BPP'])
        last = end == end.dt.month_end()
        result = result.with_columns(
            position.alias('reported_is_position'),
            (~position & last & end.dt.month().is_in([3,6,9,12]) &
             (start == end.dt.truncate('1q'))).alias('reported_is_calendar_quarter'),
            (~position & (start == end.dt.truncate('1y'))).alias('reported_is_calendar_ytd'),
            (~position & (start.dt.offset_by('12mo') == end + pl.duration(days=1))).alias('reported_is_twelve_months'),
            pl.lit('Classificação da janela reportada; não converte exercício fiscal em trimestre civil e não deriva valores.').alias('reported_period_warning'),
        )
        return self._apply_layouts(result)

    def metadata(self):
        return {'version': self.catalog['version'], 'sha256': self.digest,
                'aggregation': 'none', 'scope_substitution': False, 'formulas': 'none',
                'concepts': self.catalog['concepts'], 'document_layouts': self.document_layouts,
                'document_layout_contract': 'Exact company/document-version/scope, cutoff-aware tags only; no values changed or unmapped rows removed'}

    def query(self, frame, *, regime='both', concepts=None):
        if regime not in {'both','consolidated','individual'}:
            raise ValueError('Escopo deve ser both, consolidated ou individual')
        if regime != 'both':
            frame = frame.filter(pl.col('consolidated') == (regime == 'consolidated'))
        result = self.project(frame)
        if concepts and result.height:
            result = result.filter(pl.col('reported_concepts').list.set_intersection(list(concepts)).list.len()>0)
        return result
