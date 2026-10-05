# -*- coding: utf-8 -*-
"""Verificação adversarial E10: recálculo independente (séries B3 + COTAHIST + Yahoo), sem ler as tabelas intermediárias do E10.
Lê do E10 só reconstrucoes.csv (o que se verifica) e proporcoes_avisos.csv (a proporção alegada, conferida depois no texto)."""
import datetime as dt
import json
import math
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
E10 = ROOT / "data/audits/revisao_v11_20261004/evidencias/E10_subscricoes_direitos"
OUT = Path(__file__).resolve().parent
SER = [ROOT / "data/research/serie_b3_20261002/series_b3.parquet", ROOT / "data/research/serie_b3_recuperadas_20261003/series_b3.parquet",
       ROOT / "data/research/serie_b3_sucessoes_v11_20261004/series_b3.parquet"]
COT = ROOT / "data/research/cotahist_vista_v11_20261004/anos"
YAH = ROOT / "data/research/precos_yahoo_20261003/precos.parquet"
F11 = ROOT / "data/audits/formacao_v11_20261004/resultado_v11a_sem_correcoes/retornos_formacao.parquet"

R = pl.read_csv(E10 / "reconstrucoes.csv", infer_schema_length=0).with_columns(
    pl.col("formation_date", "entry", "exit").str.to_date())
FLOATS = ["entry_adjusted", "exit_adjusted", "entry_volume", "exit_volume", "return_v9", "retorno_reconstruido", "retorno_sem_direito",
          "retorno_proposto", "dif_pp", "banda_um_tick_pp", "proventos_por_acao", "acoes_por_acao_inicial", "valor_direitos"]
R = R.with_columns([pl.col(c).cast(pl.Float64) for c in FLOATS])
P = pl.read_csv(E10 / "tabelas/proporcoes_avisos.csv", infer_schema_length=0).with_columns(pl.col("data_ex").str.to_date())

R = R.with_columns(pl.col("provider_symbol").str.replace(r"\.(SA|B3)$", ".B3").alias("b3sym"))
syms = sorted(set(R["b3sym"].to_list()) | {"GOLL54.B3", "AZUL3.B3"})
cols = ["provider_symbol", "date", "close", "close_raw", "financial_volume", "trades", "isin", "dist_number", "source_ticker",
        "cash_per_share", "share_ratio", "events", "ex_marks", "break_reason", "log_gross"]
fr = []
for f in SER:
    lf = pl.scan_parquet(f)
    fr.append(lf.filter(pl.col("provider_symbol").is_in(syms)).select(cols).with_columns(pl.lit(f.parent.name).alias("grupo")).collect())
S = pl.concat(fr, how="vertical_relaxed").sort("provider_symbol", "date").with_columns(pl.col("ex_marks").fill_null(""), pl.col("events").fill_null(""))
dup = S.group_by("provider_symbol").agg(pl.col("grupo").n_unique().alias("n")).filter(pl.col("n") > 1)
assert dup.height == 0, dup

roots = set(S["source_ticker"].drop_nulls().str.slice(0, 4).unique().to_list())
for d in R["direitos"].drop_nulls().to_list():
    for t in d.split(";"):
        t = t.strip()
        if t:
            roots.add(t[:4])
roots |= {"GOLL", "AZUL"}
C = (pl.scan_parquet(str(COT / "*.parquet")).filter(pl.col("ticker").str.slice(0, 4).is_in(sorted(roots)))
     .select("date", "ticker", "bdi_code", "share_spec", "isin", "close_raw", "quote_factor", "close_per_unit", "trades_count", "quantity",
             "volume", "dist_number", "source_file", "source_line").collect().with_columns(pl.col("date").str.to_date()))
DIR = C.filter(pl.col("share_spec").str.starts_with("DIR"))
EMI = DIR.group_by("ticker", "isin").agg(pl.col("date").min().alias("d0"), pl.col("date").max().alias("d1"), pl.len().alias("pregoes"),
                                          pl.col("share_spec").first().alias("spec"), pl.col("quote_factor").unique().alias("qf"))
ACO = C.filter(~pl.col("share_spec").str.starts_with("DIR") & ~pl.col("share_spec").str.contains("REC"))

Y = pl.scan_parquet(YAH).filter(pl.col("provider_symbol").is_in(sorted(set(R["provider_symbol"].to_list()) | {"^BVSP"}))).select(
    "provider_symbol", "date", "close", "adjusted_close").collect().sort("provider_symbol", "date").with_columns(
    pl.col("adjusted_close").shift(1).over("provider_symbol").alias("ya_prev"))
MKT = Y.filter(pl.col("provider_symbol") == "^BVSP").with_columns((pl.col("adjusted_close") / pl.col("ya_prev")).log().alias("lr_mkt")).select("date", "lr_mkt")
S = S.join(MKT, on="date", how="left").with_columns((pl.col("log_gross") - pl.col("lr_mkt")).alias("lr_anormal"),
                                                     pl.col("close").shift(1).over("provider_symbol").alias("close_prev"))

F = pl.read_parquet(F11).select("company_id", "formation_date", pl.col("provider_symbol").alias("ps11"), pl.col("entry").alias("en11"),
                                pl.col("exit").alias("ex11"), pl.col("return_status").alias("st11"), pl.col("entry_close").alias("ec11"),
                                pl.col("exit_close").alias("xc11"), pl.col("entry_adjusted").alias("ea11"), pl.col("exit_adjusted").alias("xa11"))


def p95(sym, d):
    x = S.filter((pl.col("provider_symbol") == sym) & (pl.col("date") < d) & pl.col("break_reason").is_null() & (pl.col("events") == "")
                 & pl.col("lr_anormal").is_not_null()).tail(250)
    return (float(x["lr_anormal"].abs().quantile(0.95)) if x.height >= 60 else None), x.height


wrows, erows = [], []
for w in R.iter_rows(named=True):
    sym = w["b3sym"]
    s = S.filter((pl.col("provider_symbol") == sym) & (pl.col("date") <= w["exit"]))
    pe = s.filter(pl.col("date") <= w["entry"]).tail(1).row(0, named=True)
    inw = s.filter((pl.col("date") > w["entry"]) & (pl.col("date") <= w["exit"]))
    gol = (w["company_id"], w["formation_date"]) == ("BR_CVM_019569", dt.date(2025, 3, 31))
    if gol:
        gx = ACO.filter((pl.col("ticker") == "GOLL54") & (pl.col("date") <= w["exit"])).sort("date").tail(1).row(0, named=True)
        px = {"date": gx["date"], "close": gx["close_per_unit"], "financial_volume": gx["volume"], "source_ticker": "GOLL54"}
    else:
        px = s.tail(1).row(0, named=True)
    # COTAHIST independente nas pontas (lote padrão do source_ticker)
    def cot(tk, d):
        x = ACO.filter((pl.col("ticker") == tk) & (pl.col("date") == d))
        return x.sort("volume", descending=True).row(0, named=True) if x.height else None
    ce, cx = cot(pe["source_ticker"], pe["date"]), cot(px["source_ticker"], px["date"])
    N, cash, ratios = 1.0, 0.0, []
    Nat = {}
    smarks, others = [], []
    for b in inw.iter_rows(named=True):
        if b["cash_per_share"]:
            cash += N * b["cash_per_share"]
        Nat[b["date"]] = N
        if "S" in b["ex_marks"] and b["break_reason"] is not None:
            smarks.append(b["date"])
        elif b["break_reason"] is not None:
            others.append(f"{b['date']} {b['break_reason']} ({b['ex_marks']})")
        if b["share_ratio"] and b["share_ratio"] != 1.0:
            ratios.append((b["date"], b["share_ratio"]))
            N *= b["share_ratio"]
    srcs = sorted(set(inw["source_ticker"].drop_nulls().to_list()) | {pe["source_ticker"]})
    rr = sorted({t[:4] for t in srcs})
    univ = EMI.filter(pl.col("ticker").str.slice(0, 4).is_in(rr) & (pl.col("d0") > w["entry"]) & (pl.col("d0") <= w["exit"])).sort("d0")
    # eventos alegados pelo E10
    dex = [dt.date.fromisoformat(x.strip()) for x in (w["datas_ex"] or "").split(";") if x.strip()]
    dts = [x.strip() for x in (w["direitos"] or "").split(";")]
    rights_val, evs_ok, parts = 0.0, True, []
    for i, d in enumerate(dex):
        tk = dts[i] if i < len(dts) and dts[i] else None
        pr = P.filter((pl.col("company_id") == w["company_id"]) & (pl.col("data_ex") == d))
        prop = float(pr["direitos_por_acao"][0]) if pr.height and pr["direitos_por_acao"][0] not in (None, "") else None
        pst = pr["status"][0] if pr.height else None
        ptk = pr["direito_ticker"][0] if pr.height else None
        e = {"company_id": w["company_id"], "formation_date": w["formation_date"], "decisao": w["decisao"], "data_ex": d, "direito_e10": tk,
             "prop_aviso": prop, "prop_status": pst, "prop_ticker": ptk, "N_no_ex": Nat.get(d)}
        if tk:
            em = EMI.filter(pl.col("ticker") == tk).filter((pl.col("d0") >= d - dt.timedelta(days=3)) & (pl.col("d0") <= d + dt.timedelta(days=30)))
            if em.height > 1:
                em = em.sort("pregoes", descending=True)
            if em.height:
                isin = em["isin"][0]
                bars = DIR.filter((pl.col("isin") == isin) & (pl.col("date") <= w["exit"])).sort("date")
                e.update({"dir_isin": isin, "dir_spec": em["spec"][0], "dir_d0": em["d0"][0], "dir_d1": em["d1"][0], "dir_qf": str(em["qf"][0].to_list())})
                if bars.height:
                    lb = bars.row(-1, named=True)
                    e.update({"dir_data": lb["date"], "dir_close": lb["close_per_unit"], "dir_qf_ult": lb["quote_factor"], "dir_trades_ult": lb["trades_count"],
                              "dir_qtd_ult": lb["quantity"], "dir_vol_ult": lb["volume"], "dir_pregoes_ate_saida": bars.height,
                              "dir_negocios_ate_saida": int(bars["trades_count"].sum()), "tick": 0.01 / lb["quote_factor"],
                              "no_piso": abs(lb["close_per_unit"] - 0.01 / lb["quote_factor"]) < 1e-12,
                              "dir_fonte": f"{lb['source_file']}:{lb['source_line']}"})
                    n_ex = Nat.get(d, 1.0) if d in Nat else (N if gol else 1.0)
                    if prop is not None:
                        rights_val += n_ex * prop * lb["close_per_unit"]
                        e["banda_pp"] = (0.01 / lb["quote_factor"]) * prop / pe["close"] * 100
                    else:
                        evs_ok = False
                else:
                    evs_ok = False
            else:
                evs_ok = False
        else:
            evs_ok = False
        # véspera e portão
        sym_n = "GOLL4.B3" if gol else sym
        bx = S.filter((pl.col("provider_symbol") == sym_n) & (pl.col("date") <= d)).tail(2)
        cprev = bx["close"][0] if bx.height == 2 and bx["date"][1] == d else (bx["close"][-1] if bx.height else None)
        e["close_vespera"] = cprev
        e["ruido_p95"], e["ruido_n"] = p95(sym_n, d)
        if e.get("tick") and prop is not None and cprev:
            e["tick_prop_vespera"] = e["tick"] * prop / cprev
            e["portao_ok"] = e["ruido_p95"] is not None and e["tick_prop_vespera"] <= e["ruido_p95"]
        # Yahoo no dia ex
        if w["provider_symbol"].endswith(".SA"):
            yy = Y.filter((pl.col("provider_symbol") == w["provider_symbol"]) & (pl.col("date") == d))
            sb = S.filter((pl.col("provider_symbol") == sym) & (pl.col("date") == d))
            if yy.height and sb.height and sb["close_prev"][0]:
                g = sb["close"][0] * (sb["share_ratio"][0] or 1.0) / (sb["close_prev"][0] - (sb["cash_per_share"][0] or 0.0))
                lg = math.log((yy["adjusted_close"][0] / yy["ya_prev"][0]) / g)
                e["yahoo_log_fator"] = lg
                e["yahoo_trat"] = "sem_ajuste" if abs(lg) <= 0.002 else "fator"
                e["s_ex_marks"] = sb["ex_marks"][0]
                e["s_break"] = sb["break_reason"][0]
        erows.append(e)
    p_entry, p_exit = pe["close"], px["close"]
    r_sem = (N * p_exit + cash) / p_entry - 1
    r_rec = (N * p_exit + cash + rights_val) / p_entry - 1 if evs_ok and dex else None
    wrows.append({"company_id": w["company_id"], "formation_date": w["formation_date"], "decisao": w["decisao"], "ticker": w["ticker"],
                  "provider_symbol": w["provider_symbol"], "b3sym": sym, "entry": w["entry"], "exit": w["exit"],
                  "entry_bar": pe["date"], "exit_bar": px["date"], "p_entry": p_entry, "p_exit": p_exit,
                  "vol_entry": pe["financial_volume"] if pe["date"] == w["entry"] else 0.0,
                  "vol_exit": px["financial_volume"] if px["date"] == w["exit"] else 0.0,
                  "cot_entry": ce["close_per_unit"] if ce else None, "cot_exit": cx["close_per_unit"] if cx else None,
                  "cot_entry_vol": ce["volume"] if ce else None, "cot_exit_vol": cx["volume"] if cx else None,
                  "N": N, "cash": cash, "ratios": "; ".join(f"{a}:x{b:.6g}" for a, b in ratios), "rights_val": rights_val if evs_ok else None,
                  "r_sem": r_sem, "r_rec": r_rec, "s_marks": "; ".join(str(x) for x in smarks), "outras_quebras": "; ".join(others),
                  "univ_dir": "; ".join(f"{x['ticker']}({x['spec'].strip()},{x['d0']}..{x['d1']},{x['pregoes']}p)" for x in univ.iter_rows(named=True)),
                  "srcs": ",".join(srcs),
                  "e10_entry_adj": w["entry_adjusted"], "e10_exit_adj": w["exit_adjusted"], "e10_rec": w["retorno_reconstruido"],
                  "e10_sem": w["retorno_sem_direito"], "e10_prop": w["retorno_proposto"], "e10_cash": w["proventos_por_acao"],
                  "e10_N": w["acoes_por_acao_inicial"], "e10_rights": w["valor_direitos"], "e10_vol_e": w["entry_volume"], "e10_vol_x": w["exit_volume"],
                  "e10_datas_ex": w["datas_ex"], "e10_direitos": w["direitos"], "return_v9": w["return_v9"], "ramo": w["ramo"]})
W = pl.DataFrame(wrows, infer_schema_length=None).join(F, on=["company_id", "formation_date"], how="left")
EV = pl.DataFrame(erows, infer_schema_length=None)
W.write_parquet(OUT / "v1_janelas.parquet")
EV.write_parquet(OUT / "v1_eventos.parquet")
print(W.height, EV.height)
