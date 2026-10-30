"""Per ticker: months around the case, the quantity read by the FF3 and its document fields; composition rows from open data."""
import sys, polars as pl
SP=sys.argv[1]
CAP="data/research/ff3_capitalizacao_v15_3_20261027/capitalizacao_documental_contemporanea.parquet"
BASE="data/exports/mestrado_didatico_v16_2_20261030/base_principal.parquet"
c=pl.read_parquet(CAP).filter(pl.col("finalidade")=="mensal")
b=pl.read_parquet(BASE,columns=["company_id","ticker","name","cnpj_digits","cvm_code","formation_date","market_value","bm","equity_total","complete_mercado","complete_basico","complete_ampliado"])
comp=pl.read_parquet(SP+"/composicao.parquet").with_columns(pl.col("CNPJ_CIA").str.replace_all(r"\D","").alias("cn"))
CASES={"EALT4":("2018-10","2020-09"),"GMAT3":("2023-02","2024-04"),"PRIO3":("2022-09","2023-09"),"RDNI3":("2016-03","2017-08"),"DOTZ3":("2022-10","2023-09"),"JFEN3":("2017-10","2018-08"),"NEXP3":("2022-02","2022-11"),"MMXM3":("2012-04","2013-02"),"TCNO4":("2019-01","2019-11")}
def fmt(v):
    if v is None: return "-"
    if isinstance(v,float): return f"{v:.5g}" if abs(v)<1e4 else f"{v:.5e}"
    return str(v)
for t,(de,ate) in CASES.items():
    r=b.filter(pl.col("ticker")==t)
    if r.height==0:
        print("##",t,"fora da base (ticker)"); continue
    cid=r["company_id"][0]; print("#####",t,cid,r["name"][0],r["cnpj_digits"][0],r["cvm_code"][0],"linhas",r.height)
    bm=r.with_columns(pl.col("formation_date").cast(pl.Date).dt.strftime("%Y-%m").alias("ano_mes")).select("ano_mes","market_value","bm","complete_mercado")
    m=c.filter((pl.col("company_id")==cid)&(pl.col("ano_mes")>=de)&(pl.col("ano_mes")<=ate)).sort("ano_mes").join(bm,on="ano_mes",how="left")
    cols=["ano_mes","q_ON","q_PN_total","p_ON","preco_mais_liquida","me_documental","mktcap_serie_v2","market_value","bm","complete_mercado","doc_ON","tipo_doc_ON","versao_ON","ref_ON","pub_ON","emitidas_ON","tes_ON","circ_ON","escala_x1000_ON","escala_evidencia_ON","n_eventos_ON","n_fluxos_ON","estado_ON"]
    print("\t".join(cols))
    for x in m.select(cols).iter_rows(): print("\t".join(fmt(v) for v in x))
    cn=str(r["cnpj_digits"][0]).zfill(14)
    cc=comp.filter((pl.col("cn")==cn)).sort("DT_REFER","VERSAO")
    y0=de[:4]; y1=ate[:4]
    cc=cc.filter((pl.col("DT_REFER")>=f"{int(y0)-1}-01")&(pl.col("DT_REFER")<=f"{int(y1)+1}-12"))
    print(cc.select("DT_REFER","VERSAO","tipo","ID_DOC","DT_RECEB","QT_ACAO_ORDIN_CAP_INTEGR","QT_ACAO_PREF_CAP_INTEGR","QT_ACAO_ORDIN_TESOURO","QT_ACAO_PREF_TESOURO").write_csv(separator="\t"))
