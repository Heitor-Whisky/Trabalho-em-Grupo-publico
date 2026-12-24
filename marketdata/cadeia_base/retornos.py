"""Etapas dos retornos novos da base (fase F, F4, bloqueio B9): as regras de retorno já decididas entram num passo próprio, depois da trava e da
capitalização nova e antes das decisões.

A cadeia da base só troca o painel. As decisões do pesquisador sobre o retorno mudam ``inputs.return_corrections`` da formação, e a trava as reprovaria:
- B1 de 08/12/2026 e E1 de 13/12/2026: a janela em que a ação sai da bolsa entra com o valor documentado que o acionista recebeu, pelo registro
  versionado/live/deslistagem (``return_rules.delisting_corrections``). Uma linha do registro substitui a suspensão antiga da mesma janela; qualquer outra
  correção já existente na janela para a etapa.
- 24/12/2026, "B3 sempre que a série for completa" (antes, B3 e B4 de 08/12/2026, só com diferença acima de 1 p.p. ou provento acima de 5% do preço): toda
  janela do Yahoo passa ao retorno da B3 quando a série está completa (``return_rules.b3_window_corrections``). A que a B3 não precifica fica no Yahoo; com
  diferença ou provento desse tamanho, leva a marca ``retorno_yahoo_sem_serie_b3``.
- B4 nas janelas que já estavam na B3 (bloqueio B10, 23/12/2026): a corrigida pela série da B3, ou com preço direto dela, cujo retorno difere mais de
  0,1 p.p. do que a série canônica dá é refeita por ela (``redone``), com o retorno anterior na evidência.
- E10 da v11 nas janelas com direito de subscrição que a tabela herdada não tinha (24/12/2026): a série da B3 quebra no dia ex, e a janela entra pela tabela
  ``direitos`` (``return_rules.rights_corrections``), com o valor do direito somado, ou suspensa. A mesma janela no registro das saídas, ou já corrigida com
  outro valor, para a etapa.
As séries da B3 têm de estar na fórmula do dia-ex decidida em B4, (P + D) / P anterior: a etapa confere cada dia-ex. Também têm de trazer as parcelas iguais
que a tabela ``parcelas`` manda somar (cartão de 23/12/2026): a série montada sem ela para a etapa.

1. ``configurar-retornos``: monta as correções das formações A e B (as que a configuração aprovada já lia mais as das regras) e as configurações, em que só
   mudam ``inputs.return_corrections`` e a saída.
2. ``formation`` (o motor), A e B.
3. ``conferir-formacao-retornos``: as colunas do retorno só mudam nas janelas corrigidas, e com o valor da correção; momento e betas, só em formação
   posterior da companhia, ou de quem a sucede, a uma janela cuja correção chega aos sinais (``signal_windows``); todo o resto é igual. Aprovada, grava a
   marca, os alertas de janela com o rótulo novo (``relabel_alerts``) e uma linha para toda janela com retorno (``complete_alerts``), e a configuração da base.
4. ``prepare-estimation`` (o motor).
5. ``conferir-retornos``: contra a base de que o passo partiu, uma linha só entra na amostra ou sai dela se a janela dela foi corrigida e só por passo de
   retorno; uma célula só muda se a célula da formação de que ela vem mudou; a winsorização é recalculada pelos limites gravados, e um limite só muda em
   data com linha que entrou ou saiu, ou em que mudou uma célula de que a variável dele vem.

O mercado estendido entra antes, em passo próprio (``mercado``). As séries refeitas (``supplementary_prices`` e ``signal_reference_series`` na fórmula nova)
não entram aqui: mudam por outra causa.
O que a regra não alcança para ``configurar-retornos`` até ser declarado (revisão do PR 155): a janela livre do Yahoo que a B3 não compara, com a causa
(``sem_comparacao``), e a janela que já está na B3 e que a série canônica não deixa refazer, também com a causa (``formula_antiga``). As listas ficam em retornos/janelas_{sem_comparacao,formula_antiga}_{A,B}.csv, gravadas antes da parada.

Liga-se com ``retornos_novos`` na configuração da cadeia: {"registro": <csv>, "series_b3": [<parquet>, ...], "declaracao": <json>,
"parcelas": <versionado/live/parcelas_b3/parcelas_iguais.csv>}, e, se for o caso, "direitos": <versionado/live/direitos_subscricao/direitos_subscricao.csv>. A declaração
é um arquivo à parte, {"sem_comparacao": {<causa>: n}, "formula_antiga": {<causa>: n}, "simbolos_sem_serie": [<símbolo>, ...]} da formação B: a contagem só se conhece nesta etapa, e mudar a
configuração da cadeia derrubaria os recibos das etapas anteriores. O arquivo pode faltar se não há o que declarar. A pasta <staging>/base_retornos tem o
formato do staging de uma cadeia (formacao/, camadas/, base/).
"""
import json
import shutil
from pathlib import Path

import polars as pl

from marketdata.cadeia_base import capitalizacao, mercado
from marketdata.cadeia_base.comum import (CARRIED_MARKS, FORMATION_FILES, KEY, LAYER_OUTPUTS, PANEL_TABLE, absolute, approved, assert_writable, exact_differs, guard_published,
                                          identity, key, lookup, modules, read_json, rel, sha, write_json)

IDENTITY = ("comum", "config", "capitalizacao", "mercado", "retornos")
BASE_IDENTITY = (*IDENTITY, "decisoes", "mapa_colunas")
FIELDS = ("registro", "series_b3", "declaracao", "parcelas")
RIGHTS = "direitos"  # opcional: sem ele, as janelas com direito de subscrição ficam no Yahoo, com a marca se divergem
DECLARED_FIELDS = ("sem_comparacao", "formula_antiga")
SYMBOLS = "simbolos_sem_serie"  # a contagem não vê um símbolo que sai e outro que entra
FORMULA_LIMIT = 0.001  # 0,1 p.p.
(MARK,) = CARRIED_MARKS  # retorno_yahoo_sem_serie_b3
CORRECTIONS_FILE = "correcoes_retorno.parquet"
REPLACED = "a base anterior suspendia esta janela: "
BEFORE = "correção anterior: "
LAST_TRADE_PCT = [-100]  # o cenário da saída sem valor documentado (B1)
TOLERANCE = 1e-9
B3_SOURCED = "b3_sourced_return"  # o código de exclusão do cenário sem os papéis que só têm série na B3 (sem_retornos_b3)
# colunas da formação que uma correção muda na própria janela
RETURN_COLUMNS = frozenset(
    [n + "_3m" for n in ("return_yahoo_adj", "entry_adjusted", "exit_adjusted", "technical_available", "entry_traded", "exit_traded", "return_status",
                         "entry_price_source", "excess_return", "excess_rf_return", "return_original", "entry_adjusted_original", "exit_adjusted_original",
                         "return_correction", "return_correction_evidence", "return_correction_type", "return_suspension", "return_to_last_trade",
                         "last_trade_date", "ret_capm", "ret_ff3", "factor_status")]
    + [f"alt_{n}_3m" for n in ("return_yahoo_adj", "return_status", "technical_available", "entry_traded", "exit_traded", "entry_adjusted", "exit_adjusted",
                               "excess_return")])
# colunas que leem a janela corrigida numa formação posterior
SIGNAL_COLUMNS = frozenset(["mom_12_1", "mom_start_date", "mom_end_date", "beta_capm", "beta_ff3_mkt", "beta_ff3_smb", "beta_ff3_hml", "beta_months", "mom_adjustment",
                            "beta_months_replaced", "beta_months_excluded", "signal_adjusted", "mom_12_1_compound", "mom_compound_mark", "ret_capm_3m", "ret_ff3_3m",
                            "factor_status_3m"])
MOMENTUM_COLUMNS = frozenset(["mom_12_1", "mom_start_date", "mom_end_date", "mom_adjustment", "mom_12_1_compound", "mom_compound_mark"])
MOMENTUM_MONTHS = 12
DERIVED_FILES = (PANEL_TABLE, "retornos_formacao.parquet", "correcoes_retorno.csv", "por_data.csv", "selecao_instrumentos.csv", "manifest.json")
MANIFEST_FIELDS = ("config.inputs.return_corrections", "config.output", "return_status", "selected_rows_by_price_source", "observed_returns_by_price_source",
                   "return_corrections_applied", "return_corrections_by_type", "market_signals.filled", "market_signals.factor_status_3m")
RETURN_STEPS = frozenset(["return_suspended", "instrument_or_return_unavailable", "invalid_prices_or_dates", "endpoint_not_observed", "b3_endpoint_not_observed"])
ELIGIBILITY = ("exclusion_reasons", "primary_exclusion", "included_main")
# colunas que o preparo calcula do retorno e o mapa de colunas liga só a si mesmas (preparation/frame.py, estimation_preparation.py)
DERIVED_SOURCES = {"return_available": ["return_yahoo_adj_3m", "technical_available_3m"], "horizon_state": ["return_yahoo_adj_3m", "technical_available_3m"],
                   "return_extreme_review": ["return_yahoo_adj_3m"],
                   "return_source": ["return_yahoo_adj_3m", "entry_price_source_3m"]}  # a fonte muda mesmo quando a B3 dá o retorno do Yahoo
EVENT_COLUMNS = ("restituicao_capital_na_janela", "marca_x_sem_fator_na_janela", "situacao_especial_na_janela", "dias_situacao_especial", "bdi58_na_janela")
UNMEASURED = "subscricao_banda_maior_1pp"  # o direito que não dá para medir (return_rules.rights_alerts)
LABEL_COLUMNS = ("return_cross_check", "janela_com_alerta", "provento_repetido_estado")  # o que muda com o rótulo da segunda fonte de uma janela
COMPANY_COUNTS = ("company_rows_main", "company_rows_common")


def ligada(c) -> dict:
    """{"registro": caminho, "series_b3": [caminhos], "declaracao": caminho, "parcelas": caminho}, com "direitos": caminho se a
    configuração o traz, ou {} sem ``retornos_novos`` na configuração da cadeia."""
    raw = c.raw.get("retornos_novos")
    if raw is None:
        return {}
    ok = isinstance(raw, dict) and set(raw) - {RIGHTS} == set(FIELDS) and all(isinstance(v, str) and v for k, v in raw.items() if k != "series_b3")
    series = raw.get("series_b3") if ok else None
    if not isinstance(series, list) or not series or not all(isinstance(p, str) and p for p in series):
        raise SystemExit(f"retornos_novos pede exatamente {list(FIELDS)}: o registro, a declaração e a tabela das parcelas (caminhos) e a lista das séries da B3; {RIGHTS} (caminho) é opcional")
    return {"registro": c.path(raw["registro"]), "series_b3": [c.path(p) for p in series], "declaracao": c.path(raw["declaracao"]),
            "parcelas": c.path(raw["parcelas"])} | ({RIGHTS: c.path(raw[RIGHTS])} if RIGHTS in raw else {})


def folder(c) -> Path:
    return c.BASE_STAGING / "base_retornos"


def base_folder(c) -> Path:
    return folder(c) / "base"


def origin(c) -> dict:
    """De onde o passo parte: o mercado estendido, a capitalização nova ou a cadeia que a trava aprovou, o último ligado e conferido."""
    return mercado.result(c)


def _keyed(frame: pl.DataFrame) -> pl.DataFrame:
    return frame.with_columns(pl.col("company_id").cast(pl.String), pl.col("formation_date").cast(pl.String).str.slice(0, 10))


# --- as correções -----------------------------------------------------------------------------------------------------------------------------------

def load_bars(paths, installments: pl.DataFrame) -> pl.DataFrame:
    """As séries da B3 numa tabela só; um símbolo vem de um arquivo só, todo dia com provento está na fórmula decidida em B4, e as parcelas iguais que a tabela
    ``installments`` manda somar estão somadas."""
    from marketdata.services.return_rules import BAR_COLUMNS

    need, frames, owner = [*BAR_COLUMNS, "share_ratio", "company_id", "share_type"], [], {}
    for path in paths:
        missing = sorted(set(need) - set(pl.read_parquet_schema(path)))
        if missing:
            raise SystemExit(f"série da B3 sem {missing}: {path}")
        extra = [n for n in ("source_ticker",) if n in pl.read_parquet_schema(path)]
        f = pl.read_parquet(path, columns=need + extra)
        if f.select(pl.struct("provider_symbol", "date").is_duplicated().any()).item():
            raise SystemExit(f"série da B3 com pregão repetido: {path}")
        for symbol in f["provider_symbol"].unique().sort().to_list():
            if symbol in owner:
                raise SystemExit(f"o símbolo {symbol} está em duas séries da B3: {owner[symbol]} e {path}")
            owner[symbol] = path
        frames.append(f)
    out = pl.concat(frames, how="diagonal_relaxed").sort("provider_symbol", "date")
    bad = ex_days_off_formula(out)
    if bad.height:
        raise SystemExit(f"séries da B3 fora da fórmula do dia-ex (P + D) / P anterior (B4): {bad.height} dias, {bad.head(3).rows()}")
    short = missing_installments(out, installments)
    if short.height:
        raise SystemExit(f"séries da B3 sem as parcelas iguais que a tabela manda somar: {short.height} dias, {short.head(3).rows()}: montar com b3_events(..., installments=)")
    return out


def missing_installments(bars: pl.DataFrame, installments: pl.DataFrame) -> pl.DataFrame:
    """Os dias com parcelas iguais somadas (``conta`` maior que 1, com prova) em que a série paga por ação menos que ``total_data``, todos os proventos da data com:
    comparar só com as parcelas deixaria outro provento do dia cobrir a falta."""
    from marketdata.services.b3_total_return import REPEAT_UNREAD, _date

    due = (installments.filter((pl.col("conta").cast(pl.Int64) > 1) & ~pl.col("prova").is_in(REPEAT_UNREAD))
           .select("company_id", pl.col("typeStock").alias("share_type"), _date("lastDatePriorEx").alias("com_date"), pl.col("total_data").cast(pl.Float64).alias("devido"))
           .group_by("company_id", "share_type", "com_date").agg(pl.col("devido").max()).with_columns((pl.col("com_date") + pl.duration(days=1)).alias("_after")).sort("_after"))
    b = bars.sort("provider_symbol", "date").with_columns(pl.int_range(pl.len()).over("provider_symbol").alias("_bar"))
    keys = b.select("provider_symbol", "company_id", "share_type").unique()
    # the event falls on the first bar after the com date, never on the first bar of the symbol (b3_total_return.bind_events)
    j = keys.join(due, on=["company_id", "share_type"]).sort("_after").join_asof(
        b.select("provider_symbol", "date", "_bar", "cash_per_share").sort("date"), left_on="_after", right_on="date", by="provider_symbol", strategy="forward")
    return (j.filter(pl.col("_bar") > 0).group_by("provider_symbol", "date").agg(pl.col("devido").sum(), pl.col("cash_per_share").first().alias("pago"))
            .filter(~(pl.col("pago") >= pl.col("devido") * (1 - 1e-9)).fill_null(False)).select("provider_symbol", "date", "devido", "pago").sort("provider_symbol", "date"))


def ex_days_off_formula(bars: pl.DataFrame, formula: str = "canonical") -> pl.DataFrame:
    """Os dias com provento, no mesmo segmento do pregão anterior, em que o retorno da série não é o da fórmula (canônica: (P × razão + D) / P anterior)."""
    from marketdata.services.b3_total_return import gross_return

    before = lambda n: pl.col(n).shift(1).over("provider_symbol")
    x = bars.sort("provider_symbol", "date").with_columns(before("close").alias("_p"), before("adjusted_close").alias("_a"), before("adjustment_segment").alias("_s"))
    x = x.filter((pl.col("cash_per_share") > 0) & (pl.col("_s") == pl.col("adjustment_segment")))
    expected = gross_return(pl.col("_p"), formula)
    return x.filter(~((pl.col("adjusted_close") / pl.col("_a") - expected).abs() <= 1e-6 * expected).fill_null(False)).select("provider_symbol", "date")


def redone(measured: pl.DataFrame, previous: pl.DataFrame, bars: pl.DataFrame) -> pl.DataFrame:
    """As correções ``b3_series`` das janelas de ``measured`` (já na B3, medidas na série canônica) pela fórmula decidida em B4. O retorno que a janela tinha
    e a evidência da correção que ela já levava ficam na evidência, com os dias-ex: é por eles que ``market_signals`` sabe se o evento cai no período do
    momento. A data da decisão vai só com o mês, para não ser lida como dia-ex."""
    from marketdata.services.return_rules import CORRECTION_COLUMNS

    days = (measured.select(*KEY, "b3_symbol", "entry", "exit").join(bars.filter(pl.col("cash_per_share") > 0).select("provider_symbol", "date"),
                                                                     left_on="b3_symbol", right_on="provider_symbol", how="inner")
            .filter((pl.col("date") > pl.col("entry")) & (pl.col("date") <= pl.col("exit"))).sort("date")
            .group_by(KEY, maintain_order=True).agg(pl.col("date").cast(pl.String).str.join(", ").alias("_dias")))
    text = pl.format("Decisão B4 de dez/2026: dia-ex por (P + D) / P anterior, série B3 {} completa na janela; dias-ex {}; retorno anterior {}, refeito {}",
                     "b3_symbol", pl.col("_dias").fill_null("nenhum"), pl.col("return_yahoo_adj").round(6).cast(pl.String), pl.col("return_b3").round(6).cast(pl.String))
    old = previous.select(*KEY, pl.col("evidence").cast(pl.String).alias("_antes"))
    return (measured.join(old, on=KEY, how="left").join(days, on=KEY, how="left").with_columns(
        pl.concat_str(text, pl.lit("; " + BEFORE), "_antes", ignore_nulls=False).fill_null(text).alias("evidence"),
        pl.col("return_b3").alias("return"), pl.lit("b3_series").alias("correction_type")).select(CORRECTION_COLUMNS).sort(KEY))


def build(windows: pl.DataFrame, previous: pl.DataFrame, registry: pl.DataFrame, bars: pl.DataFrame, partial: bool = False,
          rights: pl.DataFrame = None) -> dict:
    """{"tabela": as correções novas inteiras, "delta": as acrescentadas ou trocadas, "yahoo": as que ficam no Yahoo sem série da B3, "sem_janela": as do
    registro sem janela (só com ``partial``), "substituidas": as suspensões que o registro troca, com o motivo antigo, "refeitas": as que já
    estavam na B3 e passam à fórmula decidida do dia-ex, "sem_comparacao" e "formula_antiga": as janelas que as regras não alcançam}. ``rights``: a tabela dos direitos de subscrição, ou None. ``windows``: retornos_formacao da formação de que o passo parte."""
    from marketdata.services.return_rules import KEPT_COLUMNS, RIGHTS_ALERT, b3_window_corrections, b3_window_states, delisting_corrections, rights_corrections

    w = windows.filter(pl.col("horizon_months") == 3) if "horizon_months" in windows.columns else windows
    day = lambda f: f.with_columns(pl.col("formation_date").cast(pl.String).str.slice(0, 10).str.to_date())
    w, previous, registry = day(w), day(previous), day(registry)
    lost = registry.join(w.filter(pl.col("entry").is_not_null()).select(KEY), on=KEY, how="anti")
    if lost.height and not partial:
        raise SystemExit(f"saída do registro sem janela na formação: {lost.select(KEY).head(5).rows()}")
    registry = registry.join(lost.select(KEY), on=KEY, how="anti")
    exits = delisting_corrections(registry, w, bars)
    done = applied(exits, previous)  # a base anterior já leva esta saída, com o mesmo valor (a cadeia seguinte lê o mesmo registro)
    exits = exits.join(done, on=KEY, how="anti")
    clash = previous.join(exits.select(KEY), on=KEY, how="semi").filter(pl.col("correction_type") != "suspend")
    if clash.height:
        raise SystemExit(f"saída do registro numa janela que já tem correção com outro valor: {clash.select(*KEY, 'correction_type').rows()}")
    # the reason of the suspension the registry replaces stays in the evidence: whoever leaves these windows out can still find them
    replaced = (exits.join(previous.select(*KEY, pl.col("evidence").alias("motivo_antigo")), on=KEY, how="inner").filter(pl.col("correction_type") != "suspend")
                .select(*KEY, "correction_type", "return", "motivo_antigo").sort(KEY))
    exits = exits.join(replaced.select(*KEY, "motivo_antigo"), on=KEY, how="left").with_columns(
        pl.concat_str("evidence", pl.lit("; "), pl.lit(REPLACED), "motivo_antigo", ignore_nulls=False).fill_null(pl.col("evidence")).alias("evidence")).drop("motivo_antigo").sort(KEY)
    # a linha que só alerta não corrige: a janela segue a regra das outras (conferir_formacao liga o alerta)
    rights = day(rights.filter(pl.col("decisao") != RIGHTS_ALERT)) if rights is not None else registry.select(KEY).clear()
    both = rights.join(registry.select(KEY), on=KEY, how="semi")
    if both.height:
        raise SystemExit(f"a mesma janela no registro da saída da bolsa e na tabela dos direitos de subscrição: {both.select(KEY).rows()}")
    away = rights.join(w.filter(pl.col("entry").is_not_null()).select(KEY), on=KEY, how="anti")
    if away.height and not partial:
        raise SystemExit(f"direito de subscrição sem janela na formação: {away.select(KEY).head(5).rows()}")
    rights = rights.join(away.select(KEY), on=KEY, how="anti")
    if rights.height:
        # a janela já corrigida mostra o retorno da correção, e a regra se mede contra o do provedor
        provider = w.with_columns(pl.coalesce("return_original", "return_yahoo_adj").alias("return_yahoo_adj")) if "return_original" in w.columns else w
        righted = rights_corrections(rights, provider, bars)
        righted = righted.join(applied(righted, previous), on=KEY, how="anti")
        if (clash := previous.join(righted.select(KEY), on=KEY, how="semi")).height:
            raise SystemExit(f"direito de subscrição numa janela que já tem correção com outro valor: {clash.select(*KEY, 'correction_type').rows()}")
        exits = pl.concat([exits, righted], how="diagonal_relaxed").sort(KEY)
    free = w.join(previous.select(KEY), on=KEY, how="anti").join(registry.select(KEY), on=KEY, how="anti").join(rights.select(KEY), on=KEY, how="anti")
    free = free.drop("correction_type", strict=False)
    moved, kept = b3_window_corrections(free, bars)
    measured = lambda f: b3_window_states(f.filter(pl.col("return_yahoo_adj").is_not_null()).select(*KEY, "provider_symbol", "entry", "exit", "return_yahoo_adj"), bars)
    unmatched = measured(free.filter(pl.col("provider_symbol").str.ends_with(".SA"))).filter(pl.col("situacao_b3").is_not_null()).rename({"situacao_b3": "causa"})
    on_b3 = pl.concat([free.filter(pl.col("provider_symbol").str.ends_with(".B3")).with_columns(pl.lit("preco_direto_b3").alias("grupo")),
                       w.join(previous.filter(pl.col("correction_type") == "b3_series").select(KEY), on=KEY, how="semi").with_columns(pl.lit("b3_series").alias("grupo"))],
                      how="diagonal_relaxed")
    apart = ((pl.col("return_b3") - pl.col("return_yahoo_adj")).abs() > FORMULA_LIMIT).fill_null(False)
    read = pl.col("situacao_b3").is_null()
    on_b3 = measured(on_b3).join(on_b3.select(*KEY, "grupo"), on=KEY, how="left")
    again = redone(on_b3.filter(read & apart), previous, bars)
    # without volume at an end the return is still read: the window is listed only when it differs, because the correction needs the volume
    old_formula = on_b3.filter(~read & ((pl.col("situacao_b3") != "sem_volume_b3") | apart)).with_columns(
        pl.concat_str(pl.lit("sem_conta_"), "situacao_b3").alias("causa"))
    listed = [n for n in KEPT_COLUMNS if n not in ("motivo", "situacao_b3")]
    if previous.schema.get("provider_symbol") is None:
        raise SystemExit("as correções de retorno anteriores não têm provider_symbol")
    delta = pl.concat([exits, moved, again], how="diagonal_relaxed").sort(KEY)
    stays = previous.join(delta.select(KEY), on=KEY, how="anti")
    return {"tabela": pl.concat([stays, delta], how="diagonal_relaxed").sort(KEY), "delta": delta, "yahoo": kept, "sem_janela": lost, "substituidas": replaced,
            "refeitas": again, "sem_comparacao": unmatched.select(*listed, "causa").sort(KEY), "formula_antiga": old_formula.select(*listed, "grupo", "causa").sort(KEY)}


def applied(exits: pl.DataFrame, previous: pl.DataFrame) -> pl.DataFrame:
    """As janelas (KEY) em que a correção do registro já é a da tabela anterior: mesmo tipo, mesmas pontas e mesmos valores; na suspensão, a mesma evidência."""
    if exits.is_empty():
        return exits.select(KEY)
    j = exits.join(previous, on=KEY, how="inner", suffix="_b")
    close = lambda n: ((pl.col(n) - pl.col(n + "_b")).abs() <= TOLERANCE * pl.col(n).abs()).fill_null(False)
    value = pl.when(pl.col("correction_type") == "suspend").then(pl.col("evidence").eq_missing(pl.col("evidence_b"))).otherwise(close("entry_adjusted") & close("exit_adjusted"))
    return j.filter((pl.col("correction_type") == pl.col("correction_type_b")) & (pl.col("entry") == pl.col("entry_b")) & (pl.col("exit") == pl.col("exit_b")) & value).select(KEY)


def remark(marks: pl.DataFrame, kept: pl.DataFrame, corrected: pl.DataFrame) -> tuple:
    """(marcas com MARK só nas janelas ``kept``, as linhas em que ela mudou). A marca que a base anterior já trazia só sai de janela que este passo corrigiu:
    de outra, seria uma janela que a regra deixou de ver."""
    old = marks.filter(pl.col(MARK) == "true").select(KEY) if MARK in marks.columns else None
    out = marks.drop(MARK, strict=False).join(kept.select(*KEY, pl.lit("true").alias(MARK)), on=KEY, how="left", maintain_order="left").with_columns(pl.col(MARK).fill_null("false"))
    if (marked := out.filter(pl.col(MARK) == "true").height) != kept.height:
        raise SystemExit(f"{kept.height} janelas ficam no Yahoo, mas a tabela de marcas só tem {marked} delas")
    if old is None:
        return out, marks.select(KEY).clear()  # a coluna é nova: a conferência a aceita inteira
    gone, came = old.join(kept, on=KEY, how="anti"), kept.select(KEY).join(old, on=KEY, how="anti")
    lost = gone.join(corrected, on=KEY, how="anti")
    if lost.height:
        raise SystemExit(f"{lost.height} janelas perdem {MARK} sem correção neste passo: {lost.head(5).rows()}")
    return out, pl.concat([gone, came])


def alert_bars(paths, symbols) -> pl.DataFrame:
    """As barras das séries da B3 que o rótulo da segunda fonte e os alertas da janela leem (``return_crosscheck.classify``)."""
    from marketdata.services.return_crosscheck import BAR_COLUMNS

    need = [*BAR_COLUMNS, "bdi_code"]
    for path in paths:
        if missing := sorted(set(need) - set(pl.read_parquet_schema(path))):
            raise SystemExit(f"série da B3 sem {missing}, que os alertas da janela leem: {path}")
    return pl.concat([pl.scan_parquet(p).select(need).filter(pl.col("provider_symbol").is_in(sorted(symbols))).collect() for p in paths])


def complete_alerts(alerts: pl.DataFrame, returns: pl.DataFrame, corrections: pl.DataFrame, paths) -> tuple:
    """(alertas com uma linha para cada janela com retorno e as marcas de evento de hoje, as linhas acrescentadas, as células (KEY, ``coluna``) refeitas nas que já
    existiam). A tabela da base anterior só tem as janelas da amostra dela: a que faltava ficava sem rótulo da segunda fonte e, na junção, sem alerta nenhum, como
    se tivesse sido conferida. A linha nova sai da regra das outras (``return_crosscheck.classify``), com a série canônica do papel no lugar dos pregões da
    COTAHIST. Nas janelas que já tinham linha, a mesma regra refaz as marcas de evento (``EVENT_COLUMNS``), que descreviam a série antiga; o rótulo delas fica,
    porque pode vir de decisão. ``corrections``: toda correção que a formação leu."""
    from marketdata.services.return_crosscheck import LABEL, classify, windows
    from marketdata.utils.identifiers import b3_symbol_expr

    dated = lambda f: _keyed(f).with_columns(pl.col("formation_date").str.to_date())
    w = windows(dated(returns), dated(corrections)).with_columns(pl.coalesce(b3_symbol_expr(), "provider_symbol").alias("_b3")).sort(KEY)
    fresh = w.join(dated(alerts), on=KEY, how="anti")
    loose = fresh.filter(pl.col("correction_type").is_not_null() & ~pl.col("correction_type").is_in(list(LABEL)))
    if loose.height:
        raise SystemExit(f"janela com retorno e correção sem rótulo previsto: {loose.select(*KEY, 'correction_type').head(5).rows()}")
    bars = {k: f for (k,), f in alert_bars(paths, w["_b3"].unique().to_list()).partition_by("provider_symbol", as_dict=True).items()}
    empty, parts = alert_bars(paths, []), []
    for (symbol,), group in w.partition_by("_b3", as_dict=True).items():
        own = bars.get(symbol, empty)
        # os pregões são os da série do papel, que já emenda os códigos antigos: a linhagem de códigos não se aplica
        names = group.select(*KEY, pl.col("_b3").alias("ticker"), pl.lit(None, pl.String).alias("predecessor_ticker"))
        days = own.select(pl.col("provider_symbol").alias("ticker"), pl.col("date").cast(pl.String), "bdi_code")
        parts.append(classify(group.drop("_b3"), names, own, days))
    if not parts:
        return alerts, alerts.clear(), pl.DataFrame(schema={k: pl.String for k in (*KEY, "coluna")})
    today = pl.concat(parts)
    only_b3 = fresh.filter(pl.col("provider_symbol").str.ends_with(".B3") & (pl.col("correction_type") == "b3_series")).select(*KEY, pl.lit("somente_b3").alias("_so"))
    rows = today.join(fresh.select(KEY), on=KEY, how="semi").join(only_b3, on=KEY, how="left").sort(KEY)
    rows = rows.with_columns(pl.coalesce("_so", "return_cross_check").alias("return_cross_check")).drop("_so")
    # uma coluna da tabela que a regra não calcula vem de decisão por janela: a janela nova não tem nenhuma
    extra = [pl.lit(False if t == pl.Boolean else None, t).alias(n) for n, t in alerts.schema.items() if n not in rows.columns]
    rows = rows.with_columns(extra).select(alerts.columns)
    if alerts.schema["formation_date"] == pl.String:
        rows = rows.with_columns(pl.col("formation_date").cast(pl.String))
    names = [n for n in EVENT_COLUMNS if n in alerts.columns]
    j = _keyed(alerts).select(KEY).join(_keyed(today).select(*KEY, *[pl.col(n).cast(alerts.schema[n]) for n in names], pl.lit(True).alias("_lida")), on=KEY, how="left", maintain_order="left")
    kept = alerts.with_columns([pl.select(pl.when(j["_lida"].fill_null(False)).then(j[n]).otherwise(alerts[n]).alias(n)).to_series() for n in names])
    return pl.concat([kept, rows.cast(dict(alerts.schema))]), rows, changed_cells(_keyed(alerts), _keyed(kept))


def flag_unmeasured(alerts: pl.DataFrame, keys: pl.DataFrame) -> tuple:
    """(alertas com ``UNMEASURED`` ligada nas janelas ``keys``, as células (KEY, ``coluna``) em que ela mudou)."""
    if not keys.height:
        return alerts, pl.DataFrame(schema={k: pl.String for k in (*KEY, "coluna")})
    if UNMEASURED not in alerts.columns:
        raise SystemExit(f"a tabela de alertas não tem a coluna {UNMEASURED}, que o direito sem medida liga")
    listed = _keyed(alerts).select(KEY).join(_keyed(keys).select(*KEY, pl.lit(True).alias("_liga")), on=KEY, how="left", maintain_order="left")["_liga"].fill_null(False)
    if listed.sum() != keys.height:
        raise SystemExit(f"direito sem medida em janela sem linha nos alertas: {_keyed(keys).join(_keyed(alerts), on=KEY, how='anti').rows()}")
    out = alerts.with_columns((alerts[UNMEASURED].fill_null(False) | listed).alias(UNMEASURED))
    return out, changed_cells(_keyed(alerts.with_columns(pl.col(UNMEASURED).fill_null(False))), _keyed(out))


def windows_of(returns: pl.DataFrame) -> pl.DataFrame:
    """As janelas de três meses da formação, com a data tipada."""
    r = returns.filter(pl.col("horizon_months") == 3) if "horizon_months" in returns.columns else returns
    return _keyed(r).with_columns(pl.col("formation_date").str.to_date())


def load_closes(paths) -> pl.DataFrame:
    return pl.concat([pl.read_parquet(p, columns=["provider_symbol", "date", "close"]) for p in paths])


def unlabeled(alerts: pl.DataFrame, returns: pl.DataFrame) -> pl.DataFrame:
    """As janelas (KEY) com retorno sem rótulo da segunda fonte."""
    named = _keyed(alerts).filter(pl.col("return_cross_check").is_not_null())
    return _keyed(windows_of(returns)).filter(pl.col("return_yahoo_adj").is_not_null()).select(KEY).join(named, on=KEY, how="anti").sort(KEY)


def relabel_alerts(alerts: pl.DataFrame, delta: pl.DataFrame) -> tuple:
    """(alertas com o rótulo da segunda fonte (``return_cross_check``) da correção nova, as linhas em que ele mudou, com o rótulo de antes e o novo). A tabela
    vem da base de origem e descreve o retorno que a janela tinha: sem isto, a que passou à B3 seguiria como divergência aberta. A suspensa fica sem retorno e
    sem rótulo novo, e a que só tem a B3 segue ``somente_b3`` ao ser refeita. A janela sem linha na tabela é de ``complete_alerts``."""
    from marketdata.services.return_crosscheck import LABEL

    label = pl.col("correction_type").replace_strict(LABEL, default=None, return_dtype=pl.String)
    new = _keyed(delta).select(*KEY, label.alias("_novo")).filter(pl.col("_novo").is_not_null())
    keyed = _keyed(alerts).join(new, on=KEY, how="left", maintain_order="left")
    only_b3 = (pl.col("return_cross_check") == "somente_b3").fill_null(False) & (pl.col("_novo") == LABEL["b3_series"])
    keyed = keyed.with_columns(pl.when(only_b3).then(None).otherwise(pl.col("_novo")).alias("_novo"))
    moved = keyed.filter(pl.col("_novo").is_not_null() & pl.col("_novo").ne_missing(pl.col("return_cross_check"))).select(
        *KEY, pl.col("return_cross_check").alias("rotulo_anterior"), pl.col("_novo").alias("rotulo"))
    return alerts.with_columns(pl.coalesce(keyed["_novo"], alerts["return_cross_check"]).alias("return_cross_check")), moved


def untested(tested: pl.DataFrame, moved: pl.DataFrame) -> pl.DataFrame:
    """As janelas que o teste do provento repetido da v9 leu, sem as que passaram à B3 agora: o teste valia para a série da B3, e a delas era a do Yahoo."""
    from marketdata.services.return_crosscheck import LABEL

    on_b3 = moved.filter(pl.col("rotulo") == LABEL["b3_series"]).select(KEY)
    keep = _keyed(tested).select(KEY).with_row_index("_i").join(on_b3, on=KEY, how="anti")["_i"]
    return tested[keep.sort().to_list()]


def declaration(path: Path) -> dict:
    """{lista: {causa: n}} da declaração, com os símbolos sem série; vazia sem o arquivo."""
    if not path.exists():
        return {**{n: {} for n in DECLARED_FIELDS}, SYMBOLS: []}
    counts = read_json(path)
    if not (isinstance(counts, dict) and set(counts) == {*DECLARED_FIELDS, SYMBOLS} and isinstance(counts[SYMBOLS], list)
            and all(isinstance(counts[k], dict) and all(type(n) is int and n > 0 for n in counts[k].values()) for k in DECLARED_FIELDS)):
        raise SystemExit(f"{path} pede exatamente {list(DECLARED_FIELDS)}, cada um com {{causa: número de janelas}}, e a lista {SYMBOLS}")
    return counts


def undeclared(found: dict, declared: dict) -> dict:
    """{lista: [contagem por causa, a declarada]} do que diverge; dos símbolos sem série, os que faltam na declaração e os que sobram nela."""
    out = {n: [found[n], declared[n]] for n in DECLARED_FIELDS if found[n] != declared[n]}
    a, b = set(found[SYMBOLS]), set(declared[SYMBOLS])
    return out | ({SYMBOLS: [sorted(a - b), sorted(b - a)]} if a != b else {})


# --- etapa 1 ----------------------------------------------------------------------------------------------------------------------------------------

def _digests(c) -> dict:
    files = ligada(c)
    if not files:
        raise SystemExit("a configuração da cadeia não tem retornos_novos: os retornos ficam os da base anterior")
    out = {rel(c, p): sha(p) for p in (files["registro"], files["parcelas"], *([files[RIGHTS]] if RIGHTS in files else []), *files["series_b3"])}
    return out | {rel(c, files["declaracao"]): sha(files["declaracao"]) if files["declaracao"].exists() else None}


def configurar(c) -> dict:
    """Etapa 1: <staging>/base_retornos/formacao/{A,B}: a configuração e as correções de retorno."""
    from marketdata.services.formation_panel import load_return_corrections
    from marketdata.services.return_rules import registry_pending

    guard_published(c)
    digests, files = _digests(c), ligada(c)
    mercado.current(c)  # a base de que o passo parte está aprovada
    source, out = origin(c), folder(c)
    assert_writable(c, out)
    if out.exists():
        raise SystemExit(f"{out} já existe")
    registry = pl.read_csv(files["registro"], infer_schema_length=0)
    pending = registry_pending(registry)
    if pending.height:
        raise SystemExit(f"registro da saída da bolsa com pendência: {pending.rows()[:5]}")
    rights = pl.read_csv(files[RIGHTS], infer_schema_length=0) if RIGHTS in files else None
    bars = load_bars(files["series_b3"], pl.read_csv(files["parcelas"], infer_schema=False))
    base_inputs = read_json(source["base"] / "resultado/manifest.json")["inputs"]
    configs, tables, summary = {}, {}, {}
    for run in ("A", "B"):
        path, result = source["formacao"] / run / "formacao.json", source["formacao"] / run / "resultado"
        cfg, manifest = read_json(path), read_json(result / "manifest.json")
        old = (cfg.get("inputs") or {}).get("return_corrections")
        if not old or lookup(c, manifest["inputs"], old) != sha(old):
            raise SystemExit(f"a formação {run} não lê correções de retorno, ou elas não são mais as que ela leu: {old}")
        if run == "B" and lookup(c, base_inputs, result / PANEL_TABLE) != sha(result / PANEL_TABLE):
            raise SystemExit("a formação B não é a que a base aprovada leu")
        tables[run] = build(pl.read_parquet(result / FORMATION_FILES["returns"]), load_return_corrections(old), registry, bars, partial=run == "A", rights=rights)
        new = json.loads(json.dumps(cfg))
        new["inputs"]["return_corrections"] = absolute(c, out / "formacao" / run / CORRECTIONS_FILE)
        new["output"] = absolute(c, out / "formacao" / run / "resultado")
        configs[run] = new
        kinds = lambda t, n: dict(sorted(t.group_by(n).len().iter_rows()))
        summary[run] = {"origem": rel(c, path), "origem_sha256": sha(path), "painel_sha256": sha(result / PANEL_TABLE), "correcoes_antes": rel(c, old),
                        "correcoes_antes_sha256": sha(old), "novas_por_tipo": kinds(tables[run]["delta"], "correction_type"),
                        "ficam_no_yahoo": kinds(tables[run]["yahoo"], "situacao_b3"), "registro_sem_janela": [list(map(str, r)) for r in tables[run]["sem_janela"].select(KEY).rows()]}
        for name in DECLARED_FIELDS:
            path = c.O / f"retornos/janelas_{name}_{run}.csv"
            path.parent.mkdir(parents=True, exist_ok=True)
            tables[run][name].write_csv(path)
            summary[run][name] = {"por_causa": kinds(tables[run][name], "causa"), "arquivo": rel(c, path), "sha256": sha(path)}
        summary[run][SYMBOLS] = tables[run]["sem_comparacao"].filter(pl.col("causa") == "sem_serie_b3")["b3_symbol"].unique().sort().to_list()
        summary[run]["refeitas_na_formula_decidida"] = tables[run]["refeitas"].height
        summary[run]["suspensoes_substituidas"] = tables[run]["substituidas"].with_columns(pl.col("formation_date").cast(pl.String)).to_dicts()
    # only the formation the base reads has to be declared; the counts of A stay in the receipt
    loose = undeclared({**{n: summary["B"][n]["por_causa"] for n in DECLARED_FIELDS}, SYMBOLS: summary["B"][SYMBOLS]}, declaration(files["declaracao"]))
    if loose:
        raise SystemExit(f"janelas que as regras do retorno não alcançam, sem declaração em {rel(c, files['declaracao'])} ([contadas, declaradas]): "
                         f"{json.dumps(loose, ensure_ascii=False)}; leia retornos/janelas_*_B.csv antes de declarar")
    for run, new in configs.items():
        target = out / "formacao" / run
        write_json(target / "formacao.json", new)
        for name, table in ((CORRECTIONS_FILE, "tabela"), ("correcoes_novas.parquet", "delta"), ("janelas_no_yahoo.parquet", "yahoo")):
            tables[run][table].write_parquet(target / name, compression="zstd")
        summary[run]["sha256"] = {n: sha(target / n) for n in ("formacao.json", CORRECTIONS_FILE, "correcoes_novas.parquet", "janelas_no_yahoo.parquet")}
    result = {"tudo_ok": True, **summary, "retornos": digests, "base_de_origem_sha256": sha(source["base"] / "resultado/base_principal.parquet"),
              "identidade": identity(c, *modules(*IDENTITY))}
    write_json(c.O / "retornos/configuracao.json", result)
    print(json.dumps({r: {k: summary[r][k] for k in ("novas_por_tipo", "ficam_no_yahoo", "refeitas_na_formula_decidida", "registro_sem_janela", *DECLARED_FIELDS)} for r in configs}, ensure_ascii=False))
    return result


def _approved_config(c) -> dict:
    config = approved(c, "retornos/configuracao.json", modules(*IDENTITY))
    if _digests(c) != config["retornos"]:
        raise SystemExit("o registro ou as séries da B3 mudaram depois de configurar-retornos: recomece o passo")
    source = origin(c)
    if sha(source["base"] / "resultado/base_principal.parquet") != config["base_de_origem_sha256"]:
        raise SystemExit("a base de que o passo partiu mudou depois de configurar-retornos: recomece o passo")
    for run in ("A", "B"):
        target = folder(c) / "formacao" / run
        if sha(source["formacao"] / run / "resultado" / PANEL_TABLE) != config[run]["painel_sha256"] or any(sha(target / n) != h for n, h in config[run]["sha256"].items()):
            raise SystemExit(f"a formação {run} de origem, ou o que configurar-retornos gravou dela, mudou: recomece o passo")
    return config


# --- etapa 3 ----------------------------------------------------------------------------------------------------------------------------------------

def linked_companies(cfg: dict, successions: pl.DataFrame = None) -> dict:
    """{companhia: as que leem o histórico dela}: a própria e quem a sucede, em cadeia (os pares de momento e betas e as sucessões de liquidez)."""
    pairs = [(p["predecessor"], p["company_id"]) for p in (cfg.get("market_signals") or {}).get("signal_previous_selection_predecessors") or []]
    if successions is not None and "predecessor_company_id" in successions.columns:
        pairs += [(a, b) for a, b in successions.select("predecessor_company_id", "company_id").iter_rows() if a]
    after = {}
    for a, b in pairs:
        after.setdefault(a, set()).add(b)

    def reach(company):
        seen, queue = {company}, [company]
        while queue:
            for n in after.get(queue.pop(), ()):
                if n not in seen:
                    seen.add(n)
                    queue.append(n)
        return seen
    return {a: reach(a) for a in after}


def later_rows(rows: pl.DataFrame, delta: pl.DataFrame, links: dict, months: int) -> pl.DataFrame:
    """As linhas da formação posteriores, em até ``months`` meses, a uma janela corrigida da companhia, ou de uma antecessora dela."""
    pairs = {(reader, day) for company, day in _keyed(delta.select(KEY)).iter_rows() for reader in links.get(company, {company})}
    f = pl.DataFrame(sorted(pairs), schema={"company_id": pl.String, "_janela": pl.String}, orient="row")
    month = lambda n: pl.col(n).str.slice(0, 4).cast(pl.Int32) * 12 + pl.col(n).str.slice(5, 2).cast(pl.Int32)
    return (rows.join(f, on="company_id", how="inner").filter((pl.col("formation_date") > pl.col("_janela"))
                                                             & (month("formation_date") - month("_janela") <= months)).select(KEY).unique())


def signal_windows(old: pl.DataFrame, new: pl.DataFrame, delta: pl.DataFrame, material_log: float = 0.01) -> pl.DataFrame:
    """As janelas de ``delta`` (KEY) cuja correção muda momento e betas. ``market_signals.correction_windows`` passa por cima da que difere do provedor em até
    ``material_log`` (em log); ficam as que passam disso na formação antiga ou na nova, e as sem conta (suspensa, ou sem o retorno do provedor)."""
    def quiet(frame):
        typed = pl.col("return_correction_type_3m")
        k = (1 + pl.col("return_yahoo_adj_3m")) / (1 + pl.col("return_original_3m"))
        return frame.select(*KEY, (typed.is_null() | ((typed != "suspend") & (k > 0) & (k.log().abs() <= material_log)).fill_null(False)).alias("_quieta"))
    both = delta.select(KEY).join(quiet(old), on=KEY, how="left").join(quiet(new), on=KEY, how="left", suffix="_b")
    return both.filter(~(pl.col("_quieta") & pl.col("_quieta_b")).fill_null(False)).select(KEY)


def changed_cells(old: pl.DataFrame, new: pl.DataFrame) -> pl.DataFrame:
    """KEY e ``coluna`` de cada célula diferente entre duas tabelas com as mesmas linhas e colunas."""
    both = old.join(new, on=KEY, how="inner", suffix="__b", maintain_order="left")
    out = [both.filter(exact_differs(n, n + "__b", old.schema[n], new.schema[n])).select(*KEY, pl.lit(n).alias("coluna")) for n in old.columns if n not in KEY]
    return pl.concat(out) if out else pl.DataFrame(schema={k: pl.String for k in (*KEY, "coluna")})


def compare_formation(old: pl.DataFrame, new: pl.DataFrame, delta: pl.DataFrame, links: dict, beta_months: int = 60, material_log: float = 0.01) -> tuple:
    """(resumo, células mudadas) do painel da formação. Toda correção nova está na janela dela com o valor dela; fora disso, só os sinais das posteriores."""
    old, new, delta = _keyed(old), _keyed(new), _keyed(delta)
    out = {"colunas_iguais": old.columns == new.columns, "linhas_iguais": old.select(KEY).equals(new.select(KEY)), "fora": {}}
    if not out["colunas_iguais"] or not out["linhas_iguais"] or old.select(KEY).is_duplicated().any():
        return out | {"ok": False}, pl.DataFrame(schema={k: pl.String for k in (*KEY, "coluna")})
    cells = changed_cells(old, new)
    # a formação do mês m lê preços de m-12 a m-1 no momento e retornos de m-beta_months a m-1 no beta; a janela vai até 3 meses depois da data dela
    reaching = signal_windows(old, new, delta, material_log)
    out["janelas_nos_sinais"] = reaching.height
    rows = {n: later_rows(old.select(KEY), reaching, links, months) for n, months in (("momento", MOMENTUM_MONTHS + 3), ("beta", beta_months + 3))}
    own = cells.filter(pl.col("coluna").is_in(sorted(RETURN_COLUMNS))).join(delta.select(KEY), on=KEY, how="semi")
    signal = pl.concat([cells.filter(pl.col("coluna").is_in(sorted(names))).join(rows[n], on=KEY, how="semi")
                        for n, names in (("momento", MOMENTUM_COLUMNS), ("beta", SIGNAL_COLUMNS - MOMENTUM_COLUMNS))])
    loose = cells.join(pl.concat([own, signal]), on=[*KEY, "coluna"], how="anti")
    out["fora"] = dict(sorted(loose.group_by("coluna").len().iter_rows()))
    j = delta.select(*KEY, "correction_type", *[pl.col(n).alias("_" + n) for n in ("entry_adjusted", "exit_adjusted")]).join(new, on=KEY, how="left")
    close = lambda a, b: ((pl.col(a) - pl.col(b)).abs() <= TOLERANCE * (1 + pl.col(b).abs())).fill_null(False)
    suspended = pl.col("correction_type") == "suspend"
    ratio = pl.col("_exit_adjusted") / pl.col("_entry_adjusted") - 1
    priced = (close("entry_adjusted_3m", "_entry_adjusted") & close("exit_adjusted_3m", "_exit_adjusted")
              & ((pl.col("return_yahoo_adj_3m") - ratio).abs() <= TOLERANCE * (1 + ratio.abs())).fill_null(False))
    right = (pl.col("return_correction_type_3m") == pl.col("correction_type")).fill_null(False) & pl.when(suspended).then(pl.col("return_yahoo_adj_3m").is_null()).otherwise(priced)
    out["correcoes_sem_o_valor"] = [list(r) for r in j.filter(~right).select(KEY).head(20).rows()]
    out["celulas"] = {"retorno": own.height, "sinais": signal.height}
    out["ok"] = not out["fora"] and not out["correcoes_sem_o_valor"]
    return out, cells


def _derived_files(old: Path, new: Path, delta: pl.DataFrame, panel: pl.DataFrame, free: frozenset = frozenset(), corrections: str = None) -> tuple:
    """``corrections``: o arquivo de correções que a formação nova leu, a fonte de toda janela corrigida. ``free``: as colunas de retornos_formacao que mudam em qualquer linha. Devolve (o que está fora do esperado nas tabelas que a formação tira dos retornos, células mudadas de retornos_formacao)."""
    keys, bad = _keyed(delta).select(KEY), {}
    a, b = (_keyed(pl.read_parquet(p / FORMATION_FILES["returns"])) for p in (old, new))
    if a.columns != b.columns or not a.select(KEY).equals(b.select(KEY)):
        return {"retornos_formacao.parquet": "linhas ou colunas diferentes"}, None
    cells = changed_cells(a, b)
    # a janela já corrigida aponta como fonte o arquivo das correções (formation_panel.execute, correction_source), que é outro a cada tabela nova
    sourced = b.filter(pl.col("return_correction_type").is_not_null() & (pl.col("return_correction_type") != "suspend")).select(KEY)
    repointed = cells.filter(pl.col("coluna").is_in(sorted(mercado.PROVENANCE))).join(sourced, on=KEY, how="semi")
    if n := cells.filter(~pl.col("coluna").is_in(sorted(free))).join(keys, on=KEY, how="anti").join(repointed, on=[*KEY, "coluna"], how="anti").height:
        bad["retornos_formacao.parquet"] = n
    if corrections is not None and "entry_snapshot" in b.columns:
        source = {"snapshot": str(Path(corrections)), "chart_sha256": sha(corrections)}
        right = pl.all_horizontal(pl.col(f"{end}_{k}").eq_missing(pl.lit(v)) for end in ("entry", "exit") for k, v in source.items())
        if n := b.join(repointed.select(KEY).unique(), on=KEY, how="semi").filter(~right).height:
            bad["procedencia"] = f"{n} janelas corrigidas não apontam {corrections}"
    a, b = (_keyed(pl.read_csv(p / "selecao_instrumentos.csv", infer_schema_length=0)) if (p / "selecao_instrumentos.csv").exists() else None for p in (old, new))
    if (a is None) != (b is None):
        bad["selecao_instrumentos.csv"] = "só de um lado"
    elif a is not None:
        moved = changed_cells(a, b) if a.columns == b.columns and a.select(KEY).equals(b.select(KEY)) else None
        if moved is None or moved.filter(pl.col("coluna") != "return_status_3m").height or moved.join(keys, on=KEY, how="anti").height:
            bad["selecao_instrumentos.csv"] = "mudou além do estado do retorno das janelas corrigidas"
    a, b = (pl.read_csv(p / "por_data.csv", infer_schema_length=0) for p in (old, new))
    observed = panel.group_by("formation_date").agg((pl.col("return_status_3m") == "observed").sum().cast(pl.String).alias("n")).sort("formation_date")
    if not a.drop("returns_observed").equals(b.drop("returns_observed")) or b.sort("formation_date")["returns_observed"].to_list() != observed["n"].to_list():
        bad["por_data.csv"] = "contagem diferente da do painel"
    if pl.read_csv(new / "correcoes_retorno.csv", infer_schema_length=0).height != panel["return_correction_evidence_3m"].is_not_null().sum():
        bad["correcoes_retorno.csv"] = "linhas diferentes das correções do painel"
    return bad, cells


def _formation_manifest(c, old: dict, new: dict, before, after) -> dict:
    from marketdata.cadeia_base.formacao import flat

    a, b = (flat({k: v for k, v in m.items() if k != "inputs"}) for m in (old, new))
    changed = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
    loose = [k for k in changed if not any(k == f or k.startswith((f + ".", f + "[")) for f in MANIFEST_FIELDS)]
    ia, ib = ({key(c, k): v for k, v in m["inputs"].items()} for m in (old, new))
    inputs = ia.pop(key(c, before), None) == sha(before) and ib.pop(key(c, after), None) == sha(after) and ia == ib
    return {"campos_mudados": changed, "fora_do_esperado": loose, "insumos_ok": inputs, "ok": not loose and inputs}


def _compare_run(c, run: str) -> tuple:
    source, target = origin(c)["formacao"] / run, folder(c) / "formacao" / run
    old, new = source / "resultado", target / "resultado"
    before, after = (read_json(p / "formacao.json") for p in (source, target))
    names = [{p.relative_to(d).as_posix() for p in d.rglob("*") if p.is_file()} for d in (old, new)]
    out = {"arquivos_so_num_lado": sorted(names[0] ^ names[1]),
           "arquivos_diferentes": sorted(n for n in names[0] & names[1] if n not in DERIVED_FILES and sha(old / n) != sha(new / n))}
    delta = pl.read_parquet(target / "correcoes_novas.parquet")
    path = before["inputs"].get("liquidity_successions")
    links = linked_companies(before, pl.read_csv(path, infer_schema_length=0) if path else None)
    panel = pl.read_parquet(new / PANEL_TABLE)
    signals = before.get("market_signals") or {}
    out["painel"], cells = compare_formation(pl.read_parquet(old / PANEL_TABLE), panel, delta, links, int(signals.get("beta_max_months", 60)),
                                               float((signals.get("event_corrections") or {}).get("material_log", 0.01)))
    out["derivados"], source_cells = _derived_files(old, new, delta, _keyed(panel), corrections=after["inputs"]["return_corrections"])
    out["manifest"] = _formation_manifest(c, read_json(old / "manifest.json"), read_json(new / "manifest.json"), before["inputs"]["return_corrections"],
                                          after["inputs"]["return_corrections"])
    out["ok"] = not (out["arquivos_so_num_lado"] or out["arquivos_diferentes"] or out["derivados"]) and out["painel"]["ok"] and out["manifest"]["ok"]
    return out, cells if source_cells is None else pl.concat([cells, source_cells])


def without_b3_only(cfg: dict, symbols: list) -> dict:
    """O cenário sem os papéis que não têm série no Yahoo (``B3_SOURCED``) lia a fonte do preço da janela. Com toda janela completa na B3 (24/12/2026), a fonte
    deixou de dizer isso, e o cenário tiraria quase a amostra inteira: passa a ler o símbolo. ``symbols``: os símbolos da formação."""
    out, only = json.loads(json.dumps(cfg)), sorted({s for s in symbols if s and s.endswith(".B3")})
    for _, patch in out.get("sensitivity_scenarios") or []:
        for flag in patch.get("exclusion_flags") or []:
            if flag.get("code") == B3_SOURCED:
                flag |= {"column": "provider_symbol", "values": only}
    return out


def with_scenario(cfg: dict, last_trade: bool) -> dict:
    """A configuração da base com o cenário de B1: com saída sem valor documentado, o retorno do último negócio também é medido a −100%; e a janela em que
    a ação seguiu negociando e só o ajuste quebrou deixa de contar como saída da bolsa (``exclude_still_trading``, 23/12/2026)."""
    out = json.loads(json.dumps(cfg))
    if on := (out.get("extra_row_scenarios") or {}).get("delisting"):
        out["extra_row_scenarios"]["delisting"] = {**(on if isinstance(on, dict) else {}), "exclude_still_trading": True}
    if last_trade:
        spec = (out.get("extra_row_scenarios") or {}).get("delisting")
        if not spec:
            raise SystemExit("a base não tem extra_row_scenarios.delisting: a saída sem valor documentado pede o cenário (B1)")
        spec = spec if isinstance(spec, dict) else {}
        if spec.get("last_trade_returns_pct", LAST_TRADE_PCT) != LAST_TRADE_PCT:
            raise SystemExit(f"o cenário do último negócio da base de origem é outro: {spec['last_trade_returns_pct']}")
        out["extra_row_scenarios"]["delisting"] = {**spec, "last_trade_returns_pct": LAST_TRADE_PCT}
    return out


def conferir_formacao(c) -> dict:
    """Etapa 3: as formações com as correções novas contra as de origem; aprovadas, a marca, as camadas e a configuração da base."""
    from marketdata.services.return_rules import rights_alerts

    guard_published(c)
    config = _approved_config(c)
    out, target, source = folder(c), base_folder(c), origin(c)
    assert_writable(c, out)
    for p in (out / "camadas", out / "alertas", target):
        if p.exists():
            raise SystemExit(f"{p} já existe")
    runs = {run: _compare_run(c, run) for run in ("A", "B")}
    receipt = {"tudo_ok": all(r[0]["ok"] for r in runs.values()), **{k: r[0] for k, r in runs.items()}, "retornos": config["retornos"], "identidade": identity(c, *modules(*IDENTITY))}
    if not receipt["tudo_ok"]:
        write_json(c.O / "retornos/formacao.json", receipt)
        raise SystemExit("a formação com os retornos novos mudou além das janelas corrigidas: ver retornos/formacao.json")
    formation = out / "formacao/B"
    cells = c.O / "retornos/celulas_mudadas.csv"
    delta = pl.read_parquet(formation / "correcoes_novas.parquet")
    kept = _keyed(pl.read_parquet(formation / "janelas_no_yahoo.parquet")).select(KEY)
    marks, remarked = remark(pl.read_csv(source["camadas"] / "marcas.csv", infer_schema_length=0), kept, _keyed(delta).select(KEY))
    cfg = read_json(source["base"] / "base.json")
    labels, relabeled, counts = {}, None, {}
    if "window_alerts" in cfg["inputs"]:
        files = ligada(c)
        path = Path(cfg["inputs"]["window_alerts"])
        returns = pl.read_parquet(formation / "resultado" / FORMATION_FILES["returns"])
        table, added, redone_cells = complete_alerts(pl.read_csv(path) if path.suffix.lower() == ".csv" else pl.read_parquet(path), returns,
                                                     pl.read_parquet(formation / CORRECTIONS_FILE), files["series_b3"])
        if RIGHTS in files:
            unmeasured = rights_alerts(pl.read_csv(files[RIGHTS], infer_schema_length=0), windows_of(returns), load_closes(files["series_b3"]))
            table, flagged = flag_unmeasured(table, unmeasured)
            redone_cells = pl.concat([redone_cells, flagged])
        table, relabeled = relabel_alerts(table, delta)
        if (bare := unlabeled(table, returns)).height:
            raise SystemExit(f"{bare.height} janelas com retorno seguem sem rótulo da segunda fonte: {bare.head(5).rows()}")
        relabeled = pl.concat([relabeled, _keyed(added).select(*KEY, pl.lit(None, pl.String).alias("rotulo_anterior"), pl.col("return_cross_check").alias("rotulo"))])
        tally = lambda f: dict(sorted(f.group_by("return_cross_check").len().iter_rows()))
        counts = {"janelas_por_rotulo": tally(table.filter(pl.col("return_cross_check").is_not_null())), "janelas_que_ganharam_linha": tally(added),
                  "marcas_refeitas": dict(sorted(redone_cells.group_by("coluna").len().iter_rows()))}
        labels["window_alerts"] = (out / "alertas/alertas_janela.parquet", table)
        if "v9_window_alerts" in cfg["inputs"]:
            labels["v9_window_alerts"] = (out / "alertas/janelas_testadas_provento_alertas.parquet", untested(pl.read_parquet(cfg["inputs"]["v9_window_alerts"]), relabeled))
    if relabeled is not None:
        relabeled.sort(KEY).write_csv(c.O / "retornos/rotulos_novos.csv")
    changed = [runs["B"][1], remarked.with_columns(pl.lit(MARK).alias("coluna"))]
    changed += [relabeled.select(*KEY, pl.lit(n).alias("coluna")) for n in LABEL_COLUMNS] if relabeled is not None else []
    # a janela que não tinha linha muda também nas outras colunas da tabela de alertas
    changed += [_keyed(added).select(*KEY, pl.lit(n).alias("coluna")) for n in added.columns if n not in (*KEY, *LABEL_COLUMNS)] if relabeled is not None else []
    if relabeled is not None:  # a marca refeita pode ligar ou desligar o alerta da janela
        changed += [redone_cells, redone_cells.select(*KEY, pl.lit("janela_com_alerta").alias("coluna"))]
    pl.concat(changed).unique().sort(*KEY, "coluna").write_csv(cells)
    (out / "camadas").mkdir(parents=True)
    if labels:
        (out / "alertas").mkdir(parents=True)
    for p, table in labels.values():
        table.write_parquet(p)
    for name in LAYER_OUTPUTS:
        if name != "marcas.csv":
            shutil.copy2(source["camadas"] / name, out / "camadas" / name)
    (out / "camadas/marcas.csv").write_text(marks.write_csv(), encoding="utf8", newline="")
    new = with_scenario(cfg, delta.filter(pl.col("correction_type") == "delisting_last_trade").height > 0)
    new = without_b3_only(new, pl.read_parquet(formation / "resultado" / PANEL_TABLE, columns=["provider_symbol"])["provider_symbol"].unique().to_list())
    swapped = {**{k: formation / "resultado" / f for k, f in FORMATION_FILES.items() if k in cfg["inputs"]}, "row_flags": out / "camadas/marcas.csv",
               **{k: p for k, (p, _) in labels.items()}}
    for k, p in swapped.items():
        new["inputs"][k] = absolute(c, p)
    new["output"] = absolute(c, target / "resultado")
    write_json(target / "base.json", new)
    receipt |= {"janelas_no_yahoo": kept.height, "janelas_com_rotulo_novo": relabeled.height if relabeled is not None else 0, **counts, "origem": rel(c, source["base"] / "base.json"), "origem_sha256": sha(source["base"] / "base.json"),
                "configuracao_sha256": sha(target / "base.json"), "celulas_mudadas_sha256": sha(cells),
                "trocados": {k: {"antes": cfg["inputs"][k], "depois": new["inputs"][k], "depois_sha256": sha(new["inputs"][k])} for k in swapped}}
    write_json(c.O / "retornos/formacao.json", receipt)
    print(json.dumps({"tudo_ok": True, "celulas": runs["B"][0]["painel"]["celulas"], "janelas_no_yahoo": kept.height, "configuracao": str(target / "base.json")}, ensure_ascii=False))
    return receipt


# --- etapa 5 ----------------------------------------------------------------------------------------------------------------------------------------

def moved_rows(a: pl.DataFrame, b: pl.DataFrame, delta: pl.DataFrame) -> pl.DataFrame:
    """As linhas auditadas cuja elegibilidade mudou, com ``ok``: a janela foi corrigida e só mudaram passos de retorno, na direção que a amostra seguiu."""
    cols = [n for n in ELIGIBILITY if n in a.columns and n in b.columns]
    x, y = a.select(*KEY, *cols), b.select(*KEY, *cols)
    j = x.join(y, on=KEY, how="inner", suffix="_b").filter(pl.any_horizontal(*[exact_differs(n, n + "_b", x.schema[n], y.schema[n]) for n in cols]))
    keys, rows = set(_keyed(delta).select(KEY).rows()), []
    for r in j.iter_rows(named=True):
        gone, came = (set(r["exclusion_reasons"] or []) - set(r["exclusion_reasons_b"] or []), set(r["exclusion_reasons_b"] or []) - set(r["exclusion_reasons"] or []))
        enters, leaves = r["included_main_b"] and not r["included_main"], r["included_main"] and not r["included_main_b"]
        ok = (r["company_id"], r["formation_date"]) in keys and gone | came <= RETURN_STEPS and not (enters and not gone) and not (leaves and not came)
        rows.append((r["company_id"], r["formation_date"], bool(enters), bool(leaves), ok))
    return pl.DataFrame(rows, schema={"company_id": pl.String, "formation_date": pl.String, "entra": pl.Boolean, "sai": pl.Boolean, "ok": pl.Boolean}, orient="row")


def table_check(a: pl.DataFrame, b: pl.DataFrame, cfg: dict, cells: pl.DataFrame, moved: pl.DataFrame, winsorized: set, dates: set,
                marks: frozenset = frozenset([MARK])) -> dict:
    """Uma tabela da base contra a de origem: só entra ou sai linha com a elegibilidade provada; uma célula só muda se a da formação de que ela vem mudou
    (mapa_colunas), ou por contagem da companhia com linha que entrou ou saiu, ou pela data conhecida dos limites numa data com linha que entrou ou saiu."""
    from marketdata.cadeia_base.mapa_colunas import column_map

    left, entered = a.join(b, on=KEY, how="anti").select(KEY), b.join(a, on=KEY, how="anti").select(KEY)
    proven = moved.filter(pl.col("ok") & (pl.col("entra") | pl.col("sai")))
    loose = pl.concat([left, entered]).join(proven, on=KEY, how="anti")
    new_columns = sorted(set(b.columns) - set(a.columns))
    out = {"linhas": {"antes": a.height, "depois": b.height, "entraram": entered.height, "sairam": left.height, "sem_prova": [list(r) for r in loose.head(20).rows()]},
           "colunas_novas": new_columns, "colunas_retiradas": sorted(set(a.columns) - set(b.columns)), "colunas_mudadas": {}, "fora": {}}
    origins = {**column_map(cfg, list(a.columns)), **DERIVED_SOURCES}
    companies = proven["company_id"].unique().to_list()
    j = a.join(b, on=KEY, how="inner", suffix="__b")
    for n in (n for n in a.columns if n in b.columns and n not in KEY):
        rows = j.filter(exact_differs(n, n + "__b", a.schema[n], b.schema[n])).select(KEY)
        if not rows.height:
            continue
        out["colunas_mudadas"][n] = rows.height
        if n in winsorized:
            continue  # recalculada pelos limites gravados, e os limites conferidos por data
        if n in ELIGIBILITY:
            outside = rows.join(moved.filter(pl.col("ok")), on=KEY, how="anti")
        elif n in COMPANY_COUNTS:
            outside = rows.filter(~pl.col("company_id").is_in(companies))
        elif n == "formation_known_date":
            outside = rows.filter(~pl.col("formation_date").is_in(sorted(dates)))
        else:
            outside = rows.join(cells.filter(pl.col("coluna").is_in(origins.get(n) or [n])), on=KEY, how="anti")
        if outside.height:
            out["fora"][n] = outside.height
    out["ok"] = not loose.height and not out["fora"] and not out["colunas_retiradas"] and set(new_columns) <= marks
    return out


def limits_check(a: dict, b: dict, by: str, dates: set, own: dict = None) -> list:
    """Os limites de winsorização que mudaram sem causa. ``dates``: as datas em que qualquer limite pode mudar (linha que entrou ou saiu); ``own``:
    {variável: as datas em que mudou uma célula de que ela vem}."""
    out, keys = [f"{s}: tabela só num lado" for s in sorted(set(a) ^ set(b))], ["variable"] + ([by] if by else [])
    norm = lambda t: t.select("variable", *([pl.col(by).cast(pl.String).str.slice(0, 10)] if by else []), pl.col("lower").cast(pl.Float64), pl.col("upper").cast(pl.Float64))
    for suffix in sorted(set(a) & set(b)):
        j = norm(a[suffix]).join(norm(b[suffix]), on=keys, how="full", coalesce=True, suffix="_b", nulls_equal=True)
        moved = j.filter(pl.col("lower").ne_missing(pl.col("lower_b")) | pl.col("upper").ne_missing(pl.col("upper_b")))
        rows = [r for r in moved.select(keys).rows() if (r[1] if by else "todas") not in dates | (own or {}).get(r[0], set())]
        out += [f"{suffix}: {r}" for r in rows[:10]]
    return out


def scenario_limits(cfg: dict, cells: pl.DataFrame, moved: pl.DataFrame, before: pl.DataFrame = None) -> dict:
    """{cenário: quantas linhas ele pode ganhar ou perder}: as linhas com a elegibilidade mudada (``moved``) mais as em que mudou uma coluna que as variáveis e
    as exclusões dele leem. No cenário ``B3_SOURCED``, também as janelas do Yahoo que a base de origem (``before``) já trazia pela B3: elas voltam a ele."""
    from marketdata.services.formation_panel import B3_SOURCE

    corrected, out = _keyed(moved).select(KEY), {}
    for name, patch in cfg.get("sensitivity_scenarios") or []:
        features = patch.get("features") or cfg.get("features") or []
        read = {n for f in features for n in (f.get("source"), f.get("denominator"), *(f.get("dependencies") or [])) if n}
        flags = patch.get("exclusion_flags") or []
        read |= {n for flag in flags for n in ([flag["column"]] if isinstance(flag["column"], str) else flag["column"])}
        rows = [corrected, cells.filter(pl.col("coluna").is_in(sorted(read))).select(KEY)]
        if before is not None and any(flag.get("code") == B3_SOURCED for flag in flags):
            rows.append(_keyed(before).filter((pl.col("price_source") == B3_SOURCE) & ~pl.col("provider_symbol").str.ends_with(".B3")).select(KEY))
        out[name] = pl.concat(rows).unique().height
    return out


def new_or_lost(delta: pl.DataFrame, before: pl.DataFrame) -> pl.DataFrame:
    """As correções que dão retorno a uma janela sem ele na base de origem, e as suspensões. A troca de um retorno por outro não diz que a ação seguiu
    negociando (``exit_rows``)."""
    value = pl.col("return_future_pct").cast(pl.Float64)
    had = _keyed(before.filter(value.is_not_null() & value.is_not_nan())).select(KEY)
    delta = _keyed(delta)
    return pl.concat([delta.filter(pl.col("correction_type") == "suspend"), delta.filter(pl.col("correction_type") != "suspend").join(had, on=KEY, how="anti")])


def exit_rows(before, after, audited: pl.DataFrame, delta: pl.DataFrame) -> dict:
    """As linhas que saem e as que entram no cenário das saídas da bolsa (``deslistagem_*``), com prova. Sai a janela em que só o ajuste quebrou
    (adjustment_break_in_window) ou a da companhia que ganhou retorno neste passo nessa janela ou numa posterior: ela seguiu negociando. Entra a janela da companhia
    suspensa neste passo nela ou numa anterior, ou que perdeu, com prova, uma linha anterior."""
    if before is not None and after is None:
        raise SystemExit("a base de origem tem os cenários das linhas adicionais e a nova não tem")
    empty = pl.DataFrame(schema={k: pl.String for k in KEY})
    keys = lambda t: empty if t is None else _keyed(t.filter(pl.col("scenario").str.starts_with("deslistagem_") & ~pl.col("scenario").str.starts_with("deslistagem_ultimo_negocio_"))).select(KEY).unique()
    a, b = keys(before), keys(after)
    left, entered = (x.join(y, on=KEY, how="anti").sort(KEY).rows() for x, y in ((a, b), (b, a)))
    status = "return_status_3m"
    broken = set(_keyed(audited).filter(pl.col(status) == "adjustment_break_in_window").select(KEY).rows()) if status in audited.columns else set()
    moved = _keyed(delta).select(*KEY, "correction_type").rows()
    priced, suspended = ([(k, d) for k, d, kind in moved if (kind == "suspend") == want] for want in (False, True))
    gone = [(k, d) for k, d in left if (k, d) in broken or any(c == k and w >= d for c, w in priced)]
    unproven = [r for r in left if r not in gone]
    unproven += [(k, d) for k, d in entered if not any(c == k and w <= d for c, w in suspended) and not any(c == k and w < d for c, w in gone)]
    return {"saem": [list(r) for r in left], "entram": [list(r) for r in entered], "sem_prova": [list(r) for r in unproven]}


def scenarios(A: dict, B: dict, limit: int, limits: dict) -> dict:
    """O cenário principal com a altura da base; os outros mudam no máximo pelo limite deles (``scenario_limits``) ou, no que a configuração não descreve (o do
    mínimo de linhas tira a companhia inteira), pelas linhas da formação com célula mudada; só o cenário do último negócio é novo;
    nos filtros de perdas, os passos antes dos de retorno iguais."""
    out = {"ok": True}
    if "sensibilidade" in A and "sensibilidade" in B:
        sa, sb = (dict(zip(t["scenario"].cast(pl.String).to_list(), t["observations"].cast(pl.Int64).to_list())) for t in (A["sensibilidade"], B["sensibilidade"]))
        new = {k for k in set(sb) - set(sa) if k.startswith("deslistagem_ultimo_negocio_")}
        over = {k: [sa.get(k), sb.get(k)] for k in (set(sa) | set(sb)) - new if sa.get(k) is None or sb.get(k) is None or abs(sa[k] - sb[k]) > limits.get(k, limit)}
        out |= {"principal": [sb.get("main"), B["base_principal"].height], "novos": sorted(new), "fora": over}
        out["ok"] = sb.get("main") == B["base_principal"].height and not over
    if "filtros_perdas" in A or "filtros_perdas" in B:
        def before(t):
            rows = t.select(pl.col("step").cast(pl.String), "removed", "remaining").rows()
            return rows[:next((i for i, r in enumerate(rows) if r[0] in RETURN_STEPS), len(rows))]
        same = "filtros_perdas" in A and "filtros_perdas" in B and before(A["filtros_perdas"]) == before(B["filtros_perdas"])
        out |= {"filtros_antes_do_retorno_iguais": same, "ok": out["ok"] and same}
    return out


def compare(sides: dict, cfg: dict, cells: pl.DataFrame, delta: pl.DataFrame, marks: frozenset = frozenset([MARK]), untouched: frozenset = frozenset()) -> dict:
    """A base com os retornos novos contra a de origem. ``sides`` como em decisoes.compare; ``cells``: as células da formação que mudaram; ``delta``: as
    correções novas; ``marks``: as colunas que podem entrar; ``untouched``: as que não dizem que o valor da linha mudou (a procedência)."""
    from marketdata.cadeia_base.decisoes import gretl_check, winsor_check

    A, B = sides["a"], sides["b"]
    names = ("base_principal", "observacoes_auditadas")
    a, b = ({n: _keyed(s[n]) for n in names} for s in (A, B))
    w = cfg.get("winsorization") or {}
    by = w.get("by")
    moved = moved_rows(a["observacoes_auditadas"], b["observacoes_auditadas"], delta)
    sample = moved.filter(pl.col("entra") | pl.col("sai"))
    touched = pl.concat([sample.select(KEY), cells.filter(~pl.col("coluna").is_in(sorted({*untouched, MARK}))).select(KEY)]).unique()
    day = lambda keys: set(b["observacoes_auditadas"].join(keys, on=KEY, how="semi").select(pl.col(by).cast(pl.String).str.slice(0, 10)).to_series().to_list()) if by else {"todas"} if keys.height else set()
    from marketdata.cadeia_base.mapa_colunas import column_map

    changed, limited = cells.filter(~pl.col("coluna").is_in(sorted({*untouched, MARK}))), {v for t in B["limites"].values() for v in t["variable"].unique().to_list()}
    sources = column_map(cfg, sorted(set(a["observacoes_auditadas"].columns) | limited))
    own = {v: day(changed.filter(pl.col("coluna").is_in(sources.get(v) or [v])).select(KEY).unique()) for v in sorted(limited)}
    winsorized = {v + s for s, t in B["limites"].items() for v in t["variable"].unique().to_list()}
    known = set(sample["formation_date"].to_list())
    tables = {n: table_check(a[n], b[n], cfg, cells, moved, winsorized, known, marks) for n in names}
    main = tables["base_principal"]
    gretl = gretl_check(A, B, {"colunas_mudadas": main["colunas_mudadas"], "colunas_mudadas_fora_das_decisoes": main["fora"], "colunas_novas": main["colunas_novas"],
                               "colunas_retiradas": [], "colunas_retiradas_fora_das_decisoes": []}, cfg)
    out = {"elegibilidade": {"mudou": moved.height, "entram": int(moved["entra"].sum()), "saem": int(moved["sai"].sum()),
                             "sem_prova": [list(r) for r in moved.filter(~pl.col("ok")).select(KEY).head(20).rows()]},
           "tabelas": tables, "retorno_fora_da_correcao": wrong_returns(b["observacoes_auditadas"], delta),
           "winsorizacao": {"fora_dos_limites": {k: v for n in names for k, v in winsor_check(b[n], B["limites"], by, bool(w.get("na_inadmissible"))).items()},
                            "limites_mudados_sem_causa": limits_check(A["limites"], B["limites"], by, day(sample.select(KEY)), own)},
           "gretl": gretl, "sensibilidade": scenarios(A, B, touched.height, scenario_limits(cfg, cells, moved, a["observacoes_auditadas"]))}
    out["tudo_ok"] = (not out["elegibilidade"]["sem_prova"] and all(t["ok"] for t in tables.values()) and not out["retorno_fora_da_correcao"]
                      and not out["winsorizacao"]["fora_dos_limites"] and not out["winsorizacao"]["limites_mudados_sem_causa"] and gretl["ok"] and out["sensibilidade"]["ok"])
    return out


def wrong_returns(audited: pl.DataFrame, delta: pl.DataFrame) -> list:
    """As janelas corrigidas cujo retorno na base não é o da correção (vazio numa suspensão)."""
    j = _keyed(delta).select(*KEY, "correction_type", (100 * (pl.col("exit_adjusted") / pl.col("entry_adjusted") - 1)).alias("_r")).join(audited, on=KEY, how="left")
    got = pl.col("return_future_pct").cast(pl.Float64)
    empty = got.is_null() | got.is_nan()
    right = pl.when(pl.col("correction_type") == "suspend").then(empty).otherwise(((got - pl.col("_r")).abs() <= TOLERANCE * (100 + pl.col("_r").abs())).fill_null(False))
    return [list(r) for r in j.filter(~right).select(KEY).head(20).rows()]


def conferir(c) -> dict:
    """Etapa 5: a base com os retornos novos contra a de origem."""
    from marketdata.cadeia_base.decisoes import read_side
    from marketdata.utils.files import compute_text_sha256
    from marketdata.validation.stress_controls import read_extra_rows

    guard_published(c)
    _approved_config(c)
    formation = approved(c, "retornos/formacao.json", modules(*IDENTITY))
    target, result, cells = base_folder(c) / "base.json", base_folder(c) / "resultado", c.O / "retornos/celulas_mudadas.csv"
    if sha(target) != formation["configuracao_sha256"] or sha(cells) != formation["celulas_mudadas_sha256"]:
        raise SystemExit("a configuração da base ou as células mudadas não são as de conferir-formacao-retornos: rode-a de novo")
    sides = {"a": read_side(origin(c)["base"] / "resultado"), "b": read_side(result)}
    if sides["b"]["manifest"].get("configuration_sha256") != compute_text_sha256(target):
        raise SystemExit("a base com os retornos novos foi preparada com outra configuração (configuration_sha256 do manifest)")
    out = compare(sides, read_json(target), pl.read_csv(cells, infer_schema_length=0), pl.read_parquet(folder(c) / "formacao/B/correcoes_novas.parquet"),
                  untouched=mercado.PROVENANCE)
    out["manifest"] = capitalizacao.base_manifest(c, sides["a"]["manifest"], sides["b"]["manifest"], formation["trocados"])
    out["saidas_da_bolsa"] = exit_rows(*(read_extra_rows(s / "resultado") for s in (origin(c)["base"], base_folder(c))), sides["b"]["observacoes_auditadas"],
                                       new_or_lost(pl.read_parquet(folder(c) / "formacao/B/correcoes_novas.parquet"), sides["a"]["observacoes_auditadas"]))
    ok = out["tudo_ok"] and out["manifest"]["ok"] and not out["saidas_da_bolsa"]["sem_prova"]
    files = {p.relative_to(result).as_posix(): sha(p) for p in sorted(result.rglob("*")) if p.is_file()}
    summary = {"tudo_ok": ok, "conferencia": out, "sha256": files | {"base.json": sha(target)}, "identidade": identity(c, *modules(*BASE_IDENTITY))}
    write_json(c.O / "retornos/conferencia.json", summary)
    print(json.dumps({"tudo_ok": ok, "elegibilidade": out["elegibilidade"], "fora": {n: t["fora"] for n, t in out["tabelas"].items()}}, ensure_ascii=False, default=str))
    if not ok:
        raise SystemExit("a base com os retornos novos mudou além do que as correções explicam: ver retornos/conferencia.json")
    return summary


def approved_returns(c) -> dict:
    """A conferência aprovada, com a identidade atual e cada arquivo da base igual ao registrado."""
    _approved_config(c)
    summary = approved(c, "retornos/conferencia.json", modules(*BASE_IDENTITY))
    bad = [n for n, h in summary["sha256"].items() if sha(base_folder(c) / n if n == "base.json" else base_folder(c) / "resultado" / n) != h]
    if bad:
        raise SystemExit(f"a base com os retornos novos não é a que a conferência aprovou: {bad[:5]}")
    return summary


def current(c) -> tuple:
    """(pasta, sha256 dos arquivos) da base de que as decisões e a cópia partem: a do último passo próprio ligado, ou a da trava."""
    before = mercado.current(c)
    return (base_folder(c), approved_returns(c)["sha256"]) if ligada(c) else before
