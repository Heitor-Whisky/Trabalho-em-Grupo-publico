"""Continuity diagnostics for explicitly expected financial observations.

This service never constructs a reporting calendar, selects a filing, supplies
missing values, combines accounting scopes or certifies source comparability.
Its input is the caller's versioned expectation grid and *already selected*
values. Raw statements can contain many rows per key and must not be passed as
though they were one selected measurement.
"""
from dataclasses import dataclass
import hashlib
import json
from typing import Mapping
from pathlib import Path
from datetime import datetime, timezone
import os
import uuid

import polars as pl


CONTRACT_VERSION = "fundamental-continuity-v1"
WINDOWS = {"position", "reported", "ytd", "quarter", "ttm"}
SCOPES = {"consolidated", "individual"}
KEY = ["company_id", "series_id", "reference_date", "concept", "window", "scope",
       "period_start", "period_end", "knowledge_date"]
SERIES = ["company_id", "series_id", "concept", "window", "scope"]
OBSERVATION = ["company_id", "series_id", "reference_date", "knowledge_date", "scope"]
MATCH_WINDOW = ["company_id", "series_id", "reference_date", "knowledge_date",
                "window", "period_start", "period_end"]


class ContinuityValidationError(ValueError):
    """An expectation, identity or acceptance contract was not met."""


@dataclass
class ContinuityResult:
    cells: pl.DataFrame
    summary: pl.DataFrame
    patterns: pl.DataFrame
    aliases: pl.DataFrame
    outside_expected_grid: pl.DataFrame
    metadata: dict


def _required(frame, names, label):
    missing = set(names) - set(frame.columns)
    if missing:
        raise ContinuityValidationError(f"{label}: colunas ausentes: {', '.join(sorted(missing))}")


def _unique(frame, keys, label):
    duplicates = frame.group_by(keys).len().filter(pl.col("len") > 1)
    if duplicates.height:
        example = duplicates.head(3).to_dicts()
        raise ContinuityValidationError(f"{label}: chave ambígua/duplicada; não será selecionada uma linha arbitrária: {example}")


def _bool_column(frame, column):
    if column in frame.columns and frame.schema[column] not in (pl.Boolean, pl.Null):
        raise ContinuityValidationError(f"{column} deve ser booleano verdadeiro/falso/nulo, não texto ou número")


def _defaults(frame, defaults):
    return frame.with_columns([pl.lit(value, dtype=dtype).alias(name)
                               for name, (value, dtype) in defaults.items() if name not in frame.columns])


def _nonempty(column):
    return pl.col(column).cast(pl.String).fill_null("").str.strip_chars().str.len_chars() > 0


class FundamentalContinuity:
    """Diagnose gaps without making a missing disclosure mandatory by inference.

    ``expected`` requires company_id, reference_date, concept, window, scope,
    expected (nullable boolean), is_basic (boolean). ``series_id`` is supplied
    when one legal company has separately curated reporting regimes/identity
    segments. It is never inferred from a ticker. Optional exact period and
    knowledge dates participate in joins, preventing cross-window/cut matches.

    Alias mappings are external and excluded from independent issue counts.
    Dependent indicators may be included with ``is_basic=False`` but must not be
    called independent source-account failures in downstream reporting.
    """

    def __init__(self, config: Mapping | None = None):
        self.config = dict(config or {})
        self.aliases = dict(self.config.get("aliases", {}))
        for alias, root in self.aliases.items():
            if alias == root or root in self.aliases:
                raise ContinuityValidationError("Aliases devem apontar diretamente para um conceito raiz distinto")
        self.revenue = self.config.get("revenue_concept", "revenue")
        self.profit = self.config.get("net_income_concept", "net_income_total")
        self.recurring_q4_minimum = self.config.get("recurring_q4_minimum", 2)
        if not isinstance(self.recurring_q4_minimum, int) or self.recurring_q4_minimum < 2:
            raise ContinuityValidationError("Recorrência de Q4 requer pelo menos duas ocorrências")

    def _keys(self, frame, *, label):
        _required(frame, ["company_id", "reference_date", "concept", "window", "scope"], label)
        for name in ["company_id", "concept", "window", "scope"]:
            if frame.schema[name] not in (pl.String, pl.Null):
                raise ContinuityValidationError(f"{label}: {name} deve preservar identificadores como texto")
            if frame.filter(pl.col(name).is_null() | (pl.col(name) == "")).height:
                raise ContinuityValidationError(f"{label}: {name} vazio")
        frame = _defaults(frame, {"series_id": ("default", pl.String),
                                 "period_start": (None, pl.Date),
                                 "knowledge_date": (None, pl.Date)})
        if "period_end" not in frame.columns:
            frame = frame.with_columns(pl.col("reference_date").alias("period_end"))
        for col in ["reference_date", "period_start", "period_end", "knowledge_date"]:
            if frame.schema[col] == pl.Datetime:
                raise ContinuityValidationError(f"{label}: {col} contém horário; normalize explicitamente antes de usar o contrato diário")
            parsed = pl.col(col).cast(pl.String).str.to_date("%Y-%m-%d", strict=True)
            frame = frame.with_columns(parsed.alias(col))
        if frame.filter(pl.col("reference_date").is_null() | pl.col("period_end").is_null()).height:
            raise ContinuityValidationError(f"{label}: referência/fim do período ausentes")
        if frame.filter(pl.col("period_start") > pl.col("period_end")).height:
            raise ContinuityValidationError(f"{label}: início posterior ao fim da janela")
        if frame.filter(~pl.col("window").is_in(sorted(WINDOWS)) | ~pl.col("scope").is_in(sorted(SCOPES))).height:
            raise ContinuityValidationError(f"{label}: janela ou escopo fora do contrato")
        if frame.schema["series_id"] != pl.String or frame.filter(pl.col("series_id").is_null()).height:
            raise ContinuityValidationError(f"{label}: series_id deve ser textual e não vazio")
        return frame.with_columns(pl.col("concept").replace(self.aliases).alias("root_concept"))

    def evaluate(self, expected: pl.DataFrame, values: pl.DataFrame) -> ContinuityResult:
        """Return all expected cells, independent gaps and explicitly unmatched rows.

        ``published_valid`` only represents a caller's documented source check.
        It is not inferred from a finite CSV value. A source-loss alert also
        requires same-window confirmation, a source locator and availability by
        the observation's cutoff. None of these flags liberates a derived value.
        """
        _required(expected, ["expected", "is_basic"], "Grade esperada")
        for col in ["expected", "is_basic", "delivery_expected"]:
            _bool_column(expected, col)
        grid = self._keys(expected, label="Grade esperada")
        data = self._keys(values, label="Valores selecionados")
        _required(data, ["value"], "Valores selecionados")
        if not data.schema["value"].is_numeric() and data.schema["value"] != pl.Null:
            raise ContinuityValidationError("value deve ser numérico; não converter dinheiro em texto")
        for col in ["published_valid", "published_same_window", "published_available_by_cut"]:
            _bool_column(data, col)
        grid = _defaults(grid, {"delivery_expected": (True, pl.Boolean),
                               "expectation_evidence": (None, pl.String),
                               "quarter_number": (None, pl.Int64)})
        data = _defaults(data, {
            "reason_code": (None, pl.String), "explanation": (None, pl.String),
            "evidence_locator": (None, pl.String), "required_evidence": (None, pl.String),
            "cause_family": (None, pl.String), "published_valid": (None, pl.Boolean),
            "published_same_window": (None, pl.Boolean),
            "published_available_by_cut": (None, pl.Boolean),
            "published_evidence": (None, pl.String), "published_available_at": (None, pl.Date),
        })
        data = data.with_columns(pl.col("published_available_at").cast(pl.String)
                                 .str.to_date("%Y-%m-%d", strict=True))
        aliases = pl.concat([
            grid.filter(pl.col("concept") != pl.col("root_concept")).with_columns(pl.lit("expectation").alias("input_table")),
            data.filter(pl.col("concept") != pl.col("root_concept")).with_columns(pl.lit("value").alias("input_table")),
        ], how="diagonal_relaxed")
        grid = grid.filter(pl.col("concept") == pl.col("root_concept"))
        data = data.filter(pl.col("concept") == pl.col("root_concept")).drop("root_concept")
        _unique(grid, KEY, "Grade esperada")
        _unique(data, KEY, "Valores selecionados")
        reserved = (set(grid.columns) & set(data.columns)) - set(KEY)
        if reserved:
            raise ContinuityValidationError("Metadados homônimos na grade e nos valores: " + ", ".join(sorted(reserved)))
        outside = data.join(grid.select(KEY), on=KEY, how="anti", nulls_equal=True)
        cells = grid.join(data.with_columns(pl.lit(True).alias("value_row_present")),
                          on=KEY, how="left", nulls_equal=True, validate="1:1")
        cells = cells.with_columns(
            pl.col("value_row_present").fill_null(False),
            (pl.col("value").is_not_null() & pl.col("value").cast(pl.Float64).is_finite()).fill_null(False).alias("available"),
            pl.col("expected").fill_null(False).alias("applicable"),
            pl.col("quarter_number").fill_null(
                pl.when(pl.col("reference_date").dt.month().is_in([3, 6, 9, 12]) &
                        (pl.col("reference_date") == pl.col("reference_date").dt.month_end()))
                .then(pl.col("reference_date").dt.quarter()).otherwise(None)).alias("quarter_number"),
        ).with_columns(
            pl.when(pl.col("available") & pl.col("applicable")).then(pl.col("reference_date")).min().over(SERIES).alias("first_available"),
            pl.when(pl.col("available") & pl.col("applicable")).then(pl.col("reference_date")).max().over(SERIES).alias("last_available"),
            pl.when(pl.col("applicable")).then(pl.col("reference_date")).max().over(SERIES).alias("expected_end"),
        )
        missing = pl.col("applicable") & ~pl.col("available")
        cells = cells.with_columns(
            missing.alias("missing"),
            (missing & (pl.col("reference_date") > pl.col("first_available")) &
             (pl.col("reference_date") < pl.col("last_available"))).fill_null(False).alias("internal_gap"),
            (missing & (pl.col("reference_date") > pl.col("last_available"))).fill_null(False).alias("trailing_gap"),
            (missing & pl.col("last_available").is_null()).alias("never_available"),
            (missing & (pl.col("reference_date") < pl.col("first_available"))).fill_null(False).alias("leading_gap"),
            (pl.col("expected").is_null()).alias("expectation_unresolved"),
            (pl.col("published_valid").fill_null(False) & pl.col("published_same_window").fill_null(False) &
             _nonempty("published_evidence") &
             ((pl.col("published_available_at").is_not_null() & pl.col("knowledge_date").is_not_null() &
               (pl.col("published_available_at") <= pl.col("knowledge_date"))) |
              (pl.col("published_available_at").is_null() & pl.col("published_available_by_cut").fill_null(False))))
            .fill_null(False).alias("published_usable"),
        )
        cells = cells.with_columns(
            (pl.col("published_usable") & ~pl.col("available") & pl.col("delivery_expected").fill_null(False)).alias("published_missing_from_product"),
            (pl.col("is_basic").fill_null(False) & pl.col("applicable")).sum().over(OBSERVATION).alias("basic_expected_count"),
            (pl.col("is_basic").fill_null(False) & pl.col("applicable") & pl.col("available")).sum().over(OBSERVATION).alias("basic_available_count"),
            (missing & (pl.col("window") == "quarter") & (pl.col("quarter_number") == 4)).sum().over(SERIES).alias("missing_q4_count"),
            (_nonempty("reason_code") & _nonempty("explanation") &
             (_nonempty("evidence_locator") | _nonempty("required_evidence"))).alias("specific_diagnosis"),
        ).with_columns(
            ((pl.col("basic_expected_count") > 0) & (pl.col("basic_available_count") == 0)).alias("whole_period_without_basics"),
            (missing & (pl.col("window") == "quarter") & (pl.col("quarter_number") == 4) &
             (pl.col("missing_q4_count") >= self.recurring_q4_minimum)).alias("recurring_missing_q4"),
        )
        # Cross-product flags use the same observation and exact window. There
        # is no propagation between a quarterly row and a TTM row, or between
        # a valid annual disclosure and its separately unavailable Q4.
        annual = cells.filter(
            pl.col("available") & pl.col("window").is_in(["reported", "ytd"]) &
            (pl.col("period_start").dt.offset_by("12mo") == pl.col("period_end") + pl.duration(days=1))
        ).select(OBSERVATION + ["concept"]).unique().with_columns(pl.lit(True).alias("annual_reported_available"))
        cells = cells.join(annual, on=OBSERVATION + ["concept"], how="left", nulls_equal=True, validate="m:1")
        revenues = cells.filter((pl.col("concept") == self.revenue) & pl.col("available"))
        revenues = revenues.select(MATCH_WINDOW + ["scope"]).unique().with_columns(pl.lit(True).alias("revenue_available_same_window"))
        cells = cells.join(revenues, on=MATCH_WINDOW + ["scope"], how="left", nulls_equal=True, validate="m:1")
        individual = cells.filter((pl.col("scope") == "individual") & pl.col("available"))
        individual = individual.select(MATCH_WINDOW + ["concept"]).unique().with_columns(pl.lit(True).alias("individual_available_same_window"))
        cells = cells.join(individual, on=MATCH_WINDOW + ["concept"], how="left", nulls_equal=True, validate="m:1")
        cells = cells.with_columns(
            (pl.col("missing") & (pl.col("window") == "quarter") & pl.col("annual_reported_available").fill_null(False)).alias("annual_available_quarter_missing"),
            (pl.col("missing") & (pl.col("concept") == self.profit) & pl.col("revenue_available_same_window").fill_null(False)).alias("revenue_without_net_income"),
            (pl.col("missing") & (pl.col("scope") == "consolidated") & pl.col("individual_available_same_window").fill_null(False)).alias("individual_without_consolidated"),
            pl.lit(CONTRACT_VERSION).alias("continuity_contract"),
        ).sort(KEY)
        patterns = self._patterns(cells)
        summary = cells.group_by(SERIES).agg(
            pl.col("applicable").sum().alias("expected_periods"),
            (pl.col("applicable") & pl.col("available")).sum().alias("available_periods"),
            *[pl.col(col).sum().alias(col) for col in ["missing", "internal_gap", "trailing_gap", "leading_gap", "never_available",
                "expectation_unresolved", "annual_available_quarter_missing", "recurring_missing_q4", "published_missing_from_product"]],
            pl.col("reference_date").filter(pl.col("applicable")).min().alias("first_expected"),
            pl.col("expected_end").max(), pl.col("first_available").min(), pl.col("last_available").max(),
            pl.col("reason_code").drop_nulls().unique().sort().alias("residual_reasons"),
        ).sort(SERIES)
        return ContinuityResult(cells, summary, patterns, aliases, outside, {
            "contract": CONTRACT_VERSION, "config": self.config, "imputation": False,
            "calendar_inferred": False, "scope_substitution": False, "source_validation_inferred": False,
            "alias_rows_excluded": aliases.height, "value_rows_outside_grid": outside.height,
            "counts_unit": "root concept / declared window / scope / expected observation",
        })

    @staticmethod
    def _patterns(cells):
        flags = ["internal_gap", "trailing_gap", "leading_gap", "never_available", "recurring_missing_q4",
                 "annual_available_quarter_missing", "revenue_without_net_income", "individual_without_consolidated",
                 "published_missing_from_product", "whole_period_without_basics"]
        return cells.select(KEY + ["is_basic", "reason_code", "explanation", "specific_diagnosis"] + flags).unpivot(
            on=flags, index=KEY + ["is_basic", "reason_code", "explanation", "specific_diagnosis"],
            variable_name="pattern", value_name="detected").filter(pl.col("detected")).drop("detected")

    @staticmethod
    def compare(before: ContinuityResult, after: ContinuityResult, family_expectations: pl.DataFrame | None = None):
        """Acceptance failures, not a rule to restore old data or suppress changes.

        A documented new restriction can be legitimate. A generic reason with
        no located evidence or concrete missing evidence cannot close it. Family
        expectations enumerate the externally investigated family members and
        their expected disposition, avoiding a pilot-only claim of resolution.
        """
        old, new = before.cells, after.cells
        joined = old.select(KEY + [pl.col("available").alias("before_available"),
                                 pl.col("internal_gap").alias("before_internal_gap"),
                                 pl.col("trailing_gap").alias("before_trailing_gap")]).join(
            new.select(KEY + ["available", "internal_gap", "trailing_gap", "specific_diagnosis", "published_missing_from_product",
                              "reason_code", "explanation"]), on=KEY, how="full", coalesce=True, nulls_equal=True, validate="1:1")
        checks = [
            (pl.col("before_available").is_not_null() & pl.col("available").is_null(), "expected_key_removed"),
            (pl.col("before_available").fill_null(False) & ~pl.col("available").fill_null(False) &
             ~pl.col("specific_diagnosis").fill_null(False), "available_value_lost_without_specific_diagnosis"),
            (((pl.col("internal_gap") & ~pl.col("before_internal_gap").fill_null(False)) |
              (pl.col("trailing_gap") & ~pl.col("before_trailing_gap").fill_null(False))) &
             ~pl.col("specific_diagnosis"), "new_continuity_gap_without_specific_diagnosis"),
            (pl.col("published_missing_from_product").fill_null(False), "usable_reported_value_missing_from_product"),
        ]
        issues = [joined.filter(expr).select(KEY + ["reason_code", "explanation"]).with_columns(pl.lit(code).alias("failure"))
                  for expr, code in checks]
        if family_expectations is not None and family_expectations.height:
            _required(family_expectations, KEY + ["family_id", "expected_outcome"], "Verificação de famílias")
            _unique(family_expectations, KEY + ["family_id"], "Verificação de famílias")
            if family_expectations.filter(~pl.col("expected_outcome").is_in(["available", "restricted_with_evidence", "investigation_documented"])).height:
                raise ContinuityValidationError("Resultado esperado de família não reconhecido")
            f = family_expectations.join(new.select(KEY + ["available", "specific_diagnosis", "reason_code", "explanation"]),
                                         on=KEY, how="left", nulls_equal=True, validate="m:1")
            failed = f.filter(pl.col("available").is_null() |
                ((pl.col("expected_outcome") == "available") & ~pl.col("available")) |
                ((pl.col("expected_outcome") == "restricted_with_evidence") & (pl.col("available") | ~pl.col("specific_diagnosis"))) |
                ((pl.col("expected_outcome") == "investigation_documented") & ~pl.col("specific_diagnosis")))
            issues.append(failed.select(KEY + ["reason_code", "explanation", "family_id"]).with_columns(pl.lit("family_application_incomplete").alias("failure")))
        return pl.concat(issues, how="diagonal_relaxed")

    @staticmethod
    def assert_acceptance(issues: pl.DataFrame):
        if issues.height:
            raise ContinuityValidationError("Falhas de cobertura: " + str(issues.group_by("failure").len().to_dicts()))


def execution_signature(*, config: Mapping, code_hashes: Mapping, input_hashes: Mapping) -> str:
    """Caller provides actual hashes; filename or an old receipt is not a hash."""
    if not code_hashes or not input_hashes:
        raise ContinuityValidationError("Assinatura exige hashes de código e entradas")
    for group in [code_hashes, input_hashes]:
        if any(not isinstance(v, str) or len(v) != 64 or any(c not in "0123456789abcdef" for c in v.lower()) for v in group.values()):
            raise ContinuityValidationError("Assinatura exige SHA-256 hexadecimal dos arquivos efetivamente usados")
    payload = {"contract": CONTRACT_VERSION, "config": dict(config),
               "code_hashes": dict(code_hashes), "input_hashes": dict(input_hashes)}
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False,
                                     separators=(",", ":"), allow_nan=False).encode("utf8")).hexdigest()


def assert_checkpoint_signature(stored_signature: str | None, expected_signature: str):
    if not stored_signature or stored_signature != expected_signature:
        raise ContinuityValidationError("Checkpoint incompatível com código, configuração ou entradas atuais; reprocessamento obrigatório")


def run_configured(config_path, output_directory, *, resume=True):
    """Execute/export a local JSON request, shared by CLI and interface.

    Input paths are relative to the configuration file. Existing outputs are
    reused only after code/config/input signature *and* output hashes agree.
    A failed acceptance gate is exported before the exception is raised.
    """
    from marketdata.utils.files import compute_file_sha256

    config_path = Path(config_path).resolve()
    output = Path(output_directory).resolve()
    config = json.loads(config_path.read_text(encoding="utf-8-sig"))
    if not isinstance(config, dict) or not config.get("expected") or not config.get("values"):
        raise ContinuityValidationError("Configuração requer expected e values, caminhos de Parquet")
    inputs = {}

    def located(label, value):
        path = Path(value)
        if not path.is_absolute():
            path = config_path.parent / path
        path = path.resolve()
        if not path.is_file() or path.suffix.lower() != ".parquet":
            raise ContinuityValidationError(f"{label}: arquivo Parquet não localizado: {path}")
        inputs[label] = {"path": str(path), "sha256": compute_file_sha256(path)}
        return path

    grid_path = located("expected", config["expected"])
    values_path = located("values", config["values"])
    baseline = config.get("baseline")
    old_paths = None
    if baseline:
        if not isinstance(baseline, dict) or not baseline.get("expected") or not baseline.get("values"):
            raise ContinuityValidationError("baseline requer expected e values")
        old_paths = (located("baseline_expected", baseline["expected"]), located("baseline_values", baseline["values"]))
    family_path = located("families", config["families"]) if config.get("families") else None
    code_hash = compute_file_sha256(Path(__file__))
    signature = execution_signature(config=config, code_hashes={"fundamental_continuity":code_hash},
                                    input_hashes={key:val["sha256"] for key,val in inputs.items()})
    manifest_path = output / "manifest.json"
    if output.exists():
        if not resume or not manifest_path.is_file():
            raise ContinuityValidationError("A saída já existe e não possui checkpoint reutilizável; escolha uma pasta nova")
        manifest = json.loads(manifest_path.read_text(encoding="utf8"))
        assert_checkpoint_signature(manifest.get("signature"), signature)
        for name, record in manifest.get("files", {}).items():
            path = output / name
            if path.parent != output or not path.is_file() or compute_file_sha256(path) != record["sha256"]:
                raise ContinuityValidationError(f"Saída alterada ou incompleta: {name}; evidência preservada")
        if manifest.get("state") == "complete":
            if manifest.get("acceptance_failures", 0) and config.get("fail_on_acceptance_errors", True):
                raise ContinuityValidationError(f"Falhas de aceitação preservadas em {output / 'acceptance.parquet'}")
            return manifest
    else:
        output.mkdir(parents=True)
        manifest = {"contract":CONTRACT_VERSION, "signature":signature, "state":"running",
                    "created_at":datetime.now(timezone.utc).isoformat(), "config":config,
                    "config_path":str(config_path), "code_sha256":code_hash, "inputs":inputs,
                    "output":str(output), "files":{}}

    def save_manifest():
        temporary = output / ("manifest." + uuid.uuid4().hex + ".tmp")
        with temporary.open("x", encoding="utf8") as handle:
            json.dump(manifest, handle, ensure_ascii=False, indent=2, allow_nan=False)
        os.replace(temporary, manifest_path)

    save_manifest()
    service = FundamentalContinuity(config.get("service", {}))
    result = service.evaluate(pl.read_parquet(grid_path), pl.read_parquet(values_path))
    tables = {"cells":result.cells, "summary":result.summary, "patterns":result.patterns,
              "aliases":result.aliases, "outside_expected_grid":result.outside_expected_grid}
    if old_paths:
        before = service.evaluate(pl.read_parquet(old_paths[0]), pl.read_parquet(old_paths[1]))
        tables["acceptance"] = service.compare(before, result, pl.read_parquet(family_path) if family_path else None)
    elif family_path:
        raise ContinuityValidationError("families requer baseline explícito para validar aplicação das correções")
    csv_tables = config.get("csv_tables", ["summary"])
    if not isinstance(csv_tables, list) or set(csv_tables) - set(tables):
        raise ContinuityValidationError("csv_tables contém nome de tabela não reconhecido")
    for table, frame in tables.items():
        formats = ["parquet", "csv"] if table in csv_tables else ["parquet"]
        for extension in formats:
            name = f"{table}.{extension}"
            if name in manifest["files"]:
                continue
            destination = output / name
            if destination.exists():
                raise ContinuityValidationError(f"Arquivo sem recibo encontrado: {name}; não será sobrescrito")
            temporary = output / (name + "." + uuid.uuid4().hex + ".tmp")
            if extension == "parquet":
                frame.write_parquet(temporary)
            else:
                nested = [col for col,dtype in frame.schema.items() if dtype.is_nested()]
                serial = frame.with_columns([pl.col(col).map_elements(
                    lambda v: json.dumps(v.to_list() if isinstance(v, pl.Series) else v, ensure_ascii=False, default=str),
                    return_dtype=pl.String).alias(col) for col in nested])
                serial.write_csv(temporary)
            os.replace(temporary, destination)
            manifest["files"][name] = {"sha256":compute_file_sha256(destination), "rows":frame.height,
                                       "bytes":destination.stat().st_size}
            save_manifest()
    manifest.update(state="complete", completed_at=datetime.now(timezone.utc).isoformat(),
                    metadata=result.metadata, acceptance_failures=tables.get("acceptance", pl.DataFrame()).height)
    save_manifest()
    if manifest["acceptance_failures"] and config.get("fail_on_acceptance_errors", True):
        raise ContinuityValidationError(f"Falhas de aceitação registradas em {output / 'acceptance.parquet'}")
    return manifest
