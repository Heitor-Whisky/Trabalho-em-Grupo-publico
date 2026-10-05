import pandas as pd, numpy as np, os, sys
S = r"C:\Users\hcarr\AppData\Local\Temp\claude\c--Users-hcarr-OneDrive-Documentos-Mestrado-CI-NCIAS-E-DADOS-APLICADA-Trabalho-em-Grupo\02401a8a-3ca3-496f-82f6-245f1b639bc8\scratchpad"
pd.set_option('display.width', 250); pd.set_option('display.max_columns', 30); pd.set_option('display.max_rows', 500)
b3 = pd.read_parquet(os.path.join(S, "b3_17.parquet")); b3["date"] = pd.to_datetime(b3["date"]).dt.strftime("%Y-%m-%d")
y = pd.read_parquet(os.path.join(S, "y_17.parquet")); y["date"] = pd.to_datetime(y["date"]).dt.strftime("%Y-%m-%d")
cot = pd.read_parquet(os.path.join(S, "cot_17.parquet")); cot["date"] = pd.to_datetime(cot["date"]).dt.strftime("%Y-%m-%d")
t, a, b = sys.argv[1], sys.argv[2], sys.argv[3]
ysym = sys.argv[4] if len(sys.argv) > 4 else t + ".SA"
cs = cot[(cot.ticker == t)].set_index("date")
ys = y[y.provider_symbol == ysym].set_index("date")
bs = b3[b3.provider_symbol == t + ".B3"].set_index("date")
j = cs[["bdi_code","close_raw","quantity","dist_number"]].join(ys[["close","adjusted_close","volume"]].rename(columns=lambda c: "y_" + c), how="outer")
if len(bs): j = j.join(bs[["adjusted_close","cash_per_share","share_ratio","ex_marks","adjustment_segment"]].rename(columns=lambda c: "b_" + c), how="outer")
j = j.sort_index().loc[a:b]
j["k"] = j.close_raw / j.y_close
j["ky_adj"] = j.y_adjusted_close / j.y_close
print(j.to_string())
