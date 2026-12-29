"""As séries de retorno total da B3 refeitas inteiras (fase F, bloqueio B11): a fórmula do dia-ex decidida em B4, as parcelas iguais somadas só com
confirmação, os eventos documentados e as coletas de eventos unidas.

As séries que a formação leu (``signal_reference_series``) dão a linhagem: qual código cada símbolo negociou em cada pregão. Os preços, as marcas ex e o
número de distribuição vêm de novo da COTAHIST, pela mesma política de BDI, e cada barra tem de ser a congelada (fechamento, volume, ISIN e número de
distribuição): a montagem para se uma não for. O pregão que a série pulou entre duas barras do mesmo código e ISIN entra (``skipped_bars``). Depois do último pregão delas, o papel vivo segue pela regra de ``market.extend_b3_series``. A conta é
uma só, ``b3_total_return.total_return``, sobre a história inteira: nada é emendado, e a montagem se refaz quando a safra andar.

A configuração (JSON) traz exatamente:
- ``formacao``: a formacao.json das séries de referência; ``cotahist``: a pasta da safra; ``eventos``: a lista das pastas, da mais antiga à mais nova
  (b3_total_return.union_records); ``documentados``: o csv dos eventos documentados; ``parcelas``: a tabela das parcelas iguais, ou null para contar cada
  repetição uma vez; ``formula_dia_ex``: canonical ou reinvest (canonical também não quebra na letra que sobra de um
  evento de dias antes: b3_total_return, carried_marks);
- ``series``: para cada série de referência, pelo fim do caminho dela, {"bdi": "v1" ou "v2", "alerta": [...]};
- ``acrescentados``: {símbolo: {"tipo": ON, PN, ..., "company_id": código ou null, "bdi": [...], "desde": data, "ate": data ou null}}, os papéis do
  registro da deslistagem que nenhuma série tem (a ação recebida, ou a que saiu e só aparece na linhagem da sucessora). Sem ``company_id`` o emissor é o do
  ISIN: a companhia não é da base;
- ``codigos_novos``: {símbolo: {"codigo": o código novo, "desde": o primeiro pregão dele, "documento": a troca}}, os papéis cujo código mudou antes do fim
  das séries de referência, que pararam no antigo, ou mudou depois para um código que não é o do símbolo (RAIZ4, RAIZ55);
- ``deslistagem``: o registro; a montagem para se um símbolo dele não está em série nenhuma, ou se a B3 registra um provento da ação que saiu com data com
  no último pregão, ou depois, que a linha não declara em ``provento_final``: ele nunca fica ex num pregão, e a série não o tem.

Saídas, numa pasta nova: series_b3.parquet (as colunas das séries de referência, todas numa tabela), eventos_vinculados.parquet, quebras.csv,
quebras_que_mudam.csv (contra as séries de referência: as que saem e as que entram), dias_que_mudam.csv (o retorno diário que não é o congelado, com a
causa), fila_series.csv (o que ler), relatorio.json e manifest.json. Nada muda nos arquivos anteriores.
"""
import json
from datetime import date
from pathlib import Path

import polars as pl

from marketdata.live import market
from marketdata.live.market_sources import formation_inputs, vintage_vista
from marketdata.live.mercado_estendido import BDI, FORMULAS, recipes
from marketdata.services.b3_total_return import CASH_ACT, STOCK_ACT, fewer_records, gross_return, total_return, union_records
from marketdata.utils.code_identity import code_identity
from marketdata.utils.files import compute_file_sha256
from marketdata.utils.paths import localizar

KEYS = {"formacao", "cotahist", "eventos", "documentados", "parcelas", "formula_dia_ex", "series", "acrescentados", "codigos_novos", "deslistagem"}
RECIPE = {"bdi", "alerta"}
ADDED = {"tipo", "company_id", "bdi", "desde", "ate"}
RENAMED = {"codigo", "desde", "documento"}
LINEAGE = ["provider_symbol", "date", "company_id", "share_type", "source_ticker"]
SAME_BAR = ["close", "volume", "isin", "dist_number"]
REGISTRY_SYMBOLS = ("simbolo_b3", "simbolo_incorporadora", "simbolo_incorporadora_2")
IDENTITY_MIN, IDENTITY_SHARE = 5, 0.9  # the issuer check of every builder since v8
JUMP = 0.4  # |log daily gross return| this far from the median of the day, without a share-ratio event or a break, is read
DAY_LIMIT = 1e-6  # a daily gross return that differs more than this from the frozen one is listed


def validate(cfg: dict) -> dict:
    if not isinstance(cfg, dict) or set(cfg) != KEYS:
        raise SystemExit(f"a configuração das séries canônicas pede exatamente {sorted(KEYS)}")
    if cfg["formula_dia_ex"] not in FORMULAS:
        raise SystemExit(f"formula_dia_ex pede uma de {FORMULAS}")
    if not (isinstance(cfg["eventos"], list) and cfg["eventos"] and all(isinstance(e, str) for e in cfg["eventos"])):
        raise SystemExit("eventos pede uma lista de pastas, da mais antiga à mais nova")
    for name, spec in cfg["series"].items():
        if not isinstance(spec, dict) or set(spec) != RECIPE or spec["bdi"] not in BDI or not isinstance(spec["alerta"], list):
            raise SystemExit(f"series.{name}: pede exatamente {sorted(RECIPE)}, com bdi em {sorted(BDI)}")
    for symbol, spec in cfg["acrescentados"].items():
        if not symbol.endswith(".B3") or not isinstance(spec, dict) or set(spec) != ADDED or not isinstance(spec["bdi"], list) or not spec["bdi"]:
            raise SystemExit(f"acrescentados.{symbol}: pede um símbolo .B3 com exatamente {sorted(ADDED)}")
    for symbol, spec in cfg["codigos_novos"].items():
        if not isinstance(spec, dict) or set(spec) != RENAMED or not all(isinstance(v, str) and v for v in spec.values()):
            raise SystemExit(f"codigos_novos.{symbol}: pede exatamente {sorted(RENAMED)}")
    return cfg


def tickers_read(frozen: pl.DataFrame, renamed: dict) -> set:
    """Os códigos que a COTAHIST tem de dar para a série: os da linhagem, o do próprio símbolo e o novo de ``renamed``, que pode não ser o do símbolo."""
    symbols = set(frozen["provider_symbol"])
    return set(frozen["source_ticker"]) | {s.split(".")[0] for s in symbols} | {spec["codigo"] for s, spec in renamed.items() if s in symbols}


def rebuilt_bars(frozen: pl.DataFrame, quotes: pl.DataFrame, name: str) -> pl.DataFrame:
    """As barras da série congelada lidas de novo na COTAHIST (com a especificação do papel, que a série não guarda); para se uma não é a mesma."""
    bars = frozen.select(LINEAGE).join(quotes.rename({"ticker": "source_ticker"}), on=["source_ticker", "date"], how="left")
    check = frozen.select("provider_symbol", "date", *[pl.col(c).alias("_f_" + c) for c in SAME_BAR]).join(bars, on=["provider_symbol", "date"], how="left")
    differs = pl.any_horizontal(*[((pl.col(c) - pl.col("_f_" + c)).abs() > 1e-9).fill_null(True) if frozen.schema[c] == pl.Float64 else pl.col(c).ne_missing(pl.col("_f_" + c))
                                  for c in SAME_BAR])
    bad = check.filter(differs)
    if bad.height:
        raise SystemExit(f"{name}: {bad.height} barras congeladas não são as da COTAHIST: {bad.select('provider_symbol', 'date', 'close', '_f_close').head(5).rows()}")
    return bars


def skipped_bars(frozen: pl.DataFrame, quotes: pl.DataFrame) -> pl.DataFrame:
    """Os pregões de ``quotes`` que a série congelada pulou: o mesmo código, entre duas barras seguidas dela com esse código e o mesmo ISIN. É o papel que
    passou uns dias em outro boletim (BDI), que a política de quando a série foi feita não lia."""
    k = ["provider_symbol", "company_id", "share_type"]
    spans = (frozen.sort("provider_symbol", "date").with_columns(
        *[pl.col(c).shift(-1).over("provider_symbol").alias("_" + c) for c in ("date", "source_ticker", "isin")])
        .filter((pl.col("source_ticker") == pl.col("_source_ticker")) & (pl.col("isin") == pl.col("_isin")))
        .select(*k, "source_ticker", "isin", pl.col("date").alias("_de"), pl.col("_date").alias("_ate")))
    others = quotes.with_columns(pl.col("ticker").alias("source_ticker")).join(frozen.select("source_ticker", "date").unique(), on=["source_ticker", "date"], how="anti")
    # cada pregão só olha o intervalo que começa logo antes dele: os intervalos de um papel não se sobrepõem, e ligar todos passava de 4 GB
    by = [*k, "source_ticker", "isin"]
    owned = others.join(spans.select(by).unique(), on=["source_ticker", "isin"], how="inner").sort("date")
    return (owned.join_asof(spans.sort("_de"), left_on="date", right_on="_de", by=by, strategy="backward", coalesce=False, check_sortedness=False)
            .filter((pl.col("date") > pl.col("_de")) & (pl.col("date") < pl.col("_ate"))).drop("_de", "_ate").sort("provider_symbol", "date"))


def later_bars(frozen: pl.DataFrame, quotes: pl.DataFrame, cut: date, end: date, renamed: dict) -> tuple:
    """(barras depois do fim da série, papéis cujo código novo negociou antes do corte sem estar em ``renamed``): a regra de linhagem de
    ``market.extend_b3_series``; o papel de ``renamed`` segue pelo código antigo até a véspera do primeiro pregão do novo, que tem de ser o do documento, e dali em diante pelo novo."""
    live = market.live_symbols(frozen, cut)
    last = live.select("provider_symbol", "company_id", "share_type", pl.col("source_ticker").alias("ticker"), pl.col("date").alias("_last"))
    is_renamed = pl.col("provider_symbol").is_in(list(renamed))
    new, disagree = market._new_bars(last.filter(~is_renamed), quotes, cut, end)
    parts = [new]
    for row in last.filter(is_renamed).iter_rows(named=True):
        spec = renamed[row["provider_symbol"]]
        since = date.fromisoformat(spec["desde"])
        own = quotes.filter((pl.col("ticker") == spec["codigo"]) & (pl.col("date") > row["_last"]) & (pl.col("date") <= end))
        before = quotes.filter((pl.col("ticker") == row["ticker"]) & (pl.col("date") > row["_last"]) & (pl.col("date") <= end))
        # o código antigo segue até a troca só depois do fim da série: antes dele, a série congelada teria essas barras
        if own.is_empty() or own["date"].min() != since or before.filter((pl.col("date") <= cut) | (pl.col("date") >= since)).height:
            raise SystemExit(f"codigos_novos.{row['provider_symbol']}: {spec['codigo']} não começa em {since}, ou {row['ticker']} negocia entre {row['_last']} e {cut} ou "
                             f"a partir de {since}")
        parts.append(pl.concat([before, own]).with_columns(*[pl.lit(row[c]).alias(c) for c in ("provider_symbol", "company_id", "share_type", "_last")]).select(new.columns))
    new = pl.concat(parts)
    return new.with_columns(pl.col("ticker").alias("source_ticker")), disagree


def added_bars(added: dict, paths: list, end: date) -> pl.DataFrame:
    parts = []
    for symbol, spec in added.items():
        ticker = symbol.removesuffix(".B3")
        until = min(end, date.fromisoformat(spec["ate"])) if spec["ate"] else end
        q = market.vista_quotes(paths, [ticker], spec["bdi"], start=date.fromisoformat(spec["desde"]), end=until)
        if q.is_empty():
            raise SystemExit(f"acrescentados.{symbol}: nenhum pregão na COTAHIST desde {spec['desde']} com BDI em {spec['bdi']}")
        issuers = q["isin"].str.slice(2, 4).unique().sort().to_list()
        if len(issuers) > 1:
            raise SystemExit(f"acrescentados.{symbol}: o código serviu a mais de um emissor ({', '.join(issuers)}): limite as datas")
        parts.append(q.with_columns(pl.lit(symbol).alias("provider_symbol"), pl.lit(spec["company_id"] or "ISIN_" + issuers[0]).alias("company_id"),
                                    pl.lit(spec["tipo"]).alias("share_type"), pl.col("ticker").alias("source_ticker")))
    return pl.concat(parts) if parts else None


def missing_from_registry(registry: pl.DataFrame, bars: pl.DataFrame) -> list:
    """Os símbolos do registro que a regra da saída não acha: a ação que saiu, pelo símbolo da série; a recebida, pelo símbolo ou pelo código na linhagem."""
    symbols, tickers = set(bars["provider_symbol"].unique()), set(bars["source_ticker"].unique())
    return sorted({(r["company_id"], r[c]) for r in registry.iter_rows(named=True) for c in REGISTRY_SYMBOLS
                   if r.get(c) and r[c] not in symbols and (c == "simbolo_b3" or r[c].removesuffix(".B3") not in tickers)})


def undeclared_final(registry: pl.DataFrame, bars: pl.DataFrame, cash: pl.DataFrame, end: date) -> list:
    """Os proventos da ação que saiu com data com no último pregão dela, ou depois, somados, contra o ``provento_final`` da linha: [(símbolo, último pregão,
    registrado, declarado)] das que não batem. Quem segue negociando no fim da safra não entra."""
    out = []
    for r in registry.iter_rows(named=True):
        own = bars.filter(pl.col("provider_symbol") == r["simbolo_b3"]).select("date", "company_id", "share_type").sort("date").tail(1)
        if own.is_empty() or own["date"][0] >= end:
            continue
        last, company, kind = own.row(0)
        paid = cash.filter((pl.col("company_id") == company) & (pl.col("share_type") == kind) & (pl.col("com_date") >= last))["value_per_share"].sum()
        declared = float(r.get("provento_final") or 0)
        if abs(paid - declared) > 1e-9:
            out.append((r["simbolo_b3"], str(last), paid, declared))
    return out


def issuer_check(cash_raw: pl.DataFrame, bars: pl.DataFrame) -> pl.DataFrame:
    """Identidade do emissor: o fechamento anterior à data ex que a B3 informa contra o da COTAHIST no mesmo código, espécie e dia."""
    number = lambda c: pl.col(c).str.replace_all(r"\.", "").str.replace(",", ".").cast(pl.Float64, strict=False)
    told = cash_raw.select("code", "typeStock", pl.col("dateClosingPricePriorExDate").str.to_date("%d/%m/%Y", strict=False).alias("date"),
                           number("closingPricePriorExDate").alias("b3")).drop_nulls().unique()
    seen = bars.select(pl.col("source_ticker").str.slice(0, 4).alias("code"), "date", pl.col("share_spec").str.split(" ").list.first().alias("typeStock"),
                       "close_raw").unique(["code", "date", "typeStock"], keep="first", maintain_order=True)
    return (told.join(seen, on=["code", "date", "typeStock"]).group_by("code").agg(
        pl.len().alias("comparados"), ((pl.col("close_raw") - pl.col("b3")).abs() <= 0.005 + 1e-6 * pl.col("close_raw").abs()).sum().alias("iguais")).sort("code"))


def changes(series: pl.DataFrame, frozen: pl.DataFrame) -> tuple:
    """(quebras que saem ou entram, dias em que o retorno bruto não é o congelado), nas barras das séries de referência."""
    k = ["provider_symbol", "date"]
    daily = lambda f: f.sort(k).with_columns(
        pl.when(pl.col("adjustment_segment") == pl.col("adjustment_segment").shift(1).over("provider_symbol"))
        .then(pl.col("adjusted_close") / pl.col("adjusted_close").shift(1).over("provider_symbol")).alias("bruto"))
    show = ["bruto", "cash_per_share", "share_ratio", "events", "break_reason"]
    j = daily(frozen).select(*k, *[pl.col(c).alias(c + "_antes") for c in show]).join(daily(series).select(*k, *show), on=k)
    breaks = (j.filter(pl.col("break_reason").is_null() != pl.col("break_reason_antes").is_null())
              .with_columns(pl.when(pl.col("break_reason").is_null()).then(pl.lit("sai")).otherwise(pl.lit("entra")).alias("mudanca")))
    days = j.filter(pl.col("bruto").is_not_null() & pl.col("bruto_antes").is_not_null() & ((pl.col("bruto") - pl.col("bruto_antes")).abs() > DAY_LIMIT))
    other = lambda c: (pl.col(c) - pl.col(c + "_antes")).abs() > 1e-9
    days = days.with_columns(pl.when(other("share_ratio")).then(pl.lit("evento_de_quantidade")).when(other("cash_per_share")).then(pl.lit("provento"))
                             .when(pl.col("cash_per_share") > 0).then(pl.lit("formula")).otherwise(pl.lit("sem_causa")).alias("causa"))
    return breaks.sort(k), days.sort(k)


def queue(series: pl.DataFrame, cash: pl.DataFrame, disagree: list, breaks: pl.DataFrame, days: pl.DataFrame, fewer: list, cut: date) -> pl.DataFrame:
    rows = [("codigo_trocado_antes_do_corte", d["provider_symbol"], d["desde"], f"{', '.join(d['codigos'])} negocia antes do corte e a série parou no código antigo") for d in disagree]
    rows += [("quebra_que_entra", r["provider_symbol"], r["date"], f"{r['break_reason']}: eventos antes {r['events_antes']}, agora {r['events']}")
             for r in breaks.filter(pl.col("mudanca") == "entra").iter_rows(named=True)]
    rows += [("dia_sem_causa", r["provider_symbol"], r["date"], f"retorno bruto {r['bruto_antes']:.6f} passou a {r['bruto']:.6f}") for r in days.filter(pl.col("causa") == "sem_causa").iter_rows(named=True)]
    rows += [("evento_com_menos_registros", r, cut, "a coleta mais nova da B3 perdeu registros deste ato") for r in fewer]
    if "repeat_pending" in cash.columns:
        keys = series.group_by("provider_symbol", "company_id", "share_type").agg(pl.col("date").min().alias("_a"), pl.col("date").max().alias("_b"))
        waiting = cash.filter("repeat_pending").join(keys, on=["company_id", "share_type"]).filter(pl.col("com_date").is_between("_a", "_b", closed="left"))
        rows += [("provento_repetido_sem_prova", r["provider_symbol"], r["com_date"], f"{r['source_repeats']} vezes {r['action']} de {r['value_per_share']}, contado uma")
                 for r in waiting.iter_rows(named=True)]
    apart = (pl.col("log_gross") - pl.col("log_gross").median().over("date")).abs() > JUMP  # against the day, or a market fall lists every share
    jump = series.with_columns(apart.alias("_apart")).filter(pl.col("_apart") & ~pl.col("ratio_event") & pl.col("break_reason").is_null() & (pl.col("date") > cut))
    rows += [("salto_sem_evento", r["provider_symbol"], r["date"], f"log do retorno {r['log_gross']:.3f}") for r in jump.iter_rows(named=True)]
    return pl.DataFrame([(a, b, str(c), d) for a, b, c, d in rows], schema={"tipo": pl.String, "item": pl.String, "data": pl.String, "achado": pl.String}, orient="row").sort("tipo", "item", "data")


def build(cfg: dict, root: Path, out: Path) -> dict:
    cfg, root, out = validate(cfg), Path(root).resolve(), Path(out)
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"{out} já tem arquivos: use uma pasta nova")
    find = lambda p: localizar(Path(p) if Path(p).is_absolute() else root / p, root)
    formation, folder = find(cfg["formacao"]), find(Path(cfg["cotahist"]) / "manifest.json").parent
    vista = vintage_vista(root, folder)
    end = date.fromisoformat(json.loads((folder / "manifest.json").read_text("utf8"))["vista"]["ultimo_pregao"])
    sources = {"formacao": formation, **{f"cotahist {p.name}": p for p in vista}, **{k: find(cfg[k]) for k in ("documentados", "deslistagem")}}

    references = formation_inputs(root, formation.relative_to(root))["signal_reference_series"]
    plan, loaded = recipes([p.as_posix() for p in references], cfg["series"]), []
    for path, name, spec in plan:
        sources[f"serie {name}"] = localizar(Path(path), root)
        loaded.append((name, spec, pl.read_parquet(sources[f"serie {name}"])))
    owners = pl.concat([f.select("provider_symbol").unique() for _, _, f in loaded])
    if owners["provider_symbol"].is_duplicated().any():
        raise SystemExit("um símbolo está em duas séries de referência")
    if clash := sorted(set(owners["provider_symbol"]) & set(cfg["acrescentados"])):
        raise SystemExit(f"acrescentados que já têm série: {clash}")
    cut = max(f["date"].max() for _, _, f in loaded)
    if end < cut:
        raise SystemExit(f"a safra termina em {end}, antes do fim das séries, {cut}")
    parts, disagree, skipped = [], [], []
    for name, spec, f in loaded:
        quotes = market.vista_quotes(vista, tickers_read(f, cfg["codigos_novos"]), BDI[spec["bdi"]], spec["alerta"], end=end)
        old = rebuilt_bars(f, quotes, name)
        new, stopped = later_bars(f, quotes, cut, end, cfg["codigos_novos"])
        between = skipped_bars(f, quotes).select(old.columns)
        skipped.append(between.select("provider_symbol", "date"))
        parts += [old, between, new.select(old.columns)]
        disagree += stopped
        print(name, old.height, "barras relidas,", new.height, "novas,", between.height, "puladas", flush=True)
    extra = added_bars(cfg["acrescentados"], vista, end)
    bars = pl.concat(parts + ([extra.select(parts[0].columns)] if extra is not None else [])).sort("provider_symbol", "date")
    registry = pl.read_csv(sources["deslistagem"], infer_schema=False)
    if absent := missing_from_registry(registry, bars):
        raise SystemExit(f"símbolos do registro da deslistagem sem série: {absent}; declare em acrescentados")

    raw, fewer = {}, []
    for name, act in (("eventos_dinheiro", CASH_ACT), ("eventos_acoes", STOCK_ACT)):
        paths = {f"{name} {Path(e).name}": find(Path(e) / f"{name}.parquet") for e in cfg["eventos"]}
        sources |= paths
        collections = [pl.read_parquet(p) for p in paths.values()]
        raw[name] = union_records(*collections, act=act)
        fewer += [" ".join(str(v) for v in r[:-2]) for r in fewer_records(*collections, act=act).rows()]
    installments = None
    if cfg["parcelas"]:
        sources["parcelas"] = find(cfg["parcelas"])
        installments = pl.read_csv(sources["parcelas"], infer_schema=False)
    codes = market.company_codes(bars)
    identity = issuer_check(raw["eventos_dinheiro"].join(codes.select("code").unique(), on="code"), bars)
    wrong = identity.filter((pl.col("comparados") >= IDENTITY_MIN) & (pl.col("iguais") < IDENTITY_SHARE * pl.col("comparados")))
    if wrong.height:
        raise SystemExit(f"proventos de outro emissor? {wrong.rows()}")
    documented = market.documented_records(sources["documentados"], bars)
    cash, stock = market.b3_events(raw["eventos_dinheiro"], raw["eventos_acoes"], codes, *documented, installments=installments)
    if left := undeclared_final(registry, bars, cash, end):
        raise SystemExit(f"provento com data com no último pregão da ação que saiu, sem provento_final igual no registro: {left}")
    series, bound = total_return(bars, cash, stock, marker_breaks=True, junction_break_log=market.JUNCTION, cash_formula=cfg["formula_dia_ex"],
                                 carried_marks=cfg["formula_dia_ex"] == "canonical")
    series = series.with_columns(pl.lit(market.B3_PRICE_SOURCE).alias("price_source"),
                                 gross_return(pl.col("close").shift(1).over("provider_symbol"), cfg["formula_dia_ex"]).log().alias("log_gross")).drop("share_spec")

    frozen = pl.concat([f for _, _, f in loaded], how="diagonal_relaxed")
    breaks, days = changes(series, frozen)
    listed = series.filter(pl.col("break_reason").is_not_null()).select(
        "provider_symbol", "date", "source_ticker", "break_reason", "events", "ex_marks", "cash_per_share", "close", "log_gross", "adjustment_segment")
    outputs = {"series_b3.parquet": series, "eventos_vinculados.parquet": bound.sort(bound.columns, nulls_last=True), "quebras.csv": listed,
               "quebras_que_mudam.csv": breaks, "dias_que_mudam.csv": days,
               "fila_series.csv": queue(series, cash, disagree, breaks, days, fewer, cut).sort("tipo", "item", "data", "achado")}
    count = lambda f, c: dict(sorted(f.group_by(c).len().iter_rows()))
    report = {"corte_das_series": cut.isoformat(), "fim": end.isoformat(), "simbolos": series["provider_symbol"].n_unique(), "barras": series.height,
              "pregoes_pulados": count(pl.concat(skipped), "provider_symbol"),
              "acrescentados": sorted(cfg["acrescentados"]), "quebras": count(listed, "break_reason"), "quebras_que_mudam": count(breaks, "mudanca"),
              "dias_que_mudam": count(days, "causa"), "codigos_conferidos": identity.filter(pl.col("comparados") >= IDENTITY_MIN).height,
              "codigo_trocado_antes_do_corte": disagree, "fila": count(outputs["fila_series.csv"], "tipo")}
    out.mkdir(parents=True, exist_ok=True)
    for name, frame in outputs.items():
        frame.write_parquet(out / name, compression="zstd") if name.endswith(".parquet") else frame.write_csv(out / name)
    relative = lambda p: p.relative_to(root).as_posix() if p.is_relative_to(root) else p.as_posix()
    manifest = {"configuracao": cfg, "codigo": code_identity("marketdata.live.series_canonicas"), "corte_das_series": cut.isoformat(), "fim": end.isoformat(),
                "fontes": {k: {"arquivo": relative(p), "sha256": compute_file_sha256(p)} for k, p in sources.items()},
                "saidas": {n: {"linhas": f.height, "sha256": compute_file_sha256(out / n)} for n, f in outputs.items()}}
    for name, value in (("relatorio.json", report), ("manifest.json", manifest)):
        (out / name).write_text(json.dumps(value, ensure_ascii=False, indent=1, default=str) + "\n", encoding="utf8")
    print(json.dumps({k: v for k, v in report.items() if k != "codigo_trocado_antes_do_corte"}, ensure_ascii=False))
    return manifest
