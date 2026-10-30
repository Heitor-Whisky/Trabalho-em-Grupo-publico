"""Compact, plain-text view of monthly capitalization rows: python s03_compacto.py <company_id> [mes_de] [mes_ate] [cols extras]."""
import sys, polars as pl
CAP="data/research/ff3_capitalizacao_v15_3_20261027/capitalizacao_documental_contemporanea.parquet"
cid=sys.argv[1]; de=sys.argv[2] if len(sys.argv)>2 else "0000"; ate=sys.argv[3] if len(sys.argv)>3 else "9999"
extra=sys.argv[4].split(",") if len(sys.argv)>4 else []
c=pl.read_parquet(CAP).filter((pl.col("company_id")==cid)&(pl.col("ano_mes")>=de)&(pl.col("ano_mes")<=ate)&(pl.col("finalidade")=="mensal")).sort("ano_mes")
cols=["ano_mes","q_ON","q_PN","q_PNA","q_PNB","q_PNC","q_PN_total","classe_pn_fora_do_conjunto","p_ON","p_PN","p_PNA","p_PNB","preco_mais_liquida","me_ON","me_PN","me_PNA","me_PNB","me_PNC","me_documental","mktcap_serie_v2","doc_ON","tipo_doc_ON","doc_PN","tipo_doc_PN"]+extra
def f(v):
    if v is None: return "-"
    if isinstance(v,float):
        return f"{v:.5g}" if abs(v)<1e4 else f"{v:.6e}"
    return str(v)
print("\t".join(cols))
for r in c.select(cols).iter_rows():
    print("\t".join(f(v) for v in r))
