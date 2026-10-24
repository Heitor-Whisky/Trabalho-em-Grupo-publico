"""Standalone source extraction and immutable, portable result bundles.

No research selection, active generation, alias join or derived financial formula
is needed. A result is a snapshot of one explicit request, not a merged database.
"""
from datetime import date, datetime, timezone
from hashlib import sha256
from importlib.metadata import version
import io
import json
from pathlib import Path
from typing import Literal
from uuid import uuid4
import zipfile

import polars as pl
from pydantic import BaseModel, ConfigDict, Field, model_validator

from marketdata.config import AppConfig
from marketdata.sources.base import BaseDownloader
from marketdata.sources.b3.cotahist import CotahistParser
from marketdata.sources.cvm.parser_statements import FinancialStatementsParser
from marketdata.services.export_service import ExportService
from marketdata.utils.files import atomic_write_bytes, compute_file_sha256, verify_zip_file


class ExtractionRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source: Literal["cvm", "b3", "yahoo"]
    start: date
    end: date
    identifiers: list[str] = Field(min_length=1)
    documents: list[Literal["itr", "dfp"]] = Field(default_factory=lambda: ["itr", "dfp"], min_length=1)
    statements: list[Literal["BPA", "BPP", "DRE", "DRA", "DFC_MI", "DFC_MD", "DMPL", "DVA"]] = Field(default_factory=list)
    regime: Literal["both", "consolidated", "individual", "consolidated_or_individual"] = "both"
    versions: Literal["all", "latest", "as_of"] = "all"
    as_of_date: date | None = None
    market_types: list[str] = Field(default_factory=lambda: ["010"])
    bdi_codes: list[str] = Field(default_factory=list)
    # Explicit, user-supplied mapping; never inferred from ticker suffixes.
    bindings: dict[str, dict[str, str]] = Field(default_factory=dict)

    @model_validator(mode="after")
    def validate_selection(self):
        if self.start > self.end:
            raise ValueError("Data inicial posterior à final")
        self.identifiers = list(dict.fromkeys(x.strip().upper() for x in self.identifiers if x.strip()))
        for field in ["documents", "statements", "market_types", "bdi_codes"]:
            setattr(self, field, list(dict.fromkeys(getattr(self, field))))
        if not self.identifiers:
            raise ValueError("Selecione ao menos um identificador explícito")
        if self.source == "cvm":
            if any(not x.isdigit() or len(x) > 6 for x in self.identifiers):
                raise ValueError("Informe códigos CVM textuais com até seis dígitos")
            self.identifiers = list(dict.fromkeys(x.zfill(6) for x in self.identifiers))
        if (self.versions == "as_of") != (self.as_of_date is not None):
            raise ValueError("Informe corte de conhecimento somente com as_of")
        if set(self.bindings) - set(self.identifiers):
            raise ValueError("Associação contém símbolo não selecionado")
        return self


class ExtractionBundle:
    def __init__(self, tables, manifest, path=None):
        self.tables, self.manifest, self.path = tables, manifest, path

    def export_bytes(self, format="parquet"):
        if format not in {"parquet", "csv", "xlsx"}:
            raise ValueError("Formato inválido")
        export_manifest={**self.manifest,'counts':{k:v.height for k,v in self.tables.items()},
            'snapshot_table_hashes':dict(self.manifest.get('table_hashes',{})),
            'table_hashes':dict(self.manifest.get('table_hashes',{})),'export_file_hashes':{},'export_format':format}
        output = io.BytesIO()
        with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
            for name, frame in self.tables.items():
                data = io.BytesIO()
                if format == "parquet":
                    frame.write_parquet(data)
                elif format == "csv":
                    from marketdata.services.analytical_export import export_bytes
                    data.write(export_bytes(frame, 'csv'))
                else:
                    flat = frame
                    for column, dtype in frame.schema.items():
                        if dtype.is_nested():
                            flat = flat.with_columns(pl.col(column).map_elements(
                                lambda x: json.dumps(x.to_list() if hasattr(x, 'to_list') else x, ensure_ascii=False),
                                return_dtype=pl.String).alias(column))
                    data.write(ExportService.build_multisheet_excel({name: flat.to_pandas()}))
                archive.writestr(f"{name}.{format}", data.getvalue())
                digest=sha256(data.getvalue()).hexdigest()
                export_manifest['export_file_hashes'][f'{name}.{format}']=digest
                if format=='parquet':export_manifest['table_hashes'][name]=digest
            archive.writestr("manifest.json", json.dumps(export_manifest, ensure_ascii=False, indent=2))
            # Public provider payloads travel with the export, never cookie caches.
            for i, snapshot in enumerate(self.manifest.get("diagnostics", {}).get("snapshots", [])):
                root = Path(snapshot["path"])
                for name, expected in snapshot.get("hashes", {}).items():
                    file = root / name
                    if not file.resolve().is_relative_to(root.resolve()):
                        raise ValueError("Caminho inválido no snapshot do provedor")
                    if compute_file_sha256(file) != expected:
                        raise ValueError("Resposta original do provedor alterada ou incompleta")
                    archive.writestr(f"provider_original/{i}/{name}", file.read_bytes())
        return output.getvalue()

    @classmethod
    def load(cls, path):
        path = Path(path)
        manifest = json.loads((path / "manifest.json").read_text(encoding="utf-8"))
        tables = {}
        for name, expected in manifest["table_hashes"].items():
            file = path / f"{name}.parquet"
            if file.parent.resolve() != path.resolve() or compute_file_sha256(file) != expected:
                raise ValueError("Snapshot incompleto ou alterado: " + name)
            tables[name] = pl.read_parquet(file)
        if manifest.get('query',{}).get('source')=='yahoo' and 'prices' in tables and 'price_diagnostics' not in tables:
            from marketdata.validation.yahoo_quality import attach_yahoo_diagnostics, VERSION
            tables=attach_yahoo_diagnostics(tables)
            manifest={**manifest,'runtime_diagnostics':{'version':VERSION,'derived_from_verified_snapshot':True,
                'snapshot_unchanged':True,'tables':['price_diagnostics','price_quality_summary'],
                'note':'Quality columns in coverage derived in memory; stored hashes describe original snapshot files'}}
        if manifest.get('query', {}).get('source') == 'cvm' and 'statements' in tables:
            from marketdata.services.reported_fundamentals import ReportedFundamentals
            service = ReportedFundamentals()
            tables['reported_fundamentals'] = service.project(tables['statements'])
            manifest = {**manifest, 'reported_catalog': service.metadata(), 'reported_projection_from_verified_snapshot': True}
        return cls(tables, manifest, path)


class ExtractionService:
    def __init__(self, workspace="data/extractions", raw_dirs=(), config=None):
        self.workspace = Path(workspace)
        self.raw_dirs = [Path(p) for p in raw_dirs]
        self.config = config or AppConfig()

    def _archive(self, name, url, offline):
        from marketdata.sources.cvm.validation import package_validator
        validator = package_validator(name)
        rejected, partial = [], []
        for root in [*self.raw_dirs, self.workspace / "raw"]:
            if root.exists():
                for path in sorted(root.rglob(name)):
                    # Rejected/history artifacts are evidence, not active candidates.
                    if 'rejected' in path.relative_to(root).parts:
                        continue
                    if validator:
                        report = validator(path)
                        record = {"path":str(path),"url":url,"sha256":compute_file_sha256(path),
                                  "bytes":path.stat().st_size,"content_validation":report}
                        if report['status']=='valid':
                            return path, record | {'status':'local_valid_zip','rejected_candidates':rejected}
                        if report['usable']:partial.append((path,record | {'status':'content_partial'}))
                        else:rejected.append(record | {'status':'invalid_source_file'})
                        continue
                    if verify_zip_file(path):
                        return path, {"path": str(path), "url": url, "status": "local_valid_zip",
                                      "sha256": compute_file_sha256(path), "bytes": path.stat().st_size}
        if partial:
            path, record = partial[0]
            return path, record | {'rejected_candidates':rejected}
        if offline:
            return None, {"url": url, "status": "invalid_source_file" if rejected else "missing_locally_download_not_requested",'rejected_candidates':rejected}
        n = self.config.network
        result = BaseDownloader(timeout=n.timeout, retries=n.retries, backoff_factor=n.backoff_factor).download_file(
            url, self.workspace / "raw" / name, is_zip=True, content_validator=validator)
        return (result.destination if result.success else None), {**result.to_dict(), "status": "downloaded" if result.success else "download_failed",'rejected_candidates':rejected}

    def run(self, request, *, offline=False, refresh=False):
        request = ExtractionRequest.model_validate(request)
        query = request.model_dump(mode="json")
        query_id = sha256(json.dumps(query, sort_keys=True).encode()).hexdigest()
        if request.source == "yahoo":
            from marketdata.sources.yahoo import YahooSource
            tables, diagnostics = YahooSource(self.workspace / "yahoo").fetch(request, offline=offline, refresh=refresh)
            return self._save(query, query_id, tables, diagnostics)
        frames, files = [], []
        for year in range(request.start.year, request.end.year + 1):
            for kind in request.documents if request.source == "cvm" else ["b3"]:
                name = f"{kind}_cia_aberta_{year}.zip" if kind != "b3" else f"COTAHIST_A{year}.ZIP"
                pattern = getattr(self.config.sources, f"cvm_{kind}_pattern" if kind != "b3" else "b3_cotahist_pattern")
                path, record = self._archive(name, pattern.format(year=year), offline)
                files.append(record)
                if path is None:
                    continue
                try:
                    if kind != "b3":
                        frame = FinancialStatementsParser().parse(path, company_cvm_codes=request.identifiers,
                            start_reference_date=str(request.start), end_reference_date=str(request.end),
                            _content_validation=record.get('content_validation'))
                    else:
                        frame = CotahistParser().parse(path, tickers=request.identifiers, market_types=request.market_types or None)
                        if not frame.is_empty():
                            frame = frame.filter(pl.col("date").is_between(pl.lit(str(request.start)), pl.lit(str(request.end))))
                            if request.bdi_codes:
                                frame = frame.filter(pl.col("bdi_code").is_in(request.bdi_codes))
                            for ticker, binding in request.bindings.items():
                                if binding.get("isin"):
                                    frame = frame.filter((pl.col("ticker") != ticker) | (pl.col("isin") == binding["isin"]))
                            frame = frame.with_columns(pl.lit(record["sha256"]).alias("source_sha256"))
                    record["matched_rows_before_version_selection"] = frame.height
                    record['processing_status'] = 'content_partial' if record.get('content_validation',{}).get('status')=='partial' else 'processing_completed'
                    frames.append(frame)
                except Exception as exc:
                    record.update(status="processing_failed", error=f"{type(exc).__name__}: {exc}")
        frames = [f for f in frames if f.width]
        data = pl.concat(frames, how="diagonal_relaxed") if frames else pl.DataFrame(schema={"source": pl.String})
        scope_diagnostics = None
        if request.source == "cvm" and not data.is_empty():
            inventory = data
            data = ExportService(config=self.config).export_research_statements(stored_frame=data,
                version_mode=request.versions, as_of_date=str(request.as_of_date) if request.as_of_date else None)
            if request.regime == 'consolidated_or_individual':
                from marketdata.analytics.scope_policy import ScopePolicy, select_reported_scope
                policy=ScopePolicy({'schema_version':1,'version':'extraction-individual-inheritance-v1','mode':'individual_if_no_consolidated_at_period'})
                data,scope_diagnostics=select_reported_scope(data,policy,inventory,str(request.as_of_date) if request.as_of_date else None)
            if request.statements:
                data = data.filter(pl.col("statement_type").is_in(request.statements))
            if request.regime in {"consolidated","individual"}:
                data = data.filter(pl.col("consolidated") == (request.regime == "consolidated"))
            data = data.with_columns(pl.lit("reported_account").alias("value_kind"))
        key, dt = ("cd_cvm", "reference_date") if request.source == "cvm" else ("ticker", "date")
        coverage = []
        for ident in request.identifiers:
            sub = data.filter(pl.col(key) == ident) if key in data.columns else data.clear()
            missing = [f["status"] for f in files if "matched_rows_before_version_selection" not in f]
            partial = any(f.get('processing_status')=='content_partial' for f in files)
            coverage.append({"identifier": ident, "rows": sub.height,
                "first_observed": str(sub[dt].min()) if sub.height else None,
                "last_observed": str(sub[dt].max()) if sub.height else None,
                "status": 'content_partial' if partial else ('invalid_source_file' if not sub.height and 'invalid_source_file' in missing else (("records_observed_source_gaps" if missing else "records_observed_coverage_not_certified") if sub.height else ("source_unavailable_or_failed" if missing else "processed_without_matching_records"))),
                "file_limitations": ";".join(sorted(set(missing))),
                "source_files_available": sum("matched_rows_before_version_selection" in f for f in files),
                "source_files_requested": len(files)})
        return self._save(query, query_id, {**({'scope_diagnostics':scope_diagnostics} if scope_diagnostics is not None else {}),"statements" if request.source == "cvm" else "prices": data,
            "coverage": pl.DataFrame(coverage)}, {"files": files, "price_basis": "B3_unadjusted" if request.source == "b3" else None,
            "as_of_semantics": "CVM DT_RECEB, when present; not DT_REFER; only versions actually present in downloaded archives",
            "warning": "Observed records and valid ZIPs do not certify complete historical coverage. No derived values or alias joins."})

    def _save(self, query, query_id, tables, diagnostics):
        if query['source'] == 'cvm' and 'statements' in tables:
            from marketdata.services.reported_fundamentals import ReportedFundamentals
            service = ReportedFundamentals()
            tables = {**tables, 'reported_fundamentals': service.project(tables['statements'])}
            diagnostics = {**diagnostics, 'reported_catalog': service.metadata()}
        run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ") + "-" + uuid4().hex[:8]
        path = self.workspace / "snapshots" / query_id / run_id
        path.mkdir(parents=True, exist_ok=False)
        manifest = {"schema_version": 1, "program_version": version("marketdata-mestrado"), "query_id": query_id,
            "run_id": run_id, "obtained_at": datetime.now(timezone.utc).isoformat(), "query": query,
            "diagnostics": diagnostics, "counts": {k: v.height for k, v in tables.items()}, "table_hashes": {}}
        modules = [Path(__file__), Path(__file__).parent.parent / "sources" / "yahoo.py",
                   Path(__file__).parent.parent / "sources/cvm/validation.py",
                   Path(__file__).parent.parent / "sources/cvm/parser_statements.py",
                   Path(__file__).parent.parent / "validation/yahoo_quality.py"]
        manifest["adapter_code_sha256"] = {p.name: compute_file_sha256(p) for p in modules}
        manifest["schemas"] = {name: {k: str(v) for k, v in frame.schema.items()} for name, frame in tables.items()}
        for name, frame in tables.items():
            frame.write_parquet(path / f"{name}.parquet")
            manifest["table_hashes"][name] = compute_file_sha256(path / f"{name}.parquet")
        # Manifest is the commit marker: interrupted writes cannot be loaded.
        atomic_write_bytes(path / "manifest.json", json.dumps(manifest, indent=2, ensure_ascii=False).encode())
        return ExtractionBundle(tables, manifest, path)
