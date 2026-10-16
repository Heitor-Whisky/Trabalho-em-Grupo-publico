"""Conferências da coleta v6: reaproveitamento das capturas v5, Ibovespa, cobertura por classe e linhagens.

Executar da raiz: python data/research/precos_yahoo_20261002/verificar_v6.py  -> v6/verificacao.json
"""
import json
from pathlib import Path

import polars as pl

from marketdata.services.formation_panel import market_calendar

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
v5 = pl.read_csv(O / "fontes.csv"); v6 = pl.read_csv(O / "v6/fontes.csv")
prices = pl.read_parquet(O / "v6/precos.parquet")
candidates = pl.read_csv(ROOT / "data/audits/formacao_v6_20261002/candidatos/candidatos.csv", try_parse_dates=True)
both = v5.join(v6, on="provider_symbol", suffix="_v6")
calendar = market_calendar(prices.filter(pl.col("provider_symbol") != "^BVSP"), 20)
index = prices.filter(pl.col("provider_symbol") == "^BVSP").filter(pl.col("adjusted_close").is_not_null())
observed = set(v6.filter(pl.col("status") == "observed")["provider_symbol"].to_list())
by_class = candidates.with_columns(pl.col("provider_symbol").is_in(sorted(observed)).alias("observado")).group_by("share_class").agg(
    pl.len().alias("candidatos"), pl.col("observado").sum().alias("observados")).sort("share_class")
first = prices.filter(pl.col("volume") > 0).group_by("provider_symbol").agg(pl.col("date").min().alias("primeira_barra"))
lineages = candidates.filter(pl.col("predecessor_ticker").is_not_null()).join(first, on="provider_symbol", how="left").with_columns(
    ((pl.col("primeira_barra") - pl.col("valid_from")).dt.total_days()).alias("dias_sem_serie"))
summary = {
    "simbolos_v6": v6.height, "observados_v6": len(observed),
    "capturas_v5_reaproveitadas": int((both["chart_sha256"] == both["chart_sha256_v6"]).sum()), "simbolos_v5_no_pedido_v6": both.height,
    "ibovespa": {"barras": index.height, "primeira": str(index["date"].min()), "ultima": str(index["date"].max()),
                 "dias_do_calendario_sem_barra": int(calendar.join(index.select("date"), on="date", how="anti").height)},
    "calendario_dias": calendar.height,
    "cobertura_por_classe": by_class.to_dicts(),
    "linhagens": lineages.height, "linhagens_sem_serie": int(lineages["primeira_barra"].null_count()),
    "linhagens_serie_comeca_mais_de_30_dias_depois": lineages.filter(pl.col("dias_sem_serie") > 30).select("ticker", "predecessor_ticker", "valid_from", "primeira_barra").to_dicts(),
}
(O / "v6/verificacao.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf8")
print(json.dumps(summary, ensure_ascii=False, default=str)[:3000])
