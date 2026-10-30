import polars as pl, json, sys
pl.Config.set_tbl_rows(40); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(220); pl.Config.set_fmt_str_lengths(40)
R=r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo\data"
F=R+r"\audits\formacao_v16_2_20261030\resultado\painel_formacao.parquet"
s=pl.scan_parquet(F).collect_schema()
print(len(s)); 
print([c for c in s.names() if c.endswith("_3m") or c.startswith(("alt_","mom","beta","market_v","selection","entry","exit","knowledge","filing","observation_doc"))])
C=R+r"\research\ff3_capitalizacao_v15_3_20261027\capitalizacao_documental_contemporanea.parquet"
cap=pl.scan_parquet(C)
n=cap.collect_schema().names()
print(n[:12])
c=cap.select("company_id","ano_mes","d","a","finalidade","me_documental","pub_ON","utilizavel_desde_ON","uso_de_versao_posterior_ON","tes_uso_de_versao_posterior_ON","tes_pub_ON","pub_PN","utilizavel_desde_PN","uso_de_versao_posterior_PN","n_eventos_ON","n_fluxos_ON","ref_ON","tipo_doc_ON","sucessao_pub_docs_ON","fluxo_incorporacao_pela_vigencia").collect()
print(c.group_by("finalidade").len())
print(c.filter(pl.col("finalidade")=="mensal").sort("company_id","ano_mes").tail(5))
m=c.filter(pl.col("finalidade")=="mensal")
print("d vs a", m.select((pl.col("d")==pl.col("a")).mean()))
for x,dd in [("pub_ON","d"),("utilizavel_desde_ON","d"),("tes_pub_ON","d"),("pub_PN","d"),("utilizavel_desde_PN","d"),("sucessao_pub_docs_ON","d")]:
    print(x, m.select((pl.col(x)>pl.col(dd)).sum().alias("gt"), pl.col(x).is_not_null().sum().alias("nn")).to_dicts())
print(m.select(pl.col("uso_de_versao_posterior_ON").sum(),pl.col("uso_de_versao_posterior_PN").sum(),pl.col("tes_uso_de_versao_posterior_ON").sum(),pl.col("fluxo_incorporacao_pela_vigencia").sum(), pl.col("n_fluxos_ON").gt(0).sum(), pl.col("n_eventos_ON").gt(0).sum()))
