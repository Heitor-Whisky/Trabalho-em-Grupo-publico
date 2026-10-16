"""E14: efeito da regra geral "a COTAHIST prevalece sobre o volume do Yahoo" (medição, sem mudar código).

Executar da raiz do projeto:
    python data/audits/revisao_v11_20261004/evidencias/E14_cotahist_vs_yahoo/medir_e14.py

O que faz (só leitura dos insumos; grava somente na pasta desta evidência):
0. Reconstrói os insumos da formação v9 como `assemble` faz (Yahoo sem o ^BVSP, calendário de mercado,
   séries B3 suplementares) com a cópia congelada do módulo que gerou a v9 (ref/formation_panel_v9.py,
   sha256 igual ao `code` do manifesto) e confere que reproduz candidatos_liquidez, a seleção e os retornos.
1. Monta, por símbolo candidato, os pregões da COTAHIST à vista (v11, 2010 a 01/10/2026) com a linhagem
   da série B3 (ticker antigo até o primeiro pregão do novo) e a política de BDI do grupo:
   v1 = 02, 05, 06, 07, 08 (as 277); v2 = v1 + 58 (as 58 recuperadas).
2. (a) Liquidez: troca só o volume (presença = pregões do calendário com negócio na COTAHIST); a cobertura
   continua a do Yahoo (preço). Variantes: A1 = só a presença; A2 = presença e volume financeiro médio (R$
   da COTAHIST) no desempate. Seleção de papel refeita com `select_instruments`.
3. (b) Pontas: negócio na entrada e na saída pela COTAHIST (`build_returns` com o volume trocado), com as
   23 correções da v9 aplicadas como na formação.
4. Efeito na base: refaz os motivos de mercado e a maturação (4 datas anteriores elegíveis na formação)
   e confere que reproduz as 8.679 linhas incluídas da v9 antes de simular os cenários.
5. Sentido inverso e direto por pregão (Yahoo com volume e COTAHIST sem negócio, e o contrário).
"""
import hashlib
import importlib.util
import json
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import numpy as np
import polars as pl

ROOT = Path.cwd()
E = ROOT / "data/audits/revisao_v11_20261004/evidencias/E14_cotahist_vs_yahoo"
T = E / "tabelas"
T.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(ROOT))
spec = importlib.util.spec_from_file_location("formation_panel_v9", E / "ref/formation_panel_v9.py")
fp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fp)

F9 = ROOT / "data/audits/formacao_v9_20261003"
B9 = ROOT / "data/exports/mestrado_didatico_v9_20261003"
COT = ROOT / "data/research/cotahist_vista_v11_20261004/anos"
CORR = ROOT / "data/audits/revisao_v9_20261003/retornos/correcoes.parquet"
PREP_CFG = ROOT / "examples/prepare_didactic_panel_v9.json"
KEY = fp.KEY
BDI_V1 = ["02", "05", "06", "07", "08"]
BDI_V2 = BDI_V1 + ["58"]
MARKET_REASONS = ["liquidity_unavailable_or_below_threshold", "instrument_or_return_unavailable", "invalid_prices_or_dates", "endpoint_not_observed"]
RETURN_STEPS = {"instrument_or_return_unavailable", "benchmark_unavailable", "invalid_prices_or_dates", "endpoint_not_observed",
                "b3_endpoint_not_observed", "return_suspended"}
MATURITY = "insufficient_prior_history"
CHECKS = {}


def sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def check(name, ok, detail=None):
    CHECKS[name] = {"ok": bool(ok), **({"detalhe": detail} if detail is not None else {})}
    print(("OK   " if ok else "FALHA") + " " + name + ("" if detail is None else f" -> {detail}"))


def frames_equal(a, b, cols, keys, tol=1e-9):
    """Linhas diferentes entre a e b nas colunas `cols` (floats com tolerância relativa)."""
    j = a.select(keys + cols).join(b.select(keys + cols), on=keys, how="full", suffix="_b", coalesce=True, nulls_equal=True)
    bad = pl.lit(False)
    for c in cols:
        x, y = pl.col(c), pl.col(c + "_b")
        if a.schema[c] in (pl.Float64, pl.Float32):
            diff = ((x - y).abs() > tol * (1 + y.abs())).fill_null(False) | (x.is_null() != y.is_null())
        else:
            diff = (x != y).fill_null(False) | (x.is_null() != y.is_null())
        bad = bad | diff
    return j.filter(bad)


# ---------------------------------------------------------------- 0. insumos da formação v9
def load_inputs():
    cfg = json.loads((F9 / "formacao.json").read_text("utf8"))
    policy = cfg["instrument_policy"]
    dates = fp.formation_dates(date.fromisoformat(cfg["formation_start"]), date.fromisoformat(cfg["formation_end"]))
    candidates = fp.load_candidates(F9 / "candidatos/candidatos.csv")
    yahoo = pl.read_parquet(ROOT / "data/research/precos_yahoo_20261003/precos.parquet")
    yahoo = yahoo.filter(pl.col("provider_symbol") != cfg["benchmark_symbol"])
    calendar = fp.market_calendar(yahoo, cfg["minimum_symbols_per_day"])
    cal9 = pl.read_parquet(F9 / "resultado/calendario.parquet")
    check("calendario_igual_v9", calendar.equals(cal9), {"datas": calendar.height})
    supplementary = pl.read_parquet(F9 / "candidatos/series_b3_sem_yahoo.parquet")
    prices = fp.with_supplementary(yahoo, supplementary, calendar)
    corrections = fp.load_return_corrections(CORR)
    return cfg, policy, dates, candidates, prices, calendar, corrections


PANEL_COLS = KEY + ["next_formation_date", "instrument_id", "ticker", "isin", "provider_symbol", "share_class", "selection_status", "selection_reason",
                    "presence", "coverage_fraction", "full_history", "calculable", "mean_daily_volume", "liquidity_95", "traded_sessions",
                    "expected_sessions", "occurrence_start", "occurrence_end", "window_end", "candidate_ticker", "candidate_count", "eligible_count",
                    "entry_3m", "exit_3m", "target_3m", "return_status_3m", "entry_traded_3m", "exit_traded_3m", "technical_available_3m",
                    "return_yahoo_adj_3m", "entry_adjusted_3m", "exit_adjusted_3m", "entry_price_source_3m", "return_correction_3m", "name"]


# ---------------------------------------------------------------- 1. COTAHIST por linhagem
def lineages(candidates):
    lin = candidates.select("company_id", "ticker", "provider_symbol", "predecessor_ticker", "isin").unique()
    multi = lin.group_by("provider_symbol").agg(pl.col("predecessor_ticker").drop_nulls().n_unique().alias("n"), pl.col("company_id").n_unique().alias("c"))
    check("linhagem_unica_por_simbolo", multi.filter((pl.col("n") > 1) | (pl.col("c") > 1)).height == 0,
          multi.filter((pl.col("n") > 1) | (pl.col("c") > 1)).rows())
    return (lin.sort("predecessor_ticker", nulls_last=True).group_by("provider_symbol", maintain_order=True)
            .agg(pl.col("company_id").first(), pl.col("ticker").first(), pl.col("predecessor_ticker").first(), pl.col("isin").first()))


def cotahist_quotes(tickers):
    files = sorted(COT.glob("COTAHIST_VISTA_*.parquet"))
    q = (pl.scan_parquet(files).filter(pl.col("ticker").is_in(sorted(tickers)))
         .select(pl.col("date").str.to_date(), "ticker", "isin", "bdi_code", "quantity", pl.col("volume").alias("fin_volume"), "trades_count", "share_spec")
         .collect())
    return q, {f.name: sha(f) for f in files}


def lineage_bars(lin, quotes, bdi_of_company):
    """Pregões de cada símbolo pela regra de `serie_b3/construir.py::series_bars`, já filtrados pelo BDI."""
    by_ticker = {k[0]: v for k, v in quotes.partition_by("ticker", as_dict=True).items()}
    parts = []
    for r in lin.iter_rows(named=True):
        bdis = bdi_of_company(r["company_id"])
        chain = (r["predecessor_ticker"].split(">") if r["predecessor_ticker"] else []) + [r["ticker"]]
        later = None
        for source in reversed(chain):
            bars = by_ticker.get(source)
            if bars is None:
                continue
            bars = bars.filter(pl.col("bdi_code").is_in(bdis))
            if later is not None:
                bars = bars.filter(pl.col("date") < later)
            if bars.height:
                later = bars["date"].min()
                parts.append(bars.with_columns(pl.lit(r["provider_symbol"]).alias("provider_symbol"), pl.col("ticker").alias("source_ticker"),
                                               pl.lit(r["isin"]).alias("candidate_isin"), pl.lit(r["ticker"]).alias("candidate_ticker")))
    out = pl.concat(parts).drop("ticker").sort("provider_symbol", "date")
    if out.select("provider_symbol", "date").is_duplicated().any():
        raise ValueError("Pregão repetido na linhagem")
    return out


def swapped(prices, bars, financial):
    """Preços da formação com o volume trocado pela COTAHIST (0 sem negócio). Com `financial`, volume = R$ e
    close = 1, para que close x volume seja o volume financeiro da B3; o preço ajustado não muda."""
    v = bars.select("provider_symbol", "date", pl.col("fin_volume" if financial else "quantity").cast(pl.Float64).alias("_v"))
    out = prices.join(v, on=["provider_symbol", "date"], how="left").with_columns(pl.col("_v").fill_null(0.0).alias("volume")).drop("_v")
    if financial:
        out = out.with_columns(pl.lit(1.0).alias("close"))
    return out


# ---------------------------------------------------------------- retornos e motivos de mercado
def returns_for(selection, nfd, prices, calendar, corrections, strict):
    frame = selection.select(KEY + ["instrument_id", "provider_symbol"]).join(nfd, on=KEY, how="left")
    r, _ = fp.build_returns(frame, prices, calendar)
    r = fp.apply_return_corrections(r, corrections, strict=strict)
    return r.select(KEY + ["provider_symbol", "entry", "exit", "target", "return_yahoo_adj", "entry_adjusted", "exit_adjusted", "technical_available",
                           "entry_traded", "exit_traded", "return_status", "entry_price_source"])


def market_reasons(sel, ret, minimum_presence, minimum_coverage):
    """Motivos de mercado da preparação (estimation_preparation.audit_panel), recalculados de seleção e retorno."""
    d = sel.select(KEY + ["selection_status", "instrument_id", "provider_symbol", "presence", "coverage_fraction", "full_history", "calculable",
                          "occurrence_start", "occurrence_end"]).join(ret.drop("provider_symbol"), on=KEY, how="left").join(
        NFD, on=KEY, how="left")
    fin = lambda c: pl.col(c).is_not_null() & pl.col(c).is_finite()
    liquidity = ~((pl.col("presence") >= minimum_presence) & (pl.col("coverage_fraction") >= minimum_coverage) & (pl.col("full_history") == True)
                  & (pl.col("calculable") == True)).fill_null(False)
    available = (fin("return_yahoo_adj") & (pl.col("technical_available") == True)).fill_null(False)
    validprices = (fin("entry_adjusted") & (pl.col("entry_adjusted") > 0) & fin("exit_adjusted") & (pl.col("exit_adjusted") > 0)).fill_null(False)
    validtimes = ((pl.col("entry") > pl.col("formation_date")) & (pl.col("exit") >= pl.col("target")) & (pl.col("target") > pl.col("entry"))
                  & (pl.col("target") == pl.col("next_formation_date"))).fill_null(False)
    inside = ((pl.col("entry") >= pl.col("occurrence_start").str.to_date(strict=False)) & (pl.col("exit") <= pl.col("occurrence_end").str.to_date(strict=False))).fill_null(False)
    identity = (pl.col("instrument_id").is_not_null() & pl.col("provider_symbol").is_not_null() & (pl.col("selection_status") == "selected")).fill_null(False)
    ratio = pl.col("exit_adjusted") / pl.col("entry_adjusted") - 1
    match = ((pl.col("return_yahoo_adj") - ratio).abs() <= 1e-10 + 1e-10 * ratio.abs()).fill_null(False)
    invalid = ~(validprices & validtimes & inside & identity & match)
    endpoint = ~((pl.col("entry_traded") == True) & (pl.col("exit_traded") == True)).fill_null(False)
    return d.select(*KEY, liquidity.alias(MARKET_REASONS[0]), (~available).alias(MARKET_REASONS[1]), invalid.alias(MARKET_REASONS[2]),
                    endpoint.alias(MARKET_REASONS[3]))


def simulate_inclusion(base_reasons, mreasons, minimum):
    """Motivos não-de-mercado da v9 + motivos de mercado do cenário; maturação como `formation_eligible`:
    linha 'pool' = só motivos dependentes do retorno; madura = >= `minimum` datas anteriores 'pool' da companhia."""
    d = base_reasons.join(mreasons, on=KEY, how="left").sort(KEY)
    extra = pl.concat_list([pl.when(pl.col(m)).then(pl.lit(m)).otherwise(pl.lit(None, pl.String)) for m in MARKET_REASONS]).list.drop_nulls()
    d = d.with_columns(pl.concat_list([pl.col("other_reasons"), extra]).alias("reasons_wo_maturity"))
    d = d.with_columns(pl.col("reasons_wo_maturity").list.eval(~pl.element().is_in(list(RETURN_STEPS))).list.any().not_().alias("pool"))
    d = d.with_columns(pl.col("pool").cast(pl.Int64).cum_sum().over("company_id").alias("_c"))
    d = d.with_columns((pl.col("_c") - pl.col("pool").cast(pl.Int64)).alias("prior_pool"))
    d = d.with_columns((pl.col("pool") & (pl.col("prior_pool") < minimum)).alias("immature"))
    d = d.with_columns(((pl.col("reasons_wo_maturity").list.len() == 0) & ~pl.col("immature")).alias("included"),
                       (pl.col("pool") & ~pl.col("immature")).alias("formation_eligible_sim"))
    return d.drop("_c")


# ---------------------------------------------------------------- execução
def main():
    t0 = datetime.now(timezone.utc)
    cfg, policy, dates, candidates, prices, calendar, corrections = load_inputs()
    prep = json.loads(PREP_CFG.read_text("utf8"))
    minimum_presence, minimum_coverage, minimum_prior = prep["minimum_presence"], prep["minimum_liquidity_coverage"], prep["minimum_prior_usable_quarters"]
    panel = pl.read_parquet(F9 / "resultado/painel_formacao.parquet", columns=PANEL_COLS)
    global NFD
    NFD = panel.select(KEY + ["next_formation_date"])
    keys = panel.select(KEY)
    liq9 = pl.read_parquet(F9 / "resultado/candidatos_liquidez.parquet")

    # Grupos e política de BDI
    obs = pl.read_parquet(B9 / "observacoes_auditadas.parquet", columns=KEY + ["recovered_company", "exclusion_reasons", "included_main", "formation_eligible"])
    obs = obs.with_columns(pl.col("formation_date").cast(pl.Date))
    group = obs.group_by("company_id").agg(pl.col("recovered_company").first())
    rec = set(group.filter(pl.col("recovered_company"))["company_id"].to_list())
    check("grupos_277_58", (group.height - len(rec), len(rec)) == (277, 58), {"277": group.height - len(rec), "58": len(rec)})
    check("candidatos_com_grupo", set(candidates["company_id"].unique().to_list()) <= set(group["company_id"].to_list()))
    pol = lambda c: BDI_V2 if c in rec else BDI_V1

    # Portão 1: liquidez dos candidatos
    m_y = fp.yahoo_liquidity(candidates, prices, calendar, dates, policy)
    ck = ["company_id", "ticker", "valid_from", "formation_date"]
    diff = frames_equal(m_y, liq9, [c for c in liq9.columns if c not in ck], ck)
    check("portao1_liquidez_reproduz_v9", diff.height == 0 and m_y.height == liq9.height, {"linhas": m_y.height, "diferentes": diff.height})
    # Portão 2: seleção
    s_y = fp.select_instruments(m_y, keys, policy)
    diff = frames_equal(s_y, panel, ["ticker", "provider_symbol", "selection_status", "selection_reason", "presence", "mean_daily_volume"], KEY)
    check("portao2_selecao_reproduz_v9", diff.height == 0, {"linhas": s_y.height, "diferentes": diff.height})
    # Portão 3: retornos (com as 23 correções)
    r_y = returns_for(s_y, NFD, prices, calendar, corrections, strict=True)
    pr = panel.select(KEY + [pl.col(c + "_3m").alias(c) for c in ["entry", "exit", "return_status", "entry_traded", "exit_traded", "technical_available",
                                                                    "return_yahoo_adj"]])
    diff = frames_equal(r_y, pr, ["entry", "exit", "return_status", "entry_traded", "exit_traded", "technical_available", "return_yahoo_adj"], KEY)
    check("portao3_retornos_reproduz_v9", diff.height == 0, {"linhas": r_y.height, "diferentes": diff.height})

    # 1. COTAHIST por linhagem
    lin = lineages(candidates)
    tickers = set(lin["ticker"].to_list()) | {t for p in lin["predecessor_ticker"].drop_nulls().to_list() for t in p.split(">")}
    quotes, cot_files = cotahist_quotes(tickers)
    bars_pol = lineage_bars(lin, quotes, pol)
    bars_v2 = lineage_bars(lin, quotes, lambda c: BDI_V2)
    bars_all = lineage_bars(lin, quotes, lambda c: sorted(quotes["bdi_code"].unique().to_list()))
    print("BDI nos pregões dos tickers candidatos:", quotes.group_by("bdi_code").len().sort("bdi_code").rows())
    # ISIN dos pregões ligados contra o ISIN do candidato (diagnóstico)
    isin = (bars_pol.with_columns((pl.col("source_ticker") == pl.col("candidate_ticker")).alias("ticker_proprio"))
            .group_by("provider_symbol", "candidate_ticker", "candidate_isin", "source_ticker", "ticker_proprio", "isin")
            .agg(pl.len().alias("pregoes"), pl.col("date").min().alias("primeiro"), pl.col("date").max().alias("ultimo")).sort("provider_symbol", "primeiro"))
    isin.write_csv(T / "isin_pregoes_ligados.csv")
    own_other = isin.filter(pl.col("ticker_proprio") & (pl.col("isin") != pl.col("candidate_isin")))

    # 2. (a) liquidez pela COTAHIST
    p_q = swapped(prices, bars_pol, financial=False)
    p_f = swapped(prices, bars_pol, financial=True)
    m_c = fp.yahoo_liquidity(candidates, p_f, calendar, dates, policy)        # presença e R$ da COTAHIST (política do grupo)
    m_v2 = fp.yahoo_liquidity(candidates, swapped(prices, bars_v2, True), calendar, dates, policy)  # diagnóstico: v2 para todas
    m_all = fp.yahoo_liquidity(candidates, swapped(prices, bars_all, True), calendar, dates, policy)  # diagnóstico: qualquer BDI
    m_v1 = fp.yahoo_liquidity(candidates, swapped(prices, lineage_bars(lin, quotes, lambda c: BDI_V1), True), calendar, dates, policy)  # diagnóstico: v1 para todas
    same = lambda a, b, c: frames_equal(a, b, [c], ck).height
    check("cotahist_nao_muda_janela_cobertura", all(same(m_c, m_y, c) == 0 for c in ["expected_sessions", "covered_sessions", "coverage_fraction",
                                                                                    "full_history", "calculable", "effective_from"]))
    # Portão 4: candidatos com série B3 já mediam a presença na COTAHIST da mesma política
    b3 = m_y.filter(pl.col("price_source") == fp.B3_SOURCE)
    d4 = frames_equal(m_c.filter(pl.col("price_source") == fp.B3_SOURCE), b3, ["traded_sessions"], ck)
    check("portao4_series_b3_mesma_presenca", d4.height == 0, {"linhas_b3": b3.height, "diferentes": d4.height,
                                                              "exemplos": d4.head(10).select(ck + ["traded_sessions", "traded_sessions_b"]).rows()})
    a1 = m_y.drop("presence", "traded_sessions", "liquidity_95").join(m_c.select(ck + ["presence", "traded_sessions", "liquidity_95"]), on=ck, how="left").select(m_y.columns)
    a2 = m_c
    s_a1 = fp.select_instruments(a1, keys, policy)
    s_a2 = fp.select_instruments(a2, keys, policy)

    liq = (m_y.select(ck + ["isin", "share_class", "provider_symbol", "price_source", "expected_sessions", "covered_sessions", "coverage_fraction", "full_history",
                            "calculable", pl.col("traded_sessions").alias("pregoes_yahoo"), pl.col("presence").alias("presenca_yahoo"),
                            pl.col("liquidity_95").alias("liquidez_yahoo"), pl.col("mean_daily_volume").alias("volume_medio_yahoo")])
           .join(m_c.select(ck + [pl.col("traded_sessions").alias("pregoes_cotahist"), pl.col("presence").alias("presenca_cotahist"),
                                  pl.col("liquidity_95").alias("liquidez_cotahist"), pl.col("mean_daily_volume").alias("volume_medio_cotahist")]), on=ck)
           .join(m_v2.select(ck + [pl.col("traded_sessions").alias("pregoes_cotahist_v2_todas"), pl.col("liquidity_95").alias("liquidez_cotahist_v2_todas")]), on=ck)
           .join(m_all.select(ck + [pl.col("traded_sessions").alias("pregoes_cotahist_qualquer_bdi"), pl.col("liquidity_95").alias("liquidez_cotahist_qualquer_bdi")]), on=ck)
           .join(m_v1.select(ck + [pl.col("traded_sessions").alias("pregoes_cotahist_v1_todas"), pl.col("liquidity_95").alias("liquidez_cotahist_v1_todas")]), on=ck)
           .with_columns(pl.col("company_id").is_in(sorted(rec)).alias("recuperada"),
                         pl.when(pl.col("company_id").is_in(sorted(rec))).then(pl.lit("v2")).otherwise(pl.lit("v1")).alias("politica_bdi"),
                         (pl.col("pregoes_cotahist") - pl.col("pregoes_yahoo")).alias("dif_pregoes"),
                         pl.when(pl.col("liquidez_yahoo") == pl.col("liquidez_cotahist")).then(pl.lit("igual"))
                         .when(pl.col("liquidez_cotahist")).then(pl.lit("ganha")).otherwise(pl.lit("perde")).alias("liquidez_muda")))
    liq.write_parquet(T / "liquidez_candidatos.parquet")

    # 3. (b) pontas e cenários combinados
    r_b = returns_for(s_y, NFD, p_q, calendar, corrections, strict=True)
    r_a1 = returns_for(s_a1, NFD, prices, calendar, corrections, strict=False)
    r_a1b = returns_for(s_a1, NFD, p_q, calendar, corrections, strict=False)
    r_a2b = returns_for(s_a2, NFD, p_q, calendar, corrections, strict=False)
    scen = {"v9": (s_y, r_y), "b": (s_y, r_b), "a1": (s_a1, r_a1), "a1b": (s_a1, r_a1b), "a2b": (s_a2, r_a2b)}

    # 4. base: motivos de mercado e maturação
    other = obs.select(KEY + [pl.col("exclusion_reasons").list.eval(pl.element().filter(~pl.element().is_in(MARKET_REASONS + [MATURITY]))).alias("other_reasons"),
                              "included_main", "formation_eligible", pl.col("exclusion_reasons").alias("reasons_v9")])
    m9 = market_reasons(s_y, r_y, minimum_presence, minimum_coverage)
    chk = other.join(m9, on=KEY).with_columns([pl.col("reasons_v9").list.contains(m).alias("_v9_" + m) for m in MARKET_REASONS])
    bad = {m: int(chk.filter(pl.col(m) != pl.col("_v9_" + m)).height) for m in MARKET_REASONS}
    check("portao5_motivos_de_mercado_reproduzem_v9", sum(bad.values()) == 0, bad)
    sims = {k: simulate_inclusion(other.select(KEY + ["other_reasons"]), market_reasons(s, r, minimum_presence, minimum_coverage), minimum_prior)
            for k, (s, r) in scen.items()}
    v9sim = sims["v9"].join(other.select(KEY + ["included_main", "formation_eligible", "reasons_v9"]), on=KEY)
    check("portao6_inclusao_reproduz_8679", int(v9sim["included"].sum()) == 8679 and v9sim.filter(pl.col("included") != pl.col("included_main")).height == 0,
          {"incluidas_sim": int(v9sim["included"].sum()), "divergentes": v9sim.filter(pl.col("included") != pl.col("included_main")).height,
           "maturacao_divergente": v9sim.filter(pl.col("immature") != pl.col("reasons_v9").list.contains(MATURITY)).height,
           "formation_eligible_divergente": v9sim.filter(pl.col("formation_eligible_sim") != pl.col("formation_eligible")).height})

    # Tabela por linha (companhia x data)
    row = panel.select(KEY + ["name", "selection_status", "ticker", "share_class", "selection_reason", "return_status_3m", "entry_3m", "exit_3m"]).rename(
        {"selection_status": "status_v9", "ticker": "papel_v9", "share_class": "classe_v9", "selection_reason": "motivo_v9", "return_status_3m": "retorno_v9",
         "entry_3m": "entrada", "exit_3m": "saida"})
    row = row.with_columns(pl.col("company_id").is_in(sorted(rec)).alias("recuperada"))
    for k, (s, r) in scen.items():
        if k == "v9":
            continue
        row = row.join(s.select(KEY + [pl.col("selection_status").alias("status_" + k), pl.col("ticker").alias("papel_" + k),
                                       pl.col("selection_reason").alias("motivo_" + k)]), on=KEY).join(
            r.select(KEY + [pl.col("return_status").alias("retorno_" + k), pl.col("entry_traded").alias("negocio_entrada_" + k),
                            pl.col("exit_traded").alias("negocio_saida_" + k)]), on=KEY)
    row = row.join(r_y.select(KEY + [pl.col("entry_traded").alias("negocio_entrada_v9"), pl.col("exit_traded").alias("negocio_saida_v9")]), on=KEY)
    for k, d in sims.items():
        row = row.join(d.select(KEY + [pl.col("included").alias("incluida_" + k)]), on=KEY)
    row = row.with_columns(pl.col("saida").alias("return_known_date"))
    for k in ["a1", "a2b"]:
        row = row.with_columns(
            pl.when((pl.col("status_v9") == "selected") & (pl.col("status_" + k) == "selected") & (pl.col("papel_v9") != pl.col("papel_" + k))).then(pl.lit("troca_papel"))
            .when((pl.col("status_v9") == "selected") & (pl.col("status_" + k) != "selected")).then(pl.lit("perde_liquidez"))
            .when((pl.col("status_v9") != "selected") & (pl.col("status_" + k) == "selected")).then(pl.lit("ganha_liquidez"))
            .otherwise(pl.lit("igual")).alias("selecao_" + k))
    row = row.with_columns(
        pl.when((pl.col("retorno_v9") == "observed") & (pl.col("retorno_b") != "observed")).then(pl.lit("perde_ponta"))
        .when((pl.col("retorno_v9") != "observed") & (pl.col("retorno_b") == "observed")).then(pl.lit("ganha_ponta"))
        .otherwise(pl.lit("igual")).alias("pontas_b"))
    row.write_parquet(T / "linhas_companhia_data.parquet")
    row.write_csv(T / "linhas_companhia_data.csv")

    # 5. pregões: Yahoo x COTAHIST nas janelas de liquidez dos candidatos com série do Yahoo
    span = (m_y.filter(pl.col("price_source") == fp.PRIMARY_SOURCE)
            .with_columns(pl.max_horizontal(pl.col("window_start").str.to_date(), "effective_from").alias("lo"),
                          pl.min_horizontal(pl.col("window_end").str.to_date(), pl.col("valid_to").fill_null(date(2100, 1, 1))).alias("hi"))
            .group_by("provider_symbol", "company_id", "ticker", "valid_from").agg(pl.col("lo").min(), pl.col("hi").max()))
    days = calendar.select("date").sort("date").with_row_index("idx").with_columns(pl.col("idx").cast(pl.Int64))
    grid = span.join(days, how="cross").filter(pl.col("date").is_between(pl.col("lo"), pl.col("hi"))).select("provider_symbol", "company_id", "date").unique()
    ybar = prices.filter(pl.col("price_source") == fp.PRIMARY_SOURCE).select("provider_symbol", "date", "adjusted_close", pl.col("volume").alias("y_vol"))
    allb = bars_all.select("provider_symbol", "date", pl.col("bdi_code").alias("bdi_qualquer"), pl.col("quantity").alias("c_qtd_qualquer"))
    polb = bars_pol.select("provider_symbol", "date", "source_ticker", "bdi_code", pl.col("quantity").alias("c_qtd"), "trades_count", "fin_volume")
    s = (grid.join(ybar, on=["provider_symbol", "date"], how="left").join(polb, on=["provider_symbol", "date"], how="left")
         .join(allb, on=["provider_symbol", "date"], how="left").join(days, on="date").sort("provider_symbol", "date"))
    s = s.with_columns(pl.col("adjusted_close").is_not_null().alias("y_barra"), (pl.col("adjusted_close").is_not_null() & (pl.col("y_vol") > 0)).fill_null(False).alias("y_neg"),
                       pl.col("c_qtd").is_not_null().alias("c_neg"), pl.col("c_qtd_qualquer").is_not_null().alias("c_neg_qualquer"))
    s = s.with_columns(pl.col("c_qtd").shift(1).over("provider_symbol").alias("c_qtd_ant"), pl.col("c_qtd").shift(-1).over("provider_symbol").alias("c_qtd_seg"),
                       pl.col("idx").shift(1).over("provider_symbol").alias("idx_ant"), pl.col("idx").shift(-1).over("provider_symbol").alias("idx_seg"))
    adj = lambda c, i, o: (pl.col(c).is_not_null() & ((pl.col(i) - pl.col("idx")).abs() == 1)).fill_null(False)
    div = s.filter(pl.col("y_neg") != pl.col("c_neg")).with_columns(
        pl.when(pl.col("y_neg") & pl.col("c_neg_qualquer")).then(pl.lit("inverso_bdi_fora_da_politica"))
        .when(pl.col("y_neg") & ((adj("c_qtd_ant", "idx_ant", 1) & (pl.col("c_qtd_ant") == pl.col("y_vol"))) | (adj("c_qtd_seg", "idx_seg", 1) & (pl.col("c_qtd_seg") == pl.col("y_vol")))))
        .then(pl.lit("inverso_data_deslocada_mesmo_volume"))
        .when(pl.col("y_neg")).then(pl.lit("inverso_sem_registro_cotahist"))
        .when(pl.col("c_neg") & ~pl.col("y_barra")).then(pl.lit("direto_sem_barra_yahoo"))
        .otherwise(pl.lit("direto_yahoo_volume_zero")).alias("tipo"))
    div = div.with_columns(pl.col("date").dt.year().alias("ano"))
    div.drop("idx", "idx_ant", "idx_seg").write_parquet(T / "pregoes_divergentes.parquet")
    both = s.filter(pl.col("y_neg") & pl.col("c_neg"))
    agree = {"pregoes_na_grade": s.height, "yahoo_com_volume": int(s["y_neg"].sum()), "cotahist_com_negocio": int(s["c_neg"].sum()),
             "ambos": both.height, "volume_yahoo_igual_quantidade_cotahist": int((both["y_vol"].cast(pl.Float64) == both["c_qtd"].cast(pl.Float64)).sum())}
    by_type = div.group_by("tipo").agg(pl.len().alias("pregoes"), pl.col("provider_symbol").n_unique().alias("simbolos")).sort("tipo")
    by_sym = (div.group_by("company_id", "provider_symbol", "tipo").agg(pl.len().alias("pregoes"), pl.col("date").min().alias("primeiro"), pl.col("date").max().alias("ultimo"),
                                                                         pl.col("bdi_qualquer").drop_nulls().unique().sort().str.join("|").alias("bdi_fora"))
              .sort("tipo", "pregoes", descending=[False, True]))
    by_sym.write_csv(T / "pregoes_divergentes_por_simbolo.csv")
    div.group_by("tipo", "ano").len().sort("tipo", "ano").write_csv(T / "pregoes_divergentes_por_ano.csv")
    inverse = div.filter(pl.col("tipo").str.starts_with("inverso"))
    inverse.select("company_id", "provider_symbol", "date", "tipo", "y_vol", "bdi_qualquer", "c_qtd_qualquer", "c_qtd_ant", "c_qtd_seg").sort(
        "provider_symbol", "date").write_csv(T / "sentido_inverso_pregoes.csv")

    # Sentido inverso nas pontas e na liquidez
    inv_pontas = row.filter(((pl.col("negocio_entrada_v9") & ~pl.col("negocio_entrada_b")) | (pl.col("negocio_saida_v9") & ~pl.col("negocio_saida_b")))
                            & (pl.col("status_v9") == "selected"))
    inv_pontas.write_csv(T / "sentido_inverso_pontas.csv")
    dir_pontas = row.filter(((~pl.col("negocio_entrada_v9") & pl.col("negocio_entrada_b")) | (~pl.col("negocio_saida_v9") & pl.col("negocio_saida_b")))
                            & (pl.col("status_v9") == "selected"))
    dir_pontas.write_csv(T / "sentido_direto_pontas.csv")
    liq.filter(pl.col("liquidez_muda") != "igual").sort("company_id", "formation_date", "ticker").write_csv(T / "liquidez_muda_candidatos.csv")

    # Resumos por companhia e por data
    agg = lambda by: row.group_by(by).agg(
        pl.len().alias("linhas"),
        *[(pl.col("selecao_" + k) == c).sum().alias(f"{k}_{c}") for k in ["a1", "a2b"] for c in ["troca_papel", "ganha_liquidez", "perde_liquidez"]],
        (pl.col("pontas_b") == "ganha_ponta").sum().alias("b_ganha_ponta"), (pl.col("pontas_b") == "perde_ponta").sum().alias("b_perde_ponta"),
        pl.col("incluida_v9").sum().alias("incluidas_v9"),
        *[pl.col("incluida_" + k).sum().alias("incluidas_" + k) for k in ["b", "a1", "a1b", "a2b"]],
        *[(pl.col("incluida_v9") & pl.col("incluida_" + k) & (pl.col("papel_v9") != pl.col("papel_" + k))).sum().alias("incluidas_trocam_papel_" + k)
          for k in ["a1", "a1b", "a2b"]]).sort(by)
    comp = agg(["company_id", "name"]) if "name" in row.columns else agg(["company_id"])
    comp = comp.with_columns(pl.col("company_id").is_in(sorted(rec)).alias("recuperada"))
    comp.write_csv(T / "resumo_por_companhia.csv")
    agg(["formation_date"]).write_csv(T / "resumo_por_data.csv")

    # Resumo numérico
    count = lambda col, val: int((row[col] == val).sum())
    inc = {}
    for k in ["b", "a1", "a1b", "a2b"]:
        g = row.filter(~pl.col("incluida_v9") & pl.col("incluida_" + k))
        l = row.filter(pl.col("incluida_v9") & ~pl.col("incluida_" + k))
        both_in = row.filter(pl.col("incluida_v9") & pl.col("incluida_" + k))
        inc[k] = {"incluidas": int(row["incluida_" + k].sum()), "ganha": g.height, "perde": l.height, "liquido": g.height - l.height,
                  "companhias": int(row.filter(pl.col("incluida_" + k))["company_id"].n_unique()),
                  "incluidas_nos_dois_com_troca_de_papel": int((both_in["papel_v9"] != both_in["papel_" + k]).sum()) if k != "b" else 0,
                  "companhias_afetadas": int(pl.concat([g.select("company_id"), l.select("company_id")])["company_id"].n_unique())}
    sel = {}
    for k in ["a1", "a2b"]:
        sel[k] = {c: count("selecao_" + k, c) for c in ["troca_papel", "ganha_liquidez", "perde_liquidez", "igual"]}
        sel[k]["companhias_com_mudanca"] = int(row.filter(pl.col("selecao_" + k) != "igual")["company_id"].n_unique())
        sel[k]["incluidas_v9_com_troca_de_papel"] = int(row.filter(pl.col("incluida_v9") & (pl.col("selecao_" + k) == "troca_papel")).height)
        sel[k]["incluidas_v9_que_perdem_liquidez"] = int(row.filter(pl.col("incluida_v9") & (pl.col("selecao_" + k) == "perde_liquidez")).height)
        sel[k]["troca_papel_por_classe"] = (row.filter(pl.col("selecao_" + k) == "troca_papel").group_by("classe_v9").len().sort("classe_v9").rows())
    trans = lambda a, b: row.filter(pl.col(a) != pl.col(b)).group_by(a, b).len().sort("len", descending=True).rows()
    summary = {
        "gerado_em": t0.isoformat(timespec="seconds"),
        "verificacoes": CHECKS,
        "candidatos_data": {"linhas": liq.height, "serie_yahoo": int((liq["price_source"] == fp.PRIMARY_SOURCE).sum()),
                            "serie_b3": int((liq["price_source"] == fp.B3_SOURCE).sum()),
                            "liquidez_muda": liq.group_by("price_source", "liquidez_muda").len().sort("price_source", "liquidez_muda").rows(),
                            "liquidez_muda_por_politica": liq.group_by("politica_bdi", "liquidez_muda").len().sort("politica_bdi", "liquidez_muda").rows(),
                            "pregoes_dif_yahoo_menos_cotahist": {"soma_cotahist_menos_yahoo": int(liq["dif_pregoes"].sum()),
                                                                  "linhas_cotahist_maior": int((liq["dif_pregoes"] > 0).sum()),
                                                                  "linhas_cotahist_menor": int((liq["dif_pregoes"] < 0).sum())},
                            "v1_vs_v2_nas_277": {"linhas_liquidez_muda": int(liq.filter(~pl.col("recuperada") & (pl.col("liquidez_cotahist") != pl.col("liquidez_cotahist_v2_todas"))).height),
                                                 "linhas_pregoes_mudam": int(liq.filter(~pl.col("recuperada") & (pl.col("pregoes_cotahist") != pl.col("pregoes_cotahist_v2_todas"))).height)},
                            "qualquer_bdi_vs_politica": int(liq.filter(pl.col("liquidez_cotahist") != pl.col("liquidez_cotahist_qualquer_bdi")).height),
                            "v2_vs_v1_nas_58": {"linhas_liquidez_muda": int(liq.filter(pl.col("recuperada") & (pl.col("liquidez_cotahist") != pl.col("liquidez_cotahist_v1_todas"))).height),
                                                "ganhos_que_dependem_do_bdi58": int(liq.filter(pl.col("recuperada") & (pl.col("liquidez_muda") == "ganha") & ~pl.col("liquidez_cotahist_v1_todas")).height)}},
        "selecao": sel,
        "pontas_b": {"ganha_ponta": count("pontas_b", "ganha_ponta"), "perde_ponta": count("pontas_b", "perde_ponta"),
                     "transicoes": trans("retorno_v9", "retorno_b"),
                     "entrada_inverso": int(row.filter(pl.col("negocio_entrada_v9") & ~pl.col("negocio_entrada_b") & (pl.col("status_v9") == "selected")).height),
                     "saida_inverso": int(row.filter(pl.col("negocio_saida_v9") & ~pl.col("negocio_saida_b") & (pl.col("status_v9") == "selected")).height),
                     "entrada_direto": int(row.filter(~pl.col("negocio_entrada_v9") & pl.col("negocio_entrada_b") & (pl.col("status_v9") == "selected")).height),
                     "saida_direto": int(row.filter(~pl.col("negocio_saida_v9") & pl.col("negocio_saida_b") & (pl.col("status_v9") == "selected")).height)},
        "retorno_transicoes": {k: trans("retorno_v9", "retorno_" + k) for k in ["a1", "a1b", "a2b"]},
        "base": {"v9": int(row["incluida_v9"].sum()), **inc},
        "pregoes": {"concordancia": agree, "divergencias_por_tipo": by_type.rows()},
        "isin": {"pregoes_do_proprio_ticker_com_outro_isin": own_other.select("provider_symbol", "candidate_isin", "isin", "pregoes", "primeiro", "ultimo").rows()},
        "insumos": {str(p.relative_to(ROOT)): sha(p) for p in [F9 / "formacao.json", F9 / "candidatos/candidatos.csv", F9 / "candidatos/series_b3_sem_yahoo.parquet",
                                                               ROOT / "data/research/precos_yahoo_20261003/precos.parquet", F9 / "resultado/painel_formacao.parquet",
                                                               F9 / "resultado/candidatos_liquidez.parquet", CORR, B9 / "observacoes_auditadas.parquet",
                                                               PREP_CFG, E / "ref/formation_panel_v9.py"]},
        "cotahist": {k: v for k, v in cot_files.items()},
    }
    (E / "resumo_medicao.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps({k: summary[k] for k in ["candidatos_data", "selecao", "pontas_b", "base"]}, ensure_ascii=False, indent=1, default=str))
    print(by_type)
    print(agree)


if __name__ == "__main__":
    main()
