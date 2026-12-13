"""Piloto da v16.2: o PIT das 4 companhias das entradas estendidas e da entrada nova (preparar_v16_2.EXTEND e NEW) com a política de
escopo v16.2, contra o PIT reintegrado da v16.1.

Executar da raiz:
    python data/audits/v16_2_20261030/piloto_v16_2.py configurar   # seleção e configurações do piloto em configs/
    sh data/audits/v16_2_20261030/rodar_piloto_v16_2.sh > data/audits/v16_2_20261030/rodar_piloto_v16_2.log 2>&1
    python data/audits/v16_2_20261030/piloto_v16_2.py conferir     # conferencia_piloto_v16_2.json
A conferência compara por chave (company_id, reference_date, observation_document, knowledge_date, variable) o valor e a situação de
todas as células. Ela separa as que mudam nas referências das janelas estendidas (o ano seguinte ao comparativo, onde o TTM e o
crescimento leem a janela) das que mudam em outras referências, que não deveriam existir.
"""
import json
import sys
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
EXEC = Path("C:/motor_execucoes/v16_2_piloto")
V161_PIT = ROOT / "data/audits/v16_1_20261029/pit/reintegrado/analytical_long.parquet"
KEY = ["company_id", "reference_date", "observation_document", "knowledge_date", "variable"]


def companies():
    scope = json.loads((HERE / "preparar_v16_2.json").read_text("utf8"))["politica_de_escopo"]
    return sorted({v["companhia"] for part in ("estendidas", "novas") for v in scope[part].values()})


def configurar():
    sel = pl.read_parquet(ROOT / "data/research/round19/selecao_v16.parquet")
    wanted = companies()
    selection = sel.filter(pl.col("company_id").is_in(wanted)).sort("company_id")
    if selection.height != len(wanted):
        raise SystemExit("companhia do piloto fora da seleção v16")
    target = HERE / "piloto_empresas_v16_2.parquet"
    selection.write_parquet(target)
    cfg = json.loads((HERE / "configs/run_pit_v16_2.json").read_text("utf8"))
    (HERE / "configs/run_pit_piloto_v16_2.json").write_text(json.dumps(
        cfg | {"selection": str(target), "output": str(EXEC / "pit/regeneracao")}, ensure_ascii=False, indent=2), encoding="utf8")
    reint = json.loads((HERE / "configs/reintegrar_pit_v16_2.json").read_text("utf8"))
    reint.update(source_partitions=str(EXEC / "pit/regeneracao/integration_partitions"), output=str(EXEC / "pit/reintegrado"))
    (HERE / "configs/reintegrar_pit_piloto_v16_2.json").write_text(json.dumps(reint, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({"piloto": wanted}))


def conferir():
    wanted = companies()
    cols = KEY + ["value", "status"]
    new = pl.read_parquet(EXEC / "pit/reintegrado/analytical_long.parquet").select(cols)
    old = pl.scan_parquet(V161_PIT).filter(pl.col("company_id").is_in(wanted)).select(cols).collect()
    j = new.join(old, on=KEY, how="full", suffix="__v16_1", nulls_equal=True, coalesce=True)
    moved = j.filter(pl.col("value").ne_missing(pl.col("value__v16_1")) | pl.col("status").ne_missing(pl.col("status__v16_1")))
    sense = (pl.when(pl.col("value__v16_1").is_null() & pl.col("value").is_not_null()).then(pl.lit("na_para_valor"))
             .when(pl.col("value__v16_1").is_not_null() & pl.col("value").is_null()).then(pl.lit("valor_para_na"))
             .when(pl.col("value").ne_missing(pl.col("value__v16_1"))).then(pl.lit("valor_alterado")).otherwise(pl.lit("so_situacao")))
    moved = moved.with_columns(sense.alias("sentido"))
    res = {"companhias": wanted, "celulas_piloto": new.height, "celulas_v16_1": old.height,
           "so_no_piloto": j.filter(pl.col("value__v16_1").is_null() & pl.col("status__v16_1").is_null() & pl.col("status").is_not_null()).height,
           "mudaram": moved.height, "por_sentido": dict(moved.group_by("sentido").len().sort("sentido").iter_rows()),
           "por_companhia_variavel": [dict(r) for r in moved.group_by("company_id", "variable", "sentido").len().sort("company_id", "variable").iter_rows(named=True)],
           "referencias": sorted({f"{r['company_id']}|{str(r['reference_date'])[:10]}" for r in moved.iter_rows(named=True)})}
    moved.write_parquet(HERE / "piloto_celulas_v16_2.parquet")
    (HERE / "conferencia_piloto_v16_2.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps(res, ensure_ascii=False, default=str)[:4000])


if __name__ == "__main__":
    {"configurar": configurar, "conferir": conferir}[sys.argv[1]]()
