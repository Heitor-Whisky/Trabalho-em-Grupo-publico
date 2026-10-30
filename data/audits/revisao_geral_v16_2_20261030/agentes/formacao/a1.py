import polars as pl, json, sys
pl.Config.set_tbl_rows(40); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(220); pl.Config.set_fmt_str_lengths(40)
R=r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo\data"
F=R+r"\audits\formacao_v16_2_20261030\resultado\painel_formacao.parquet"
m=json.load(open(R+r"\audits\formacao_v16_2_20261030\resultado\manifest.json",encoding="utf8"))
for k in m:
    if k not in("config","inputs","liquidity_successions"): print(k,m[k])
s=pl.scan_parquet(F).collect_schema()
print(len(s)); 
print([c for c in s.names() if c.endswith("_3m") or c.startswith(("alt_","mom","beta","market_v","selection","entry","exit"))])
cap=pl.scan_parquet(R+r"\research\ff3_capitalizacao_v15_3_20261027\capitalizacao_documental_contemporanea.parquet")
print(cap.collect_schema())
print(cap.head(5).collect())
