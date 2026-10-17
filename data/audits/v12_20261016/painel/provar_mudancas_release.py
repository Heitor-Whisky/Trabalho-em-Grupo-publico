"""Prova, pela trilha, das mudanças de colunas do painel que o comparador de painéis largos não vê (fase 4).

Executar da raiz, depois de uma passagem do release-panel v12 (lê data/exports/v12_20261017/mudancas_vs_v11_2.parquet):
    python data/audits/v12_20261016/painel/provar_mudancas_release.py
O comparador v12 × v11.2 (comparar_v12_v11_2.py) compara os painéis largos das rodadas. O release acrescenta colunas montadas na entrega
(rótulo de rota <x>__route_class, lucro dos controladores pelo ICPC 09 e a concordância com ele), que mudam também em companhias sem mudança
de valor no painel largo. Para cada mudança ainda sem causa (fora das colunas de política, que o release documenta por coluna), lê a
trilha da v12 da célula de origem e exige uma marca das causas da v12 (as mesmas regras do piloto, comparar_piloto.cause):
- <x>__route_class: a célula <x> da rodada PIT reintegrada (mesma companhia e data);
- net_income_owners_icpc09_ttm e icpc09_agreement_ttm: net_income_total_ttm da rodada ICPC 09.
Saída: mudancas_release_provadas.csv (companhia, coluna, data, causa) e mudancas_release_provadas.json; falha se alguma ficar sem marca.
O gerador da configuração junta essas causas às de allowed_changes.
"""
import importlib.util
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
V12 = O.parent
spec = importlib.util.spec_from_file_location("p", V12 / "piloto/comparar_piloto.py")
P = importlib.util.module_from_spec(spec)
spec.loader.exec_module(P)
EXPORT = ROOT / "data/exports/v12_20261017"
PREV = ROOT / "data/exports/v11_2_20261005"
KEY = ["company_id", "reference_date"]
TRAIL = ["calculation_warnings", "hypotheses_json", "calculation_json", "component_documents", "canonical_components"]
ICPC = {"net_income_owners_icpc09_ttm": "net_income_total_ttm", "icpc09_agreement_ttm": "net_income_total_ttm",
        "net_income_owners_icpc09_quarter": "net_income_total_quarter", "icpc09_agreement_quarter": "net_income_total_quarter"}


def source(column):
    if column in ICPC:
        return V12 / "icpc09/regeneracao/analytical_long.parquet", ICPC[column]
    if column.endswith("__route_class"):
        return V12 / "pit/reintegrado/analytical_long.parquet", column[: -len("__route_class")]
    return None, None


def main():
    changes = pl.read_parquet(EXPORT / "mudancas_vs_v11_2.parquet").filter(pl.col("causa") == "INESPERADA")
    a, b = pl.read_parquet(PREV / "painel_fundamentos.parquet"), pl.read_parquet(EXPORT / "painel_fundamentos.parquet")
    rows = []
    for column, company in changes.select("coluna", "company_id").iter_rows():
        path, variable = source(column)
        j = (a.select(KEY + [column]).join(b.select(KEY + [column]), on=KEY, suffix="__v12")
             .filter((pl.col("company_id") == company) & ~pl.col(column).cast(pl.String).eq_missing(pl.col(column + "__v12").cast(pl.String))))
        for ref in j["reference_date"].to_list():
            found = []
            if path is not None:
                trail = pl.scan_parquet(path).filter((pl.col("company_id") == company) & (pl.col("reference_date") == ref) & (pl.col("variable") == variable)).select(
                    TRAIL).collect()
                for r in trail.iter_rows(named=True):
                    found += P.cause(r)
            rows.append({"company_id": company, "coluna": column, "reference_date": ref, "origem": variable,
                         "causa": "+".join(sorted(set(found))) or None})
    table = pl.DataFrame(rows, schema={"company_id": pl.String, "coluna": pl.String, "reference_date": pl.String, "origem": pl.String, "causa": pl.String})
    table.write_csv(O / "mudancas_release_provadas.csv")
    missing = table.filter(pl.col("causa").is_null())
    summary = {"mudancas": table.height, "companhias": table["company_id"].n_unique(),
               "por_causa": dict(table.group_by("causa").len().sort("causa").iter_rows()), "sem_marca": missing.to_dicts()}
    (O / "mudancas_release_provadas.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    if missing.height:
        raise SystemExit("mudança do release sem marca na trilha")


if __name__ == "__main__":
    main()
