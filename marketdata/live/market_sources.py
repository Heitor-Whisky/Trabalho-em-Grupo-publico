"""Dated vintages of the market sources, for the splice of marketdata/live/market.py:

    python -m marketdata fontes b3
    python -m marketdata fontes yahoo [--fim AAAA-MM-DD]

b3: the COTAHIST of the year (data/research/cotahist_b3_<date>: the ZIP, its spot-market parquet in the format of
cotahist_vista_v11_20261004 and a manifest) and the B3 events of every issuer code of the reference series of the formation, plus every
code traded in the spot market after the series end that the FCA maps to one company (data/research/eventos_b3_<date>: the responses as
they came, by marketdata.sources.b3.listed_companies, with the issuer rule of every collection since v8). The trading names come from the
spot market under BDI v1, the old years from cotahist_vista_v11_20261004 and this year from the new file. A year that the old folder has only in
part (2026, up to 01/10) is downloaded again with the vintage once it is over: in January the file of the new year alone would leave October to
December of 2026 out of every series.
yahoo: the daily chart of every symbol the formation's Yahoo collection observed, with the same start and the same ISIN binding as that
collection (data/research/precos_yahoo_<date>: workspace/, precos.parquet, fontes.csv and cobertura.csv in the columns of
precos_yahoo_v12_20261017). The end is the last session of the newest COTAHIST vintage, never today: a bar of an open session would
enter the vintage.

A vintage never overwrites another: an existing folder is refused. Each is written to <name>.parcial and renamed when complete; an
interrupted collection resumes from the partial folder, because saved responses and captures are reused.
"""
import io
import json
import os
import shutil
import zipfile
from datetime import date
from pathlib import Path
from typing import Optional

import polars as pl

from marketdata.fundamentals.release import project_root
from marketdata.live import market
from marketdata.utils.files import compute_file_sha256
from marketdata.utils.insumos import insumo
from marketdata.utils.paths import buscar, localizar

RESEARCH = Path("data/research")
FORMATION = Path(insumo("v17_formacao"))
OLD_VISTA = Path(insumo("cotahist_vista_v11"))
CVM_VINTAGES = Path("data/raw/safras")
ADDED_REASON = ("negociado no à vista (mercado 010, BDI v1) depois do fim das séries de referência; companhia pelo FCA (ticker inteiro declarado pelo CNPJ) "
                "e cadastro da CVM")


def formation_inputs(root: Path, config: Path = FORMATION) -> dict:
    """The inputs of a formation configuration, as paths (path arithmetic only: junctions are never followed)."""
    source = Path(root) / config
    inputs = json.loads(source.read_text(encoding="utf8"))["inputs"]
    resolve = lambda v: Path(os.path.normpath(os.path.join(str(source.parent), v)))
    return {k: [resolve(x) for x in v] if isinstance(v, list) else resolve(v) for k, v in inputs.items()}


def issuer_codes(series: list) -> tuple:
    """Four-letter code -> company of the reference series: the codes of the tickers each symbol traded under and of the symbol itself.
    A code of two companies (a predecessor and its successor under the same code) goes to the company that traded under it last, and on
    a tie (the successor's series carries the predecessor's bars: AMBV, GETI and IMCH in v17) to the last company_id. The company only
    feeds the issuer check of the collection (same CVM code); the events of a code reach every company whose series has the code
    (market.b3_events). The shared codes are returned for the record."""
    rows = pl.concat([s.select("company_id", "date", pl.col(c).str.slice(0, 4).alias("code"))
                      for s in series for c in ("source_ticker", "provider_symbol")])
    last = rows.group_by("code", "company_id").agg(pl.col("date").max().alias("last")).sort("code", "last", "company_id")
    company_of = dict(last.group_by("code", maintain_order=True).agg(pl.col("company_id").last()).iter_rows())
    shared = (last.group_by("code", maintain_order=True).agg(pl.col("company_id"), pl.col("last").cast(pl.String))
              .filter(pl.col("company_id").list.len() > 1))
    return company_of, [{"code": c, "companhias": ids, "ultima_barra": d, "escolhida": company_of[c]} for c, ids, d in shared.iter_rows()]


def trading_names(vista: list, codes) -> tuple:
    """The spot-market short names of each code under BDI v1: every name (normalized) and the last one."""
    from marketdata.sources.b3.listed_companies import normalized

    quotes = (pl.scan_parquet([str(p) for p in vista])
              .filter((pl.col("market_type_code") == "010") & pl.col("bdi_code").is_in(market.BDI_V1)
                      & pl.col("ticker").str.slice(0, 4).is_in(sorted(codes)))
              .select(pl.col("ticker").str.slice(0, 4).alias("code"), "date", "source_line", pl.col("short_name").str.strip_chars())
              .collect().sort("date", "source_line"))
    by_code = quotes.group_by("code", maintain_order=True).agg(pl.col("short_name").last().alias("last"), pl.col("short_name").unique().alias("all"))
    return ({c: {normalized(n) for n in names} for c, names in by_code.select("code", "all").iter_rows()},
            dict(by_code.select("code", "last").iter_rows()))


def series_end(series: list) -> str:
    """Last bar of the reference series, as the vista files write a date (AAAA-MM-DD)."""
    return str(max(s["date"].max() for s in series))


def traded_after(vista: list, end: str, known) -> pl.DataFrame:
    """Four-letter codes traded in the spot market under BDI v1 (the filter of trading_names) after ``end`` and not in ``known``: the tickers traded
    after ``end``, the first session after ``end``, the last session, the first session in the whole spot series (``vista``) and whether that first
    session is after ``end`` (a code that debuted after the series, not an old code outside them, such as a bank)."""
    spot = (pl.scan_parquet([str(p) for p in vista])
            .filter((pl.col("market_type_code") == "010") & pl.col("bdi_code").is_in(market.BDI_V1) & ~pl.col("ticker").str.slice(0, 4).is_in(sorted(known)))
            .with_columns(pl.col("ticker").str.slice(0, 4).alias("code")))
    after = (spot.filter(pl.col("date") > end).group_by("code")
             .agg(pl.col("ticker").unique().sort().alias("tickers"), pl.col("date").min().alias("primeiro_pregao_depois_das_series"),
                  pl.col("date").max().alias("ultimo_pregao")))
    first = spot.group_by("code").agg(pl.col("date").min().alias("primeiro_pregao_na_serie"))
    return (after.join(first, on="code", how="left").with_columns((pl.col("primeiro_pregao_na_serie") > end).alias("estreou_depois_das_series"))
            .collect().sort("code"))


def fca_codes(archives: list) -> pl.DataFrame:
    """Tickers each CNPJ declares in its FCA (valor_mobiliario of every document of ``archives``), ON, PN and Units, with their four-letter code.
    The ticker is kept whole: codes_after_series asks for the ticker traded in the spot market, so a ticker of another market (the B suffix of the
    organized over-the-counter market, a foreign one) whose prefix matches the code of another company never gives the company."""
    from marketdata.live.companies import SHARES

    frames = []
    for path in archives:
        year = Path(path).stem.rsplit("_", 1)[-1]
        with zipfile.ZipFile(path) as archive:
            body = archive.read(f"fca_cia_aberta_valor_mobiliario_{year}.csv")
        frames.append(pl.read_csv(io.BytesIO(body), separator=";", encoding="latin1", infer_schema_length=0)
                      .select("CNPJ_Companhia", "Valor_Mobiliario", "Codigo_Negociacao"))
    if not frames:
        return pl.DataFrame(schema={"code": pl.String, "ticker": pl.String, "cnpj_digitos": pl.String})
    rows = pl.concat(frames).filter(pl.col("Valor_Mobiliario").is_in(SHARES) & pl.col("Codigo_Negociacao").is_not_null())
    tickers = rows.select(pl.col("Codigo_Negociacao").str.strip_chars().str.to_uppercase().alias("ticker"),
                          pl.col("CNPJ_Companhia").str.replace_all(r"\D", "").alias("cnpj_digitos"))
    return (tickers.filter(pl.col("ticker").str.contains(r"^[A-Z0-9]{4}[0-9]{1,2}[A-Z]?$"))
            .select(pl.col("ticker").str.slice(0, 4).alias("code"), "ticker", "cnpj_digitos").unique().sort("code", "ticker", "cnpj_digitos"))


def registry_companies(registry: pl.DataFrame) -> pl.DataFrame:
    """CNPJ (digits) -> company_id of the CVM registry (marketdata.live.companies.registry: one row per CVM code, its latest situation)."""
    return registry.select(pl.col("CNPJ_CIA").str.replace_all(r"\D", "").alias("cnpj_digitos"),
                           ("BR_CVM_" + pl.col("cd_cvm")).alias("company_id"), pl.col("SIT").alias("situacao")).unique().sort("cnpj_digitos", "company_id")


def codes_after_series(traded: pl.DataFrame, declared: pl.DataFrame, companies: pl.DataFrame) -> tuple:
    """Company of each code of ``traded`` (traded_after), by one rule for every company: the CNPJ that declares in the FCA (fca_codes) a ticker of the
    code traded after the series, the whole ticker and not only its four letters, and
    the CVM code of that CNPJ in the registry (registry_companies), the active one when the CNPJ has more than one. Returns ({code: company_id} of
    the codes mapped to exactly one company, [the added codes with their evidence], [the codes left out, with the cause]); a code is never guessed."""
    company_of, added, left_out = {}, [], []
    for row in traded.iter_rows(named=True):
        base = {"code": row["code"], "tickers": list(row["tickers"]), "primeiro_pregao_depois_das_series": row["primeiro_pregao_depois_das_series"],
                "ultimo_pregao": row["ultimo_pregao"], "primeiro_pregao_na_serie": row["primeiro_pregao_na_serie"],
                "estreou_depois_das_series": row["estreou_depois_das_series"]}
        cnpjs = declared.filter(pl.col("ticker").is_in(list(row["tickers"])))["cnpj_digitos"].unique().sort().to_list()
        if not cnpjs:
            prefix = declared.filter(pl.col("code") == row["code"])["cnpj_digitos"].unique().sort().to_list()
            cause = "ticker_negociado_nao_declarado_no_fca" if prefix else "codigo_sem_cnpj_no_fca"
            left_out.append(base | {"cnpjs": prefix, "companhias": [], "causa": cause})
            continue
        if len(cnpjs) > 1:
            left_out.append(base | {"cnpjs": cnpjs, "companhias": [], "causa": "codigo_declarado_por_mais_de_um_cnpj_no_fca"})
            continue
        found = companies.filter(pl.col("cnpj_digitos") == cnpjs[0])
        every = found["company_id"].unique().sort().to_list()
        ids = every if len(every) <= 1 else found.filter(pl.col("situacao") == "ATIVO")["company_id"].unique().sort().to_list()
        if len(ids) != 1:
            cause = "cnpj_sem_codigo_cvm_no_cadastro" if not every else "cnpj_com_mais_de_um_codigo_cvm_sem_um_unico_ativo"
            left_out.append(base | {"cnpjs": cnpjs, "companhias": every, "causa": cause})
            continue
        company_of[row["code"]] = ids[0]
        added.append(base | {"cnpj": cnpjs[0], "companhia": ids[0], "motivo": ADDED_REASON})
    return company_of, added, left_out


def latest_cvm_vintage(root: Path) -> Optional[Path]:
    """The newest CVM vintage (data/raw/safras/<AAAAMMDD> with a manifest), or None."""
    found = sorted(p for p in (Path(root) / CVM_VINTAGES).glob("[0-9]" * 8) if p.is_dir() and (p / "manifest.json").exists())
    return found[-1] if found else None


def cvm_mapping_sources(root: Path, safra: Optional[Path] = None) -> tuple:
    """(FCA archives, registry path) of the CVM vintage ``safra`` (default: the newest), or the stored ones (marketdata.live.companies) when it has none.
    Without an FCA or a registry the codes after the series cannot be mapped, and the collection stops instead of leaving them out unseen."""
    from marketdata.live import companies

    root = Path(root)
    folder = Path(safra) if safra else latest_cvm_vintage(root)
    if folder is not None and not folder.is_absolute():
        folder = root / folder
    archives = companies.fca_archives(root, folder) if folder is not None else []
    registry = folder / companies.REGISTRY_IN_VINTAGE if folder is not None and (folder / companies.REGISTRY_IN_VINTAGE).exists() else root / companies.REGISTRY_FALLBACK
    if not archives or not registry.exists():
        raise FileNotFoundError(f"sem FCA ou cadastro da CVM para mapear os códigos negociados depois das séries (safra: {folder}; cadastro: {registry})")
    return archives, registry


def _partial(target: Path, resume: bool) -> Path:
    if target.exists():
        raise FileExistsError(f"a safra já existe: {target}")
    partial = target.with_name(target.name + ".parcial")
    if partial.exists() and not resume:
        shutil.rmtree(partial)
    partial.mkdir(parents=True, exist_ok=True)
    return partial


def _promote(partial: Path, target: Path, attempts: int = 10, wait: float = 3.0, sleep=None) -> None:
    """Renames the complete partial folder to the vintage. OneDrive holds a folder it is still syncing (a Yahoo vintage has hundreds of
    capture folders) and the rename is refused for a few seconds: it is tried again."""
    import time

    for attempt in range(attempts):
        try:
            partial.rename(target)
            return
        except PermissionError:
            if attempt + 1 == attempts:
                raise
            (sleep or time.sleep)(wait)


def _write_json(path: Path, body: dict) -> None:
    path.write_text(json.dumps(body, ensure_ascii=False, indent=1, default=str) + "\n", encoding="utf8")


YEAR_END = (12, 27)  # a year whose last session is before this day is not whole (the last one of 2010 to 2025 falls on the 28th or later)


def _last_session(path: Path) -> date:
    return date.fromisoformat(str(pl.scan_parquet(path).select(pl.col("date").cast(pl.String).str.slice(0, 10).max()).collect().item()))


def _year_of(path: Path) -> int:
    return int(path.stem.rsplit("_", 1)[1])


def years_to_complete(root: Path, year: int) -> list:
    """The years before ``year`` that the old folder has only in part, or does not have after its last one."""
    old = {_year_of(p): p for p in buscar(root, OLD_VISTA, "COTAHIST_VISTA_*.parquet")}
    if not old:
        return []
    partial = [y for y, p in old.items() if y < year and _last_session(p) < date(y, *YEAR_END)]
    return sorted({*partial, *range(max(old) + 1, year)})


def renew_cotahist(root: Optional[Path] = None, today: Optional[date] = None, year: Optional[int] = None, downloader=None) -> dict:
    """The COTAHIST ZIP of ``year`` (default: this year) and its spot-market parquet, in data/research/cotahist_b3_<today>, with the earlier years the
    old folder lacks (``years_to_complete``) under ``anos_anteriores`` of the manifest."""
    from marketdata.config import load_config
    from marketdata.sources.base import BaseDownloader

    root, today = Path(root or project_root()), today or date.today()
    year = year or today.year
    target = root / RESEARCH / f"cotahist_b3_{today:%Y%m%d}"
    partial = _partial(target, resume=False)
    config = load_config()
    downloader = downloader or BaseDownloader(timeout=config.network.timeout * 2, retries=config.network.retries,
                                              backoff_factor=config.network.backoff_factor, user_agent=config.network.user_agent)

    def fetch(y: int) -> dict:
        url = config.sources.b3_cotahist_pattern.format(year=y)
        archive = partial / f"COTAHIST_A{y}.ZIP"
        result = downloader.download_file(url, archive, force=True, is_zip=True)
        if not result.success:
            shutil.rmtree(partial)
            raise RuntimeError(f"COTAHIST_A{y}: {result.error_message}")
        parsed = market.parse_cotahist_vista(archive, partial / "vista" / f"COTAHIST_VISTA_{y}.parquet")
        return {"url": url, "baixado_em": today.isoformat(), "ano": y, "arquivo": archive.name, "sha256": parsed["source_sha256"],
                "vista": {"arquivo": f"vista/COTAHIST_VISTA_{y}.parquet", "sha256": parsed["target_sha256"], "linhas": parsed["rows"],
                          "primeiro_pregao": parsed["first"], "ultimo_pregao": parsed["last"],
                          "linhas_de_outro_mercado_com_tamanho_errado": parsed["other_market_lines_of_wrong_length"]}}
    earlier = [fetch(y) for y in years_to_complete(root, year)]
    manifest = fetch(year) | ({"anos_anteriores": earlier} if earlier else {})
    _write_json(partial / "manifest.json", manifest)
    _promote(partial, target)
    return manifest | {"safra": str(target)}


def latest_cotahist(root: Path) -> Path:
    # as safras do git (versionado/) e as baixadas (data/); numa pasta mista o manifest e os arquivos podem estar em raízes diferentes
    found = [p for p in buscar(root, RESEARCH, "cotahist_b3_2*", logical=True) if localizar(p / "manifest.json", root).exists()]
    if not found:
        raise FileNotFoundError("nenhuma safra do COTAHIST (python -m marketdata fontes b3)")
    return found[-1]


def vintage_vista(root: Path, vintage: Optional[Path] = None) -> list:
    """The spot-market files of a COTAHIST vintage: the old years of cotahist_vista_v11_20261004 and the vintage's own (``anos_anteriores`` and its
    year). Stops when a year before the vintage's is there only in part or is missing: the sessions in between would be lost without a sign."""
    vintage = Path(vintage or latest_cotahist(root))
    manifest = json.loads(localizar(vintage / "manifest.json", root).read_text(encoding="utf8"))
    own = {m["ano"]: localizar(vintage / m["vista"]["arquivo"], root) for m in [*manifest.get("anos_anteriores", []), manifest]}
    old = [p for p in buscar(root, OLD_VISTA, "COTAHIST_VISTA_*.parquet") if _year_of(p) < manifest["ano"] and _year_of(p) not in own]
    if lacking := [y for y in years_to_complete(root, manifest["ano"]) if y not in own]:
        raise ValueError(f"a safra {vintage.name} não traz o COTAHIST de {lacking}, que a pasta antiga só tem em parte: baixe a safra de novo (fontes b3)")
    return sorted(old, key=_year_of) + [own[y] for y in sorted(own)]


def renew_events(root: Optional[Path] = None, today: Optional[date] = None, config: Path = FORMATION, safra: Optional[Path] = None, **client_args) -> dict:
    """The B3 events of every issuer code of the formation's reference series and of every code traded in the spot market after the series end
    that the FCA maps to exactly one company (codes_after_series; the CVM vintage ``safra``, default the newest), in data/research/eventos_b3_<today>.
    The series codes keep the company issuer_codes gives them. pedido.json records which codes came from the series, which were added and why,
    and the codes traded after the series that were left out, each with its cause."""
    from marketdata.live.companies import registry as read_registry
    from marketdata.sources.b3.listed_companies import collect_to_folder

    root, today = Path(root or project_root()), today or date.today()
    target = root / RESEARCH / f"eventos_b3_{today:%Y%m%d}"
    series = [pl.read_parquet(p, columns=["company_id", "date", "source_ticker", "provider_symbol"])
              for p in formation_inputs(root, config)["signal_reference_series"]]
    company_of, shared = issuer_codes(series)
    vista = vintage_vista(root)
    end = series_end(series)
    archives, registry_path = cvm_mapping_sources(root, safra)
    later, added, left_out = codes_after_series(traded_after(vista, end, company_of), fca_codes(archives), registry_companies(read_registry(registry_path)))
    queried = company_of | later
    partial = _partial(target, resume=True)
    names, last = trading_names(vista, queried)
    rel = lambda p: Path(p).relative_to(root).as_posix() if Path(p).is_relative_to(root) else Path(p).as_posix()
    _write_json(partial / "pedido.json", {"configuracao": Path(config).as_posix(), "codigos": len(queried), "codigos_das_series": len(company_of),
                                          "codigos_compartilhados": shared, "nomes_de_pregao": [p.relative_to(root).as_posix() for p in vista],
                                          "companhia_do_codigo": queried, "origem_do_codigo": {c: "series" if c in company_of else "negociado_depois_das_series" for c in sorted(queried)},
                                          "depois_das_series": {"fim_das_series": end, "regra": ADDED_REASON, "fca": [rel(a) for a in archives], "cadastro": rel(registry_path),
                                                                "acrescentados": added, "sem_companhia": left_out}})
    manifest = collect_to_folder(partial, queried, names, last, **client_args)
    other_cvm = []
    if later and (partial / "emissores.parquet").exists():
        issuers = pl.read_parquet(partial / "emissores.parquet")
        if {"code", "code_cvm", "same_cvm"} <= set(issuers.columns):
            other_cvm = sorted(issuers.filter(pl.col("code").is_in(sorted(later)) & pl.col("code_cvm").is_not_null()
                                              & ~pl.col("same_cvm").fill_null(False))["code"].to_list())
    _promote(partial, target)
    return {"safra": str(target), "codigos": len(queried), "codigos_das_series": len(company_of), "codigos_compartilhados": [s["code"] for s in shared],
            "codigos_acrescentados": sorted(later), "codigos_sem_companhia": [r["code"] for r in left_out],
            "acrescentados_que_estrearam_depois_das_series": [a["code"] for a in added if a["estreou_depois_das_series"]],
            "acrescentados_com_codigo_cvm_da_b3_diferente": other_cvm,
            **{k: manifest.get(k) for k in ("requests_this_run", "cash_events", "stock_events", "issuers_by_status")}}


def renew_b3(root: Optional[Path] = None, today: Optional[date] = None, **client_args) -> dict:
    """COTAHIST, then events. The FCA and the registry the events need are checked first, so a missing one stops before the COTAHIST vintage is
    written: a COTAHIST vintage of the day would make a second try on the same day stop with 'a safra já existe'."""
    cvm_mapping_sources(Path(root or project_root()))
    return {"cotahist": renew_cotahist(root, today), "eventos": renew_events(root, today, **client_args)}


def yahoo_request(root: Path, sources_csv: Path, end: date):
    """The request of the formation's Yahoo collection (its observed symbols, start and ISIN bindings, from each capture's query) up to ``end``."""
    from marketdata.services.extraction_service import ExtractionRequest

    sources = pl.read_csv(sources_csv, infer_schema_length=0).filter(pl.col("status") == "observed")
    queries = {s: json.loads((Path(root) / Path(p.replace("\\", "/")) / "manifest.json").read_text(encoding="utf8"))["query"]
               for s, p in sources.select("provider_symbol", "snapshot").iter_rows()}
    starts = {q["start"] for q in queries.values()}
    if len(starts) != 1:
        raise ValueError(f"capturas com inícios diferentes: {sorted(starts)}")
    return ExtractionRequest(source="yahoo", start=date.fromisoformat(starts.pop()), end=end, identifiers=sorted(queries),
                             bindings={s: q["binding"] for s, q in queries.items() if q["binding"]})


def renew_yahoo(root: Optional[Path] = None, today: Optional[date] = None, end: Optional[date] = None, config: Path = FORMATION, source=None) -> dict:
    """The daily charts of the formation's Yahoo symbols, in data/research/precos_yahoo_<today>."""
    root, today = Path(root or project_root()), today or date.today()
    if end is None:
        end = date.fromisoformat(json.loads((latest_cotahist(root) / "manifest.json").read_text(encoding="utf8"))["vista"]["ultimo_pregao"])
    if end >= today:
        raise ValueError(f"o fim ({end}) tem de ser um pregão encerrado, antes de {today}")
    target = root / RESEARCH / f"precos_yahoo_{today:%Y%m%d}"
    request = yahoo_request(root, formation_inputs(root, config)["sources"], end)
    partial = _partial(target, resume=True)
    if source is None:
        from marketdata.sources.yahoo import YahooSource
        source = YahooSource(partial / "workspace" / "yahoo")
    tables, meta = source.fetch(request)
    prices = tables["prices"]
    prices = (prices.select(market.YAHOO_COLUMNS).with_columns(pl.col("volume").cast(pl.Int64)).sort("provider_symbol", "date")
              if prices.height else pl.DataFrame(schema={c: pl.String for c in market.YAHOO_COLUMNS}))
    final = lambda p: (RESEARCH / target.name / Path(p).relative_to(partial)).as_posix()
    rows = [{"provider_symbol": s["query"]["symbol"], "status": s["status"], "snapshot": final(s["path"]),
             "chart_sha256": s.get("hashes", {}).get("chart.json"), "obtained_at": s.get("obtained_at")} for s in meta["snapshots"]]
    found = {r["provider_symbol"] for r in rows}
    rows += [{"provider_symbol": c["provider_symbol"], "status": c["status"], "snapshot": None, "chart_sha256": None, "obtained_at": None}
             for c in tables["coverage"].to_dicts() if c["provider_symbol"] not in found]
    fontes = pl.DataFrame(rows, schema={c: pl.String for c in ["provider_symbol", "status", "snapshot", "chart_sha256", "obtained_at"]}).sort("provider_symbol")
    prices.write_parquet(partial / "precos.parquet", compression="zstd")
    fontes.write_csv(partial / "fontes.csv")
    tables["coverage"].select(pl.all().cast(pl.String)).write_csv(partial / "cobertura.csv")
    manifest = {"baixado_em": today.isoformat(), "configuracao": Path(config).as_posix(), "inicio": str(request.start), "fim": str(end),
                "simbolos": len(request.identifiers), "por_situacao": fontes.group_by("status").len().sort("status").to_dicts(),
                "linhas": prices.height, "sha256": {n: compute_file_sha256(partial / n) for n in ("precos.parquet", "fontes.csv", "cobertura.csv")}}
    _write_json(partial / "manifest.json", manifest)
    _promote(partial, target)
    return manifest | {"safra": str(target)}
