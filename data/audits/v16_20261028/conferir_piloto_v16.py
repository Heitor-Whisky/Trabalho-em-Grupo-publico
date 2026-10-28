"""Conferência do piloto da v16 (fase 4): as células das três companhias do GATE no PIT do piloto (código de hoje, insumos v16) contra as
do painel reintegrado da v15.1, e o resumo das células da Rumo Logística.

Executar da raiz, depois de rodar_piloto_v16.sh: python data/audits/v16_20261028/conferir_piloto_v16.py
Comparação por chave (company_id, reference_date, observation_document, knowledge_date, variable), todas as 66 colunas, pelas regras de
marketdata.estimation.compare (números com tolerância relativa de 1e-12, NaN igual a NaN, listas e textos iguais). É a primeira prova do
risco de deriva de código do plano: a rodada v16 roda num código diferente do da v15.1 (as mudanças da v15.5 e das fases 2 e 3). Também
mede se a Rumo Logística passa pelo motor: células por variável e por situação. Saída: conferencia_piloto_v16.json nesta pasta.
"""
import json
from pathlib import Path

import polars as pl

from marketdata.estimation.compare import cells_equal

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
PILOT = Path("C:/motor_execucoes/v16_piloto/pit/reintegrado/analytical_long.parquet")
V151 = ROOT / "data/audits/v15_1_20261026/pit/reintegrado/analytical_long.parquet"
GATE = ["BR_CVM_000094", "BR_CVM_009512", "BR_CVM_021393"]
COMPANY = "BR_CVM_023450"
KEY = ["company_id", "reference_date", "observation_document", "knowledge_date", "variable"]


def comparable(s):
    """Lists and structs compare by the JSON text of their content (not of the column type: a list column with no element anywhere
    is List(Null) in a small run and List(String) in the full one); the rest as they are."""
    if s.dtype.base_type() not in (pl.List, pl.Struct):
        return s
    return pl.Series(s.name, [json.dumps(v, sort_keys=True, default=str) if v is not None else None for v in s.to_list()], dtype=pl.String)


def main():
    new = pl.read_parquet(PILOT)
    old = pl.scan_parquet(V151).filter(pl.col("company_id").is_in(GATE)).collect()  # lazy: the full v15.1 long panel never loads
    gate = new.filter(pl.col("company_id").is_in(GATE))
    if gate.select(KEY).is_duplicated().any() or old.select(KEY).is_duplicated().any():
        raise SystemExit("chave repetida no painel longo")
    keys_new, keys_old = set(gate.select(KEY).iter_rows()), set(old.select(KEY).iter_rows())
    both = gate.join(old, on=KEY, how="inner", suffix="__old", nulls_equal=True)
    cells = {}
    for c in [c for c in gate.columns if c not in KEY]:
        a, b = comparable(both[c]).to_pandas(), comparable(both[c + "__old"]).to_pandas()
        bad = int((~cells_equal(a, b, rel_tol=1e-12)).sum())
        if bad:
            cells[c] = bad
    rumo = new.filter(pl.col("company_id") == COMPANY)
    res = {"gate": {"celulas_piloto": gate.height, "celulas_v15_1": old.height, "so_no_piloto": len(keys_new - keys_old),
                    "so_na_v15_1": len(keys_old - keys_new), "celulas_comparadas": both.height, "colunas_com_diferenca": cells},
           "rumo_logistica": {"celulas": rumo.height, "documentos": rumo["observation_document"].n_unique(),
                              "referencias": sorted(rumo["reference_date"].unique().to_list()),
                              "por_situacao": dict(rumo.group_by("status").len().sort("status").iter_rows()),
                              "com_valor": int(rumo["value"].is_not_null().sum())}}
    res["gate"]["identico"] = not cells and not res["gate"]["so_no_piloto"] and not res["gate"]["so_na_v15_1"]
    (HERE / "conferencia_piloto_v16.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps(res, ensure_ascii=False, default=str))


if __name__ == "__main__":
    main()
