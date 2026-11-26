"""Bloco 8, etapa 8.3: diagnóstico da capitalização congelada da v17 antes de construir (26/11/2026).

Executar da raiz: python data/audits/bloco8_20261126/diagnostico_capitalizacao.py > data/audits/bloco8_20261126/diagnostico_capitalizacao.txt
Mede: correções curadas por mês e se as condições persistentes chegam a 2026-09; publicação das âncoras de 2026-09; me_documental contra mktcap_serie_v2 em 2026-06 e 2026-09;
companhias sem linha; e, nos últimos 24 meses, quantas linhas o FF3 calculou sem eventos, fluxos, conversões, estimativa, âncora sintética, tesouraria incerta, classes PN
nem correção (a regra simples: emitidas menos tesouraria de um documento, vezes o preço).
"""
import glob
import polars as pl
R = "data/research/"
cap = pl.read_parquet(R + "ff3_capitalizacao_v17_20261030/capitalizacao_documental_contemporanea.parquet").filter(pl.col("finalidade") == "mensal")
# 1. curated corrections: companies corrected in recent months, and whether the months after carry the fix
corr = []
for f in glob.glob(R + "ff3_capitalizacao_*/correcoes*.csv"):
    c = pl.read_csv(f, infer_schema_length=0).select("company_id", "ano_mes", "tipo", *([c for c in ["classe"] if c in pl.read_csv(f, n_rows=1).columns]))
    corr.append(c.with_columns(pl.lit(f.replace("\\", "/").split("/")[-2]).alias("pasta")))
corr = pl.concat(corr, how="diagonal")
print("correcoes por pasta", corr.group_by("pasta").agg(pl.len(), pl.col("ano_mes").max()).sort("pasta"))
recent = corr.filter(pl.col("ano_mes") >= "2025-07")
print("correcoes em 2025-07+:", recent.height)
per = recent.group_by("company_id", "tipo", "pasta").agg(pl.col("ano_mes").min().alias("de"), pl.col("ano_mes").max().alias("ate"), pl.len())
print(per.sort("ate").to_dicts())
# for each company corrected at any of 2026-04..2026-06, are 2026-07..09 rows corrected?
c6 = corr.filter(pl.col("ano_mes").is_between(pl.lit("2026-04"), pl.lit("2026-06")))["company_id"].unique()
for cid in c6:
    rows = corr.filter((pl.col("company_id") == cid) & (pl.col("ano_mes") >= "2026-04")).sort("ano_mes")
    print(cid, rows.select("ano_mes", "tipo").rows())
# 2. 2026-09 rows: anchor documents published by 30/09? and me_documental vs mktcap_serie_v2
s = cap.filter(pl.col("ano_mes") == "2026-09")
late = s.filter((pl.col("utilizavel_desde_ON") > pl.col("a")) | (pl.col("utilizavel_desde_PN") > pl.col("a")) | (pl.col("pub_ON") > pl.col("a")) | (pl.col("pub_PN") > pl.col("a")))
print("2026-09 linhas", s.height, "ancora publicada depois de a:", late.height, s["a"].unique().to_list())
r = s.filter(pl.col("me_documental").is_not_null() & pl.col("mktcap_serie_v2").is_not_null()).with_columns((pl.col("me_documental") / pl.col("mktcap_serie_v2")).log().abs().alias("lr"))
print("me/mktcap |log| > log(1.5):", r.filter(pl.col("lr") > 0.405).select("company_id", "me_documental", "mktcap_serie_v2", "correcao_v17").to_dicts())
s6 = cap.filter(pl.col("ano_mes") == "2026-06").filter(pl.col("me_documental").is_not_null()).with_columns((pl.col("me_documental") / pl.col("mktcap_serie_v2")).log().abs().alias("lr"))
print("junho, mesmo teste:", s6.filter(pl.col("lr") > 0.405).select("company_id", "correcao_v17").to_dicts())
# ratio Sept/June me per company vs price-only change? report big jumps
j = s.select("company_id", pl.col("me_documental").alias("m9")).join(s6.select("company_id", pl.col("me_documental").alias("m6")), on="company_id")
print("|log(set/jun)| > log(2):", j.filter((pl.col("m9") / pl.col("m6")).log().abs() > 0.693).to_dicts())
# 3. who is uncovered
pan = pl.read_parquet("data/live/bloco7_1/painel_fundamentos.parquet", columns=["company_id"]).unique()
none = pan.join(cap.select("company_id").unique(), on="company_id", how="anti")
print("painel vivo sem linha:", none["company_id"].to_list())
jun_ok = set(s6["company_id"]) ; sep_ok = set(s.filter(pl.col("me_documental").is_not_null())["company_id"])
print("junho sim, setembro nao:", sorted(jun_ok - sep_ok), "setembro sim, junho nao:", sorted(sep_ok - jun_ok))
print("027693 no arquivo:", cap.filter(pl.col("company_id") == "BR_CVM_027693").height, "026085 ultimos:",
      cap.filter((pl.col("company_id") == "BR_CVM_026085") & (pl.col("ano_mes") >= "2024-11")).select("ano_mes", "me_documental", "p_ON", "q_ON").head(4).rows())
# 4. plain-rule share in the last 24 months
w = cap.filter((pl.col("ano_mes") >= "2024-10") & pl.col("me_documental").is_not_null())
flags = {
    "eventos": (pl.col("n_eventos_ON").fill_null(0) + pl.col("n_eventos_PN").fill_null(0)) > 0,
    "fluxos": (pl.col("n_fluxos_ON").fill_null(0) + pl.col("n_fluxos_PN").fill_null(0)) > 0,
    "conversoes": (pl.col("n_conversoes_ON").fill_null(0) + pl.col("n_conversoes_PN").fill_null(0)) > 0,
    "estimada": pl.any_horizontal([pl.col(c).fill_null(False) for c in ["estimada_ON", "estimada_PN", "estimada_PNA", "estimada_PNB", "estimada_PNC", "estimada_PND"]]),
    "ancora_sintetica": pl.col("ancora_sintetica_de_sucessao_ON").fill_null(False) | pl.col("ancora_sintetica_de_sucessao_PN").fill_null(False),
    "tesouraria_incerta": ~pl.col("tesouraria_sem_incerteza_conhecida").fill_null(False),
    "classe_sem_preco": pl.col("classe_sem_preco_valida").fill_null(False),
    "pn_classes": pl.any_horizontal([pl.col(c).is_not_null() & (pl.col(c) > 0) for c in ["q_PNA", "q_PNB", "q_PNC", "q_PND"]]),
    "corrigida": pl.col("correcao_v17").is_not_null() | pl.col("me_documental_antes_v17").is_not_null(),
    "versao_posterior": pl.col("uso_de_versao_posterior_ON").fill_null(False) | pl.col("uso_de_versao_posterior_PN").fill_null(False),
}
w = w.with_columns(**{k: v for k, v in flags.items()})
w = w.with_columns(pl.any_horizontal(list(flags)).alias("algum"))
print("24 meses com me:", w.height, "simples:", w.filter(~pl.col("algum")).height)
print({k: int(w[k].sum()) for k in flags})
w2 = w.filter(pl.col("ano_mes") >= "2026-01")
print("2026 com me:", w2.height, "simples:", w2.filter(~pl.col("algum")).height, {k: int(w2[k].sum()) for k in flags})
