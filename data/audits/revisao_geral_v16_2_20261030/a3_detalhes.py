"""Revisão geral (só leitura), frente A3: detalhe das linhas recuperáveis. Roda depois de a2_candidatos.py (usa as saídas dele)."""
from pathlib import Path

import polars as pl

O = Path(__file__).resolve().parent
B = Path("data/exports/mestrado_didatico_v16_2_20261030")
pl.Config.set_tbl_cols(12)
pl.Config.set_tbl_width_chars(200)
pl.Config.set_tbl_rows(70)
pl.Config.set_fmt_str_lengths(58)
V = pl.read_csv(O / "a2_zerados_veredito.csv", infer_schema_length=0)
print(V.filter(pl.col("veredito") == "so_individual").select("nome", "company_id", "document_id", "document_type", "reference_date", "start_date", "end_date", "tem_entrada", "atual_igual_b3").sort("company_id", "reference_date"))
F = pl.read_csv(O / "a2_fora_do_ampliado_causas.csv", infer_schema_length=0)
print(F.filter(pl.col("cfo_assets_pct").is_null()).select("name", "f", "reference_date", "causa_cfo", "op_cfo").sort("name", "f"))
pr = "revenue_ytd_same_doc_prior_year"
g = F.filter(pl.col("revenue_growth_pct").is_null())
cols = [c for c in ("name", "f", "reference_date", "revenue_ytd_same_doc", pr, "revenue_growth_period_irregular", "revenue_growth_small_base", "revenue_current_zero", "revenue_growth_correction", "causa_cresc") if c in g.columns]
print(g.filter(pl.col(pr).is_null() | (pl.col(pr).cast(pl.Float64, strict=False) != 0)).select(cols).sort("name", "f"))
aud = pl.read_parquet(B / "observacoes_auditadas.parquet", columns=["company_id", "name", "reference_date", "formation_date", "primary_exclusion", "exclusion_reasons"])
m = aud.filter(pl.col("primary_exclusion").is_in(["missing_or_invalid_feature", "core_internal_gap_in_feature", "feature_not_known_at_signal", "mixed_scope_feature"])).with_columns(pl.col("exclusion_reasons").list.join("|"), pl.col("formation_date").dt.strftime("%Y-%m-%d"))
print(m.group_by("primary_exclusion", "exclusion_reasons").len().sort("len", descending=True).head(14))
m.write_csv(O / "a3_exclusoes_feature.csv")
print(m.group_by("name").len().sort("len", descending=True).head(12))
print(m.with_columns(pl.col("formation_date").str.slice(0, 4).alias("ano")).group_by("ano").len().sort("ano").transpose(include_header=False))
print(m.filter(pl.col("primary_exclusion") != "missing_or_invalid_feature").select("name", "formation_date", "primary_exclusion", "exclusion_reasons").sort("primary_exclusion", "name"))
r = aud.filter(pl.col("company_id").is_in(["BR_CVM_005258", "BR_CVM_025690"]) & (pl.col("primary_exclusion") != "included")).with_columns(pl.col("formation_date").dt.strftime("%Y-%m-%d"), pl.col("exclusion_reasons").list.join("|"))
print(r.select("name", "formation_date", "reference_date", "primary_exclusion", "exclusion_reasons").sort("name", "formation_date"))
