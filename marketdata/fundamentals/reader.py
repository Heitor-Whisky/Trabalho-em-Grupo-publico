"""The single read layer over a delivered panel: one value, a series, a cross-section, a company sheet, the source of a cell and the dictionary.

Lazy polars scans, so a query reads only the rows and columns it needs. calculation_json is 48 of the 52 GB of the lineage file and is read only by provenance(full=True).

as_of: a cell is known from result_available_from when disponibilidade_temporal has it, else from knowledge_date. A release holds one vintage per cell, so as_of hides what was not yet known
but does not bring back what a later revision replaced. Restated, single-basis and forward-looking columns carry later information and are refused under as_of.
"""
import difflib
import re
from dataclasses import dataclass
from typing import Iterable, Optional, Union

import polars as pl

from marketdata.api import QueryResult
from marketdata.fundamentals.derived import REGISTRY, Indicator, ad_hoc, validate
from marketdata.fundamentals.instruments import Instruments, plain
from marketdata.fundamentals.release import ANCHOR, Release, ReleaseError, open_release

KEY = ["company_id", "reference_date"]
FORWARD = re.compile(r"_(3|6|12)m$")
LOOK_AHEAD_NAMES = {"occurrence_end"}
SHEET = ["revenue_ttm", "ebit_ttm", "ebitda_ttm", "net_income_total_ttm", "cfo_ttm", "assets", "equity_total", "net_debt_identified", "ebit_margin_ttm", "ebitda_margin", "net_margin_ttm",
         "roe_total_ttm", "roa_ttm", "asset_turnover_ttm", "net_debt_ebitda"]
ALL = ["pit", "restated"]
Variables = Union[str, Iterable[str]]


class QueryError(ValueError):
    """The query cannot be answered as asked."""


def is_look_ahead(column: str) -> bool:
    return "restated" in column or "single_basis" in column or bool(FORWARD.search(column)) or column in LOOK_AHEAD_NAMES


class Result(QueryResult):
    """A table stamped with the release that produced it."""

    def __init__(self, df: pl.DataFrame, release: str, as_of: Optional[str] = None):
        super().__init__(df)
        self.release, self.as_of = release, as_of

    def __repr__(self) -> str:
        return f"Result(release={self.release}, as_of={self.as_of}, linhas={len(self)})\n{self.data}"


@dataclass(frozen=True)
class Value:
    company_id: str
    variable: str
    value: object
    reference_date: Optional[str]
    known_from: Optional[str]
    document: Optional[str]
    release: str
    as_of: Optional[str]
    gap: Optional[str] = None


@dataclass(frozen=True)
class Sheet:
    identity: dict
    coverage: dict
    indicators: pl.DataFrame
    release: str
    as_of: Optional[str]


class Fundamentals:
    def __init__(self, release: Union[str, Release] = ANCHOR):
        self.release = open_release(release) if isinstance(release, str) else release
        self.schema = pl.read_parquet_schema(self.release.path("panel"))
        self.instruments = Instruments(self.release)
        self._dictionary = None
        self._availability = None
        self.indicators = dict(REGISTRY)

    def define(self, name: str, expression: str, definition: str = "", unit: str = "") -> Indicator:
        """An indicator for this session, used by name in every query. For the permanent catalog, see derived.register."""
        self.indicators[name] = validate(Indicator(name, expression, definition, unit), self.schema)
        return self.indicators[name]

    def _indicator(self, name: str) -> Optional[Indicator]:
        found = self.indicators.get(name) or ad_hoc(name)
        return validate(found, self.schema) if found else None

    @property
    def dictionary(self) -> pl.DataFrame:
        if self._dictionary is None:
            self._dictionary = pl.read_parquet(self.release.path("dictionary"))
        return self._dictionary

    @property
    def availability(self) -> pl.DataFrame:
        if self._availability is None:
            frame = pl.read_parquet(self.release.path("availability"), columns=KEY + ["variable", "result_available_from"])
            self._availability = frame.with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10), pl.col("result_available_from").cast(pl.String).str.slice(0, 10))
        return self._availability

    def _panel(self) -> pl.LazyFrame:
        return pl.scan_parquet(self.release.path("panel")).with_columns(pl.col("reference_date").str.slice(0, 10), pl.col("knowledge_date").str.slice(0, 10))

    def _check(self, variables: Variables, as_of: Optional[str]) -> list:
        names = [variables] if isinstance(variables, str) else list(variables)
        for name in names:
            indicator = self._indicator(name) if name not in self.schema else None
            if indicator:
                self._check(list(indicator.operands), as_of)
                continue
            if name not in self.schema:
                near = difflib.get_close_matches(name, list(self.schema), n=4, cutoff=0.6)
                raise QueryError(f"variável desconhecida: {name}" + (f"; quis dizer {', '.join(near)}?" if near else "; use search_dictionary"))
            if as_of and is_look_ahead(name):
                raise QueryError(f"{name} usa informação posterior à data e não pode ser lida com as_of")
        return names

    def _company(self, identifier: str, on: Optional[str] = None) -> str:
        return self.instruments.resolve(identifier, on)

    def _basis(self, name: str, basis: str) -> str:
        if basis not in ALL:
            raise QueryError(f"basis desconhecida: {basis}")
        if basis == "pit":
            return name
        restated = name + "_restated"
        if restated not in self.schema:
            raise QueryError(f"{name} não tem coluna reapresentada")
        return restated

    def _long(self, company_id: str, names: list, start: Optional[str], end: Optional[str]) -> pl.DataFrame:
        """Long rows of panel columns and indicators. An indicator is known from the latest of its operands, and null when one is."""
        indicators = {n: self._indicator(n) for n in names if n not in self.schema}
        plain_names = [n for n in names if n not in indicators]
        operands = sorted({o for i in indicators.values() for o in i.operands})
        wanted = list(dict.fromkeys(plain_names + operands))
        base = self._cells(company_id, wanted, start, end)
        frames = [base.filter(pl.col("variable").is_in(plain_names))] if plain_names else []
        if indicators:
            index = KEY + ["observation_document"]
            wide = base.pivot(on="variable", index=index, values="value")
            dates = base.select(*KEY, "variable", "known_from").unique().pivot(on="variable", index=KEY, values="known_from")
            for name, indicator in indicators.items():
                used = list(indicator.operands)
                known = dates.select(*KEY, pl.max_horizontal(used).alias("known_from"))
                frames.append(wide.select(*index, pl.lit(name).alias("variable"), indicator.expr().alias("value")).join(known, on=KEY).select(base.columns))
        return pl.concat(frames)

    def _cells(self, company_id: str, names: list, start: Optional[str], end: Optional[str]) -> pl.DataFrame:
        frame = self._panel().filter(pl.col("company_id") == company_id)
        if start:
            frame = frame.filter(pl.col("reference_date") >= start)
        if end:
            frame = frame.filter(pl.col("reference_date") <= end)
        numeric = all(self.schema[n].is_numeric() for n in names)
        wide = frame.select(*KEY, "knowledge_date", "observation_document", *[pl.col(n).cast(pl.Float64 if numeric else pl.String) for n in names]).collect()
        long = wide.unpivot(on=names, index=KEY + ["knowledge_date", "observation_document"], variable_name="variable", value_name="value")
        return (long.join(self.availability, on=KEY + ["variable"], how="left").with_columns(pl.coalesce("result_available_from", "knowledge_date").alias("known_from"))
                .drop("result_available_from", "knowledge_date"))

    def series(self, company: str, variables: Variables, start: Optional[str] = None, end: Optional[str] = None, as_of: Optional[str] = None) -> Result:
        """Long table: reference_date, variable, value, known_from and the document of the observation. Under as_of, a cell not yet known comes as a missing row."""
        names = self._check(variables, as_of)
        company_id = self._company(company, end or as_of)
        long = self._long(company_id, names, start, end)
        if as_of:
            long = long.filter(pl.col("known_from") <= as_of)
        return Result(long.sort("variable", "reference_date"), self.release.name, as_of)

    def value(self, company: str, variable: str, reference: Optional[str] = None, as_of: Optional[str] = None, basis: str = "pit", allow_stale: bool = False) -> Value:
        """One cell: at ``reference``, or the latest statement known at ``as_of`` (the latest of the release without it). An empty cell comes as None with the gap cause: an old value is not
        passed off as current. ``allow_stale`` returns the latest non-null value instead, and reference_date says how old it is."""
        if as_of and basis != "pit":
            raise QueryError("basis='restated' usa informação posterior e não aceita as_of")
        column = self._basis(variable, basis)
        self._check(column, as_of)
        company_id = self._company(company, reference or as_of)
        long = self._long(company_id, [column], reference, reference)
        if as_of:
            long = long.filter(pl.col("known_from") <= as_of)
        rows = (long.filter(pl.col("value").is_not_null()) if allow_stale else long).sort("reference_date")
        if rows.is_empty():
            return Value(company_id, variable, None, reference, None, None, self.release.name, as_of, self._gap(company_id, variable, reference))
        r = rows.row(-1, named=True)
        gap = self._gap(company_id, variable, r["reference_date"]) if r["value"] is None else None
        return Value(company_id, variable, r["value"], r["reference_date"], r["known_from"], r["observation_document"], self.release.name, as_of, gap)

    def _gap(self, company_id: str, variable: str, reference: Optional[str]) -> Optional[str]:
        """Why a cell is empty: the panel's gap cause, or the reasons in the lineage for the columns without one."""
        column = f"{variable}__gap_cause"
        if reference is None or variable not in self.schema:
            return None
        if column in self.schema:
            found = self._panel().filter((pl.col("company_id") == company_id) & (pl.col("reference_date") == reference)).select(column).collect()
            return found[column][0] if found.height else None
        try:
            rows = self.provenance(company_id, reference, variable).data
        except ReleaseError:
            return None
        return "; ".join(rows["reasons"][0]) or None if rows.height and rows["reasons"][0] is not None else None

    def cross_section(self, variables: Variables, reference: Optional[str] = None, as_of: Optional[str] = None, where: Optional[pl.Expr] = None, max_age_days: Optional[int] = None) -> Result:
        """One row per company, with name, sector and ticker. At ``reference``: that date. Under ``as_of``: each company's latest statement known then, with cells not yet known set to null.
        Without either, each company's latest statement. Such a row may be years old, from a company that stopped filing: ``max_age_days`` drops the statements older than that on the date."""
        if reference and as_of:
            raise QueryError("informe reference ou as_of, não os dois")
        names = self._check(variables, as_of)
        indicators = [self._indicator(n) for n in names if n not in self.schema]
        stored = [n for n in names if n in self.schema] + [o for i in indicators for o in i.operands]
        columns = list(dict.fromkeys(KEY + ["knowledge_date"] + [n for n in stored if n not in KEY]))
        frame = self._panel().select(columns)
        if reference:
            rows = frame.filter(pl.col("reference_date") == reference).collect()
        else:
            known = frame.filter(pl.col("knowledge_date") <= as_of) if as_of else frame
            rows = known.sort("reference_date").group_by("company_id", maintain_order=True).last().collect()
        if as_of:
            rows = self._hide_unknown(rows, [c for c in columns if c not in KEY + ["knowledge_date"]], as_of)
        rows = rows.with_columns(*[i.expr() for i in indicators])
        on = reference or as_of or rows["reference_date"].max()
        if max_age_days is not None:
            rows = rows.filter((pl.lit(on).str.to_date() - pl.col("reference_date").str.to_date()).dt.total_days() <= max_age_days)
        tickers = [self.instruments.ticker_at(c, on) for c in rows["company_id"].to_list()] if rows.height else []
        identity = self.instruments.companies.select("company_id", "name", "sector")
        out = rows.join(identity, on="company_id", how="left").with_columns(pl.Series("ticker", tickers, dtype=pl.String))
        if where is not None:
            out = out.filter(where)
        return Result(out.select("company_id", "ticker", "name", "sector", "reference_date", "knowledge_date", *[n for n in names if n not in KEY]).sort("company_id"), self.release.name, as_of)

    def _hide_unknown(self, rows: pl.DataFrame, names: list, as_of: str) -> pl.DataFrame:
        late = self.availability.filter(pl.col("variable").is_in(names) & (pl.col("result_available_from") > as_of))
        for name in late["variable"].unique().to_list():
            hidden = late.filter(pl.col("variable") == name).select(KEY).with_columns(pl.lit(True).alias("@oculta"))
            rows = rows.join(hidden, on=KEY, how="left").with_columns(pl.when(pl.col("@oculta").is_null()).then(pl.col(name)).otherwise(None).alias(name)).drop("@oculta")
        return rows

    def company_sheet(self, company: str, as_of: Optional[str] = None) -> Sheet:
        company_id = self._company(company, as_of)
        names = [n for n in SHEET if n in self.schema]
        rows = self._panel().filter(pl.col("company_id") == company_id).select("reference_date", "knowledge_date").collect()
        if as_of:
            rows = rows.filter(pl.col("knowledge_date") <= as_of)
        on = as_of or rows["reference_date"].max()
        row = self.instruments.companies.filter(pl.col("company_id") == company_id).row(0, named=True)
        identity = {"company_id": company_id, "name": row["name"], "cvm": row["codigo_cvm"], "cnpj": row["cnpj"], "sector": row["sector"], "situation": row["situacao"],
                    "tickers": self.instruments.tickers_at(company_id, on) if on else [], "tickers_ever": sorted(self.instruments.intervals.filter(pl.col("company_id") == company_id)["ticker"].unique().to_list())}
        coverage = {"references": rows.height, "first": rows["reference_date"].min(), "last": rows["reference_date"].max()}
        indicators = (self.series(company_id, names, as_of=as_of).data.filter(pl.col("value").is_not_null()).sort("reference_date").group_by("variable", maintain_order=True).last()
                      .join(self.dictionary.select(pl.col("variable"), "label", "unit"), on="variable", how="left").select("variable", "label", "value", "unit", "reference_date", "known_from").sort("variable"))
        return Sheet(identity, coverage, indicators, self.release.name, as_of)

    def provenance(self, company: str, reference: str, variable: str, full: bool = False) -> Result:
        """How the cell was computed: status, route, documents, reasons and hypotheses from the lineage. full=True adds calculation_json."""
        company_id = self._company(company, reference)
        columns = KEY + ["variable", "value", "status", "reasons", "formula", "calculation_route", "observation_document", "component_documents", "knowledge_date", "hypotheses_json"]
        scan = pl.scan_parquet(self.release.path("lineage"))
        present = [c for c in columns + (["calculation_json"] if full else []) if c in scan.collect_schema()]
        rows = (scan.filter((pl.col("company_id") == company_id) & (pl.col("variable") == variable)).select(present).with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))
                .filter(pl.col("reference_date") == reference).collect())
        return Result(rows, self.release.name)

    def search_dictionary(self, text: str, limit: int = 30) -> Result:
        """Variables whose name, label or definition has every word of ``text``, ignoring case and accents; variables that exist in the panel come first."""
        words = [w for w in plain(text).split() if len(w) > 2]
        frame = self.dictionary.with_columns(pl.concat_str([pl.col(c).fill_null("") for c in ("variable", "label", "definition")], separator=" ").map_elements(plain, return_dtype=pl.String).alias("@texto"),
                                             pl.col("variable").is_in(list(self.schema)).alias("no_painel"))
        for word in words:
            frame = frame.filter(pl.col("@texto").str.contains(word.replace("_", " "), literal=True) | pl.col("variable").str.to_uppercase().str.contains(word, literal=True))
        return Result(frame.sort("no_painel", "variable", descending=[True, False]).head(limit).select("variable", "label", "unit", "definition", "formula", "no_painel"), self.release.name)
