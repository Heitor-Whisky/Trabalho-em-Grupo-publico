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
