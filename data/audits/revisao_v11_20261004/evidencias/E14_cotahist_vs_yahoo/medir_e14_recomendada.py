"""E14, regra recomendada: presença da liquidez pela COTAHIST, pontas pelo Yahoo (mesma fonte do preço).

Executar da raiz do projeto, depois de medir_e14.py e medir_e14_adendo.py:
    python data/audits/revisao_v11_20261004/evidencias/E14_cotahist_vs_yahoo/medir_e14_recomendada.py

Variante "a1" de medir_e14.py (só a presença muda; o negócio nas pontas continua o volume do Yahoo, porque o preço
das pontas é o do Yahoo) com a política de BDI por grupo e unificada em v2 (02/05/06/07/08/58) para as 335.
Grava tabelas/regra_recomendada_linhas.csv (só as linhas que mudam), tabelas/regra_recomendada_variantes.csv e
resumo_recomendada.json, com o pico de memória do processo.
"""
import gc
import importlib.util
import json
from datetime import datetime, timezone
from pathlib import Path

import polars as pl
import psutil

ROOT = Path.cwd()
E = ROOT / "data/audits/revisao_v11_20261004/evidencias/E14_cotahist_vs_yahoo"
T = E / "tabelas"
spec = importlib.util.spec_from_file_location("medir_e14", E / "medir_e14.py")
M = importlib.util.module_from_spec(spec)
spec.loader.exec_module(M)
fp, KEY = M.fp, M.KEY
CK = ["company_id", "ticker", "valid_from", "formation_date"]


def main():
    t0 = datetime.now(timezone.utc)
    cfg, policy, dates, candidates, prices, calendar, corrections = M.load_inputs()
    prep = json.loads(M.PREP_CFG.read_text("utf8"))
    mp, mc, mprior = prep["minimum_presence"], prep["minimum_liquidity_coverage"], prep["minimum_prior_usable_quarters"]
    panel = pl.read_parquet(M.F9 / "resultado/painel_formacao.parquet", columns=KEY + ["next_formation_date", "name", "ticker", "selection_status", "return_status_3m"])
    M.NFD = panel.select(KEY + ["next_formation_date"])
    keys = panel.select(KEY)
    obs = pl.read_parquet(M.B9 / "observacoes_auditadas.parquet", columns=KEY + ["recovered_company", "exclusion_reasons", "included_main"]).with_columns(
        pl.col("formation_date").cast(pl.Date))
    rec = set(obs.filter(pl.col("recovered_company"))["company_id"].unique().to_list())
    other = obs.select(KEY + [pl.col("exclusion_reasons").list.eval(pl.element().filter(~pl.element().is_in(M.MARKET_REASONS + [M.MATURITY]))).alias("other_reasons"),
                              "included_main", pl.col("exclusion_reasons").alias("reasons_v9")])
    m_y = fp.yahoo_liquidity(candidates, prices, calendar, dates, policy)
    s_y = fp.select_instruments(m_y, keys, policy)
    r_y = M.returns_for(s_y, M.NFD, prices, calendar, corrections, strict=True)
    sim_y = M.simulate_inclusion(other.select(KEY + ["other_reasons"]), M.market_reasons(s_y, r_y, mp, mc), mprior)
    M.check("v9_reproduz_8679", int(sim_y["included"].sum()) == 8679 and sim_y.join(other, on=KEY).filter(pl.col("included") != pl.col("included_main")).height == 0)
    base = panel.select(KEY + ["name", pl.col("ticker").alias("papel_v9"), pl.col("selection_status").alias("status_v9"), pl.col("return_status_3m").alias("retorno_v9")]).join(
        sim_y.select(KEY + [pl.col("included").alias("incluida_v9")]), on=KEY).join(other.select(KEY + ["reasons_v9"]), on=KEY)
    del sim_y
    lin = M.lineages(candidates)
    tickers = set(lin["ticker"].to_list()) | {t for p in lin["predecessor_ticker"].drop_nulls().to_list() for t in p.split(">")}
    quotes, _ = M.cotahist_quotes(tickers)
    policies = {"por_grupo": lambda c: M.BDI_V2 if c in rec else M.BDI_V1, "v2_todas": lambda c: M.BDI_V2}
    rows, changed = [], []
    for k, f in policies.items():
        bars = M.lineage_bars(lin, quotes, f)
        m_c = fp.yahoo_liquidity(candidates, M.swapped(prices, bars, True), calendar, dates, policy)
        del bars
        gc.collect()
        a1 = m_y.drop("presence", "traded_sessions", "liquidity_95").join(m_c.select(CK + ["presence", "traded_sessions", "liquidity_95"]), on=CK, how="left").select(m_y.columns)
        cand_change = a1.join(m_y.select(CK + [pl.col("liquidity_95").alias("_l9")]), on=CK).filter(pl.col("liquidity_95") != pl.col("_l9"))
        del m_c
        s = fp.select_instruments(a1, keys, policy)
        r = M.returns_for(s, M.NFD, prices, calendar, corrections, strict=False)  # pontas: volume do Yahoo
        sim = M.simulate_inclusion(other.select(KEY + ["other_reasons"]), M.market_reasons(s, r, mp, mc), mprior)
        d = base.join(s.select(KEY + [pl.col("ticker").alias("papel"), pl.col("selection_status").alias("status")]), on=KEY).join(
            r.select(KEY + [pl.col("return_status").alias("retorno")]), on=KEY).join(sim.select(KEY + ["included", "reasons_wo_maturity"]), on=KEY)
        d = d.with_columns(
            pl.when((pl.col("status_v9") == "selected") & (pl.col("status") == "selected") & (pl.col("papel_v9") != pl.col("papel"))).then(pl.lit("troca_papel"))
            .when((pl.col("status_v9") == "selected") & (pl.col("status") != "selected")).then(pl.lit("perde_liquidez"))
            .when((pl.col("status_v9") != "selected") & (pl.col("status") == "selected")).then(pl.lit("ganha_liquidez"))
            .otherwise(pl.lit("igual")).alias("selecao"),
            pl.when(pl.col("incluida_v9") & ~pl.col("included")).then(pl.lit("sai"))
            .when(~pl.col("incluida_v9") & pl.col("included")).then(pl.lit("entra"))
            .when(pl.col("incluida_v9") & (pl.col("papel_v9") != pl.col("papel"))).then(pl.lit("fica_com_outro_papel"))
            .otherwise(pl.lit("igual")).alias("base"))
        g = d.filter(pl.col("base") == "entra").with_columns(
            pl.when(pl.col("selecao") == "ganha_liquidez").then(pl.lit("liquidez_ganha_na_data"))
            .when(pl.col("reasons_v9").list.contains(M.MATURITY)).then(pl.lit("maturacao_em_cascata")).otherwise(pl.lit("outro")).alias("_comp"))
        conc = g.group_by("company_id", "name").len().sort("len", descending=True)
        rows.append({"politica_bdi": k, "candidatos_data_mudam_liquidez": cand_change.height,
                     "candidatos_ganham": int(cand_change["liquidity_95"].sum()), "candidatos_perdem": int((~cand_change["liquidity_95"]).sum()),
                     **{f"selecao_{c}": int((d["selecao"] == c).sum()) for c in ["troca_papel", "ganha_liquidez", "perde_liquidez"]},
                     "companhias_com_mudanca_de_selecao": int(d.filter(pl.col("selecao") != "igual")["company_id"].n_unique()),
                     "incluidas": int(d["included"].sum()), **{f"base_{c}": int((d["base"] == c).sum()) for c in ["entra", "sai", "fica_com_outro_papel"]},
                     "liquido": int((d["base"] == "entra").sum() - (d["base"] == "sai").sum()),
                     "entra_liquidez_na_data": int((g["_comp"] == "liquidez_ganha_na_data").sum()), "entra_maturacao_em_cascata": int((g["_comp"] == "maturacao_em_cascata").sum()),
                     "entra_outro": int((g["_comp"] == "outro").sum()), "entra_recuperadas": int(g["company_id"].is_in(sorted(rec)).sum()),
                     "entra_companhias": conc.height, "entra_top3": "; ".join(f"{n} ({c})" for _, n, c in conc.head(3).rows()),
                     "companhias_afetadas_na_base": int(d.filter(pl.col("base") != "igual")["company_id"].n_unique())})
        changed.append(d.filter((pl.col("selecao") != "igual") | (pl.col("base") != "igual")).with_columns(
            pl.lit(k).alias("politica_bdi"), pl.col("reasons_wo_maturity").list.join("|").alias("motivos_cenario"), pl.col("reasons_v9").list.join("|").alias("motivos_v9"),
            pl.col("company_id").is_in(sorted(rec)).alias("recuperada")).select(
            "politica_bdi", "company_id", "name", "recuperada", "formation_date", "papel_v9", "papel", "status_v9", "status", "retorno_v9", "retorno",
            "incluida_v9", "included", "selecao", "base", "motivos_v9", "motivos_cenario"))
        del a1, s, r, sim, d
        gc.collect()
    var = pl.DataFrame(rows)
    var.write_csv(T / "regra_recomendada_variantes.csv")
    pl.concat(changed).sort("politica_bdi", "company_id", "formation_date").write_csv(T / "regra_recomendada_linhas.csv")
    peak = psutil.Process().memory_info()
    out = {"gerado_em": t0.isoformat(timespec="seconds"), "regra": "presença da liquidez pela COTAHIST (pregões do calendário com negócio na COTAHIST e preço ajustado do Yahoo); pontas pelo volume do Yahoo",
           "variantes": var.to_dicts(), "verificacoes": M.CHECKS,
           "pico_memoria_gb": round(getattr(peak, "peak_wset", peak.rss) / 2**30, 2)}
    (E / "resumo_recomendada.json").write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps(out, ensure_ascii=False, indent=1, default=str))


if __name__ == "__main__":
    main()
