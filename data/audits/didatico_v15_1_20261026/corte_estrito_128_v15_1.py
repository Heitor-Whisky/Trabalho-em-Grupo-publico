"""As 128 observações (87 companhias) do corte temporal dos sinais de mercado da auditoria independente da v15, na base v15.1.

Executar da raiz, depois da cadeia da base v15.1: python data/audits/didatico_v15_1_20261026/corte_estrito_128_v15_1.py
A auditoria desligou known_at_rolled_exit numa cópia de cálculo (sinais_efeito_corte_temporal.csv: valor oficial da v15 e valor com o
corte estrito, por célula). A v15.1 desliga a opção na formação (corte estrito: a janela de correção só entra quando sai até a data de
formação). Este script confere, célula a célula, a base v15.1 contra o valor com o corte estrito da auditoria e conta, nas 128 linhas,
quantas ficam na base e em cada conjunto (nenhuma é excluída: o indicador de mercado é recalculado; a linha sai do conjunto de mercado
só quando o indicador recalculado fica ausente).
Saídas nesta pasta: corte_estrito_128_v15_1.csv (por célula) e corte_estrito_128_v15_1.json.
"""
import json
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
EFFECT = ROOT / "data/audits/auditoria_independente_v15_20261026/sinais_efeito_corte_temporal.csv"
BASE = {"v15": ROOT / "data/exports/mestrado_didatico_v15_20261025/base_principal.parquet",
        "v15_1": ROOT / "data/exports/mestrado_didatico_v15_1_20261026/base_principal.parquet"}
FK = ["company_id", "formation_date"]
SETS = ["complete_basico", "complete_ampliado", "complete_mercado"]


def same(a, b):
    if a is None or b is None:
        return a is None and b is None
    return abs(a - b) <= 1e-9 * (1 + abs(a))


def main():
    e = pl.read_csv(EFFECT, infer_schema_length=0).with_columns(pl.col("formation_date").str.slice(0, 10),
                                                                pl.col("oficial").cast(pl.Float64), pl.col("comparado").cast(pl.Float64))
    cols = sorted(e["coluna"].unique().to_list())
    keys = e.select(FK).unique()
    long = []
    for v, p in BASE.items():
        b = pl.read_parquet(p).with_columns(pl.col("formation_date").cast(pl.String).str.slice(0, 10)).join(keys, on=FK, how="semi")
        b = b.select(*FK, *[pl.col(c).cast(pl.Float64) for c in cols], *SETS)
        long.append(b.unpivot(index=FK + SETS, on=cols, variable_name="coluna", value_name=v).rename({s: f"{s}_{v}" for s in SETS}))
    cells = e.join(long[0], on=FK + ["coluna"], how="left").join(long[1], on=FK + ["coluna"], how="left")
    cells = cells.with_columns(pl.struct("v15", "oficial").map_elements(lambda r: same(r["v15"], r["oficial"]), return_dtype=pl.Boolean).alias("v15_igual_oficial"),
                               pl.struct("v15_1", "comparado").map_elements(lambda r: same(r["v15_1"], r["comparado"]), return_dtype=pl.Boolean).alias("v15_1_igual_corte_estrito"))
    cells.sort(FK + ["coluna"]).write_csv(O / "corte_estrito_128_v15_1.csv")
    rows = cells.select(FK + [f"{s}_{v}" for s in SETS for v in BASE]).unique()
    res = {"linhas": rows.height, "companhias": rows["company_id"].n_unique(), "celulas": cells.height,
           "celulas_por_coluna": dict(sorted(cells["coluna"].value_counts().iter_rows())),
           "v15_igual_ao_oficial_da_auditoria": int(cells["v15_igual_oficial"].sum()),
           "v15_1_igual_ao_corte_estrito_da_auditoria": int(cells["v15_1_igual_corte_estrito"].sum()),
           "v15_1_divergentes": cells.filter(~pl.col("v15_1_igual_corte_estrito")).select(*FK, "coluna", "comparado", "v15_1").rows(),
           "nas_bases": {v: int(rows[f"complete_basico_{v}"].fill_null(False).sum()) for v in BASE},
           "por_conjunto": {s: {v: int(rows[f"{s}_{v}"].fill_null(False).sum()) for v in BASE} for s in SETS},
           "valor_que_fica_ausente": {c: cells.filter((pl.col("coluna") == c) & pl.col("v15").is_not_null() & pl.col("v15_1").is_null()).height for c in cols},
           "valor_que_passa_a_existir": {c: cells.filter((pl.col("coluna") == c) & pl.col("v15").is_null() & pl.col("v15_1").is_not_null()).height for c in cols}}
    (O / "corte_estrito_128_v15_1.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps(res, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
