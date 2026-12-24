"""Prova de que cortar as linhas aos documentos ao alcance não muda nada: o cache E com as seções 2.01 e 2.02 inteiras (estado F), em 12 companhias."""
from comum import *
import polars as pl
from marketdata.live import ingest, update
al=json.loads((OUT.parent / "companhias.json").read_text())
cs=sorted(set(al["B"])|set(al["D"][:3])|set(al["C"][1:3])|set(al["controle"][:3])); al["F"]=cs; (OUT.parent / "companhias.json").write_text(json.dumps(al))
t=OUT/"liberadas_F.parquet"
pl.concat([pl.scan_parquet(p).filter(pl.col("company_id").is_in(cs)).collect() for p in liberadas()],how="diagonal_relaxed").write_parquet(t)
old=json.loads(localizar(WT/update.CURRENT_DICTIONARY,WT).read_text("utf8")); new=dicionario("E"); (OUT/"dic_F.json").write_text(json.dumps(new,ensure_ascii=False,indent=1),"utf8")
rows=ingest.component_rows([t],ingest.changed_components(old,new),ingest.changed_projection(old,new))
for s in SUF.values():
    src=localizar(f"data/audits/v17_20261030/current_candidate_accounts_v17{s}.parquet",WT); a=pl.read_parquet(src); a=a.filter(pl.col("company_id").is_in(cs)); a.write_parquet(OUT/"x.parquet")
    f=ingest.append(OUT/"x.parquet",ingest.rows_for(a,rows),"F"); f.write_parquet(OUT/f"current_F{s}.parquet"); e=pl.scan_parquet(OUT/f"current_E{s}.parquet").filter(pl.col("company_id").is_in(cs)).select(pl.len()).collect().item(); print(len(cs),"sem corte",f.height,"com corte",e,"v17",a.height)
