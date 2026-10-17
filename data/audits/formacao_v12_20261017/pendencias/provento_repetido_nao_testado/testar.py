"""Teste de provento repetido (método da v9) nas 149 janelas da série B3 que ficaram `nao_testado` na base v11.4 (pendência da v12).

Executar da raiz: PYTHONUTF8=1 python data/audits/formacao_v12_20261017/pendencias/provento_repetido_nao_testado/testar.py
Pendência: as janelas com provento_repetido_estado == 'nao_testado' em
data/exports/mestrado_didatico_v11_4_20261016/base_principal.parquet (139 somente_b3 e 10 corrigido_para_b3, 23 papéis B3). O estado
vem de marketdata/services/quality_flags.py (dividend_test_state): janela que usa a série B3 e não está nos alertas da v9 com o mesmo
instrumento e as mesmas datas.
Método: o da v9, sem mudar nenhuma regra (data/audits/revisao_v9_20261003/proventos/classificar.py, repeated_events e
alternative_returns, com os auxiliares de data/audits/revisao_v9_20261003/comum.py). noise, raw_test, with_benchmark_span,
link_repeats e as constantes (VALUE_TOLERANCE 1e-8, NOISE_SESSIONS 250, NOISE_MIN_BARS 20) são importados de comum.py;
repeated_events é cópia literal; o que comum.py amarrava às duas construções da v9 (277 e recuperadas) foi generalizado para uma
lista de construções, cada uma com série, eventos vinculados, eventos da B3 e mapa código -> companhia como no seu construir.py:
- 277 (serie_b3_20261002) e recuperadas (serie_b3_recuperadas_20261003): como em comum.py;
- 32 da v11 (serie_b3_v11_20261004): eventos_b3_v11_20261004, candidatos_novas_base.csv (com os antecessores);
- Fictor (serie_b3_fictor_v11_20261004): eventos_b3_fictor_v11_20261004, ATOM do candidato mais FICT e FASA (emissores.parquet,
  role auxiliar_mesmo_emissor), sem eventos em ações (tabela vazia com o esquema de stock_events, como no construir.py);
- sucessões GOL/Azul (serie_b3_sucessoes_v11_20261004): eventos_b3_recuperadas_20261003 com o mapa GOLL -> BR_CVM_019569 e
  AZUL -> BR_CVM_024112 do construir.py. A construção não gravou eventos_vinculados.parquet: os eventos vinculados são refeitos
  com total_return sobre os pregões gravados (a vinculação não depende das quebras) e conferidos contra o manifest.json
  (bound_events) e contra cash_per_share, share_ratio e events de cada pregão da série;
- Smiles S.A. (serie_b3_smiles_v11_2_20261005): proventos documentados do E21 (13 colunas da B3), SMLE -> BR_CVM_023140, sem eventos
  em ações.
A junção com a COTAHIST de comum.series (quote_factor, share_spec, bdi_code) não é usada pelo teste e foi omitida; as colunas do
pregão anterior (prev_*, junction, next_ex_marks, next_same_distribution) são as mesmas. Ibovespa (^BVSP) de
data/research/precos_yahoo_v11_20261004/precos.parquet; calendário de data/audits/formacao_v11_2_20261005/resultado/calendario.parquet.
Janelas: chave, instrumento e pontas de data/audits/formacao_v11_2_20261005/resultado/retornos_formacao.parquet (3 meses), iguais às
da base; símbolo B3 = provider_symbol quando termina em .B3, senão ticker + '.B3'. Retorno usado = return_yahoo_adj da formação (nas
10 corrigido_para_b3 ele já é o retorno da janela na série B3; conferido contra a série).
Conferência do método (antes): as funções generalizadas refazem todas as janelas somente_b3/corrigido_para_b3 dos alertas da v9
(data/audits/revisao_v9_20261003/proventos/alertas_janela.parquet), (A) com os insumos da v9 e (B) com os insumos desta rodada e as
seis construções; classes, ret_alt_prov_rep_pct e os eventos (proventos_repetidos_janelas.csv da v9) devem ser iguais.
Saídas: resultado_teste.parquet (uma linha por janela), proventos_repetidos_janelas.csv (eventos, formato da v9), resultado.json.
"""
import json
import math
import sys
from datetime import date
from pathlib import Path

sys.dont_write_bytecode = True  # não gravar __pycache__ nas pastas da v9
import polars as pl  # noqa: E402

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT / "data/audits/revisao_v9_20261003"))
from comum import KEY, NOISE_MIN_BARS, NOISE_SESSIONS, PAYMENT, VALUE_TOLERANCE, link_repeats, noise, raw_test, with_benchmark_span  # noqa: E402
from marketdata.services.b3_total_return import CASH_FIELDS, _date, _number, cash_events, fill_calendar, stock_events, total_return  # noqa: E402
from marketdata.utils.files import compute_file_sha256  # noqa: E402

O = Path(__file__).resolve().parent
R = ROOT / "data/research"
A = ROOT / "data/audits"
E21 = A / "revisao_v11_2_20261005/evidencias/E21_smiles_sa"
BASE = ROOT / "data/exports/mestrado_didatico_v11_4_20261016/base_principal.parquet"
FORMATION = A / "formacao_v11_2_20261005/resultado"
YAHOO = R / "precos_yahoo_v11_20261004/precos.parquet"
V9 = A / "revisao_v9_20261003"
V9_FORMATION = A / "formacao_v9_20261003/resultado_sem_correcoes"
V9_YAHOO = R / "precos_yahoo_20261003/precos.parquet"
BENCHMARK = "^BVSP"
SEVERITY = ["parcelas", "inconclusivo", "repeticao", "codigo_duplo"]
B3_CASH_COLUMNS = ["code", "trading_name", "typeStock", "dateApproval", "valueCash", "ratio", "corporateAction", "lastDatePriorEx",
                   "dateClosingPricePriorExDate", "closingPricePriorExDate", "quotedPerShares", "corporateActionPrice", "lastDateTimePriorEx"]
BUILDS = [
    dict(nome="277", series=R / "serie_b3_20261002/series_b3.parquet", bound=R / "serie_b3_20261002/eventos_vinculados.parquet",
         events=R / "eventos_b3_20261002", candidates=A / "formacao_v6_20261002/candidatos/candidatos.csv"),
    dict(nome="recuperadas", series=R / "serie_b3_recuperadas_20261003/series_b3.parquet", bound=R / "serie_b3_recuperadas_20261003/eventos_vinculados.parquet",
         events=R / "eventos_b3_recuperadas_20261003", candidates=A / "formacao_v9_20261003/candidatos/candidatos_recuperadas_base.csv"),
    dict(nome="v11_32", series=R / "serie_b3_v11_20261004/series_b3.parquet", bound=R / "serie_b3_v11_20261004/eventos_vinculados.parquet",
         events=R / "eventos_b3_v11_20261004", candidates=A / "formacao_v11_20261004/candidatos/candidatos_novas_base.csv"),
    dict(nome="fictor", series=R / "serie_b3_fictor_v11_20261004/series_b3.parquet", bound=R / "serie_b3_fictor_v11_20261004/eventos_vinculados.parquet",
         events=R / "eventos_b3_fictor_v11_20261004", candidates=A / "formacao_v11_20261004/candidatos/fictor/candidatos_fictor_base.csv", auxiliary=True),
    dict(nome="sucessoes", series=R / "serie_b3_sucessoes_v11_20261004/series_b3.parquet", bound=None,
         events=R / "eventos_b3_recuperadas_20261003", codes={"GOLL": "BR_CVM_019569", "AZUL": "BR_CVM_024112"}),
    dict(nome="smiles", series=R / "serie_b3_smiles_v11_2_20261005/series_b3.parquet", bound=R / "serie_b3_smiles_v11_2_20261005/eventos_vinculados.parquet",
         events=None, cash=E21 / "proventos_documentados.parquet", candidates=E21 / "candidato_smle3.csv"),
]
# Build of each pending B3 symbol, as stated in the v12 plan (checked against the series files).
EXPECTED = {**{s: "v11_32" for s in ["AESB3", "BISA3", "CLSA3", "IFCM3", "KRSA3", "ONCO3", "PORT3", "SMLS3", "SOMA3", "SRNA3", "TEMP3", "WDCN3"]},
            "ATOM3": "fictor", "AZUL3": "sucessoes", "GOLL54": "sucessoes", "SMLE3": "smiles",
            **{s: "277" for s in ["BRKM3", "DASA3", "ELPL3", "PCAR3", "STBP3"]}, "HOOT4": "recuperadas", "LUPA3": "recuperadas"}
EMPTY_STOCK = stock_events([{"company_id": "x", "isinCode": "x", "label": "BONIFICACAO", "factor": "0,0", "lastDatePrior": "01/01/2000",
                             "approvedOn": "01/01/2000", "assetIssued": ""}]).clear()


# ---- comum.py generalizado para a lista de construções ----------------------------------------------------------------------
def calendar(path):
    return pl.read_parquet(path).select("date").sort("date")


def benchmark(path):
    b = pl.scan_parquet(path).select("provider_symbol", "date", "adjusted_close").filter(pl.col("provider_symbol") == BENCHMARK).collect()
    return b.select("date", pl.col("adjusted_close").alias("ibov")).drop_nulls().sort("date")


SERIES_COLUMNS = ["provider_symbol", "date", "company_id", "share_type", "source_ticker", "isin", "close", "close_raw", "adjusted_close", "volume",
                  "adjustment_segment", "price_source", "cash_per_share", "share_ratio", "events", "ex_marks", "dist_number",
                  "distribution_changed", "ratio_event", "cash_event", "break_reason", "log_gross"]


def series(builds, symbols):
    """B3 series of the builds (bars of ``symbols`` only) with the previous bar, as comum.series without the COTAHIST join.
    Also returns the build of each symbol."""
    parts, owner = [], {}
    for b in builds:
        has_alert = "bdi_alert" in pl.read_parquet_schema(b["series"])
        s = pl.scan_parquet(b["series"]).select(SERIES_COLUMNS + (["bdi_alert"] if has_alert else [])).filter(
            pl.col("provider_symbol").is_in(symbols)).collect()
        if not has_alert:
            s = s.with_columns(pl.lit(False).alias("bdi_alert"))
        owner.update({x: b["nome"] for x in s["provider_symbol"].unique().to_list()})
        parts.append(s)
    s = pl.concat(parts)
    if s.select("provider_symbol", "date").is_duplicated().any():
        raise ValueError("símbolo B3 repetido em duas séries")
    s = s.sort("provider_symbol", "date")
    previous = {c: pl.col(c).shift(1).over("provider_symbol") for c in ["date", "close", "close_raw", "dist_number", "source_ticker", "ex_marks"]}
    return s.with_columns(**{"prev_" + c: e for c, e in previous.items()}).with_columns(
        (pl.col("prev_source_ticker").is_not_null() & (pl.col("source_ticker") != pl.col("prev_source_ticker"))).alias("junction"),
        pl.col("ex_marks").shift(-1).over("provider_symbol").alias("next_ex_marks"),
        ((pl.col("source_ticker").shift(-1).over("provider_symbol") == pl.col("source_ticker"))
         & (pl.col("dist_number").shift(-1).over("provider_symbol") == pl.col("dist_number"))).fill_null(False).alias("next_same_distribution")), owner


def codes_of(b):
    """Company of each four-letter code of one build, as in its construir.py."""
    if "codes" in b:
        return pl.DataFrame({"company_id": list(b["codes"].values()), "code": list(b["codes"].keys())})
    candidates = pl.read_csv(b["candidates"], infer_schema_length=0)
    codes = pl.concat([candidates.select("company_id", pl.col("ticker").alias("t")),
                       candidates.filter(pl.col("predecessor_ticker").is_not_null())
                       .select("company_id", pl.col("predecessor_ticker").str.split(">").alias("t")).explode("t")]
                      ).select("company_id", pl.col("t").str.slice(0, 4).alias("code"))
    if b.get("auxiliary"):
        aux = pl.read_parquet(b["events"] / "emissores.parquet").filter(pl.col("role") == "auxiliar_mesmo_emissor").select("company_id", "code")
        codes = pl.concat([codes, aux])
    return codes.unique()


def raw_cash(b):
    """B3 cash and stock records of one build with the company of each code (stock None when the build has none)."""
    codes = codes_of(b)
    if "cash" in b:
        documented = pl.read_parquet(b["cash"])
        cash = documented.select(B3_CASH_COLUMNS).join(codes, on="code", how="inner")
        if cash.height != documented.height:
            raise ValueError("provento documentado de outro código")
        return cash, None
    cash = pl.read_parquet(b["events"] / "eventos_dinheiro.parquet").join(codes, on="code", how="inner")
    raw_stock = pl.read_parquet(b["events"] / "eventos_acoes.parquet")
    stock = raw_stock.join(codes, on="code", how="inner") if raw_stock.width else None
    return cash, stock


def event_tables(b):
    cash, stock = raw_cash(b)
    return cash_events(cash.to_dicts()), (stock_events(stock.to_dicts()) if stock is not None and stock.height else EMPTY_STOCK)


def cash_repeats(builds):
    """comum.cash_repeats over a list of builds (same rules)."""
    frames = []
    for b in builds:
        cash, _ = raw_cash(b)
        cash = cash.with_columns(pl.col("typeStock").alias("share_type"), pl.col("corporateAction").alias("action"),
                                 _date("lastDatePriorEx").alias("com_date"),
                                 (_number("valueCash") / pl.col("quotedPerShares").cast(pl.Float64)).alias("value_per_share"))
        values = cash.select(PAYMENT + ["value_per_share"]).unique().sort(PAYMENT + ["value_per_share"])
        previous = pl.col("value_per_share").shift(1).over(PAYMENT)
        new = previous.is_null() | ((pl.col("value_per_share") - previous).abs()
                                    > VALUE_TOLERANCE * pl.max_horizontal(pl.col("value_per_share").abs(), previous.abs()))
        values = values.with_columns(new.cast(pl.Int64).cum_sum().over(PAYMENT).alias("_payment")).with_columns(
            pl.col("value_per_share").min().over(PAYMENT + ["_payment"]).alias("value_ref")).drop("_payment")
        cash = cash.join(values, on=PAYMENT + ["value_per_share"], how="left", validate="m:1")
        group = PAYMENT + ["value_ref"]
        per_code = cash.group_by(group + ["code"]).agg(pl.len().alias("n"))
        payment = per_code.group_by(group).agg(pl.col("n").sum().alias("records"), pl.col("n").max().alias("k"),
                                               pl.col("code").n_unique().alias("codes"), pl.col("code").sort().str.join("/").alias("code_list"))
        counted = cash.unique(["company_id"] + CASH_FIELDS).group_by(group).agg(pl.len().alias("counted"))
        frames.append(values.join(payment, on=group, how="left").join(counted, on=group, how="left"))
    out = pl.concat(frames).unique()
    if out.select(PAYMENT + ["value_per_share"]).is_duplicated().any():
        raise ValueError("mesmo provento com contagens diferentes em duas extrações")
    if out.filter(pl.col("counted") > pl.col("k")).height:
        raise ValueError("série contou um provento mais vezes que o maior número de registros num código")
    return out.with_columns(pl.col("records", "k", "codes", "counted").cast(pl.Int64))


def bound_events(builds, symbols):
    """Bound events of the builds for ``symbols``; rebuilt with total_return for a build without eventos_vinculados.parquet and
    checked against its manifest and the per-bar cash, ratio and labels of its series."""
    parts, rebuilt = [], {}
    for b in builds:
        if b["bound"] is not None:
            parts.append(pl.read_parquet(b["bound"]).filter(pl.col("provider_symbol").is_in(symbols)))
            continue
        s = pl.read_parquet(b["series"], columns=["provider_symbol", "date", "close", "company_id", "share_type", "isin", "cash_per_share",
                                                  "share_ratio", "events"])
        out, bound = total_return(s.select("provider_symbol", "date", "close", "company_id", "share_type", "isin"), *event_tables(b))
        manifest = json.loads((b["series"].parent / "manifest.json").read_text("utf8"))["bound_events"]
        if bound.group_by("provider_symbol", "kind", "label").len().sort("provider_symbol", "kind", "label").to_dicts() != manifest:
            raise ValueError(f"{b['nome']}: eventos vinculados refeitos diferentes do manifest")
        j = s.join(out.select("provider_symbol", "date", pl.col("cash_per_share").alias("_c"), pl.col("share_ratio").alias("_r"),
                              pl.col("events").alias("_e")), on=["provider_symbol", "date"], how="left")
        diff = j.filter(((pl.col("cash_per_share") - pl.col("_c")).abs() > 0) | ((pl.col("share_ratio") - pl.col("_r")).abs() > 0)
                        | (pl.col("events").fill_null("") != pl.col("_e").fill_null(""))).height
        if diff or j.height != out.height:
            raise ValueError(f"{b['nome']}: eventos vinculados refeitos não reproduzem a série")
        rebuilt[b["nome"]] = {"eventos": bound.height, "por_simbolo_tipo_rotulo": manifest, "pregoes_conferidos": j.height, "pregoes_diferentes": diff}
        parts.append(bound.select(pl.read_parquet_schema(BUILDS[0]["bound"]).names()).filter(pl.col("provider_symbol").is_in(symbols)))
    return pl.concat(parts), rebuilt


# ---- classificar.py: repeated_events (cópia literal) e alternative_returns (tabela de eventos pela construção do símbolo) ----
def in_window(frame, w, closed):
    """Rows of ``frame`` (b3_symbol, date) inside each window: closed='right' -> (entry, exit], 'both' -> [entry, exit]."""
    j = w.select(KEY + ["b3_symbol", "entry", "exit"]).join(frame, on="b3_symbol", how="inner")
    return j.filter(pl.col("date").is_between(pl.col("entry"), pl.col("exit"), closed=closed))


def repeated_events(w, bars, cal, bound, repeats):
    """Cash payments with more than one source record applied in windows whose return uses the B3 series, with the
    raw-move test on the ex day: the payment once against k times, whatever the series counted (contagens_serie)."""
    uses_b3 = w.filter(pl.col("return_cross_check").is_in(["somente_b3", "corrigido_para_b3"]))
    keys = bars.select("provider_symbol", "company_id", "share_type").unique()
    linked = link_repeats(bound, keys, repeats).filter(pl.col("records") > 1)
    cash = linked.group_by("provider_symbol", "date", "label", "com_date", "value_ref").agg(
        pl.col("value_per_old_share").sum().alias("bound_sum"), pl.col("value_per_old_share").mean().alias("value"),
        *[pl.col(c).first() for c in ["records", "k", "code_list", "counted"]]).rename({"provider_symbol": "b3_symbol"})
    hits = in_window(cash, uses_b3, "right").sort(KEY + ["date", "label", "value_ref"])
    rows, reproduction = [], []
    for e in hits.iter_rows(named=True):
        base = {**{k: e[k] for k in KEY}, "ticker": e["b3_symbol"], "date": e["date"], "label": e["label"], "com_date": e["com_date"],
                "value": e["value"], "value_per_share": e["value_ref"], "registros": e["records"], "k": e["k"], "contagens_serie": e["counted"],
                "codes": e["code_list"]}
        if e["k"] == 1:
            rows.append({**base, "classe": "codigo_duplo", "e_uma": None, "e_k": None, "p95": None, "p99": None})
            continue
        sym = bars.filter(pl.col("provider_symbol") == e["b3_symbol"])
        bar = sym.filter(pl.col("date") == e["date"]).row(0, named=True)
        level = noise(sym, cal, e["date"], [e["date"]])
        other = bar["cash_per_share"] - e["bound_sum"]  # cash of the bar outside this payment

        def residual(count):
            denominator = bar["prev_close"] - other - count * e["value"]
            return (math.log(bar["close"] * bar["share_ratio"] / denominator) - bar["market_log"]
                    if denominator > 0 and bar["market_log"] is not None else None)
        e_once, e_k = residual(1), residual(e["k"])
        if bar["market_log"] is not None:
            reproduction.append(abs(residual(e["counted"]) - (bar["log_gross"] - bar["market_log"])))
        main, _ = raw_test(e_k, e_once, level)
        rows.append({**base, "classe": "parcelas" if main == "one" else "repeticao" if main == "other" else "inconclusivo",
                     "e_uma": e_once, "e_k": e_k, "p95": level["p95"], "p99": level["p99"]})
    if reproduction and max(reproduction) > 1e-9:
        raise ValueError("resíduo com a contagem da série diferente do retorno da série")
    events = pl.DataFrame(rows, schema_overrides={"e_uma": pl.Float64, "e_k": pl.Float64, "p95": pl.Float64, "p99": pl.Float64}, infer_schema_length=None)
    return events, max(reproduction) if reproduction else None


def alternative_returns(events, w, bars, cal, repeats, builds, owner):
    """classificar.alternative_returns with the event tables of the build that holds each symbol."""
    true = events.filter(pl.col("classe") != "codigo_duplo") if events.height else events
    schema = {**{k: pl.Date if k == "formation_date" else pl.String for k in KEY}, "ticker": pl.String, "usado": pl.Float64,
              "alternativo": pl.Float64, "uma_vez": pl.Float64, "contagens_serie_max": pl.Int64, "reproduzido": pl.Float64}
    if true.height == 0:
        return pl.DataFrame(schema=schema)
    tables = {b["nome"]: event_tables(b) for b in builds}
    mapping = repeats.select(PAYMENT + ["value_per_share", "value_ref"])
    out = []
    for win in true.select(KEY).unique().join(w.select(KEY + ["b3_symbol", "entry", "exit", "return_yahoo_adj", "b3_return"]), on=KEY).iter_rows(named=True):
        cash, stock = tables[owner[win["b3_symbol"]]]
        sym = bars.filter(pl.col("provider_symbol") == win["b3_symbol"]).select("provider_symbol", "date", "close", "company_id", "share_type", "isin")
        mine = true.filter((pl.col("company_id") == win["company_id"]) & (pl.col("formation_date") == win["formation_date"]))
        payment = mine.select(pl.col("label").alias("action"), "com_date", pl.col("value_per_share").alias("value_ref"), "k", "contagens_serie").unique()
        company, share_type = sym["company_id"][0], sym["share_type"][0]
        own = cash.filter((pl.col("company_id") == company) & (pl.col("share_type") == share_type))
        joined = own.join(mapping, on=PAYMENT + ["value_per_share"], how="left", validate="m:1").join(
            payment, on=["action", "com_date", "value_ref"], how="left", validate="m:1")
        hit = joined.filter(pl.col("k").is_not_null()).group_by("action", "com_date", "value_ref").agg(pl.len().alias("_n"), pl.col("contagens_serie").first())
        if hit.height != payment.height or hit.filter(pl.col("_n") != pl.col("contagens_serie")).height:
            raise ValueError("provento repetido sem as linhas da série na tabela de eventos")
        scaled = lambda times: joined.with_columns((pl.col("value_per_share") * (times / pl.col("contagens_serie")).fill_null(1.0))
                                                   .alias("value_per_share")).select(own.columns)
        ratios = []
        for table in [own, scaled(pl.col("k")), scaled(pl.lit(1))]:
            adj, _ = total_return(sym, table, stock)
            grid = fill_calendar(adj.select("provider_symbol", "date", "close", "adjusted_close", "adjustment_segment").with_columns(
                pl.lit("x").alias("price_source"), pl.lit(1).alias("volume")), cal, outside="drop")
            ends = grid.filter(pl.col("date").is_in([win["entry"], win["exit"]])).sort("date")
            ok = ends.height == 2 and ends["adjustment_segment"][0] == ends["adjustment_segment"][1]
            ratios.append(ends["adjusted_close"][1] / ends["adjusted_close"][0] - 1 if ok else None)
        used = win["b3_return"] if win["b3_return"] is not None else win["return_yahoo_adj"]
        out.append({**{k: win[k] for k in KEY}, "ticker": win["b3_symbol"], "usado": used, "alternativo": ratios[1], "uma_vez": ratios[2],
                    "contagens_serie_max": int(payment["contagens_serie"].max()), "reproduzido": (ratios[0] - used) if ratios[0] is not None else None})
    return pl.DataFrame(out, schema_overrides=schema, infer_schema_length=None)


def run(w, builds, cal, ibov):
    """The v9 test (classificar.main, repeated-payment part) on windows ``w`` with the given builds and inputs."""
    symbols = w["b3_symbol"].unique().to_list()
    raw, owner = series(builds, symbols)
    bars = with_benchmark_span(raw, ibov)
    bound, rebuilt = bound_events(builds, symbols)
    repeats = cash_repeats(builds)
    events, reproduction_max = repeated_events(w, bars, cal, bound, repeats)
    alternative = alternative_returns(events, w, bars, cal, repeats, builds, owner)
    if alternative.height and alternative["reproduzido"].drop_nulls().abs().max() > 1e-9:
        raise ValueError("total_return não reproduz o retorno B3 da janela")
    rank = {c: i for i, c in enumerate(SEVERITY)}
    repeated = (events.with_columns(pl.col("classe").replace_strict(rank, return_dtype=pl.Int64).alias("_r")).group_by(KEY)
                .agg(pl.col("_r").min()).with_columns(pl.col("_r").replace_strict({i: c for c, i in rank.items()}, return_dtype=pl.String)
                                                      .alias("provento_repetido_na_janela")).drop("_r")
                .join(alternative.select(KEY + [(pl.col("alternativo") * 100).alias("ret_alt_prov_rep_pct"), (pl.col("uma_vez") * 100).alias("ret_uma_vez_pct")]),
                      on=KEY, how="left")) if events.height else pl.DataFrame(
        schema={"company_id": pl.String, "formation_date": pl.Date, "provento_repetido_na_janela": pl.String, "ret_alt_prov_rep_pct": pl.Float64,
                "ret_uma_vez_pct": pl.Float64})
    out = w.join(repeated, on=KEY, how="left")
    return out, events, alternative, {"residuo_reproducao_max_abs": reproduction_max,
                                      "retorno_alternativo_reproducao_max_abs": float(alternative["reproduzido"].abs().max()) if alternative.height else None,
                                      "eventos_vinculados_refeitos": rebuilt}, bars, owner


def v9_check(builds, cal, ibov):
    """Re-run on every B3-series window of the v9 alerts and compare with the v9 classes, alternative returns and events."""
    alerts = pl.read_parquet(V9 / "proventos/alertas_janela.parquet").filter(pl.col("return_cross_check").is_in(["somente_b3", "corrigido_para_b3"]))
    r = pl.read_parquet(V9_FORMATION / "retornos_formacao.parquet", columns=KEY + ["provider_symbol", "entry", "exit", "return_yahoo_adj"])
    p = pl.read_parquet(V9_FORMATION / "painel_formacao.parquet", columns=KEY + ["ticker"])
    b3 = pl.read_parquet(V9 / "retornos/janelas_comparadas.parquet", columns=KEY + ["b3_return"])
    w = (alerts.select(KEY + ["return_cross_check", pl.col("provento_repetido_na_janela").alias("v9_classe"), pl.col("ret_alt_prov_rep_pct").alias("v9_ret")])
         .join(r, on=KEY, how="left", validate="1:1").join(p, on=KEY, how="left", validate="1:1").join(b3, on=KEY, how="left", validate="1:1")
         .with_columns(pl.when(pl.col("provider_symbol").str.ends_with(".B3")).then(pl.col("provider_symbol")).otherwise(pl.col("ticker") + ".B3").alias("b3_symbol"),
                       pl.when(pl.col("return_cross_check") == "corrigido_para_b3").then(pl.col("b3_return")).otherwise(None).alias("b3_return")))
    out, events, alternative, checks, _, _ = run(w, builds, cal, ibov)
    cls_diff = out.filter(pl.col("provento_repetido_na_janela").ne_missing(pl.col("v9_classe"))).height
    ret = out.filter(pl.col("v9_ret").is_not_null() | pl.col("ret_alt_prov_rep_pct").is_not_null())
    ret_diff = ret.filter(pl.col("ret_alt_prov_rep_pct").is_null() | pl.col("v9_ret").is_null()
                          | ((pl.col("ret_alt_prov_rep_pct") - pl.col("v9_ret")).abs() > 1e-9)).height
    v9_events = pl.read_csv(V9 / "proventos/proventos_repetidos_janelas.csv", try_parse_dates=True)
    mine = events.select(v9_events.columns)
    j = v9_events.join(mine, on=KEY + ["date", "label", "value_per_share"], how="full", suffix="_novo", coalesce=True)
    ev_diff = j.filter(pl.col("classe").ne_missing(pl.col("classe_novo")) | pl.col("k").ne_missing(pl.col("k_novo"))
                       | pl.col("registros").ne_missing(pl.col("registros_novo")) | pl.col("contagens_serie").ne_missing(pl.col("contagens_serie_novo"))).height
    num = max([float(x) for c in ["e_uma", "e_k", "p95", "p99"] for x in j.select((pl.col(c) - pl.col(c + "_novo")).abs()).drop_nulls().to_series().to_list()] or [0.0])
    by = lambda col: dict(out.filter(pl.col(col).is_not_null()).group_by(col).len().sort(col).iter_rows())
    return {"janelas": w.height, "classes_v9": by("v9_classe"), "classes_refeitas": by("provento_repetido_na_janela"),
            "janelas_com_classe_diferente": cls_diff, "janelas_com_ret_alt": ret.height, "janelas_com_ret_alt_diferente_1e-9": ret_diff,
            "ret_alt_max_dif_abs_pp": float(ret.select((pl.col("ret_alt_prov_rep_pct") - pl.col("v9_ret")).abs().max()).item() or 0.0) if ret.height else None,
            "eventos_v9": v9_events.height, "eventos_refeitos": events.height, "eventos_diferentes": ev_diff, "eventos_e_p_max_dif_abs": num,
            **checks, "ok": cls_diff == 0 and ret_diff == 0 and ev_diff == 0 and v9_events.height == events.height and num < 1e-12}


def pending_windows():
    base = (pl.scan_parquet(BASE).filter(pl.col("provento_repetido_estado") == "nao_testado")
            .select(KEY + ["ticker", "provider_symbol", "entry_date", "exit_date", "return_future_pct", "return_cross_check"]).collect()
            .with_columns(pl.col("formation_date", "entry_date", "exit_date").cast(pl.Date)))
    r = pl.read_parquet(FORMATION / "retornos_formacao.parquet", columns=KEY + ["provider_symbol", "entry", "exit", "return_yahoo_adj", "horizon_months"]
                        ).filter(pl.col("horizon_months") == 3).drop("horizon_months")
    w = base.join(r, on=KEY, how="left", validate="1:1", suffix="_formacao")
    bad = w.filter((pl.col("provider_symbol") != pl.col("provider_symbol_formacao")) | (pl.col("entry") != pl.col("entry_date"))
                   | (pl.col("exit") != pl.col("exit_date")) | ((pl.col("return_future_pct") - 100 * pl.col("return_yahoo_adj")).abs() > 1e-9)
                   | pl.col("return_yahoo_adj").is_null())
    if bad.height or w.height != 149:
        raise ValueError(f"janelas da base diferentes da formação v11.2: {bad.height} (de {w.height})")
    return w.drop("provider_symbol_formacao", "entry_date", "exit_date").with_columns(
        pl.when(pl.col("provider_symbol").str.ends_with(".B3")).then(pl.col("provider_symbol")).otherwise(pl.col("ticker") + ".B3").alias("b3_symbol"),
        pl.when(pl.col("return_cross_check") == "corrigido_para_b3").then(pl.col("return_yahoo_adj")).otherwise(None).alias("b3_return"))


def series_window_returns(w, bars, cal):
    """Window return of the B3 series itself at the formation endpoints (one segment), to check the return used."""
    grid = fill_calendar(bars.select("provider_symbol", "date", "close", "adjusted_close", "adjustment_segment", "price_source", "volume"), cal, outside="drop")
    g = grid.select(pl.col("provider_symbol").alias("b3_symbol"), "date", "adjusted_close", "adjustment_segment")
    out = w.select(KEY + ["b3_symbol", "entry", "exit"])
    for end in ["entry", "exit"]:
        out = out.join(g.rename({"date": end, "adjusted_close": "adj_" + end, "adjustment_segment": "seg_" + end}), on=["b3_symbol", end], how="left")
    return out.with_columns(pl.when(pl.col("seg_entry") == pl.col("seg_exit")).then(pl.col("adj_exit") / pl.col("adj_entry") - 1).alias("ret_serie_b3"))


def main():
    pl.Config.set_tbl_rows(50)
    # (A) v9 inputs, the two v9 builds; (B) this run's inputs, all six builds.
    check_a = v9_check(BUILDS[:2], calendar(V9_FORMATION / "calendario.parquet"), benchmark(V9_YAHOO))
    cal, ibov = calendar(FORMATION / "calendario.parquet"), benchmark(YAHOO)
    check_b = v9_check(BUILDS, cal, ibov)
    print(json.dumps({"A": check_a, "B": check_b}, ensure_ascii=False, default=str, indent=1))
    if not (check_a["ok"] and check_b["ok"]):
        raise ValueError("as funções generalizadas não reproduzem a v9")
    w = pending_windows()
    out, events, alternative, checks, bars, owner = run(w, BUILDS, cal, ibov)
    wrong_build = {s: owner.get(s) for s in w["b3_symbol"].unique().to_list() if owner.get(s) != EXPECTED[s.removesuffix(".B3")]}
    if wrong_build:
        raise ValueError(f"símbolo fora da construção esperada: {wrong_build}")
    own = series_window_returns(w, bars, cal)
    out = out.join(own.select(KEY + ["ret_serie_b3"]), on=KEY, how="left", validate="1:1").with_columns(
        pl.col("b3_symbol").replace_strict(owner, default=None).alias("construcao_serie"),
        (pl.col("return_yahoo_adj") * 100).alias("retorno_usado_pct"),
        pl.col("provento_repetido_na_janela").fill_null("sem_repeticao").alias("provento_repetido_estado_novo"))
    used_diff = out.select((pl.col("ret_serie_b3") - pl.col("return_yahoo_adj")).abs().max()).item()
    if out["ret_serie_b3"].null_count() or used_diff > 1e-9:
        raise ValueError(f"retorno usado diferente do retorno da série B3 na janela (máx {used_diff})")
    out = out.with_columns((pl.col("ret_alt_prov_rep_pct") - pl.col("retorno_usado_pct")).alias("dif_alt_menos_usado_pp"))
    table = out.select(KEY + ["ticker", "provider_symbol", "b3_symbol", "construcao_serie", "entry", "exit", "return_cross_check", "retorno_usado_pct",
                              "provento_repetido_na_janela", "ret_alt_prov_rep_pct", "ret_uma_vez_pct", "dif_alt_menos_usado_pp",
                              "provento_repetido_estado_novo"]).sort(KEY)
    if table.height != 149 or table.select(KEY).is_duplicated().any() or table.schema["formation_date"] != pl.Date:
        raise ValueError("resultado fora de uma linha por janela")
    table.write_parquet(O / "resultado_teste.parquet")
    events.write_csv(O / "proventos_repetidos_janelas.csv")
    material = table.filter(pl.col("dif_alt_menos_usado_pp").abs() > 1)
    by = lambda frame, col: dict(frame.group_by(col).len().sort(col).iter_rows())
    inputs = [BASE, FORMATION / "retornos_formacao.parquet", FORMATION / "calendario.parquet", YAHOO, V9_YAHOO, V9_FORMATION / "calendario.parquet",
              V9_FORMATION / "retornos_formacao.parquet", V9_FORMATION / "painel_formacao.parquet", V9 / "proventos/alertas_janela.parquet",
              V9 / "proventos/proventos_repetidos_janelas.csv", V9 / "retornos/janelas_comparadas.parquet"]
    for b in BUILDS:
        inputs += [b["series"]] + ([b["bound"]] if b["bound"] else [b["series"].parent / "manifest.json"]) + ([b["candidates"]] if "candidates" in b else [])
        inputs += [b["cash"]] if "cash" in b else [b["events"] / "eventos_dinheiro.parquet", b["events"] / "eventos_acoes.parquet"]
        inputs += [b["events"] / "emissores.parquet"] if b.get("auxiliary") else []
    rel = lambda p: str(Path(p).resolve().relative_to(ROOT)).replace("\\", "/")
    result = {
        "executado_em": str(date.today()),
        "janelas": table.height, "por_return_cross_check": by(table, "return_cross_check"), "por_construcao": by(table, "construcao_serie"),
        "provento_repetido_estado_novo": by(table, "provento_repetido_estado_novo"),
        "provento_repetido_estado_novo_por_simbolo": table.group_by("b3_symbol", "provento_repetido_estado_novo").len().sort("b3_symbol").to_dicts(),
        "com_ret_alt_prov_rep_pct": int(table["ret_alt_prov_rep_pct"].is_not_null().sum()),
        "eventos_por_classe": by(events, "classe") if events.height else {},
        "janelas_com_alternativo_diferente_mais_de_1pp": material.select(KEY + ["b3_symbol", "provento_repetido_na_janela", "retorno_usado_pct",
                                                                                 "ret_alt_prov_rep_pct", "dif_alt_menos_usado_pp"]).to_dicts(),
        "janelas_com_alternativo": table.filter(pl.col("ret_alt_prov_rep_pct").is_not_null()).select(
            KEY + ["b3_symbol", "provento_repetido_na_janela", "retorno_usado_pct", "ret_alt_prov_rep_pct", "ret_uma_vez_pct", "dif_alt_menos_usado_pp"]).to_dicts(),
        "conferencias": {**checks, "retorno_usado_igual_ao_da_serie_b3_max_abs": used_diff,
                         "simbolos_na_construcao_esperada": True, "regras": {"VALUE_TOLERANCE": VALUE_TOLERANCE, "NOISE_SESSIONS": NOISE_SESSIONS,
                                                                             "NOISE_MIN_BARS": NOISE_MIN_BARS, "SEVERITY": SEVERITY}},
        "reproducao_v9": {"A_insumos_v9_duas_construcoes": check_a, "B_insumos_desta_rodada_seis_construcoes": check_b},
        "inputs_sha256": {rel(p): compute_file_sha256(p) for p in dict.fromkeys(inputs)},
        "code_sha256": {rel(p): compute_file_sha256(p) for p in [Path(__file__), V9 / "comum.py", V9 / "proventos/classificar.py",
                                                                 ROOT / "marketdata/services/b3_total_return.py"]},
        "outputs_sha256": {f: compute_file_sha256(O / f) for f in ["resultado_teste.parquet", "proventos_repetidos_janelas.csv"]}}
    (O / "resultado.json").write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps({k: result[k] for k in ["provento_repetido_estado_novo", "eventos_por_classe", "janelas_com_alternativo",
                                             "janelas_com_alternativo_diferente_mais_de_1pp"]}, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
