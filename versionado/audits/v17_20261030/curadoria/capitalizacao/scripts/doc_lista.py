"""Distinct documents the FF3 used for a company, with first/last month and quantities: doc_lista.py company_id [de] [ate]."""
import sys, polars as pl
CAP="data/research/ff3_capitalizacao_v15_3_20261027/capitalizacao_documental_contemporanea.parquet"
cid=sys.argv[1]; de=sys.argv[2] if len(sys.argv)>2 else "0"; ate=sys.argv[3] if len(sys.argv)>3 else "9"
c=pl.read_parquet(CAP).filter((pl.col("company_id")==cid)&(pl.col("finalidade")=="mensal")&(pl.col("ano_mes")>=de)&(pl.col("ano_mes")<=ate)).sort("ano_mes")
g=c.group_by("doc_ON","tipo_doc_ON","versao_ON","ref_ON","pub_ON",maintain_order=True).agg(pl.col("ano_mes").min().alias("de"),pl.col("ano_mes").max().alias("ate"),pl.col("emitidas_ON").last(),pl.col("tes_ON").last(),pl.col("q_ON").last(),pl.col("emitidas_PN").last(),pl.col("tes_PN").last(),pl.col("q_PN_total").last(),pl.col("n_eventos_ON").max(),pl.col("n_fluxos_ON").max(),pl.col("escala_x1000_ON").last(),pl.col("escala_evidencia_ON").last(),pl.col("corroboracao_doc_ON").last(),pl.col("sucessao_docs_ON").last())
print(g.write_csv(separator="\t"))
