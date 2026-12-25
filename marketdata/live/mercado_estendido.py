"""Os insumos de mercado de uma formação, estendidos até o último pregão de uma safra nova (fase F, bloqueio B7).

É a montagem do Bloco 8 (versionado/insumos/formacao/mercado_bloco8/montar.py, "congelar e emendar", pesquisador, 26/11/2026) sem os caminhos e as
datas fixos: o arquivo que a formação anterior leu vem primeiro, sem mudança, e a extensão vem das safras dadas. As contas são as de ``market``.

A configuração (JSON) traz exatamente:
- ``formacao``: a formacao.json cujos insumos se estendem; ``corte``: o último pregão deles (conferido);
- ``cotahist``, ``eventos``, ``yahoo``: as pastas das safras; ``documentados``: o csv dos eventos documentados;
- ``eventos`` pode ser uma lista de pastas, da mais antiga à mais nova: b3_total_return.union_records lê cada ato da mais nova que o tem;
- ``parcelas``: a tabela dos registros iguais de provento (versionado/live/parcelas_b3/parcelas_iguais.csv; b3_total_return.cash_events), ou null para
  contar cada repetição uma vez, a regra anterior a 23/12/2026;
- ``formula_dia_ex``: a das séries que se estendem (``reinvest`` ou ``canonical``; b3_total_return.gross_return), a mesma das barras congeladas (canonical: também a letra
  que sobra, como em series_canonicas);
- ``series``: para cada série de ``signal_reference_series``, pelo fim do caminho dela, a receita {"bdi": "v1" ou "v2", "alerta": [...],
  "documentados": true ou false}, ou null na série sem papel vivo, que fica como está. Série sem entrada para a montagem.

Sem licença do Yahoo (variante de 24/12/2026, desligada: só vale com decisão do pesquisador), ``yahoo`` é null e a configuração traz ``precos_da_b3``:
{"serie": <series_b3.parquet na fórmula canônica, até o último pregão da safra>, "indice": <csv date,close,fonte> ou null}. O preço de cada papel segue, do último
pregão congelado em diante, pela série da B3 (``b3_prices``), e o do índice, pelos fechamentos documentados.

Saídas, numa pasta nova: precos.parquet, volumes_liquidez.parquet, series/<origem>.parquet, series_b3_formacao.parquet, fontes_extensao.csv (a captura
de cada símbolo do Yahoo estendido), fila_mercado.csv (o que ler com o pesquisador: ``fila``), relatorio.json, insumos.json (as chaves de ``inputs``
que a formação nova troca) e manifest.json (sha256 das fontes e das saídas). Nada muda nos arquivos anteriores.
"""
import json
import os
from datetime import date, timedelta
from pathlib import Path

import polars as pl

from marketdata.live import market
from marketdata.live.market_sources import vintage_vista
from marketdata.services.b3_total_return import CASH_ACT, STOCK_ACT, fewer_records, union_records
from marketdata.utils.code_identity import code_identity
from marketdata.utils.files import compute_file_sha256
from marketdata.utils.paths import localizar

KEYS = {"formacao", "corte", "cotahist", "eventos", "yahoo", "documentados", "parcelas", "formula_dia_ex", "series"}
B3_PRICES = "precos_da_b3"  # opcional, e só com yahoo null
INDEX = "^BVSP"
RECIPE = {"bdi", "alerta", "documentados"}
BDI = {"v1": market.BDI_V1, "v2": market.BDI_V2}
FORMULAS = ("reinvest", "canonical")
QUEUE = {"tipo": pl.String, "item": pl.String, "data": pl.String, "achado": pl.String}


def validate(cfg: dict) -> dict:
    if not isinstance(cfg, dict) or set(cfg) - {B3_PRICES} != KEYS:
        raise SystemExit(f"a configuração do mercado estendido pede exatamente {sorted(KEYS)}")
    b3 = cfg.get(B3_PRICES)
    if (cfg["yahoo"] is None) != (b3 is not None) or (b3 is not None and (not isinstance(b3, dict) or set(b3) != {"serie", "indice"} or not b3["serie"])):
        raise SystemExit(f"ou yahoo é uma pasta, ou yahoo é null e {B3_PRICES} traz serie e indice")
    if cfg["formula_dia_ex"] not in FORMULAS:
        raise SystemExit(f"formula_dia_ex pede uma de {FORMULAS}")
    if not (isinstance(cfg["eventos"], str) or (isinstance(cfg["eventos"], list) and cfg["eventos"] and all(isinstance(e, str) for e in cfg["eventos"]))):
        raise SystemExit("eventos pede uma pasta ou uma lista de pastas, da mais antiga à mais nova")
    for name, spec in cfg["series"].items():
        if spec is not None and (set(spec) != RECIPE or spec["bdi"] not in BDI or not isinstance(spec["alerta"], list) or not isinstance(spec["documentados"], bool)):
            raise SystemExit(f"series.{name}: pede null ou exatamente {sorted(RECIPE)}, com bdi em {sorted(BDI)}")
    return cfg


def recipes(paths: list, series: dict) -> list:
    """[(caminho da formação, nome, receita)]: cada série da formação com a sua entrada, e nenhuma entrada sobrando."""
    out = []
    for path in paths:
        text = path.replace("\\", "/")
        names = [n for n in series if text == n or text.endswith("/" + n)]
        if len(names) != 1:
            raise SystemExit(f"a série {text} da formação tem {len(names)} entradas em series: a configuração pede uma")
        out.append((path, names[0], series[names[0]]))
    if sorted(n for _, n, _ in out) != sorted(series):
        raise SystemExit("series tem entrada que não é série da formação, ou que serve a duas")
    return out


def last_day(frame: pl.DataFrame, cut: date, name: str) -> pl.DataFrame:
    """O arquivo congelado, só se ele termina no corte: um corte antes do fim apagaria barras, e um depois deixaria um buraco."""
    last = frame["date"].max()
    if last != cut:
        raise SystemExit(f"{name} termina em {last}, não no corte {cut}")
    return frame


def ex_day_formula(series: pl.DataFrame, formula: str, name: str) -> list:
    """Os dias-ex da série congelada fora da fórmula declarada (vão à fila); para se a outra fórmula explica mais dias, porque a emenda misturaria as duas."""
    from marketdata.cadeia_base.retornos import ex_days_off_formula

    off = {f: ex_days_off_formula(series, f) for f in FORMULAS}
    other = next(f for f in FORMULAS if f != formula)
    if off[formula].height > off[other].height:
        raise SystemExit(f"a série {name} está na fórmula {other}, não na {formula} da configuração: {off[formula].height} dias-ex fora dela, contra {off[other].height}")
    return [{"provider_symbol": s, "date": d} for s, d in off[formula].iter_rows()]


def pending_repeats(cash: pl.DataFrame, tail: pl.DataFrame, cut: date, end: date) -> list:
    """Os proventos novos que a B3 repete e nenhuma prova decide (contam uma vez), dos papéis estendidos: o aviso tem de ser lido."""
    new = cash.filter(pl.col("repeat_pending") & (pl.col("com_date") >= cut) & (pl.col("com_date") < end)).select(
        "company_id", "share_type", "com_date", "action", "value_per_share", "source_repeats")
    return new.join(tail.select("company_id", "share_type", "provider_symbol").unique(), on=["company_id", "share_type"]).sort(
        "provider_symbol", "com_date", "action", "value_per_share").to_dicts()


def b3_prices(frozen: pl.DataFrame, bars: pl.DataFrame, cut: date, end: date, index: pl.DataFrame = None) -> tuple:
    """(cauda, relatório) dos preços do Yahoo (``frozen``) depois de ``cut``, sem captura nova: o fechamento ajustado segue o da série da B3 do mesmo papel (``bars``,
    na fórmula canônica) a partir do último pregão congelado, e para no primeiro pregão em que a série quebra, porque dali em diante o retorno não se conhece.
    O nível se acerta no último dia que as duas fontes têm. No papel sem negócio no último pregão congelado esse dia é o do negócio anterior: o Yahoo repete o preço
    e já anda no dia ex, e a B3 só traz o evento no negócio seguinte, então dias diferentes o contariam duas vezes. O símbolo com pregão na B3 entre a última
    barra congelada e o corte contradiz o arquivo e não se estende, como em ``extend_yahoo``. ``index``: (date, close) do índice."""
    from marketdata.utils.identifiers import b3_symbol

    last = {r["provider_symbol"]: r for r in frozen.sort("provider_symbol", "date").group_by("provider_symbol", maintain_order=True).last().iter_rows(named=True)}
    series = {s[0]: f.sort("date") for s, f in bars.filter(pl.col("date") <= end).partition_by("provider_symbol", as_dict=True).items()}
    adjusted = {s[0]: f for s, f in frozen.filter(pl.col("adjusted_close") > 0).select("provider_symbol", "date", pl.col("adjusted_close").alias("_frozen")).partition_by(
        "provider_symbol", as_dict=True).items()}
    parts, report = [], {"cut": cut.isoformat(), "symbols": len(last), "extended": 0, "bars": 0, "without_capture": [], "without_overlap": [], "frozen_disagrees": [],
                         "close_differs": [], "stopped_at_break": [], "source": "b3"}
    for symbol, row in sorted(last.items()):
        if symbol == INDEX:
            if index is None:
                report["without_capture"].append(symbol)
                continue
            new = index.filter((pl.col("date") > row["date"]) & (pl.col("date") <= end)).sort("date").with_columns(
                pl.col("close").alias("adjusted_close"), pl.lit(None, pl.Int64).alias("volume"), pl.lit(row["isin"], pl.String).alias("isin"))
        else:
            own = series.get(b3_symbol(symbol) or "")
            if own is None:
                report["without_capture"].append(symbol)
                continue
            before = own.filter(pl.col("date") <= row["date"]).join(adjusted[symbol], on="date").sort("date").tail(1) if symbol in adjusted else own.head(0)
            if not before.height:
                report["without_overlap"].append({"provider_symbol": symbol, "last_frozen": row["date"].isoformat()})
                continue
            new = own.filter(pl.col("date") > row["date"])
            past = new.filter(pl.col("date") <= cut).height
            if past:
                report["frozen_disagrees"].append({"provider_symbol": symbol, "ultima_congelada": row["date"].isoformat(), "barras_antes_do_corte": past})
                continue
            broken = new.filter((pl.col("adjustment_segment") != before["adjustment_segment"][0]) | pl.col("break_reason").is_not_null()).head(1)
            if broken.height:
                report["stopped_at_break"].append({"provider_symbol": symbol, "date": broken["date"][0].isoformat(), "break_reason": broken["break_reason"][0]})
                new = new.filter(pl.col("date") < broken["date"][0])
            new = new.with_columns(pl.col("adjusted_close") * (before["_frozen"][0] / before["adjusted_close"][0]))
        if not new.height:
            continue
        given = {"provider_symbol": pl.lit(symbol), "adjusted_close_returned": pl.lit(False), "currency": pl.lit(row["currency"], pl.String), "timezone": pl.lit(row["timezone"], pl.String)}
        columns = [given.get(c, pl.col(c) if c in new.columns else pl.lit(None)).cast(frozen.schema[c]).alias(c) for c in frozen.columns]
        parts.append(new.select(columns))
        report["extended"] += 1
        report["bars"] += new.height
    tail = pl.concat(parts) if parts else frozen.head(0)
    return tail.sort("provider_symbol", "date"), report


def queue(report: dict, cut: date) -> pl.DataFrame:
    """A fila de curadoria do mercado: cada ponto da emenda que pede leitura antes de o retorno das janelas novas valer."""
    rows = []

    def add(kind, item, day, finding):
        rows.append({"tipo": kind, "item": item, "data": str(day), "achado": finding})
    sources = {f"série {n}": r for n, r in report["series_b3"].items()} | {"volumes": report["volumes"]}
    for name, r in sources.items():
        for b in r.get("breaks", []):
            add("quebra_de_segmento", b["provider_symbol"], b["date"], f"{b['break_reason']} ({name}); sem evento registrado, o retorno fica NA com causa")
        for d in r.get("frozen_disagrees", []):
            add("codigo_trocado_antes_do_corte", d["provider_symbol"], d["desde"], f"{', '.join(d['codigos'])} negocia desde {d['desde']} e o arquivo parou no código antigo ({name})")
        for d in r.get("ex_days_off_formula", []):
            add("dia_ex_fora_da_formula", d["provider_symbol"], d["date"], f"o retorno congelado não é o da fórmula declarada ({name}); a barra congelada fica")
        for d in r.get("repeats_pending", []):
            add("provento_repetido_sem_prova", d["provider_symbol"], d["com_date"], f"a B3 repete {d['source_repeats']} vezes {d['action']} de {d['value_per_share']} por ação, "
                f"contado uma vez ({name}): ler o aviso e refazer a tabela das parcelas")
        for s in r.get("without_new_bars", []):
            add("sem_barra_nova", s, cut, f"vivo no corte e sem pregão depois ({name}): conferir se saiu da bolsa")
        for v in r.get("splice_revisions", []):
            add("revisao_na_emenda", v["provider_symbol"], cut, f"{v['column']} era {v['frozen']} e a safra dá {v['recomputed']} ({name}); a barra congelada fica")
        for v in r.get("isin_changed", []):
            add("isin_trocado", v["provider_symbol"], v["desde"], f"{v['isin_congelado']} passou a {', '.join(v['isin_novo'])} ({name})")
    for e in report.get("eventos_com_menos_registros", []):
        add("evento_com_menos_registros", e["ato"], cut, f"a coleta nova da B3 traz {e['depois']} registros e a anterior trazia {e['antes']}: conferir se perdeu uma parcela")
    y = report["yahoo"]
    for d in y.get("stopped_at_break", []):
        add("preco_b3_para_na_quebra", d["provider_symbol"], d["date"], f"{d['break_reason']}: sem o Yahoo, a janela que passa deste pregão fica sem retorno")
    for s in y["without_capture"]:
        add("yahoo_sem_captura", s, cut, "a safra não tem o símbolo: o preço para no corte")
    for d in y["without_overlap"]:
        add("yahoo_sem_barra_comum", d["provider_symbol"], d["last_frozen"], "a captura não tem o último pregão congelado: sem ele o nível não emenda; refazer a captura")
    for d in y["frozen_disagrees"]:
        add("yahoo_outro_passado", d["provider_symbol"], d["ultima_congelada"], f"{d['barras_antes_do_corte']} pregões antes do corte que o arquivo congelado não tem: não estendido")
    for d in y["close_differs"]:
        add("yahoo_close_em_outra_escala", d["provider_symbol"], cut, f"close congelado {d['frozen']:.6g}, capturado {d['capture']:.6g}: grupamento ou desdobramento depois do corte")
    return pl.DataFrame(rows, schema=QUEUE).sort("tipo", "item", "data")


def against(manifest: dict, previous: dict) -> dict:
    """{saída: igual} contra o manifest de uma montagem anterior da mesma extensão: a prova de que o pacote devolve os mesmos bytes. Só os parquets: os csv
    de hoje trazem outra fila, e a fonte de cada símbolo se confere à parte."""
    old = {n: s["sha256"] for n, s in previous["saidas"].items() if n.endswith(".parquet")}
    new = {n: s["sha256"] for n, s in manifest["saidas"].items() if n.endswith(".parquet")}
    return {n: old.get(n) == new.get(n) for n in sorted(set(old) | set(new))}


def build(cfg: dict, root: Path, out: Path) -> dict:
    cfg, root, out = validate(cfg), Path(root), Path(out)
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"{out} já tem arquivos: use uma pasta nova")
    find = lambda p: localizar(Path(p) if Path(p).is_absolute() else root / p, root)
    formation = find(cfg["formacao"])
    inputs = json.loads(formation.read_text("utf8"))["inputs"]
    path_of = lambda v: localizar(Path(os.path.normpath(os.path.join(str(formation.parent), v))), root)
    cut, cotahist = date.fromisoformat(cfg["corte"]), Path(cfg["cotahist"])
    events = [Path(e) for e in ([cfg["eventos"]] if isinstance(cfg["eventos"], str) else cfg["eventos"])]
    end = date.fromisoformat(json.loads(find(cotahist / "manifest.json").read_text("utf8"))["vista"]["ultimo_pregao"])
    if end <= cut:
        raise SystemExit(f"a safra termina em {end}, no corte {cut} ou antes dele: não há o que estender")
    plan = recipes(inputs["signal_reference_series"], cfg["series"])
    vista = vintage_vista(root, find(cotahist / "manifest.json").parent)
    context = cut - timedelta(days=market.STALE_DAYS + 31)
    report, outputs, swapped = {"corte": cut.isoformat(), "fim": end.isoformat(), "series_b3": {}, "eventos_com_menos_registros": []}, {}, {}
    sources = {k: path_of(inputs[k]) for k in ("prices", "liquidity_volumes", "supplementary_prices")}

    prices = last_day(pl.read_parquet(sources["prices"]), cut, "prices")
    captures = {}
    if cfg["yahoo"] is None:
        sources[B3_PRICES] = find(cfg[B3_PRICES]["serie"])
        bars, index = pl.read_parquet(sources[B3_PRICES]), None
        if bars["date"].max() != end:
            raise SystemExit(f"{sources[B3_PRICES]} termina em {bars['date'].max()}, e a safra em {end}: monte as séries da B3 com a mesma safra")
        off = ex_day_formula(bars, "canonical", B3_PRICES)
        if off:
            raise SystemExit(f"{sources[B3_PRICES]} tem {len(off)} dias-ex fora da fórmula canônica: {off[:3]}")
        if cfg[B3_PRICES]["indice"]:
            sources["indice"] = find(cfg[B3_PRICES]["indice"])
            index = pl.read_csv(sources["indice"], schema_overrides={"date": pl.Date, "close": pl.Float64, "fonte": pl.String})
            if index["fonte"].fill_null("").str.strip_chars().eq("").any() or index["date"].is_duplicated().any():
                raise SystemExit("o índice pede uma linha por pregão, cada uma com a fonte")
        tail, report["yahoo"] = b3_prices(prices, bars, cut, end, index)
        observed = tail.select("provider_symbol").unique().with_columns(pl.when(pl.col("provider_symbol") == INDEX).then(pl.lit(cfg[B3_PRICES]["indice"])).otherwise(
            pl.lit(cfg[B3_PRICES]["serie"])).alias("snapshot"))
    else:
        sources["yahoo_fontes"] = find(Path(cfg["yahoo"]) / "fontes.csv")
        observed = pl.read_csv(sources["yahoo_fontes"], infer_schema_length=0).filter(pl.col("status") == "observed")
        known = set(prices["provider_symbol"])
        captures = {s: find(p.replace("\\", "/") + "/chart.json") for s, p in observed.select("provider_symbol", "snapshot").iter_rows() if s in known}
        tail, report["yahoo"] = market.extend_yahoo(prices, captures, cut, end)
    outputs["precos.parquet"], swapped["prices"] = market.splice(prices, tail), "precos.parquet"
    outputs["fontes_extensao.csv"] = observed.filter(pl.col("provider_symbol").is_in(sorted(set(tail["provider_symbol"])))).select(
        "provider_symbol", pl.col("snapshot").str.replace_all(r"\\", "/"), *[c for c in ("chart_sha256", "isin") if c in observed.columns]).sort("provider_symbol")

    volumes = last_day(pl.read_parquet(sources["liquidity_volumes"]), cut, "liquidity_volumes")
    quotes = market.vista_quotes(vista, market.lineage_tickers(market.live_symbols(volumes, cut)), market.BDI_V2, start=context, end=end)
    tail, report["volumes"] = market.extend_volumes(volumes, quotes, cut, end)
    outputs["volumes_liquidez.parquet"], swapped["liquidity_volumes"] = market.splice(volumes, tail), "volumes_liquidez.parquet"

    sources["documentados"], raw = find(cfg["documentados"]), {}
    for name, act in (("eventos_dinheiro", CASH_ACT), ("eventos_acoes", STOCK_ACT)):
        paths = {(name if len(events) == 1 else f"{name} {e.name}"): find(e / f"{name}.parquet") for e in events}
        sources |= paths
        collections = [pl.read_parquet(p) for p in paths.values()]
        raw[name] = union_records(*collections, act=act)
        report["eventos_com_menos_registros"] += [{"ato": " ".join(str(v) for v in r[:-2]), "antes": r[-1], "depois": r[-2]} for r in fewer_records(*collections, act=act).rows()]
    cash_raw, stock_raw, installments = raw["eventos_dinheiro"], raw["eventos_acoes"], None
    if cfg["parcelas"]:
        sources["parcelas"] = find(cfg["parcelas"])
        installments = pl.read_csv(sources["parcelas"], infer_schema=False)
    tails, swapped["signal_reference_series"] = [], []
    for path, name, spec in plan:
        if spec is None:
            swapped["signal_reference_series"].append({"sem_mudanca": path})
            continue
        sources[f"serie {name}"] = path_of(path)
        series = pl.read_parquet(sources[f"serie {name}"])
        if series["date"].max() > cut:
            raise SystemExit(f"a série {name} vai além do corte {cut}")
        off = ex_day_formula(series, cfg["formula_dia_ex"], name)
        quotes = market.vista_quotes(vista, market.lineage_tickers(market.live_symbols(series, cut)), BDI[spec["bdi"]], spec["alerta"],
                                     start=min(context, market.quotes_start(series, cut)), end=end)
        extra = market.documented_records(sources["documentados"], series) if spec["documentados"] else ((), ())
        cash, stock = market.b3_events(cash_raw, stock_raw, market.company_codes(series), *extra, installments=installments)
        tail, report["series_b3"][name] = market.extend_b3_series(series, quotes, cash, stock, cut, end, cash_formula=cfg["formula_dia_ex"])
        report["series_b3"][name]["ex_days_off_formula"] = off
        if installments is not None:
            report["series_b3"][name]["repeats_pending"] = pending_repeats(cash, tail, cut, end)
        target = f"series/{name.removesuffix('/series_b3.parquet').replace('/', '__')}.parquet"
        outputs[target] = market.splice(series, tail)
        swapped["signal_reference_series"].append(target)
        tails.append(tail)
        print(name, report["series_b3"][name]["extended"], "de", report["series_b3"][name]["live"], flush=True)
    supplementary = pl.read_parquet(sources["supplementary_prices"])
    if tails:
        outputs["series_b3_formacao.parquet"] = market.splice(supplementary, pl.concat([market.project_series(t, supplementary) for t in tails]))
        swapped["supplementary_prices"] = "series_b3_formacao.parquet"
    outputs["fila_mercado.csv"] = queue(report, cut)

    for name, frame in outputs.items():
        (out / name).parent.mkdir(parents=True, exist_ok=True)
        frame.write_parquet(out / name, compression="zstd") if name.endswith(".parquet") else frame.write_csv(out / name)
    sources |= {"formacao": formation, **{f"cotahist {p.name}": p for p in vista}, **{f"yahoo {s}": p for s, p in captures.items() if p.exists()}}
    relative = lambda p: p.relative_to(root).as_posix() if p.is_relative_to(root) else p.as_posix()
    manifest = {"configuracao": cfg, "codigo": code_identity("marketdata.live.mercado_estendido"), "corte": cut.isoformat(), "fim": end.isoformat(),
                "fontes": {k: {"arquivo": relative(p), "sha256": compute_file_sha256(p)} for k, p in sources.items()},
                "saidas": {n: {"linhas": f.height, "linhas_depois_do_corte": f.filter(pl.col("date") > cut).height if "date" in f.columns else None,
                               "sha256": compute_file_sha256(out / n)} for n, f in outputs.items()}}
    for name, value in (("relatorio.json", report), ("insumos.json", swapped), ("manifest.json", manifest)):
        (out / name).write_text(json.dumps(value, ensure_ascii=False, indent=1, default=str) + "\n", encoding="utf8")
    print(json.dumps({"fim": end.isoformat(), "fila": dict(outputs["fila_mercado.csv"].group_by("tipo").len().sort("tipo").iter_rows())}, ensure_ascii=False))
    return manifest
