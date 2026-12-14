"""E9m, passo 2: para cada documento que ficou no lugar de um zero comparativo (outros_documentos_D.csv da E9l), compara, conta a conta,
o comparativo consolidado (fim do ano anterior) com o saldo consolidado do próprio período de cada trimestre seguinte (até um ano depois),
lido de qualquer documento em que a data de referência é o fim da janela. Comparativo idêntico, em todas as contas não zero, ao saldo de um
trimestre posterior sugere cópia daquele trimestre, e não um saldo do ano anterior. Uso: python e9m_2_copia.py <outros_documentos_D.csv> <saida.csv>"""
import datetime as dt, sys
import polars as pl
c = pl.col
V = "C:/motor_execucoes/vivo_rodada5/insumos"
o = pl.read_csv(sys.argv[1], infer_schema_length=0).select("company_id", "doc_ganhou", "janela").unique()
linhas = []
for co, doc, jan in o.iter_rows():
    fim = jan.split("..")[1]; f = dt.date.fromisoformat(fim)
    a = pl.concat([pl.scan_parquet(f"{V}/{s}_candidate_accounts_v17_reapresentado.parquet").filter((c("company_id") == co) & c("consolidated") & c("statement_type").is_in(["BPA", "BPP"]))
                   .select("document_key", "statement_type", "account_code", "end_date", "reference_date", "analytic_value").collect() for s in ("basic", "legacy", "current")]).unique().with_columns(c("end_date").cast(pl.String), c("reference_date").cast(pl.String))
    comp = a.filter((c("document_key") == doc) & (c("end_date") == fim)).select("statement_type", "account_code", c("analytic_value").alias("comparativo"))
    prop = a.filter((c("end_date") == c("reference_date")) & (c("end_date") > fim) & (c("end_date") <= f.replace(year=f.year + 1).isoformat()))
    for (data, dk), g in prop.group_by("end_date", "document_key"):
        j = comp.join(g.select("statement_type", "account_code", c("analytic_value").alias("proprio")), on=["statement_type", "account_code"])
        nz = j.filter(c("comparativo") != 0)
        linhas.append({"company_id": co, "documento_que_ficou": doc, "data_comparativo": fim, "trimestre_posterior": str(data), "documento_do_trimestre": dk,
                       "contas_comuns": j.height, "nao_zero": nz.height, "iguais_nao_zero": nz.filter(c("comparativo") == c("proprio")).height})
t = pl.DataFrame(linhas).sort("company_id", "trimestre_posterior")
t.write_csv(sys.argv[2])
pl.Config.set_tbl_rows(60); pl.Config.set_tbl_width_chars(250); pl.Config.set_fmt_str_lengths(45)
print(t)
