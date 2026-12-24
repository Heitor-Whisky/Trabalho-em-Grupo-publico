"""Controls of the stress batteries of 08/12/2026, run on every delivery (task E4 of the implementation plan of 12/12/2026).

The two stress batteries of 08/12/2026 (estresse_base_20261208 and estresse_base_2_20261208) were one-off scripts over the v17. Each
check below repeats one of them on any panel or base, with the same rule for every company, and lists every case. A case leaves the
alert only with a cause recorded in the causes registry (``versionado/live/causas_controles_estresse.json``): the control, the company,
the date, the cause in words and the document that shows it. No check changes a value; a case without a cause is to be read, and a
case whose value is wrong goes to the curation or to a rule, never to the registry.

Panel (one row per company and reference date, ordered by date inside the company):
- ``componentes_acima_da_divida``: loans + debentures + leases inside the debt above the reported gross debt (beyond R$ 1 thousand plus
  one millionth of the debt): a component counted twice or read in another scale.
- ``pl_maior_que_ativo``: total equity above total assets (beyond the same tolerance), with positive assets.
- ``ativo_nao_positivo``: total assets zero or negative.
- ``caixa_escala_que_volta`` and ``divida_escala_que_volta``: cash (or reported gross debt) at least ``SCALE_BACK`` times above or below
  the previous quarter and back by the same factor in the next one, both neighbours above R$ 100 thousand: a document read in another
  scale.
- ``caixa_zero_entre_positivos`` and ``divida_zero_entre_positivos``: zero between two quarters above ``ZERO_SHARE`` of the assets: a hole
  filled with zero.
Base (one row per company and formation):
- ``queda_extrema``: future return below ``FALL_PCT`` percent; ``return_extreme_review`` of the preparation does not mark falls (the
  stress found none of the 218 falls below -50% of the v17 marked).
- ``cadastro_na_data`` (13/12/2026, the registry situation of E4): the FCA in force at the formation date (base columns of
  ``quality_flags.fca_situation``) says the CVM registry is not active (cancelled, suspended) or the issuer is bankrupt or in
  liquidation. Judicial or out-of-court recovery is not a case: the company keeps trading and reporting. A base without the columns
  gives the control not run.
- ``versao_tardia`` (19/12/2026, A2 of the stress of 08/12/2026, fase F): the observation document is a version after the first and
  the model's data became known more than ``LATE_DAYS`` days after the legal deadline of its type (ITR: ``ITR_DAYS`` days after the
  quarter; DFP: ``DFP_MONTHS`` months after the year). With the first-version rule (A2, ``--versao1``) the first version is read until
  the restatement, so a late restated version left in the base points to a first version missing from the data. A late first version
  is the company's real delay and is not a case.
- ``conhecido_antes_do_periodo`` (19/12/2026): the model's data known on or before the reference date of its own document, which no
  filing allows (a knowledge date read from the wrong field).
- ``saida_sem_retorno`` (23/12/2026, B1 of the stress): the company's last window, the one in which its trading ended, is out of the
  base because no return was documented (the added rows of the ``deslistagem_`` scenarios, ``cenarios_linhas_adicionais.csv``). With the
  exit registry (E1) only the exits without a document should remain, each with its cause.
- ``janela_yahoo_sem_b3`` (23/12/2026, B3 of the stress): a window kept on Yahoo although it diverges from B3 by more than 1 p.p. or
  has a large cash event, because the B3 series could not price it (the mark ``retorno_yahoo_sem_serie_b3`` of the returns step).
- ``provento_fora_da_janela`` (23/12/2026, ex date of the stress): a window kept on Yahoo whose cash events are not the ones B3 records with the
  ex date in (entry, exit]; and, since the B3 series is the source of every complete window (24/12/2026), a window on B3 with a Yahoo event that B3
  does not record: a complete series has no price or quantity break, which does not prove that every payment is in it. It needs two inputs the base does not carry, the B3 cash events and the Yahoo closes (``dividend_windows``).

A column a check needs and the frame lacks gives the check with ``executada`` false (alerta): it did not run, it did not pass.
"""
from __future__ import annotations

import json
from itertools import combinations
from pathlib import Path
from typing import Optional

import polars as pl

from marketdata.utils.identifiers import extract_share_class

OK, ALERT = "ok", "alerta"
TOL_UNITS, TOL_RELATIVE = 1000.0, 1e-6
SCALE_BACK = 100.0
SCALE_FLOOR = 1e5
ZERO_SHARE = 0.02
FALL_PCT = -50.0
LATE_DAYS, ITR_DAYS, DFP_MONTHS = 15, 45, 3
# Ex-date control. The cut is half of the 1 p.p. two sources may differ (return_rules.AGREE); in the v17 no missing event lies between 0.40% and 0.58%
# of the price, so any cut in that gap gives the same cases. Yahoo keeps bars on holidays and moves the adjustment by up to 3 days; the next distance is 34.
DIVIDEND_CUT, PAIR_DAYS = 0.005, 5
STEP_FLOOR, PART_TOL = 0.0005, 0.02
YAHOO_SOURCE = "yahoo_chart_adjusted_close"
B3_SOURCE = "b3_cotahist_total_return"  # formation_panel.B3_SOURCE
DEBT_COMPONENTS = ("loans_short", "loans_long", "debentures_short", "debentures_long", "lease_inside")
REGISTRY = "versionado/live/causas_controles_estresse.json"
REGISTRY_FIELDS = ("controle", "company_id", "data", "causa", "documento")

PANEL_CONTROLS = {
    "componentes_acima_da_divida": "Empréstimos + debêntures + arrendamento dentro da dívida acima da dívida bruta reportada",
    "pl_maior_que_ativo": "Patrimônio líquido maior que o ativo total",
    "ativo_nao_positivo": "Ativo total zero ou negativo",
    "caixa_escala_que_volta": f"Caixa {SCALE_BACK:g} vezes acima ou abaixo do trimestre anterior que volta no seguinte",
    "divida_escala_que_volta": f"Dívida bruta reportada {SCALE_BACK:g} vezes acima ou abaixo do trimestre anterior que volta no seguinte",
    "caixa_zero_entre_positivos": f"Caixa zero entre dois trimestres com caixa acima de {ZERO_SHARE:.0%} do ativo",
    "divida_zero_entre_positivos": f"Dívida bruta reportada zero entre dois trimestres com dívida acima de {ZERO_SHARE:.0%} do ativo",
}
BASE_CONTROLS = {"queda_extrema": f"Retorno futuro abaixo de {FALL_PCT:g}%",
                 "cadastro_na_data": "FCA vigente na formação com registro na CVM não ativo ou emissor em falência ou liquidação",
                 "versao_tardia": (f"Documento da observação em versão posterior à primeira, conhecido mais de {LATE_DAYS} dias depois do prazo legal "
                                   f"(ITR {ITR_DAYS} dias, DFP {DFP_MONTHS} meses)"),
                 "conhecido_antes_do_periodo": "Dados do modelo conhecidos na data de referência do próprio documento ou antes dela",
                 "saida_sem_retorno": "Última janela da companhia, a do fim da negociação, fora da base por falta de retorno documentado",
                 "janela_yahoo_sem_b3": "Janela mantida no Yahoo com divergência da B3 ou provento grande, sem série da B3 que a precifique",
                 "provento_fora_da_janela": (f"Provento de {DIVIDEND_CUT:.1%} do preço ou mais que a B3 registra na janela e o ajuste do Yahoo não tem nela, "
                                             "ou o contrário")}
EXTRA_ROWS = "cenarios_linhas_adicionais.csv"  # the base's file the exit control reads, next to base_principal.parquet
EXIT_SCENARIOS = r"^deslistagem_(menos_)?\d+$"
FROM_EXTRA_ROWS = ("saida_sem_retorno",)
FROM_DIVIDENDS = ("provento_fora_da_janela",)
ISSUER_ENDED = ("falên", "falen", "liquida")
NEEDS = {
    "componentes_acima_da_divida": ("gross_debt_reported",) + DEBT_COMPONENTS,
    "pl_maior_que_ativo": ("assets", "equity_total"),
    "ativo_nao_positivo": ("assets",),
    "caixa_escala_que_volta": ("cash",),
    "divida_escala_que_volta": ("gross_debt_reported",),
    "caixa_zero_entre_positivos": ("cash", "assets"),
    "divida_zero_entre_positivos": ("gross_debt_reported", "assets"),
    "queda_extrema": ("formation_date", "return_future_pct"),
    "cadastro_na_data": ("formation_date", "situacao_registro_fca_na_data", "situacao_emissor_fca_na_data"),
    "versao_tardia": ("formation_date", "reference_date", "document_type", "filing_version", "model_available_from"),
    "conhecido_antes_do_periodo": ("formation_date", "reference_date", "model_available_from"),
    "saida_sem_retorno": ("scenario", "company_id", "formation_date"),
    "janela_yahoo_sem_b3": ("formation_date", "retorno_yahoo_sem_serie_b3"),
    "provento_fora_da_janela": ("formation_date", "price_source", "provider_symbol", "ticker", "entry_date", "exit_date", "motivo"),
}


def _tolerance(column: str) -> pl.Expr:
    return TOL_UNITS + TOL_RELATIVE * pl.col(column).abs()


def _ordered(panel: pl.DataFrame) -> pl.DataFrame:
    return panel.sort("company_id", "reference_date")


def _scale_back(panel: pl.DataFrame, column: str) -> pl.DataFrame:
    p = _ordered(panel).with_columns(pl.col(column).cast(pl.Float64)).with_columns(
        pl.col(column).shift(1).over("company_id").alias("anterior"), pl.col(column).shift(-1).over("company_id").alias("seguinte"))
    p = p.filter((pl.col("anterior") > SCALE_FLOOR) & (pl.col(column) > 0) & (pl.col("seguinte") > SCALE_FLOOR))
    up, back = pl.col(column) / pl.col("anterior"), pl.col("seguinte") / pl.col(column)
    return p.filter(((up >= SCALE_BACK) & (back <= 1 / SCALE_BACK)) | ((up <= 1 / SCALE_BACK) & (back >= SCALE_BACK))).select(
        "company_id", "reference_date", pl.col(column).alias("valor"), "anterior", "seguinte")


def _zero_between(panel: pl.DataFrame, column: str) -> pl.DataFrame:
    p = _ordered(panel).with_columns(pl.col(column).cast(pl.Float64), pl.col("assets").cast(pl.Float64)).with_columns(
        pl.col(column).shift(1).over("company_id").alias("anterior"), pl.col(column).shift(-1).over("company_id").alias("seguinte"))
    floor = ZERO_SHARE * pl.col("assets")
    return p.filter((pl.col(column) == 0) & (pl.col("anterior") > floor) & (pl.col("seguinte") > floor)).select(
        "company_id", "reference_date", pl.col(column).alias("valor"), "anterior", "seguinte", "assets")


def panel_cases(panel: pl.DataFrame, control: str) -> pl.DataFrame:
    """The cases of one panel control: company_id, reference_date and the values that show it."""
    if control == "componentes_acima_da_divida":
        components = sum(pl.col(c).cast(pl.Float64).fill_null(0.0) for c in DEBT_COMPONENTS)
        p = panel.with_columns(pl.col("gross_debt_reported").cast(pl.Float64), components.alias("componentes"))
        return p.filter(pl.col("gross_debt_reported").is_not_null() & (pl.col("componentes") - pl.col("gross_debt_reported") > _tolerance("gross_debt_reported"))
                        ).select("company_id", "reference_date", pl.col("gross_debt_reported").alias("valor"), "componentes")
    if control == "pl_maior_que_ativo":
        p = panel.with_columns(pl.col("assets").cast(pl.Float64), pl.col("equity_total").cast(pl.Float64))
        return p.filter((pl.col("assets") > 0) & (pl.col("equity_total") - pl.col("assets") > _tolerance("assets"))).select(
            "company_id", "reference_date", pl.col("equity_total").alias("valor"), "assets")
    if control == "ativo_nao_positivo":
        return panel.filter(pl.col("assets").cast(pl.Float64) <= 0).select("company_id", "reference_date", pl.col("assets").cast(pl.Float64).alias("valor"))
    if control == "caixa_escala_que_volta":
        return _scale_back(panel, "cash")
    if control == "divida_escala_que_volta":
        return _scale_back(panel, "gross_debt_reported")
    if control == "caixa_zero_entre_positivos":
        return _zero_between(panel, "cash")
    if control == "divida_zero_entre_positivos":
        return _zero_between(panel, "gross_debt_reported")
    raise ValueError(f"Controle de painel desconhecido: {control}")


def base_cases(base: pl.DataFrame, control: str) -> pl.DataFrame:
    if control == "queda_extrema":
        b = base.with_columns(pl.col("return_future_pct").cast(pl.Float64))
        extra = [c for c in ("ticker", "return_extreme_review") if c in b.columns]
        return b.filter(pl.col("return_future_pct") < FALL_PCT).select(
            "company_id", pl.col("formation_date").cast(pl.String).str.slice(0, 10).alias("reference_date"),
            pl.col("return_future_pct").alias("valor"), *extra)
    if control == "cadastro_na_data":
        registry = pl.col("situacao_registro_fca_na_data").cast(pl.String).str.strip_chars()
        issuer = pl.col("situacao_emissor_fca_na_data").cast(pl.String).str.to_lowercase()
        ended = pl.any_horizontal([issuer.str.contains(word, literal=True) for word in ISSUER_ENDED]).fill_null(False)
        extra = [c for c in ("ticker", "nome_fca_na_data") if c in base.columns]
        return base.filter((registry.is_not_null() & ~registry.str.to_lowercase().str.starts_with("ativ")) | ended).select(
            "company_id", pl.col("formation_date").cast(pl.String).str.slice(0, 10).alias("reference_date"),
            pl.concat_str([pl.col("situacao_registro_fca_na_data").fill_null("-"), pl.col("situacao_emissor_fca_na_data").fill_null("-")], separator=" | ").alias("valor"), *extra)
    if control in ("versao_tardia", "conhecido_antes_do_periodo"):
        day = lambda c: pl.col(c).cast(pl.String).str.slice(0, 10).str.to_date(strict=False)
        b = base.with_columns(day("reference_date").alias("_ref"), day("model_available_from").alias("_conhecido"))
        extra = [c for c in ("ticker", "observation_document") if c in base.columns]
        if control == "conhecido_antes_do_periodo":
            found = b.filter(pl.col("_conhecido") <= pl.col("_ref"))
            deadline = []
        else:
            due = (pl.when(pl.col("document_type") == "DFP").then(pl.col("_ref").dt.offset_by(f"{DFP_MONTHS}mo"))
                   .when(pl.col("document_type") == "ITR").then(pl.col("_ref").dt.offset_by(f"{ITR_DAYS}d")))
            b = b.with_columns(due.alias("_prazo"))
            found = b.filter((pl.col("filing_version").cast(pl.Int64) > 1) & (pl.col("_conhecido") > pl.col("_prazo").dt.offset_by(f"{LATE_DAYS}d")))
            deadline = [pl.col("_prazo").cast(pl.String).alias("prazo_legal"), "document_type", "filing_version"]
        return found.select("company_id", pl.col("formation_date").cast(pl.String).str.slice(0, 10).alias("reference_date"),
                            pl.col("_conhecido").cast(pl.String).alias("valor"), pl.col("_ref").cast(pl.String).alias("data_do_documento"), *deadline, *extra)
    if control == "saida_sem_retorno":  # ``base`` here is the table of the added rows: one row per scenario of the same window
        extra = [c for c in ("name", "provider_symbol", "primary_exclusion") if c in base.columns]
        return (base.filter(pl.col("scenario").cast(pl.String).str.contains(EXIT_SCENARIOS))
                .select("company_id", pl.col("formation_date").cast(pl.String).str.slice(0, 10).alias("reference_date"), *extra)
                .unique(["company_id", "reference_date"], keep="first", maintain_order=True))
    if control == "janela_yahoo_sem_b3":
        extra = [c for c in ("ticker", "price_source") if c in base.columns]
        marked = pl.col("retorno_yahoo_sem_serie_b3").cast(pl.String).str.to_lowercase().is_in(["true", "1"])
        return base.filter(marked).select("company_id", pl.col("formation_date").cast(pl.String).str.slice(0, 10).alias("reference_date"),
                                          *([pl.col("return_future_pct").cast(pl.Float64).alias("valor")] if "return_future_pct" in base.columns else []), *extra)
    if control == "provento_fora_da_janela":  # ``base`` here is the output of ``dividend_windows``
        return base.filter(pl.col("motivo").is_not_null()).select(
            "company_id", pl.col("formation_date").cast(pl.String).str.slice(0, 10).alias("reference_date"), "valor", "motivo", "proventos", "ticker")
    raise ValueError(f"Controle de base desconhecido: {control}")


def _b3_days(cash: pl.DataFrame, issuers: pl.DataFrame) -> pl.DataFrame:
    """B3 cash events per company, share type and last com date: ``partes``, the share of the previous close of each record. An exact repeat counts
    once, the rule of ``b3_total_return.cash_events`` (not imported: it would enter the import closure of the panel release)."""
    number = lambda c: pl.col(c).str.replace_all(".", "", literal=True).str.replace(",", ".", literal=True).cast(pl.Float64, strict=False)
    record = ["company_id", "typeStock", "corporateAction", "lastDatePriorEx", "valueCash", "quotedPerShares", "dateApproval"]
    e = cash.join(issuers.select("code", "company_id").unique(), on="code", how="inner").unique(record, keep="first", maintain_order=True)
    return (e.select("company_id", pl.col("typeStock").alias("classe"), pl.col("lastDatePriorEx").str.to_date("%d/%m/%Y", strict=False).alias("com"),
                     (number("valueCash") / number("closingPricePriorExDate")).alias("parte"))
            .filter(pl.col("com").is_not_null() & (pl.col("parte") > 0)).group_by("company_id", "classe", "com").agg(pl.col("parte").sort().alias("partes"))
            .with_columns(pl.col("partes").list.sum().alias("b3")))


def _missing_part(parts: list, step: float) -> float:
    """What the Yahoo step leaves out of the records of one ex day: zero unless the step is the sum of some of them (or none), within ``PART_TOL``. A
    step that is no such sum has every event with another value, which is the subject of the comparison of returns, not of this control."""
    total = sum(parts)
    if step >= total * (1 - PART_TOL):
        return 0.0
    sums = [sum(s) for n in range(len(parts)) for s in combinations(parts, n)]
    nearest = min(sums, key=lambda x: abs(x - step))
    return total - nearest if abs(nearest - step) <= PART_TOL * total else 0.0


def dividend_windows(base: pl.DataFrame, cash: pl.DataFrame, issuers: pl.DataFrame, yahoo: pl.DataFrame) -> pl.DataFrame:
    """The base windows priced by Yahoo or by the B3 series with ``motivo`` (null: no case), ``valor`` (largest event, % of the price) and ``proventos``.

    ``cash`` and ``issuers``: eventos_dinheiro.parquet and emissores.parquet of a B3 collection; ``yahoo``: the daily closes of the formation
    (precos.parquet). A Yahoo event is a day on which adjusted / close steps; its size is a share of the previous close, as B3 publishes it. A B3 day
    and a step pair when each is the other's nearest within ``PAIR_DAYS`` days. ``motivo``: ``falta_no_yahoo`` (B3 day without a step, or records of
    the day the step leaves out), ``falta_na_b3`` (step without a B3 day), ``janela_vizinha`` (paired, but in different windows; both windows are
    cases), ``sem_serie_yahoo`` (no Yahoo bar at an end of the window: nothing compared). An event paired with another value is not a case.
    A window on B3 is read against the Yahoo series of its share (``ABCD3.B3`` against ``ABCD3.SA``) and is a case only by ``falta_na_b3``: there
    the event B3 has and Yahoo lacks is in the return, and a share without a Yahoo series has nothing to compare."""
    if any(c not in base.columns for c in NEEDS["provento_fora_da_janela"][:-1]):
        return base
    day = lambda c: pl.col(c).cast(pl.String).str.slice(0, 10).str.to_date(strict=False).alias(c)
    w = base.filter(pl.col("price_source").is_in([YAHOO_SOURCE, B3_SOURCE])).select(
        "company_id", "ticker", pl.col("provider_symbol").str.replace(r"\.B3$", ".SA"), "price_source", day("formation_date"), day("entry_date"), day("exit_date"))
    on_b3 = pl.col("price_source") == B3_SOURCE
    y = yahoo.filter((pl.col("close") > 0) & (pl.col("adjusted_close") > 0)).select("provider_symbol", "date", (pl.col("adjusted_close") / pl.col("close")).alias("f")).sort("provider_symbol", "date")
    bars = y.select("provider_symbol", "date")
    steps = y.with_columns(pl.col("date").shift(1).over("provider_symbol").alias("antes"), (1 - pl.col("f").shift(1).over("provider_symbol") / pl.col("f")).alias("yahoo")).filter(
        pl.col("yahoo") > STEP_FLOOR).drop("f").with_row_index("passo")
    symbols = w.select("company_id", "provider_symbol", "ticker").unique().with_columns(pl.col("ticker").map_elements(extract_share_class, return_dtype=pl.String).alias("classe"))
    span = bars.group_by("provider_symbol").agg(pl.col("date").min().alias("inicio"), pl.col("date").max().alias("fim"))
    b3 = (symbols.join(_b3_days(cash, issuers), on=["company_id", "classe"]).join(span, on="provider_symbol")
          .filter((pl.col("com") >= pl.col("inicio")) & (pl.col("com") < pl.col("fim"))).select("provider_symbol", "com", "partes", "b3").unique(["provider_symbol", "com"])
          .sort("provider_symbol", "com").with_row_index("dia"))
    distance = (pl.when(pl.col("antes") > pl.col("com")).then((pl.col("antes") - pl.col("com")).dt.total_days())
                .when(pl.col("date") <= pl.col("com")).then((pl.col("com") - pl.col("date")).dt.total_days() + 1).otherwise(0))
    near = b3.join(steps, on="provider_symbol").with_columns(distance.alias("dist")).filter(pl.col("dist") <= PAIR_DAYS).sort("dist", "com", "date")
    pairs = near.unique("dia", keep="first", maintain_order=True).unique("passo", keep="first", maintain_order=True).select("dia", "passo")
    days = b3.join(pairs, on="dia", how="left").join(steps.select("passo", "date", "yahoo"), on="passo", how="left").with_columns(
        pl.struct("partes", "yahoo").map_elements(lambda r: _missing_part(r["partes"], r["yahoo"] or 0.0), return_dtype=pl.Float64).alias("falta"))
    alone = steps.join(pairs, on="passo", how="anti").select("provider_symbol", "date", "yahoo", pl.lit(None, pl.Date).alias("com"), pl.lit(None, pl.Float64).alias("b3"),
                                                              pl.lit(0.0).alias("falta"))
    events = pl.concat([days.select(alone.columns), alone])
    inside = w.join(events, on="provider_symbol").with_columns(
        ((pl.col("com") >= pl.col("entry_date")) & (pl.col("com") < pl.col("exit_date"))).fill_null(False).alias("na_b3"),  # ex date = the session after the com date
        ((pl.col("date") > pl.col("entry_date")) & (pl.col("date") <= pl.col("exit_date"))).fill_null(False).alias("no_yahoo"))
    paired = pl.col("com").is_not_null() & pl.col("date").is_not_null()
    size = pl.max_horizontal("b3", "yahoo")
    inside = inside.with_columns(pl.when(paired & ~on_b3 & (pl.col("na_b3") != pl.col("no_yahoo")) & (size >= DIVIDEND_CUT)).then(pl.lit("janela_vizinha"))
                                 .when(~on_b3 & pl.col("na_b3") & (pl.col("falta") >= DIVIDEND_CUT)).then(pl.lit("falta_no_yahoo"))
                                 .when(pl.col("no_yahoo") & pl.col("com").is_null() & (pl.col("yahoo") >= DIVIDEND_CUT)).then(pl.lit("falta_na_b3")).alias("motivo"),
                                 pl.when(pl.col("falta") > 0).then("falta").otherwise(size).alias("valor")).filter(pl.col("motivo").is_not_null())
    side = lambda name, date, value: pl.format(name + " {} {}%", pl.col(date).cast(pl.String).fill_null("-"), (100 * pl.col(value).fill_null(0.0)).round(2))
    key = ["company_id", "formation_date"]
    cases = inside.sort(*key, "com", "date").group_by(key, maintain_order=True).agg(
        pl.col("motivo").unique(maintain_order=True).str.join("+"), (100 * pl.col("valor").max()).alias("valor"),
        pl.concat_str([side("B3 com", "com", "b3"), side("Yahoo ex", "date", "yahoo")], separator=", ").str.join("; ").alias("proventos"))
    ends = pl.concat([w.filter(~on_b3).select(*key, "provider_symbol", pl.col(c).alias("date")) for c in ("entry_date", "exit_date")])
    blind = ends.join(bars, on=["provider_symbol", "date"], how="anti").select(key).unique().with_columns(
        pl.lit("sem_serie_yahoo").alias("motivo"), pl.lit(None, pl.Float64).alias("valor"), pl.lit(None, pl.String).alias("proventos"))
    return w.join(pl.concat([cases.join(blind, on=key, how="anti"), blind]), on=key, how="left")


def load_causes(path: Optional[Path]) -> list:
    """The causes registry: {"version", "causas": [{controle, company_id, data, causa, documento}]}. An entry without a cause or a
    document, or of an unknown control, is refused: a case leaves the alert only with a written cause and the document that shows it."""
    if path is None or not Path(path).exists():
        return []
    data = json.loads(Path(path).read_text("utf8"))
    if not data.get("version"):
        raise ValueError("Registro de causas dos controles de estresse sem version")
    known = set(PANEL_CONTROLS) | set(BASE_CONTROLS)
    seen = set()
    for entry in data.get("causas", []):
        if any(not str(entry.get(k) or "").strip() for k in REGISTRY_FIELDS):
            raise ValueError(f"Causa incompleta (precisa de {', '.join(REGISTRY_FIELDS)}): {entry}")
        if entry["controle"] not in known:
            raise ValueError(f"Controle desconhecido no registro de causas: {entry['controle']}")
        key = (entry["controle"], entry["company_id"], str(entry["data"])[:10])
        if key in seen:
            raise ValueError(f"Causa repetida: {key}")
        seen.add(key)
    return data.get("causas", [])


def _with_causes(cases: pl.DataFrame, control: str, causes: list) -> tuple[pl.DataFrame, list]:
    mine = [c for c in causes if c["controle"] == control]
    table = pl.DataFrame({"company_id": [c["company_id"] for c in mine], "reference_date": [str(c["data"])[:10] for c in mine],
                          "causa": [c["causa"] for c in mine], "documento": [c["documento"] for c in mine]},
                         schema={"company_id": pl.String, "reference_date": pl.String, "causa": pl.String, "documento": pl.String})
    keyed = cases.with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10))
    joined = keyed.join(table, on=["company_id", "reference_date"], how="left")
    found = set(keyed.select("company_id", "reference_date").iter_rows())
    stale = [c for c in mine if (c["company_id"], str(c["data"])[:10]) not in found]
    return joined.sort("company_id", "reference_date"), stale


def _run(frame: pl.DataFrame, controls: dict, cases_of, causes: list) -> tuple[list, dict]:
    out, tables = [], {}
    for control, description in controls.items():
        missing = [c for c in NEEDS[control] if c not in frame.columns]
        if missing:
            out.append({"checagem": control, "situacao": ALERT, "descricao": description, "executada": False, "colunas_ausentes": missing})
            continue
        cases, stale = _with_causes(cases_of(frame, control), control, causes)
        without = cases.filter(pl.col("causa").is_null())
        tables[control] = cases
        out.append({"checagem": control, "situacao": ALERT if without.height or stale else OK, "descricao": description, "executada": True,
                    "casos": cases.height, "empresas": cases["company_id"].n_unique() if cases.height else 0,
                    "com_causa": cases.height - without.height, "sem_causa": without.height,
                    "causas_sem_caso": [f"{c['company_id']} {str(c['data'])[:10]}" for c in stale]})
    return out, tables


def panel_checks(panel: pl.DataFrame, causes: list) -> tuple[list, dict]:
    return _run(panel, PANEL_CONTROLS, panel_cases, causes)


def base_checks(base: pl.DataFrame, causes: list, extra_rows: Optional[pl.DataFrame] = None, dividends: Optional[pl.DataFrame] = None) -> tuple[list, dict]:
    """The base controls; ``extra_rows``: the base's ``cenarios_linhas_adicionais.csv``; ``dividends``: ``dividend_windows`` of the base. A control
    without its input says it did not run."""
    inputs = ((FROM_EXTRA_ROWS, extra_rows), (FROM_DIVIDENDS, dividends))
    own = {k: v for k, v in BASE_CONTROLS.items() if not any(k in names for names, _ in inputs)}
    checks, tables = _run(base, own, base_cases, causes)
    for names, frame in inputs:
        more, cases = _run(frame if frame is not None else pl.DataFrame(), {k: BASE_CONTROLS[k] for k in names}, base_cases, causes)
        checks, tables = checks + more, tables | cases
    return checks, tables


def read_extra_rows(folder) -> Optional[pl.DataFrame]:
    path = Path(folder) / EXTRA_ROWS
    return pl.read_csv(path, infer_schema_length=0) if path.is_file() else None
