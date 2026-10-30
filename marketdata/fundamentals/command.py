"""The `consulta` command: the read layer from the terminal, in the same words as the Python API.

    python -m marketdata consulta valor PETR4 roe_total_ttm --as-of 2024-06-30
    python -m marketdata consulta serie VALE3 revenue_ttm ebitda_margin --inicio 2020-01-01
    python -m marketdata consulta corte roe_total_ttm "ebit_ttm / assets" --as-of 2024-06-30 --max-idade 200 --saida corte.csv
    python -m marketdata consulta ficha WEGE3
    python -m marketdata consulta origem PETR4 2023-12-31 revenue_ttm
    python -m marketdata consulta dicionario divida liquida ebitda
"""
import json
from dataclasses import asdict
from pathlib import Path

import polars as pl

from marketdata.fundamentals.reader import Fundamentals

KINDS = ("valor", "serie", "corte", "ficha", "origem", "dicionario")


def add_arguments(parser):
    parser.add_argument("tipo", choices=KINDS)
    parser.add_argument("termos", nargs="+", help="empresa e variáveis, conforme o tipo")
    parser.add_argument("--release", default="v17", help="v17 (âncora) ou latest")
    parser.add_argument("--as-of", dest="as_of", help="só o que era conhecido nesta data")
    parser.add_argument("--referencia", help="data de referência do demonstrativo")
    parser.add_argument("--inicio")
    parser.add_argument("--fim")
    parser.add_argument("--max-idade", dest="max_idade", type=int, help="no corte, descarta demonstrativos mais velhos que isso, em dias")
    parser.add_argument("--saida", type=Path, help="grava CSV em vez de imprimir")


def _table(frame: pl.DataFrame, output) -> None:
    if output:
        output.parent.mkdir(parents=True, exist_ok=True)
        frame.write_csv(output)
        print(json.dumps({"linhas": frame.height, "saida": str(output)}, ensure_ascii=False))
        return
    with pl.Config(tbl_rows=60, tbl_cols=14, tbl_width_chars=170, fmt_str_lengths=44, tbl_formatting="ASCII_MARKDOWN"):
        print(frame)


def run(args) -> None:
    f = Fundamentals(args.release)
    terms = args.termos
    if args.tipo == "valor":
        print(json.dumps(asdict(f.value(terms[0], terms[1], reference=args.referencia, as_of=args.as_of)), ensure_ascii=False, indent=1, default=str))
    elif args.tipo == "serie":
        _table(f.series(terms[0], terms[1:], start=args.inicio, end=args.fim, as_of=args.as_of).data, args.saida)
    elif args.tipo == "corte":
        _table(f.cross_section(terms, reference=args.referencia, as_of=args.as_of, max_age_days=args.max_idade).data, args.saida)
    elif args.tipo == "ficha":
        sheet = f.company_sheet(terms[0], as_of=args.as_of)
        print(json.dumps({"identidade": sheet.identity, "cobertura": sheet.coverage, "release": sheet.release, "as_of": sheet.as_of}, ensure_ascii=False, indent=1))
        _table(sheet.indicators, args.saida)
    elif args.tipo == "origem":
        _table(f.provenance(terms[0], terms[1], terms[2]).data, args.saida)
    else:
        _table(f.search_dictionary(" ".join(terms)).data, args.saida)
