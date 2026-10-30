"""Read-only external universes, official-ID reconciliation and scoped local extraction.

Imports are immutable, content-addressed snapshots in memory. No current generation
or source registry is overwritten. Event instructions never authorize automatic seams.
"""

from collections import Counter, defaultdict
from datetime import date, datetime, timezone
import hashlib
import io
import json
from pathlib import Path
import re

import openpyxl
import polars as pl

from marketdata.api import MarketData
from marketdata.utils.duckdb_results import to_polars
from marketdata.utils.files import find_source_files


def boolean(value):
    if value is None or value == "":
        return False
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text in {"true", "1", "sim", "verdadeiro"}:
        return True
    if text in {"false", "0", "não", "nao", "falso"}:
        return False
    raise ValueError(f"Booleano inválido: {value!r}")


def identifier(value, width=None):
    if value is None or value == "":
        return None
    if isinstance(value, bool) or isinstance(value, float):
        raise ValueError("Identificador deve ser texto ou inteiro exato")
    text = str(value).strip()
    if width:
        digits = re.sub(r"[./\-\s]", "", text)
        if not digits.isdigit() or len(digits) > width:
            raise ValueError(f"Identificador oficial inválido: {text!r}")
        return digits.zfill(width)
    return text or None


def iso_date(value):
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    text = str(value).strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            return datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            pass
    raise ValueError(f"Data inválida: {value!r}; use ISO ou DD/MM/AAAA")


def identifiers(value):
    if value is None or value == "":
        return []
    return list(dict.fromkeys(x.strip() for x in re.split(r"[,;|\n]", str(value)) if x.strip()))


def frame(rows):
    return pl.DataFrame(rows, infer_schema_length=None) if rows else pl.DataFrame({"reference_id": pl.Series([], dtype=pl.String)})


class ReferenceService:
    def __init__(self, market_data=None):
        self.md = market_data or MarketData()

    def load(self, path, selection_column="incluir_amostra_principal", historical_path=None, raw_manifest_path=None):
        path = Path(path).expanduser().resolve()
        if path.suffix.lower() != ".xlsx":
            raise ValueError("A referência deve ser um arquivo XLSX")
        content = path.read_bytes()
        reference_id = hashlib.sha256(content).hexdigest()
        imported_at = datetime.now(timezone.utc).isoformat()
        from zipfile import BadZipFile
        try:
            wb = openpyxl.load_workbook(io.BytesIO(content), read_only=True, data_only=False)
        except (BadZipFile, openpyxl.utils.exceptions.InvalidFileException) as exc:
            raise ValueError("Arquivo XLSX inválido ou corrompido") from exc
        tables = {}
        required = {"Empresas": {"company_id", selection_column},
                    "Tickers": {"company_id", "ticker", "primeiro_pregao", "ultimo_pregao", selection_column},
                    "Eventos": {"event_id"}}
        optional = {"Vinculos_Eventos": {"event_id", "papel", "company_id", "ticker", "isin", "primeiro_pregao", "ultimo_pregao", "regra_no_evento", "fator_acoes", "fonte_id"},
                    "Dicionario": {"aba", "campo", "tipo", "descricao", "uso_programa"},
                    "Revisao": {"registro", "alteracao", "valor_anterior", "valor_revisado", "fonte_id"},
                    "Fontes": {"fonte"},
                    "Identificadores_CVM": {"company_id", "codigo_cvm", "cnpj_digits", "fonte", "status"}}
        required.update({k:v for k,v in optional.items() if k in wb.sheetnames})
        try:
            for sheet, columns in required.items():
                if sheet not in wb.sheetnames:
                    raise ValueError(f"Aba obrigatória ausente: {sheet}")
                iterator = wb[sheet].iter_rows(values_only=True)
                headers = list(next(iterator, ()))
                if len(headers) != len(set(headers)):
                    raise ValueError(f"{sheet}: cabeçalhos duplicados")
                missing = columns - set(headers)
                if sheet == "Empresas" and not {"codigo_cvm", "cnpj_digits", "cnpj"} & set(headers):
                    missing.add("codigo_cvm ou cnpj_digits ou cnpj")
                if missing:
                    raise ValueError(f"{sheet}: colunas obrigatórias ausentes: {', '.join(sorted(missing))}")
                rows, seen = [], set()
                for number, values in enumerate(iterator, 2):
                    if not any(v is not None for v in values):
                        continue
                    raw = dict(zip(headers, values))
                    if any(isinstance(v, str) and v.startswith("=") for v in values):
                        raise ValueError(f"{sheet} linha {number}: fórmulas não são aceitas como referência")
                    original = json.dumps(raw, ensure_ascii=False, default=str, sort_keys=True)
                    if original in seen and sheet not in {"Tickers", "Vinculos_Eventos"}:
                        continue
                    seen.add(original)
                    r = {k: (v.isoformat() if isinstance(v, (date, datetime)) else v) for k, v in raw.items() if k}
                    try:
                        for key, width in (("codigo_cvm", 6), ("cnpj_digits", 14)):
                            if key in r:
                                r[key] = identifier(raw[key], width)
                        if "company_id" in r:
                            r["external_company_id"] = identifier(r.pop("company_id"))
                            if not r["external_company_id"]:
                                raise ValueError("company_id vazio")
                        if sheet in {"Empresas", "Tickers"}:
                            r["selected"] = boolean(raw[selection_column])
                            r["selection_requested"] = r["selected"]
                        elif sheet in {"Eventos", "Vinculos_Eventos"}:
                            r["event_id"] = identifier(r.get("event_id"))
                            if not r["event_id"]:
                                raise ValueError("event_id vazio")
                            for k in list(r):
                                if k.startswith(("company_ids_", "tickers_")):
                                    r[k] = identifiers(r[k])
                                elif k.startswith("emendar_") or k == "quebra_contabil":
                                    r[k] = boolean(r[k])
                        for k in ("primeiro_pregao", "ultimo_pregao", "data_referencia_b3", "ultimo_pregao_predecessor", "primeiro_pregao_sucessor"):
                            if k in r:
                                r[k] = iso_date(raw[k])
                        if sheet in {"Tickers", "Vinculos_Eventos"}:
                            r["ticker"] = (identifier(r["ticker"]) or "").upper()
                            if not r["ticker"]:
                                raise ValueError("ticker vazio")
                            r["isin"] = (identifier(r.get("isin")) or "").upper() or None
                        if sheet == "Empresas":
                            formatted_cnpj = identifier(raw.get("cnpj"), 14)
                            if not r.get("cnpj_digits"):
                                r["cnpj_digits"] = formatted_cnpj
                            r["cnpj_field_conflict"] = bool(formatted_cnpj and r.get("cnpj_digits") and formatted_cnpj != r["cnpj_digits"])
                        r.update(reference_id=reference_id, imported_at=imported_at, source_file=str(path),
                                 source_sheet=sheet, source_row=number, original_json=original)
                        r["reference_row_id"] = hashlib.sha256((sheet + original).encode()).hexdigest()
                        # Identical physical occurrences must remain detectable as
                        # ambiguous composite keys, not silently deduplicated.
                        if any(x["reference_row_id"] == r["reference_row_id"] for x in rows):
                            r["reference_row_id"] += f"_row{number}"
                    except ValueError as exc:
                        raise ValueError(f"{sheet} linha {number}: {exc}") from exc
                    rows.append(r)
                tables[sheet] = rows
        finally:
            wb.close()
        for sheet in optional:
            tables.setdefault(sheet, [])
        tables["manifest"] = {"reference_id": reference_id, "source_file": str(path), "imported_at": imported_at,
                              "selection": f"{selection_column}=TRUE", "reference_version": reference_id,
                              "automatic_seams": False, "imported_counts": {k:len(v) for k,v in tables.items()}}
        from marketdata.services.historical_identity import attach
        result = attach(self.reconcile(tables), historical_path)
        if raw_manifest_path:
            content = Path(raw_manifest_path).read_bytes()
            raw_manifest = json.loads(content)
            result['local_raw_files'] = [v for k, v in raw_manifest['files'].items() if v.get('local_status') == 'valid' and raw_manifest['partitions'].get('full:' + k, {}).get('status') == 'complete']
            result['manifest']['local_raw_manifest_sha256'] = hashlib.sha256(content).hexdigest()
        return result

    def reconcile(self, tables):
        cfg = self.md.config
        def local(name):
            p = cfg.storage.silver_dir / (name + ".parquet")
            return pl.read_parquet(p).to_dicts() if p.exists() else []
        registry, aliases = local("companies"), local("securities")
        tables["registry_company_ids"] = sorted({a["company_id"] for a in aliases if a.get("company_id")})
        cvm, cnpj = defaultdict(set), defaultdict(set)
        for r in registry:
            cvm[r.get("cd_cvm")].add(r["company_id"])
            cnpj[r.get("cnpj")].add(r["company_id"])
        companies, instruments, events, issues = tables["Empresas"], tables["Tickers"], tables["Eventos"], []
        external = defaultdict(list)
        def issue(row, reason, status="conflict"):
            if row.get("reconciliation_status") != "conflict":
                row["reconciliation_status"] = status
            row["reconciliation_note"] = "; ".join(filter(None, [row.get("reconciliation_note"), reason]))
            issues.append({"reference_id": row["reference_id"], "reference_row_id": row["reference_row_id"],
                           "source_sheet": row["source_sheet"], "source_row": row["source_row"],
                           "external_company_id": row.get("external_company_id"), "ticker": row.get("ticker"),
                           "event_id": row.get("event_id"), "selected": row.get("selected", False),
                           "status": status, "reason": reason})
        for r in companies:
            external[r["external_company_id"]].append(r)
            a = cvm[r["codigo_cvm"]] if r.get("codigo_cvm") else set()
            b = cnpj[r["cnpj_digits"]] if r.get("cnpj_digits") else set()
            r.update(internal_company_id=None, resolved_cvm_code=None, reconciliation_rule="official_identifiers", reconciliation_note="")
            if r.get("cnpj_field_conflict"):
                issue(r, "cnpj e cnpj_digits contraditórios na referência")
            elif a and b and not a & b:
                issue(r, "CVM e CNPJ apontam para entidades distintas")
            elif len(a & b if a and b else a or b) == 1:
                r["internal_company_id"] = next(iter(a & b if a and b else a or b))
                r["reconciliation_status"] = "confirmed"
                matched = next(x for x in registry if x["company_id"] == r["internal_company_id"])
                r["resolved_cvm_code"] = matched.get("cd_cvm")
                if any(r.get(k) and matched.get(local_key) and r[k] != matched[local_key]
                       for k, local_key in (("codigo_cvm", "cd_cvm"), ("cnpj_digits", "cnpj"))):
                    r["internal_company_id"] = None
                    r["resolved_cvm_code"] = None
                    issue(r, "Identificador oficial fornecido diverge do registro encontrado")
            else:
                issue(r, "Identificadores oficiais ausentes ou ambíguos no cadastro", "unresolved")
        for group in external.values():
            if len(group) > 1:
                for r in group:
                    r["internal_company_id"] = None
                    issue(r, "Identificador externo duplicado com conteúdo divergente")
        by_ticker = defaultdict(list)
        for r in instruments:
            parents = external[r["external_company_id"]]
            parent = parents[0] if len(parents) == 1 else None
            r.update(internal_company_id=parent.get("internal_company_id") if parent else None,
                     reconciliation_rule="official_company+ticker+isin+observed_interval", reconciliation_note="",
                     existing_registry_match=False, local_quote_rows=0)
            r["selected"] = bool(r["selected"] and (parent["selected"] if parent else True))
            start, end = r["primeiro_pregao"], r["ultimo_pregao"]
            if not parent or not r["internal_company_id"]:
                issue(r, "Companhia externa não resolvida", "unresolved")
            elif any(r.get(k) and r[k] != parent.get(k) for k in ("codigo_cvm", "cnpj_digits")):
                issue(r, "Identificadores da aba Tickers divergem de Empresas")
            elif not start or not end or start > end:
                issue(r, "Intervalo observado ausente ou invertido")
            else:
                matches = [a for a in aliases if a["ticker"] == r["ticker"] and a.get("company_id") == r["internal_company_id"]]
                compatible = [a for a in matches if not a.get("isin") or not r.get("isin") or a["isin"] == r["isin"]]
                r["existing_registry_match"] = bool(compatible)
                r["reconciliation_status"] = "historical_complement"
                if compatible:
                    same = any(a.get("start_date") == start and a.get("end_date") == end for a in compatible)
                    r["reconciliation_status"] = "confirmed" if same else "definition_difference"
                    r["reconciliation_note"] = "Pregões observados e validade cadastral têm definições distintas" if not same else ""
                r["registry_evidence_json"] = json.dumps(matches, default=str, ensure_ascii=False)
                if matches and not compatible and any(a.get("isin") and r.get("isin") and
                        (not a.get("start_date") or a["start_date"] <= end) and
                        (not a.get("end_date") or a["end_date"] >= start) for a in matches):
                    issue(r, "ISIN da referência diverge do cadastro em intervalo sobreposto")
                opposing = [a for a in aliases if a["ticker"] == r["ticker"] and a.get("company_id")
                            and a["company_id"] != r["internal_company_id"]
                            and (not a.get("start_date") or a["start_date"] <= end)
                            and (not a.get("end_date") or a["end_date"] >= start)]
                if opposing:
                    issue(r, "Cadastro interno atribui o ticker a outra companhia em intervalo sobreposto")
                    r["registry_evidence_json"] = json.dumps(matches + opposing, default=str, ensure_ascii=False)
            by_ticker[r["ticker"]].append(r)
        # Different identities may reuse a ticker only over disjoint observed intervals.
        for group in by_ticker.values():
            for i, a in enumerate(group):
                for b in group[i + 1:]:
                    if all(r.get(k) for r in (a,b) for k in ("primeiro_pregao", "ultimo_pregao")) and max(a["primeiro_pregao"],b["primeiro_pregao"]) <= min(a["ultimo_pregao"],b["ultimo_pregao"]):
                        if a["external_company_id"] != b["external_company_id"] or (a.get("isin") and b.get("isin") and a["isin"] != b["isin"]):
                            issue(a, "Ticker sobreposto com companhia ou ISIN diferente")
                            issue(b, "Ticker sobreposto com companhia ou ISIN diferente")
        self._reconcile_events(tables, external, by_ticker, issue)
        tables["reconciliation"] = issues
        tables["manifest"]["implementation_sha256"] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
        return tables

    def _reconcile_events(self, tables, external, by_ticker, issue):
        """Validate explicit occurrences; accounting breaks never change legal IDs."""
        key_fields = ("external_company_id", "ticker", "isin", "primeiro_pregao", "ultimo_pregao")
        occurrences, event_ids = defaultdict(list), defaultdict(list)
        for row in tables["Tickers"]:
            occurrences[tuple(row.get(k) for k in key_fields)].append(row)
        for event in tables["Eventos"]:
            event_ids[event["event_id"]].append(event)
            event.update(reconciliation_status="unresolved", reconciliation_note="",
                         reconciliation_rule="explicit_occurrence_or_unverified_legacy",
                         instrument_reference_ids=[], explicit_link_ids=[])
        for group in event_ids.values():
            if len(group) > 1:
                for event in group:
                    issue(event, "event_id duplicado: linhas " + str([x["source_row"] for x in group]))
        links_by_event, link_groups = defaultdict(list), defaultdict(list)
        for link in tables["Vinculos_Eventos"]:
            links_by_event[link["event_id"]].append(link)
            link.update(reconciliation_status="confirmed", reconciliation_note="",
                        reconciliation_rule="composite_occurrence+event_role+temporal_rule",
                        instrument_reference_id=None, event_reference_id=None, internal_company_id=None)
            link["papel"] = str(link.get("papel") or "").strip().lower()
            link["regra_no_evento"] = str(link.get("regra_no_evento") or "").strip().lower()
            link["source_ids"] = identifiers(link.get("fonte_id"))
            matches = occurrences[tuple(link.get(k) for k in key_fields)]
            event_matches = event_ids[link["event_id"]]
            link["selected"] = any(x["selected"] for x in matches)
            context = f"Vinculos_Eventos linha {link['source_row']}; chave {dict((k,link.get(k)) for k in key_fields)}"
            if len(matches) != 1:
                issue(link, context + f": correspondência com Tickers deve ser única; linhas {[x['source_row'] for x in matches]}")
                for row in matches:
                    issue(row, context + ": ocorrência ambígua")
            else:
                row = matches[0]
                link.update(instrument_reference_id=row["reference_row_id"], internal_company_id=row["internal_company_id"])
                if row["reconciliation_status"] in {"conflict", "unresolved"}:
                    issue(link, context + f": Tickers linha {row['source_row']} tem identidade não resolvida")
            if len(event_matches) != 1:
                issue(link, context + f": event_id deve localizar um evento; linhas {[x['source_row'] for x in event_matches]}")
            else:
                event = event_matches[0]
                link["event_reference_id"] = event["reference_row_id"]
                role = {"predecessor":"predecessores", "sucessor":"sucessores"}.get(link["papel"])
                if not role or link["external_company_id"] not in event.get("company_ids_" + role, []) or link["ticker"] not in event.get("tickers_" + role, []):
                    issue(link, context + f": papel/company_id/ticker contradizem participantes de Eventos linha {event['source_row']}")
                boundary = event.get("data_referencia_b3")
                start, end, rule = link.get("primeiro_pregao"), link.get("ultimo_pregao"), link["regra_no_evento"]
                if rule not in {"encerra", "inicia", "retoma", "continua"}:
                    issue(link, context + ": regra_no_evento desconhecida")
                elif not boundary or not start or not end:
                    issue(link, context + ": data de efeito ou limites ausentes")
                elif not {"encerra": end < boundary, "inicia": start == boundary,
                          "retoma": start == boundary, "continua": start <= boundary <= end}[rule]:
                    issue(link, context + f": regra_no_evento={rule} incompatível com data_referencia_b3={boundary} (Eventos linha {event['source_row']})")
            factor = link.get("fator_acoes")
            if factor is not None:
                from decimal import Decimal, InvalidOperation
                try:
                    value = Decimal(str(factor))
                    if not value.is_finite() or value <= 0:
                        raise InvalidOperation
                except InvalidOperation:
                    issue(link, context + ": fator_acoes deve ser positivo ou vazio; não é aplicado aos preços")
            link_groups[(link["event_id"], link["papel"], *(link.get(k) for k in key_fields))].append(link)
        for group in link_groups.values():
            if len(group) > 1:
                for link in group:
                    issue(link, "Vínculo duplicado/contraditório: linhas " + str([x["source_row"] for x in group]))
        # Block exactly identified contradictory occurrences, never every reuse of a ticker.
        for link in tables["Vinculos_Eventos"]:
            if link["reconciliation_status"] == "conflict":
                for row in occurrences[tuple(link.get(k) for k in key_fields)]:
                    issue(row, f"Vínculo contraditório em Vinculos_Eventos linha {link['source_row']}: {link['reconciliation_note']}")
        selected_external = {x["external_company_id"] for x in tables["Empresas"] if x["selected"]}
        relevant = []
        for event in tables["Eventos"]:
            participants = set(event.get("company_ids_predecessores", []) + event.get("company_ids_sucessores", []))
            tickers = event.get("tickers_predecessores", []) + event.get("tickers_sucessores", [])
            links = links_by_event[event["event_id"]]
            event["selected"] = bool(participants & selected_external or any(x["selected"] for t in tickers for x in by_ticker[t]) or any(x["selected"] for x in links))
            event["internal_company_ids"] = sorted({x["internal_company_id"] for e in participants for x in external[e] if x["internal_company_id"]})
            event["explicit_link_ids"] = [x["reference_row_id"] for x in links]
            event["instrument_reference_ids"] = sorted({x["instrument_reference_id"] for x in links if x["instrument_reference_id"] and x["reconciliation_status"] == "confirmed"})
            if links and all(x["reconciliation_status"] == "confirmed" for x in links) and event["reconciliation_status"] != "conflict":
                event["reconciliation_status"] = "confirmed"
            if any(x["reconciliation_status"] == "conflict" for x in links):
                issue(event, "Vínculos contraditórios: linhas " + str([x["source_row"] for x in links if x["reconciliation_status"] == "conflict"]))
            unresolved = [e for e in participants if not external[e] or not any(x["internal_company_id"] for x in external[e])]
            if unresolved:
                issue(event, "Contrapartes não resolvidas: " + ", ".join(sorted(unresolved)), "unresolved")
            missing = []
            event["legacy_candidates"] = []
            for side, role in (("predecessores", "predecessor"), ("sucessores", "sucessor")):
                ids = set(event.get("company_ids_" + side, []))
                for ticker in event.get("tickers_" + side, []):
                    if any(x["papel"] == role and x["ticker"] == ticker for x in links):
                        continue
                    candidates = [x for x in by_ticker[ticker] if x["external_company_id"] in ids]
                    missing.append(role + ":" + ticker)
                    event["legacy_candidates"].append({"papel":role, "ticker":ticker, "candidate_rows":[x["source_row"] for x in candidates]})
                    if by_ticker[ticker] and ids and not candidates:
                        issue(event, f"Evento e Tickers contradizem participantes de {ticker}; linhas {[x['source_row'] for x in by_ticker[ticker]]}")
                        # Without an occurrence key, the contradiction belongs to
                        # the event; do not block every historical use of a ticker.
                if links:
                    covered_ids = {x["external_company_id"] for x in links if x["papel"] == role}
                    missing.extend(role + ":company_id=" + value for value in sorted(ids - covered_ids))
            # Candidate lists are diagnostic only; no min/max or inferred legal succession.
            event["legacy_candidates_json"] = json.dumps(event.pop("legacy_candidates"), ensure_ascii=False)
            event["link_coverage"] = "complete" if links and not missing else "partial" if links else "not_provided"
            if missing or not links:
                issue(event, "Sem vínculo explícito para ocorrência/regra: " + ", ".join(missing or ["participantes não detalhados"]), "unresolved")
            if event["selected"]:
                relevant.append(event)
        tables["Eventos_fora_selecao"] = [x for x in tables["Eventos"] if not x["selected"]]
        tables["Eventos"] = relevant

    def plan(self, reference, start, end, document_types=None):
        from marketdata.services.historical_identity import bindings
        start, end = iso_date(start), iso_date(end)
        if not start or not end or start > end:
            raise ValueError("Informe intervalo inicial/final válido")
        companies = [r for r in reference["Empresas"] if r["selected"]]
        instruments = [r for r in reference["Tickers"] if r["selected"]]
        tasks = []
        for year in range(int(start[:4]), int(end[:4]) + 1):
            for doc in ("itr", "dfp"):
                if document_types is not None and doc.upper() not in document_types:
                    continue
                tasks.append({"source": "CVM", "document": doc, "year": year,
                              "url": getattr(self.md.config.sources, "cvm_" + doc + "_pattern").format(year=year),
                              "company_ids": sorted({r["internal_company_id"] for r in companies if r["internal_company_id"]}),
                              "cvm_codes": sorted({r['codigo_cvm'] for r in bindings(reference)})})
            eligible = [r for r in instruments if r["reconciliation_status"] not in {"conflict", "unresolved"} and r["primeiro_pregao"] <= min(end, f"{year}-12-31") and r["ultimo_pregao"] >= max(start, f"{year}-01-01")]
            tasks.append({"source": "B3", "year": year, "url": self.md.config.sources.b3_cotahist_pattern.format(year=year),
                          "intervals": [{k:r[k] for k in ("ticker", "isin", "internal_company_id", "primeiro_pregao", "ultimo_pregao")} for r in eligible]})
        # Count evidence via a projected local query, never infer confirmed data
        # merely from importing a reference or from current registry membership.
        prices = self.extract_prices(reference, start, end, validate=False, evidence_only=True)
        local_conflicts = self.extract_prices(reference, start, end, validate=False, evidence_only=True, conflicts_only=True)
        confirmed = set(prices["reference_row_id"].to_list()) if len(prices) else set()
        counts = dict(prices.select("reference_row_id", "rows").iter_rows()) if len(prices) else {}
        for r in reference["Tickers"]:
            r["local_quote_rows"] = counts.get(r["reference_row_id"], 0)
        financial_path = self.md.config.storage.silver_dir / "financial_statements.parquet"
        local_financial = {}
        if financial_path.exists():
            local_financial = dict(pl.scan_parquet(financial_path)
                .filter(pl.col("reference_date").cast(pl.String).is_between(pl.lit(start), pl.lit(end)))
                .group_by("company_id").len().collect().iter_rows())
        for r in companies:
            r["local_financial_rows"] = local_financial.get(r["internal_company_id"], 0)
            r["financial_extraction_status"] = "blocked_identity" if not r["internal_company_id"] else (
                "available_locally" if r["local_financial_rows"] else "no_local_data_in_window")
        raw = self.md.config.storage.raw_dir
        years = list(range(int(start[:4]), int(end[:4]) + 1))
        available = {"B3": [y for y in years if (raw / "b3" / "cotahist" / f"COTAHIST_A{y}.ZIP").is_file()]}
        for doc in ("itr", "dfp"):
            available[doc.upper()] = [y for y in years if find_source_files(raw / "cvm" / doc, f"{doc}_cia_aberta_{y}.zip")]
        for record in reference.get('local_raw_files', []):
            path = Path(record['path'])
            if not path.is_file():
                continue
            for year in years:
                for kind, name in [('B3', f'COTAHIST_A{year}.ZIP'), ('ITR', f'itr_cia_aberta_{year}.zip'), ('DFP', f'dfp_cia_aberta_{year}.zip')]:
                    if path.name.lower() == name.lower():
                        available[kind] = sorted(set(available[kind]) | {year})
        for row in instruments:
            lo, hi = max(start, row.get("primeiro_pregao") or start), min(end, row.get("ultimo_pregao") or end)
            requested_years = range(int(lo[:4]), int(hi[:4]) + 1) if lo <= hi else []
            row["unverified_missing_raw_years"] = [y for y in requested_years if y not in available["B3"]]
        links = reference.get("Vinculos_Eventos", [])
        return {**reference["manifest"], "start": start, "end": end,
                "companies_with_requested_registry_instrument": len({r["external_company_id"] for r in instruments if r["existing_registry_match"]}),
                "explicit_links": len(links), "explicitly_linked_events": len({r["event_id"] for r in links}),
                "confirmed_explicit_links": sum(r["reconciliation_status"] == "confirmed" for r in links),
                "event_link_diagnostics": [{k:r.get(k) for k in ("source_row", "reference_row_id", "event_id", "papel", "external_company_id", "ticker", "isin", "primeiro_pregao", "ultimo_pregao", "regra_no_evento", "instrument_reference_id", "reconciliation_status", "reconciliation_note")} for r in links],
                "blocking_instrument_intervals": sum(r["reconciliation_status"] == "conflict" for r in instruments),
                "conflicting_explicit_links": sum(r["reconciliation_status"] == "conflict" for r in links),
                "events_without_explicit_links": sum(r["link_coverage"] == "not_provided" for r in reference["Eventos"]),
                "available_local_raw_years": available,
                "unverified_missing_raw_years": {k:[y for y in years if y not in v] for k,v in available.items()},
                "coverage_note": "Cadastro e vínculos não comprovam cotações. Arquivo local presente não significa período integral verificado. Elegibilidade é fornecida externamente; contagens de arquivos anuais não comprovam trimestres completos ou anos consecutivos.",
                "companies_selected": len(companies), "companies_resolved": sum(bool(r["internal_company_id"]) for r in companies),
                "instrument_intervals": len(instruments), "unique_company_tickers": len({(r["external_company_id"],r["ticker"]) for r in instruments}),
                "registry_pairs": len({(r["external_company_id"],r["ticker"]) for r in instruments if r["existing_registry_match"]}),
                "registry_intervals": sum(r["existing_registry_match"] for r in instruments),
                "companies_with_any_internal_instrument": len({r["internal_company_id"] for r in companies if r["internal_company_id"]} &
                    set(reference["registry_company_ids"])),
                "historical_pairs_added": len({(r["external_company_id"],r["ticker"]) for r in instruments if not r["existing_registry_match"]}),
                "local_confirmed_intervals": len(confirmed), "local_price_rows": int(prices["rows"].sum()) if len(prices) else 0,
                "local_identity_conflicts": local_conflicts.to_dicts(),
                "companies_without_registry_instruments": sorted({r["external_company_id"] for r in companies} - {r["external_company_id"] for r in instruments if r["existing_registry_match"]}),
                "instrument_statuses": dict(Counter(r["reconciliation_status"] for r in instruments)),
                "company_diagnostics": [{k:r.get(k) for k in ("external_company_id", "internal_company_id", "codigo_cvm", "cnpj_digits", "reconciliation_status", "reconciliation_note", "financial_extraction_status", "local_financial_rows")} for r in companies],
                "instrument_diagnostics": [{k:r.get(k) for k in ("reference_row_id", "source_row", "external_company_id", "internal_company_id", "ticker", "isin", "primeiro_pregao", "ultimo_pregao", "existing_registry_match", "reconciliation_status", "reconciliation_note", "local_quote_rows", "unverified_missing_raw_years")} for r in instruments],
                "events": len(reference["Eventos"]), "issues": reference["reconciliation"], "tasks": tasks}

    def extract_prices(self, reference, start, end, validate=True, evidence_only=False, quotes=None, conflicts_only=False):
        """Match existing raw quotations to non-conflicting reference intervals; no seams."""
        if validate:
            start, end = iso_date(start), iso_date(end)
            if not start or not end or start > end:
                raise ValueError("Intervalo inválido")
        rows = [r for r in reference["Tickers"] if r["selected"] and r["reconciliation_status"] not in {"conflict", "unresolved"}]
        path = self.md.config.storage.silver_dir / "prices_daily.parquet"
        if not rows or (quotes is None and not path.exists()) or (quotes is not None and quotes.is_empty()):
            return pl.DataFrame()
        import duckdb
        with duckdb.connect() as con:
            con.register("intervals", frame(rows).to_arrow())
            if quotes is None:
                con.from_parquet(str(path)).create_view("quotes")
            else:
                con.register("quotes", quotes.to_arrow())
            columns = con.sql("SELECT * FROM quotes LIMIT 0").columns
            identity_conflict = "q.company_id IS NOT NULL AND q.company_id<>r.internal_company_id" if "company_id" in columns else "FALSE"
            sql = """SELECT q.*, r.reference_id, r.reference_row_id,
                r.external_company_id, r.internal_company_id AS reference_company_id,
                r.reconciliation_status AS reference_status,
                CASE WHEN r.isin IS NOT NULL THEN 'ISIN_'||r.isin ELSE 'REFERENCE_'||r.reference_row_id END AS reference_security_id,
                cast(list(r.reference_row_id) OVER (PARTITION BY q.date,q.ticker,q.market_type_code,q.isin,q.dist_number) AS VARCHAR) AS reference_interval_ids
                FROM quotes q JOIN intervals r ON q.ticker=r.ticker
                AND (r.isin IS NULL OR r.isin=q.isin)
                AND q.date BETWEEN r.primeiro_pregao AND r.ultimo_pregao
                WHERE q.date BETWEEN ? AND ? AND """ + ("(" + identity_conflict + ")" if conflicts_only else "NOT (" + identity_conflict + ")") + """
                QUALIFY count(DISTINCT r.internal_company_id || coalesce(r.isin,q.isin,'')) OVER (PARTITION BY q.date,q.ticker,q.market_type_code,q.isin,q.dist_number)=1
                AND row_number() OVER (PARTITION BY q.date,q.ticker,q.market_type_code,q.isin,q.dist_number ORDER BY r.reference_row_id)=1
                ORDER BY q.ticker,q.date"""
            if evidence_only:
                sql = "SELECT reference_row_id,count(*) AS rows FROM (" + sql + ") GROUP BY reference_row_id"
            return to_polars(con.sql(sql, params=[start,end]))

    def extract_raw(self, reference, start, end, document_types=None):
        """Read only matching years from existing ZIPs; never download or publish.

        Annual CVM files are shared by all companies. Filter before normalizing;
        stream COTAHIST and retain only requested tickers/dates, then match intervals.
        """
        from marketdata.sources.cvm.parser_statements import FinancialStatementsParser
        from marketdata.sources.b3.cotahist import CotahistParser
        from marketdata.utils.files import compute_file_sha256
        import zipfile
        start, end = iso_date(start), iso_date(end)
        if not start or not end or start > end:
            raise ValueError("Intervalo inválido")
        from marketdata.services.historical_identity import bindings, apply as apply_identity
        codes = {r['codigo_cvm'] for r in bindings(reference)}
        tickers = {r["ticker"] for r in reference["Tickers"] if r["selected"] and r["reconciliation_status"] not in {"conflict", "unresolved"}}
        financial, prices, inputs, missing = [], [], [], []
        raw = self.md.config.storage.raw_dir
        for year in range(int(start[:4]), int(end[:4]) + 1):
            for doc in ("itr", "dfp"):
                if document_types is not None and doc.upper() not in document_types:
                    continue
                paths = find_source_files(raw / "cvm" / doc, f"{doc}_cia_aberta_{year}.zip")
                for record in reference.get('local_raw_files', []):
                    p = Path(record['path'])
                    if p.name.lower() == f'{doc}_cia_aberta_{year}.zip':
                        if compute_file_sha256(p) != record['sha256']:
                            raise ValueError('Arquivo local diverge do manifesto: ' + str(p))
                        if p not in paths: paths.append(p)
                if not paths:
                    missing.append(f"{doc}_cia_aberta_{year}.zip")
                for path in paths if codes else []:
                    sha = compute_file_sha256(path)
                    if any(r["sha256"] == sha for r in inputs):
                        continue
                    inputs.append({"path": str(path), "sha256": sha})
                    df = FinancialStatementsParser().parse(path, company_cvm_codes=codes,
                                                          start_reference_date=start, end_reference_date=end)
                    if not df.is_empty():
                        financial.append(apply_identity(df, reference))
            path = raw / "b3" / "cotahist" / f"COTAHIST_A{year}.ZIP"
            matches = [r for r in reference.get('local_raw_files', []) if Path(r['path']).name.upper() == path.name.upper()]
            if matches:
                path = Path(matches[0]['path'])
                if compute_file_sha256(path) != matches[0]['sha256']:
                    raise ValueError('Arquivo B3 diverge do manifesto')
            if not path.exists():
                missing.append(path.name)
                continue
            if not tickers:
                continue
            sha = compute_file_sha256(path)
            inputs.append({"path": str(path), "sha256": sha})
            with zipfile.ZipFile(path) as archive:
                names = [n for n in archive.namelist() if n.lower().endswith(".txt")]
                if len(names) != 1:
                    raise ValueError(f"{path.name}: esperado um TXT")
                batch, line_numbers = [], []
                def flush():
                    if not batch:
                        return
                    parsed = CotahistParser().parse_lines(batch, source_file=path.name).with_columns(
                        pl.Series("source_line", line_numbers), pl.lit(sha).alias("source_sha256"))
                    matched = self.extract_prices(reference, start, end, quotes=parsed)
                    if not matched.is_empty():
                        prices.append(matched)
                    batch.clear(); line_numbers.clear()
                with io.TextIOWrapper(archive.open(names[0]), encoding="latin1") as stream:
                    for number, line in enumerate(stream, 1):
                        if line.startswith("01") and line[12:24].strip() in tickers and start.replace("-", "") <= line[2:10] <= end.replace("-", ""):
                            batch.append(line); line_numbers.append(number)
                            if len(batch) >= 10000:
                                flush()
                    flush()
        combined = pl.concat(financial, how="diagonal_relaxed") if financial else pl.DataFrame()
        if not combined.is_empty():
            from marketdata.services.accounting_treatment import KEY
            keys = [k for k in KEY if k in combined.columns]
            combined = combined.with_columns((pl.col("value_normalized").n_unique().over(keys) > 1).alias("value_conflict"))
        for item in inputs:
            if compute_file_sha256(Path(item["path"])) != item["sha256"]:
                raise ValueError("Arquivo bruto mudou durante a extração: " + item["path"])
        return (combined,
                pl.concat(prices, how="diagonal_relaxed") if prices else pl.DataFrame(), inputs, missing)

    def interval_statistics(self, reference, prices, start, end, from_raw=False):
        """Separate observed evidence for curated bounds; never overwrite Excel totals."""
        rows = []
        for r in reference["Tickers"]:
            if not r["selected"] or r.get("metodo_mapeamento") != "curated_event_interval":
                continue
            subset = prices.filter((pl.col("external_company_id") == r["external_company_id"]) &
                                   (pl.col("ticker") == r["ticker"]) &
                                   (pl.col("isin") == r["isin"]) &
                                   pl.col("date").is_between(pl.lit(r["primeiro_pregao"]), pl.lit(r["ultimo_pregao"])) &
                                   (pl.col("market_type_code") == "010")) if not prices.is_empty() else prices
            missing = [y for y in range(int(r["primeiro_pregao"][:4]), int(r["ultimo_pregao"][:4])+1)
                       if not (self.md.config.storage.raw_dir / "b3" / "cotahist" / f"COTAHIST_A{y}.ZIP").exists()]
            lo, hi = max(start, r["primeiro_pregao"]), min(end, r["ultimo_pregao"])
            applicable = lo <= hi
            query_missing = [y for y in range(int(lo[:4]), int(hi[:4])+1) if y in missing] if applicable else []
            full = from_raw and applicable and not query_missing and r["reconciliation_status"] not in {"conflict", "unresolved"}
            historical_full = full and lo == r["primeiro_pregao"] and hi == r["ultimo_pregao"]
            rows.append({"reference_id":r["reference_id"], "instrument_reference_id":r["reference_row_id"],
                         "ticker":r["ticker"], "external_company_id":r["external_company_id"], "source_row":r["source_row"],
                         "declared_start":r["primeiro_pregao"], "declared_end":r["ultimo_pregao"],
                         "requested_start":start, "requested_end":end, "source":"local_raw" if from_raw else "current_generation",
                         "verification_status":"not_applicable" if not applicable else "requested_period_scanned" if full else "partial" if len(subset) else "not_verified",
                         "intersection_start":lo if applicable else None, "intersection_end":hi if applicable else None,
                         "missing_raw_years":query_missing,
                         "historical_missing_raw_years":missing,
                         "historical_verification_status":"full_interval_scanned" if historical_full else "not_verified",
                         "observed_start":subset["date"].min() if len(subset) else None,
                         "observed_end":subset["date"].max() if len(subset) else None,
                         "source_files": sorted(subset["source_file"].drop_nulls().unique().to_list()) if len(subset) and "source_file" in subset.columns else [],
                         "source_hashes": sorted(subset["source_sha256"].drop_nulls().unique().to_list()) if len(subset) and "source_sha256" in subset.columns else [],
                         "observed_trading_days":subset["date"].n_unique() if len(subset) else None,
                         "observed_trades":subset["trades_count"].sum() if len(subset) else None,
                         "observed_volume_brl":subset["volume"].sum() if len(subset) else None})
        return frame(rows)

    def export(self, reference, start, end, version_mode="all", as_of_date=None, from_raw=False, treated=False, document_types=None):
        from marketdata.services.export_service import ExportService
        svc = ExportService(market_data=self.md)
        if document_types is not None and (not document_types or set(document_types) - {'ITR','DFP'}):
            raise ValueError('Selecione ITR, DFP ou ambos')
        plan = self.plan(reference, start, end, document_types)
        selected = [r for r in reference["Empresas"] if r["selected"]]
        ids = sorted({r["internal_company_id"] for r in selected if r["internal_company_id"]})
        if from_raw:
            raw_statements, prices, inputs, missing = self.extract_raw(reference, start, end, document_types)
            statements = svc.export_research_statements(ids, start, end, version_mode, as_of_date, stored_frame=raw_statements)
            plan.update(raw_inputs=inputs, missing_local_files=missing)
        else:
            statements = svc.export_research_statements(ids, start, end, version_mode, as_of_date)
            prices = self.extract_prices(reference, start, end)
        if document_types is not None and len(statements):
            types = ['ANNUAL' if doc=='DFP' else 'QUARTERLY' for doc in document_types]
            statements = statements.filter(pl.col('period_type').is_in(types))
        plan['document_types'] = document_types or ['ITR','DFP']
        plan.update(extraction_source="local_raw" if from_raw else "current_generation",
                    generation=str(self.md.config.storage.silver_dir))
        plan["selected_external_company_ids"] = sorted(r["external_company_id"] for r in selected)
        plan.update(version_mode=version_mode, as_of_date=as_of_date, financial_rows=len(statements), price_rows=len(prices))
        # Full diagnostics already have separate tables. Avoid silently truncating
        # a giant JSON cell at Excel's 32,767-character limit.
        plan.pop("company_diagnostics", None)
        plan.pop("instrument_diagnostics", None)
        plan.pop("event_link_diagnostics", None)
        plan.pop("issues", None)
        tasks = plan.pop("tasks")
        plan["task_count"] = len(tasks)
        plan["task_scope"] = "Empresas.selected + Instrumentos.selected com identidade não bloqueada, recortados por ano"
        plan["tasks"] = [{"source":t["source"], "year":t["year"], "document":t.get("document"), "url":t["url"]} for t in tasks]
        manifest_text = json.dumps(plan, ensure_ascii=False, default=str)
        chunks = [manifest_text[i:i+30000] for i in range(0,len(manifest_text),30000)]
        extras = {}
        if reference.get('Identificadores_CVM'):
            extras['Identificadores_CVM'] = frame(reference['Identificadores_CVM'])
        if treated and not statements.is_empty():
            from marketdata.services.accounting_treatment import AccountingTreatment
            result = AccountingTreatment().transform(statements)
            extras.update({"Contabilidade_Tratada": result['canonical'], "Restricoes_Contabeis": result['restrictions'], "Linhagem_Contabil": result['lineage']})
        return {**extras,
                "Empresas": frame(reference["Empresas"]), "Instrumentos": frame(reference["Tickers"]),
                "Eventos": frame(reference["Eventos"]), "Demonstracoes": statements,
                "Cotacoes": prices, "Reconciliacao": frame(reference["reconciliation"]),
                "Vinculos_Eventos": frame(reference.get("Vinculos_Eventos", [])),
                "Dicionario": frame(reference.get("Dicionario", [])), "Revisao": frame(reference.get("Revisao", [])),
                "Fontes": frame(reference.get("Fontes", [])),
                "Estatisticas_Intervalos": self.interval_statistics(reference, prices, start, end, from_raw),
                "Manifesto": pl.DataFrame({"chunk_index": list(range(len(chunks))), "json": chunks})}
