"""Revisão geral (só leitura), frente C/F: marcas e cenários suspeitos, sobreposição, primeira versão, alertas de qualidade."""
import json
from pathlib import Path

import polars as pl

B = Path("data/exports/mestrado_didatico_v16_2_20261030")
X = Path("data/exports/v16_2_20261030")
pl.Config.set_tbl_cols(12)
pl.Config.set_tbl_width_chars(190)
pl.Config.set_tbl_rows(40)
pl.Config.set_fmt_str_lengths(150)
b = pl.read_parquet(B / "base_principal.parquet")
d = pl.read_csv(B / "dicionario.csv", infer_schema_length=0)
s = pl.read_csv(B / "sensibilidade.csv", infer_schema_length=0).with_columns(pl.col("observations").cast(pl.Int64), pl.col("companies").cast(pl.Int64))
print("cenários iguais à base", s.filter(pl.col("observations") == 11762)["scenario"].to_list())
print("cenários com queda > 15%", s.filter(pl.col("observations") < 10000).select("scenario", "observations", "companies"))
for c in ("continuidade_sem_ponte", "v12_mills", "escala_suspeita", "sinal_mercado_ajustado", "primeira_versao_ausente", "transicao_ifrs16", "ttm_trimestres_aceitos"):
    if c in b.columns:
        print(c, "verdadeiras", b[c].sum(), "|", d.filter(pl.col("variable") == c).select("definition").to_series().to_list()[:1])
print("--- booleanas sempre falsas ou sempre verdadeiras")
bo = [c for c, t in b.schema.items() if t == pl.Boolean]
print(len(bo), "falsas", [c for c in bo if b[c].sum() == 0], "verdadeiras", [c for c in bo if b[c].sum() == b.height])
print("colunas 100% nulas", [c for c in b.columns if b[c].null_count() == b.height])
print("colunas constantes", [c for c in b.columns if b[c].n_unique() == 1 and b[c].null_count() == 0][:30])
print("--- sobreposição")
o = b.sort("company_id", "formation_date").with_columns(pl.col("exit_date").shift(1).over("company_id").alias("sai_ant"), pl.col("formation_date").shift(1).over("company_id").alias("f_ant"))
for c in ("entry_date", "exit_date", "sai_ant"):
    o = o.with_columns(pl.col(c).cast(pl.String).str.slice(0, 10).str.to_date(strict=False))
o = o.with_columns((pl.col("sai_ant") - pl.col("entry_date")).dt.total_days().alias("dias"), (pl.col("exit_date") - pl.col("entry_date")).dt.total_days().alias("dur"))
ov = o.filter(pl.col("dias") > 0)
print("com sobreposição", ov.height, "de", o.filter(pl.col("sai_ant").is_not_null()).height, ov["dias"].describe().to_dicts())
print("duração da janela", o["dur"].describe().to_dicts())
print(o.select(pl.col("dur")).group_by("dur").len().sort("len", descending=True).head(8))
print("--- primeira versão")
fv = b.filter(pl.col("primeira_versao_ausente"))
print(fv.with_columns(pl.col("reference_date").str.slice(0, 4).alias("ano")).group_by("ano").len().sort("ano").transpose(include_header=False))
print("--- qualidade")
for n in ("painel_escala_suspeita", "painel_identidade_contabil", "painel_lacunas_identidade", "painel_escala_transicoes"):
    q = pl.read_parquet(X / f"qualidade/{n}.parquet")
    print(n, q.shape, q.columns[:9])
    print(q.head(4))
qq = json.loads((X / "qualidade/qualidade.json").read_text("utf8"))
print(json.dumps(qq["checagens"], ensure_ascii=False, default=str)[:1500])
qb = json.loads((B / "qualidade/qualidade.json").read_text("utf8"))
print({k: qb[k] for k in qb if k in ("situacao", "falhas", "alertas")})
print(json.dumps(qb["checagens"], ensure_ascii=False, default=str)[:2200])
