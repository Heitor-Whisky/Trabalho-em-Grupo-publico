import pandas as pd, numpy as np, os, sys
S = r"C:\Users\hcarr\AppData\Local\Temp\claude\c--Users-hcarr-OneDrive-Documentos-Mestrado-CI-NCIAS-E-DADOS-APLICADA-Trabalho-em-Grupo\02401a8a-3ca3-496f-82f6-245f1b639bc8\scratchpad"
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 30); pd.set_option('display.max_colwidth', 60)
ret = pd.read_parquet(os.path.join(S, "ret17.parquet"))
b3 = pd.read_parquet(os.path.join(S, "b3_17.parquet")); b3["date"] = pd.to_datetime(b3["date"]).dt.strftime("%Y-%m-%d")
y = pd.read_parquet(os.path.join(S, "y_17.parquet")); y["date"] = pd.to_datetime(y["date"]).dt.strftime("%Y-%m-%d")
cot = pd.read_parquet(os.path.join(S, "cot_17.parquet")); cot["date"] = pd.to_datetime(cot["date"]).dt.strftime("%Y-%m-%d")
ev = pd.read_parquet(os.path.join(S, "ev_17.parquet"))
idx = [int(a) for a in sys.argv[1].split(",")]
pad = int(sys.argv[2]) if len(sys.argv) > 2 else 3
for i in idx:
    r = ret.iloc[i]; t = r.ticker; ent, ex = str(r.entry)[:10], str(r.exit)[:10]
    print("=" * 30, i + 1, t, r.formation_date, ent, ex, "yahoo", r.return_yahoo_adj)
    cs = cot[(cot.ticker == t)].sort_values("date")
    ys = y[y.provider_symbol == r.provider_symbol].sort_values("date").set_index("date")
    bs = b3[b3.provider_symbol == t + ".B3"].sort_values("date").set_index("date")
    cs = cs.set_index("date")
    j = cs[["bdi_code","close_raw","quantity","trades_count","quote_factor","dist_number","share_spec"]].join(ys[["close","adjusted_close","volume"]].rename(columns=lambda c: "y_" + c), how="outer").join(bs[["close","adjusted_close","cash_per_share","share_ratio","ex_marks","adjustment_segment","bar"]].rename(columns=lambda c: "b_" + c), how="outer")
    dates = j.index.tolist()
    for d in (ent, ex):
        k = dates.index(d)
        print(j.iloc[max(0, k - pad):k + pad + 1].to_string())
    w = j.loc[ent:ex]
    w2 = w[(w.b_cash_per_share.fillna(0) != 0) | (w.b_share_ratio.fillna(1) != 1) | w.b_ex_marks.notna() & (w.b_ex_marks.astype(str) != "") | (w.dist_number != w.dist_number.shift())]
    print("eventos/marcas na janela:\n", w2.iloc[1:].to_string() if len(w2) > 1 else "nenhum")
    e = ev[(ev.provider_symbol == t + ".B3")]
    e = e[(pd.to_datetime(e.date) > pd.Timestamp(ent) - pd.Timedelta(days=5)) & (pd.to_datetime(e.date) <= pd.Timestamp(ex) + pd.Timedelta(days=1))]
    print("ev vinculados:\n", e.drop(columns=["arquivo"]).to_string())
