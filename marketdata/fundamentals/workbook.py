"""Excel workbooks from the read layer: a company sheet and a screening cut.

The ratios of the company sheet are live formulas over the columns next to them, so a reader can see and change the arithmetic; the numbers come from Fundamentals, with the as_of rule. Formulas use IF to
leave a ratio blank over a base that is not positive, the same rule as pos() in the catalog. A blank cell is empty in the release or not known at the date, never zero.
"""
import io
from typing import Optional

import polars as pl
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill
from openpyxl.utils import get_column_letter

from marketdata.fundamentals.reader import Fundamentals

RAW = {"revenue_ttm": "Receita TTM", "ebit_ttm": "EBIT TTM", "dda_dva_ttm": "D&A da DVA TTM", "net_income_total_ttm": "Lucro líquido TTM", "cfo_ttm": "FCO TTM", "assets": "Ativo", "assets_average": "Ativo médio", "equity_total": "PL",
       "equity_total_average": "PL médio", "financial_debt_identified": "Dívida financeira", "cash": "Caixa", "net_debt_identified": "Dívida líquida"}
RATIOS = {"Margem EBIT": ("ebit_ttm", "revenue_ttm"), "Margem líquida": ("net_income_total_ttm", "revenue_ttm"), "ROA": ("net_income_total_ttm", "assets_average"), "ROE": ("net_income_total_ttm", "equity_total_average"),
          "Dívida/ativo": ("financial_debt_identified", "assets"), "FCO/receita": ("cfo_ttm", "revenue_ttm")}
HEADER = Font(bold=True, color="FFFFFF")
FILL = PatternFill("solid", fgColor="1F4E78")
MONEY, RATE = "#,##0", "0.0%"
WIDTH = 15


def _header(sheet, row: int, labels: list) -> None:
    for column, label in enumerate(labels, 1):
        cell = sheet.cell(row, column, label)
        cell.font, cell.fill = HEADER, FILL
        sheet.column_dimensions[get_column_letter(column)].width = WIDTH


def _notes(book: Workbook, lines: list) -> None:
    sheet = book.create_sheet("Como ler")
    sheet.column_dimensions["A"].width = 120
    for row, line in enumerate(lines, 1):
        sheet.cell(row, 1, line)


def _bytes(book: Workbook) -> bytes:
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


def _ratio(numerator: str, denominator: str) -> str:
    return f'=IF(AND(ISNUMBER({numerator}),ISNUMBER({denominator})),IF({denominator}>0,{numerator}/{denominator},""),"")'


def company_workbook(f: Fundamentals, company: str, as_of: Optional[str] = None) -> bytes:
    sheet_data = f.company_sheet(company, as_of=as_of)
    cid, identity = sheet_data.identity["company_id"], sheet_data.identity
    long = f.series(cid, list(RAW), as_of=as_of).data
    wide = long.pivot(on="variable", index="reference_date", values="value").sort("reference_date")
    wide = wide.with_columns(pl.lit(None, pl.Float64).alias(c) for c in RAW if c not in wide.columns).select("reference_date", *RAW)

    book = Workbook()
    summary = book.active
    summary.title = "Ficha"
    rows = [("Companhia", identity["current_name"]), ("company_id", cid), ("CVM", identity["cvm"]), ("CNPJ", identity["cnpj"]), ("Setor de hoje", identity["current_sector"]), ("Símbolos na data", ", ".join(identity["tickers"])),
            ("Release", sheet_data.release), ("Conhecido até", as_of or "fim do release"), ("Demonstrativos", sheet_data.coverage["references"]), ("Primeiro", sheet_data.coverage["first"]), ("Último", sheet_data.coverage["last"])]
    summary.column_dimensions["A"].width, summary.column_dimensions["B"].width = 22, 60
    for row, (label, value) in enumerate(rows, 1):
        summary.cell(row, 1, label).font = Font(bold=True)
        summary.cell(row, 2, value)

    series = book.create_sheet("Série")
    labels = ["Referência", *RAW.values(), *RATIOS]
    _header(series, 1, labels)
    letters = {name: get_column_letter(position) for position, name in enumerate(RAW, 2)}
    for row, values in enumerate(wide.iter_rows(named=True), 2):
        series.cell(row, 1, values["reference_date"])
        for column, name in enumerate(RAW, 2):
            cell = series.cell(row, column, values[name])
            cell.number_format = MONEY
        for column, (top, bottom) in enumerate(RATIOS.values(), 2 + len(RAW)):
            cell = series.cell(row, column, _ratio(f"{letters[top]}{row}", f"{letters[bottom]}{row}"))
            cell.number_format = RATE
    series.freeze_panes = "B2"

    origin = book.create_sheet("Origem")
    _header(origin, 1, ["Referência", "Variável", "Valor", "Conhecido em", "Documento", "Rota"])
    origin.column_dimensions["E"].width = 42
    ordered = long.sort("reference_date", "variable", descending=[True, False])
    for row, r in enumerate(ordered.iter_rows(named=True), 2):
        for column, key in enumerate(("reference_date", "variable", "value", "known_from", "observation_document", "route"), 1):
            origin.cell(row, column, r[key])
    _notes(book, ["Valores em reais, do painel v17, primeiro divulgado. Série: as razões são fórmulas sobre as colunas ao lado; pode alterá-las.",
                  "Célula vazia: vazia no release ou ainda não conhecida na data. Não é zero.", "Razão vazia: falta operando ou a base não é positiva.",
                  "O FCO aqui é o do painel, antes da regra de três níveis da v17, que muda 32 linhas da base.", "Origem: documento e data de cada número. Para a linhagem completa, use `python -m marketdata consulta origem`."])
    return _bytes(book)


def screen_workbook(frame: pl.DataFrame, note: str, release: str) -> bytes:
    """A cut with a live median of each numeric column in the first row under the header."""
    book = Workbook()
    sheet = book.active
    sheet.title = "Corte"
    columns = frame.columns
    _header(sheet, 1, columns)
    last = frame.height + 2
    sheet.cell(2, 1, "Mediana").font = Font(bold=True)
    numeric = [c for c in columns if frame.schema[c].is_numeric()]
    for position, column in enumerate(columns, 1):
        if column in numeric:
            letter = get_column_letter(position)
            sheet.cell(2, position, f'=IF(COUNT({letter}3:{letter}{last})>0,MEDIAN({letter}3:{letter}{last}),"")').font = Font(bold=True)
    for row, values in enumerate(frame.iter_rows(), 3):
        for position, value in enumerate(values, 1):
            sheet.cell(row, position, value)
    sheet.freeze_panes = "A3"
    _notes(book, [f"Release {release}. {note}", "A segunda linha traz a mediana de cada coluna, em fórmula: muda se você filtrar ou editar os dados.",
                  "Nome e setor são os de hoje, não os da data. Célula vazia não é zero."])
    return _bytes(book)
