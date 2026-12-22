"""E5an (só leitura): eventos do razão (dados/eventos_composicao) com classe UNT, com ou sem par numa classe de PN (PN, PNA, PNB...) da mesma companhia
(razão igual a 1% e data ex a até 10 dias, para os dois lados). O eventos_especie do e02 trata UNT como PN: um evento só da unit multiplica a PN.
Para cada evento: as emitidas PN do documento anterior e do seguinte (acoes_docs_emitidas, sem descartados) e se a razão entre elas bate com a do evento.
Uso: e5an_unt.py <pacote> <saida>"""
import sys, math
import polars as pl
sys.stdout.reconfigure(encoding="utf-8"); pl.Config.set_tbl_rows(200); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(260); pl.Config.set_fmt_str_lengths(40); pl.Config.set_fmt_float("full")
c = pl.col
P, OUT = sys.argv[1:3]
comp = pl.read_parquet(P + "/dados/eventos_composicao.parquet")
print("eventos_composicao:", comp.shape, "| classes:", comp["classe"].value_counts().sort("classe").to_dicts())
unt = comp.filter(c("classe") == "UNT")
pn = comp.filter(c("classe").str.starts_with("PN")).select("company_id", c("classe").alias("classe_par"), c("data_ex").alias("data_ex_par"), c("razao_composta").alias("razao_par"), c("rotulos").alias("rotulos_par"))
par = unt.join(pn, on="company_id", how="left").filter(
    ((c("data_ex_par") - c("data_ex")).dt.total_days().abs() <= 10) & ((c("razao_composta") / c("razao_par") - 1).abs() <= 0.01))
par = par.group_by("company_id", "data_ex", "classe").agg(pl.concat_str(c("classe_par"), c("data_ex_par").cast(pl.Utf8), separator=" ").str.join("; ").alias("par"))
U = unt.join(par, on=["company_id", "data_ex", "classe"], how="left").with_columns(c("par").is_not_null().alias("tem_par"))
em = pl.read_parquet(P + "/dados/acoes_docs_emitidas.parquet", columns=["company_id", "especie", "tipo_doc", "doc_id", "data_ref", "emitidas", "descartado_por_inconsistencia"]).filter(
    (c("especie") == "PN") & ~c("descartado_por_inconsistencia").fill_null(False) & (c("emitidas") > 0)).sort("data_ref")
lin = []
for r in U.sort("company_id", "data_ex").iter_rows(named=True):
    e = em.filter(c("company_id") == r["company_id"])
    a = e.filter(c("data_ref") < r["data_ex"]).tail(1); b = e.filter(c("data_ref") >= r["data_ex"]).head(1)
    q0 = a["emitidas"][0] if a.height else None; q1 = b["emitidas"][0] if b.height else None
    obs = q1 / q0 if q0 and q1 else None
    rz = r["razao_composta"]
    def perto(x, y): return x is not None and y is not None and abs(math.log(x / y)) <= math.log(1.01)
    veredito = None if obs is None else ("muda pela razão" if perto(obs, rz) else "não muda" if perto(obs, 1.0) else
               "muda pela razão, com escala x1000" if perto(obs, rz * 1000) or perto(obs, rz / 1000) else "não muda, com escala x1000" if perto(obs, 1000) or perto(obs, 0.001) else "outra variação")
    lin.append({**{k: r[k] for k in ("company_id", "data_ex", "razao_composta", "rotulos", "fontes", "razoes", "n_eventos_distintos", "data_ex_estimada", "tem_par", "par")},
                "doc_antes": (a["tipo_doc"][0] + " " + a["doc_id"][0]) if a.height else None, "ref_antes": a["data_ref"][0] if a.height else None, "pn_antes": q0,
                "doc_depois": (b["tipo_doc"][0] + " " + b["doc_id"][0]) if b.height else None, "ref_depois": b["data_ref"][0] if b.height else None, "pn_depois": q1,
                "razao_observada": obs, "emitidas_pn_vizinhas": veredito})
R = pl.DataFrame(lin, infer_schema_length=None)
R.write_csv(OUT + "/e5an_eventos_unt.csv")
print("\neventos UNT:", R.height, "| com par:", R.filter(c("tem_par")).height, "| sem par:", R.filter(~c("tem_par")).height)
print("\n### sem par"); print(R.filter(~c("tem_par")).drop("tem_par", "par"))
print("\n### com par"); print(R.filter(c("tem_par")).select("company_id", "data_ex", "razao_composta", "rotulos", "fontes", "par", "emitidas_pn_vizinhas"))
print("\nveredito (sem par):", R.filter(~c("tem_par"))["emitidas_pn_vizinhas"].value_counts().to_dicts())
# detalhe: documentos vizinhos (PN e ON, 18 meses antes e depois) e eventos de outras classes a até 30 dias, para cada evento UNT
em2 = pl.read_parquet(P + "/dados/acoes_docs_emitidas.parquet", columns=["company_id", "especie", "tipo_doc", "doc_id", "data_ref", "data_pub", "emitidas", "descartado_por_inconsistencia"])
for r in U.sort("company_id", "data_ex").iter_rows(named=True):
    print(f"\n### {r['company_id']} {r['data_ex']} UNT {r['rotulos']} {r['razao_composta']} (par: {r['par']})")
    print(comp.filter((c("company_id") == r["company_id"]) & ((c("data_ex") - r["data_ex"]).dt.total_days().abs() <= 30)).select("classe", "data_ex", "razao_composta", "rotulos", "fontes"))
    print(em2.filter((c("company_id") == r["company_id"]) & ((c("data_ref") - r["data_ex"]).dt.total_days().abs() <= 550)).sort("especie", "data_ref"))
