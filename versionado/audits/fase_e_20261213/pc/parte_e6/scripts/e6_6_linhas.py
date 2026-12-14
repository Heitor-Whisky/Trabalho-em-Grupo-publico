"""E6: linhas_e6.csv, uma linha por linha da tabela lida nos itens 1, 2, 4 e 5, com a situação e, quando há proposta, o antes e o depois.
Item 1 vem da v2_24_bruta (a proposta exige as duas tabelas iguais; a causa da v15_3 vai em causa_v15_3). Item 3 não tem linha: as composições
das units conferem com os estatutos. Uso: python e6_6_linhas.py <pasta_saidas_e6>"""
import sys
from pathlib import Path
import polars as pl
c = pl.col
d = Path(sys.argv[1])
S = pl.String
m = pl.read_csv(d / "e6_1_multiclasse.csv", infer_schema_length=0)
k = ["company_id", "ano_mes", "finalidade"]
i1 = m.filter(c("tabela") == "v2_24_bruta").join(m.filter(c("tabela") == "v15_3").select(*k, c("causa").alias("causa_v15_3")), on=k, how="left").select(
    pl.lit("1").alias("item"), *k, "deliberacao", "ato", pl.col("emitidas").alias("emitidas"), "antes", "depois",
    pl.when(c("causa").fill_null("") == "").then(pl.lit("provada")).otherwise(c("causa")).alias("situacao"), "causa_v15_3")
l2 = pl.read_csv(d / "e6_2_linhas.csv", infer_schema_length=0)
i2 = l2.select(pl.lit("2").alias("item"), *k, "deliberacao", "ato", "emitidas", "antes", "depois", "situacao", pl.lit(None, S).alias("causa_v15_3"))
b = pl.read_csv(d / "e6_4_erro_provado_dezembro.csv", infer_schema_length=0)
i4 = b.select(pl.lit("4").alias("item"), "company_id", "ano_mes", pl.lit("dezembro_formacao").alias("finalidade"), pl.lit(None, S).alias("deliberacao"),
              pl.lit(None, S).alias("ato"), pl.lit(None, S).alias("emitidas"), "antes", "depois", pl.lit("provada").alias("situacao"), pl.lit(None, S).alias("causa_v15_3"))
i5 = pl.DataFrame({"item": ["5", "5"], "company_id": ["BR_CVM_016195"] * 2, "ano_mes": ["2010-12"] * 2, "finalidade": ["mensal", "dezembro_formacao"]}).with_columns(
    *(pl.lit(None, S).alias(x) for x in ("deliberacao", "ato", "emitidas", "antes", "depois")),
    pl.lit("fica_NA: liquidez_giro (AMCE3 R$ 264,7 mil em 32 pregões em 2010; quantidade do FRE 3763 confere)").alias("situacao"), pl.lit(None, S).alias("causa_v15_3"))
o = pl.concat([i1, i2, i4, i5], how="vertical_relaxed")
prop = pl.concat([pl.read_csv(d / "erro_provado_proposto_e6.csv", infer_schema_length=0).select("company_id", "ano_mes").with_columns(pl.lit("mensal").alias("finalidade")),
                  pl.read_csv(d / "erro_provado_dezembro_proposto_e6.csv", infer_schema_length=0).select("company_id", "ano_mes").with_columns(pl.lit("dezembro_formacao").alias("finalidade"))])
o = o.join(prop.with_columns(pl.lit(True).alias("proposta")).unique(), on=k, how="left").with_columns(c("proposta").fill_null(False))
o.write_csv(d / "linhas_e6.csv")
print(o.group_by("item", "situacao", "proposta").len().sort("item", "situacao").rows())
print("linhas:", o.height, "| propostas:", o.filter(c("proposta")).height, "de", prop.height)
assert o.filter(c("proposta")).height == prop.height
