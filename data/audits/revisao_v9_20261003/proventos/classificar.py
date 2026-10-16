"""Alertas de proventos e de fontes por janela de retorno da formação v9 (ponto 4 do plano da base v9).

Executar da raiz, depois de ../retornos/diagnosticar.py: python data/audits/revisao_v9_20261003/proventos/classificar.py
Plano: docs/pesquisa/PLANO_BASE_V9_ADIADO.md, seção "4. Alertas de proventos e de fontes por janela".

Uma linha por janela da formação v9 sem correções (data/audits/formacao_v9_20261003/resultado_sem_correcoes) com retorno
observado ou calculável (return_yahoo_adj não nulo: observed e observed_without_volume_at_endpoint), chave
(company_id, formation_date), no formato de inputs.window_alerts da preparação (join_window_alerts em
marketdata/services/estimation_preparation.py): booleanos sem nulos, textos com nulo quando não se aplicam, números não
marcam alerta, nomes de coluna com até 31 caracteres (Gretl). Os alertas descrevem a janela e podem usar a própria
janela de retorno: não são preditores.
O instrumento da janela é o da formação; para janelas do Yahoo, a série B3 <ticker>.B3 do mesmo papel (séries das 277 e
das recuperadas, com as linhagens de tickers).

Colunas:
- return_cross_check: concordante (Yahoo e B3, |diferença| <= 1 pp), divergencia_1_5pp, e, para > 5 pp, pela decisão
  final de ../retornos (consenso entre a decisão mecânica e a verificação independente): corrigido_para_b3 (janela em
  ../retornos/correcoes.parquet), corrigir_nao_aplicado (decisão final corrigir_para_b3 que falha uma conferência da
  formação), yahoo_confirmado ou divergente_inconclusivo; somente_b3 (retorno da série B3, papel sem Yahoo),
  sem_comparacao_b3_quebra (janela do Yahoo cuja série B3 tem quebra de segmento na janela) e somente_yahoo (série B3 que
  não cobre as duas pontas).
- restituicao_capital_na_janela: provento REST CAP DIN da B3 do papel com data ex na janela (entrada < ex <= saída, isto é,
  entrada <= data com < saída).
- provento_repetido_na_janela / ret_alt_prov_rep_pct: só nas janelas cujo retorno usa a série B3 (somente_b3 e
  corrigido_para_b3). Provento em dinheiro aplicado na janela com mais de um registro na fonte da B3 (mesma ação e data com,
  valor por ação igual pela tolerância relativa de 1e-8 de comum.cash_repeats, de modo que registros quase iguais são o
  mesmo pagamento). Contagem por código de negociação: codigo_duplo quando cada código da companhia lista o provento uma
  vez (padrão MBRF/MRFG, TAEE/TRNA; não há ambiguidade); senão k = maior número de registros num mesmo código, e o teste do
  movimento bruto no dia ex compara o retorno anormal com o provento contado uma vez e k vezes, qualquer que seja a
  contagem da série (contagens_serie, quantas vezes a série B3 somou o pagamento; comum.raw_test, ruído do papel nos 250
  pregões até o dia ex): parcelas (k vezes apoiado), repeticao (uma vez apoiado) ou inconclusivo. Por janela vale a classe
  mais grave (parcelas > inconclusivo > repeticao > codigo_duplo). O retorno alternativo (em %) conta k vezes os proventos
  repetidos no mesmo código, por b3_total_return.total_return (sem as quebras por marca, que não existem dentro de uma janela
  de segmento único; conferido contra o retorno da janela com os proventos originais); o retorno com cada um contado uma vez
  fica no resumo.
- marca_x_sem_fator_na_janela: pregão em (entrada, saída] com mudança do número de distribuição e marca ex sem fator
  registrado da mesma natureza na B3, em que a série seguiu sem quebra: na prática a marca X (vários direitos), que a
  série não trata, sem evento em ações da B3. A marca X fica explicada quando há provento em dinheiro vinculado ao pregão e
  os pregões seguintes com o mesmo número de distribuição (e o mesmo código) só têm marcas D, J ou R (pelo menos uma). As
  marcas B, G, C, S e D/J/R sem evento já quebram a série (aparecem como sem_comparacao_b3_quebra nas janelas do Yahoo;
  nas da B3 não há retorno).
- situacao_especial_na_janela / dias_situacao_especial: pregões em [entrada, saída] do papel com código BDI 05, 06, 07, 08
  ou 58 na COTAHIST (as duas extrações). A extração das 277 (data/research/cotahist_b3_20261002) aceitou só os BDI 02 e
  05 a 08: nelas o BDI 58 não aparece por construção.
- bdi58_na_janela: pregão BDI 58 em [entrada, saída] (bdi_alert das séries das recuperadas, conferido com
  alertas_bdi58.parquet). Falso nas 277 por construção (BDI 58 não extraído).
Saídas: alertas_janela.parquet, proventos_repetidos_janelas.csv, marcas_sem_fator_janelas.csv, resumo.json (contagens por
alerta e por grupo 277/recuperada, sugestão de valores neutros de window_alerts e linhas do painel de formação com
janela_com_alerta) e manifest.json.
"""
import json
import math
import sys
from datetime import date
from pathlib import Path

import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from comum import (BOUND, CANDIDATES, EVENTS, FORMATION, KEY, PAYMENT, QUOTES, ROOT, SELECTION, SERIES, SPECIAL_BDI, VALUE_TOLERANCE, YAHOO,  # noqa: E402
                   benchmark, calendar, cash_repeats, event_tables, link_repeats, noise, raw_test, recovered_ids, series, sha, windows,
                   with_benchmark_span)
from marketdata.services.b3_total_return import fill_calendar, total_return  # noqa: E402
from marketdata.services.estimation_preparation import join_window_alerts  # noqa: E402

O = Path(__file__).resolve().parent
A = O.parent / "retornos"
BDI58_RUNS = ROOT / "data/research/serie_b3_recuperadas_20261003/alertas_bdi58.parquet"
SEVERITY = ["parcelas", "inconclusivo", "repeticao", "codigo_duplo"]
COLUMNS = ["return_cross_check", "restituicao_capital_na_janela", "provento_repetido_na_janela", "ret_alt_prov_rep_pct",
           "marca_x_sem_fator_na_janela", "situacao_especial_na_janela", "dias_situacao_especial", "bdi58_na_janela"]
BOOLEANS = ["restituicao_capital_na_janela", "marca_x_sem_fator_na_janela", "situacao_especial_na_janela", "bdi58_na_janela"]
GRETL_MAX = 31
NEUTRAL = ["concordante", "corrigido_para_b3", "yahoo_confirmado", "somente_b3", "somente_yahoo", "repeticao", "codigo_duplo"]
# X marks that must stay flagged (bonus hidden in an X mark, X on the following bars, X without a cash event).
X_KEEP = [("BR_CVM_021091", "2021-09-30"), ("BR_CVM_015636", "2019-09-30"), ("BR_CVM_022136", "2012-03-31")]


def cross_check(w):
    comp = pl.read_parquet(A / "janelas_comparadas.parquet").select(KEY + ["situacao_b3", "faixa"])
    div = pl.read_csv(A / "divergencias_yahoo_b3.csv", columns=KEY + ["decisao_final"]).with_columns(pl.col("formation_date").str.to_date())
    corr = pl.read_parquet(A / "correcoes.parquet").select(KEY).with_columns(pl.lit(True).alias("_corrected"))
    if corr.join(div.filter(pl.col("decisao_final") == "corrigir_para_b3"), on=KEY, how="anti").height:
        raise ValueError("correção sem decisão final corrigir_para_b3")
    w = w.join(comp, on=KEY, how="left").join(div, on=KEY, how="left").join(corr, on=KEY, how="left")
    yahoo = pl.col("fonte") == "yahoo"
    label = (pl.when(~yahoo).then(pl.lit("somente_b3"))
             .when(pl.col("situacao_b3").is_in(["sem_serie", "sem_preco_na_ponta"])).then(pl.lit("somente_yahoo"))
             .when(pl.col("situacao_b3") == "quebra").then(pl.lit("sem_comparacao_b3_quebra"))
             .when(pl.col("faixa") == "ate_1pp").then(pl.lit("concordante"))
             .when(pl.col("faixa") == "1_a_5pp").then(pl.lit("divergencia_1_5pp"))
             .when(pl.col("_corrected").fill_null(False)).then(pl.lit("corrigido_para_b3"))
             .when(pl.col("decisao_final") == "corrigir_para_b3").then(pl.lit("corrigir_nao_aplicado"))
             .when(pl.col("decisao_final") == "yahoo_confirmado").then(pl.lit("yahoo_confirmado"))
             .when(pl.col("faixa") == "acima_5pp").then(pl.lit("divergente_inconclusivo")))
    w = w.with_columns(label.alias("return_cross_check"))
    if w["return_cross_check"].null_count():
        raise ValueError("janela sem classificação de fonte")
    if w.filter(pl.col("_corrected").fill_null(False)).height != corr.height:
        raise ValueError("correção fora das janelas da formação")
    return w.drop("situacao_b3", "faixa", "decisao_final", "_corrected")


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


def alternative_returns(events, w, bars, cal, repeats):
    """B3 window return with the repeated (same-code) payments of the window counted k times and once
    (b3_total_return.total_return), and the window return reproduced with the original events."""
    true = events.filter(pl.col("classe") != "codigo_duplo")
    schema = {**{k: pl.Date if k == "formation_date" else pl.String for k in KEY}, "ticker": pl.String, "usado": pl.Float64,
              "alternativo": pl.Float64, "uma_vez": pl.Float64, "contagens_serie_max": pl.Int64, "reproduzido": pl.Float64}
    if true.height == 0:
        return pl.DataFrame(schema=schema)
    tables = {i: event_tables(i) for i in range(2)}
    recovered_symbols = set(pl.read_parquet(SERIES[1], columns=["provider_symbol"])["provider_symbol"].unique().to_list())
    mapping = repeats.select(PAYMENT + ["value_per_share", "value_ref"])
    out = []
    for win in true.select(KEY).unique().join(w.select(KEY + ["b3_symbol", "entry", "exit", "return_yahoo_adj", "b3_return"]), on=KEY).iter_rows(named=True):
        cash, stock = tables[1 if win["b3_symbol"] in recovered_symbols else 0]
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


def x_marks_explained(frame):
    """X marks on a distribution change with a cash event bound to the bar whose following bars of the same distribution
    number (and source ticker) carry only D/J/R marks (at least one): the X stood for several cash rights."""
    x = frame.filter(pl.col("distribution_changed").fill_null(False) & pl.col("ex_marks").fill_null("").str.contains("X") & pl.col("cash_event"))
    run = ["b3_symbol", "source_ticker", "dist_number"]
    following = (x.select(run + [pl.col("date").alias("x_date")])
                 .join(frame.select(run + ["date", pl.col("ex_marks").fill_null("").alias("_m")]), on=run)
                 .filter(pl.col("date") > pl.col("x_date"))
                 .group_by("b3_symbol", "x_date").agg(pl.col("_m").filter(pl.col("_m") != "").str.join("").alias("marcas_seguintes"),
                                                       (pl.col("_m") != "").sum().alias("pregoes_seguintes_com_marca")))
    return following.with_columns(pl.col("marcas_seguintes").fill_null("").str.contains(r"^[DJR]+$").alias("x_explicada")).rename({"x_date": "date"})


def main():
    cal = calendar()
    w = windows().filter(pl.col("return_yahoo_adj").is_not_null()).with_columns(
        pl.when(pl.col("provider_symbol").str.ends_with(".B3")).then(pl.lit("b3")).otherwise(pl.lit("yahoo")).alias("fonte"))
    w = cross_check(w)
    # Return actually used after the corrections: the B3 window return of corrected windows.
    b3_returns = pl.read_parquet(A / "janelas_comparadas.parquet").select(KEY + ["b3_return"])
    w = w.join(b3_returns, on=KEY, how="left").with_columns(
        pl.when(pl.col("return_cross_check") == "corrigido_para_b3").then(pl.col("b3_return")).otherwise(None).alias("b3_return"))
    symbols = w["b3_symbol"].unique().to_list()
    bars = with_benchmark_span(series(symbols), benchmark())
    frame = bars.rename({"provider_symbol": "b3_symbol"})
    bound = pl.concat([pl.read_parquet(p) for p in BOUND]).filter(pl.col("provider_symbol").is_in(symbols))
    # Capital restitution with ex date in the window: entry <= com date < exit.
    rest = bound.filter((pl.col("kind") == "cash") & (pl.col("label") == "REST CAP DIN")).select(
        pl.col("provider_symbol").alias("b3_symbol"), pl.col("com_date").alias("date")).unique()
    restitution = in_window(rest, w, "left").select(KEY).unique().with_columns(pl.lit(True).alias("restituicao_capital_na_janela"))
    # Repeated cash payments and the alternative returns.
    repeats = cash_repeats()
    events, reproduction_max = repeated_events(w, bars, cal, bound, repeats)
    alternative = alternative_returns(events, w, bars, cal, repeats)
    if alternative.height and alternative["reproduzido"].drop_nulls().abs().max() > 1e-9:
        raise ValueError("total_return não reproduz o retorno B3 da janela")
    rank = {c: i for i, c in enumerate(SEVERITY)}
    repeated = (events.with_columns(pl.col("classe").replace_strict(rank, return_dtype=pl.Int64).alias("_r")).group_by(KEY)
                .agg(pl.col("_r").min()).with_columns(pl.col("_r").replace_strict({i: c for c, i in rank.items()}, return_dtype=pl.String)
                                                      .alias("provento_repetido_na_janela")).drop("_r")
                .join(alternative.select(KEY + [(pl.col("alternativo") * 100).alias("ret_alt_prov_rep_pct")]), on=KEY, how="left"))
    # Ex marks without a recorded factor where the series went on without a break.
    # The X mark often stays on the bars after the ex day (recent files): only the distribution-change bar counts. B and G may
    # appear one bar late (the series' own rule). An X mark is explained by a bound cash event when the following bars of the
    # same distribution carry only D/J/R marks.
    explained = x_marks_explained(frame)
    frame = frame.join(explained.select("b3_symbol", "date", "x_explicada"), on=["b3_symbol", "date"], how="left").with_columns(
        pl.col("x_explicada").fill_null(False))
    own = pl.col("ex_marks").fill_null("")
    late = pl.when(pl.col("next_same_distribution")).then(pl.col("next_ex_marks").fill_null("")).otherwise(pl.lit(""))
    changed = pl.col("distribution_changed").fill_null(False) & pl.col("break_reason").is_null()
    unexplained = frame.filter(changed & (
        (own.str.contains("X") & ~pl.col("ratio_event") & ~pl.col("x_explicada")) | ((own + late).str.contains("[BG]") & ~pl.col("ratio_event"))
        | (own.str.contains("[DJR]") & ~pl.col("cash_event")) | own.str.contains("[CS]")))
    x_marks = in_window(unexplained.select("b3_symbol", "date", "ex_marks"), w, "right")
    x_flag = x_marks.select(KEY).unique().with_columns(pl.lit(True).alias("marca_x_sem_fator_na_janela"))
    explained_windows = in_window(frame.filter(changed & pl.col("x_explicada")).select("b3_symbol", "date", "ex_marks").join(
        explained.select("b3_symbol", "date", "marcas_seguintes", "pregoes_seguintes_com_marca"), on=["b3_symbol", "date"]), w, "right")
    kept = set(x_flag.select(pl.col("company_id"), pl.col("formation_date").cast(pl.String)).rows())
    if not set(X_KEEP) <= kept:
        raise ValueError(f"marca X que deveria seguir marcada: {sorted(set(X_KEEP) - kept)}")
    # Special trading situations (BDI 05/06/07/08/58) and BDI 58.
    special = in_window(frame.filter(pl.col("bdi_code").is_in(SPECIAL_BDI)).select("b3_symbol", "date", "bdi_code", "bdi_alert"), w, "both")
    special_days = special.group_by(KEY).agg(pl.len().cast(pl.Int64).alias("dias_situacao_especial"),
                                             pl.col("bdi_alert").any().alias("bdi58_na_janela"),
                                             pl.col("bdi_code").unique().sort().str.join("/").alias("_codes"))
    if (special["bdi_alert"] != (special["bdi_code"] == "58")).any():
        raise ValueError("bdi_alert diferente do código BDI 58")
    runs = pl.read_parquet(BDI58_RUNS).rename({"provider_symbol": "b3_symbol"})
    by_runs = (w.select(KEY + ["b3_symbol", "entry", "exit"]).join(runs, on="b3_symbol").filter((pl.col("first") <= pl.col("exit")) & (pl.col("last") >= pl.col("entry")))
               .select(KEY).unique())
    alerts = (w.select(KEY + ["grupo", "fonte", "return_status", "return_cross_check"])
              .join(restitution, on=KEY, how="left").join(repeated, on=KEY, how="left").join(x_flag, on=KEY, how="left")
              .join(special_days, on=KEY, how="left")
              .with_columns(pl.col("restituicao_capital_na_janela").fill_null(False), pl.col("marca_x_sem_fator_na_janela").fill_null(False),
                            pl.col("dias_situacao_especial").fill_null(0), pl.col("bdi58_na_janela").fill_null(False))
              .with_columns((pl.col("dias_situacao_especial") > 0).alias("situacao_especial_na_janela")))
    flagged58 = alerts.filter(pl.col("bdi58_na_janela")).select(KEY)
    if flagged58.join(by_runs, on=KEY, how="anti").height:
        raise ValueError("janela com BDI 58 fora dos trechos de alertas_bdi58.parquet")
    if alerts.filter(pl.col("bdi58_na_janela") & (pl.col("grupo") == "277")).height:
        raise ValueError("BDI 58 numa janela das 277")
    # Format checks for inputs.window_alerts (join_window_alerts on the formation panel).
    panel = pl.read_parquet(FORMATION / "painel_formacao.parquet", columns=KEY)
    if set(pl.read_parquet_schema(FORMATION / "painel_formacao.parquet")) & set(COLUMNS + ["janela_com_alerta"]):
        raise ValueError("coluna de alerta já existe no painel da formação")
    long = [c for c in COLUMNS + ["janela_com_alerta"] if len(c) > GRETL_MAX]
    if long:
        raise ValueError(f"nome de coluna com mais de {GRETL_MAX} caracteres: {long}")
    table = alerts.select(KEY + COLUMNS).sort(KEY)
    if table.select(KEY).is_duplicated().any() or table.height != w.height:
        raise ValueError("alertas fora de uma linha por janela")
    if table.join(panel, on=KEY, how="anti").height:
        raise ValueError("janela de alerta sem linha no painel de formação")
    if any(table.schema[c] != pl.Boolean or table[c].null_count() for c in BOOLEANS):
        raise ValueError("alerta booleano com nulo ou de outro tipo")
    if table.schema["formation_date"] != panel.schema["formation_date"] or table.schema["formation_date"] != pl.Date:
        raise ValueError("formation_date dos alertas com tipo diferente do painel")
    table.write_parquet(O / "alertas_janela.parquet")
    events.write_csv(O / "proventos_repetidos_janelas.csv")
    x_marks.write_csv(O / "marcas_sem_fator_janelas.csv")
    # The preparation's own join on the formation panel keys, with the default and the suggested neutral values, and the same
    # rule by hand (booleans true, or text outside the neutral values; numeric columns never flag), split by group and alert.
    keys = panel.to_pandas()
    loaded = pl.read_parquet(O / "alertas_janela.parquet").to_pandas()
    joined_default, joined_columns = join_window_alerts(keys, loaded)
    joined_suggested, _ = join_window_alerts(keys, loaded, {"neutral_values": NEUTRAL})
    recognised = [c for c in joined_columns if str(joined_default[c].dtype) == "bool"]
    if sorted(recognised) != sorted(BOOLEANS):
        raise ValueError("booleanos não reconhecidos por join_window_alerts")
    rec = recovered_ids()
    p = panel.join(table, on=KEY, how="left", maintain_order="left").with_columns(
        pl.when(pl.col("company_id").is_in(rec)).then(pl.lit("recuperada")).otherwise(pl.lit("277")).alias("grupo"))
    texts = [c for c in COLUMNS if table.schema[c] == pl.String]
    flags = {c: pl.col(c).fill_null(False) for c in BOOLEANS} | {c: pl.col(c).is_not_null() & ~pl.col(c).is_in(NEUTRAL) for c in texts}
    p = p.with_columns(**{"_f_" + c: e for c, e in flags.items()}).with_columns(pl.any_horizontal([pl.col("_f_" + c) for c in flags]).alias("janela_com_alerta"))
    if p["janela_com_alerta"].to_list() != joined_suggested["janela_com_alerta"].tolist():
        raise ValueError("janela_com_alerta diferente de join_window_alerts")
    by_group = lambda frame: {g: int(frame.filter(pl.col("grupo") == g).height) for g in ["277", "recuperada"]} | {"total": frame.height}
    flagged = p.filter(pl.col("janela_com_alerta"))
    panel_alerts = {
        "linhas_do_painel": by_group(p), "linhas_com_janela_de_alerta": by_group(p.filter(pl.col("return_cross_check").is_not_null())),
        "janela_com_alerta": by_group(flagged),
        "por_alerta": {c: by_group(p.filter(pl.col("_f_" + c))) for c in flags},
        "por_valor_de_texto": {c: {v: by_group(flagged.filter(pl.col(c) == v)) for v in sorted(flagged[c].drop_nulls().unique().to_list()) if v not in NEUTRAL}
                               for c in texts},
        "so_por_um_alerta": {c: by_group(p.filter(pl.col("_f_" + c) & (pl.sum_horizontal([pl.col("_f_" + x) for x in flags]) == 1))) for c in flags}}
    join_check = {"colunas": joined_columns, "linhas_do_painel": len(keys),
                  "janela_com_alerta_padrao": int(joined_default["janela_com_alerta"].sum()),
                  "janela_com_alerta_sugestao": int(joined_suggested["janela_com_alerta"].sum()),
                  "regra_replicada_igual": True, "booleanos_reconhecidos": recognised,
                  "nomes_ate_31_caracteres": True, "uma_linha_por_chave": True, "chaves_no_painel": True, "booleanos_sem_nulos": True,
                  "formation_date": str(table.schema["formation_date"])}
    # Summary per alert and group.
    def counts(frame):
        return {"janelas": frame.height,
                "return_cross_check": dict(frame.group_by("return_cross_check").len().sort("return_cross_check").iter_rows()),
                **{c: int(frame[c].sum()) for c in BOOLEANS},
                "dias_situacao_especial": int(frame["dias_situacao_especial"].sum()),
                "provento_repetido_na_janela": dict(frame.filter(pl.col("provento_repetido_na_janela").is_not_null())
                                                    .group_by("provento_repetido_na_janela").len().sort("provento_repetido_na_janela").iter_rows()),
                "com_retorno_alternativo": int(frame["ret_alt_prov_rep_pct"].is_not_null().sum()),
                "com_algum_alerta_booleano": int(frame.select(pl.any_horizontal(BOOLEANS)).to_series().sum())}
    summary = {"por_grupo": {g: counts(alerts.filter(pl.col("grupo") == g)) for g in ["277", "recuperada"]},
               "total": counts(alerts),
               "observadas_por_grupo": {g: counts(alerts.filter((pl.col("grupo") == g) & (pl.col("return_status") == "observed")))
                                        for g in ["277", "recuperada"]},
               "por_fonte": {f: counts(alerts.filter(pl.col("fonte") == f)) for f in ["yahoo", "b3"]},
               "codigos_bdi_especiais": dict(special.group_by("bdi_code").len().sort("bdi_code").iter_rows()),
               "fonte_b3_pagamentos": {
                   "tolerancia_relativa_do_valor": VALUE_TOLERANCE, "valores_exatos": repeats.height,
                   "pagamentos": (pay := repeats.unique(PAYMENT + ["value_ref"])).height,
                   "com_mais_de_um_registro": pay.filter(pl.col("records") > 1).height,
                   "repetidos_no_mesmo_codigo": pay.filter(pl.col("k") > 1).height,
                   "codigo_duplo": pay.filter((pl.col("records") > 1) & (pl.col("k") == 1)).height,
                   "somados_mais_de_uma_vez_pela_serie": pay.filter(pl.col("counted") > 1).height},
               "proventos_repetidos_eventos": dict(events.group_by("classe").len().sort("classe").iter_rows()) if events.height else {},
               "proventos_repetidos_por_classe_e_contagem_da_serie": events.group_by("classe", "contagens_serie").len().sort("classe", "contagens_serie").to_dicts()
               if events.height else [],
               "proventos_somados_mais_de_uma_vez_pela_serie": events.filter(pl.col("contagens_serie") > 1).select(
                   KEY + ["ticker", "date", "label", "value_per_share", "registros", "k", "contagens_serie", "classe", "e_uma", "e_k", "p95", "p99"])
               .to_dicts() if events.height else [],
               "residuo_com_a_contagem_da_serie_reproducao_max_abs": reproduction_max,
               "retorno_alternativo_reproducao_max_abs": float(alternative["reproduzido"].abs().max()) if alternative.height else None,
               "retorno_alternativo_sem_valor": alternative.filter(pl.col("alternativo").is_null()).select(KEY).to_dicts() if alternative.height else [],
               "retornos_alternativos": alternative.select(KEY + ["ticker", "contagens_serie_max", (pl.col("usado") * 100).round(3).alias("retorno_b3_pct"),
                                                                  (pl.col("alternativo") * 100).round(3).alias("k_vezes_pct"),
                                                                  (pl.col("uma_vez") * 100).round(3).alias("uma_vez_pct")]).sort(KEY).to_dicts(),
               "marcas_sem_fator": dict(x_marks.group_by("ex_marks").len().sort("ex_marks").iter_rows()),
               "marcas_sem_fator_janelas": x_marks.select(KEY + ["b3_symbol", "date", "ex_marks"]).sort(KEY).to_dicts(),
               "marcas_x_explicadas_por_provento_janelas": explained_windows.select(KEY + ["b3_symbol", "date", "ex_marks", "marcas_seguintes",
                                                                                          "pregoes_seguintes_com_marca"]).sort(KEY).to_dicts(),
               "janelas_bdi58_conferidas_com_trechos": by_runs.height,
               "conferencia_join_window_alerts": join_check,
               "sugestao_window_alerts": {
                   "neutral_values": NEUTRAL,
                   "nota": ("Com a configuração padrão de join_window_alerts (neutro só 'concordante'), toda janela somente_b3, somente_yahoo, "
                            "corrigido_para_b3 ou yahoo_confirmado marcaria janela_com_alerta. A sugestão deixa como alerta só as dúvidas: "
                            "divergente_inconclusivo, corrigir_nao_aplicado, divergencia_1_5pp, sem_comparacao_b3_quebra, parcelas, inconclusivo e os "
                            "booleanos; números (ret_alt_prov_rep_pct, dias_situacao_especial) nunca marcam."),
                   "painel_de_formacao": panel_alerts}}
    (O / "resumo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    inputs = [FORMATION / f for f in ["retornos_formacao.parquet", "painel_formacao.parquet", "calendario.parquet"]] + SERIES + BOUND + QUOTES + \
        [e / f for e in EVENTS for f in ["eventos_dinheiro.parquet", "eventos_acoes.parquet"]] + CANDIDATES + \
        [YAHOO, SELECTION, BDI58_RUNS] + [A / f for f in ["janelas_comparadas.parquet", "divergencias_yahoo_b3.csv", "correcoes.parquet"]]
    outputs = [O / f for f in ["alertas_janela.parquet", "proventos_repetidos_janelas.csv", "marcas_sem_fator_janelas.csv", "resumo.json"]]
    manifest = {"executado_em": str(date.today()), "inputs": sha(inputs),
                "code": sha([Path(__file__), O.parent / "comum.py", ROOT / "marketdata/services/b3_total_return.py",
                             ROOT / "marketdata/services/estimation_preparation.py"]),
                "outputs": sha(outputs)}
    (O / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({"total": summary["total"], "janela_com_alerta": panel_alerts["janela_com_alerta"]}, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
