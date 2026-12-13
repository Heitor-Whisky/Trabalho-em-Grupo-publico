"""Curadoria v17, Fase 2, sucessões (D3): simulação restrita às companhias dos pares, com o código real de formação (assemble e add_market_signals).
Não é rodada de formação: só esta pasta recebe arquivos, e o painel de formação publicado não muda. Serve para contar o que a Fase 4 ganharia.
Controle: sem pares novos, reproduz a formação v16.2 nessas companhias (zero diferenças nas colunas comparadas, tolerância 1e-9 relativa).
Variantes: A = só signal_previous_selection_predecessors (com strict); B = A + sucessoes_liquidez com TIET3/CESP3; C = A + sucessoes_liquidez com TIET11/CESP6.
Executar da raiz: MKL_THREADING_LAYER=sequential PYTHONUTF8=1 python data/audits/v17_20261030/curadoria/sucessoes/simular_sinais.py
Saídas nesta pasta: simulacao_por_linha.csv, contagem_sinais.csv, simulacao_resumo.json.
"""
import json
import sys
import warnings
from datetime import date
from pathlib import Path

import polars as pl

warnings.filterwarnings("ignore")
sys.dont_write_bytecode = True
sys.path.insert(0, ".")
from marketdata.services import formation_panel as fp, market_signals as ms  # noqa: E402
from marketdata.utils.config_files import load_config_file  # noqa: E402

SP = Path(__file__).resolve().parent
CFG = Path("data/audits/formacao_v16_2_20261030/formacao_v16_2.json").resolve()
D = Path("data/exports/mestrado_didatico_v16_2_20261030")
cfg = load_config_file(CFG)
res = lambda p: (CFG.parent / p).resolve()
PAIRS = [("BR_CVM_024929", "BR_CVM_017639"), ("BR_CVM_025640", "BR_CVM_018970"), ("BR_CVM_026441", "BR_CVM_023426"),
         ("BR_CVM_026620", "BR_CVM_002577"), ("BR_CVM_024252", "BR_CVM_023140")]
SUC = dict(zip([p[0] for p in PAIRS], ["TIMS3", "AESB3", "SRNA3", "AURE3", "SMLS3"]))
PRED = dict(PAIRS)
COMP = [c for p in PAIRS for c in p] + ["BR_CVM_018350"]  # GETI: antecessora da AES Tietê na configuração v16.2
inp = cfg["inputs"]

panel = pl.read_parquet(res(inp["panel"])).filter(pl.col("company_id").is_in(COMP))
cand = fp.load_candidates(res(inp["candidates"])).filter(pl.col("company_id").is_in(COMP))
SYM = cand["provider_symbol"].unique().to_list()
prices = pl.read_parquet(res(inp["prices"])).filter(pl.col("provider_symbol").is_in(SYM + [cfg["benchmark_symbol"]]))
sources = pl.read_csv(res(inp["sources"]))
sup = pl.read_parquet(res(inp["supplementary_prices"])).filter(pl.col("provider_symbol").is_in(SYM))
rows = sup.select("provider_symbol").unique().sort("provider_symbol").with_columns(
    pl.lit("observed").alias("status"), pl.lit("s").alias("snapshot"), pl.lit("x").alias("chart_sha256"), pl.lit(None, pl.String).alias("obtained_at"))
sources = pl.concat([sources, rows.select(sources.columns).cast(sources.schema)])
dates = fp.formation_dates(date.fromisoformat(cfg["formation_start"]), date.fromisoformat(cfg["formation_end"]))
corr = fp.load_return_corrections(res(inp["return_corrections"])).filter(pl.col("company_id").is_in(COMP))
vol = pl.read_parquet(res(inp["liquidity_volumes"])).filter(pl.col("provider_symbol").is_in(SYM))
rf = pl.read_parquet(res(inp["risk_free"])).rename({cfg["risk_free_rate_column"]: "rate"})
calendar = pl.read_parquet(CFG.parent / "resultado/calendario.parquet")
fp.market_calendar = lambda p, m: calendar  # o calendário vem das 400 e tantas companhias; aqui só há as dos pares
factors = ms.load_factors(res(inp["market_factors"]))
cap = pl.read_parquet(res(inp["market_capitalization"]), columns=fp.capitalization_columns(cfg["market_signals"])).filter(pl.col("company_id").is_in(COMP))
symset = set(SYM) | {s.split(".")[0] + ".B3" for s in SYM} | {s.split(".")[0] + ".SA" for s in SYM}
refr = fp.load_signal_reference_series([res(x) for x in inp["signal_reference_series"]]).filter(pl.col("provider_symbol").is_in(list(symset)))
trades = (pl.read_parquet(res(inp["liquidity_volumes"]), columns=["provider_symbol", "date", "quantity"]).filter(pl.col("quantity") > 0)
          .select("provider_symbol", "date").filter(pl.col("provider_symbol").is_in(SYM)))


def run(pairs_extra=None, succ_rows=None, strict=False):
    extras = {}
    succ = pl.DataFrame(succ_rows, schema={k: pl.String for k in succ_rows[0]}) if succ_rows else None
    merged, _, _ = fp.assemble(panel, prices, dates, cfg["maximum_statement_age_days"], cfg["minimum_symbols_per_day"], sources, candidates=cand,
                               policy=cfg["instrument_policy"], benchmark_symbol=cfg["benchmark_symbol"], extras=extras, flag_horizon=True, risk_free=rf,
                               supplementary=sup, corrections=corr, correction_source={"snapshot": "s", "chart_sha256": "x"}, liquidity_volumes=vol, successions=succ,
                               label_volume_basis=True, endpoint_b3_trades=True, endpoint_roll_sessions=int(cfg["endpoint_roll_sessions"]),
                               cross_issuer_successions=bool(succ_rows))
    opt = json.loads(json.dumps(cfg["market_signals"]))
    opt["signal_previous_selection_predecessors"] = [p for p in opt["signal_previous_selection_predecessors"] if p["company_id"] in COMP and p["predecessor"] in COMP] + (pairs_extra or [])
    if strict:
        opt["signal_previous_selection_strict"] = True
    return ms.add_market_signals(merged, extras["prices"], factors, cap, opt, reference=refr, successions=succ, trades=trades)


def key(df):
    return df.select("company_id", "formation_date", "ticker", "provider_symbol", "occurrence_start", "selection_status", "selection_reason", "selection_tier", "return_status_3m",
                     "presence", "mean_daily_volume", "full_history", "mom_12_1", "mom_adjustment", "beta_capm", "beta_ff3_mkt", "beta_months", "beta_months_excluded",
                     "beta_months_replaced", "beta_months_previous_selection", "market_value", "entry_3m", "exit_3m", "return_yahoo_adj_3m").sort("company_id", "formation_date")


def liquidity_rows(aes, cesp):
    r = [("BR_CVM_024929", "TIMS3.SA", "TIMP3.B3", "2020-10-13", "BR_CVM_017639"), ("BR_CVM_025640", "AESB3.B3", aes, "2021-03-29", "BR_CVM_018970"),
         ("BR_CVM_026441", "SRNA3.B3", "OMGE3.B3", "2021-12-27", "BR_CVM_023426"), ("BR_CVM_026620", "AURE3.SA", cesp, "2022-03-28", "BR_CVM_002577"),
         ("BR_CVM_024252", "SMLS3.B3", "SMLE3.B3", "2017-10-23", "BR_CVM_023140")]
    return [dict(company_id=x[0], provider_symbol=x[1], predecessor_symbol=x[2], succession_date=x[3], successor_listed_before="false", predecessor_company_id=x[4]) for x in r]


pub = pl.read_parquet(CFG.parent / "resultado/painel_formacao.parquet").filter(pl.col("company_id").is_in(COMP))
k0, kp = key(run()), key(pub)
difs = {}
for c in k0.columns:
    a, b = k0[c], kp[c]
    if a.dtype == pl.Float64:
        d = ((a - b).abs() > 1e-9 * (1 + b.abs())).fill_null(False).sum() + (a.is_null() != b.is_null()).sum()
    else:
        d = (a.cast(pl.String).fill_null("~") != b.cast(pl.String).fill_null("~")).sum()
    if d:
        difs[c] = int(d)

PAIR_D = [{"company_id": s, "predecessor": a} for s, a in PAIRS]
A = key(run(PAIR_D, None, True))
B = key(run(PAIR_D, liquidity_rows("TIET3.B3", "CESP3.B3"), True))
C = key(run(PAIR_D, liquidity_rows("TIET11.B3", "CESP6.B3"), True))

core = ["roa_pct", "equity_assets_pct", "ln_assets", "cfo_assets_pct", "revenue_growth_pct", "debt_assets_pct", "ln_me", "bm"]
bp = (pl.read_parquet(D / "base_principal.parquet", columns=["company_id", "formation_date", "complete_mercado", "liquidez_flexivel", *core])
      .filter(pl.col("company_id").is_in(list(SUC)))
      .with_columns(pl.col("formation_date").cast(pl.Date), pl.lit(True).alias("na_base"), pl.all_horizontal([pl.col(c).is_not_null() for c in core]).alias("_core")).drop(core))
est = pl.read_parquet(D / "estado_empresa_data.parquet", columns=["company_id", "formation_date", "accounting_usable"]).with_columns(pl.col("formation_date").cast(pl.Date))


def sel(f, n):
    return f.select("company_id", "formation_date", *[pl.col(c).alias(c + n) for c in ["ticker", "selection_tier", "beta_capm", "beta_months", "mom_12_1", "return_status_3m", "occurrence_start"]])


KEYS = ["company_id", "formation_date"]
j = (sel(k0, "_v16_2").join(sel(A, "_a"), on=KEYS).join(sel(B, "_b"), on=KEYS).join(C.select(*KEYS, pl.col("beta_capm").alias("beta_capm_c")), on=KEYS)
     .filter(pl.col("company_id").is_in(list(SUC))).join(bp, on=KEYS, how="left").join(est, on=KEYS, how="left")
     .with_columns(pl.col("na_base").fill_null(False), pl.col("complete_mercado").fill_null(False), pl.col("_core").fill_null(False),
                   pl.col("company_id").replace_strict(SUC).alias("sucessora")).sort("sucessora", "formation_date"))
tier_changed = pl.col("selection_tier_v16_2").fill_null("") != pl.col("selection_tier_b").fill_null("")
out = j.filter(pl.col("na_base") | tier_changed).with_columns(
    (~pl.col("complete_mercado") & pl.col("_core") & pl.col("beta_capm_a").is_not_null() & pl.col("mom_12_1_a").is_not_null()).alias("entra_mercado_a"),
    (~pl.col("complete_mercado") & pl.col("_core") & pl.col("beta_capm_b").is_not_null() & pl.col("mom_12_1_b").is_not_null()).alias("entra_mercado_b"))
out.drop("_core").write_csv(SP / "simulacao_por_linha.csv")

differs = lambda x, y: (pl.col(x) - pl.col(y)).abs() > 1e-9
gain = lambda f, c, v: f.filter(pl.col(c + "_v16_2").is_null() & pl.col(c + v).is_not_null()).height
tiers = lambda f: f.filter((pl.col("selection_tier_v16_2") == "fallback") & (pl.col("selection_tier_b") == "main")).height
rows_c = []
for s, t in SUC.items():
    g, p = out.filter(pl.col("company_id") == s), pub.filter((pl.col("company_id") == PRED[s]) & pl.col("ticker").is_not_null())
    b = g.filter(pl.col("na_base"))
    new = g.filter(pl.col("ticker_v16_2").is_null() & pl.col("ticker_b").is_not_null())
    rows_c.append(dict(sucessora=t, sucessora_company_id=s, antecessora_company_id=PRED[s], papeis_selecionados_antecessora=",".join(p["ticker"].unique().sort().to_list()),
                       linhas_selecionadas_antecessora=p.height, linhas_base_sucessora=b.height,
                       beta_nulo_v16_2=b.filter(pl.col("beta_capm_v16_2").is_null()).height, mom_nulo_v16_2=b.filter(pl.col("mom_12_1_v16_2").is_null()).height,
                       ganha_beta_a=gain(b, "beta_capm", "_a"), ganha_mom_a=gain(b, "mom_12_1", "_a"), ganha_beta_b=gain(b, "beta_capm", "_b"), ganha_mom_b=gain(b, "mom_12_1", "_b"),
                       beta_muda_valor=b.filter(pl.col("beta_capm_v16_2").is_not_null() & differs("beta_capm_v16_2", "beta_capm_b")).height,
                       beta_igual=b.filter(pl.col("beta_capm_v16_2").is_not_null() & ~differs("beta_capm_v16_2", "beta_capm_b")).height,
                       formacoes_novas_b=new.height, formacoes_novas_contabil_utilizavel=new.filter(pl.col("accounting_usable").fill_null(False)).height,
                       fallback_vira_main_formacao=tiers(g), fallback_vira_main_base=tiers(b), entra_mercado_a=b.filter(pl.col("entra_mercado_a")).height,
                       entra_mercado_b=b.filter(pl.col("entra_mercado_b")).height,
                       beta_max_dif_a_b=b.select((pl.col("beta_capm_a") - pl.col("beta_capm_b")).abs().max()).item(),
                       beta_max_dif_b_c=b.select((pl.col("beta_capm_b") - pl.col("beta_capm_c")).abs().max()).item()))
pl.DataFrame(rows_c).write_csv(SP / "contagem_sinais.csv")
skip = ("sucessora", "sucessora_company_id", "antecessora_company_id", "papeis_selecionados_antecessora", "beta_max_dif_a_b", "beta_max_dif_b_c")
tot = {k: sum(r[k] for r in rows_c) for k in rows_c[0] if k not in skip}
(SP / "simulacao_resumo.json").write_text(json.dumps(dict(controle=dict(linhas=k0.height, colunas_comparadas=len(k0.columns), diferencas=difs), total=tot,
                                                         strict="signal_previous_selection_strict ligado nas três variantes, sem erro"), ensure_ascii=False, indent=1), encoding="utf8")
print(json.dumps(tot))
print(difs)
print([(r["sucessora"], r["papeis_selecionados_antecessora"], r["linhas_selecionadas_antecessora"]) for r in rows_c])
