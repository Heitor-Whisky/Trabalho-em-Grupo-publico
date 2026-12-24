"""Célula a célula, A contra cada estado: analytical_long (saída integrada), chave companhia, data e variável."""
from comum import *
import polars as pl
c=pl.col; K=["company_id","reference_date","variable"]
def cel(p):
    n=pl.scan_parquet(p,missing_columns="insert").select(*K,"value","status",c("reasons").list.sort().list.join(",").alias("reasons"),"knowledge_date","observation_document",c("calculation_json").hash(1).alias("h")).collect(); return n
def main(base=OUT, pares="BCDE", visoes=("pit","restated")):
    res={}
    for v in visoes:
        a=cel(Path(base)/f"A_{v}/reg/analytical_long.parquet")
        for e in pares:
            p=Path(base)/f"{e}_{v}/reg/analytical_long.parquet"
            if not p.exists(): continue
            b=cel(p); comp=b["company_id"].unique().to_list(); aa=a.filter(c("company_id").is_in(comp))
            j=aa.join(b,on=K,how="full",coalesce=True,suffix="_b",nulls_equal=True)
            ig=lambda x: c(x).eq_missing(c(x+"_b"))
            m=j.filter(~(ig("value")&ig("status")&ig("reasons")&ig("knowledge_date")&ig("observation_document")))
            m.drop("h","h_b").write_csv(OUT/f"celulas_{e}_{v}.csv")
            res[f"{e}_{v}"]=dict(companhias=len(comp),celulas=j.height,mudam=m.height,so_linhagem=j.filter(ig("value")&ig("status")&ig("reasons")&~ig("h")).height,
                companhias_que_mudam=m["company_id"].n_unique(),variaveis=dict(m.group_by("variable").len().sort("len",descending=True).iter_rows()))
            print(e,v,json.dumps(res[f"{e}_{v}"],ensure_ascii=False)[:3000])
    return res
if __name__=="__main__":
    r=main(*( [sys.argv[1],sys.argv[2],("pit",)] if len(sys.argv)>2 else [])); (OUT/"comparacao.json").write_text(json.dumps(r,ensure_ascii=False,indent=1))
