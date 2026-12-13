"""Schulz (and 004863, 015458): quantity, treasury and document per month against open-data composition; prices of both classes."""
import sys, polars as pl
SP=sys.argv[1]
CAP="data/research/ff3_capitalizacao_v15_3_20261027/capitalizacao_documental_contemporanea.parquet"
BASE="data/exports/mestrado_didatico_v16_2_20261030/base_principal.parquet"
c=pl.read_parquet(CAP).filter(pl.col("finalidade")=="mensal")
b=pl.read_parquet(BASE,columns=["company_id","ticker","name","cnpj_digits","formation_date","market_value","bm","complete_mercado","complete_basico","complete_ampliado"]).with_columns(pl.col("formation_date").cast(pl.Date).dt.strftime("%Y-%m").alias("ano_mes"))
comp=pl.read_parquet(SP+"/composicao.parquet").with_columns(pl.col("CNPJ_CIA").str.replace_all(r"\D","").alias("cn"))
def fmt(v):
    if v is None: return "-"
    if isinstance(v,float): return f"{v:.6g}" if abs(v)<1e4 else f"{v:.7e}"
    return str(v)
cid="BR_CVM_014664"
r=b.filter(pl.col("company_id")==cid); cn=str(r["cnpj_digits"][0]).zfill(14)
print(r.group_by("ticker").agg(pl.len(),pl.col("complete_mercado").sum(),pl.col("ano_mes").min().alias("de"),pl.col("ano_mes").max().alias("ate")))
m=c.filter(pl.col("company_id")==cid).sort("ano_mes").join(r.select("ano_mes","market_value","bm","complete_mercado"),on="ano_mes",how="inner")
cols=["ano_mes","d","q_ON","circ_PN","emitidas_ON","tes_ON","emitidas_PN","tes_PN","q_PN_total","classe_pn_fora_do_conjunto","p_ON","p_PN","preco_mais_liquida","me_documental","mktcap_serie_v2","market_value","bm","complete_mercado","doc_ON","tipo_doc_ON","versao_ON","ref_ON","pub_ON","doc_PN","estado_PN","sem_tes_PN","escala_x1000_ON"]
print("\t".join(cols))
for x in m.select(cols).iter_rows(): print("\t".join(fmt(v) for v in x))
print(comp.filter(pl.col("cn")==cn).sort("DT_REFER","VERSAO").select("DT_REFER","VERSAO","tipo","ID_DOC","DT_RECEB","QT_ACAO_ORDIN_CAP_INTEGR","QT_ACAO_PREF_CAP_INTEGR","QT_ACAO_ORDIN_TESOURO","QT_ACAO_PREF_TESOURO").write_csv(separator="\t"))
