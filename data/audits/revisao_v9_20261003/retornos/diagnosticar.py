"""Divergências Yahoo × B3 nas janelas de retorno da formação v9 e correções para a B3 (ponto 1 do plano da base v9).

Executar da raiz: python data/audits/revisao_v9_20261003/retornos/diagnosticar.py
Plano: docs/pesquisa/PLANO_BASE_V9_ADIADO.md, seção "1. Divergências Yahoo × B3 e correções de retorno".

Janelas: as da formação v9 sem correções (data/audits/formacao_v9_20261003/resultado_sem_correcoes, horizonte de 3 meses)
com retorno calculado pelo Yahoo (fonte yahoo_chart_adjusted_close) cujo papel tem série de retorno total da B3
(<ticker>.B3, séries das 277 e das recuperadas). 277 e recuperadas (round14) são contadas à parte.

Retorno B3 na mesma janela, com a convenção da formação: fechamento ajustado no pregão de entrada e no de saída da
própria janela (as datas do Yahoo), retorno = saída / entrada - 1. A série B3 é preenchida no calendário da formação como
a formação faz com as séries suplementares (b3_total_return.fill_calendar, outside="drop": dia sem negócio repete o
fechamento com volume 0), e as duas pontas precisam estar no mesmo segmento de ajuste. Volume B3 nas pontas é registrado.

Decomposição diária (exata): em cada pregão t do calendário em (entrada, saída], com P o fechamento por ação da COTAHIST,
x o movimento bruto, D e r o provento e a razão de ações da B3 no pregão:
  ln B3_t    = x_t + ln r_t + [-ln(1 - D_t / P_anterior)]
  ln Yahoo_t = x_t + s_t + c_t, s_t = ln(fech. Yahoo_t / fech. Yahoo_t-1) - x_t (fator de ações implícito do Yahoo, contra a
               COTAHIST) e c_t = ln(ajust. Yahoo) - ln(fech. Yahoo) do dia (fator de provento implícito do Yahoo).
  diferença_t = (ln r_t - s_t) [componente de ações/barra] + (-ln(1 - D_t/P) - c_t) [componente de provento].
A soma das diferenças diárias é a diferença da janela em log, ln(1 + B3) - ln(1 + Yahoo) (conferida em cada janela).

Regra de decisão (mecânica, nenhuma fonte é presumida correta), para |B3 - Yahoo| > 5 pp:
(a) dias identificados: o menor conjunto de até 4 termos (dia × componente), entre os 10 maiores, cuja soma deixa um
    resíduo de no máximo max(1 pp, 20% da diferença) em log (empate: menor resíduo); termos que se anulam (barra ruim do
    Yahoo e a sua volta) ficam de fora. Sem esse conjunto, a diferença é difusa e a janela é inconclusiva.
(b) apoio independente, por termo:
    - para a B3: evento da B3 (provento ou evento em ações) que o Yahoo omitiu ou contou com outro valor; fator de provento
      do Yahoo sem evento na B3 nem marca ex com mudança de distribuição na COTAHIST; ou fechamento do Yahoo diferente do da
      COTAHIST sem evento em ações (barra inconsistente);
    - para o Yahoo (teste análogo): provento repetido na fonte da B3 (mesmo pagamento pela tolerância de comum.py) cuja
      contagem alternativa bate com o provento implícito do Yahoo (±5%): as k repetições do mesmo código, quando a série
      somou menos que k, ou uma vez só, quando a série somou mais de uma; ou marca ex B, G ou X com mudança de distribuição sem
      fator registrado na B3, quando o Yahoo aplica um fator de ações (bonificação escondida); ou marca ex com mudança de
      distribuição sem provento da B3, quando o Yahoo aplica um provento.
(c) movimento bruto da COTAHIST, além do ruído típico do papel:
    - dia com evento (provento, marca ex ou fator do Yahoo): retorno anormal do dia (série menos Ibovespa, desde o pregão
      negociado anterior) com o tratamento de cada fonte para o componente. O ruído típico do papel são os percentis 95 e
      99 de |retorno anormal| em 250 pregões até a saída, sem dias com evento. O movimento bruto apoia uma fonte quando o
      resíduo dela fica dentro da faixa do papel (<= p99) e o da outra o excede em mais que o p95 (com resíduos de Laplace,
      razão de verossimilhança acima de 20). A leitura estrita (resíduo de uma <= p95 < resíduo da outra) é gravada como
      sensibilidade (decisao_leitura_estrita);
    - barra sem evento: a COTAHIST é o fechamento oficial (a série B3 o reproduz); o Yahoo é incompatível se o seu
      movimento bruto difere do da COTAHIST mais que o ruído entre as fontes (p95 de |diferença diária| nos demais dias
      da janela, no mínimo 0,5%).
corrigir_para_b3: (a), e todos os termos atribuídos com (b) e (c) a favor da B3. yahoo_confirmado: (a), e todos com (b) e (c)
a favor do Yahoo. divergente_inconclusivo: os demais (coluna decisao). Janelas com |diferença| entre 1 e 5 pp são só
contadas (por ano).

Decisão final por consenso (decisao_final): verificacao_independente.csv (nesta pasta) rejulgou as janelas > 5 pp
(decisao_verificacao). corrigir_para_b3 só quando a decisão mecânica e a verificação dizem corrigir_para_b3;
yahoo_confirmado só quando as duas dizem yahoo_confirmado; divergente_inconclusivo nos demais casos. Falha se faltar
alguma janela na verificação ou se a decisão mecânica dela (decisao_diagnostico) não for a desta execução.

Correções (correcoes.parquet, colunas de load_return_corrections/apply_return_corrections, mais return e provider_symbol,
que a formação também confere): janelas com decisao_final corrigir_para_b3 que passam as conferências da formação:
retorno original do provedor (technical_available e fonte yahoo_chart_adjusted_close; o volume do Yahoo nas pontas não é
exigido, porque a janela corrigida passa a ser negociada pelo volume B3), segmento B3 único, volume B3 positivo nas duas
pontas e preços positivos. As que falham ficam em motivo_nao_aplicavel. A tabela é conferida com as próprias funções da
formação (load_return_corrections + apply_return_corrections sobre retornos_formacao.parquet da primeira passada).

Saídas (nesta pasta): janelas_comparadas.parquet (todas as janelas Yahoo com a comparação B3), divergencias_yahoo_b3.csv
(uma linha por janela > 5 pp), divergencias_termos.csv (um termo atribuído por linha), correcoes.parquet, resumo.json
(contagens por decisão e grupo, faixa de 1 a 5 pp por ano, as 29 janelas da v8 com a nova decisão) e manifest.json.
"""
import json
import math
import sys
from itertools import combinations
from datetime import date
from pathlib import Path

import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from comum import (BOUND, CANDIDATES, EVENTS, FORMATION, KEY, QUOTES, ROOT, SELECTION, SERIES, YAHOO, benchmark, calendar,  # noqa: E402
                   cash_repeats, fmt, link_repeats, noise, raw_test, series, sha, windows, with_benchmark_span)
from marketdata.services.b3_total_return import fill_calendar  # noqa: E402
from marketdata.services.formation_panel import CORRECTION_INPUT, PRIMARY_SOURCE, apply_return_corrections, load_return_corrections  # noqa: E402

O = Path(__file__).resolve().parent
V8_BASE = ROOT / "data/exports/mestrado_didatico_v8_20261002/base_principal.parquet"
V8_RETURNS = ROOT / "data/audits/formacao_v8_20261002/resultado/retornos_formacao.parquet"
VERIFICATION = O / "verificacao_independente.csv"
DECISIONS = ["corrigir_para_b3", "yahoo_confirmado", "divergente_inconclusivo"]
THRESHOLD, CONCORDANT = 0.05, 0.01
MAX_TERMS, CANDIDATES_TERMS, RESIDUAL_ABS, RESIDUAL_SHARE = 4, 10, 0.01, 0.2
GAP_FLOOR, MATCH_TOLERANCE, OMITTED_SHARE = 0.005, 0.05, 0.2
STOCK_MARKS, CASH_MARKS = "BGX", "DJRX"
# v8 expected attribution (plan, section Context, item 1). The 7 "probable" Yahoo errors are the remaining v8 windows
# (the plan names the 15 clear, 3 B3 and 4 inconclusive ones; the 7 are inferred by elimination).
EXPECTED = {**{k: ("erro_yahoo_claro", "restituição de capital não ajustada") for k in [
    ("SYNE3", "2024-09-30"), ("CASH3", "2024-03-31"), ("CASH3", "2024-06-30"), ("CGAS5", "2019-09-30"), ("ALPA3", "2025-09-30"),
    ("OFSA3", "2024-09-30"), ("MEAL3", "2018-12-31")]},
    **{k: ("erro_yahoo_claro", "dividendo ausente") for k in [("CGRA4", "2025-09-30"), ("MBRF3", "2025-06-30"), ("CPFE3", "2024-03-31"),
                                                           ("CPFE3", "2025-03-31")]},
    **{k: ("erro_yahoo_claro", "barra ruim") for k in [("AXIA3", "2018-09-30"), ("AXIA3", "2018-12-31"), ("BLAU3", "2025-09-30"),
                                                    ("TAEE11", "2014-06-30")]},
    ("MDNE3", "2025-09-30"): ("erro_b3_provavel", "provento repetido deduplicado que eram parcelas"),
    ("GRND3", "2025-09-30"): ("erro_b3_provavel", "provento repetido deduplicado que eram parcelas"),
    ("DXCO3", "2021-09-30"): ("erro_b3_provavel", "bonificação de 10% escondida numa marca X"),
    **{k: ("inconclusivo", "") for k in [("MILS3", "2026-03-31"), ("VLID3", "2024-12-31"), ("VLID3", "2025-09-30"), ("CSNA3", "2013-09-30")]}}
EXPECTED_DECISION = {"erro_yahoo_claro": "corrigir_para_b3", "erro_yahoo_provavel": "corrigir_para_b3", "erro_b3_provavel": "yahoo_confirmado",
                     "inconclusivo": "divergente_inconclusivo"}


def compare(w, grid):
    """B3 return of each Yahoo window on its own entry and exit dates (formation convention)."""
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
    """Grid days of the window with both sources and the exact decomposition of the daily log gap."""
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
    # Level of the Yahoo close against the COTAHIST close, relative to the window median (later splits make the ratio constant).
    d = d.with_columns((pl.col("_k") / pl.col("_k").median()).log().alias("desvio_nivel_yahoo")).with_columns(
        pl.col("desvio_nivel_yahoo").shift(1).alias("desvio_nivel_yahoo_anterior")).drop("_k")
    return d.slice(1)  # days after the entry


def attribute(days, total):
    """(a): the smallest set of (day x component) terms, among the CANDIDATES_TERMS largest, whose sum leaves a residual of at
    most max(1 pp, 20% of the gap) in log; ties by the smallest residual. Terms that cancel (a bad Yahoo bar and its reversal)
    are not needed to explain the gap and stay out."""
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
    """Cash events bound to a bar grouped by source payment (comum.cash_repeats):
    (label, com date, value_ref) -> (payment row, values per old share of the events the series added)."""
    out = {}
    for e in events:
        if e["kind"] == "cash":
            r = repeats[(e["label"], e["com_date"], e["value_per_share"])]
            out.setdefault((e["label"], e["com_date"], r["value_ref"]), (r, []))[1].append(e["value_per_old_share"])
    return out


def describe_events(rows, repeats):
    """B3 events bound to a bar, with repetitions in the source per code and the series' count."""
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
    """(b) and (c) for one attributed term; returns support, raw-test result, verdict and texts."""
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
            # Alternative counts of the repeated payments: k times (when the series added fewer) or once (when it added more).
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
                teste_texto=raw, anormal_b3=e_b3, anormal_yahoo=e_y)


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
                   teste_b="", teste_c="")
        return out, rows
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
                         eventos_b3=describe_events(events, repeats), **result))
    decide = lambda verdicts: ("corrigir_para_b3" if verdicts == {"b3"} else "yahoo_confirmado" if verdicts == {"yahoo"} else "divergente_inconclusivo")
    decision = decide({r["veredito"] for r in rows})
    supports, tests = [r["apoio"] for r in rows], [r["teste_bruto"] for r in rows]
    text = " | ".join(f"{r['dia']} ({r['componente']}, {fmt(r['valor_log'] * 100, 2)}% em log): {r['apoio_texto']}; {r['teste_texto']}; "
                      f"veredito {r['veredito']}" for r in rows)
    lead = {"corrigir_para_b3": "Corrigir para a B3", "yahoo_confirmado": "Yahoo confirmado",
            "divergente_inconclusivo": "Inconclusivo"}[decision]
    out.update(teste_a=True, gap_atribuido_log=total - residual, residuo_nao_atribuido_log=residual,
               dias_atribuidos="; ".join(str(d) for d in selected), decisao=decision,
               decisao_leitura_estrita=decide({r["veredito_leitura_estrita"] for r in rows}),
               teste_b="/".join(supports), teste_c="/".join(tests),
               eventos_b3_dias=" | ".join(f"{r['dia']}: {r['eventos_b3']}" for r in rows),
               fatores_yahoo_dias=" | ".join(f"{r['dia']}: provento {fmt(r['yahoo_fator_provento'])} ({fmt(r['yahoo_provento_pct_fech'], 2)}% do fech.; "
                                             f"B3 {fmt(r['b3_provento_pct_fech'], 2)}%), ações {fmt(r['yahoo_fator_acoes'])} (B3 {fmt(r['b3_razao_acoes'])}); "
                                             f"fech. Yahoo {fmt(r['yahoo_fechamento'], 4)}" for r in rows),
               cotahist_dias=" | ".join(f"{r['dia']}: {cotahist_text(days.filter(pl.col('date') == r['dia']).row(0, named=True))}" for r in rows),
               evidencia=f"{lead}. Diferença de {fmt(total * 100, 2)}% em log, {fmt((total - residual) * 100, 2)}% atribuídos. {text}")
    return out, rows


def main():
    cal = calendar()
    w = windows()
    yahoo_windows = w.filter((pl.col("entry_price_source") == PRIMARY_SOURCE) & pl.col("return_yahoo_adj").is_not_null())
    symbols = yahoo_windows["b3_symbol"].unique().to_list()
    bars = with_benchmark_span(series(symbols), benchmark())
    grid = fill_calendar(bars.select("provider_symbol", "date", "close", "adjusted_close", "volume", "adjustment_segment", "price_source"), cal,
                         outside="drop")
    grid = grid.join(bars.drop("close", "adjusted_close", "volume", "adjustment_segment", "price_source", "market_log"),
                     on=["provider_symbol", "date"], how="left")
    comp = compare(yahoo_windows, grid)
    comp.write_parquet(O / "janelas_comparadas.parquet")
    big = comp.filter(pl.col("faixa") == "acima_5pp").sort("grupo", "ticker", "formation_date")
    yahoo = pl.read_parquet(YAHOO, columns=["provider_symbol", "date", "close", "adjusted_close", "volume"]).filter(
        pl.col("provider_symbol").is_in(big["provider_symbol"].unique().to_list()))
    ibov = benchmark()
    repeats_frame = cash_repeats()
    bound = pl.concat([pl.read_parquet(p) for p in BOUND]).filter(pl.col("provider_symbol").is_in(big["b3_symbol"].unique().to_list()))
    keys = bars.select("provider_symbol", "company_id", "share_type").unique()
    linked = link_repeats(bound, keys, repeats_frame)
    rows, terms = [], []
    for r in big.iter_rows(named=True):
        repeats = {(e["label"], e["com_date"], e["value_per_share"]): e for e in linked.filter(pl.col("provider_symbol") == r["b3_symbol"]).to_dicts()}
        out, t = diagnose(r, grid, bars, yahoo, ibov, cal, repeats, bound)
        if abs(out["soma_gaps_diarios_log"] - out["gap_log_janela"]) > 1e-9:
            raise ValueError(f"soma das diferenças diárias diferente da janela: {r['ticker']} {r['formation_date']}")
        rows.append({**{k: r[k] for k in KEY + ["ticker", "provider_symbol", "b3_symbol", "grupo", "return_status", "technical_available",
                                                "entry_price_source", "entry", "exit"]},
                     "yahoo_return": r["return_yahoo_adj"], "b3_return": r["b3_return"], "diff_pp": r["diff_pp"],
                     "yahoo_entry_adjusted": r["entry_adjusted"], "yahoo_exit_adjusted": r["exit_adjusted"],
                     "b3_entry_adjusted": r["b3_entry_adjusted"], "b3_exit_adjusted": r["b3_exit_adjusted"],
                     "b3_entry_volume": r["b3_entry_volume"], "b3_exit_volume": r["b3_exit_volume"],
                     "b3_entry_segment": r["b3_entry_segment"], "b3_exit_segment": r["b3_exit_segment"], **out})
        terms += t
    table = pl.DataFrame(rows, infer_schema_length=None)
    v8 = pl.read_parquet(V8_BASE, columns=KEY).with_columns(pl.col("formation_date").cast(pl.Date), pl.lit(True).alias("na_base_v8"))
    table = table.join(v8, on=KEY, how="left").with_columns(pl.col("na_base_v8").fill_null(False))
    # Final decision by consensus with the independent verification.
    verification_input = pl.read_csv(VERIFICATION, infer_schema_length=0).with_columns(pl.col("formation_date").str.to_date())
    if verification_input.select(KEY).is_duplicated().any():
        raise ValueError("janela repetida na verificação independente")
    missing = table.select(KEY + ["ticker"]).join(verification_input, on=KEY, how="anti")
    if missing.height:
        raise ValueError(f"janelas sem verificação independente: {missing.rows()}")
    unknown = verification_input.join(table.select(KEY), on=KEY, how="anti")
    if unknown.height:
        raise ValueError(f"verificação independente de janela fora das divergências: {unknown.select(KEY).rows()}")
    if not set(verification_input["decisao_verificacao"].unique()) <= set(DECISIONS):
        raise ValueError("decisão desconhecida na verificação independente")
    table = table.join(verification_input.select(KEY + ["decisao_diagnostico", "decisao_verificacao"]), on=KEY, how="left", validate="1:1")
    changed = table.filter(pl.col("decisao") != pl.col("decisao_diagnostico"))
    if changed.height:
        raise ValueError(f"decisão mecânica diferente da julgada na verificação: {changed.select('ticker', 'formation_date', 'decisao', 'decisao_diagnostico').rows()}")
    both = lambda d: (pl.col("decisao") == d) & (pl.col("decisao_verificacao") == d)
    table = table.drop("decisao_diagnostico").with_columns(
        pl.when(both("corrigir_para_b3")).then(pl.lit("corrigir_para_b3")).when(both("yahoo_confirmado")).then(pl.lit("yahoo_confirmado"))
        .otherwise(pl.lit("divergente_inconclusivo")).alias("decisao_final"))
    # Applicability: the formation's own checks (apply_return_corrections); Yahoo volume at the ends is not required.
    prices = [pl.col("b3_entry_adjusted"), pl.col("b3_exit_adjusted")]
    checks = {"segmento único da série B3": pl.col("b3_entry_segment") == pl.col("b3_exit_segment"),
              "volume B3 nos dois extremos": (pl.col("b3_entry_volume") > 0) & (pl.col("b3_exit_volume") > 0),
              "preços positivos": pl.all_horizontal([p.is_finite() & (p > 0) for p in prices]),
              "retorno original do provedor": pl.col("technical_available") & (pl.col("entry_price_source") == PRIMARY_SOURCE)}
    failing = pl.concat_str([pl.when(~ok.fill_null(False)).then(pl.lit(label)) for label, ok in checks.items()], separator="; ", ignore_nulls=True)
    correct = pl.col("decisao_final") == "corrigir_para_b3"
    table = table.with_columns(failing.fill_null("").alias("_failing")).with_columns(
        (correct & (pl.col("_failing") == "")).alias("correcao_aplicavel"),
        pl.when(correct & (pl.col("_failing") != "")).then(pl.col("_failing")).alias("motivo_nao_aplicavel")).drop("_failing")
    order = (KEY + ["ticker", "grupo", "na_base_v8", "return_status", "entry", "exit", "yahoo_return", "b3_return", "diff_pp", "gap_log_janela",
                    "soma_gaps_diarios_log", "dias_atribuidos", "gap_atribuido_log", "residuo_nao_atribuido_log", "eventos_b3_dias", "fatores_yahoo_dias",
                    "cotahist_dias", "ruido_gap_mediana", "ruido_gap_p95", "ruido_retorno_p95", "ruido_retorno_p99", "ruido_retorno_pregoes", "teste_a", "teste_b",
                    "teste_c", "decisao", "decisao_leitura_estrita", "decisao_verificacao", "decisao_final", "evidencia", "correcao_aplicavel",
                    "motivo_nao_aplicavel", "provider_symbol", "b3_symbol", "technical_available", "entry_price_source", "yahoo_entry_adjusted",
                    "yahoo_exit_adjusted", "b3_entry_adjusted", "b3_exit_adjusted", "b3_entry_volume", "b3_exit_volume", "b3_entry_segment", "b3_exit_segment"])
    table = table.select(order).sort("grupo", "ticker", "formation_date")
    table.write_csv(O / "divergencias_yahoo_b3.csv")
    pl.DataFrame(terms, infer_schema_length=None).write_csv(O / "divergencias_termos.csv")
    # Corrections in the formation's schema, checked with the formation's own functions.
    corr = table.filter(pl.col("correcao_aplicavel")).select(
        "company_id", "formation_date", "entry", "exit", pl.col("b3_entry_adjusted").alias("entry_adjusted"), pl.col("b3_exit_adjusted").alias("exit_adjusted"),
        pl.col("b3_entry_volume").cast(pl.Int64).alias("entry_volume"), pl.col("b3_exit_volume").cast(pl.Int64).alias("exit_volume"),
        pl.col("b3_entry_segment").cast(pl.Int64).alias("entry_segment"), pl.col("b3_exit_segment").cast(pl.Int64).alias("exit_segment"),
        (pl.col("evidencia") + pl.lit(" Decisão final por consenso: a verificação independente (verificacao_independente.csv) também decide "
                                      "corrigir_para_b3.")).alias("evidence"),
        (pl.col("b3_exit_adjusted") / pl.col("b3_entry_adjusted") - 1).alias("return"), "provider_symbol")
    if corr.columns[:len(CORRECTION_INPUT)] != CORRECTION_INPUT:
        raise ValueError("colunas das correções fora da ordem da formação")
    corr.write_parquet(O / "correcoes.parquet")
    returns = pl.read_parquet(FORMATION / "retornos_formacao.parquet")
    loaded = load_return_corrections(O / "correcoes.parquet")
    applied = apply_return_corrections(returns, loaded, {"snapshot": "data/audits/revisao_v9_20261003/retornos/correcoes.parquet", "chart_sha256": "-"})
    check = applied.join(table.select(KEY + ["b3_return", "yahoo_return", "correcao_aplicavel"]), on=KEY, how="left")
    hit = check.filter(pl.col("return_correction").is_not_null())
    untouched = check.filter(pl.col("return_correction").is_null()).join(returns.select(KEY + [pl.col("return_yahoo_adj").alias("_before")]), on=KEY)
    verification = {
        "linhas_corrigidas": hit.height, "linhas_na_tabela": corr.height,
        "corrigidas_iguais_ao_retorno_b3": bool((hit["return_yahoo_adj"] - hit["b3_return"]).abs().max() <= 1e-12) if hit.height else True,
        "originais_iguais_ao_yahoo": bool((hit["return_original"] - hit["yahoo_return"]).abs().max() <= 1e-15) if hit.height else True,
        "demais_linhas_inalteradas": bool(untouched.select(((pl.col("return_yahoo_adj") == pl.col("_before")) | (pl.col("return_yahoo_adj").is_null() & pl.col("_before").is_null())).all()).item()),
        "fonte_das_corrigidas": hit["entry_price_source"].unique().to_list(),
        "corrigidas_com_status_observed": bool((hit["return_status"] == "observed").all()),
        "corrigidas_negociadas_nas_pontas": bool((hit["entry_traded"] & hit["exit_traded"]).all()),
        "status_original_das_corrigidas": dict(hit.join(returns.select(KEY + [pl.col("return_status").alias("_status")]), on=KEY)
                                               .group_by("_status").len().sort("_status").iter_rows())}
    if not (verification["linhas_corrigidas"] == corr.height and verification["corrigidas_iguais_ao_retorno_b3"] and verification["originais_iguais_ao_yahoo"]
            and verification["demais_linhas_inalteradas"] and verification["corrigidas_com_status_observed"]
            and verification["corrigidas_negociadas_nas_pontas"]):
        raise ValueError("correções reprovadas na conferência: " + json.dumps(verification, default=str))
    # v8: the 29 windows of the v8 base above 5 pp, with their Yahoo return in formation v8.
    v8_rows = table.filter(pl.col("na_base_v8"))
    v8_returns = pl.read_parquet(V8_RETURNS, columns=KEY + ["return_yahoo_adj"]).rename({"return_yahoo_adj": "_v8"})
    same_v8 = v8_rows.join(v8_returns, on=KEY, how="left").select(((pl.col("_v8") - pl.col("yahoo_return")).abs() <= 1e-15).all()).item()
    lines = []
    for r in v8_rows.sort("ticker", "formation_date").iter_rows(named=True):
        category, note = EXPECTED.get((r["ticker"], str(r["formation_date"])), ("erro_yahoo_provavel", "inferido por exclusão"))
        expected = EXPECTED_DECISION[category]
        agrees = expected == r["decisao"]
        failing = [t for t in terms if t["company_id"] == r["company_id"] and t["formation_date"] == r["formation_date"]
                   and t["veredito"] != {"corrigir_para_b3": "b3", "yahoo_confirmado": "yahoo"}.get(expected)]
        lines.append({"ticker": r["ticker"], "formation_date": str(r["formation_date"]), "company_id": r["company_id"], "diff_pp": round(r["diff_pp"], 3),
                      "atribuicao_v8": category, "nota_v8": note, "decisao_esperada": expected, "decisao_nova": r["decisao"], "concorda": agrees,
                      "teste_b": r["teste_b"], "teste_c": r["teste_c"], "decisao_leitura_estrita": r["decisao_leitura_estrita"],
                      "decisao_verificacao": r["decisao_verificacao"], "decisao_final": r["decisao_final"], "concorda_decisao_final": expected == r["decisao_final"],
                      "correcao_aplicavel": r["correcao_aplicavel"],
                      **({} if agrees else {"motivo": " | ".join(f"{t['dia']} ({t['componente']}): apoio {t['apoio']}, movimento bruto a favor de "
                                                                 f"{t['teste_bruto']}; {t['teste_texto']}" for t in failing) or r["evidencia"],
                                            "explicacao": r["evidencia"]})})
    one_to_five = comp.filter(pl.col("faixa") == "1_a_5pp")
    summary = {
        "janelas_yahoo_com_retorno": comp.height,
        "janelas_por_situacao_b3": comp.group_by("grupo", "situacao_b3").len().sort("grupo", "situacao_b3").to_dicts(),
        "janelas_comparaveis_por_faixa": comp.filter(pl.col("faixa").is_not_null()).group_by("grupo", "faixa").len().sort("grupo", "faixa").to_dicts(),
        "acima_5pp_por_decisao": table.group_by("grupo", "decisao").len().sort("grupo", "decisao").to_dicts(),
        "acima_5pp_por_decisao_leitura_estrita": table.group_by("grupo", "decisao_leitura_estrita").len().sort("grupo", "decisao_leitura_estrita").to_dicts(),
        "acima_5pp_por_decisao_verificacao": table.group_by("grupo", "decisao_verificacao").len().sort("grupo", "decisao_verificacao").to_dicts(),
        "acima_5pp_por_decisao_final": table.group_by("grupo", "decisao_final").len().sort("grupo", "decisao_final").to_dicts(),
        "acima_5pp_decisao_x_verificacao": table.group_by("decisao", "decisao_verificacao", "decisao_final").len()
        .sort("decisao", "decisao_verificacao").to_dicts(),
        "divergencias_diagnostico_verificacao": table.filter(pl.col("decisao") != pl.col("decisao_verificacao")).select(
            "ticker", "formation_date", "company_id", "grupo", "decisao", "decisao_verificacao", "decisao_final").sort("ticker", "formation_date").to_dicts(),
        "acima_5pp_por_decisao_final_e_status_primeira_passada": table.group_by("grupo", "return_status", "decisao_final").len()
        .sort("grupo", "return_status", "decisao_final").to_dicts(),
        "correcoes": corr.height, "correcoes_por_grupo": table.filter(pl.col("correcao_aplicavel")).group_by("grupo").len().sort("grupo").to_dicts(),
        "correcoes_janelas": table.filter(pl.col("correcao_aplicavel")).select(
            "ticker", "formation_date", "company_id", "grupo", "return_status", "yahoo_return", "b3_return", "diff_pp").sort("grupo", "ticker", "formation_date").to_dicts(),
        "corrigir_nao_aplicavel": table.filter((pl.col("decisao_final") == "corrigir_para_b3") & ~pl.col("correcao_aplicavel")).select(
            KEY + ["ticker", "motivo_nao_aplicavel"]).to_dicts(),
        "divergencia_1_5pp_por_ano": one_to_five.group_by(pl.col("formation_date").dt.year().alias("ano"), "grupo").len().sort("ano", "grupo").to_dicts(),
        "divergencia_1_5pp_total": one_to_five.group_by("grupo").len().sort("grupo").to_dicts(),
        "divergencia_1_5pp_observadas": one_to_five.filter(pl.col("return_status") == "observed").height,
        "v8_29": {"n": len(lines), "retorno_yahoo_igual_ao_da_formacao_v8": bool(same_v8),
                  "concordam": sum(x["concorda"] for x in lines),
                  "concordam_na_leitura_estrita": sum(x["decisao_esperada"] == x["decisao_leitura_estrita"] for x in lines),
                  "concordam_decisao_final": sum(x["concorda_decisao_final"] for x in lines),
                  "por_atribuicao_e_decisao": pl.DataFrame(lines).group_by("atribuicao_v8", "decisao_nova").len().sort("atribuicao_v8", "decisao_nova").to_dicts(),
                  "por_atribuicao_e_decisao_final": pl.DataFrame(lines).group_by("atribuicao_v8", "decisao_final").len().sort("atribuicao_v8", "decisao_final").to_dicts(),
                  "janelas": lines},
        "acima_5pp_fora_da_v8": table.filter(~pl.col("na_base_v8")).select(KEY + ["ticker", "grupo", "return_status", "diff_pp", "decisao",
                                                                                  "decisao_verificacao", "decisao_final"]).to_dicts(),
        "conferencia_das_correcoes": verification,
        "regra_consenso": ("decisao_final = corrigir_para_b3 só quando a decisão mecânica (decisao) e a verificação independente (decisao_verificacao, "
                           "verificacao_independente.csv) dizem corrigir_para_b3; yahoo_confirmado só quando as duas dizem yahoo_confirmado; "
                           "divergente_inconclusivo nos demais casos. correcoes.parquet só tem decisao_final corrigir_para_b3 que passa as "
                           "conferências da formação (sem exigir volume do Yahoo nas pontas)."),
        "regra": {"limiar_pp": THRESHOLD * 100, "concordante_pp": CONCORDANT * 100, "termos_max": MAX_TERMS, "residuo_max_log": RESIDUAL_ABS,
                  "residuo_max_fracao": RESIDUAL_SHARE, "ruido_gap_minimo": GAP_FLOOR, "tolerancia_parcelas": MATCH_TOLERANCE,
                  "omitido_se_yahoo_abaixo_de_fracao_da_b3": OMITTED_SHARE,
                  "ruido_retorno": "p95 e p99 de |retorno anormal| (série B3 menos Ibovespa) em 250 pregões até a saída, sem dias com evento",
                  "teste_bruto_dia_com_evento": "a favor de uma fonte se |resíduo dela| <= p99 e |resíduo da outra| - |resíduo dela| > p95",
                  "teste_bruto_leitura_estrita": "|resíduo dela| <= p95 < |resíduo da outra| (sensibilidade, decisao_leitura_estrita)",
                  "teste_bruto_barra": "|diferença do movimento bruto Yahoo x COTAHIST| > max(p95 de |diferença diária| nos demais dias, 0,5%)"}}
    (O / "resumo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    inputs = [FORMATION / f for f in ["retornos_formacao.parquet", "painel_formacao.parquet", "calendario.parquet"]] + SERIES + BOUND + QUOTES + \
        [e / f for e in EVENTS for f in ["eventos_dinheiro.parquet", "eventos_acoes.parquet"]] + CANDIDATES + [YAHOO, SELECTION, V8_BASE, V8_RETURNS,
                                                                                                         VERIFICATION]
    outputs = [O / f for f in ["janelas_comparadas.parquet", "divergencias_yahoo_b3.csv", "divergencias_termos.csv", "correcoes.parquet", "resumo.json"]]
    manifest = {"executado_em": str(date.today()), "inputs": sha(inputs),
                "code": sha([Path(__file__), Path(__file__).resolve().parents[1] / "comum.py", ROOT / "marketdata/services/b3_total_return.py",
                             ROOT / "marketdata/services/formation_panel.py"]),
                "outputs": sha(outputs)}
    (O / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({k: summary[k] for k in ["janelas_yahoo_com_retorno", "acima_5pp_por_decisao", "acima_5pp_por_decisao_final", "correcoes",
                                              "corrigir_nao_aplicavel", "divergencia_1_5pp_total"]}
                     | {"v8_concordam": summary["v8_29"]["concordam"], "conferencia": verification}, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
