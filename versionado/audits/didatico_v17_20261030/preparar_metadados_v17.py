"""Linhagem das regressoras da base v17: o procedimento da v15 (data/audits/didatico_v15_20261025/preparar_metadados_v15.py) com a trilha PIT v17 e a trava
contra os metadados da v16.2, aceitando mudança só nas companhias de allowed_changes do release-panel v17, mais a linhagem das variáveis novas.
O procedimento da v15 lê as variáveis das configurações antigas e dos metadados anteriores, e por isso não vê equity_controlling: NEW_VARIABLES entra depois, com
as mesmas colunas e a mesma trava de chave única. Executar da raiz, depois do release-panel v17: python data/audits/didatico_v17_20261030/preparar_metadados_v17.py
Saídas: metadados_v17.parquet, resumo_metadados_v17.json.
"""
import json

import polars as pl

from _v17 import D162, O, PIT, RELEASE, load, rename

M = load("data/audits/didatico_v15_20261025/preparar_metadados_v15.py")
M.O, M.PIT, M.RELEASE = O, PIT, RELEASE
M.PREVIOUS = D162 / "metadados_v16_2.parquet"
NEW_VARIABLES = ["equity_controlling"]
KEY = ["company_id", "reference_date", "variable"]


def add_new_variables():
    meta = pl.read_parquet(O / "metadados_v17.parquet")
    if meta.filter(pl.col("variable").is_in(NEW_VARIABLES)).height:
        raise SystemExit(f"variável nova já está nos metadados: {NEW_VARIABLES}")
    extra = pl.scan_parquet(PIT).filter(pl.col("variable").is_in(NEW_VARIABLES)).select(meta.columns).collect(engine="streaming").cast(meta.schema)
    if extra.is_empty():
        raise SystemExit(f"variáveis sem linhagem PIT: {NEW_VARIABLES}")
    out = pl.concat([meta, extra]).sort(KEY)
    if out.select(KEY).is_duplicated().any():
        raise SystemExit("chave duplicada na linhagem")
    out.write_parquet(O / "metadados_v17.parquet", compression="zstd")
    return {"variaveis_novas": NEW_VARIABLES, "linhas": extra.height, "com_valor": extra.filter(pl.col("value").is_not_null()).height,
            "unidades": sorted(str(u) for u in extra["unit"].unique().to_list())}


if __name__ == "__main__":
    M.main()  # stops (after writing) if a company outside allowed_changes changes
    rename([("metadados_v15.parquet", "metadados_v17.parquet"), ("resumo_metadados_v15.json", "resumo_metadados_v17.json")])
    s = json.loads((O / "resumo_metadados_v17.json").read_text("utf8"))
    if s["companhias_inesperadas"] or s["chaves_v13_ausentes"]:
        raise SystemExit(f"metadados v17: inesperadas {s['companhias_inesperadas']}, ausentes {s['chaves_v13_ausentes']}")
    s["variaveis_novas"] = add_new_variables()
    (O / "resumo_metadados_v17.json").write_text(json.dumps(s, ensure_ascii=False, indent=2, default=str), encoding="utf8")
    print(json.dumps(s["variaveis_novas"], ensure_ascii=False))
