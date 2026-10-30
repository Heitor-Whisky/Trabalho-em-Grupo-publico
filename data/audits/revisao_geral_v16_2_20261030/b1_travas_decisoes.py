"""Revisão geral (só leitura), frentes B e C: confere nos dados as fraquezas das travas e os cenários prometidos nas decisões."""
import json
from pathlib import Path

import polars as pl

B = Path("data/exports/mestrado_didatico_v16_2_20261030")
A = Path("data/exports/mestrado_didatico_v16_1_20261029")
X = Path("data/exports/v16_2_20261030")
pl.Config.set_tbl_cols(12)
pl.Config.set_tbl_width_chars(200)
pl.Config.set_tbl_rows(80)
pl.Config.set_fmt_str_lengths(90)
a = pl.read_parquet(A / "base_principal.parquet")
b = pl.read_parquet(B / "base_principal.parquet")
print("schema igual", a.schema == b.schema, "ordem", a.columns == b.columns)
lk = json.loads(Path("data/audits/didatico_v16_2_20261030/trava_v16_2.json").read_text("utf8"))
print("chaves da trava", list(lk))
print("cenários com contagem alterada", lk["cenarios"])
sens = pl.read_csv(B / "sensibilidade.csv", infer_schema_length=0)
print(sens.columns, sens.height)
print(sens.select(sens.columns[:3]))
q = json.loads((B / "qualidade/qualidade.json").read_text("utf8"))
print("base qualidade", {k: (v if len(json.dumps(v, default=str)) < 400 else f"<{len(json.dumps(v, default=str))}>") for k, v in q.items()})
for c in q.get("checagens", q.get("checks", [])):
    if isinstance(c, dict) and c.get("situacao", c.get("status")) not in ("ok", "OK", True):
        print("  ", json.dumps(c, ensure_ascii=False, default=str)[:260])
p = json.loads((X / "qualidade/qualidade.json").read_text("utf8"))
print("painel qualidade", {k: (v if len(json.dumps(v, default=str)) < 300 else f"<{len(json.dumps(v, default=str))}>") for k, v in p.items()})
for c in p.get("checagens", p.get("checks", [])):
    if isinstance(c, dict) and c.get("situacao", c.get("status")) not in ("ok", "OK", True):
        print("  ", json.dumps(c, ensure_ascii=False, default=str)[:260])
sel = json.loads(Path("data/audits/didatico_v16_2_20261030/selo_v16_2.json").read_text("utf8"))
print("selo cobre", list(sel))
print("--- decisões")
cols = b.columns
print("ON/razão", [c for c in cols if "capitaliza" in c or "direitos" in c or "ff3" in c.lower()][:16])
print("capitalizacao_direitos_economicos", b["capitalizacao_direitos_economicos"].sum() if "capitalizacao_direitos_economicos" in cols else None)
if "patrimonio_negativo" in cols:
    print("PL negativo", b["patrimonio_negativo"].sum(), "bm não nulo com PL negativo", b.filter(pl.col("patrimonio_negativo") & pl.col("bm").is_not_null()).height)
print("preço<1", b["preco_abaixo_1"].sum() if "preco_abaixo_1" in cols else None, "mercado", b.filter(pl.col("complete_mercado") & pl.col("preco_abaixo_1")).height if "preco_abaixo_1" in cols else None)
print("w25 colunas", sum(c.endswith("_w25") for c in cols))
print("individual presumido", b["individual_presumido"].sum(), "documentado", b["individual_documentado"].sum() if "individual_documentado" in cols else None)
print("primeira versão ausente", b["primeira_versao_ausente"].sum(), "revisões conhecidas?", [c for c in cols if "revis" in c][:8])
print("sobreposição", b["same_statement_as_previous_date"].sum() if "same_statement_as_previous_date" in cols else None, "janela sobreposta", b.filter(~pl.col("previous_window_known_at_formation")).height if "previous_window_known_at_formation" in cols else None)
print("empresas com 1 obs", b.group_by("company_id").len().filter(pl.col("len") == 1).height)
print("return_status", b.group_by("return_status_3m").len().to_dicts() if "return_status_3m" in cols else None)
print("janela_com_alerta", b["janela_com_alerta"].sum() if "janela_com_alerta" in cols else None, "evento_societario_sem_alerta", b["evento_societario_sem_alerta"].sum() if "evento_societario_sem_alerta" in cols else None)
print("macro", b.group_by("macro_sector").len().sort("len", descending=True).to_dicts() if "macro_sector" in cols else None)
fin = [c for c in cols if "finan" in c.lower()]
print("financeiras?", fin[:6])
print("setores", b.group_by("setor_fca_na_data").len().sort("len", descending=True).head(12).to_dicts() if "setor_fca_na_data" in cols else None)
print(b.select(pl.col("formation_date").dt.year().alias("ano")).group_by("ano").len().sort("ano").transpose(include_header=False))
e = pl.read_parquet(B / "observacoes_auditadas.parquet", columns=["formation_date", "primary_exclusion", "company_id"]).filter(pl.col("primary_exclusion") == "liquidity_below_threshold")
print(e.select(pl.col("formation_date").dt.year().alias("ano")).group_by("ano").len().sort("ano").transpose(include_header=False))
