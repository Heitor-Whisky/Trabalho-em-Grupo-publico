"""Conferência da curadoria da Fase 2 (só leitura): consolida as decisões, recalcula alcance na base e amostra os casos centrais."""
import csv
import json
from pathlib import Path

import polars as pl

C = Path("data/audits/v17_20261030/curadoria")
pl.Config.set_tbl_cols(12)
pl.Config.set_tbl_width_chars(190)
pl.Config.set_tbl_rows(24)
pl.Config.set_fmt_str_lengths(50)
b = pl.read_parquet("data/exports/mestrado_didatico_v16_2_20261030/base_principal.parquet").with_columns(pl.col("formation_date").dt.strftime("%Y-%m-%d").alias("f"))
print("--- capitalização")
d = pl.read_csv(C / "capitalizacao/decisoes.csv", infer_schema_length=0)
print(d.columns)
print(d.group_by("decisao").len())
cor = d.filter(pl.col("decisao") == "corrigir")
print(cor.group_by("ticker").agg(pl.len().alias("casos"), pl.col("linhas_base").cast(pl.Int64, strict=False).sum(), pl.col("confianca").first()).sort("linhas_base", descending=True))
sh = b.filter(pl.col("ticker") == "SHUL4").filter(pl.col("f") == "2021-12-31").select("market_value", "bm", "entry_close_3m" if "entry_close_3m" in b.columns else "ticker")
print(sh)
print("Schulz 2021-12: 76.331.262 ON + 102.179.186 PN a 8,41 =", (76331262 + 102179186) * 8.41 / 1e9, "bi")
print("--- retornos")
r = pl.read_csv(C / "retornos/decisoes.csv", infer_schema_length=0)
print(r.group_by("decisao").len())
print(r.filter(pl.col("decisao") != "manter").select("ticker", "data_barra", "formacoes_afetadas", "decisao", "retorno_atual", "retorno_proposto", "confianca"))
print(b.filter((pl.col("ticker") == "CTSA3") & (pl.col("f") == "2020-06-30")).select("f", "return_future_pct", "return_cross_check", "complete_mercado"))
print("--- fco")
f = pl.read_csv(C / "fco/decisoes.csv", infer_schema_length=0)
print(f.columns[:12], f.height)
for c in ("classe", "decisao"):
    if c in f.columns:
        print(f.group_by(c).len())
print("--- escopo")
e = pl.read_csv(C / "escopo/decisoes.csv", infer_schema_length=0)
print(e.group_by("decisao", "categoria").len().sort("len", descending=True))
l = pl.read_csv(C / "escopo/linhas_recuperadas.csv", infer_schema_length=0)
print(l.columns, l.height)
print(l.head(40))
ent = json.loads((C / "escopo/entradas_politica_v17.json").read_text("utf8"))
print(type(ent), len(ent), (list(ent)[:4] if isinstance(ent, dict) else list(ent[0])[:10]))
rz = json.loads((C / "escopo/regras_zero_v17.json").read_text("utf8"))
print("regras zero", type(rz), len(rz if isinstance(rz, list) else rz.get("rules", [])))
print("--- comparabilidade")
a = pl.read_csv(C / "comparabilidade/alertas_novos.csv", infer_schema_length=0)
print(a.height, a.group_by("company_id").len().sort("len", descending=True).head(10))
print("--- sucessões")
s = pl.read_csv(C / "sucessoes/decisoes.csv", infer_schema_length=0)
print(s.select(s.columns[:6]))
print(json.loads((C / "sucessoes/linhas_previstas_fase4.json").read_text("utf8")).keys() if (C / "sucessoes/linhas_previstas_fase4.json").exists() else None)
print("--- tamanhos")
for p in sorted(C.iterdir()):
    if p.is_dir():
        fs = [x for x in p.rglob("*") if x.is_file()]
        fo = [x for x in fs if "fontes" in x.parts]
        print(p.name, len(fs), round(sum(x.stat().st_size for x in fs) / 1e6, 1), "MB; fontes", len(fo), round(sum(x.stat().st_size for x in fo) / 1e6, 1))
