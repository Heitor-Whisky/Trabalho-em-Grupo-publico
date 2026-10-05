# Retorno na convencao da serie B3/Yahoo do projeto: g = P_ex / (P_anterior - D) no dia ex,
# com D = proporcao x fechamento do ativo distribuido no 1o pregao (ou dinheiro). Rodar da raiz.
import polars as pl
A = "data/research/cotahist_vista_v11_20261004/anos/COTAHIST_VISTA_{}.parquet"
def serie(tks, a, b):
    out = []
    for y in range(int(a[:4]) - (1 if a[5:7] == "01" else 0), int(b[:4]) + 1):
        out.append(pl.scan_parquet(A.format(y)).filter(pl.col("ticker").is_in(tks)).select("date", "ticker", "close_per_unit").collect())
    s = pl.concat(out).sort("date").unique("date", keep="last").sort("date")
    return s
def px(t, d):
    return pl.scan_parquet(A.format(d[:4])).filter((pl.col("ticker") == t) & (pl.col("date") == d)).select("close_per_unit").collect().item()
casos = {
 "PCAR3": (["PCAR3"], "2023-07-03", "2023-10-02", {"2023-08-23": 1.0 * px("EXCO32", "2023-08-23")}, -81.847651, -6.645057),
 "VAMO3": (["VAMO3"], "2024-10-01", "2025-01-02", {"2024-12-02": 0.268262046, "2024-12-16": 1.15136366 * px("AMOB3", "2024-12-16")}, -25.348218, -18.580098),
 "AZEV3": (["AZEV3"], "2025-01-02", "2025-03-31", {"2025-02-14": px("AZTE3", "2025-02-14")}, -5.102041, 105.102041),
 "AXIA3": (["ELET3", "AXIA3"], "2025-10-01", "2026-01-02", {"2025-11-17": 1.889535942, "2025-12-22": 0.2628378881074 * px("AXIA7", "2025-12-22")}, -2.39268, 22.123731),
 "CYRE3": (["CYRE3"], "2025-10-01", "2026-01-02", {"2025-12-10": 2.729921205, "2026-01-02": 0.18958333333 * px("CYRE4", "2026-01-02")}, -15.466279, 1.811308),
 "RENT3": (["RENT3"], "2025-10-01", "2026-01-02", {"2025-12-18": 0.5154782, "2025-12-30": 0.0384609533429 * px("RENT4", "2025-12-30")}, 9.953994, 13.849407),
 "GFSA3": (["GFSA3"], "2017-04-03", "2017-06-30", {"2017-04-28": px("TEND3", "2017-05-04")}, -39.888889, -5.481481),
 "CSAN3": (["CSAN3"], "2014-10-01", "2015-01-02", {"2014-10-06": px("RLOG3", "2014-10-06"), "2014-10-15": 0.369588473}, -15.980634, -17.288329),
 "MRVE3": (["MRVE3"], "2018-10-01", "2019-01-02", {"2018-12-14": 0.33, "2018-12-21": 0.07215075382 * px("LOGG3", "2018-12-21")}, 18.504445, 17.237522),
 "BRAP3": (["BRAP3"], "2021-10-01", "2022-01-03", {"2021-12-17": 0.332373453 * px("VALE3", "2021-12-17") + 5.494409924}, 11.421209, 9.955577),
}
for k, (tks, a, b, ev, v9, hold) in casos.items():
    s = serie(tks, a, b).filter((pl.col("date") >= a) & (pl.col("date") <= b))
    p = s["close_per_unit"].to_list(); d = s["date"].to_list()
    g = 1.0
    for i in range(1, len(p)):
        D = ev.get(d[i], 0.0)
        g *= p[i] / (p[i - 1] - D)
    # reinvestimento no fechamento do dia ex: (P_ex + D)/P_anterior
    g2 = 1.0
    for i in range(1, len(p)):
        D = ev.get(d[i], 0.0)
        g2 *= (p[i] + D) / p[i - 1]
    print(f"{k}: v9 {v9:+.2f} | manter ate a saida {hold:+.2f} | convencao do projeto (P/(P_ant-D)) {100*(g-1):+.2f} | reinvestir no fechamento ex {100*(g2-1):+.2f}")
