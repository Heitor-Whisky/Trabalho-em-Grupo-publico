"""Documents and base rows for deep cases: s10_docs_casos.py <scratch> ticker[,ticker] ."""
import sys, polars as pl
SP=sys.argv[1]; T=sys.argv[2].split(",")
CAP="data/research/ff3_capitalizacao_v15_3_20261027/capitalizacao_documental_contemporanea.parquet"
BASE="data/exports/mestrado_didatico_v16_2_20261030/base_principal.parquet"
c=pl.read_parquet(CAP).filter(pl.col("finalidade")=="mensal")
b=pl.read_parquet(BASE,columns=["company_id","ticker","cnpj_digits","cvm_code","formation_date","market_value","bm","complete_mercado"]).with_columns(pl.col("formation_date").cast(pl.Date).dt.strftime("%Y-%m").alias("ano_mes"))
comp=pl.read_parquet(SP+"/composicao.parquet").with_columns(pl.col("CNPJ_CIA").str.replace_all(r"\D","").alias("cn"))
def fmt(v):
    if v is None: return "-"
    if isinstance(v,float): return f"{v:.5g}" if abs(v)<1e4 else f"{v:.5e}"
    return str(v)
for t in T:
    r=b.filter(pl.col("ticker")==t)
    cid=r["company_id"][0]; print("#####",t,cid,str(r["cvm_code"][0]),r["cnpj_digits"][0],r.height)
    m=c.filter(pl.col("company_id")==cid).sort("ano_mes").join(b.filter(pl.col("company_id")==cid).select("ano_mes","ticker","market_value","bm","complete_mercado"),on="ano_mes",how="inner")
    cols=["ano_mes","ticker","q_ON","q_PN_total","p_ON","p_PN","preco_mais_liquida","me_documental","mktcap_serie_v2","bm","complete_mercado","doc_ON","tipo_doc_ON","ref_ON","pub_ON","emitidas_ON","tes_ON","emitidas_PN","tes_PN","escala_x1000_ON","n_eventos_ON","n_fluxos_ON"]
    print("\t".join(cols))
    for x in m.select(cols).iter_rows(): print("\t".join(fmt(v) for v in x))
    cn=str(r["cnpj_digits"][0]).zfill(14)
    print(comp.filter(pl.col("cn")==cn).sort("DT_REFER","VERSAO").select("DT_REFER","VERSAO","tipo","ID_DOC","DT_RECEB","QT_ACAO_ORDIN_CAP_INTEGR","QT_ACAO_PREF_CAP_INTEGR","QT_ACAO_ORDIN_TESOURO","QT_ACAO_PREF_TESOURO").write_csv(separator="\t"))
