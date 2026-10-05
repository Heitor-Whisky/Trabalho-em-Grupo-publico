import pandas as pd, numpy as np, os
R = r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo"
S = r"C:\Users\hcarr\AppData\Local\Temp\claude\c--Users-hcarr-OneDrive-Documentos-Mestrado-CI-NCIAS-E-DADOS-APLICADA-Trabalho-em-Grupo\02401a8a-3ca3-496f-82f6-245f1b639bc8\scratchpad"
E = os.path.join(R, r"data\audits\revisao_v11_20261004\evidencias\E16_janelas_novas_divergentes")
c = pd.read_csv(os.path.join(E, "correcoes.csv"))
p = pd.read_parquet(os.path.join(E, "correcoes.parquet"))
# csv vs parquet
cc = c.copy(); pp = p.copy()
for col in cc.columns:
    if cc[col].dtype.kind == 'f':
        assert np.allclose(cc[col], pp[col], rtol=0, atol=1e-12), col
    else:
        assert (cc[col].astype(str) == pp[col].astype(str)).all(), col
print("csv == parquet:", len(c), "linhas; chaves únicas:", c[["company_id","formation_date"]].drop_duplicates().shape[0])
ret = pd.read_parquet(os.path.join(S, "ret17.parquet"))
b3 = pd.read_parquet(os.path.join(S, "b3_17.parquet")); b3["date"] = pd.to_datetime(b3["date"]).dt.strftime("%Y-%m-%d")
for _, r in c.iterrows():
    f = ret[(ret.company_id == r.company_id) & (ret.formation_date == r.formation_date)].iloc[0]
    ok_pts = (str(f.entry)[:10] == r.entry) and (str(f.exit)[:10] == r.exit) and (f.provider_symbol == r.provider_symbol)
    sym = r.provider_symbol.replace(".SA", ".B3")
    s = b3[b3.provider_symbol == sym].set_index("date")
    e, x = s.loc[r.entry], s.loc[r.exit]
    win = s.loc[r.entry:r.exit]
    rb3 = x.adjusted_close / e.adjusted_close - 1
    line = f"{r.provider_symbol} {r.formation_date} {r.correction_type}: pontas={ok_pts} ret_formacao_yahoo={f.return_yahoo_adj:.6f}"
    if r.correction_type == "b3_series":
        d = dict(entry_adj=e.adjusted_close - r.entry_adjusted, exit_adj=x.adjusted_close - r.exit_adjusted,
                 ev=int(e.volume) - r.entry_volume, xv=int(x.volume) - r.exit_volume,
                 es=int(e.adjustment_segment) - r.entry_segment, xs=int(x.adjustment_segment) - r.exit_segment,
                 ret=rb3 - r["return"], ret_csv_adj=r.exit_adjusted / r.entry_adjusted - 1 - r["return"])
        bad = {k: v for k, v in d.items() if abs(v) > 1e-6}
        segs = win.adjustment_segment.unique().tolist(); brks = win[win.event_break.fillna(False).astype(bool)].index.tolist()
        line += f" | B3 {rb3:.6f} csv {r['return']:.6f} difs>{bad} segs={segs} quebras={brks} close {e.close}->{x.close} raw {e.close_raw}->{x.close_raw}"
    else:
        line += f" | doc csv {r['return']:.6f} (exit/entry-1={r.exit_adjusted/r.entry_adjusted-1:.6f}); B3 {rb3:.6f}; vol B3 {int(e.volume)}/{int(x.volume)} csv {r.entry_volume}/{r.exit_volume}"
    print(line)
