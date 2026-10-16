"""Cotações diárias da B3 (COTAHIST 2010-2026) dos papéis candidatos das bases didáticas.

Executar da raiz: python data/research/cotahist_b3_20261002/extrair.py
Arquivos anuais oficiais já baixados (data/raw/b3/cotahist e data/research/round3/raw; 2010 e 2026 em 02/10/2026,
com .download.json). Lê só os tickers candidatos e seus antecessores (data/audits/formacao_v6_20261002), mercado
à vista (010) e os códigos BDI permitidos pela política de preços do round5. Preços sem ajuste.
Saídas: anos/COTAHIST_<ano>.parquet (linhas do arquivo, com sha256 e número da linha), cotacoes.parquet
(uma linha por ticker e pregão) e manifest.json.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.sources.b3.cotahist import CotahistParser
from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
FOLDERS = [ROOT / "data/raw/b3/cotahist", ROOT / "data/research/round3/raw"]


def main():
    cand = pl.read_csv(ROOT / "data/audits/formacao_v6_20261002/candidatos/candidatos_brutos.csv", infer_schema_length=0)
    tickers = sorted(set(cand["ticker"].to_list()))
    policy = json.loads((ROOT / "data/research/round5/research_policy_v1.json").read_text("utf8"))["price_policy"]
    allowed_bdi = sorted(k for k, v in policy["bdi"].items() if v.get("decision") == "allow")
    (O / "anos").mkdir(exist_ok=True)
    files, parts = {}, []
    for year in range(2010, 2027):
        source = next((f / f"COTAHIST_A{year}.ZIP" for f in FOLDERS if (f / f"COTAHIST_A{year}.ZIP").exists()), None)
        if source is None:
            raise FileNotFoundError(f"COTAHIST_A{year}.ZIP")
        target = O / "anos" / f"COTAHIST_{year}.parquet"
        if not target.exists():
            CotahistParser().parse_to_parquet(source, target, tickers=tickers)
        files[str(source.relative_to(ROOT))] = compute_file_sha256(source)
        parts.append(pl.scan_parquet(target))
        print(year, "ok", flush=True)
    quotes = (pl.concat(parts, how="diagonal_relaxed")
              .filter(pl.col("market_type_code").cast(pl.String).str.zfill(3).is_in(policy["markets"]) & pl.col("bdi_code").cast(pl.String).is_in(allowed_bdi))
              .collect())
    dup = quotes.group_by("ticker", "date").len().filter(pl.col("len") > 1)
    quotes = quotes.sort("ticker", "date", "source_line").unique(["ticker", "date"], keep="first", maintain_order=True)
    quotes.write_parquet(O / "cotacoes.parquet", compression="zstd")
    manifest = {"source_files_sha256": files, "tickers_requested": len(tickers), "tickers_found": quotes["ticker"].n_unique(),
                "rows": quotes.height, "first": str(quotes["date"].min()), "last": str(quotes["date"].max()),
                "markets": policy["markets"], "allowed_bdi": allowed_bdi, "ticker_days_with_more_than_one_record": dup.height}
    (O / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({k: v for k, v in manifest.items() if k != "source_files_sha256"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
