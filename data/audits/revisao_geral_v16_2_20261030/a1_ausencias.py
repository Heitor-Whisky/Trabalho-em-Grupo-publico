"""Revisão geral (só leitura), frente A1: por que cada linha está fora de cada amostra, e os comparativos zerados têm tratamento?
Executar da raiz: python data/audits/revisao_geral_v16_2_20261030/a1_ausencias.py
Saídas nesta pasta: a1_fora_do_ampliado.csv, a1_fora_do_mercado.csv, a1_zerados_cobertura.csv e a1_resumo.json.
"""
import json
from pathlib import Path

import polars as pl

O = Path(__file__).resolve().parent
B = Path("data/exports/mestrado_didatico_v16_2_20261030")
X = Path("data/exports/v16_2_20261030")
pl.Config.set_tbl_cols(14)
pl.Config.set_tbl_width_chars(210)
pl.Config.set_tbl_rows(45)
pl.Config.set_fmt_str_lengths(70)

base = pl.read_parquet(B / "base_principal.parquet").with_columns(pl.col("formation_date").dt.strftime("%Y-%m-%d").alias("f"))
aud = pl.read_parquet(B / "observacoes_auditadas.parquet")
print("auditadas", aud.shape, [c for c in aud.columns if "exclu" in c or "included" in c])
res = {}
if "primary_exclusion" in aud.columns:
    t = aud.group_by("primary_exclusion").agg(pl.len().alias("linhas"), pl.col("company_id").n_unique().alias("companhias")).sort("linhas", descending=True)
    print(t)
    res["exclusao_primaria"] = t.to_dicts()

amp = ["roa_pct", "equity_assets_pct", "ln_assets", "revenue_growth_pct", "cfo_assets_pct", "debt_assets_pct", "cash_assets_pct", "asset_turnover"]
amp = [c for c in amp if c in base.columns]
fora = base.filter(~pl.col("complete_ampliado"))
print("fora do ampliado", fora.height, "nulos por variável", {c: fora[c].null_count() for c in amp})
cols = ["company_id", "name", "f", "reference_date"] + amp + [c for c in ("feature_internal_gap", "feature_internal_gap_causes", "revenue_growth_pct_admissible", "cfo_assets_pct_admissible", "asset_turnover_admissible", "debt_assets_pct_admissible", "cash_assets_pct_admissible") if c in base.columns]
fa = fora.select(cols)
fa.with_columns(pl.col(pl.List(pl.String)).list.join("|")).write_csv(O / "a1_fora_do_ampliado.csv")
g = fa.group_by("company_id", "name").agg(pl.len().alias("linhas"), pl.col("f").min().alias("de"), pl.col("f").max().alias("ate")).sort("linhas", descending=True)
print(g.head(40), g.height)
res["fora_do_ampliado"] = fora.height

causa = "feature_internal_gap_causes"
if causa in fora.columns:
    print(fora.select(pl.col(causa).cast(pl.String)).group_by(causa).len().sort("len", descending=True).head(25))

fm = base.filter(pl.col("complete_ampliado") & ~pl.col("complete_mercado"))
print("ampliado fora do mercado", fm.height)
merc = [c for c in ("ln_me", "bm", "mom_pct", "beta_capm", "ret_ff3_pct", "ret_capm_pct") if c in base.columns]
print({c: fm[c].null_count() for c in merc})
print(fm.group_by("company_id", "name").len().sort("len", descending=True).head(20))
fm.select(["company_id", "name", "f"] + merc).write_csv(O / "a1_fora_do_mercado.csv")

# comparativos zerados x política
z = pl.read_csv("data/audits/v16_20261028/comparativos_zerados_v16.csv", infer_schema_length=0)
pol = json.loads(Path("data/audits/v16_2_20261030/scope_policy_v16_2.json").read_text("utf8"))
linhas = []
for e in pol["operand_level_individual_equivalent"]:
    doc = e["document_key"].rsplit("|", 1)[1]
    for w in e.get("restricted_windows", []):
        linhas.append({"document_id": doc, "start": w.get("start_date"), "end": w.get("end_date"), "statements": w.get("statements"), "ext": e.get("extended_in")})
w = pl.DataFrame(linhas, schema={"document_id": pl.String, "start": pl.String, "end": pl.String, "statements": pl.String, "ext": pl.String})
cob = (w.filter(pl.col("start").is_not_null()).group_by("document_id", "start", "end").agg(pl.col("statements").str.join(";").alias("s"), pl.col("ext").first()))
zz = z.join(cob, left_on=["document_id", "start_date", "end_date"], right_on=["document_id", "start", "end"], how="left").with_columns(
    pl.col("s").fill_null("").str.contains("DFC").alias("cobre_dfc"), pl.col("s").fill_null("").str.contains("DRE").alias("cobre_dre"),
    pl.col("s").is_not_null().alias("tem_entrada"))
print(zz.group_by("tem_entrada", "cobre_dre", "cobre_dfc", "atual_igual_b3").len().sort("len", descending=True))
sem = zz.filter(~pl.col("cobre_dfc"))
sem.write_csv(O / "a1_zerados_cobertura.csv")
print(sem.select("company_id", "document_id", "document_type", "reference_date", "start_date", "end_date", "atual_igual_b3", "tem_entrada", "cobre_dre").sort("company_id").head(45))
res.update({"zerados": z.height, "sem_cobertura_dfc": sem.height, "companhias_sem_cobertura": sem["company_id"].n_unique()})

lac = pl.read_parquet(X / "lacunas_internas.parquet")
print(lac.group_by("primary_cause").agg(pl.len().alias("n"), pl.col("company_id").n_unique().alias("cias")).sort("n", descending=True).head(30))
stb = lac.filter(pl.col("primary_cause") == "scope_transition_blocked")
print("blocked por operando", stb.group_by("primary_operand").len().sort("len", descending=True).head(12))
print("blocked por variável", stb.group_by("variable").len().sort("len", descending=True).head(14))
(O / "a1_resumo.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf8")
