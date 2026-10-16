"""E03: métricas por janela, por dia e por evento para a varredura das omissões de proventos do Yahoo (revisão v11).

Executar da raiz: python data/audits/revisao_v11_20261004/evidencias/E03_omissoes_proventos/metricas.py
(é chamado também por varrer_omissoes.py). Só lê insumos do projeto e grava em tmp/ desta pasta.

- Janelas: todas as janelas da formação v9 cujo provedor é o Yahoo (``provider_symbol`` terminado em .SA) em
  data/audits/formacao_v9_20261003/resultado/retornos_formacao.parquet. Nas 23 já corrigidas na v9, o lado Yahoo vem de
  ``return_original`` e ``*_adjusted_original``.
- Série B3: a reconstrução de serie_b3_v11.py (tmp/serie_b3_v11.parquet; refeita se faltar), com as linhagens dos
  candidatos e os proventos ligados por todos os códigos de 4 letras dos tickers e antecessores, preenchida no
  calendário da formação (fill_calendar, outside="drop"), como na revisão v9.
- Yahoo: data/research/precos_yahoo_20261003/precos.parquet (a mesma fonte da formação v9), lido por as-of no
  calendário da formação. Fator implícito de proventos do Yahoo: f = ajustado / fechamento.
- Por dia de (entrada, saída]: diferença em log entre as duas séries ajustadas, a variação do fator do Yahoo e o
  provento da B3, -ln(1 - D/P_anterior), no pregão do evento. Os dias entre o pregão anterior da B3 e o pregão do
  evento formam o "trecho do evento" (o Yahoo pode aplicar o fator no dia ex do calendário, sem negócio na B3).
- Por evento (provento ligado pela série): registros brutos da B3 (contagem por código), fechamento anterior ao ex
  informado pela B3 e a COTAHIST do pregão anterior, marca ex e número de distribuição no pregão do evento.
"""
import sys
from pathlib import Path

import polars as pl

sys.stdout.reconfigure(encoding="utf-8")
O = Path(__file__).resolve().parent
ROOT = Path.cwd()
sys.path.insert(0, str(O))
sys.path.insert(0, str(ROOT))

import serie_b3_v11 as S  # noqa: E402
from marketdata.services.b3_total_return import _date, _number, fill_calendar  # noqa: E402

TMP = O / "tmp"
FORM = ROOT / "data/audits/formacao_v9_20261003/resultado"
BASE = ROOT / "data/exports/mestrado_didatico_v9_20261003/observacoes_auditadas.parquet"
TEMPORAL = ROOT / "data/audits/revisao_exclusoes_v9_20261004/etapas_finais/temporal_linhas_adicionais_simuladas.csv"
FALSAS = ROOT / "data/audits/revisao_periodos_v9_20261004/mercado/13_falsas_ausencias_negocio.csv"
YAHOO = ROOT / "data/research/precos_yahoo_20261003/precos.parquet"
COMPARADAS = ROOT / "data/audits/revisao_v9_20261003/retornos/janelas_comparadas.parquet"
ALERTAS = ROOT / "data/audits/revisao_v9_20261003/proventos/alertas_janela.parquet"
K = ["company_id", "formation_date"]
VALUE_TOLERANCE = 1e-8  # relativo: valores por ação mais próximos que isto são o mesmo pagamento (como em revisao_v9/comum.py)
SERIES_COLUMNS = ["provider_symbol", "date", "company_id", "share_type", "source_ticker", "isin", "close", "close_raw", "quote_factor", "volume",
                  "bdi_code", "source_file", "source_line", "source_sha256", "dist_number", "ex_marks", "distribution_changed", "bar",
                  "cash_per_share", "share_ratio", "cash_event", "ratio_event", "event_break", "events", "break_reason", "adjustment_segment",
                  "adjusted_close"]


def ensure_series():
    if not (TMP / "serie_b3_v11.parquet").exists() or not (TMP / "eventos_vinculados_v11.parquet").exists():
        S.main()


def windows():
    cols = K + ["provider_symbol", "entry", "exit", "entry_adjusted", "exit_adjusted", "return_yahoo_adj", "return_status", "technical_available",
                "entry_price_source", "return_original", "entry_adjusted_original", "exit_adjusted_original", "return_correction",
                "return_correction_evidence", "entry_traded", "exit_traded"]
    r = pl.read_parquet(FORM / "retornos_formacao.parquet", columns=cols)
    p = pl.read_parquet(FORM / "painel_formacao.parquet", columns=K + ["ticker", "share_class"])
    w = r.filter(pl.col("provider_symbol").str.ends_with(".SA")).join(p, on=K, how="left", validate="1:1")
    w = w.with_columns(
        pl.col("return_correction_evidence").is_not_null().alias("ja_corrigida_v9"),
        pl.coalesce("entry_adjusted_original", "entry_adjusted").alias("y_entry_adj"),
        pl.coalesce("exit_adjusted_original", "exit_adjusted").alias("y_exit_adj"),
        pl.coalesce("return_original", "return_yahoo_adj").alias("retorno_yahoo"),
        (pl.col("ticker") + ".B3").alias("b3_symbol"))
    base = pl.read_parquet(BASE, columns=K + ["included_main"]).with_columns(pl.col("formation_date").cast(pl.String).str.slice(0, 10).str.to_date())
    tem = pl.read_csv(TEMPORAL, infer_schema_length=0).select("company_id", pl.col("signal_date").str.to_date().alias("formation_date")).unique()
    fal = pl.read_csv(FALSAS, infer_schema_length=0).select("company_id", pl.col("formation_date").str.to_date()).unique()
    rec = S.recovered_ids()
    w = (w.join(base, on=K, how="left", validate="1:1")
         .join(tem.with_columns(pl.lit(True).alias("temporal_47")), on=K, how="left")
         .join(fal.with_columns(pl.lit(True).alias("falsa_ausencia_13")), on=K, how="left")
         .with_columns(pl.col("included_main").fill_null(False).alias("na_base_v9"), pl.col("temporal_47").fill_null(False),
                       pl.col("falsa_ausencia_13").fill_null(False),
                       pl.when(pl.col("company_id").is_in(rec)).then(pl.lit("recuperada")).otherwise(pl.lit("277")).alias("grupo_empresa"))
         .drop("included_main"))
    # Conferência das listas da v11: as 47 e as 13 precisam estar nas janelas da formação.
    allr = r.select(K + ["provider_symbol", "return_yahoo_adj", "return_status"])
    for name, lst in [("temporal_47", tem), ("falsa_ausencia_13", fal)]:
        found = lst.join(allr, on=K, how="left")
        print(name, lst.height, "na formação:", found.filter(pl.col("provider_symbol").is_not_null()).height,
              "Yahoo:", found.filter(pl.col("provider_symbol").str.ends_with(".SA")).height,
              "B3:", found.filter(pl.col("provider_symbol").str.ends_with(".B3")).height,
              "sem instrumento:", found.filter(pl.col("provider_symbol").is_null()).height)
    cmp = pl.read_parquet(COMPARADAS, columns=K + ["situacao_b3", "b3_return", "diff_pp", "faixa"]).rename(
        {"situacao_b3": "v9_situacao_b3", "b3_return": "v9_retorno_b3", "diff_pp": "v9_dif_pp", "faixa": "v9_faixa"})
    al = pl.read_parquet(ALERTAS, columns=K + ["return_cross_check"]).rename({"return_cross_check": "v9_return_cross_check"})
    return w.join(cmp, on=K, how="left", validate="1:1").join(al, on=K, how="left", validate="1:1")


def calendar():
    return pl.read_parquet(FORM / "calendario.parquet").select("date").sort("date").with_row_index("i")


def b3_series(symbols):
    s = pl.scan_parquet(TMP / "serie_b3_v11.parquet").filter(pl.col("provider_symbol").is_in(symbols)).select(SERIES_COLUMNS).collect()
    s = s.sort("provider_symbol", "date").with_columns(
        pl.col("close").shift(1).over("provider_symbol").alias("prev_close"),
        pl.col("date").shift(1).over("provider_symbol").alias("prev_date"),
        pl.col("close_raw").shift(1).over("provider_symbol").alias("prev_close_raw"))
    return s.with_columns(pl.when(pl.col("cash_per_share") > 0).then((pl.col("prev_close") / (pl.col("prev_close") - pl.col("cash_per_share"))).log())
                          .otherwise(0.0).alias("c_b3"))


def daily(w, cal, series):
    """Grade janela × pregão do calendário em [entrada, saída] com as duas séries."""
    g = (w.select(K + ["provider_symbol", "b3_symbol", "entry", "exit"])
         .join(cal.rename({"date": "entry", "i": "i0"}), on="entry", how="left")
         .join(cal.rename({"date": "exit", "i": "i1"}), on="exit", how="left"))
    bad = g.filter(pl.col("i0").is_null() | pl.col("i1").is_null())
    if bad.height:
        raise ValueError(f"entrada ou saída fora do calendário: {bad.head(5).rows()}")
    g = g.with_columns(pl.int_ranges("i0", pl.col("i1") + 1).alias("i")).explode("i").join(cal, on="i", how="left").drop("i0", "i1")
    # Yahoo: as-of para trás nas barras com fechamento e ajustado.
    y = (pl.scan_parquet(YAHOO).filter(pl.col("provider_symbol").is_in(w["provider_symbol"].unique().to_list()))
         .select("provider_symbol", pl.col("date").alias("y_date"), pl.col("close").alias("y_close"), pl.col("adjusted_close").alias("y_adj"),
                 pl.col("volume").alias("y_volume"))
         .filter(pl.col("y_close").is_not_null() & pl.col("y_adj").is_not_null()).collect().sort("y_date"))
    g = g.sort("date").join_asof(y, left_on="date", right_on="y_date", by="provider_symbol", strategy="backward")
    # B3: série preenchida no calendário da formação.
    filled = fill_calendar(series.select("provider_symbol", "date", "close", "adjusted_close", "adjustment_segment", "volume"),
                           cal.select("date"), carry=("close", "adjusted_close", "adjustment_segment"), outside="drop")
    filled = filled.rename({"provider_symbol": "b3_symbol", "close": "b_close", "adjusted_close": "b_adj", "adjustment_segment": "b_segment",
                            "volume": "b_volume", "observed_bar": "b_observed"})
    ev = series.filter(pl.col("cash_per_share") > 0).select(pl.col("provider_symbol").alias("b3_symbol"), pl.col("date").alias("next_obs"),
                                                            "c_b3", "prev_date", pl.lit(True).alias("_event_bar"))
    g = g.join(filled, on=["b3_symbol", "date"], how="left").sort(K + ["date"])
    over = K
    g = g.with_columns(pl.when(pl.col("b_observed")).then(pl.col("date")).alias("_obs")).with_columns(
        pl.col("_obs").fill_null(strategy="backward").over(over).alias("next_obs"))
    g = g.join(ev, on=["b3_symbol", "next_obs"], how="left").with_columns(pl.col("_event_bar").fill_null(False))
    first = pl.col("date") == pl.col("entry")
    g = g.with_columns(
        (pl.col("y_adj") / pl.col("y_close")).log().alias("lf_y"),
        pl.col("y_adj").log().alias("l_y"), pl.col("b_adj").log().alias("l_b"))
    g = g.with_columns(
        pl.when(~first).then(pl.col("l_y") - pl.col("l_y").shift(1).over(over)).alias("dy"),
        pl.when(~first).then(pl.col("l_b") - pl.col("l_b").shift(1).over(over)).alias("db"),
        pl.when(~first).then(pl.col("lf_y") - pl.col("lf_y").shift(1).over(over)).alias("cy"),
        pl.when(~first).then(pl.col("b_segment") != pl.col("b_segment").shift(1).over(over)).alias("seg_change"))
    g = g.with_columns((pl.col("db") - pl.col("dy")).alias("diff"),
                       # Trecho do evento: dias depois do pregão anterior da B3 até o pregão do evento, dentro da janela.
                       pl.when(pl.col("_event_bar") & ~first & (pl.col("date") > pl.col("prev_date"))).then(pl.col("next_obs")).alias("span"))
    return g.drop("_obs")


def spans(g):
    """Uma linha por trecho de evento (pregão B3 com provento em dinheiro dentro de (entrada, saída])."""
    sp = g.filter(pl.col("span").is_not_null()).group_by(K + ["span"]).agg(
        pl.col("c_b3").first(), pl.col("prev_date").first(), pl.len().alias("dias_trecho"),
        pl.col("cy").sum().alias("c_y"), pl.col("diff").sum().alias("diff_trecho"), pl.col("dy").sum().alias("dy_trecho"),
        pl.col("db").sum().alias("db_trecho"), pl.col("seg_change").any().alias("quebra_no_trecho"))
    # Lado de preço do trecho: diferença que sobra depois de tirar os proventos das duas fontes.
    return sp.with_columns((pl.col("diff_trecho") - (pl.col("c_b3") - pl.col("c_y"))).alias("preco_trecho")).rename({"span": "data_evento"})


def per_window(w, g, sp):
    ends = g.group_by(K).agg(
        pl.col("y_adj").first().alias("y_adj_entry_cal"), pl.col("y_adj").last().alias("y_adj_exit_cal"),
        pl.col("y_date").first().alias("y_bar_entry"), pl.col("y_date").last().alias("y_bar_exit"),
        pl.col("lf_y").first().alias("lf_entry"), pl.col("lf_y").last().alias("lf_exit"),
        pl.col("b_adj").first().alias("entry_adjusted_b3"), pl.col("b_adj").last().alias("exit_adjusted_b3"),
        pl.col("b_volume").first().alias("entry_volume_b3"), pl.col("b_volume").last().alias("exit_volume_b3"),
        pl.col("b_segment").first().alias("entry_segment"), pl.col("b_segment").last().alias("exit_segment"),
        pl.col("seg_change").any().alias("quebra_b3_na_janela"),
        pl.len().alias("pregoes"),
        # Fora dos trechos de evento: dias em que as duas séries ajustadas divergem e variações do fator do Yahoo.
        (pl.col("diff").abs() > 1e-6).filter(pl.col("span").is_null()).sum().alias("dias_divergentes_fora_evento"),
        pl.col("diff").abs().filter(pl.col("span").is_null()).max().alias("max_dif_fora_evento"),
        (pl.col("cy").abs() > 1e-6).filter(pl.col("span").is_null()).sum().alias("dias_fator_yahoo_fora_evento"),
        pl.col("cy").filter(pl.col("span").is_null()).sum().alias("c_y_fora_evento"))
    se = sp.group_by(K).agg(pl.len().alias("pregoes_com_provento"), pl.col("c_b3").sum().alias("C_b3"), pl.col("c_y").sum().alias("C_y_trechos"),
                            pl.col("preco_trecho").abs().max().alias("max_preco_trecho"),
                            pl.col("c_y").abs().max().alias("max_abs_c_y_trecho"),
                            pl.col("data_evento").sort().cast(pl.String).str.join(";").alias("datas_evento"))
    out = w.join(ends, on=K, how="left", validate="1:1").join(se, on=K, how="left", validate="1:1").with_columns(
        pl.col("pregoes_com_provento").fill_null(0), pl.col("C_b3").fill_null(0.0))
    same = pl.col("entry_segment") == pl.col("exit_segment")
    return out.with_columns(
        (pl.col("lf_exit") - pl.col("lf_entry")).alias("C_y"),
        pl.when(same).then(pl.col("exit_adjusted_b3") / pl.col("entry_adjusted_b3") - 1).alias("retorno_b3"),
        ((pl.col("y_adj_entry_cal") / pl.col("y_entry_adj") - 1).abs() <= 1e-9).alias("yahoo_entrada_confere"),
        ((pl.col("y_adj_exit_cal") / pl.col("y_exit_adj") - 1).abs() <= 1e-9).alias("yahoo_saida_confere")).with_columns(
        ((1 + pl.col("retorno_b3")).log() - (1 + pl.col("retorno_yahoo")).log()).alias("D_log"))


def raw_records():
    """Registros brutos de proventos da B3 ligados à companhia, com valor por ação, data com e fechamento anterior ao ex."""
    raw = pl.read_parquet(TMP / "proventos_brutos_ligados.parquet")
    return raw.with_columns(
        pl.col("typeStock").alias("share_type"), pl.col("corporateAction").alias("label"), _date("lastDatePriorEx").alias("com_date"),
        (_number("valueCash") / pl.col("quotedPerShares").cast(pl.Float64)).alias("vps"),
        _date("dateClosingPricePriorExDate").alias("pre_ex_date"), _number("closingPricePriorExDate").alias("pre_ex_close"),
        pl.col("quotedPerShares").cast(pl.Int64).alias("quoted"))


def events(w, series, sp):
    """Um registro por provento ligado num pregão de evento das janelas."""
    bound = pl.read_parquet(TMP / "eventos_vinculados_v11.parquet").filter(pl.col("kind") == "cash")
    keys = series.select("provider_symbol", "company_id", "share_type").unique()
    bars = series.filter(pl.col("cash_per_share") > 0).select(
        "provider_symbol", "date", "source_ticker", "isin", "close", "close_raw", "quote_factor", "prev_close", "prev_close_raw", "prev_date",
        "ex_marks", "distribution_changed", "dist_number", "bdi_code", "source_file", "source_line", "source_sha256", "cash_per_share", "c_b3",
        "events")
    e = bound.join(keys, on="provider_symbol", how="left").join(bars, on=["provider_symbol", "date"], how="inner")
    # Quantas vezes a série somou o mesmo pagamento no pregão (registros quase iguais viram eventos distintos).
    e = e.sort("provider_symbol", "date", "label", "com_date", "value_per_share").with_columns(
        pl.col("value_per_share").shift(1).over("provider_symbol", "date", "label", "com_date").alias("_pv"))
    e = e.with_columns((pl.col("_pv").is_null() | ((pl.col("value_per_share") - pl.col("_pv")).abs()
                                                   > VALUE_TOLERANCE * pl.max_horizontal(pl.col("value_per_share").abs(), pl.col("_pv").abs())))
                       .cast(pl.Int64).cum_sum().over("provider_symbol", "date", "label", "com_date").alias("_pay")).with_columns(
        pl.len().over("provider_symbol", "date", "label", "com_date", "_pay").alias("contagem_serie")).drop("_pv")
    raw = raw_records()
    m = e.select("provider_symbol", "date", "company_id", "share_type", "label", "com_date", "value_per_share").unique().join(
        raw.select("company_id", "share_type", "label", "com_date", "vps", "code", "coleta", "pre_ex_date", "pre_ex_close", "quoted", "dateApproval"),
        on=["company_id", "share_type", "label", "com_date"], how="left").filter(
        (pl.col("vps") - pl.col("value_per_share")).abs() <= VALUE_TOLERANCE * pl.max_horizontal(pl.col("vps").abs(), pl.col("value_per_share").abs()))
    per_code = m.group_by("provider_symbol", "date", "label", "com_date", "value_per_share", "code").agg(pl.len().alias("n"))
    agg = per_code.group_by("provider_symbol", "date", "label", "com_date", "value_per_share").agg(
        pl.col("n").sum().alias("registros_b3"), pl.col("n").max().alias("k_mesmo_codigo"), pl.col("code").sort().str.join("/").alias("codigos_b3"))
    pre = m.group_by("provider_symbol", "date", "label", "com_date", "value_per_share").agg(
        pl.col("pre_ex_date").drop_nulls().unique().sort().cast(pl.String).str.join(";").alias("b3_data_pre_ex"),
        pl.col("pre_ex_close").drop_nulls().unique().sort().cast(pl.String).str.join(";").alias("b3_fechamento_pre_ex"),
        pl.col("pre_ex_date").drop_nulls().n_unique().alias("_nd"), pl.col("pre_ex_close").drop_nulls().n_unique().alias("_nc"),
        pl.col("pre_ex_date").drop_nulls().first().alias("_pre_date"), pl.col("pre_ex_close").drop_nulls().first().alias("_pre_close"),
        pl.col("dateApproval").unique().sort().str.join(";").alias("b3_data_aprovacao"),
        pl.col("coleta").unique().sort().str.join(";").alias("coleta_b3"), pl.col("quoted").first().alias("quoted_per_shares"))
    e = e.join(agg, on=["provider_symbol", "date", "label", "com_date", "value_per_share"], how="left").join(
        pre, on=["provider_symbol", "date", "label", "com_date", "value_per_share"], how="left")
    return e


def main():
    ensure_series()
    w = windows()
    cal = calendar()
    series = b3_series(w["b3_symbol"].unique().to_list())
    missing = set(w["b3_symbol"].unique().to_list()) - set(series["provider_symbol"].unique().to_list())
    print("janelas Yahoo:", w.height, "símbolos B3 sem série:", sorted(missing))
    g = daily(w, cal, series)
    sp = spans(g)
    pw = per_window(w, g, sp)
    ev = events(w, series, sp)
    TMP.mkdir(exist_ok=True)
    g.write_parquet(TMP / "diario_janelas.parquet", compression="zstd")
    sp.write_parquet(TMP / "trechos_evento.parquet")
    pw.write_parquet(TMP / "janelas_metricas.parquet")
    ev.write_parquet(TMP / "eventos_metricas.parquet")
    print("dias", g.height, "trechos", sp.height, "janelas com provento", pw.filter(pl.col("pregoes_com_provento") > 0).height, "eventos", ev.height)


if __name__ == "__main__":
    main()
