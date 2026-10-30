import polars as pl
pl.Config.set_tbl_rows(30); pl.Config.set_tbl_cols(14); pl.Config.set_tbl_width_chars(200); pl.Config.set_fmt_str_lengths(16)
T=r"C:\Users\hcarr\AppData\Local\Temp\claude\revisao_formacao"
R=r"C:\Users\hcarr\OneDrive\Documentos\Mestrado\CIÊNCIAS E DADOS APLICADA\Trabalho em Grupo\data"
C=R+r"\research\ff3_capitalizacao_v15_3_20261027\capitalizacao_documental_contemporanea.parquet"
f=pl.read_parquet(T+r"\f.parquet")
cap=pl.scan_parquet(C).filter(pl.col("finalidade")=="mensal").select("company_id","ano_mes","me_documental","mktcap_serie_v2","q_ON","q_PN","p_ON","p_PN","tipo_doc_ON").collect()
for t,ms in [("MEAL3",["2016-12","2019-12","2023-12"]),("SHUL4",["2015-12","2021-12"]),("EALT4",["2018-09","2020-03","2020-04","2020-06"])]:
    c=f.filter(pl.col("ticker")==t)["company_id"].unique().to_list()
    print(t); print(cap.filter(pl.col("company_id").is_in(c)&pl.col("ano_mes").is_in(ms)).sort("ano_mes").drop("company_id"))
