"""COTAHIST 2010-2026, mercado à vista (TPMERC 010), todos os papéis: cache local da revisão v11.

Executar da raiz: python data/research/cotahist_vista_v11_20261004/extrair.py
Lê as mesmas ZIPs anuais oficiais das extrações anteriores (data/raw/b3/cotahist e data/research/round3/raw; o sha256
de cada uma é conferido contra data/research/cotahist_b3_20261002/manifest.json). Ao contrário das extrações v8 e
das recuperadas, não filtra tickers nem BDI: serve às validações da v11 (ativos distribuídos em cisões, direitos de
subscrição, sucessores, companhias novas). Preços sem ajuste, como vieram do arquivo, com número da linha e sha256.
Saídas: anos/COTAHIST_VISTA_<ano>.parquet e manifest.json. O corte de dados é o mesmo da v9 (ZIP 2026 de 02/10/2026).
"""
import io
import json
import zipfile
from itertools import islice
from pathlib import Path

import polars as pl

from marketdata.sources.b3.cotahist import CotahistParser
from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
FOLDERS = [ROOT / "data/raw/b3/cotahist", ROOT / "data/research/round3/raw"]
REFERENCE = json.loads((ROOT / "data/research/cotahist_b3_20261002/manifest.json").read_text("utf8"))


def main():
    (O / "anos").mkdir(exist_ok=True)
    known = {Path(k).name: v for k, v in (REFERENCE.get("source_files_sha256") or REFERENCE.get("files") or {}).items()}
    parser, files, rows = CotahistParser(), {}, {}
    for year in range(2010, 2027):
        source = next(f / f"COTAHIST_A{year}.ZIP" for f in FOLDERS if (f / f"COTAHIST_A{year}.ZIP").exists())
        digest = compute_file_sha256(source)
        if known and source.name in known and known[source.name] != digest:
            raise SystemExit(f"{source.name}: sha256 diferente da extração de 02/10/2026")
        files[str(source.relative_to(ROOT))] = digest
        target = O / "anos" / f"COTAHIST_VISTA_{year}.parquet"
        if not target.exists():
            parts, offset = [], 0
            with zipfile.ZipFile(source) as archive:
                (name,) = [n for n in archive.namelist() if n.lower().endswith(".txt")]
                with io.TextIOWrapper(archive.open(name), encoding="latin1") as stream:
                    while lines := list(islice(stream, 100_000)):
                        frame = parser.parse_lines(lines, market_types={"010"}, source_file=source.name)
                        if not frame.is_empty():
                            parts.append(frame.with_columns((pl.col("source_line") + offset).alias("source_line"))
                                         .drop("ingestion_timestamp"))
                        offset += len(lines)
            pl.concat(parts).with_columns(pl.lit(digest).alias("source_sha256")).write_parquet(target, compression="zstd")
        rows[year] = pl.scan_parquet(target).select(pl.len()).collect().item()
        print(year, rows[year], flush=True)
    manifest = {"market_type_code": "010", "tickers": "todos", "source_files_sha256": files, "rows_by_year": rows,
                "outputs_sha256": {p.name: compute_file_sha256(p) for p in sorted((O / "anos").glob("*.parquet"))},
                "code_sha256": compute_file_sha256(Path(__file__))}
    (O / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf8")


if __name__ == "__main__":
    main()
