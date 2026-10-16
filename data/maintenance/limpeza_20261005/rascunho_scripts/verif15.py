"""Verificação independente das 15 correções do E03 (recalcula a partir de COTAHIST, B3 eventos e Yahoo)."""
import math, sys, json
from datetime import date, datetime
from pathlib import Path
import polars as pl

sys.stdout.reconfigure(encoding="utf-8")
ROOT = Path(r"C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo")
E03 = ROOT / "data/audits/revisao_v11_20261004/evidencias/E03_omissoes_proventos"
OUT = Path(__file__).resolve().parent

import os
MODE = os.environ.get("MODE", "15")
if MODE == "15":
    corr = pl.read_parquet(E03 / "correcoes_omissoes.parquet")
else:
    om = pl.read_csv(E03 / "omissoes.csv", infer_schema_length=0).filter((pl.col("omissao") == "total") & (pl.col("decisao") == "manter_com_alerta"))
    corr = om.select("company_id", pl.col("formation_date").str.to_date(), pl.col("retorno_b3").cast(pl.Float64).alias("return"))
raw = pl.read_parquet(ROOT / "data/audits/formacao_v9_20261003/resultado_sem_correcoes/retornos_formacao.parquet")
res = pl.read_parquet(ROOT / "data/audits/formacao_v9_20261003/resultado/retornos_formacao.parquet")
K = ["company_id", "formation_date"]
y = pl.read_parquet(ROOT / "data/research/precos_yahoo_20261003/precos.parquet")


def ev_cash():
    out = []
    for d in ["eventos_b3_20261002", "eventos_b3_recuperadas_20261003"]:
        e = pl.read_parquet(ROOT / f"data/research/{d}/eventos_dinheiro.parquet").with_columns(pl.lit(d).alias("coleta"))
        out.append(e.select(sorted(set(e.columns) & {"code", "typeStock", "dateApproval", "valueCash", "corporateAction", "lastDatePriorEx",
                                                       "dateClosingPricePriorExDate", "closingPricePriorExDate", "coleta"})))
    e = pl.concat(out, how="diagonal")
    num = lambda c: pl.col(c).str.replace_all(r"\.", "").str.replace(",", ".").cast(pl.Float64)
    return e.with_columns(num("valueCash").alias("D"), num("closingPricePriorExDate").alias("Pb3"),
                          pl.col("lastDatePriorEx").str.to_date("%d/%m/%Y").alias("com"))


def ev_ratio():
    out = []
    for d in ["eventos_b3_20261002", "eventos_b3_recuperadas_20261003"]:
        out.append(pl.read_parquet(ROOT / f"data/research/{d}/eventos_acoes.parquet"))
    e = pl.concat(out, how="diagonal")
    return e.with_columns(pl.col("lastDatePrior").str.to_date("%d/%m/%Y", strict=False).alias("com"))


CASH = ev_cash()
RATIO = ev_ratio()
TYPE = {"3": ["ON"], "4": ["PN"], "5": ["PNA"], "6": ["PNB"], "11": ["UNT"]}
ALT = {"AXIA3": ["ELET3", "AXIA3"], "MOTV3": ["CCRO3", "MOTV3"], "SAUD3": ["ODPV3", "SAUD3"], "DXCO3": ["DTEX3", "DXCO3"], "OIBR3": ["OIBR3"]}
CODES = {"AXIA3": ["AXIA", "ELET"], "MOTV3": ["MOTV", "CCRO"], "SAUD3": ["SAUD", "ODPV"], "TAEE11": ["TAEE"], "DXCO3": ["DXCO", "DTEX"]}


def cotahist(tickers, d0, d1):
    frames = []
    for yr in range(d0.year, d1.year + 1):
        f = ROOT / f"data/research/cotahist_vista_v11_20261004/anos/COTAHIST_VISTA_{yr}.parquet"
        frames.append(pl.scan_parquet(f).filter(pl.col("ticker").is_in(tickers) & pl.col("bdi_code").is_in(["02", "12", "96"]))
                      .select("date", "ticker", "bdi_code", "close_raw", "close_per_unit", "quote_factor", "quantity", "dist_number", "isin",
                              "source_line").collect())
    c = pl.concat(frames).with_columns(pl.col("date").str.to_date())
    return c.filter(pl.col("date").is_between(d0, d1)).sort("date")


rows = []
for r in corr.iter_rows(named=True):
    key = (r["company_id"], r["formation_date"])
    w = raw.filter((pl.col("company_id") == key[0]) & (pl.col("formation_date") == key[1])).to_dicts()[0]
    wr = res.filter((pl.col("company_id") == key[0]) & (pl.col("formation_date") == key[1])).to_dicts()[0]
    sym = w["provider_symbol"]; tk = sym.replace(".SA", "")
    entry, exit_ = w["entry"], w["exit"]
    # Yahoo
    ys = y.filter((pl.col("provider_symbol") == sym) & pl.col("date").is_between(entry, exit_) & pl.col("close").is_not_null() & pl.col("adjusted_close").is_not_null()).sort("date")
    ye = ys.filter(pl.col("date") == entry).to_dicts()[0]; yx = ys.filter(pl.col("date") == exit_).to_dicts()[0]
    r_y = yx["adjusted_close"] / ye["adjusted_close"] - 1
    # COTAHIST
    tks = ALT.get(tk, [tk])
    c = cotahist(tks, date(entry.year, 1, 1) if False else entry.replace(day=1), exit_)
    # one bar per date: prefer current ticker on/after first date it appears
    c = c.filter(pl.col("bdi_code") == "02").sort(["date", "ticker"])
    # lineage: use old ticker until new appears
    if len(tks) > 1:
        first_new = c.filter(pl.col("ticker") == tks[-1])["date"].min() or date(2100, 1, 1)
        c = c.filter(((pl.col("ticker") == tks[0]) & (pl.col("date") < first_new)) |
                     ((pl.col("ticker") == tks[-1]) & (pl.col("date") >= first_new)))
    c = c.unique(subset=["date"], keep="first").sort("date")
    cw = c.filter(pl.col("date").is_between(entry, exit_))
    pe = cw.filter(pl.col("date") == entry).to_dicts(); px = cw.filter(pl.col("date") == exit_).to_dicts()
    # cash events (com date in [entry, exit))
    suf = tk[4:]
    codes = CODES.get(tk, [tk[:4]])
    ev = CASH.filter(pl.col("code").is_in(codes) & pl.col("typeStock").is_in(TYPE[suf]) & (pl.col("com") >= entry) & (pl.col("com") < exit_))
    evu = ev.unique(subset=["com", "D", "corporateAction", "typeStock"]).sort("com")
    ratio = RATIO.filter(pl.col("code").is_in(codes) & (pl.col("com") >= entry) & (pl.col("com") < exit_))
    dates = cw["date"].to_list()
    adj = 0.0; details = []; omit_sum = 0.0
    fy = {d: math.log(a / cl) for d, a, cl in zip(ys["date"], ys["adjusted_close"], ys["close"])}
    ydates = ys["date"].to_list()
    by_ex = {}
    for e in evu.iter_rows(named=True):
        com = e["com"]
        pc = cw.filter(pl.col("date") == com)["close_per_unit"].to_list()
        exd = next((d for d in dates if d > com), None)
        cb3 = -math.log(1 - e["D"] / e["Pb3"])
        by_ex.setdefault(exd, []).append((e, pc[0] if pc else None, cb3))
    for exd, lst in sorted(by_ex.items(), key=lambda t: t[0]):
        cb3 = sum(x[2] for x in lst)
        com = lst[0][0]["com"]
        yc = max((d for d in ydates if d <= com), default=None); yx_ = min((d for d in ydates if d >= exd), default=None)
        cy = fy[yx_] - fy[yc] if (yc and yx_) else None
        omitted = cy is not None and abs(cy) <= 1e-6
        if omitted:
            omit_sum += cb3
        adj += cb3
        details.append({"ex": str(exd), "com": str(com), "acoes": "+".join(x[0]["corporateAction"] for x in lst),
                        "D": [x[0]["D"] for x in lst], "Pb3": lst[0][0]["Pb3"], "P_cotahist_com": lst[0][1], "c_b3": cb3, "c_y": cy,
                        "omitido": omitted})
    r_b3 = (px[0]["close_per_unit"] / pe[0]["close_per_unit"]) * math.exp(adj) - 1 if (pe and px) else None
    resid = (math.log(1 + r_b3) - math.log(1 + r_y) - omit_sum) if r_b3 is not None else None
    resid_all = (math.log(1 + r_b3) - math.log(1 + r_y) - sum(d["c_b3"] - (d["c_y"] or 0) for d in details)) if r_b3 is not None else None
    # Yahoo factor changes on days that are not ex-dates
    exs = set(by_ex.keys())
    fchg = []
    for a, b in zip(ydates[:-1], ydates[1:]):
        dlt = fy[b] - fy[a]
        if abs(dlt) > 1e-6 and not any(a < x <= b for x in exs):
            fchg.append((str(b), dlt))
    # Yahoo close vs COTAHIST close on window days
    m = ys.select("date", pl.col("close").alias("yc")).join(cw.select("date", pl.col("close_per_unit").alias("bc")), on="date", how="full", coalesce=True)
    diff_days = m.filter(((pl.col("yc") - pl.col("bc")).abs() > 0.006) | pl.col("yc").is_null() | pl.col("bc").is_null())
    rows.append({"company_id": key[0], "formation_date": str(key[1]), "sym": sym, "entry": str(entry), "exit": str(exit_),
                 "next_formation": str(w["next_formation_date"]), "status_raw": w["return_status"],
                 "r_y_raw_formacao": w["return_yahoo_adj"], "r_y_recalc": r_y, "r_b3_recalc": r_b3, "r_b3_e03": r["return"],
                 "dif_b3": (r_b3 - r["return"]) if (r_b3 is not None and r["return"] is not None) else None, "resid_log": resid, "resid_all_events": resid_all, "omit_sum": omit_sum,
                 "vol_entry": pe[0]["quantity"] if pe else None, "vol_exit": px[0]["quantity"] if px else None,
                 "cot_tickers": cw["ticker"].unique().to_list(), "n_ratio_events": ratio.height,
                 "ratio_events": ratio.select("code", "label", "factor", "com").to_dicts(),
                 "eventos": details, "fator_yahoo_fora_ex": fchg, "dias_preco_diverge": diff_days.height,
                 "dias_preco_diverge_lista": [(str(a), b, c_) for a, b, c_ in diff_days.select("date", "yc", "bc").iter_rows()][:8],
                 "res_return_yahoo_adj": wr["return_yahoo_adj"], "res_status": wr["return_status"]})

for x in rows:
    print(json.dumps(x, ensure_ascii=False, default=str))
(OUT / f"verif_{MODE}.json").write_text(json.dumps(rows, ensure_ascii=False, default=str, indent=1), encoding="utf-8")
