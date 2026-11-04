"""The single read layer over a delivered panel: one value, a series, a cross-section, a company sheet, the source of a cell and the dictionary.

Lazy polars scans, so a query reads only the rows and columns it needs. calculation_json is 48 of the 52 GB of the lineage file and is read only by provenance(full=True).

as_of is an allowlist (columns.py): only accounting cells, labels of the statement and market columns are served at a past date, anything unclassified is refused. A statement counts from its
knowledge_date. An accounting cell can come later than its statement: conhecimento_celulas holds those, from the delivery dates of the cell's own documents. A market column counts from
selection_knowledge_date, because some windows end years after the statement. A release holds one vintage per cell, so as_of hides what was not yet known but does not bring back what a later
revision replaced.

Market columns are measured on one instrument, which can be another class than the ticker asked for: every result with one of them says which, in provider_symbol.
"""
import csv
import difflib
from dataclasses import dataclass
from datetime import datetime
from typing import Iterable, Optional, Union

import polars as pl

from marketdata.api import QueryResult
from marketdata.fundamentals import catalog  # noqa: F401  (fills REGISTRY)
from marketdata.fundamentals.columns import LABEL_SUFFIX, NUMBERS_AT_A_DATE, REFUSALS, SAFE_AT_A_DATE, labelled_cell
from marketdata.fundamentals.derived import REGISTRY, Indicator, IndicatorError, ad_hoc, validate
from marketdata.fundamentals.instruments import Instruments, plain
from marketdata.fundamentals.release import ANCHOR, QueryError, Release, ReleaseError, iso_day, open_release

KEY = ["company_id", "reference_date"]
SHEET = ["revenue_ttm", "ebit_ttm", "ebitda_ttm", "net_income_total_ttm", "cfo_ttm", "assets", "equity_total", "net_debt_identified", "ebit_margin_ttm", "ebitda_margin", "net_margin_ttm",
         "roe_total_ttm", "roa_ttm", "asset_turnover_ttm", "net_debt_ebitda"]
NOT_KNOWN = "nao_conhecido_na_data"
NO_VALUE = "sem_valor_na_data"
NO_STATEMENT = "sem_demonstrativo"
EMPTY_OPERAND = "operando_vazio"
UNDEFINED = "resultado_indefinido"
RESERVED = {"company_id", "ticker", "provider_symbol", "current_name", "current_sector", "reference_date", "knowledge_date", "variable", "value", "known_from", "route", "observation_document"}
Variables = Union[str, Iterable[str]]


def text_lists(frame: pl.DataFrame) -> pl.DataFrame:
    """List columns as text, for CSV and for long tables."""
    lists = [c for c, t in frame.schema.items() if isinstance(t, pl.List)]
    return frame.with_columns(pl.col(c).cast(pl.List(pl.String)).list.join("; ") for c in lists) if lists else frame


class Result(QueryResult):
    """A table stamped with the release that produced it."""

    def __init__(self, df: pl.DataFrame, release: str, as_of: Optional[str] = None, total: Optional[int] = None):
        super().__init__(df)
        self.release, self.as_of, self.total = release, as_of, df.height if total is None else total

    def to_csv(self, path) -> None:
        text_lists(self.data).write_csv(path)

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
    route: Optional[str] = None
    provider_symbol: Optional[str] = None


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
        with self.release.path("columns").open(encoding="utf8", newline="") as handle:
            self.classes = {r["coluna"]: r["classe"] for r in csv.DictReader(handle)}
        self.instruments = Instruments(self.release)
        taken = sorted(set(REGISTRY) & (set(self.schema) | RESERVED))
        if taken:
            raise IndicatorError(f"indicadores do catálogo com nome de coluna: {taken}")
        self.indicators = dict(REGISTRY)
        self._dictionary = self._knowledge = self._restated = None

    def define(self, name: str, expression: str, definition: str = "", unit: str = "") -> Indicator:
        """An indicator for this session, used by name in every query. For the permanent catalog, see derived.register."""
        if name in self.schema or name in RESERVED:
            raise IndicatorError(f"{name} já é coluna do painel ou da resposta")
        if name in REGISTRY:
            raise IndicatorError(f"{name} já está no catálogo")
        if ad_hoc(name):
            raise IndicatorError(f"nome inválido: {name!r}")
        self.indicators[name] = validate(Indicator(name, expression, definition, unit), self.schema, self.classes)
        return self.indicators[name]

    def _indicator(self, name: str) -> Optional[Indicator]:
        found = self.indicators.get(name) or ad_hoc(name)
        return validate(found, self.schema, self.classes) if found else None

    @property
    def dictionary(self) -> pl.DataFrame:
        if self._dictionary is None:
            self._dictionary = pl.read_parquet(self.release.path("dictionary"))
        return self._dictionary

    @property
    def knowledge(self) -> pl.DataFrame:
        """(company_id, reference_date, variable, known_from) of the accounting cells known after their statement."""
        if self._knowledge is None:
            self._knowledge = pl.read_parquet(self.release.path("knowledge"))
        return self._knowledge

    @property
    def restated_knowledge(self) -> Optional[pl.DataFrame]:
        """Date and documents of the restated cells; None when the release does not pin the file. A pinned file that is missing is an error."""
        if "restated_knowledge" not in self.release.files:
            return None
        if self._restated is None:
            frame = pl.read_parquet(self.release.path("restated_knowledge"), columns=KEY + ["variable", "restated_available_from", "restated_documents"])
            self._restated = frame.with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10), pl.col("restated_available_from").cast(pl.String).str.slice(0, 10))
        return self._restated

    def _panel(self) -> pl.LazyFrame:
        return pl.scan_parquet(self.release.path("panel")).with_columns(pl.col("reference_date").str.slice(0, 10), pl.col("knowledge_date").str.slice(0, 10))

    def _check(self, variables: Variables, as_of: Optional[str]) -> list:
        names = list(dict.fromkeys([variables] if isinstance(variables, str) else variables))
        for name in names:
            indicator = self._indicator(name) if name not in self.schema else None
            if indicator:
                self._check(list(indicator.operands), as_of)
                continue
            if name not in self.schema:
                near = difflib.get_close_matches(name, list(self.schema), n=4, cutoff=0.6)
                raise QueryError(f"variável desconhecida: {name}" + (f"; quis dizer {', '.join(near)}?" if near else "; use search_dictionary"))
            kind = self.classes.get(name, "diagnostico")
            if kind == "chave":
                raise QueryError(f"{name} identifica a linha e já vem na resposta; para o ticker na data, use instruments.ticker_at")
            if as_of and kind not in SAFE_AT_A_DATE:
                raise QueryError(f"{name} não pode ser lida com as_of: {REFUSALS[kind]}")
        return names

    def _company(self, identifier: str, on: Optional[str] = None) -> str:
        return self.instruments.resolve(identifier, on)

    def _basis(self, name: str, basis: str) -> str:
        if basis not in ("pit", "restated"):
            raise QueryError(f"basis desconhecida: {basis}")
        if basis == "pit":
            return name
        restated = name + "_restated"
        if restated not in self.schema:
            raise QueryError(f"{name} não tem coluna reapresentada")
        return restated

    def _route(self, name: str) -> Optional[str]:
        return f"{name}__route_class" if f"{name}__route_class" in self.schema else None

    def _cells(self, company_id: str, names: list, start: Optional[str], end: Optional[str]) -> pl.DataFrame:
        """Long rows of panel columns, with the statement's date, the cell's known_from and, where the panel has them, the route and the instrument."""
        frame = self._panel().filter(pl.col("company_id") == company_id)
        if start:
            frame = frame.filter(pl.col("reference_date") >= start)
        if end:
            frame = frame.filter(pl.col("reference_date") <= end)
        kinds = {self.schema[n].is_numeric() for n in names}
        if len(kinds) > 1:
            raise QueryError(f"colunas numéricas e não numéricas juntas: peça separado ({', '.join(names)})")
        routes = {self._route(n): n for n in names if self._route(n)}
        wide = text_lists(frame.with_columns(pl.col("selection_knowledge_date").alias("@selecao"), pl.col("provider_symbol").alias("@simbolo"))
                          .select(*KEY, "knowledge_date", "observation_document", "@selecao", "@simbolo", *names, *routes).collect())
        if kinds == {True}:
            wide = wide.with_columns(pl.col(n).cast(pl.Float64) for n in names)
        elif len({str(wide.schema[n]) for n in names}) > 1:
            wide = wide.with_columns(pl.col(n).cast(pl.String) for n in names)
        index = KEY + ["knowledge_date", "observation_document", "@selecao", "@simbolo"]
        long = wide.drop(*routes).unpivot(on=names, index=index, variable_name="variable", value_name="value")
        if routes:
            route = wide.select(*KEY, *routes).rename(routes).unpivot(on=list(routes.values()), index=KEY, variable_name="variable", value_name="route")
            long = long.join(route, on=KEY + ["variable"], how="left")
        else:
            long = long.with_columns(pl.lit(None, pl.String).alias("route"))
        return self._known_from(long)

    def _known_from(self, long: pl.DataFrame) -> pl.DataFrame:
        """A cell's date, by class. Accounting cells and labels count from the statement or the cell's own later date; a label of a cell follows that cell. Market columns count from the selection;
        restated cells from their restatement. Every other class has no date here, and known_from stays empty instead of showing the statement's. A market row with no selection is empty, not
        unknown, so it counts from the statement. A document is cited only where the number is in it: the statement for accounting cells and labels, the restating documents for restated cells.
        Single-basis cells cite none, since a row holds either basis; market, forward return, ICPC 09, comparison and diagnostic columns cite none either. Market and forward-return columns name
        their instrument in provider_symbol: the base takes the return with the row's provider_symbol (estimation_preparation, source_provider_symbol)."""
        kind = pl.col("variable").replace_strict(self.classes, default="diagnostico", return_dtype=pl.String)
        out = long.with_columns((kind == "mercado").alias("@mercado"), (kind == "reapresentado").alias("@reap"), kind.is_in(sorted(NUMBERS_AT_A_DATE)).alias("@contabil"), (kind == "base_unica").alias("@unica"),
                                pl.col("variable").str.replace("_restated$", "").alias("@base"), pl.col("variable").str.replace(LABEL_SUFFIX.pattern, "").alias("@celula"))
        late = self.knowledge.rename({"known_from": "@late", "variable": "@celula"})
        out = out.join(late, on=KEY + ["@celula"], how="left")
        restated = self.restated_knowledge
        if restated is None:
            out = out.with_columns(pl.lit(None, pl.String).alias("restated_available_from"), pl.lit(None, pl.String).alias("@docs"))
        else:
            docs = restated.with_columns(pl.col("restated_documents").cast(pl.List(pl.String)).list.join("; ").replace("", None).alias("@docs")).drop("restated_documents").rename({"variable": "@base"})
            out = out.join(docs, on=KEY + ["@base"], how="left")
        return (out.with_columns(pl.when("@mercado").then(pl.coalesce(pl.col("@selecao").str.slice(0, 10), "knowledge_date")).when("@reap").then(pl.col("restated_available_from"))
                                 .when("@contabil").then(pl.coalesce("@late", "knowledge_date")).alias("known_from"),
                                 pl.when("@reap").then(pl.col("@docs")).when("@contabil").then(pl.col("observation_document")).alias("observation_document"),
                                 pl.when(pl.col("@mercado") | (kind == "futuro")).then(pl.col("@simbolo")).alias("provider_symbol"))
                .drop("@mercado", "@reap", "@contabil", "@unica", "@base", "@celula", "@late", "@docs", "@selecao", "@simbolo", "restated_available_from", strict=False))

    def _long(self, company_id: str, names: list, start: Optional[str], end: Optional[str]) -> pl.DataFrame:
        """Long rows of panel columns and indicators. An indicator is known from the latest of its operands, and null when one is."""
        indicators = {n: self._indicator(n) for n in names if n not in self.schema}
        stored = [n for n in names if n not in indicators]
        operands = sorted({o for i in indicators.values() for o in i.operands})
        base = self._cells(company_id, list(dict.fromkeys(stored + operands)), start, end)
        frames = [base.filter(pl.col("variable").is_in(stored))] if stored else []
        if indicators and base.height:
            index = KEY + ["knowledge_date"]
            values = base.select(*index, "variable", "value").pivot(on="variable", index=index, values="value")
            dates = base.select(*KEY, "variable", "known_from").pivot(on="variable", index=KEY, values="known_from")
            routes = base.select(*KEY, "variable", "route").pivot(on="variable", index=KEY, values="route")
            documents = base.select(*KEY, "variable", "observation_document").pivot(on="variable", index=KEY, values="observation_document")
            for name, i in indicators.items():
                used = list(i.operands)
                known = dates.select(*KEY, pl.when(pl.any_horizontal(pl.col(used).is_null())).then(None).otherwise(pl.max_horizontal(used)).alias("known_from"))
                route = routes.select(*KEY, pl.concat_list(used).list.drop_nulls().list.unique().list.sort().list.join("+").alias("route")).with_columns(pl.col("route").replace("", None))
                document = documents.select(*KEY, pl.concat_list(used).list.drop_nulls().list.join("; ").str.split("; ").list.unique().list.sort().list.join("; ").replace("", None).alias("observation_document"))
                frames.append(values.select(*index, pl.lit(name).alias("variable"), i.expr().alias("value")).join(known, on=KEY).join(route, on=KEY).join(document, on=KEY)
                              .with_columns(pl.lit(None, pl.String).alias("provider_symbol")).select(base.columns))
        return pl.concat(frames) if frames else base.head(0)

    def series(self, company: str, variables: Variables, start: Optional[str] = None, end: Optional[str] = None, as_of: Optional[str] = None) -> Result:
        """Long table: reference_date, variable, value, known_from, the document, the route and, for market columns, the instrument. Under as_of, a cell not yet known is left out; an empty one stays."""
        as_of, start, end = iso_day(as_of, "as_of"), iso_day(start, "inicio"), iso_day(end, "fim")
        names = self._check(variables, as_of)
        company_id = self._company(company, end or as_of)
        long = self._long(company_id, names, start, end)
        if as_of:
            long = long.filter(pl.col("known_from").is_null() | (pl.col("known_from") <= as_of))
        return Result(long.drop("knowledge_date").sort("variable", "reference_date"), self.release.name, as_of)

    def value(self, company: str, variable: str, reference: Optional[str] = None, as_of: Optional[str] = None, basis: str = "pit", allow_stale: bool = False) -> Value:
        """One cell of the latest statement known at ``as_of``, or of ``reference``; the latest of the release without either. An empty cell comes as None with the reason in gap, never as an
        older value: nao_conhecido_na_data when no statement is known then, or the cell came later; sem_demonstrativo, without as_of only, when the release has no statement at that date, because
        under as_of it would tell who never files; and for an indicator operando_vazio or resultado_indefinido (zero denominator, pos of a non-positive value, overflow). ``allow_stale`` returns the latest non-null value known instead, and reference_date says how old it is."""
        as_of, reference = iso_day(as_of, "as_of"), iso_day(reference, "reference")
        if as_of and basis != "pit":
            raise QueryError("basis='restated' usa informação posterior e não aceita as_of")
        column = self._basis(variable, basis)
        self._check(column, as_of)
        company_id = self._company(company, reference or as_of)
        rows = self._long(company_id, [column], reference, reference).sort("reference_date")
        if as_of:
            rows = rows.filter(pl.col("knowledge_date") <= as_of)
        stamp = {"release": self.release.name, "as_of": as_of}
        if rows.is_empty():
            return Value(company_id, variable, None, reference, None, None, gap=NOT_KNOWN if as_of else NO_STATEMENT, **stamp)
        hidden = (pl.col("known_from") > as_of).fill_null(False) if as_of else pl.lit(False)
        if allow_stale:
            usable = rows.filter(pl.col("value").is_not_null() & ~hidden)
            rows = usable if usable.height else rows
        r = rows.with_columns(hidden.alias("@oculta")).row(-1, named=True)
        if r["@oculta"]:
            return Value(company_id, variable, None, r["reference_date"], None, None, gap=NOT_KNOWN, **stamp)
        gap = None
        if r["value"] is None:
            if column not in self.schema:
                gap = self._indicator_gap(company_id, column, r["reference_date"])
            else:
                gap = NO_VALUE if as_of else self._gap(company_id, column, r["reference_date"]) or NO_VALUE
        return Value(company_id, variable, r["value"], r["reference_date"], r["known_from"], r["observation_document"], gap=gap, route=r["route"] or None, provider_symbol=r["provider_symbol"], **stamp)

    def _indicator_gap(self, company_id: str, name: str, reference: str) -> str:
        operands = self._cells(company_id, list(self._indicator(name).operands), reference, reference)
        return EMPTY_OPERAND if operands["value"].null_count() else UNDEFINED

    def _gap(self, company_id: str, variable: str, reference: Optional[str]) -> Optional[str]:
        """Why a cell is empty: the panel's gap cause, or the reasons in the lineage for the columns without one. Final diagnoses: never used under as_of."""
        column = f"{variable}__gap_cause"
        if reference is None or variable not in self.schema:
            return None
        if column in self.schema:
            found = self._panel().filter((pl.col("company_id") == company_id) & (pl.col("reference_date") == reference)).select(column).collect()
            if found.height and found[column][0] is not None:
                return found[column][0]
        try:
            rows = self.provenance(company_id, reference, variable).data
        except (ReleaseError, QueryError):
            return None
        return "; ".join(rows["reasons"][0]) or None if rows.height and rows["reasons"][0] is not None else None

    def cross_section(self, variables: Variables, reference: Optional[str] = None, as_of: Optional[str] = None, where: Optional[pl.Expr] = None, max_age_days: Optional[int] = None) -> Result:
        """One row per company, with the ticker on the date and today's name and sector (current_name, current_sector: not dated, so not for a point-in-time filter). At ``reference``: that date.
        Under ``as_of``: each company's latest statement known then, with cells not yet known set to null. Without either, each company's latest statement. Such a row may be years old, from a
        company that stopped filing: ``max_age_days`` drops the statements older than that on the date. With a market column, provider_symbol says the instrument it was measured on."""
        reference, as_of = iso_day(reference, "reference"), iso_day(as_of, "as_of")
        if reference and as_of:
            raise QueryError("informe reference ou as_of, não os dois")
        if max_age_days is not None and (isinstance(max_age_days, bool) or not isinstance(max_age_days, (int, float)) or not 0 <= max_age_days < float("inf")):
            raise QueryError(f"max_age_days inválido: {max_age_days!r}; use um número de dias")
        names = self._check(variables, as_of)
        indicators = [self._indicator(n) for n in names if n not in self.schema]
        stored = [n for n in names if n in self.schema]
        market = any(self.classes.get(n) == "mercado" for n in stored)
        wanted = list(dict.fromkeys(stored + [o for i in indicators for o in i.operands] + (["selection_knowledge_date", "provider_symbol"] if market else [])))
        frame = self._panel().select(*KEY, "knowledge_date", *wanted)
        if reference:
            rows = frame.filter(pl.col("reference_date") == reference).collect()
        else:
            known = frame.filter(pl.col("knowledge_date") <= as_of) if as_of else frame
            rows = known.sort("reference_date").group_by("company_id", maintain_order=True).last().collect()
        if as_of:
            rows = self._hide_unknown(rows, wanted, as_of)
        rows = rows.with_columns(*[i.expr() for i in indicators])
        on = reference or as_of or rows["reference_date"].max()
        if max_age_days is not None and rows.height:
            rows = rows.filter((pl.lit(on).str.to_date() - pl.col("reference_date").str.to_date()).dt.total_days() <= max_age_days)
        tickers = [self.instruments.ticker_at(c, on) for c in rows["company_id"].to_list()]
        identity = self.instruments.companies.select("company_id", pl.col("name").alias("current_name"), pl.col("sector").alias("current_sector"))
        out = rows.join(identity, on="company_id", how="left").with_columns(pl.Series("ticker", tickers, dtype=pl.String))
        if where is not None:
            out = out.filter(where)
        instrument = ["provider_symbol"] if market else []
        columns = ["company_id", "ticker", *instrument, "current_name", "current_sector", "reference_date", "knowledge_date", *[n for n in names if n != "provider_symbol"]]
        return Result(out.select(columns).sort("company_id"), self.release.name, as_of)

    def _hide_unknown(self, rows: pl.DataFrame, columns: list, as_of: str) -> pl.DataFrame:
        cells = {c: labelled_cell(c) for c in columns}
        late = self.knowledge.filter(pl.col("variable").is_in(sorted(set(cells.values()))) & (pl.col("known_from") > as_of))
        for name, cell in cells.items():
            hidden = late.filter(pl.col("variable") == cell).select(KEY).with_columns(pl.lit(True).alias("@oculta"))
            if hidden.height:
                rows = rows.join(hidden, on=KEY, how="left").with_columns(pl.when(pl.col("@oculta").is_null()).then(pl.col(name)).otherwise(None).alias(name)).drop("@oculta")
        market = [c for c in columns if self.classes.get(c) == "mercado"]
        if market:
            late_row = pl.col("selection_knowledge_date").is_null() | (pl.col("selection_knowledge_date").str.slice(0, 10) > as_of)
            rows = rows.with_columns(pl.when(late_row).then(None).otherwise(pl.col(c)).alias(c) for c in market if c != "selection_knowledge_date").with_columns(
                pl.when(late_row).then(None).otherwise(pl.col("selection_knowledge_date")).alias("selection_knowledge_date"))
        return rows

    def multiples(self, on: str, where: Optional[pl.Expr] = None) -> Result:
        """Market multiples at a formation date, a quarter-end from 2011-06-30: market value of the date over the statement known then, with the base's corrections. A cell not yet known gives null, a
        negative base gives null. P/L and P/VP use the controlling shareholders' numbers, because market value only covers them; EV is market value plus net debt, without non-controlling interests. No
        dividend yield: the release has no dividend series. Rows without a market value are left out."""
        on = iso_day(on, "data")
        if on is None:
            raise QueryError("multiples pede a data de formação")
        if "formation_rows" not in self.release.files:
            raise QueryError(f"o release {self.release.name} não tem linhas de formação")
        day = datetime.fromisoformat(on)
        book, income = "equity_controlling", "net_income_owners_ttm"
        operands = [book, income, "net_debt_identified", "ebit_ttm", "dda_dva_ttm"]
        rows = (pl.scan_parquet(self.release.path("formation_rows")).filter((pl.col("formation_date") == day) & pl.col("market_value").is_not_null())
                .select("company_id", pl.col("reference_date").str.slice(0, 10), "market_value", "capitalizacao_corrigida", *operands).collect())
        if rows.is_empty():
            raise QueryError(f"{on} não é data de formação com valor de mercado: use um fim de trimestre desde 2011-06-30")
        rows = self._hide_unknown(rows, operands, on)
        ebitda = Indicator("@ebitda", "ebit_ttm + dda_dva_ttm").expr().alias("ebitda_approx_ttm")
        rows = rows.with_columns(ebitda).with_columns(Indicator("pl", f"market_value / pos({income})").expr(), Indicator("pvp", f"market_value / pos({book})").expr(),
                                                      Indicator("ev", "market_value + net_debt_identified").expr()).with_columns(Indicator("ev_ebitda", "ev / pos(ebitda_approx_ttm)").expr())
        out = rows.with_columns(pl.Series("ticker", [self.instruments.ticker_at(c, on) for c in rows["company_id"].to_list()], dtype=pl.String)).select(
            "company_id", "ticker", pl.lit(on).alias("formation_date"), "reference_date", "market_value", "pl", "pvp", "ev", "ev_ebitda", "ebitda_approx_ttm", "capitalizacao_corrigida").sort("company_id")
        return Result(out.filter(where) if where is not None else out, self.release.name, on)

    def company_sheet(self, company: str, as_of: Optional[str] = None) -> Sheet:
        """Identity, coverage and the indicators of the latest statement known, the same statement cross_section uses. Under as_of, tickers stop at the date, and the current name, sector and
        situation are left out of the point-in-time reading: situation is omitted, and the name and sector keep the current_ prefix."""
        as_of = iso_day(as_of, "as_of")
        company_id = self._company(company, as_of)
        names = [n for n in SHEET if n in self.schema]
        rows = self._panel().filter(pl.col("company_id") == company_id).select("reference_date", "knowledge_date").collect()
        if as_of:
            rows = rows.filter(pl.col("knowledge_date") <= as_of)
        last = rows["reference_date"].max()
        on = as_of or last
        row = self.instruments.companies.filter(pl.col("company_id") == company_id).row(0, named=True)
        identity = {"company_id": company_id, "current_name": row["name"], "cvm": row["codigo_cvm"], "cnpj": row["cnpj"], "current_sector": row["sector"],
                    "tickers": self.instruments.tickers_at(company_id, on) if on else [], "tickers_ever": self.instruments.tickers_until(company_id, as_of)}
        if not as_of:
            identity["current_situation"] = row["situacao"]
        coverage = {"references": rows.height, "first": rows["reference_date"].min(), "last": last}
        if last is None:
            indicators = pl.DataFrame(schema={"variable": pl.String, "label": pl.String, "value": pl.Float64, "unit": pl.String, "reference_date": pl.String, "known_from": pl.String, "route": pl.String})
        else:
            cells = self._long(company_id, names, last, last)
            if as_of:
                hidden = pl.col("known_from") > as_of
                cells = cells.with_columns(pl.when(hidden).then(None).otherwise(pl.col(c)).alias(c) for c in ("value", "route", "known_from"))
            labels = self.dictionary.select("variable", "label", "unit").unique("variable")
            indicators = cells.join(labels, on="variable", how="left").select("variable", "label", "value", "unit", "reference_date", "known_from", "route").sort("variable")
        return Sheet(identity, coverage, indicators, self.release.name, as_of)

    def provenance(self, company: str, reference: str, variable: str, full: bool = False) -> Result:
        """How the cell was computed: status, route, documents, reasons and hypotheses from the lineage, of the first-reported run or, for a *_restated column, of the restated run. full=True adds
        calculation_json."""
        reference = iso_day(reference, "reference")
        if reference is None:
            raise QueryError("provenance pede a data de referência")
        self._check(variable, None)
        kind = self.classes.get(variable)
        if kind not in ("contabil", "reapresentado") or (kind == "reapresentado" and (not variable.endswith("_restated") or "__" in variable)):
            raise QueryError(f"{variable} não tem linhagem própria: use a variável contábil de origem")
        company_id = self._company(company, reference)
        restated = kind == "reapresentado"
        wanted = variable.removesuffix("_restated") if restated else variable
        columns = KEY + ["variable", "value", "status", "reasons", "formula", "calculation_route", "evidence_class", "observation_document", "component_documents", "knowledge_date", "hypotheses_json"]
        scan = pl.scan_parquet(self.release.path("lineage_restated" if restated else "lineage"))
        schema = scan.collect_schema()
        if full and "calculation_json" not in schema:
            raise QueryError(f"o release {self.release.name} não guarda calculation_json: leia a pasta da rodada, refaça a rodada com as mesmas entradas ou use a v17")
        present = [c for c in columns + (["calculation_json"] if full else []) if c in schema]
        rows = (scan.filter((pl.col("company_id") == company_id) & (pl.col("variable") == wanted)).select(present).with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))
                .filter(pl.col("reference_date") == reference).collect())
        return Result(rows, self.release.name)

    def search_dictionary(self, text: str, limit: Optional[int] = 30) -> Result:
        """Variables whose name, label or definition has every word of ``text``, ignoring case and accents, with the restriction note and the column's class; panel columns first. Panel columns
        without a dictionary row are found by name. Result.total says how many matched; limit=None returns them all."""
        if limit is not None and limit < 0:
            raise QueryError(f"limit inválido: {limit}")
        words = [w for w in plain(text).split() if len(w) > 2]
        if not words:
            raise QueryError("informe ao menos uma palavra com três letras")
        known = self.dictionary.select("variable", "label", "unit", "definition", "formula", "restriction_note")
        others = [c for c in self.schema if c not in set(known["variable"].to_list())]
        extra = pl.DataFrame({"variable": others}).with_columns(pl.lit(None, pl.String).alias(c) for c in known.columns[1:])
        listed = pl.DataFrame([{"variable": i.name, "label": i.group, "unit": i.unit, "definition": i.definition, "formula": i.expression, "restriction_note": None} for i in self.indicators.values()], schema=known.schema)
        frame = pl.concat([known, extra, listed]).with_columns(pl.concat_str([pl.col(c).fill_null("") for c in ("variable", "label", "definition")], separator=" ").map_elements(plain, return_dtype=pl.String).alias("@texto"),
                                                       pl.col("variable").is_in(list(self.schema)).alias("no_painel"), pl.col("variable").replace_strict({**self.classes, **dict.fromkeys(self.indicators, "indicador")}, default=None, return_dtype=pl.String).alias("classe"))
        for word in words:
            frame = frame.filter(pl.col("@texto").str.contains(word, literal=True) | pl.col("variable").str.to_uppercase().str.contains(word, literal=True))
        ordered = frame.sort(pl.col("classe") == "indicador", "no_painel", "variable", descending=[True, True, False], nulls_last=True).drop("@texto")
        return Result(ordered if limit is None else ordered.head(limit), self.release.name, total=ordered.height)
