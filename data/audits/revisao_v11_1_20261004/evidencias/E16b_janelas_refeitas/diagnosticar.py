"""E16b, passo 1: decomposição diária Yahoo x B3 das três janelas refeitas da formação v11 com divergência acima de 1 pp.

Executar da raiz (P314): python data/audits/revisao_v11_1_20261004/evidencias/E16b_janelas_refeitas/diagnosticar.py

Janelas (ALVOS): Braskem BRKM3 2013-12-31 e 2014-03-31 (o E14 trocou o papel da BRKM5 para a BRKM3 e o alerta "concordante" foi
herdado da BRKM5) e Celesc CLSC4 2013-09-30 (entra na base com a sucessão CLSC6 -> CLSC4 do E19). Entrada, saída e retorno do
Yahoo vêm da formação v11 sem correções (data/audits/formacao_v11_20261004/resultado_sem_correcoes); o rótulo da v11, de
data/audits/revisao_v11_20261004/alertas/alertas_janela_v11.parquet.

Método: cópia de data/audits/revisao_v11_20261004/evidencias/E16_janelas_novas_divergentes/diagnosticar.py (que é a regra de
data/audits/revisao_v9_20261003/retornos/diagnosticar.py e comum.py com os insumos da v11), com as mesmas funções e limiares:
  - retorno B3 nas pontas da janela (fill_calendar com outside="drop"; mesmo segmento nas duas pontas);
  - decomposição exata da diferença diária em log em componente de ações/barra (ln r_B3 - s_Yahoo) e de provento
    (-ln(1 - D/P) - ln(ajust./fech. Yahoo));
  - (a) menor conjunto de até 4 termos, entre os 10 maiores, com resíduo <= max(1 pp; 20% da diferença);
  - (b) apoio independente por termo; (c) movimento bruto da COTAHIST contra o ruído do papel (p95/p99 em 250 pregões);
  - decisão mecânica corrigir_para_b3 / yahoo_confirmado / divergente_inconclusivo e a leitura estrita;
  - conferência das pontas (endpoint_check) do E16.
Únicas mudanças: a lista de janelas (ALVOS, em vez do CSV do E16) e o símbolo B3, tirado do provider_symbol da janela
(".SA" -> ".B3") e conferido com o ticker do painel, para não comparar o Yahoo da BRKM3 com a série B3 da BRKM5.

Saídas (tmp/ desta pasta): janelas.parquet, termos.parquet, dias.parquet, diagnostico.csv e termos.csv.
"""
import math
import sys
from itertools import combinations
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT))
from marketdata.services.b3_total_return import CASH_FIELDS, _date, _number, fill_calendar  # noqa: E402

PASTA = Path(__file__).resolve().parent
TMP = PASTA / "tmp"
ALVOS = [("BR_CVM_004820", "2013-12-31"), ("BR_CVM_004820", "2014-03-31"), ("BR_CVM_002461", "2013-09-30")]
ALERTAS_V11 = ROOT / "data/audits/revisao_v11_20261004/alertas/alertas_janela_v11.parquet"
FORMATION = ROOT / "data/audits/formacao_v11_20261004/resultado_sem_correcoes"
SERIES = [ROOT / "data/research/serie_b3_20261002/series_b3.parquet", ROOT / "data/research/serie_b3_recuperadas_20261003/series_b3.parquet",
          ROOT / "data/research/serie_b3_v11_20261004/series_b3.parquet"]
BOUND = [p.parent / "eventos_vinculados.parquet" for p in SERIES]
EVENTS = [ROOT / "data/research/eventos_b3_20261002", ROOT / "data/research/eventos_b3_recuperadas_20261003", ROOT / "data/research/eventos_b3_v11_20261004"]
CANDIDATES = [ROOT / "data/audits/formacao_v6_20261002/candidatos/candidatos.csv",
              ROOT / "data/audits/formacao_v9_20261003/candidatos/candidatos_recuperadas_base.csv",
              ROOT / "data/audits/formacao_v11_20261004/candidatos/candidatos_novas_base.csv"]
VISTA = ROOT / "data/research/cotahist_vista_v11_20261004/anos"
YAHOO = ROOT / "data/research/precos_yahoo_v11_20261004/precos.parquet"
BENCHMARK = "^BVSP"
KEY = ["company_id", "formation_date"]
NOISE_SESSIONS, NOISE_MIN_BARS = 250, 20
VALUE_TOLERANCE = 1e-8
THRESHOLD, CONCORDANT = 0.05, 0.01
MAX_TERMS, CANDIDATES_TERMS, RESIDUAL_ABS, RESIDUAL_SHARE = 4, 10, 0.01, 0.2
GAP_FLOOR, MATCH_TOLERANCE, OMITTED_SHARE = 0.005, 0.05, 0.2
STOCK_MARKS, CASH_MARKS = "BGX", "DJRX"
SERIES_COLUMNS = ["provider_symbol", "date", "company_id", "share_type", "source_ticker", "isin", "close", "close_raw", "adjusted_close", "volume",
                  "adjustment_segment", "price_source", "cash_per_share", "share_ratio", "events", "ex_marks", "dist_number",
                  "distribution_changed", "ratio_event", "cash_event", "break_reason", "log_gross"]


def fmt(x, digits=4):
    if x is None:
        return "—"
    return f"{x:,.{digits}f}".replace(",", "_").replace(".", ",").replace("_", ".")


def calendar():
    return pl.read_parquet(FORMATION / "calendario.parquet").select("date").sort("date")


def windows():
    alvos = pl.DataFrame(ALVOS, schema=KEY, orient="row").with_columns(pl.col("formation_date").str.to_date())
    r = pl.read_parquet(FORMATION / "retornos_formacao.parquet", columns=KEY + [
        "provider_symbol", "entry", "exit", "entry_adjusted", "exit_adjusted", "entry_close", "exit_close", "return_yahoo_adj", "return_status",
        "entry_price_source", "technical_available", "entry_traded", "exit_traded", "horizon_months"]).filter(pl.col("horizon_months") == 3).drop("horizon_months")
    p = pl.read_parquet(FORMATION / "painel_formacao.parquet", columns=KEY + ["ticker", "name"])
    a = pl.read_parquet(ALERTAS_V11, columns=KEY + ["return_cross_check"]).rename({"return_cross_check": "alerta_v11"})
    w = (alvos.join(r, on=KEY, how="left", validate="1:1").join(p, on=KEY, how="left", validate="1:1")
         .join(a, on=KEY, how="left", validate="1:1").with_columns(pl.lit(False).alias("companhia_nova_v11")))
    if w.height != len(ALVOS) or w["provider_symbol"].null_count() or w["return_yahoo_adj"].null_count():
        raise ValueError("janela do E16b sem retorno do Yahoo na formação v11")
    w = w.with_columns(pl.col("provider_symbol").str.replace(r"\.SA$", ".B3").alias("b3_symbol"))
    if (w["b3_symbol"] != w["ticker"] + ".B3").any():
        raise ValueError("símbolo B3 da janela diferente do ticker do painel")
    return w


def quotes(tickers, years):
    """COTAHIST à vista v11, mercado à vista (010): fator de cotação, especificação e BDI por ticker e pregão."""
    q = pl.concat([pl.read_parquet(VISTA / f"COTAHIST_VISTA_{y}.parquet", columns=["ticker", "date", "market_type_code", "bdi_code", "quote_factor",
                                                                                     "share_spec", "close_raw", "quantity"])
                   for y in years if (VISTA / f"COTAHIST_VISTA_{y}.parquet").exists()])
    q = q.filter(pl.col("ticker").is_in(tickers) & (pl.col("market_type_code") == "010")).with_columns(pl.col("date").str.to_date())
    return q.drop("market_type_code")


def series(symbols, years):
    parts = []
    for path in SERIES:
        s = pl.read_parquet(path, columns=SERIES_COLUMNS).filter(pl.col("provider_symbol").is_in(symbols))
        parts.append(s.with_columns(pl.lit(SERIES.index(path)).alias("build")))
    s = pl.concat(parts)
    if s.select("provider_symbol", "date").is_duplicated().any():
        raise ValueError("símbolo B3 repetido em duas séries")
    q = quotes(s["source_ticker"].unique().to_list(), years)
    # Mais de uma linha à vista no pregão (BDI diferentes): fica a que tem o fechamento da série.
    s = s.join(q.rename({"ticker": "source_ticker", "close_raw": "_q_close"}), on=["source_ticker", "date"], how="left")
    s = s.filter(pl.col("_q_close").is_null() | (pl.col("_q_close") == pl.col("close_raw")) | (pl.len().over("provider_symbol", "date") == 1))
    if s.select("provider_symbol", "date").is_duplicated().any():
        raise ValueError("pregão com duas linhas na COTAHIST à vista")
    s = s.drop("_q_close", "quantity").sort("provider_symbol", "date")
    previous = {c: pl.col(c).shift(1).over("provider_symbol") for c in ["date", "close", "close_raw", "quote_factor", "dist_number", "source_ticker", "ex_marks"]}
    return s.with_columns(**{"prev_" + c: e for c, e in previous.items()}).with_columns(
        (pl.col("prev_source_ticker").is_not_null() & (pl.col("source_ticker") != pl.col("prev_source_ticker"))).alias("junction"),
        pl.col("ex_marks").shift(-1).over("provider_symbol").alias("next_ex_marks"),
        ((pl.col("source_ticker").shift(-1).over("provider_symbol") == pl.col("source_ticker"))
         & (pl.col("dist_number").shift(-1).over("provider_symbol") == pl.col("dist_number"))).fill_null(False).alias("next_same_distribution"))


def benchmark():
    b = pl.read_parquet(YAHOO, columns=["provider_symbol", "date", "adjusted_close"]).filter(pl.col("provider_symbol") == BENCHMARK)
    return b.select("date", pl.col("adjusted_close").alias("ibov")).drop_nulls().sort("date")


def with_benchmark_span(bars, ibov):
    look = ibov.sort("date")
    out = bars.with_row_index("_r").sort("date").join_asof(look.rename({"date": "_d1", "ibov": "_i1"}), left_on="date", right_on="_d1", strategy="backward")
    out = out.with_columns(pl.col("prev_date").fill_null(pl.col("date")).alias("_p")).sort("_p").join_asof(
        look.rename({"date": "_d0", "ibov": "_i0"}), left_on="_p", right_on="_d0", strategy="backward")
    return out.sort("_r").with_columns(pl.when(pl.col("prev_date").is_not_null()).then((pl.col("_i1") / pl.col("_i0")).log()).alias("market_log")).drop(
        "_r", "_p", "_d1", "_i1", "_d0", "_i0")


def noise(bars, cal, end, exclude=()):
    days = cal.filter(pl.col("date") <= end).tail(NOISE_SESSIONS)
    b = bars.filter(pl.col("date").is_between(days["date"][0], end) & (pl.col("volume") > 0) & ~pl.col("date").is_in(list(exclude))
                    & pl.col("events").is_null() & pl.col("break_reason").is_null() & ~pl.col("junction")
                    & ~(pl.col("distribution_changed") & (pl.col("ex_marks").fill_null("") != ""))) if days.height else bars.clear()
    a = b.select((pl.col("log_gross") - pl.col("market_log")).abs().alias("a")).drop_nulls().filter(pl.col("a").is_finite())["a"]
    ok = a.len() >= NOISE_MIN_BARS
    return {"p95": float(a.quantile(0.95, "linear")) if ok else None, "p99": float(a.quantile(0.99, "linear")) if ok else None, "n": a.len()}


def raw_test(e_one, e_other, level):
    if e_one is None or e_other is None or level is None or level["p95"] is None:
        return None, None
    p95, p99 = level["p95"], level["p99"]
    main = ("one" if abs(e_other) - abs(e_one) > p95 and abs(e_one) <= p99 else
            "other" if abs(e_one) - abs(e_other) > p95 and abs(e_other) <= p99 else None)
    strict = ("one" if abs(e_one) <= p95 < abs(e_other) else "other" if abs(e_other) <= p95 < abs(e_one) else None)
    return main, strict


PAYMENT = ["company_id", "share_type", "action", "com_date"]


def raw_cash(index, companies):
    candidates = pl.read_csv(CANDIDATES[index], infer_schema_length=0)
    codes = pl.concat([candidates.select("company_id", pl.col("ticker").alias("t")),
                       candidates.filter(pl.col("predecessor_ticker").is_not_null())
                       .select("company_id", pl.col("predecessor_ticker").str.split(">").alias("t")).explode("t")]
                      ).select("company_id", pl.col("t").str.slice(0, 4).alias("code")).unique().filter(pl.col("company_id").is_in(companies))
    return pl.read_parquet(EVENTS[index] / "eventos_dinheiro.parquet").join(codes, on="code", how="inner")


def cash_repeats(companies):
    """comum.cash_repeats da v9, nas três coletas (277, recuperadas e 32 novas), só das companhias das janelas."""
    frames = []
    for index in range(len(EVENTS)):
        cash = raw_cash(index, companies)
        if cash.height == 0:
            continue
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
        raise ValueError("mesmo provento com contagens diferentes nas coletas")
    return out.with_columns(pl.col("records", "k", "codes", "counted").cast(pl.Int64))


def link_repeats(bound, keys, repeats):
    linked = bound.filter(pl.col("kind") == "cash").join(keys, on="provider_symbol").join(
        repeats.rename({"action": "label"}), on=["company_id", "share_type", "label", "com_date", "value_per_share"], how="left")
    if linked["records"].null_count():
        raise ValueError("provento vinculado sem registro na fonte")
    n = linked.group_by("provider_symbol", "date", "label", "com_date", "value_ref").agg(pl.len().alias("_n"), pl.col("counted").first())
    if n.filter(pl.col("_n") != pl.col("counted")).height:
        raise ValueError("contagem da série diferente dos eventos distintos da fonte")
    return linked


# ---------------------------------------------------------------- v9 diagnosticar.py (mesmas funções)

def compare(w, grid):
    ends = grid.select("provider_symbol", "date", "adjusted_close", "volume", "adjustment_segment")
    for end in ["entry", "exit"]:
        w = w.join(ends.rename({"provider_symbol": "b3_symbol", "date": end, "adjusted_close": f"b3_{end}_adjusted", "volume": f"b3_{end}_volume",
                                "adjustment_segment": f"b3_{end}_segment"}), on=["b3_symbol", end], how="left")
    symbols = grid["provider_symbol"].unique().to_list()
    situation = (pl.when(~pl.col("b3_symbol").is_in(symbols)).then(pl.lit("sem_serie"))
                 .when(~((pl.col("b3_entry_adjusted") > 0) & (pl.col("b3_exit_adjusted") > 0)).fill_null(False)).then(pl.lit("sem_preco_na_ponta"))
                 .when(pl.col("b3_entry_segment") != pl.col("b3_exit_segment")).then(pl.lit("quebra"))
                 .otherwise(pl.lit("comparavel")))
    w = w.with_columns(situation.alias("situacao_b3")).with_columns(
        pl.when(pl.col("situacao_b3") == "comparavel").then(pl.col("b3_exit_adjusted") / pl.col("b3_entry_adjusted") - 1).alias("b3_return"))
    w = w.with_columns(((pl.col("b3_return") - pl.col("return_yahoo_adj")) * 100).alias("diff_pp")).with_columns(
        pl.when(pl.col("diff_pp").is_null()).then(None).when(pl.col("diff_pp").abs() <= CONCORDANT * 100).then(pl.lit("ate_1pp"))
        .when(pl.col("diff_pp").abs() <= THRESHOLD * 100).then(pl.lit("1_a_5pp")).otherwise(pl.lit("acima_5pp")).alias("faixa"))
    return w


def daily_terms(w, grid, yahoo, ibov):
    d = grid.filter((pl.col("provider_symbol") == w["b3_symbol"]) & pl.col("date").is_between(w["entry"], w["exit"]))
    y = yahoo.filter(pl.col("provider_symbol") == w["provider_symbol"]).select("date", pl.col("close").alias("y_close"),
                                                                                pl.col("adjusted_close").alias("y_adjusted"), pl.col("volume").alias("y_volume"))
    d = d.join(y, on="date", how="left").join(ibov, on="date", how="left").sort("date").with_columns(
        pl.col("y_close").forward_fill(), pl.col("y_adjusted").forward_fill(), pl.col("ibov").forward_fill())
    bar = pl.col("observed_bar").fill_null(False)
    d = d.with_columns(
        (pl.col("adjusted_close") / pl.col("adjusted_close").shift(1)).log().alias("l_b3"),
        (pl.col("y_adjusted") / pl.col("y_adjusted").shift(1)).log().alias("l_y"),
        (pl.col("y_close") / pl.col("y_close").shift(1)).log().alias("y_raw"),
        (pl.col("ibov") / pl.col("ibov").shift(1)).log().alias("m"),
        pl.when(bar).then(pl.col("share_ratio").log()).otherwise(0.0).alias("s_b3"),
        pl.when(bar).then(-(1 - pl.col("cash_per_share") / pl.col("prev_close")).log()).otherwise(0.0).alias("c_b3"))
    d = d.with_columns((pl.col("l_b3") - pl.col("s_b3") - pl.col("c_b3")).alias("x")).with_columns(
        (pl.col("y_raw") - pl.col("x")).alias("s_y"), (pl.col("l_y") - pl.col("y_raw")).alias("c_y")).with_columns(
        (pl.col("s_b3") - pl.col("s_y")).alias("g_split"), (pl.col("c_b3") - pl.col("c_y")).alias("g_cash"),
        (pl.col("l_b3") - pl.col("l_y")).alias("gap"), (pl.col("close") / pl.col("y_close")).alias("_k"))
    d = d.with_columns((pl.col("_k") / pl.col("_k").median()).log().alias("desvio_nivel_yahoo")).with_columns(
        pl.col("desvio_nivel_yahoo").shift(1).alias("desvio_nivel_yahoo_anterior")).drop("_k")
    return d.slice(1)


def attribute(days, total):
    terms = pl.concat([days.select("date", pl.lit("acoes").alias("componente"), pl.col("g_split").alias("valor")),
                       days.select("date", pl.lit("provento").alias("componente"), pl.col("g_cash").alias("valor"))])
    terms = terms.filter(pl.col("valor").abs() > 1e-12).sort(pl.col("valor").abs(), descending=True).head(CANDIDATES_TERMS)
    tolerance = max(RESIDUAL_ABS, RESIDUAL_SHARE * abs(total))
    values = terms["valor"].to_list()
    for k in range(1, MAX_TERMS + 1):
        best = min(((abs(total - sum(values[i] for i in c)), c) for c in combinations(range(len(values)), k)), default=None)
        if best is not None and best[0] <= tolerance:
            chosen = terms[list(best[1])].sort("date", "componente")
            return chosen, total - float(chosen["valor"].sum())
    return None, None


def payments(events, repeats):
    out = {}
    for e in events:
        if e["kind"] == "cash":
            r = repeats[(e["label"], e["com_date"], e["value_per_share"])]
            out.setdefault((e["label"], e["com_date"], r["value_ref"]), (r, []))[1].append(e["value_per_old_share"])
    return out


def describe_events(rows, repeats):
    out = []
    for (label, com_date, _), (r, values) in payments(rows, repeats).items():
        extra = ""
        if r["records"] > 1:
            kind = "repetido no mesmo código" if r["k"] > 1 else "código duplo"
            extra = (f" [{r['records']} registros na fonte, códigos {r['code_list']}: {kind}; k={r['k']}; somado {r['counted']} "
                     f"vez(es) pela série]")
        out.append(f"{label} {fmt(sum(values) / len(values))}/ação (data com {com_date}){extra}")
    for e in rows:
        if e["kind"] != "cash":
            out.append(f"{e['label']} razão {fmt(e['share_ratio'])} (data com {e['com_date']})" if e["share_ratio"] is not None
                       else f"{e['label']} sem razão (data com {e['com_date']})")
    return "; ".join(out) if out else "nenhum"


def classify_term(term, day, events, repeats, level, gap_p95):
    comp, value = term["componente"], term["valor"]
    marks = day["ex_marks"] or ""
    dist = bool(day["distribution_changed"]) and day["observed_bar"]
    next_marks = (day["next_ex_marks"] or "") if day["next_same_distribution"] else ""
    cash = [e for e in events if e["kind"] == "cash"]
    ratio = [e for e in events if e["kind"] == "stock" and e["share_ratio"] is not None]
    support_b3 = support_y = bar = False
    notes = []
    f_b3 = 1 - math.exp(-day["c_b3"])
    f_y = 1 - math.exp(-day["c_y"]) if day["c_y"] is not None else None
    if comp == "provento":
        if cash:
            support_b3 = True
            if abs(day["c_y"]) < OMITTED_SHARE * abs(day["c_b3"]):
                notes.append("o Yahoo omitiu o provento da B3")
            else:
                notes.append(f"o Yahoo contou o provento da B3 com outro valor (Yahoo/B3 = {fmt(f_y / f_b3, 2)})")
            groups = list(payments(events, repeats).values())
            extra_k = sum(r["k"] * sum(v) / len(v) - sum(v) for r, v in groups if r["k"] > r["counted"])
            extra_once = sum(sum(v) / len(v) - sum(v) for r, v in groups if r["counted"] > 1)
            alternatives = ([("k", extra_k, "com as k repetições do mesmo código")] if extra_k > 0 else []) + \
                ([("uma", extra_once, "contado uma vez (a série somou registros quase iguais mais de uma vez)")] if extra_once < 0 else [])
            for _, extra, how in alternatives:
                f_alt = (day["cash_per_share"] + extra) / day["prev_close"]
                if f_y is not None and abs(f_y / f_alt - 1) <= MATCH_TOLERANCE:
                    support_y = True
                    notes.append(f"provento repetido na fonte da B3; {how} somaria {fmt(f_alt * 100, 2)}% do fechamento, o que o Yahoo "
                                 f"aplica ({fmt(f_y * 100, 2)}%)")
                else:
                    notes.append(f"provento repetido na fonte da B3, mas {how} ({fmt(f_alt * 100, 2)}%) não bate com o Yahoo")
        elif dist and any(c in marks for c in CASH_MARKS) and abs(day["c_y"]) > 0:
            support_y = True
            notes.append(f"marca ex '{marks}' com mudança de distribuição sem provento registrado na B3; o Yahoo aplica provento")
        else:
            support_b3 = True
            notes.append("o Yahoo aplica fator de provento sem evento na B3 nem marca ex com mudança de distribuição na COTAHIST")
    else:
        if ratio:
            support_b3 = True
            notes.append(f"evento em ações da B3 (razão {fmt(math.exp(day['s_b3']))}) que o Yahoo aplica com fator {fmt(math.exp(day['s_y']))}")
        elif day["junction"]:
            notes.append("junção de linhagem no pregão (troca de ticker na série B3)")
        elif dist and any(c in marks + next_marks for c in STOCK_MARKS):
            support_y = True
            notes.append(f"marca ex '{marks or next_marks}' com mudança de distribuição sem fator registrado na B3; o Yahoo implica fator de ações "
                         f"{fmt(math.exp(day['s_y']))}")
        else:
            support_b3 = bar = True
            notes.append(f"fechamento do Yahoo diverge da COTAHIST sem evento em ações (movimento bruto Yahoo {fmt(day['y_raw'] * 100, 2)}% contra "
                         f"COTAHIST {fmt(day['x'] * 100, 2)}%): barra inconsistente")
    e_b3 = e_y = None
    if bar:
        limit = max(gap_p95 or 0.0, GAP_FLOOR)
        favors_b3 = strict_b3 = abs(value) > limit
        favors_y = strict_y = False
        before, now = day["desvio_nivel_yahoo_anterior"] or 0.0, day["desvio_nivel_yahoo"] or 0.0
        where = ("fechamento do Yahoo fora do nível da COTAHIST no pregão anterior" if abs(before) > limit >= abs(now) else
                 "fechamento do Yahoo fora do nível da COTAHIST no pregão" if abs(now) > limit >= abs(before) else
                 "fechamentos do Yahoo deslocados por um fator a partir do pregão")
        raw = (f"a série B3 reproduz o fechamento oficial; o movimento do Yahoo difere {fmt(abs(value) * 100, 2)}% (ruído entre fontes "
               f"{fmt(limit * 100, 2)}%); {where} (desvio de nível {fmt(before * 100, 2)}% → {fmt(now * 100, 2)}%)")
    elif not day["observed_bar"] or day["span_b3"] is None or day["span_m"] is None:
        favors_b3 = favors_y = strict_b3 = strict_y = False
        raw = "pregão sem negócio na série B3: retorno anormal do dia não calculável"
    elif level["p95"] is None:
        favors_b3 = favors_y = strict_b3 = strict_y = False
        raw = f"sem ruído de retorno calculável ({level['n']} pregões comparáveis, mínimo 20)"
    else:
        e_b3 = day["span_b3"] - day["span_m"]
        e_y = e_b3 - value
        main, strict = raw_test(e_b3, e_y, level)
        favors_b3, favors_y, strict_b3, strict_y = main == "one", main == "other", strict == "one", strict == "other"
        raw = (f"retorno anormal do dia: B3 {fmt(e_b3 * 100, 2)}%, com o tratamento do Yahoo {fmt(e_y * 100, 2)}% (ruído do papel: p95 "
               f"{fmt(level['p95'] * 100, 2)}%, p99 {fmt(level['p99'] * 100, 2)}%)")
    verdict = ("b3" if support_b3 and favors_b3 else "yahoo" if support_y and favors_y else "inconclusivo")
    strict_verdict = ("b3" if support_b3 and strict_b3 else "yahoo" if support_y and strict_y else "inconclusivo")
    support = "ambos" if support_b3 and support_y else "b3" if support_b3 else "yahoo" if support_y else "nenhum"
    test = "b3" if favors_b3 else "yahoo" if favors_y else "nenhum"
    return dict(apoio=support, teste_bruto=test, veredito=verdict, veredito_leitura_estrita=strict_verdict, apoio_texto="; ".join(notes),
                teste_texto=raw, anormal_b3=e_b3, anormal_yahoo=e_y, barra=bar)


def cotahist_text(day):
    if not day["observed_bar"]:
        return "sem negócio na COTAHIST no pregão"
    return (f"{day['source_ticker']} fech. bruto {fmt(day['prev_close_raw'], 2)} → {fmt(day['close_raw'], 2)} (fator de cotação "
            f"{day['prev_quote_factor']} → {day['quote_factor']}; por ação {fmt(day['prev_close'], 4)} → {fmt(day['close'], 4)}, ln {fmt(math.log(day['close'] / day['prev_close']), 4)}); "
            f"marcas ex '{day['ex_marks'] or ''}' ({day['share_spec']}); distribuição {day['prev_dist_number']} → {day['dist_number']}; BDI {day['bdi_code']}")


def diagnose(w, grid, bars, yahoo, ibov, cal, repeats, bound):
    days = daily_terms(w, grid, yahoo, ibov)
    total = math.log1p(w["b3_return"]) - math.log1p(w["return_yahoo_adj"])
    sum_daily = float(days["gap"].sum())
    terms, residual = attribute(days, total)
    sym_bars = bars.filter(pl.col("provider_symbol") == w["b3_symbol"])
    selected = sorted(set(terms["date"].to_list())) if terms is not None else []
    level = noise(sym_bars, cal, w["exit"], selected)
    rest = days.filter(~pl.col("date").is_in(selected))["gap"].abs()
    gap_median, gap_p95 = float(rest.median()), float(rest.quantile(0.95, "linear"))
    out = dict(gap_log_janela=total, soma_gaps_diarios_log=sum_daily, ruido_gap_mediana=gap_median, ruido_gap_p95=gap_p95,
               ruido_retorno_p95=level["p95"], ruido_retorno_p99=level["p99"], ruido_retorno_pregoes=level["n"])
    rows = []
    if terms is None:
        out.update(teste_a=False, gap_atribuido_log=None, residuo_nao_atribuido_log=None, dias_atribuidos="", decisao="divergente_inconclusivo",
                   decisao_leitura_estrita="divergente_inconclusivo",
                   evidencia=f"Diferença difusa: nenhum conjunto de até {MAX_TERMS} termos (dia × componente) explica a diferença de "
                             f"{fmt(total * 100, 2)}% em log (ruído entre fontes: mediana {fmt(gap_median * 100, 2)}%, p95 {fmt(gap_p95 * 100, 2)}%).",
                   teste_b="", teste_c="", eventos_b3_dias="", fatores_yahoo_dias="", cotahist_dias="")
        return out, rows, days
    spans = sym_bars.select("date", pl.col("log_gross").alias("span_b3"), pl.col("market_log").alias("span_m"))
    days = days.join(spans, on="date", how="left")
    for term in terms.iter_rows(named=True):
        day = days.filter(pl.col("date") == term["date"]).row(0, named=True)
        events = bound.filter((pl.col("provider_symbol") == w["b3_symbol"]) & (pl.col("date") == term["date"])).to_dicts()
        result = classify_term(term, day, events, repeats, level, gap_p95)
        f_y = 1 - math.exp(-day["c_y"])
        rows.append(dict(company_id=w["company_id"], formation_date=w["formation_date"], ticker=w["ticker"], dia=term["date"],
                         componente=term["componente"], valor_log=term["valor"], gap_dia_log=day["gap"], gap_acoes_log=day["g_split"],
                         gap_provento_log=day["g_cash"], b3_log=day["l_b3"], yahoo_log=day["l_y"], cotahist_bruto_log=day["x"],
                         ibovespa_log=day["m"], b3_provento_por_acao=day["cash_per_share"] if day["observed_bar"] else None,
                         b3_provento_pct_fech=(1 - math.exp(-day["c_b3"])) * 100, b3_razao_acoes=math.exp(day["s_b3"]),
                         yahoo_fator_provento=math.exp(-day["c_y"]), yahoo_provento_pct_fech=f_y * 100,
                         yahoo_provento_por_acao=f_y * day["prev_close"] if day["prev_close"] else None,
                         yahoo_fator_acoes=math.exp(day["s_y"]), yahoo_fechamento=day["y_close"], yahoo_volume=day["y_volume"],
                         cotahist_fechamento_bruto=day["close_raw"], cotahist_fechamento_bruto_anterior=day["prev_close_raw"],
                         fator_cotacao=day["quote_factor"], fator_cotacao_anterior=day["prev_quote_factor"], fechamento_por_acao=day["close"],
                         fechamento_por_acao_anterior=day["prev_close"], marcas_ex=day["ex_marks"], especificacao=day["share_spec"],
                         distribuicao=day["dist_number"], distribuicao_anterior=day["prev_dist_number"], bdi=day["bdi_code"],
                         desvio_nivel_yahoo=day["desvio_nivel_yahoo"], desvio_nivel_yahoo_anterior=day["desvio_nivel_yahoo_anterior"],
                         eventos_b3=describe_events(events, repeats), cotahist_texto=cotahist_text(day), **result))
    decide = lambda verdicts: ("corrigir_para_b3" if verdicts == {"b3"} else "yahoo_confirmado" if verdicts == {"yahoo"} else "divergente_inconclusivo")
    decision = decide({r["veredito"] for r in rows})
    supports, tests = [r["apoio"] for r in rows], [r["teste_bruto"] for r in rows]
    text = " | ".join(f"{r['dia']} ({r['componente']}, {fmt(r['valor_log'] * 100, 2)}% em log): {r['apoio_texto']}; {r['teste_texto']}; "
                      f"veredito {r['veredito']}" for r in rows)
    lead = {"corrigir_para_b3": "Corrigir para a B3", "yahoo_confirmado": "Yahoo confirmado", "divergente_inconclusivo": "Inconclusivo"}[decision]
    out.update(teste_a=True, gap_atribuido_log=total - residual, residuo_nao_atribuido_log=residual,
               dias_atribuidos="; ".join(str(d) for d in selected), decisao=decision,
               decisao_leitura_estrita=decide({r["veredito_leitura_estrita"] for r in rows}),
               teste_b="/".join(supports), teste_c="/".join(tests),
               eventos_b3_dias=" | ".join(f"{r['dia']}: {r['eventos_b3']}" for r in rows),
               fatores_yahoo_dias=" | ".join(f"{r['dia']}: provento {fmt(r['yahoo_fator_provento'])} ({fmt(r['yahoo_provento_pct_fech'], 2)}% do fech.; "
                                             f"B3 {fmt(r['b3_provento_pct_fech'], 2)}%), ações {fmt(r['yahoo_fator_acoes'])} (B3 {fmt(r['b3_razao_acoes'])}); "
                                             f"fech. Yahoo {fmt(r['yahoo_fechamento'], 4)}" for r in rows),
               cotahist_dias=" | ".join(f"{r['dia']}: {r['cotahist_texto']}" for r in rows),
               evidencia=f"{lead}. Diferença de {fmt(total * 100, 2)}% em log, {fmt((total - residual) * 100, 2)}% atribuídos. {text}")
    return out, rows, days


END_TOLERANCE_FLOOR, MIN_TRADED_DAYS = 0.005, 5


def endpoint_check(w, grid, bars, yahoo):
    """Conferência das pontas (complementar à regra da v9, que só olha (entrada, saída]): em cada ponta, o fechamento do Yahoo
    reescalado pela mediana de k = fechamento COTAHIST / fechamento Yahoo nos pregões da janela negociados nas duas fontes
    (sem as pontas; se houver menos de 5, nos pregões negociados na COTAHIST) contra o fechamento oficial da COTAHIST.
    desvio = ln(Yahoo reescalado / COTAHIST). Ponta incompatível: negócio na COTAHIST na ponta e |desvio| > max(p95 de
    |ln(k / k mediano)| nesses pregões; 0,5%). Sem evento na janela, a diferença da janela em log é exatamente
    desvio_entrada - desvio_saida. Assinatura de barra parada: o Yahoo reescalado igual (meio tique) ao último fechamento
    COTAHIST anterior à ponta, diferente do da ponta."""
    d = grid.filter((pl.col("provider_symbol") == w["b3_symbol"]) & pl.col("date").is_between(w["entry"], w["exit"]))
    y = yahoo.filter(pl.col("provider_symbol") == w["provider_symbol"]).select("date", pl.col("close").alias("y_close"), pl.col("volume").alias("y_volume"))
    d = d.join(y, on="date", how="left").sort("date").with_columns((pl.col("close") / pl.col("y_close")).alias("k"))
    inner = d.filter(~pl.col("date").is_in([w["entry"], w["exit"]]) & pl.col("observed_bar").fill_null(False) & pl.col("k").is_not_null())
    both = inner.filter(pl.col("y_volume") > 0)
    base, basis = (both, "pregões negociados nas duas fontes") if both.height >= MIN_TRADED_DAYS else (inner, "pregões negociados na COTAHIST (volume do Yahoo nulo)")
    k_med = float(base["k"].median())
    spread = base.select((pl.col("k") / k_med).log().abs().alias("a"))["a"]
    noise_ends = float(spread.quantile(0.95, "linear")) if spread.len() else None
    limit = max(noise_ends or 0.0, END_TOLERANCE_FLOOR)
    sym = bars.filter(pl.col("provider_symbol") == w["b3_symbol"]).select("date", "close", "close_raw", "quote_factor", "source_ticker").sort("date")
    out = dict(k_mediano=k_med, base_k=basis, pregoes_base_k=base.height, ruido_pontas_p95=noise_ends, limite_pontas=limit,
               yahoo_volume_nulo_na_janela=bool((d["y_volume"].fill_null(0) == 0).all()))
    for end in ["entry", "exit"]:
        r = d.filter(pl.col("date") == w[end]).row(0, named=True)
        prev = sym.filter(pl.col("date") < w[end]).tail(1)
        prev_close = float(prev["close"][0]) if prev.height else None
        qf = (r["quote_factor"] or 1) if r["observed_bar"] else 1
        y_equiv = r["y_close"] * k_med if r["y_close"] is not None else None
        dev = math.log(y_equiv / r["close"]) if y_equiv else None
        stale = (prev_close is not None and y_equiv is not None and abs(y_equiv - prev_close) <= 0.005 / qf
                 and abs(y_equiv - r["close"]) > 0.005 / qf)
        tag = "entrada" if end == "entry" else "saida"
        out.update({f"{tag}_cotahist_fechamento": r["close"], f"{tag}_cotahist_negociou": bool(r["observed_bar"]),
                    f"{tag}_cotahist_quantidade": int(r["volume"]), f"{tag}_cotahist_ticker": r["source_ticker"],
                    f"{tag}_yahoo_fechamento": r["y_close"], f"{tag}_yahoo_volume": r["y_volume"], f"{tag}_yahoo_reescalado": y_equiv,
                    f"{tag}_desvio_log": dev, f"{tag}_incompativel": bool(r["observed_bar"] and dev is not None and abs(dev) > limit),
                    f"{tag}_cotahist_anterior": prev_close, f"{tag}_cotahist_anterior_data": prev["date"][0] if prev.height else None,
                    f"{tag}_barra_parada": bool(stale)})
    out["gap_pontas_log"] = (out["entrada_desvio_log"] or 0.0) - (out["saida_desvio_log"] or 0.0)
    return out


def main():
    TMP.mkdir(exist_ok=True)
    cal = calendar()
    w = windows()
    years = sorted({y for r in w.iter_rows(named=True) for y in range(r["entry"].year - 1, r["exit"].year + 1)})
    bars = with_benchmark_span(series(w["b3_symbol"].unique().to_list(), years), benchmark())
    grid = fill_calendar(bars.select("provider_symbol", "date", "close", "adjusted_close", "volume", "adjustment_segment", "price_source"), cal,
                         outside="drop")
    grid = grid.join(bars.drop("close", "adjusted_close", "volume", "adjustment_segment", "price_source", "market_log"),
                     on=["provider_symbol", "date"], how="left")
    comp = compare(w, grid)
    yahoo = pl.read_parquet(YAHOO, columns=["provider_symbol", "date", "close", "adjusted_close", "volume"]).filter(
        pl.col("provider_symbol").is_in(comp["provider_symbol"].unique().to_list()))
    ibov = benchmark()
    bound = pl.concat([pl.read_parquet(p) for p in BOUND]).filter(pl.col("provider_symbol").is_in(comp["b3_symbol"].unique().to_list()))
    keys = bars.select("provider_symbol", "company_id", "share_type").unique()
    linked = link_repeats(bound, keys, cash_repeats(comp["company_id"].unique().to_list()))
    rows, terms, all_days = [], [], []
    for r in comp.sort("formation_date", "ticker").iter_rows(named=True):
        if r["situacao_b3"] != "comparavel":
            raise ValueError(f"janela sem comparação B3: {r['ticker']} {r['formation_date']} ({r['situacao_b3']})")
        repeats = {(e["label"], e["com_date"], e["value_per_share"]): e for e in linked.filter(pl.col("provider_symbol") == r["b3_symbol"]).to_dicts()}
        out, t, days = diagnose(r, grid, bars, yahoo, ibov, cal, repeats, bound)
        if abs(out["soma_gaps_diarios_log"] - out["gap_log_janela"]) > 1e-9:
            raise ValueError(f"soma das diferenças diárias diferente da janela: {r['ticker']} {r['formation_date']}")
        out.update(endpoint_check(r, grid, bars, yahoo))
        out["residuo_alem_pontas_log"] = out["gap_log_janela"] - out["gap_pontas_log"]
        rows.append({**{k: r[k] for k in KEY + ["ticker", "name", "companhia_nova_v11", "alerta_v11", "provider_symbol", "b3_symbol", "return_status",
                                                "technical_available", "entry_price_source", "entry_traded", "exit_traded", "entry", "exit"]},
                     "yahoo_return": r["return_yahoo_adj"], "b3_return": r["b3_return"], "diff_pp": r["diff_pp"], "faixa": r["faixa"],
                     "yahoo_entry_adjusted": r["entry_adjusted"], "yahoo_exit_adjusted": r["exit_adjusted"],
                     "yahoo_entry_close": r["entry_close"], "yahoo_exit_close": r["exit_close"],
                     "b3_entry_adjusted": r["b3_entry_adjusted"], "b3_exit_adjusted": r["b3_exit_adjusted"],
                     "b3_entry_volume": r["b3_entry_volume"], "b3_exit_volume": r["b3_exit_volume"],
                     "b3_entry_segment": r["b3_entry_segment"], "b3_exit_segment": r["b3_exit_segment"], **out})
        terms += t
        all_days.append(days.select("provider_symbol", "date", "close", "close_raw", "quote_factor", "volume", "observed_bar", "adjusted_close",
                                    "adjustment_segment", "cash_per_share", "share_ratio", "events", "ex_marks", "dist_number", "distribution_changed",
                                    "break_reason", "source_ticker", "bdi_code", "y_close", "y_adjusted", "y_volume", "ibov", "l_b3", "l_y", "y_raw",
                                    "x", "s_b3", "c_b3", "s_y", "c_y", "g_split", "g_cash", "gap", "desvio_nivel_yahoo", "prev_close", "prev_date")
                        .with_columns(pl.lit(r["company_id"]).alias("company_id"), pl.lit(r["formation_date"]).alias("formation_date")))
    table = pl.DataFrame(rows, infer_schema_length=None)
    table.write_parquet(TMP / "janelas.parquet")
    table.drop("evidencia").write_csv(TMP / "diagnostico.csv")
    tt = pl.DataFrame(terms, infer_schema_length=None)
    tt.write_parquet(TMP / "termos.parquet")
    tt.write_csv(TMP / "termos.csv")
    pl.concat(all_days, how="diagonal_relaxed").write_parquet(TMP / "dias.parquet")
    with pl.Config(tbl_rows=40, tbl_cols=20, tbl_width_chars=260, fmt_str_lengths=50):
        print(table.select("ticker", "formation_date", "yahoo_return", "b3_return", "diff_pp", "dias_atribuidos", "teste_b", "teste_c",
                           "decisao", "decisao_leitura_estrita", "limite_pontas", "entrada_desvio_log", "saida_desvio_log", "entrada_incompativel",
                           "saida_incompativel", "entrada_barra_parada", "saida_barra_parada", "residuo_alem_pontas_log"))
    for r in table.iter_rows(named=True):
        print(f"\n## {r['ticker']} {r['formation_date']}: {r['evidencia']}\n   eventos: {r['eventos_b3_dias']}\n   yahoo: {r['fatores_yahoo_dias']}\n   cotahist: {r['cotahist_dias']}")


if __name__ == "__main__":
    main()
