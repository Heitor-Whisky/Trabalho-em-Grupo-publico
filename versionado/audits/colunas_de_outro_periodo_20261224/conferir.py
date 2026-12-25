"""Confere se alguma coluna da DRE traz os números de outro período e ainda não foi lida (bloqueio B13 da fase F).

    python versionado/audits/colunas_de_outro_periodo_20261224/conferir.py --linhas "PASTA/accounting_released/*.parquet"

Lê as linhas liberadas (todas as versões de todos os documentos), chama ``marketdata.live.coluna_de_outro_periodo.suspects`` e tira o que já está em
colunas_lidas.csv. Sai com 1 quando sobra coluna desmentida sem leitura; a ``sem_prova`` só aparece no aviso. ``--saida`` grava as que sobram.
"""
import argparse
import glob
import sys
from pathlib import Path

import polars as pl

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[2]))
from marketdata.live.coluna_de_outro_periodo import ACCOUNTS, COLUMNS, suspects  # noqa: E402

KEY = ["document_id", "consolidated", "start_date", "end_date"]


def released(pattern: str) -> pl.DataFrame:
    files = sorted(glob.glob(pattern))
    if not files:
        raise SystemExit(f"nenhum arquivo em {pattern}")
    parts = [pl.scan_parquet(f).select(COLUMNS).filter((pl.col("statement_type") == "DRE") & pl.col("account_code").is_in(ACCOUNTS))
             .with_columns(pl.col("analytic_value").cast(pl.Float64), *[pl.col(c).cast(pl.String) for c in ("document_id", "start_date", "end_date", "filing_date")])
             .collect() for f in files]
    return pl.concat(parts, how="vertical_relaxed").unique()


def unread(found: pl.DataFrame) -> pl.DataFrame:
    read = pl.read_csv(HERE / "colunas_lidas.csv", schema_overrides={"document_id": pl.String, "consolidated": pl.Boolean, "start_date": pl.String, "end_date": pl.String})
    return found.join(read.select(KEY).unique(), on=KEY, how="anti")


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--linhas", required=True, help="padrão dos parquets de linhas liberadas")
    parser.add_argument("--saida", type=Path)
    args = parser.parse_args(argv)
    found = suspects(released(args.linhas))
    left = unread(found)
    refuted = left.filter(pl.col("causa") != "sem_prova")
    print(f"{len(found)} colunas suspeitas; sem leitura: {len(refuted)} desmentidas e {len(left) - len(refuted)} sem prova")
    for r in pl.concat([refuted, left.filter(pl.col("causa") == "sem_prova")]).head(20).iter_rows(named=True):
        print(f"  {r['company_id']} {r['document_id']} {r['start_date']} a {r['end_date']}: {r['causa']} {r['desmentida_por'] or ''}")
    if args.saida:
        left.write_csv(args.saida)
    return 1 if len(refuted) else 0


if __name__ == "__main__":
    raise SystemExit(main())
