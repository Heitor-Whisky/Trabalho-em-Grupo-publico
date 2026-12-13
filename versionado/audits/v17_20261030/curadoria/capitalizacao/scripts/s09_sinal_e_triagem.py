"""(a) Same signal as GMAT3/PRIO3 over all monthly rows: total quantity leaves its level by more than 1.25x and returns within 5% in up to 12 months.
(b) Triage by company: at the start of each monthly span with |ln(me/mktcap)|>ln2, which side jumped, the document quantity or the one implied by the series.
Writes sinal_excursao_documento.csv and triagem_por_companhia.csv."""
import math, polars as pl
pl.Config.set_tbl_cols(30); pl.Config.set_tbl_rows(120); pl.Config.set_fmt_str_lengths(26); pl.Config.set_tbl_width_chars(230)
D="data/audits/v17_20261030/curadoria/capitalizacao/"
CAP="data/research/ff3_capitalizacao_v15_3_20261027/capitalizacao_documental_contemporanea.parquet"
BASE="data/exports/mestrado_didatico_v16_2_20261030/base_principal.parquet"
c=pl.read_parquet(CAP).filter(pl.col("finalidade")=="mensal").sort("company_id","ano_mes")
evc=[x for x in c.columns if x.startswith(("n_eventos_","n_fluxos_","n_conversoes_"))]
c=c.with_columns((pl.col("q_ON").fill_null(0)+pl.col("q_PN_total").fill_null(0)).alias("Q"),pl.sum_horizontal([pl.col(x).fill_null(0) for x in evc]).alias("ev"))
b=pl.read_parquet(BASE,columns=["company_id","ticker","formation_date","market_value","complete_mercado"]).with_columns(pl.col("formation_date").cast(pl.Date).dt.strftime("%Y-%m").alias("ano_mes"))
tk=b.group_by("company_id").agg(pl.col("ticker").last())
rows=[]
for (cid,),g in c.partition_by("company_id",as_dict=True).items():
    R=g.select("ano_mes","Q","doc_ON","tipo_doc_ON","tes_ON","emitidas_ON","ev").to_dicts()
    i=1
    while i<len(R):
        a,bq=R[i-1]["Q"],R[i]["Q"]
        if a>0 and bq>0 and abs(math.log(bq/a))>math.log(1.25):
            back=None
            for j in range(i+1,min(i+13,len(R))):
                if R[j]["Q"]>0 and abs(math.log(R[j]["Q"]/a))<math.log(1.05):
                    back=j;break
            if back:
                span=[x["ano_mes"] for x in R[i:back]]
                rows.append(dict(company_id=cid,de=span[0],ate=span[-1],meses=len(span),fator=bq/a,Q_antes=a,Q_durante=bq,Q_volta=R[back]["Q"],doc=R[i]["doc_ON"],tipo=R[i]["tipo_doc_ON"],tes=R[i]["tes_ON"],emit=R[i]["emitidas_ON"],tem_evento=any(x["ev"]>0 for x in R[i-1:back+1]),
                    span=";".join(span)))
                i=back
        i+=1
s=pl.DataFrame(rows).join(tk,on="company_id",how="left")
sp=s.with_columns(pl.col("span").str.split(";")).explode("span").rename({"span":"ano_mes"}).join(b.select("company_id","ano_mes","complete_mercado"),on=["company_id","ano_mes"],how="inner")
n=sp.group_by("company_id","de").agg(pl.len().alias("linhas_base"),pl.col("complete_mercado").sum().alias("mercado"),pl.col("ano_mes").str.join(";").alias("formacoes"))
s=s.drop("span").join(n,on=["company_id","de"],how="left").with_columns(pl.col("linhas_base").fill_null(0),pl.col("mercado").fill_null(0))
print("excursoes",s.height,"com linha na base",s.filter(pl.col("linhas_base")>0).height,"linhas",s["linhas_base"].sum(),"mercado",s["mercado"].sum())
print(s.filter(pl.col("linhas_base")>0).sort("ticker","de").select("company_id","ticker","de","ate","meses","fator","doc","tipo","tes","emit","tem_evento","linhas_base","mercado"))
s.sort("company_id","de").write_csv(D+"sinal_excursao_documento.csv")
# (b)
m=c.with_columns((pl.col("mktcap_serie_v2")/pl.col("preco_mais_liquida")).alias("Qs"),(pl.col("me_documental")/pl.col("mktcap_serie_v2")).alias("r"))
t=pl.read_csv(D+"triagem_linhas.csv",schema_overrides={"doc_ON":pl.String})
out=[]
for (cid,),g in t.partition_by("company_id",as_dict=True).items():
    mm=m.filter(pl.col("company_id")==cid).select("ano_mes","Q","Qs","r","doc_ON","tipo_doc_ON").to_dicts()
    idx={x["ano_mes"]:i for i,x in enumerate(mm)}
    inic=0;jd=0;js=0;amb=0;nn=0
    for am in sorted(g["ano_mes"].to_list()):
        i=idx[am]; k=i
        while k>0 and mm[k-1]["r"] is not None and abs(math.log(mm[k-1]["r"]))>math.log(2): k-=1
        if k==0 or mm[k-1]["r"] is None or not mm[k-1]["Q"] or not mm[k-1]["Qs"]:
            inic+=1;continue
        a,bq=mm[k-1],mm[k]
        dq=abs(math.log(bq["Q"]/a["Q"])) if a["Q"]>0 and bq["Q"]>0 else 0
        ds=abs(math.log(bq["Qs"]/a["Qs"])) if a["Qs"]>0 and bq["Qs"]>0 else 0
        if dq>math.log(1.3) and ds<=math.log(1.3): jd+=1
        elif ds>math.log(1.3) and dq<=math.log(1.3): js+=1
        elif dq>math.log(1.3) and ds>math.log(1.3): amb+=1
        else: nn+=1
    r=g["razao"]
    out.append(dict(company_id=cid,tickers=";".join(sorted(set(g["ticker"].to_list()))),linhas=g.height,mercado=int(g["complete_mercado"].sum()),de=min(g["ano_mes"]),ate=max(g["ano_mes"]),razao_mediana=r.median(),q_doc_saltou=jd,serie_saltou=js,ambos=amb,gradual_ou_preco=nn,sem_mes_anterior=inic))
tr=pl.DataFrame(out).sort("linhas",descending=True)
print(tr)
tr.write_csv(D+"triagem_por_companhia.csv")
print(tr.select(pl.col("linhas","mercado","q_doc_saltou","serie_saltou","ambos","gradual_ou_preco","sem_mes_anterior").sum()))
