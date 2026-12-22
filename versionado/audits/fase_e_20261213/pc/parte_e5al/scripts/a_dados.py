"""E5al: séries de 020362, 024848 (A), 016101 (B) e 012653 (C) em capitalizacao_documental da _e5ak, e os últimos fluxos do FRE da 016101. Uso: a_dados.py <pacote>"""
import sys, polars as pl
sys.stdout.reconfigure(encoding="utf-8"); pl.Config.set_tbl_rows(40); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(260); pl.Config.set_fmt_float("full"); pl.Config.set_fmt_str_lengths(40)
c = pl.col
d = pl.read_parquet(sys.argv[1] + "/dados/capitalizacao_documental.parquet")
canc = [x for x in d.columns if "cancel" in x.lower()]
print("colunas com cancel:", canc)
cols = ["company_id", "ano_mes", "finalidade", "doc_ON", "emitidas_ON", "tes_ON", "circ_ON"] + [x for x in d.columns if x.endswith("_ON") and ("ref" in x or "marca" in x or "causa" in x or "evento" in x)][:10] + canc
print(d.filter(c("company_id").is_in(["BR_CVM_020362", "BR_CVM_024848"]) & (c("ano_mes") >= "2026-06")).select([x for x in dict.fromkeys(cols) if x in d.columns]).sort("company_id", "ano_mes", "finalidade"))
print(d.filter((c("company_id") == "BR_CVM_016101") & c("ano_mes").is_between(pl.lit("2024-12"), pl.lit("2025-06")) & (c("finalidade") == "mensal")).select("ano_mes", "doc_ON", "tipo_doc_ON", "ref_ON", "emitidas_ON", "tes_ON", "circ_ON"))
print(d.filter((c("company_id") == "BR_CVM_012653") & c("ano_mes").is_between(pl.lit("2024-03"), pl.lit("2024-08")) & (c("finalidade") == "mensal")).select("ano_mes", "doc_PN", "emitidas_PN", "tes_PN", "tes_ref_PN", "emitidas_ON", "tes_ON", "n_eventos_repetidos_tes_PN"))
f = pl.read_parquet(sys.argv[1] + "/dados/acoes_docs_fluxos.parquet").filter(c("company_id") == "BR_CVM_016101").sort("data")
print("016101, últimos fluxos do FRE:"); print(f.select("especie", "data", "delta", "emitidas", "tipo_fluxo", "doc_id").tail(3))
# B: data do grupamento 20:1 da 016101 (camada) e emitidas por fim de mês, 03 a 06/2025
b = pl.read_parquet(sys.argv[1] + "/camada_dados/dados/base_diaria.parquet", columns=["data", "company_id", "ticker", "evento_dia", "razao_evento_dia", "emitidas", "fechamento"]).filter((c("company_id") == "BR_CVM_016101") & c("data").is_between(pl.date(2025, 3, 1), pl.date(2025, 6, 30)))
print("016101, eventos do dia na camada:"); print(b.filter(c("evento_dia").is_not_null()))
print("016101, último pregão de cada mês:"); print(b.sort("data").group_by(c("data").dt.strftime("%Y-%m").alias("mes")).agg(pl.all().last()).sort("mes"))
e = pl.read_parquet(sys.argv[1] + "/camada_dados/dados/eventos.parquet").filter((c("company_id") == "BR_CVM_016101") & (c("data_ex") >= pl.date(2025, 1, 1)))
print(e.select("label", "razao", "data_aprovacao", "data_com", "data_ex", "fonte", "status"))
# C: conta da bonificação na tesouraria da Klabin (formulário do art. 11 de 05/2024, 1290633)
ini, bon_u, bon_pn, fim = 20688273, 2065804, 9593, 22754077
print(f"Klabin: 10% do saldo inicial = {ini/10} Units -> ON {ini//10}, PN {4*ini//10}; creditado ON {bon_u}, PN {4*bon_u+bon_pn}; diferença ON {ini//10-bon_u}, PN {4*ini//10-(4*bon_u+bon_pn)}")
print(f"Klabin fim de 05/2024: ON {fim}, PN {4*fim+bon_pn}; saldo inicial confere: {ini+bon_u==fim}")
