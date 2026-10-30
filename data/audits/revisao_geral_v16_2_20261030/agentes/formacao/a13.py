import polars as pl, zipfile, glob, io, os, sys
pl.Config.set_tbl_rows(30); pl.Config.set_tbl_width_chars(200); pl.Config.set_fmt_str_lengths(30)
R=r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo\data"
ps=sorted(glob.glob(R+r"\raw\cvm\**\dfp_cia_aberta_20*.zip",recursive=True))
print(len(ps),[os.path.basename(p) for p in ps][-4:])
T=r"C:\Users\hcarr\AppData\Local\Temp\claude\revisao_formacao"
f=pl.read_parquet(T+r"\f.parquet").filter(pl.col("provider_symbol").is_not_null())
res=[]
for y in (2020,2023):
    p=[x for x in ps if x.endswith(f"dfp_cia_aberta_{y}.zip")]
    if not p: continue
    with zipfile.ZipFile(p[-1]) as z:
        n=[x for x in z.namelist() if "BPP_con" in x][0]
        d=pl.read_csv(io.BytesIO(z.read(n)),separator=";",encoding="latin1",infer_schema_length=0,quote_char=None)
    d=d.filter((pl.col("ORDEM_EXERC")=="ÚLTIMO")&pl.col("CD_CONTA").is_in(["2.03","2.03.09"])).with_columns(pl.col("VL_CONTA").cast(pl.Float64),("BR_CVM_"+pl.col("CD_CVM").str.zfill(6)).alias("company_id"))
    w=d.group_by("company_id","CD_CONTA").agg(pl.col("VL_CONTA").last(),pl.col("DENOM_CIA").last()).pivot(on="CD_CONTA",index=["company_id","DENOM_CIA"],values="VL_CONTA")
    w=w.with_columns((pl.col("2.03.09")/pl.col("2.03")).alias("s"))
    sel=f.filter(pl.col("formation_date")==pl.date(y+1,3,31) if False else pl.col("formation_date")==pl.date(y+1,6,30)).select("company_id","ticker","market_value")
    j=sel.join(w,on="company_id").filter(pl.col("2.03")>0)
    print(y,j.height,j.select((pl.col("s").abs()>0.05).sum().alias("gt5"),(pl.col("s").abs()>0.10).sum().alias("gt10"),(pl.col("s").abs()>0.25).sum().alias("gt25"),pl.col("s").median().alias("med")))
    print(j.sort("s",descending=True).select("ticker","DENOM_CIA","2.03","2.03.09","s").head(12))
