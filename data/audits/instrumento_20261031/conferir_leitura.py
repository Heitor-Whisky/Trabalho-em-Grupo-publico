"""Gabarito da camada de leitura contra o painel v17. Os valores têm de ser os do painel, e nenhuma resposta com as_of pode conter o que ainda não se sabia.

Executar da raiz: python data/audits/instrumento_20261031/conferir_leitura.py
1. fidelidade: cross_section por data de referência, todas as colunas numéricas, todas as datas de fim de trimestre; series em 40 companhias sorteadas;
2. look-ahead, por ORÁCULO INDEPENDENTE: para cada célula devolvida, a data de entrega dos documentos que a compõem, lida da linhagem e de documents_v16, e a knowledge_date lida direto do painel. Nada usa
   known_from nem a tabela de conhecimento que a leitura usa, porque a versão anterior deste teste conferia o filtro contra ele mesmo e não falhava com a guarda desligada;
3. controle negativo, um para cada guarda: com o filtro do demonstrativo desligado e com o da célula desligado, a conferência tem de reprovar. Se algum passar, ela não vale, e o script falha. As datas incluem
   as de maior número de células conhecidas depois do demonstrativo, sem as quais o controle da célula não mediria nada;
4. ticker_at em 2026-06-30; 5. razões recalculadas contra colunas do painel, em 2023-12-31.
Saída: conferencia_leitura.json. Falha com qualquer diferença, vazamento ou controle negativo que passe.
"""
import json
import random
from pathlib import Path

import polars as pl

from marketdata.fundamentals import Fundamentals
from marketdata.fundamentals.reader import SHEET

O = Path(__file__).resolve().parent
SEED = 20261031
DATES = ["2012-06-30", "2014-12-31", "2016-06-30", "2018-12-31", "2019-11-12", "2020-06-30", "2021-05-12", "2022-12-31", "2024-06-30", "2026-03-31"]
DERIVED = {"ebitda_margin": "ebitda_ttm / revenue_ttm", "ebit_margin_ttm": "ebit_ttm / revenue_ttm", "net_margin_ttm": "net_income_total_ttm / revenue_ttm", "net_debt_ebitda": "net_debt_identified / pos(ebitda_ttm)",
           "roa_ttm": "net_income_total_ttm / assets_average", "cfo_assets_ttm": "cfo_ttm / assets_average"}
ORACLE_VARIABLES = [v for v in SHEET if v != "net_debt_ebitda"] + ["equity_controlling", "equity_controlling_average", "equity_noncontrolling_gate", "dda_dfc_candidate_ttm", "ebit_quarter", "net_income_owners_ttm",
                                                                    "cfo_quarter", "capex_ttm", "equity_controlling_prior_year_at_current_cutoff", "ebit_ttm_yoy_panel"]
KEY = ["company_id", "reference_date", "variable"]
DOCUMENTS = "data/audits/v16_20261028/documents_v16.parquet"


def oracle(f):
    """The latest delivery date of each cell's documents, and its statement date, without the reader's tables."""
    panel = pl.read_parquet(f.release.path("panel"), columns=["company_id", "reference_date", "knowledge_date"]).with_columns(pl.col("reference_date").str.slice(0, 10), pl.col("knowledge_date").str.slice(0, 10))
    filed = pl.read_parquet(DOCUMENTS, columns=["document_key", "filing_date"]).with_columns(pl.col("filing_date").str.slice(0, 10))
    cells = (pl.scan_parquet(f.release.path("lineage")).filter(pl.col("variable").is_in(ORACLE_VARIABLES) & pl.col("value").is_not_null()).select(*KEY, "component_documents")
             .with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10)).collect())
    latest = cells.explode("component_documents").rename({"component_documents": "document_key"}).join(filed, on="document_key", how="left").group_by(KEY).agg(pl.col("filing_date").max().alias("documents_filed"))
    return panel, latest


def leaks(f, panel, latest, dates):
    """Cells returned under as_of whose statement or documents came after the date, over every company, by an oracle the reader does not use."""
    total, found = 0, []
    plain = [v for v in ORACLE_VARIABLES if v in f.schema]
    for date in dates:
        cut = f.cross_section(plain, as_of=date).data
        long = cut.select("company_id", "reference_date", *plain).unpivot(on=plain, index=["company_id", "reference_date"], variable_name="variable", value_name="value").filter(pl.col("value").is_not_null())
        total += long.height
        joined = long.join(panel, on=["company_id", "reference_date"], how="left").join(latest, on=KEY, how="left")
        bad = joined.filter((pl.col("knowledge_date") > date) | (pl.col("documents_filed") > date))
        if bad.height:
            found.append({"data": date, "celulas": bad.height, "exemplo": bad.select(*KEY, "knowledge_date", "documents_filed").row(0)})
    return total, found


class CellGuardOff(Fundamentals):
    """The reader with the cell guard off: statements still count from their date, but a cell known later is served with them."""

    def _hide_unknown(self, rows, columns, as_of):
        return rows


class StatementGuardOff(Fundamentals):
    """The reader with the statement guard off: every statement of the panel counts as known on the date."""

    def _panel(self):
        return super()._panel().with_columns(pl.lit("1900-01-01").alias("knowledge_date"))


def hardest_dates(f, count=8):
    """Dates with the most cells known after their statement: a control over dates without them would measure nothing."""
    late = f.knowledge.filter(pl.col("variable").is_in(ORACLE_VARIABLES)).join(pl.read_parquet(f.release.path("panel"), columns=["company_id", "reference_date", "knowledge_date"]).with_columns(pl.col("reference_date").str.slice(0, 10), pl.col("knowledge_date").str.slice(0, 10)), on=["company_id", "reference_date"])
    days = []
    for row in late.iter_rows(named=True):
        days.append(row["known_from"][:8] + "01" if row["known_from"][:7] > row["knowledge_date"][:7] else row["knowledge_date"])
    counted = pl.DataFrame({"dia": days}).group_by("dia").len().sort("len", "dia", descending=True).head(count)
    return counted["dia"].to_list()


def main():
    f = Fundamentals()
    panel = pl.read_parquet(f.release.path("panel"))
    numeric = [c for c, t in panel.schema.items() if t.is_numeric() and f.classes.get(c) != "chave"]
    cells, bad = 0, []
    quarters = [d for d in panel["reference_date"].unique().sort().to_list() if d[5:10] in ("03-31", "06-30", "09-30", "12-31")]
    for date in quarters:
        got = f.cross_section(numeric, reference=date).data.sort("company_id").select(numeric)
        want = panel.filter(pl.col("reference_date") == date).sort("company_id").select(numeric)
        if got.height != want.height:
            bad.append(("linhas", date, got.height, want.height))
            continue
        for c in numeric:
            cells += got.height
            if not got[c].equals(want[c], null_equal=True):
                bad.append(("corte", date, c))
    companies = sorted(panel["company_id"].unique().to_list())
    random.Random(SEED).shuffle(companies)
    names = [n for n in SHEET if n in panel.columns]
    for company in companies[:40]:
        got = f.series(company, names).data.filter(pl.col("value").is_not_null()).select("reference_date", "variable", "value").sort("reference_date", "variable")
        want = (panel.filter(pl.col("company_id") == company).select("reference_date", *[pl.col(n).cast(pl.Float64) for n in names]).unpivot(index="reference_date", variable_name="variable", value_name="value")
                .filter(pl.col("value").is_not_null()).sort("reference_date", "variable"))
        cells += got.height
        if not got.equals(want):
            bad.append(("serie", company))
    panel_dates, latest = oracle(f)
    dates = sorted(set(DATES) | set(hardest_dates(f)))
    checked, leaked = leaks(f, panel_dates, latest, dates)
    _, cell_control = leaks(CellGuardOff(), panel_dates, latest, dates)
    _, statement_control = leaks(StatementGuardOff(), panel_dates, latest, dates)
    recomputed = {}
    for name, expression in DERIVED.items():
        got = f.cross_section([expression, name], reference="2023-12-31").data
        both = got.filter(pl.col(expression).is_not_null() & pl.col(name).is_not_null())
        recomputed[name] = {"linhas": both.height, "iguais": both.filter((pl.col(expression) - pl.col(name)).abs() <= 1e-9 * (1 + pl.col(name).abs())).height,
                            "so_derivado": got.filter(pl.col(expression).is_not_null() & pl.col(name).is_null()).height, "so_painel": got.filter(pl.col(expression).is_null() & pl.col(name).is_not_null()).height}
    last = panel.filter(pl.col("reference_date") == "2026-06-30")["company_id"].to_list()
    with_ticker = sum(1 for c in last if f.instruments.ticker_at(c, "2026-06-30"))
    result = {"datas": len(quarters), "colunas_numericas": len(numeric), "celulas_conferidas": cells, "diferencas": len(bad), "exemplos": bad[:10],
              "oraculo": {"celulas_com_as_of": checked, "datas": dates, "variaveis": len(ORACLE_VARIABLES), "vazamentos": leaked},
              "controle_guarda_da_celula": {"datas_que_reprovaram": len(cell_control), "celulas": sum(x["celulas"] for x in cell_control), "exemplo": cell_control[0] if cell_control else None},
              "controle_guarda_do_demonstrativo": {"datas_que_reprovaram": len(statement_control), "celulas": sum(x["celulas"] for x in statement_control)},
              "ticker_em_2026_06_30": {"com_ticker": with_ticker, "companhias": len(last)}, "derivados_contra_o_painel": recomputed,
              "tudo_ok": not bad and not leaked and bool(cell_control) and bool(statement_control)}
    (O / "conferencia_leitura.json").write_text(json.dumps(result, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps(result, ensure_ascii=False, default=str))
    if not result["tudo_ok"]:
        raise SystemExit("a leitura difere do painel, vazou informação futura, ou o controle negativo não reprovou")


if __name__ == "__main__":
    main()
