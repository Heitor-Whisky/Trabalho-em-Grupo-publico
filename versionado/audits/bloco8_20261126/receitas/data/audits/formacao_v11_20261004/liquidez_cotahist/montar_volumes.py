"""Volumes da B3 por candidato para a liquidez da formação v11 (tema E14, regra recomendada; inputs.liquidity_volumes).

Executar da raiz: python data/audits/formacao_v11_20261004/liquidez_cotahist/montar_volumes.py
Regra (E14, verificada na medição contra a v9: data/audits/revisao_v11_20261004/evidencias/E14_cotahist_vs_yahoo): a presença e o
volume médio da liquidez passam a vir da COTAHIST, não do volume do Yahoo, com a política de BDI v2 para todas as companhias
(02, 05, 06, 07, 08 e 58). O preço, as pontas do retorno e o negócio nas pontas continuam os da fonte de preço (Yahoo ou série B3).
- candidatos: data/audits/formacao_v11_20261004/candidatos/candidatos_formacao_v11.csv (linhagens com predecessor_ticker);
- pregões: COTAHIST à vista da v11 (data/research/cotahist_vista_v11_20261004), mercado 010, BDI v2, uma linha por código e pregão
  (a primeira do arquivo), até o corte de 01/10/2026; cada símbolo usa os pregões do código antigo até o primeiro do novo, como
  series_bars das séries B3;
- antecessor só para a liquidez: VLID3.SA <- ABNB3 (renomeação da Valid, ex-American Banknote, BR_CVM_020028, em 10/11/2010; pregões
  consecutivos; o candidato não tem predecessor porque a aba começa em 2011, mas a liquidez das formações de 2011 lê 2010). A junção é
  conferida aqui (|ln do fechamento| <= 0,105, o maior salto de renomeação das séries B3).
Saída: volumes_liquidez_v11.parquet (provider_symbol, date, financial_volume em R$, quantity, trades, source_ticker, bdi_code) e
manifest.json.
"""
import json
import math
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
CANDIDATES = ROOT / "data/audits/formacao_v11_20261004/candidatos/candidatos_formacao_v11.csv"
VISTA = ROOT / "data/research/cotahist_vista_v11_20261004/anos"
CUTOFF = "2026-10-01"
BDI_V2 = ["02", "05", "06", "07", "08", "58"]
EXTRA_PREDECESSOR = {"VLID3.SA": "ABNB3"}
RENAME_JUMP = 0.105


def main():
    c = pl.read_csv(CANDIDATES, infer_schema_length=0)
    lin = c.select("company_id", "ticker", "provider_symbol", "predecessor_ticker").unique()
    if lin["provider_symbol"].is_duplicated().any():
        raise ValueError("símbolo com mais de uma linhagem")
    for symbol, old in EXTRA_PREDECESSOR.items():
        row = lin.filter(pl.col("provider_symbol") == symbol)
        if row.height != 1 or row["predecessor_ticker"][0]:
            raise ValueError(f"{symbol}: antecessor extra só para candidato sem linhagem")
    lin = lin.with_columns(pl.col("provider_symbol").replace_strict(EXTRA_PREDECESSOR, default=None).fill_null(pl.col("predecessor_ticker"))
                           .alias("predecessor_ticker"))
    tickers = sorted(set(lin["ticker"]) | {t for p in lin["predecessor_ticker"].drop_nulls() for t in p.split(">")})
    q = (pl.scan_parquet(VISTA / "*.parquet")
         .filter(pl.col("ticker").is_in(tickers) & (pl.col("market_type_code") == "010") & pl.col("bdi_code").cast(pl.String).is_in(BDI_V2)
                 & (pl.col("date") <= CUTOFF))
         .select("ticker", pl.col("date").str.to_date(), pl.col("bdi_code").cast(pl.String), "source_line", "quantity",
                 pl.col("volume").cast(pl.Float64).alias("financial_volume"), pl.col("trades_count").alias("trades"), "close_per_unit")
         .collect().sort("ticker", "date", "source_line").unique(["ticker", "date"], keep="first", maintain_order=True))
    by_ticker = {k[0]: v for k, v in q.partition_by("ticker", as_dict=True).items()}
    parts, junctions = [], []
    for r in lin.iter_rows(named=True):
        chain = (r["predecessor_ticker"].split(">") if r["predecessor_ticker"] else []) + [r["ticker"]]
        later, previous = None, None
        for source in reversed(chain):
            bars = by_ticker.get(source)
            if bars is None:
                continue
            if later is not None:
                bars = bars.filter(pl.col("date") < later)
            if bars.height:
                if previous is not None:
                    junctions.append(dict(provider_symbol=r["provider_symbol"], de=source, para=previous["ticker"][0], ultimo=str(bars["date"].max()),
                                          primeiro=str(previous["date"].min()),
                                          ln_fechamento=math.log(previous.sort("date")["close_per_unit"][0] / bars.sort("date")["close_per_unit"][-1])))
                later, previous = bars["date"].min(), bars
                parts.append(bars.with_columns(pl.lit(r["provider_symbol"]).alias("provider_symbol"), pl.col("ticker").alias("source_ticker")))
    out = pl.concat(parts).select("provider_symbol", "date", "financial_volume", "quantity", "trades", "source_ticker", "bdi_code").sort("provider_symbol", "date")
    if out.select("provider_symbol", "date").is_duplicated().any():
        raise ValueError("pregão repetido na linhagem")
    extra = [j for j in junctions if j["provider_symbol"] in EXTRA_PREDECESSOR]
    if len(extra) != len(EXTRA_PREDECESSOR) or any(abs(j["ln_fechamento"]) > RENAME_JUMP for j in extra):
        raise ValueError(f"junção do antecessor extra não confere: {extra}")
    target = O / "volumes_liquidez_v11.parquet"
    out.write_parquet(target, compression="zstd")
    manifest = {"cutoff": CUTOFF, "bdi": BDI_V2, "extra_predecessor": EXTRA_PREDECESSOR, "symbols": out["provider_symbol"].n_unique(),
                "candidate_symbols": lin.height, "symbols_without_b3_bars": sorted(set(lin["provider_symbol"]) - set(out["provider_symbol"])),
                "bars": out.height, "bars_bdi58": int(out["bdi_code"].eq("58").sum()), "junctions": junctions,
                "inputs": {str(CANDIDATES.relative_to(ROOT)): compute_file_sha256(CANDIDATES)},
                "output_sha256": compute_file_sha256(target), "code": compute_file_sha256(Path(__file__))}
    (O / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({k: v for k, v in manifest.items() if k not in ("junctions", "inputs")}, ensure_ascii=False, indent=1),
          "| junções:", len(junctions), "| extra:", extra)


if __name__ == "__main__":
    main()
