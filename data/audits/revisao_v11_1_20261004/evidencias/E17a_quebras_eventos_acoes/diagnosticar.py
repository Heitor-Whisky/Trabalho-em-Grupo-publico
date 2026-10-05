"""E17a, passo 1: diagnóstico mecânico das janelas do grupo "acoes" da triagem v11.1 (quebra da série B3 por evento em ações sem
registro na B3, break_reason = unrecorded_stock_event).

Para cada janela (data/audits/revisao_v11_1_20261004/triagem/janelas_triagem.csv, grupo = "acoes"):
  - pontas na COTAHIST à vista v11 (fechamento bruto por ação, close_per_unit; quantidade; arquivo e linha de origem);
  - pregões da série B3 oficial em [entrada, saída] (as cinco coletas, como a triagem), com proventos em dinheiro da B3
    (cash_per_share), marcas ex, número de distribuição e motivo de quebra;
  - em cada quebra: razão de escala dos preços brutos, (P_véspera - D) / P_dia (ações novas por ação antiga implícitas, supondo
    retorno nulo no dia), e o fator de ações aplicado pelo Yahoo no dia (k_véspera / k_dia, com k = COTAHIST / fechamento do Yahoo;
    o fechamento do Yahoo é ajustado só por eventos em ações). Também a mediana de k em até 5 pregões antes e depois;
  - retorno ligado pela razão de escala (proporção inferida, sem documento) e pelo fator do Yahoo (mediana de k), pela convenção
    documental do E03b (fechamentos brutos, ações acumuladas, proventos da B3 somados em caixa por ação possuída, sem reinvestimento),
    com os eventos em ações que a B3 registrou na janela (share_ratio da série); e, com o fator do Yahoo, também na convenção
    reinvestida (a do Yahoo e da série B3), para separar o efeito da convenção.

A exceção IFCM3 2025-09-30 (tema E17c) fica marcada (fora_do_escopo) e não é diagnosticada.
Saídas (tmp/): janelas.parquet, quebras.parquet, barras.parquet e diagnostico.csv. Nada fora desta pasta é gravado.
Uso (da raiz, P314, PYTHONUTF8=1): python data/audits/revisao_v11_1_20261004/evidencias/E17a_quebras_eventos_acoes/diagnosticar.py
"""
from datetime import date, timedelta
from pathlib import Path

import polars as pl

RAIZ = Path.cwd()
PASTA = Path(__file__).resolve().parent
TMP = PASTA / "tmp"
KEY = ["company_id", "formation_date"]
TRIAGEM = RAIZ / "data/audits/revisao_v11_1_20261004/triagem/janelas_triagem.csv"
FORMACAO = RAIZ / "data/audits/formacao_v11_20261004/resultado/retornos_formacao.parquet"
FORMACAO_SEM = RAIZ / "data/audits/formacao_v11_20261004/resultado_sem_correcoes/retornos_formacao.parquet"
YAHOO = RAIZ / "data/research/precos_yahoo_v11_20261004/precos.parquet"
COTAHIST = RAIZ / "data/research/cotahist_vista_v11_20261004/anos"
SERIES = ["data/research/serie_b3_20261002/series_b3.parquet", "data/research/serie_b3_recuperadas_20261003/series_b3.parquet",
          "data/research/serie_b3_v11_20261004/series_b3.parquet", "data/research/serie_b3_sucessoes_v11_20261004/series_b3.parquet",
          "data/research/serie_b3_fictor_v11_20261004/series_b3.parquet"]
FORA = {("BR_CVM_025747", "2025-09-30"): "IFCM3 2025-09-30: tema E17c"}
COLS_SERIE = ["provider_symbol", "date", "source_ticker", "isin", "close", "volume", "dist_number", "cash_per_share", "share_ratio",
              "events", "ex_marks", "distribution_changed", "break_reason", "adjustment_segment"]


def janelas():
    t = pl.read_csv(TRIAGEM, infer_schema_length=0).filter(pl.col("grupo") == "acoes")
    assert t.height == 74 and t["company_id"].n_unique() == 46, (t.height, t["company_id"].n_unique())
    cols = KEY + ["provider_symbol", "entry", "exit", "return_yahoo_adj", "entry_adjusted", "exit_adjusted", "entry_close", "exit_close",
                  "technical_available", "entry_price_source", "return_status", "return_correction_type"]
    f = pl.read_parquet(FORMACAO, columns=cols).with_columns(pl.col("formation_date").cast(pl.String))
    f0 = pl.read_parquet(FORMACAO_SEM, columns=KEY + ["provider_symbol", "entry", "exit", "return_yahoo_adj"]).with_columns(
        pl.col("formation_date").cast(pl.String)).rename({"provider_symbol": "ps0", "entry": "e0", "exit": "x0", "return_yahoo_adj": "r0"})
    w = t.select(KEY + ["ticker", "predecessor_ticker", "company_name", "new_v11", "b3_symbol", "datas_quebra", "marcas_ex", "eventos_b3"]).join(
        f, on=KEY, how="left").join(f0, on=KEY, how="left")
    assert w["provider_symbol"].null_count() == 0
    # O retorno do provedor é o mesmo com e sem correções (nenhum tema corrigiu estas janelas).
    assert w.filter((pl.col("provider_symbol") != pl.col("ps0")) | (pl.col("entry") != pl.col("e0")) | (pl.col("exit") != pl.col("x0"))
                    | ((pl.col("return_yahoo_adj") - pl.col("r0")).abs() > 1e-12)).height == 0
    assert w["return_correction_type"].null_count() == w.height
    return w.drop("ps0", "e0", "x0", "r0", "return_correction_type")


def serie(simbolos):
    partes = []
    for i, s in enumerate(SERIES):
        x = pl.scan_parquet(RAIZ / s).filter(pl.col("provider_symbol").is_in(simbolos)).select(COLS_SERIE).collect()
        partes.append(x.with_columns(pl.lit(i).alias("_ordem"), pl.lit(s).alias("arquivo_serie")))
    b = pl.concat(partes)
    dup = b.group_by("provider_symbol", "date").agg(pl.len().alias("n"), pl.col("close").n_unique().alias("nc"))
    assert dup.filter(pl.col("nc") > 1).height == 0, "séries com fechamentos diferentes no mesmo pregão"
    return b.sort("_ordem").unique(["provider_symbol", "date"], keep="first").drop("_ordem").sort("provider_symbol", "date")


def cotahist(tickers, d0, d1):
    partes = []
    for ano in range(d0.year, d1.year + 1):
        partes.append(pl.scan_parquet(COTAHIST / f"COTAHIST_VISTA_{ano}.parquet").filter(
            pl.col("ticker").is_in(tickers) & (pl.col("date") >= d0.isoformat()) & (pl.col("date") <= d1.isoformat()) & (pl.col("market_type_code") == "010")).select(
            "date", "ticker", "bdi_code", "share_spec", "close_per_unit", "quantity", "dist_number", "isin", "quote_factor", "source_file",
            "source_line").collect())
    return pl.concat(partes).with_columns(pl.col("date").str.to_date())


def ligar(p0, p1, eventos, proventos):
    """Retorno ligado pela convenção documental do E03b: (P1 * prod(razões) + soma de D_j * ações possuídas no ex de j) / P0 - 1,
    sem reinvestimento. eventos: lista (data ex, razão = ações novas por ação antiga); proventos: lista (data ex, valor por ação
    vigente, por_acao_nova), em que por_acao_nova diz se um provento com ex no mesmo pregão de um evento é por ação depois do evento
    (por padrão, não: data com igual ou anterior à do evento, como a série B3 trata). Devolve (retorno, caixa por ação inicial)."""
    total = 1.0
    for _, r in eventos:
        total *= r
    caixa = 0.0
    for d, valor, nova in proventos:
        acum = 1.0
        for de, r in eventos:
            if de < d or (de == d and nova):
                acum *= r
        caixa += valor * acum
    return (p1 * total + caixa) / p0 - 1, caixa


def ligar_reinvestido(barras, eventos, novas=()):
    """Mesma ligação na convenção do Yahoo e da série B3 (provento reinvestido no ex): produto de P_t * r_t / (P_{t-1} - D_t) nos
    pregões da B3 de (entrada, saída]. barras: lista (data, P, D) ordenada, começando na entrada. novas: datas em que o provento do
    pregão é por ação depois do evento (D vira D * r_t)."""
    razao = dict(eventos)
    g = 1.0
    for (_, pa, _), (d, p, dv) in zip(barras[:-1], barras[1:]):
        r = razao.get(d, 1.0)
        g *= p * r / (pa - (dv * r if d in novas else dv))
    return g - 1


def main():
    TMP.mkdir(exist_ok=True)
    w = janelas()
    simb = w["b3_symbol"].unique().to_list()
    b = serie(simb)
    y = pl.scan_parquet(YAHOO).filter(pl.col("provider_symbol").is_in(w["provider_symbol"].unique().to_list())).select(
        "provider_symbol", "date", pl.col("close").alias("y_close"), pl.col("adjusted_close").alias("y_adj"), pl.col("volume").alias("y_vol")).collect()
    linhas, qlinhas, blinhas = [], [], []
    for r in w.iter_rows(named=True):
        chave = (r["company_id"], r["formation_date"])
        base = {k: r[k] for k in KEY} | {"ticker": r["ticker"], "provider_symbol": r["provider_symbol"], "b3_symbol": r["b3_symbol"],
                                          "entry": r["entry"], "exit": r["exit"], "retorno_yahoo": r["return_yahoo_adj"]}
        if chave in FORA:
            linhas.append(base | {"fora_do_escopo": FORA[chave]})
            continue
        e, x = r["entry"], r["exit"]
        bb = b.filter((pl.col("provider_symbol") == r["b3_symbol"]) & (pl.col("date") >= e - timedelta(days=15)) & (pl.col("date") <= x)).sort("date")
        tick = bb["source_ticker"].unique().to_list()
        c = cotahist(tick, e - timedelta(days=15), x)
        bb = bb.join(c.rename({"ticker": "source_ticker", "dist_number": "c_dist", "isin": "c_isin"}), on=["source_ticker", "date"], how="left")
        bb = bb.join(y.filter(pl.col("provider_symbol") == r["provider_symbol"]).drop("provider_symbol"), on="date", how="left")
        bb = bb.with_columns((pl.col("close_per_unit") / pl.col("y_close")).alias("k"))
        win = bb.filter((pl.col("date") >= e) & (pl.col("date") <= x))
        blinhas.append(win.with_columns(pl.lit(r["company_id"]).alias("company_id"), pl.lit(r["formation_date"]).alias("formation_date")))
        pe = win.filter(pl.col("date") == e)
        px = win.filter(pl.col("date") == x)
        p0 = pe["close_per_unit"][0] if pe.height else None
        p1 = px["close_per_unit"][0] if px.height else None
        dentro = bb.filter((pl.col("date") > e) & (pl.col("date") <= x))
        prov = [(d, v, False) for d, v in dentro.filter(pl.col("cash_per_share") > 0).select("date", "cash_per_share").rows()]
        registrados = [(d, v) for d, v in dentro.filter(pl.col("share_ratio") != 1).select("date", "share_ratio").rows()]
        qs = dentro.filter(pl.col("break_reason").is_not_null())
        datas_q, esc, yr, ym = [], [], [], []
        for q in qs.iter_rows(named=True):
            antes = bb.filter(pl.col("date") < q["date"]).tail(1).to_dicts()[0]
            escala = (antes["close_per_unit"] - q["cash_per_share"]) / q["close_per_unit"]
            fator_y = antes["k"] / q["k"] if antes["k"] and q["k"] else None
            k_antes = bb.filter(pl.col("date") < q["date"]).tail(5)["k"].median()
            k_depois = bb.filter(pl.col("date") >= q["date"]).head(5)["k"].median()
            fator_ym = (k_antes / k_depois) if k_antes and k_depois else None
            datas_q.append(q["date"]); esc.append(escala); yr.append(fator_y); ym.append(fator_ym)
            qlinhas.append(base | {"data_quebra": q["date"], "motivo": q["break_reason"], "ticker_dia": q["source_ticker"], "marcas_ex": q["ex_marks"],
                                   "share_spec": q["share_spec"], "dist_antes": antes["c_dist"], "dist_dia": q["c_dist"], "eventos_b3": q["events"],
                                   "provento_b3_dia": q["cash_per_share"], "data_vespera": antes["date"], "p_vespera": antes["close_per_unit"],
                                   "p_dia": q["close_per_unit"], "q_dia": q["quantity"], "proporcao_escala": escala,
                                   "fator_yahoo_dia": fator_y, "fator_yahoo_mediana": fator_ym,
                                   "y_close_vespera": antes["y_close"], "y_close_dia": q["y_close"], "y_vol_dia": q["y_vol"]})
        ok = p0 is not None and p1 is not None
        barras = [(d, p, v) for d, p, v in win.filter(pl.col("close_per_unit").is_not_null()).select("date", "close_per_unit", "cash_per_share").rows()]
        ev_esc = sorted(registrados + list(zip(datas_q, esc)))
        ev_y = sorted(registrados + list(zip(datas_q, ym))) if all(v is not None for v in ym) else None
        lig_esc = ligar(p0, p1, ev_esc, prov)[0] if ok else None
        lig_y = ligar(p0, p1, ev_y, prov)[0] if ok and ev_y else None
        lig_y_rei = ligar_reinvestido(barras, ev_y) if ok and ev_y and barras[0][0] == e else None
        sem = ligar(p0, p1, registrados, prov)[0] if ok else None
        linhas.append(base | {"fora_do_escopo": None, "ticker_entrada": pe["source_ticker"][0] if pe.height else None,
                              "ticker_saida": px["source_ticker"][0] if px.height else None, "p_entrada": p0, "p_saida": p1,
                              "q_entrada": pe["quantity"][0] if pe.height else None, "q_saida": px["quantity"][0] if px.height else None,
                              "n_quebras": qs.height, "datas_quebra": "; ".join(map(str, datas_q)),
                              "proventos_b3": "; ".join(f"{d} {v:.9f}" for d, v, _ in prov), "soma_proventos_b3": sum(v for _, v, _ in prov),
                              "proporcao_escala": "; ".join(f"{v:.6f}" for v in esc), "fator_yahoo": "; ".join(f"{v:.6f}" if v else "NA" for v in yr),
                              "fator_yahoo_mediana": "; ".join(f"{v:.6f}" if v else "NA" for v in ym),
                              "eventos_registrados_b3": "; ".join(f"{d} {v:.9f}" for d, v in registrados),
                              "retorno_bruto_sem_evento": sem, "retorno_ligado_escala": lig_esc, "retorno_ligado_fator_yahoo": lig_y,
                              "retorno_ligado_fator_yahoo_reinvestido": lig_y_rei,
                              "dif_escala_pp": (lig_esc - r["return_yahoo_adj"]) * 100 if lig_esc is not None else None,
                              "dif_fator_yahoo_pp": (lig_y - r["return_yahoo_adj"]) * 100 if lig_y is not None else None,
                              "dif_fator_yahoo_reinvestido_pp": (lig_y_rei - r["return_yahoo_adj"]) * 100 if lig_y_rei is not None else None})
    j = pl.DataFrame(linhas, infer_schema_length=None)
    q = pl.DataFrame(qlinhas, infer_schema_length=None)
    j.write_parquet(TMP / "janelas.parquet")
    q.write_parquet(TMP / "quebras.parquet")
    pl.concat(blinhas, how="diagonal_relaxed").write_parquet(TMP / "barras.parquet")
    j.write_csv(TMP / "diagnostico.csv")
    with pl.Config(tbl_rows=100, tbl_cols=20, tbl_width_chars=260, fmt_str_lengths=40):
        print(j.select("ticker", "formation_date", "datas_quebra", "eventos_registrados_b3", "proporcao_escala", "fator_yahoo_mediana", "retorno_yahoo",
                       "dif_escala_pp", "dif_fator_yahoo_pp", "dif_fator_yahoo_reinvestido_pp", "q_saida"))


if __name__ == "__main__":
    main()
