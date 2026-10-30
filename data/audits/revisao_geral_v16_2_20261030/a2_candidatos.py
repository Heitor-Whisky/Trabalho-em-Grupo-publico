"""Revisão geral (só leitura), frente A2: o critério da v16.2 (ano comparativo só individual) aplicado a todos os comparativos zerados sem
cobertura de fluxos, e a causa de cada linha da base fora do ampliado. Roda depois de a1_ausencias.py.
Saídas: a2_zerados_veredito.csv, a2_fora_do_ampliado_causas.csv, a2_exclusoes_feature.csv.
"""
from pathlib import Path

import polars as pl

O = Path(__file__).resolve().parent
ROOT = Path.cwd()
B = Path("data/exports/mestrado_didatico_v16_2_20261030")
X = Path("data/exports/v16_2_20261030")
pl.Config.set_tbl_cols(14)
pl.Config.set_tbl_width_chars(210)
pl.Config.set_tbl_rows(60)
pl.Config.set_fmt_str_lengths(64)
STATEMENTS = ["DRE", "DFC_MI", "DFC_MD", "DVA", "DRA"]

sem = pl.read_csv(O / "a1_zerados_cobertura.csv", infer_schema_length=0)
acum = sem.filter(pl.col("start_date").str.slice(5) == "01-01")
print("sem cobertura de DFC", sem.height, "acumuladas", acum.height, "trimestrais (DFC não existe nessa janela)", sem.height - acum.height)
empresas = sorted(acum["company_id"].unique().to_list())


def released(companies):
    parts = []
    for path in sorted(ROOT.glob("data/research/round*/**/accounting_released/*.parquet")):
        lf = pl.scan_parquet(path)
        if not {"canonical_id", "exercise_order", "account_code"} <= set(lf.collect_schema().names()):
            continue
        parts.append(lf.filter(pl.col("company_id").is_in(companies) & (pl.col("exercise_order") == "ÚLTIMO") & pl.col("statement_type").is_in(STATEMENTS))
                     .select("canonical_id", "company_id", "document_id", "statement_type", "consolidated", "start_date", "end_date", "analytic_value").collect()
                     .with_columns(pl.col("document_id").cast(pl.String), pl.col("start_date").cast(pl.String).str.slice(0, 10),
                                   pl.col("end_date").cast(pl.String).str.slice(0, 10), pl.col("analytic_value").cast(pl.Float64)))
    return pl.concat(parts, how="vertical_relaxed").unique("canonical_id")


rows = released(empresas)
print("linhas do ano comparativo", rows.height)
base = pl.read_parquet(B / "base_principal.parquet").with_columns(pl.col("formation_date").dt.strftime("%Y-%m-%d").alias("f"))
vered = []
for r in acum.iter_rows(named=True):
    x = rows.filter((pl.col("company_id") == r["company_id"]) & (pl.col("start_date") == r["start_date"]) & (pl.col("end_date") == r["end_date"]))
    docs = x["document_id"].n_unique()
    c = x.filter(pl.col("consolidated")).group_by("statement_type").agg(pl.col("analytic_value").abs().sum().alias("s")).filter(pl.col("s") > 0)
    v = "sem_documento" if docs == 0 else ("so_individual" if c.is_empty() else "dois_escopos")
    linhas = base.filter((pl.col("company_id") == r["company_id"]) & (pl.col("reference_date") == r["reference_date"]))
    # uma janela comparativa também alimenta o TTM dos trimestres seguintes e o crescimento do mesmo documento
    prox = base.filter((pl.col("company_id") == r["company_id"]) & (pl.col("reference_date") >= r["reference_date"]))
    vered.append({**{k: r[k] for k in ("company_id", "document_id", "document_type", "reference_date", "start_date", "end_date", "atual_igual_b3", "tem_entrada")},
                  "veredito": v, "docs_ano_comparativo": docs, "na_base": linhas.height,
                  "base_fora_ampliado": linhas.filter(~pl.col("complete_ampliado")).height,
                  "base_cfo_ou_cresc_nulo": linhas.filter(pl.col("cfo_assets_pct").is_null() | pl.col("revenue_growth_pct").is_null()).height,
                  "nome": (base.filter(pl.col("company_id") == r["company_id"])["name"][0] if base.filter(pl.col("company_id") == r["company_id"]).height else None)})
V = pl.DataFrame(vered)
V.write_csv(O / "a2_zerados_veredito.csv")
print(V.group_by("veredito", "tem_entrada").agg(pl.len().alias("janelas"), pl.col("na_base").sum(), pl.col("base_fora_ampliado").sum(), pl.col("base_cfo_ou_cresc_nulo").sum()).sort("janelas", descending=True))
print(V.select("nome", "document_id", "document_type", "reference_date", "veredito", "tem_entrada", "na_base", "base_fora_ampliado", "base_cfo_ou_cresc_nulo").sort("base_fora_ampliado", "na_base", descending=True).head(40))

lac = pl.read_parquet(X / "lacunas_internas.parquet", columns=["company_id", "reference_date", "variable", "primary_cause", "primary_operand"])
print("colunas de crescimento", [c for c in base.columns if "growth" in c][:24])
fora = base.filter(~pl.col("complete_ampliado"))
rev = [c for c in ("revenue_ytd", "revenue_ttm", "revenue_ytd_same_doc", "revenue_ytd_same_doc_prior_year", "revenue_ytd_yoy_same_doc", "revenue_growth_correction", "revenue_growth_period_irregular", "revenue_growth_small_base", "revenue_current_zero") if c in base.columns]
cf = lac.filter(pl.col("variable") == "cfo_ttm").select("company_id", "reference_date", pl.col("primary_cause").alias("causa_cfo"), pl.col("primary_operand").alias("op_cfo"))
yy = lac.filter(pl.col("variable").is_in(["revenue_ttm_yoy", "revenue_ttm_yoy_panel"])).group_by("company_id", "reference_date").agg(pl.col("primary_cause").first().alias("causa_cresc"))
F = fora.select(["company_id", "name", "f", "reference_date", "cfo_assets_pct", "revenue_growth_pct", "asset_turnover"] + rev).join(cf, on=["company_id", "reference_date"], how="left").join(yy, on=["company_id", "reference_date"], how="left")
F.write_csv(O / "a2_fora_do_ampliado_causas.csv")
print(F.filter(pl.col("cfo_assets_pct").is_null()).group_by("causa_cfo", "op_cfo").len().sort("len", descending=True))
g = F.filter(pl.col("revenue_growth_pct").is_null())
pr = "revenue_ytd_same_doc_prior_year"
print(g.with_columns((pl.col(pr).is_null() if pr in g.columns else pl.lit(None)).alias("ant_nulo"), ((pl.col(pr) == 0) if pr in g.columns else pl.lit(None)).alias("ant_zero")).group_by("ant_nulo", "ant_zero", "causa_cresc").len().sort("len", descending=True))
print(g.filter(pl.col(pr).is_null() if pr in g.columns else pl.lit(True)).group_by("name").len().sort("len", descending=True).head(14))

aud = pl.read_parquet(B / "observacoes_auditadas.parquet", columns=["company_id", "name", "reference_date", "formation_date", "primary_exclusion", "exclusion_reasons"])
m = aud.filter(pl.col("primary_exclusion").is_in(["missing_or_invalid_feature", "core_internal_gap_in_feature", "feature_not_known_at_signal", "mixed_scope_feature"]))
print(m["exclusion_reasons"].dtype)
e = m.with_columns(pl.col("exclusion_reasons").cast(pl.String)).group_by("primary_exclusion", "exclusion_reasons").len().sort("len", descending=True)
print(e.head(16))
m.with_columns(pl.col("exclusion_reasons").cast(pl.String), pl.col("formation_date").dt.strftime("%Y-%m-%d")).write_csv(O / "a2_exclusoes_feature.csv")
print(m.group_by("name").len().sort("len", descending=True).head(14))
print(m.with_columns(pl.col("formation_date").dt.year().alias("ano")).group_by("ano").len().sort("ano"))
