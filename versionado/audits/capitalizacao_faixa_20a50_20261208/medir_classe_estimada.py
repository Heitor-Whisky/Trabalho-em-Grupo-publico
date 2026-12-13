"""Peso da classe sem negócio no mês no valor de mercado das formações da base v17 (triagem de 08/12/2026).

Executar da raiz: python data/audits/capitalizacao_faixa_20a50_20261208/medir_classe_estimada.py

Hoje, uma classe (ON, PN, PNA...) sem negócio no mês vale pelo preço da classe mais líquida da companhia (estimada_* na capitalização da v17).
Mede: quantas formações da base têm classe estimada, o peso dela no valor de mercado e quanto o valor mudaria se a classe valesse pelo
último preço próprio observado nos 12 meses anteriores (alternativa descartada: 570 das 736 formações não têm negócio da classe em 12 meses).
"""
import polars as pl
c=pl.col
cap=pl.read_parquet("data/research/ff3_capitalizacao_v17_20261030/capitalizacao_documental_contemporanea.parquet").filter(c("finalidade")=="mensal").sort("company_id","ano_mes")
b=pl.read_parquet("data/exports/mestrado_didatico_v17_20261030/base_principal.parquet").select("company_id",am=c("market_value_date").dt.strftime("%Y-%m"),mv=c("market_value"),cm=c("complete_mercado"),F=c("formation_date"))
CL=["ON","PN","PNA","PNB","PNC","PND"]
# last own observed price within 12 months
rows=[]
for (cid,),g in cap.group_by("company_id"):
    g=g.sort("ano_mes")
    last={}
    for r in g.iter_rows(named=True):
        y,m=map(int,r["ano_mes"].split("-")); idx=y*12+m
        alt=0; est_me=0; tot=r["me_documental"] or 0; nest=0; miss=0
        for k in CL:
            q=r.get("q_"+k); 
            if k=="PN" and any(r.get("q_"+x) for x in ["PNA","PNB","PNC","PND"]): continue
            if not q: continue
            me=r.get("me_"+k) or 0
            if r.get("estimada_"+k):
                nest+=1; est_me+=me
                lp=last.get(k)
                if lp and idx-lp[1]<=12: alt+=q*lp[0]
                else: alt+=me; miss+=1
            else:
                alt+=me
                if r.get("p_"+k): last[k]=(r["p_"+k],idx)
        rows.append((cid,r["ano_mes"],nest,est_me,tot,alt,miss))
e=pl.DataFrame(rows,schema=["company_id","am","n_est","me_est","me","me_alt","sem_ultimo"],orient="row")
j=b.join(e,on=["company_id","am"],how="left").filter(c("mv").is_not_null())
j=j.with_columns(peso=c("me_est")/c("me"),r=(c("me_alt")/c("me")))

print("formações com VM:",j.height,"com classe estimada:",j.filter(c("n_est")>0).height, "cias:", j.filter(c("n_est")>0)["company_id"].n_unique())
print("peso da classe estimada no VM (quantis):", j.filter(c("n_est")>0)["peso"].quantile(0.5), j.filter(c("n_est")>0)["peso"].quantile(0.9))
for t in [1.05,1.1,1.2,1.5]:
    print(f"VM muda > {t}: ", j.filter((c("r")>t)|(c("r")<1/t)).height)
print("sem negócio da classe nos 12 meses anteriores:", j.filter(c("sem_ultimo")>0).height)
print("complete_mercado com classe estimada:", j.filter(c("n_est")>0, c("cm")).height)
print("meses mensais com estimada:", e.filter(c("n_est")>0).height, "de", e.height)
