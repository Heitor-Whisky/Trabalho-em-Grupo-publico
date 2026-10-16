"""Recalculo independente do lucro TTM (3.11) das 20 formacoes 'corrigir' a partir dos ZIPs brutos da CVM.
TTM = anual(DFP) + YTD_atual(ITR) - YTD_comparativo(ITR atual, PENULTIMO). Para ref = fim de exercicio usa o anual.
"""
import sys
from cvm import load
import polars as pl

CASES = [
    # cd, ref, fy_end_month_day, scope, expected, overrides {(dt_refer, ini, fim): value}
    (12190, "2022-03-31", "con", 68508),
    (20702, "2021-09-30", "con", -79303),
    (20702, "2022-09-30", "con", -31126),
    (20125, "2021-06-30", "con", 365759),
    (2453, "2022-09-30", "con", 3650202),
    (25585, "2022-09-30", "con", 2782521),
    (11207, "2011-09-30", "ind", -10279),
    (16101, "2017-12-31", "con", -850137),
    (16101, "2018-03-31", "con", -857889),
    (16101, "2018-06-30", "con", -707186),
    (23485, "2017-12-31", "con", -264012),
    (23485, "2018-03-31", "con", -72886),
    (23485, "2018-06-30", "con", -77096),
    (20451, "2018-06-30", "con", -52862),
    (11975, "2019-12-31", "con", -35783),
    (11975, "2020-06-30", "con", -26682),
    (12319, "2019-09-30", "con", -15009),
]
# Cemig: 3.11 de 9M21 no ITR 3T21 corrigido para 2.790.467
OVR = {(2453, "2021-09-30", "2021-01-01", "2021-09-30"): 2790467.0}


def v(df, ini, fim, dt_refer=None):
    x = df.filter((pl.col("DT_INI_EXERC") == ini) & (pl.col("DT_FIM_EXERC") == fim))
    if dt_refer:
        x = x.filter(pl.col("DT_REFER") == dt_refer)
    if x.height == 0:
        return None, None
    # pega a maior versao
    x = x.sort("VERSAO", descending=True)
    return float(x["VL_CONTA"][0]), x["DT_REFER"][0] + " v" + x["VERSAO"][0]


rows = []
for cd, ref, sc, exp in CASES:
    y, m = int(ref[:4]), int(ref[5:7])
    acc = ["3.11"]
    if m == 12:
        d = load("dfp", y, cd, accounts=acc, scopes=(sc,))
        d = d.with_columns(pl.when(pl.col("DT_INI_EXERC").str.slice(5, 5) != "01-01").then(pl.lit(f"{y}-01-01")).otherwise(pl.col("DT_INI_EXERC")).alias("DT_INI_EXERC"))
        val, src = v(d, f"{y}-01-01", f"{y}-12-31")
        rows.append((cd, ref, exp, val, f"anual {src}"))
        continue
    dfp = load("dfp", y - 1, cd, accounts=acc, scopes=(sc,))
    dfp = dfp.filter(pl.col("DT_REFER") == f"{y-1}-12-31").with_columns(
        pl.when(pl.col("DT_FIM_EXERC") == f"{y-1}-12-31").then(pl.lit(f"{y-1}-01-01")).otherwise(pl.col("DT_INI_EXERC")).alias("DT_INI_EXERC"))
    fy, s1 = v(dfp, f"{y-1}-01-01", f"{y-1}-12-31")
    itr = load("itr", y, cd, accounts=acc, scopes=(sc,), dt_refer=ref)
    ytd, s2 = v(itr, f"{y}-01-01", ref)
    prev_ref = f"{y-1}{ref[4:]}"
    ytdp, s3 = v(itr, f"{y-1}-01-01", prev_ref)
    # sobrescritas (ITR de y-1 corrigido)
    try:
        itrp = load("itr", y - 1, cd, accounts=acc, scopes=(sc,), dt_refer=prev_ref)
        ytdp_orig, s4 = v(itrp, f"{y-1}-01-01", prev_ref)
    except FileNotFoundError:
        ytdp_orig = "sem ITR"
    k = (cd, prev_ref, f"{y-1}-01-01", prev_ref)
    if k in OVR:
        ytdp_used = ytdp  # comparativo do ITR atual
        note = f"ITR {prev_ref} original={ytdp_orig} corrigido={OVR[k]}"
    else:
        ytdp_used = ytdp
        note = f"ITR {prev_ref} original={ytdp_orig}"
    ttm = None if None in (fy, ytd, ytdp_used) else fy + ytd - ytdp_used
    rows.append((cd, ref, exp, ttm, f"FY{y-1}={fy} ({s1}) YTD={ytd} YTDcomp(ITR atual)={ytdp} | {note}"))

for r in rows:
    cd, ref, exp, val, note = r
    diff = None if val is None else val - exp
    print(f"{cd:>6} {ref} esperado={exp:>12} recalc={val} dif={diff} | {note}")
