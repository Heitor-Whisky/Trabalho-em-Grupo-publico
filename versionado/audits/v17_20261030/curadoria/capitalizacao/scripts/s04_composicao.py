"""Capital composition of every ITR/DFP in the local CVM open-data zips, with delivery date: one parquet in the scratchpad (argv[1])."""
import sys, io, glob, zipfile, hashlib
from pathlib import Path
import polars as pl
out=sys.argv[1]
zips=sorted(glob.glob("data/research/round3/raw/*cia_aberta_20*.zip"))+sorted(glob.glob("data/raw/cvm/dfp/*.zip"))+sorted(glob.glob("data/raw/cvm/itr/*.zip"))
frames=[]; seen=set()
for z in zips:
    n=Path(z).name
    if n in seen: continue
    seen.add(n)
    tipo="DFP" if n.startswith("dfp") else "ITR"
    with zipfile.ZipFile(z) as a:
        names=a.namelist()
        t=[x for x in names if "composicao_capital" in x.lower()]
        if not t:
            print("sem composicao",n); continue
        comp=pl.read_csv(io.BytesIO(a.read(t[0])),separator=";",encoding="latin1",infer_schema=False)
        meta_name=n.replace(".zip",".csv")
        meta=pl.read_csv(io.BytesIO(a.read(meta_name)),separator=";",encoding="latin1",infer_schema=False) if meta_name in names else None
    if meta is not None:
        keep=[c for c in ["CNPJ_CIA","DT_REFER","VERSAO","CD_CVM","ID_DOC","DT_RECEB","CATEG_DOC"] if c in meta.columns]
        comp=comp.join(meta.select(keep).unique(["CNPJ_CIA","DT_REFER","VERSAO"]),on=["CNPJ_CIA","DT_REFER","VERSAO"],how="left",suffix="_m")
    frames.append(comp.with_columns(pl.lit(tipo).alias("tipo"),pl.lit(n).alias("zip")))
    print(n,comp.height)
df=pl.concat(frames,how="diagonal")
print(df.columns,df.height)
df.write_parquet(out)
