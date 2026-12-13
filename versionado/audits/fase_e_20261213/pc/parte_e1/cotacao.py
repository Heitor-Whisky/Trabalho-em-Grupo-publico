"""E1: fechamentos da COTAHIST (mercado à vista) de um ou mais papéis entre duas datas, com o número de distribuição (muda em grupamento,
desdobramento e provento), para conferir a escala do preço da oferta contra o fechamento do último pregão e a presença da incorporadora na B3.
Uso: python cotacao.py <de> <ate> TICKER [TICKER ...]"""
import sys
from pathlib import Path

import polars as pl

RAIZ = Path("C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/research")


def main(de: str, ate: str, *tickers: str) -> None:
    arquivos = {int(p.stem[-4:]): p for p in sorted((RAIZ / "cotahist_vista_v11_20261004/anos").glob("COTAHIST_VISTA_*.parquet"))}
    arquivos[2026] = RAIZ / "cotahist_b3_20261207/vista/COTAHIST_VISTA_2026.parquet"
    anos = range(int(de[:4]), int(ate[:4]) + 1)
    t = pl.concat([pl.scan_parquet(arquivos[a]).select("date", "ticker", "close_per_unit", "quote_factor", "dist_number", "quantity", "isin")
                   .filter(pl.col("ticker").is_in(tickers)).collect() for a in anos if a in arquivos], how="diagonal_relaxed")
    t = t.filter((pl.col("date").cast(pl.Utf8) >= de) & (pl.col("date").cast(pl.Utf8) <= ate)).sort("ticker", "date")
    pl.Config.set_tbl_rows(60)
    for k, g in t.group_by("ticker", maintain_order=True):
        print(k[0], g.height, "pregões")
        mud = g.filter(pl.col("dist_number") != pl.col("dist_number").shift(1))
        print(pl.concat([g.head(2), mud, g.tail(4)]).unique(maintain_order=True).select("date", "close_per_unit", "dist_number", "quantity", "isin"))


if __name__ == "__main__":
    main(*sys.argv[1:])
