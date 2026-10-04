"""E14, adendo: política de BDI unificada, preço parado do Yahoo nos pregões sem volume e decomposição dos ganhos.

Executar da raiz do projeto, depois de medir_e14.py:
    python data/audits/revisao_v11_20261004/evidencias/E14_cotahist_vs_yahoo/medir_e14_adendo.py

Reaproveita as funções de medir_e14.py (mesmos insumos e portões) e acrescenta:
1. Variantes da regra completa (presença + pontas pela COTAHIST) com a política de BDI unificada:
   v1 para as 335 (02/05/06/07/08) e v2 para as 335 (+58), ao lado da política por grupo (v1 nas 277, v2 nas 58).
2. Preço parado: nos pregões em que o Yahoo tem barra com volume 0 e a COTAHIST tem negócio, compara a variação
   diária do fechamento do Yahoo com a da COTAHIST (fechamento por unidade, último negócio levado adiante).
   Controle: pregões com volume nos dois. Também nas pontas das linhas que a regra acrescenta à base.
3. Decomposição dos ganhos e perdas na base (liquidez, maturação em cascata, pontas) e concentração.
Grava só na pasta desta evidência (tabelas/*.csv e resumo_adendo.json).
"""
import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
E = ROOT / "data/audits/revisao_v11_20261004/evidencias/E14_cotahist_vs_yahoo"
T = E / "tabelas"
spec = importlib.util.spec_from_file_location("medir_e14", E / "medir_e14.py")
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)
fp, KEY = M.fp, M.KEY
TOL = 0.002  # diferença máxima entre as variações diárias (0,2 ponto percentual)


def quotes_with_close(tickers):
    files = sorted(M.COT.glob("COTAHIST_VISTA_*.parquet"))
    return (pl.scan_parquet(files).filter(pl.col("ticker").is_in(sorted(tickers)))
            .select(pl.col("date").str.to_date(), "ticker", "isin", "bdi_code", "quantity", pl.col("volume").alias("fin_volume"), "trades_count",
                    "share_spec", "close_per_unit").collect())


def scenario(bars, candidates, prices, calendar, dates, policy, keys, m_y, corrections, other, minimum_presence, minimum_coverage, minimum_prior):
    ck = ["company_id", "ticker", "valid_from", "formation_date"]
    m_c = fp.yahoo_liquidity(candidates, M.swapped(prices, bars, True), calendar, dates, policy)
    a1 = m_y.drop("presence", "traded_sessions", "liquidity_95").join(m_c.select(ck + ["presence", "traded_sessions", "liquidity_95"]), on=ck, how="left").select(m_y.columns)
    s = fp.select_instruments(a1, keys, policy)
    r = M.returns_for(s, M.NFD, M.swapped(prices, bars, False), calendar, corrections, strict=False)
    sim = M.simulate_inclusion(other.select(KEY + ["other_reasons"]), M.market_reasons(s, r, minimum_presence, minimum_coverage), minimum_prior)
    return m_c, s, r, sim


def main():
    t0 = datetime.now(timezone.utc)
    out = {"gerado_em": t0.isoformat(timespec="seconds"), "tolerancia_variacao_diaria": TOL}
    cfg, policy, dates, candidates, prices, calendar, corrections = M.load_inputs()
    prep = json.loads(M.PREP_CFG.read_text("utf8"))
    minimum_presence, minimum_coverage, minimum_prior = prep["minimum_presence"], prep["minimum_liquidity_coverage"], prep["minimum_prior_usable_quarters"]
    panel = pl.read_parquet(M.F9 / "resultado/painel_formacao.parquet", columns=M.PANEL_COLS)
    M.NFD = panel.select(KEY + ["next_formation_date"])
    keys = panel.select(KEY)
    obs = pl.read_parquet(M.B9 / "observacoes_auditadas.parquet", columns=KEY + ["recovered_company", "exclusion_reasons", "included_main", "formation_eligible"])
    obs = obs.with_columns(pl.col("formation_date").cast(pl.Date))
    group = obs.group_by("company_id").agg(pl.col("recovered_company").first())
    rec = set(group.filter(pl.col("recovered_company"))["company_id"].to_list())
    # As 58 da v2 conferem com a lista da round14 (reasons contém recovered_round14_boundary_review)
    sel335 = pl.read_parquet(ROOT / "data/research/round14/selecao_335.parquet", columns=["company_id", "reasons"])
    r14 = set(sel335.filter(pl.col("reasons").list.contains("recovered_round14_boundary_review"))["company_id"].to_list())
    M.check("grupo_58_igual_round14", r14 == rec, {"round14": len(r14), "v9": len(rec), "so_round14": sorted(r14 - rec), "so_v9": sorted(rec - r14)})
    other = obs.select(KEY + [pl.col("exclusion_reasons").list.eval(pl.element().filter(~pl.element().is_in(M.MARKET_REASONS + [M.MATURITY]))).alias("other_reasons"),
                              "included_main", "formation_eligible", pl.col("exclusion_reasons").alias("reasons_v9")])

    m_y = fp.yahoo_liquidity(candidates, prices, calendar, dates, policy)
    s_y = fp.select_instruments(m_y, keys, policy)
    r_y = M.returns_for(s_y, M.NFD, prices, calendar, corrections, strict=True)
    sim_y = M.simulate_inclusion(other.select(KEY + ["other_reasons"]), M.market_reasons(s_y, r_y, minimum_presence, minimum_coverage), minimum_prior)
    M.check("v9_reproduz_8679", int(sim_y["included"].sum()) == 8679 and sim_y.join(other, on=KEY).filter(pl.col("included") != pl.col("included_main")).height == 0,
            {"incluidas": int(sim_y["included"].sum())})

    lin = M.lineages(candidates)
    tickers = set(lin["ticker"].to_list()) | {t for p in lin["predecessor_ticker"].drop_nulls().to_list() for t in p.split(">")}
    quotes = quotes_with_close(tickers)
    policies = {"por_grupo": lambda c: M.BDI_V2 if c in rec else M.BDI_V1, "v1_todas": lambda c: M.BDI_V1, "v2_todas": lambda c: M.BDI_V2}
    bars = {k: M.lineage_bars(lin, quotes, f) for k, f in policies.items()}

    # ------------------------------------------------------------ 1. variantes de BDI da regra completa
    base = panel.select(KEY + ["name", pl.col("ticker").alias("papel_v9"), pl.col("selection_status").alias("status_v9"), pl.col("return_status_3m").alias("retorno_v9")]).join(
        sim_y.select(KEY + [pl.col("included").alias("incluida_v9")]), on=KEY).join(other.select(KEY + ["reasons_v9"]), on=KEY)
    var_rows, loss_rows, scen = [], [], {}
    for k, b in bars.items():
        m_c, s, r, sim = scenario(b, candidates, prices, calendar, dates, policy, keys, m_y, corrections, other, minimum_presence, minimum_coverage, minimum_prior)
        scen[k] = (m_c, s, r, sim)
        d = base.join(s.select(KEY + [pl.col("ticker").alias("papel"), pl.col("selection_status").alias("status")]), on=KEY).join(
            r.select(KEY + [pl.col("return_status").alias("retorno")]), on=KEY).join(
            sim.select(KEY + ["included", "reasons_wo_maturity", "immature"]), on=KEY)
        g = d.filter(~pl.col("incluida_v9") & pl.col("included"))
        l = d.filter(pl.col("incluida_v9") & ~pl.col("included"))
        both = d.filter(pl.col("incluida_v9") & pl.col("included"))
        sel_swap = d.filter((pl.col("status_v9") == "selected") & (pl.col("status") == "selected") & (pl.col("papel_v9") != pl.col("papel")))
        var_rows.append({"politica_bdi": k, "incluidas": int(d["included"].sum()), "ganha": g.height, "perde": l.height, "liquido": g.height - l.height,
                         "incluidas_nos_dois_trocam_papel": int((both["papel_v9"] != both["papel"]).sum()),
                         "trocas_de_papel_todas": sel_swap.height,
                         "ganha_liquidez": d.filter((pl.col("status_v9") != "selected") & (pl.col("status") == "selected")).height,
                         "perde_liquidez": d.filter((pl.col("status_v9") == "selected") & (pl.col("status") != "selected")).height,
                         "companhias_afetadas": int(pl.concat([g.select("company_id"), l.select("company_id")])["company_id"].n_unique()),
                         "companhias_incluidas": int(d.filter(pl.col("included"))["company_id"].n_unique())})
        loss_rows.append(l.with_columns(pl.lit(k).alias("politica_bdi"), pl.col("reasons_wo_maturity").list.join("|").alias("motivos_cenario"),
                                        pl.col("reasons_v9").list.join("|").alias("motivos_v9"))
                         .select("politica_bdi", "company_id", "name", "formation_date", "papel_v9", "papel", "status", "retorno_v9", "retorno", "immature", "motivos_cenario"))
        if k == "por_grupo":
            dg = d
    variants = pl.DataFrame(var_rows)
    variants.write_csv(T / "variantes_bdi_regra_completa.csv")
    pl.concat(loss_rows).sort("politica_bdi", "company_id", "formation_date").write_csv(T / "variantes_bdi_perdas.csv")
    prev = json.loads((E / "resumo_medicao.json").read_text("utf8"))["base"]["a1b"]
    pg = variants.filter(pl.col("politica_bdi") == "por_grupo").row(0, named=True)
    M.check("por_grupo_reproduz_a1b_da_medicao", (pg["incluidas"], pg["ganha"], pg["perde"]) == (prev["incluidas"], prev["ganha"], prev["perde"]),
            {"adendo": [pg["incluidas"], pg["ganha"], pg["perde"]], "medicao": [prev["incluidas"], prev["ganha"], prev["perde"]]})
    out["variantes_bdi"] = variants.to_dicts()

    # ------------------------------------------------------------ 3. decomposição dos ganhos e perdas (política por grupo)
    g = dg.filter(~pl.col("incluida_v9") & pl.col("included")).with_columns(
        pl.when((pl.col("status_v9") != "selected") & (pl.col("status") == "selected")).then(pl.lit("liquidez_ganha_na_data"))
        .when((pl.col("retorno_v9") != "observed") & (pl.col("retorno") == "observed")).then(pl.lit("ponta_ganha_na_data"))
        .when(pl.col("reasons_v9").list.contains(M.MATURITY)).then(pl.lit("maturacao_em_cascata"))
        .otherwise(pl.lit("outro")).alias("componente"))
    g = g.with_columns(pl.col("reasons_v9").list.join("|").alias("motivos_v9"), pl.col("company_id").is_in(sorted(rec)).alias("recuperada"))
    g.select("company_id", "name", "recuperada", "formation_date", "papel_v9", "papel", "status_v9", "retorno_v9", "retorno", "motivos_v9", "componente").sort(
        "company_id", "formation_date").write_csv(T / "base_ganhos_decomposicao.csv")
    conc = g.group_by("company_id", "name", "recuperada").len().sort("len", descending=True)
    out["ganhos"] = {"total": g.height, "por_componente": g.group_by("componente").len().sort("len", descending=True).rows(),
                     "por_grupo": g.group_by("recuperada").len().sort("recuperada").rows(),
                     "companhias": conc.height, "top3": conc.head(3).rows(), "top3_linhas": int(conc.head(3)["len"].sum()),
                     "por_ano": g.group_by(pl.col("formation_date").dt.year().alias("ano")).len().sort("ano").rows()}

    # ------------------------------------------------------------ 2. preço parado do Yahoo
    cal = calendar.select("date").sort("date")
    ybars = prices.filter(pl.col("price_source") == fp.PRIMARY_SOURCE).select("provider_symbol", "date", pl.col("close").alias("y_close"), pl.col("volume").alias("y_vol"))
    cbars = bars["por_grupo"].select("provider_symbol", "date", pl.col("close_per_unit").alias("c_close"), pl.col("quantity").alias("c_qtd"))
    sym = ybars.select("provider_symbol").unique().join(cbars.select("provider_symbol").unique(), on="provider_symbol")
    grid = sym.join(cal, how="cross").join(ybars, on=["provider_symbol", "date"], how="left").join(cbars, on=["provider_symbol", "date"], how="left").sort("provider_symbol", "date")
    grid = grid.with_columns(pl.col("c_close").fill_null(strategy="forward").over("provider_symbol").alias("c_ff"),
                             pl.col("y_close").fill_null(strategy="forward").over("provider_symbol").alias("y_ff"))
    grid = grid.with_columns(pl.col("y_ff").shift(1).over("provider_symbol").alias("y_prev"), pl.col("c_ff").shift(1).over("provider_symbol").alias("c_prev"))
    grid = grid.filter(pl.col("y_close").is_not_null() & pl.col("c_qtd").is_not_null() & pl.col("y_prev").is_not_null() & pl.col("c_prev").is_not_null())
    grid = grid.with_columns((pl.col("y_close") / pl.col("y_prev") - 1).alias("ry"), (pl.col("c_close") / pl.col("c_prev") - 1).alias("rc"),
                             pl.when(pl.col("y_vol") > 0).then(pl.lit("controle_volume_nos_dois")).otherwise(pl.lit("yahoo_volume_zero_cotahist_negocio")).alias("grupo"))
    classify = (pl.when((pl.col("ry").abs() <= 1e-12) & (pl.col("rc").abs() > TOL)).then(pl.lit("yahoo_parado_b3_mexeu"))
                .when((pl.col("ry").abs() <= 1e-12) & (pl.col("rc").abs() <= TOL)).then(pl.lit("ambos_sem_variacao"))
                .when((pl.col("ry") - pl.col("rc")).abs() <= TOL).then(pl.lit("variacao_confere"))
                .otherwise(pl.lit("variacao_diverge")))
    grid = grid.with_columns(classify.alias("classe"))
    stale = grid.group_by("grupo", "classe").len().with_columns((pl.col("len") / pl.col("len").sum().over("grupo")).round(4).alias("fracao")).sort("grupo", "classe")
    stale.write_csv(T / "preco_yahoo_parado_por_grupo.csv")
    test = grid.filter(pl.col("grupo") == "yahoo_volume_zero_cotahist_negocio")
    by_sym = test.group_by("provider_symbol").agg(pl.len().alias("pregoes"), *[(pl.col("classe") == c).sum().alias(c) for c in
                                                                                 ["variacao_confere", "ambos_sem_variacao", "yahoo_parado_b3_mexeu", "variacao_diverge"]],
                                                  pl.col("date").min().alias("primeiro"), pl.col("date").max().alias("ultimo")).sort("pregoes", descending=True)
    by_sym.write_csv(T / "preco_yahoo_parado_por_simbolo.csv")
    by_year = test.group_by(pl.col("date").dt.year().alias("ano"), "classe").len().sort("ano", "classe")
    by_year.write_csv(T / "preco_yahoo_parado_por_ano.csv")
    out["preco_parado"] = {"por_grupo": stale.rows(), "pdg": test.filter(pl.col("provider_symbol") == "PDGR3.SA").group_by("classe").len().sort("classe").rows()}

    # Pontas das linhas acrescentadas (e das 14 da parte b): pontas que só contam como negócio pela COTAHIST
    _, s_g, r_g, _ = scen["por_grupo"]
    ends = (g.select(KEY + ["componente"]).join(r_g.select(KEY + ["provider_symbol", "entry", "exit", "entry_price_source"]), on=KEY)
            .unpivot(index=KEY + ["componente", "provider_symbol", "entry_price_source"], on=["entry", "exit"], variable_name="ponta", value_name="date"))
    ends = ends.join(ybars, on=["provider_symbol", "date"], how="left").join(grid.select("provider_symbol", "date", "ry", "rc", "classe"), on=["provider_symbol", "date"], how="left")
    ends = ends.with_columns(pl.when(pl.col("entry_price_source") != fp.PRIMARY_SOURCE).then(pl.lit("serie_b3"))
                             .when(pl.col("y_vol") > 0).then(pl.lit("yahoo_com_volume"))
                             .otherwise(pl.concat_str(pl.lit("so_cotahist:"), pl.col("classe").fill_null("sem_classe"))).alias("ponta_tipo"))
    ends.sort(KEY + ["ponta"]).write_csv(T / "pontas_linhas_acrescentadas.csv")
    rows_bad = ends.filter(pl.col("ponta_tipo").is_in(["so_cotahist:yahoo_parado_b3_mexeu", "so_cotahist:variacao_diverge"])).select(KEY).unique()
    out["pontas_acrescentadas"] = {"pontas": ends.height, "por_tipo": ends.group_by("ponta_tipo").len().sort("len", descending=True).rows(),
                                   "linhas_com_ponta_parada_ou_divergente": rows_bad.height,
                                   "linhas_com_ponta_so_cotahist": ends.filter(pl.col("ponta_tipo").str.starts_with("so_cotahist")).select(KEY).unique().height}
    # parte (b) isolada: as 14 janelas que ganham a ponta
    linhas = pl.read_parquet(T / "linhas_companhia_data.parquet")
    b14 = linhas.filter(pl.col("pontas_b") == "ganha_ponta").select(KEY)
    eb = (b14.join(r_y.select(KEY + ["provider_symbol", "entry", "exit", "entry_traded", "exit_traded"]), on=KEY)
          .unpivot(index=KEY + ["provider_symbol", "entry_traded", "exit_traded"], on=["entry", "exit"], variable_name="ponta", value_name="date")
          .filter(pl.when(pl.col("ponta") == "entry").then(~pl.col("entry_traded")).otherwise(~pl.col("exit_traded")))
          .join(grid.select("provider_symbol", "date", "y_vol", "ry", "rc", "classe"), on=["provider_symbol", "date"], how="left"))
    eb.drop("entry_traded", "exit_traded").sort(KEY + ["ponta"]).write_csv(T / "pontas_parte_b_classe.csv")
    out["pontas_parte_b"] = {"pontas_sem_volume_yahoo": eb.height, "por_classe": eb.group_by("classe").len().sort("classe").rows()}

    # ------------------------------------------------------------ 4. RIAA3 e SAUD3 (pregões do próprio ticker com outro ISIN em 2026)
    touch = linhas.filter(pl.any_horizontal([pl.col(c).is_in(["RIAA3", "SAUD3"]) for c in ["papel_v9", "papel_a1", "papel_a1b"]]))
    changed = touch.filter((pl.col("incluida_v9") != pl.col("incluida_a1b")) | (pl.col("papel_v9") != pl.col("papel_a1b")) | (pl.col("pontas_b") != "igual"))
    out["isin_2026"] = {"linhas_com_riaa3_ou_saud3": touch.height, "linhas_que_mudam": changed.select(KEY + ["papel_v9", "papel_a1b"]).rows()}
    liq = pl.read_parquet(T / "liquidez_candidatos.parquet")
    out["isin_2026"]["candidatos_que_mudam"] = liq.filter(pl.col("ticker").is_in(["RIAA3", "SAUD3"]) & (pl.col("liquidez_muda") != "igual")).height
    out["verificacoes"] = M.CHECKS
    (E / "resumo_adendo.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps({k: v for k, v in out.items() if k != "verificacoes"}, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
