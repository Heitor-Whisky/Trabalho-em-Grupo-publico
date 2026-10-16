import pandas as pd, numpy as np, os, json
R = r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo"
S = r"C:\Users\hcarr\AppData\Local\Temp\claude\c--Users-hcarr-OneDrive-Documentos-Mestrado-CI-NCIAS-E-DADOS-APLICADA-Trabalho-em-Grupo\02401a8a-3ca3-496f-82f6-245f1b639bc8\scratchpad"
E = os.path.join(R, r"data\audits\revisao_v11_20261004\evidencias\E16_janelas_novas_divergentes")
cot = pd.read_parquet(os.path.join(S, "cot_17.parquet")); cot["date"] = pd.to_datetime(cot["date"]).dt.strftime("%Y-%m-%d")
cot = cot[cot.bdi_code.isin(["02", "58"])]
ret = pd.read_parquet(os.path.join(S, "ret17.parquet"))
c = pd.read_csv(os.path.join(E, "correcoes.csv"))
dec = pd.read_csv(os.path.join(E, "decisoes.csv"))
def px(t, d):
    r = cot[(cot.ticker == t) & (cot.date == d)]
    assert len(r) == 1, (t, d, len(r))
    return float(r.close_raw.iloc[0]), int(r.quantity.iloc[0]), float(r.quote_factor.iloc[0]), r.bdi_code.iloc[0]
def prev(t, d):
    r = cot[(cot.ticker == t) & (cot.date < d)].sort_values("date").iloc[-1]
    return float(r.close_raw), r.date
# proventos documentados (ex, D) por janela
DOC = {("EUCA4", "2012-09-30"): [("2012-12-28", 0.190493)],
       ("GRND3", "2012-09-30"): [("2012-11-07", 0.288)],
       ("LIGT3", "2012-09-30"): [("2012-12-17", 0.908)],
       ("SHUL4", "2013-09-30"): [("2013-10-24", 0.1183)],
       ("DASA3", "2016-03-31"): [("2016-04-26", 0.02)]}
out = {}
for _, d in dec.iterrows():
    t, fd = d.ticker, d.formation_date
    f = ret[(ret.company_id == d.company_id) & (ret.formation_date == fd)].iloc[0]
    ent, ex = str(f.entry)[:10], str(f.exit)[:10]
    pe, qe, fe, be = px(t, ent); pxx, qx, fx, bx = px(t, ex)
    yret = f.exit_adjusted / f.entry_adjusted - 1
    raw = pxx / pe
    fac = 1.0
    for exd, D in DOC.get((t, fd), []):
        pp, pd_ = prev(t, exd); fac *= pp / (pp - D)
    rr = raw * fac - 1
    row = c[(c.company_id == d.company_id) & (c.formation_date == fd)]
    line = dict(id=d.id, t=t, fd=fd, ent=ent, ex=ex, pe=pe, px=pxx, qe=qe, qx=qx, bdi=(be, bx), qf=(fe, fx), yret_form=f.return_yahoo_adj, yret_calc=yret, yret_dec=d.retorno_yahoo, recalc=rr)
    if len(row):
        r0 = row.iloc[0]; line.update(csv=r0["return"], diff=rr - r0["return"], vol_ok=(qe == r0.entry_volume and qx == r0.exit_volume), typ=r0.correction_type)
    out[d.id] = line
# documentais
ifc = (5.70 + 0.283749772539 * 0.50) / 4.91 - 1
fiq = (4.89 * 1.10229824 + 0.042480334 + 0.566404454) / 4.55 - 1
out["E16-12"]["recalc"] = ifc; out["E16-12"]["diff"] = ifc - out["E16-12"]["csv"]
out["E16-15"]["recalc"] = fiq; out["E16-15"]["diff"] = fiq - out["E16-15"]["csv"]
for k, v in out.items():
    print(k, v["t"], v["fd"], v["ent"], v["ex"], f"P {v['pe']}->{v['px']} q {v['qe']}/{v['qx']} bdi {v['bdi']} qf {v['qf']}", f"yahoo form {v['yret_form']:.6f} calc {v['yret_calc']:.6f} dec {v['yret_dec']:.6f}", f"recalc {v['recalc']:.8f}", (f"csv {v['csv']:.8f} diff {v['diff']:.1e} vol_ok {v['vol_ok']} {v['typ']}" if 'csv' in v else "sem linha"))
# PDGR3 / RECV3 alternatives
print("PDGR3 B3", 4.52/1.65-1, "Yahoo", out["E16-10"]["yret_form"])
print("RECV3 aviso reinvest", 14.03/11.01*11.01/(11.01-1.023968)-1, "doc sem reinv", (14.03+1.023968)/11.01-1, "B3", 14.03/11.01*11.01/(11.01-0.682645)-1)
print("FIQE3 com reinvest (conv b3)", None)
