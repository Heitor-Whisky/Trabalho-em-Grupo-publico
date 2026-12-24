"""Coluna da DRE com os números de outro período (bloqueio B13 da fase F, 24/12/2026).

O mecanismo, em português simples: a DRE do ITR traz quatro colunas (o trimestre e o acumulado do ano, deste exercício e do anterior). Às vezes a
companhia preenche uma delas com os números de outra: na CEG (016616), o ITR 09/2024 repete na coluna de nove meses os números do trimestre (receita de
R$ 1.349 milhões; o ITR 09/2025 traz os nove meses certos, R$ 3.852 milhões). Cada demonstração fecha sozinha, então os controles contábeis não acusam.

Este módulo só acusa, não corrige. Uma coluna é suspeita quando os seus totais (``ACCOUNTS``) são iguais, em milhares, aos de outra janela da mesma
companhia, no mesmo escopo e moeda, e nenhum outro documento confirma esses números para a janela dela. A causa diz o que a desmente:

- ``outro_documento``: outro documento da companhia publica essa janela com outros números;
- ``soma_do_ano``: o acumulado é igual ao trimestre isolado, e o acumulado até o trimestre anterior (no mesmo escopo ou,
  sem ele, no outro) não é zero;
- ``sem_prova``: nada a desmente nem a confirma (pode ser companhia que começou a operar no meio do ano, ou exercício social diferente).

O par sai inteiro: quando a coluna errada copia a certa, a certa também aparece, desmentida pela errada, e a leitura dos documentos decide.

As datas da janela são levadas ao começo e ao fim do trimestre em que caem: a companhia constituída em 10/04 publica o trimestre a partir desse dia. O
trimestre digitado com quatro meses (01/06 a 30/09) conta como trimestre, e uma coluna de um ou dois meses não serve de trimestre na soma do ano.
"""
from collections import defaultdict

import polars as pl

ACCOUNTS = ("3.01", "3.05", "3.07", "3.11")
MIN_NONZERO = 3  # fewer totals than that repeat by chance
TOLERANCE = 0.02  # a restated column still confirms the window
COLUMN = ["company_id", "document_id", "filing_version", "consolidated", "currency", "exercise_order", "start_date", "end_date"]
COLUMNS = [*COLUMN, "statement_type", "account_code", "analytic_value", "filing_date"]
CAUSES = ("outro_documento", "soma_do_ano", "sem_prova")
OUTPUT = {"company_id": pl.String, "document_id": pl.String, "filing_version": pl.Int64, "consolidated": pl.Boolean, "currency": pl.String,
          "exercise_order": pl.String, "start_date": pl.String, "end_date": pl.String, "filing_date": pl.String, "receita_mil": pl.Int64, "lucro_mil": pl.Int64,
          "outra_inicio": pl.String, "outra_fim": pl.String, "outra_documento": pl.String, "causa": pl.String, "desmentida_por": pl.String,
          "receita_no_outro_mil": pl.Int64, "lucro_no_outro_mil": pl.Int64}


def _months(start: str, end: str) -> int:
    return (int(end[:4]) - int(start[:4])) * 12 + int(end[5:7]) - int(start[5:7]) + 1


def _quarters(start: str, end: str) -> tuple:
    """The window as (first quarter, last quarter), each counted from year zero. Four months are a quarter with the start mistyped (01/06 for 01/07)."""
    first, last = (int(day[:4]) * 4 + (int(day[5:7]) - 1) // 3 for day in (start, end))
    return (last if _months(start, end) == 4 else first), last


def _close(a: tuple, b: tuple) -> bool:
    return all(abs(x - y) <= max(2, TOLERANCE * abs(y)) for x, y in zip(a, b))


def suspects(rows: pl.DataFrame) -> pl.DataFrame:
    """One row per suspect column. ``rows``: rows of every version of every document of the companies (``COLUMNS``), only the DRE is read. A column with a
    missing total is not judged."""
    day = [pl.col(c).cast(pl.String).str.slice(0, 10) for c in ("start_date", "end_date", "filing_date")]
    dre = (rows.select(COLUMNS).filter((pl.col("statement_type") == "DRE") & pl.col("account_code").is_in(ACCOUNTS) & pl.col("analytic_value").is_not_null())
           .with_columns(*day, pl.col("document_id").cast(pl.String), pl.col("filing_version").cast(pl.Int64),
                         (pl.col("analytic_value").cast(pl.Float64) / 1000).round(0).cast(pl.Int64).alias("mil"))
           .drop_nulls(["start_date", "end_date"]))
    wide = (dre.group_by(COLUMN).agg(pl.col("filing_date").max(), *[pl.col("mil").filter(pl.col("account_code") == a).first().alias(a) for a in ACCOUNTS])
            .drop_nulls(list(ACCOUNTS)).sort(COLUMN))
    by_window, by_values, columns = defaultdict(list), defaultdict(list), []
    for r in wide.iter_rows(named=True):
        scope, window, values = (r["company_id"], r["consolidated"], r["currency"]), _quarters(r["start_date"], r["end_date"]), tuple(r[a] for a in ACCOUNTS)
        by_window[scope, window].append((r, values))  # an all-zero earlier window also says something, so it stays here
        if sum(v != 0 for v in values) >= MIN_NONZERO:
            by_values[scope, values].append((r, window))
            columns.append((r, scope, window, values))
    out = []
    for r, scope, window, values in columns:
        others = [(o, w) for o, w in by_values[scope, values] if w != window]
        if not others:
            continue
        same_window = [(o, v) for o, v in by_window[scope, window] if o["document_id"] != r["document_id"]]
        if any(_close(v, values) for _, v in same_window):
            continue
        # the other window that counts is the one another document publishes, then the one of this document
        other, other_window = min(others, key=lambda x: (x[0]["document_id"] == r["document_id"], x[0]["filing_date"] or "", x[0]["document_id"]))
        first, last = window
        # a company that only started to publish this scope has the earlier window in the other one
        previous = next((p for c in (scope, (scope[0], not scope[1], scope[2])) if (p := [(o, v) for o, v in by_window[c, (first, last - 1)] if any(v)])), [])
        quarter_repeated = first < last and any(w == (last, last) and _months(o["start_date"], o["end_date"]) >= 3 for o, w in others)
        cause, proof, proof_values = "sem_prova", None, None
        if same_window:
            cause, (proof, proof_values) = "outro_documento", max(same_window, key=lambda x: (x[0]["filing_date"] or "", x[0]["document_id"]))
        elif quarter_repeated and previous:
            cause, (proof, _) = "soma_do_ano", max(previous, key=lambda x: (x[0]["filing_date"] or "", x[0]["document_id"]))
        out.append({k: r[k] for k in [*COLUMN, "filing_date"]}
                   | {"receita_mil": values[0], "lucro_mil": values[3], "outra_inicio": other["start_date"], "outra_fim": other["end_date"],
                      "outra_documento": other["document_id"], "causa": cause, "desmentida_por": proof and proof["document_id"],
                      "receita_no_outro_mil": proof_values and proof_values[0], "lucro_no_outro_mil": proof_values and proof_values[3]})
    return pl.DataFrame(out, schema=OUTPUT, orient="row").sort("company_id", "end_date", "document_id", "start_date")


__all__ = ["ACCOUNTS", "CAUSES", "COLUMNS", "suspects"]
