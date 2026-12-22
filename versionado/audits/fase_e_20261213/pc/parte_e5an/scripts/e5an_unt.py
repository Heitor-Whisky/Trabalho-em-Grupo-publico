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
# revisão: (1) dias com sinal entre o UNT e o par, e o registro que fica pela regra de atos_da_especie do e02 (motor_quantidades.py, 0 < dias <= 10, razão a 1%; no mesmo dia, a média);
# (2) contas citadas no LEIA_ME; (3) 080152 nos fluxos e nas divulgações de capital do IPE entre 12/2019 e 06/2020; (4) 021490 PN na reconciliação de 2015 a 2017
print("\n### revisão 1: dias com sinal (data ex do par menos a do UNT) e o que fica no acumulado da espécie (regra do e02)")
pr = unt.join(pn, on="company_id").filter(((c("data_ex_par") - c("data_ex")).dt.total_days().abs() <= 10) & ((c("razao_composta") / c("razao_par") - 1).abs() <= 0.01)).with_columns(
    (c("data_ex_par") - c("data_ex")).dt.total_days().alias("dias_par_menos_unt"))
pr = pr.with_columns(pl.when(c("dias_par_menos_unt") == 0).then(pl.lit("mesmo dia: média das razões das classes"))
                     .when(c("dias_par_menos_unt") > 0).then(pl.lit("o UNT vem antes: fica o UNT, sai o par"))
                     .otherwise(pl.lit("o par vem antes: fica o par, sai o UNT")).alias("no_acumulado_da_especie"),
                     ((c("razao_composta") + c("razao_par")) / 2).alias("media"), (((c("razao_composta") + c("razao_par")) / 2 / c("razao_par") - 1) * 100).alias("media_contra_par_pct"))
print(pr.select("company_id", "data_ex", "razao_composta", "classe_par", "data_ex_par", "razao_par", "dias_par_menos_unt", "no_acumulado_da_especie", "media", "media_contra_par_pct"))
pr.select("company_id", "data_ex", "razao_composta", "classe_par", "data_ex_par", "razao_par", "dias_par_menos_unt", "no_acumulado_da_especie").write_csv(OUT + "/e5an_pares_dias.csv")
camada = pl.read_parquet(P + "/camada_dados/dados/eventos.parquet") if __import__("os").path.exists(P + "/camada_dados/dados/eventos.parquet") else None
if camada is not None:
    print("camada eventos.parquet, 080152 em 2020:", camada.filter((c("company_id") == "BR_CVM_080152") & (c("data_ex").dt.year() == 2020)).select("classe", "data_ex", "razao", "label", "fonte", "status"))
print("\n### revisão 2: contas")
print("080152: 91010620/30 =", 91010620 / 30, "| 2814667 - 91010620/30 =", 2814667 - 91010620 / 30, "| 2814667/91010620 =", 2814667 / 91010620,
      "| ITR 09/2020: 938223 + 1876444 =", 938223 + 1876444, "| 1876444/938223 =", 1876444 / 938223)
print("021636: ON 31352518/329805243 =", 31352518 / 329805243, "| PN 10367206/87392001 =", 10367206 / 87392001, "| ON e PN /10:", 329805243 / 10, 87392001 / 10)
print("\n### revisão 3: 080152 de 2019-12 a 2020-06 nos fluxos do FRE e nas divulgações de capital do IPE")
fl = pl.read_parquet(P + "/dados/acoes_docs_fluxos.parquet")
print(fl.filter((c("company_id") == "BR_CVM_080152") & c("data").is_between(pl.date(2019, 12, 1), pl.date(2020, 6, 30))).select("especie", "data", "delta", "emitidas", "tipo_fluxo", "doc_id", "publicado_em"))
print("todos os fluxos da 080152:", fl.filter(c("company_id") == "BR_CVM_080152").height)
ipe = pl.read_parquet(P + "/dados/ipe_divulgacoes_capital.parquet")
print(ipe.filter((c("company_id") == "BR_CVM_080152") & c("data_entrega_ipe").is_between(pl.date(2019, 12, 1), pl.date(2020, 6, 30))).select("data_entrega_ipe", "data_referencia_ipe", "categoria", "tipo", "assunto", "protocolo"))
print("\n### revisão 4: 021490 PN na reconciliação, com referência de destino de 2015 a 2017")
rq = pl.read_parquet(P + "/dados/reconciliacao_quantidades.parquet")
print(rq.filter((c("company_id") == "BR_CVM_021490") & (c("especie") == "PN") & c("ref_destino").is_between(pl.date(2015, 6, 1), pl.date(2017, 6, 30))).select(
    "doc_origem", "doc_destino", "ref_origem", "ref_destino", "q_origem", "q_destino_publicado", "q_projetado", "n_eventos", "categoria", "reconciliado"))
