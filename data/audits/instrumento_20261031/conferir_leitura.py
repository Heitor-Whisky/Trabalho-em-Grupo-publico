"""Gabarito da camada de leitura contra o painel v17: os valores que ela devolve são os do painel, célula a célula.

Executar da raiz: python data/audits/instrumento_20261031/conferir_leitura.py
1. cross_section por data de referência: todas as colunas numéricas do dicionário, todas as datas de fim de trimestre;
2. series: 40 companhias sorteadas, com as variáveis do conjunto de ficha;
3. as_of: nenhuma linha devolvida tem known_from depois da data, em 8 datas;
4. ticker_at em 2026-06-30: quantas companhias têm ticker;
5. indicadores derivados recalculam colunas que o painel já tem, em 2023-12-31. Diferença aqui é informativa: o painel pode restringir uma célula que a razão simples calcula.
Saída: conferencia_leitura.json. Falha com qualquer diferença.
"""
import json
import random
from pathlib import Path

import polars as pl

from marketdata.fundamentals import Fundamentals
from marketdata.fundamentals.reader import SHEET

O = Path(__file__).resolve().parent
SEED = 20261031
DERIVED = {"ebitda_margin": "ebitda_ttm / revenue_ttm", "ebit_margin_ttm": "ebit_ttm / revenue_ttm", "net_margin_ttm": "net_income_total_ttm / revenue_ttm", "net_debt_ebitda": "net_debt_identified / ebitda_ttm",
           "roa_ttm": "net_income_total_ttm / assets_average", "cfo_assets_ttm": "cfo_ttm / assets_average"}


def main():
    f = Fundamentals()
    panel = pl.read_parquet(f.release.path("panel"))
    numeric = [c for c, t in panel.schema.items() if t.is_numeric()]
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
    dates = ["2012-06-30", "2014-12-31", "2016-06-30", "2018-12-31", "2020-06-30", "2022-12-31", "2024-06-30", "2026-03-31"]
    late = 0
    for date in dates:
        for company in companies[:15]:
            rows = f.series(company, names, as_of=date).data
            late += rows.filter(pl.col("known_from") > date).height
    recomputed = {}
    for name, expression in DERIVED.items():
        got = f.cross_section([expression, name], reference="2023-12-31").data
        both = got.filter(pl.col(expression).is_not_null() & pl.col(name).is_not_null())
        recomputed[name] = {"linhas": both.height, "iguais": both.filter((pl.col(expression) - pl.col(name)).abs() <= 1e-9 * (1 + pl.col(name).abs())).height,
                            "so_derivado": got.filter(pl.col(expression).is_not_null() & pl.col(name).is_null()).height, "so_painel": got.filter(pl.col(expression).is_null() & pl.col(name).is_not_null()).height}
    last = panel.filter(pl.col("reference_date") == "2026-06-30")["company_id"].to_list()
    with_ticker = sum(1 for c in last if f.instruments.ticker_at(c, "2026-06-30"))
    result = {"datas": len(quarters), "colunas_numericas": len(numeric), "celulas_conferidas": cells, "diferencas": len(bad), "exemplos": bad[:10], "linhas_com_informacao_futura": late,
              "ticker_em_2026_06_30": {"com_ticker": with_ticker, "companhias": len(last)}, "derivados_contra_o_painel": recomputed, "tudo_ok": not bad and late == 0}
    (O / "conferencia_leitura.json").write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps(result, ensure_ascii=False))
    if not result["tudo_ok"]:
        raise SystemExit("a leitura difere do painel")


if __name__ == "__main__":
    main()
