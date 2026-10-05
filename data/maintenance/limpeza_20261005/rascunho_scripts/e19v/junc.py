import polars as pl, math
S = r"C:/Users/hcarr/AppData/Local/Temp/claude/c--Users-hcarr-OneDrive-Documentos-Mestrado-CI-NCIAS-E-DADOS-APLICADA-Trabalho-em-Grupo/02401a8a-3ca3-496f-82f6-245f1b639bc8/scratchpad/e19v/"
df = pl.read_parquet(S+"cot_sub.parquet")
cal = pl.read_parquet(S+"cal.parquet")["date"].to_list()
pairs = [("CLSC6","CLSC4",1,"2012-01-20"),("SUZB5","SUZB3",1,"2017-11-10"),("STBP11","STBP3",5,"2016-08-22"),
         ("CAMB4","CAMB3",1,"2019-12-23"),("LEVE4","LEVE3",1,"2011-01-12"),("PCAR5","PCAR4",1,"2011-04-01"),
         ("GETI3","TIET11",1,"2016-01-04"),("GETI4","TIET11",1,"2016-01-04"),("GETI4","TIET4",1,"2016-01-04")]
for o,n,r,ds in pairs:
    a = df.filter(pl.col("ticker")==o).sort("date"); b = df.filter(pl.col("ticker")==n).sort("date")
    # rows per date
    dupa = a.group_by("date").len().filter(pl.col("len")>1).height; dupb = b.group_by("date").len().filter(pl.col("len")>1).height
    la = a.row(-1, named=True); fb = b.row(0, named=True)
    between = [d for d in cal if la["date"] < d < fb["date"]]
    new_before = b.filter(pl.col("date") < ds).height
    old_after = a.filter(pl.col("date") >= ds).height
    ln_c = math.log(fb["close_raw"]*r/la["close_raw"]); ln_o = math.log(fb["open"]*r/la["close_raw"])
    print(f"{o}->{n} r={r}: ultimo_antigo {la['date']} close {la['close_raw']} vol {la['volume']} qty {la['quantity']} linha {la['source_line']} {la['source_file']} | primeiro_novo {fb['date']} open {fb['open']} close {fb['close_raw']} vol {fb['volume']} linha {fb['source_line']} {fb['source_file']} | entre {len(between)} {between} | novo_antes {new_before} antigo_depois {old_after} | ln_close {ln_c:.4f} ln_open {ln_o:.4f} | dup {dupa},{dupb} | quote_factor {la['quote_factor']},{fb['quote_factor']} dist {la['dist_number']},{fb['dist_number']} spec '{la['share_spec']}'->'{fb['share_spec']}'")
