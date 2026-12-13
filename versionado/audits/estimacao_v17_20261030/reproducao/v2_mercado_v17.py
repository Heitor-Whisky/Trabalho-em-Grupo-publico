"""Revisão geral (só leitura): reprodução dos achados de mercado (ME de SHUL4/EALT4, GSHP3, sucessoras sem sinal)."""
import json
from pathlib import Path

import polars as pl

pl.Config.set_tbl_cols(13)
pl.Config.set_tbl_width_chars(200)
pl.Config.set_tbl_rows(40)
pl.Config.set_fmt_str_lengths(44)
b = pl.read_parquet("data/exports/mestrado_didatico_v17_20261030/base_principal.parquet").with_columns(pl.col("formation_date").dt.strftime("%Y-%m-%d").alias("f"))
print([c for c in b.columns if "market_value" in c or c in ("equity", "equity_total", "bm", "ln_me")][:14])
cols = ["ticker", "f", "market_value", "equity_total", "bm", "complete_mercado", "capitalizacao_restrita", "capitalizacao_corrigida", "capitalizacao_quantidade_documental"]
cols = [c for c in cols if c in b.columns]
s = b.filter(pl.col("ticker").is_in(["SHUL4", "SHUL3"])).sort("f")
print(s.height, s.filter(pl.col("f").str.ends_with("12-31")).select(cols))
cap = Path("data/research/ff3_capitalizacao_v17_20261030/capitalizacao_documental_contemporanea.parquet")
c = pl.read_parquet(cap)
print(c.columns[:24], c.height)
tk = [x for x in c.columns if "ticker" in x.lower() or "symbol" in x.lower()][:2]
ids = [x for x in c.columns if "company" in x or "cod" in x.lower()][:3]
print(tk, ids)
if tk:
    print(c.filter(pl.col(tk[0]).cast(pl.String).str.contains("SHUL")).sort(c.columns[1]).tail(4).select(c.columns[:12]))
print(b.filter(pl.col("ticker") == "EALT4").filter(pl.col("f").is_between(pl.lit("2018-06-30"), pl.lit("2020-09-30"))).sort("f").select(cols))
g = b.filter(pl.col("ticker").str.starts_with("GSHP")).sort("f").filter(pl.col("f").is_between(pl.lit("2018-06-30"), pl.lit("2019-09-30")))
print(g.select([k for k in ("ticker", "f", "entry_date", "exit_date", "return_future_pct", "return_cross_check", "janela_com_alerta", "complete_mercado", "market_value") if k in g.columns]))
f = json.loads(Path("data/audits/formacao_v17_20261030/formacao_v17.json").read_text("utf8"))


def ach(o, k):
    if isinstance(o, dict):
        for a, v in o.items():
            if a == k:
                return v
            r = ach(v, k)
            if r is not None:
                return r
    return None


print("predecessores", ach(f, "signal_previous_selection_predecessors"))
cfg = json.loads(Path("examples/prepare_didactic_panel_v17.json").read_text("utf8"))
print("maturity", ach(cfg, "maturity_predecessors"))
for t in ("TIMS3", "AESB3", "SRNA3", "AURE3", "SMLS3"):
    x = b.filter(pl.col("ticker") == t).sort("f").head(9)
    print(t, x.select("f", "mom_pct", "beta_capm", "complete_mercado").rows())
