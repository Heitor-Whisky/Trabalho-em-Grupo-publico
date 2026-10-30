"""Medição (só leitura no projeto): o que as 9 entradas restritas à DRE recuperariam se fossem estendidas aos fluxos.

Executar da raiz do projeto:
    python <scratch>/medir_9.py configurar   # política hipotética e configurações do piloto nesta pasta
    sh <scratch>/rodar.sh                     # PIT das 6 companhias em C:/motor_execucoes/medir_9
    python <scratch>/medir_9.py conferir      # células contra o PIT reintegrado da v16.1
"""
import importlib.util
import json
import sys
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
V16, V161 = ROOT / "data/audits/v16_20261028", ROOT / "data/audits/v16_1_20261029"
EXEC = Path("C:/motor_execucoes/medir_9")
NINE = ["60212", "58482", "67276", "69260", "72888", "123456", "99878", "102392", "124603"]
FLOWS = {"DRE", "DFC_MI", "DFC_MD", "DVA", "DRA"}
KEY = ["company_id", "reference_date", "observation_document", "knowledge_date", "variable"]


def _load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def configurar():
    from marketdata.analytics.scope_policy import ScopePolicy
    P16 = _load("preparar_v16", V16 / "preparar_v16.py")
    scan = _load("varrer", V16 / "varrer_comparativos_zerados_v16.py")
    scope = json.loads((V161 / "scope_policy_v16_1.json").read_text("utf8"))
    rows = scan.released_rows(set(NINE))
    blocks = scan.zero_blocks(rows).filter(pl.col("statement_type").is_in(sorted(FLOWS)))
    entries, companies, seen = [], set(), set()
    for e in scope["operand_level_individual_equivalent"]:
        doc = e["document_key"].split("|")[-1]
        if doc in NINE:
            new = P16._windows(blocks.filter(pl.col("document_id") == doc), rows.filter(pl.col("document_id") == doc))
            e = e | {"restricted_windows": new}
            companies.add(e["company_id"])
            seen.add(doc)
        entries.append(e)
    assert seen == set(NINE), set(NINE) - seen
    # hypothetical new entry: Raia ITR 1T16 (55338), same company-level evidence as 60212 (consolidation since 01/10/2015)
    extra_rows = scan.released_rows({"55338"})
    extra_blocks = scan.zero_blocks(extra_rows).filter(pl.col("statement_type").is_in(sorted(FLOWS)))
    model = next(e for e in entries if e["document_key"].endswith("|60212"))
    entries.append(model | {"document_key": "BR_CVM_005258|ITR|2016-03-31|1|55338",
                            "restricted_windows": P16._windows(extra_blocks, extra_rows), "basis": "medição", "evidence_available_date": "2016-04-28"})
    out =scope | {"version": scope["version"] + "+medir9", "operand_level_individual_equivalent": entries}
    pol = HERE / "scope_policy_medir9.json"
    pol.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf8")
    ScopePolicy.load(pol)
    sel = pl.read_parquet(ROOT / "data/research/round19/selecao_v16.parquet").filter(pl.col("company_id").is_in(sorted(companies)))
    assert sel.height == len(companies)
    sel.write_parquet(HERE / "empresas.parquet")
    cfg = json.loads((V161 / "configs/run_pit_v16_1.json").read_text("utf8"))
    cfg |= {"selection": str(HERE / "empresas.parquet"), "output": str(EXEC / "pit/regeneracao"), "scope_policy": str(pol)}
    (HERE / "run_pit.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf8")
    reint = json.loads((V161 / "configs/reintegrar_pit_v16_1.json").read_text("utf8"))
    reint.update(source_partitions=str(EXEC / "pit/regeneracao/integration_partitions"), output=str(EXEC / "pit/reintegrado"))
    (HERE / "reintegrar_pit.json").write_text(json.dumps(reint, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({"companhias": sorted(companies)}))


def conferir():
    wanted = sorted(pl.read_parquet(HERE / "empresas.parquet")["company_id"])
    cols = KEY + ["value", "status"]
    new = pl.read_parquet(EXEC / "pit/reintegrado/analytical_long.parquet").select(cols)
    old = pl.scan_parquet(V161 / "pit/reintegrado/analytical_long.parquet").filter(pl.col("company_id").is_in(wanted)).select(cols).collect()
    j = new.join(old, on=KEY, how="full", suffix="__v161", nulls_equal=True, coalesce=True)
    moved = j.filter(pl.col("value").ne_missing(pl.col("value__v161")) | pl.col("status").ne_missing(pl.col("status__v161")))
    sense = (pl.when(pl.col("value__v161").is_null() & pl.col("value").is_not_null()).then(pl.lit("na_para_valor"))
             .when(pl.col("value__v161").is_not_null() & pl.col("value").is_null()).then(pl.lit("valor_para_na"))
             .when(pl.col("value").ne_missing(pl.col("value__v161"))).then(pl.lit("valor_alterado")).otherwise(pl.lit("so_situacao")))
    moved = moved.with_columns(sense.alias("sentido"))
    moved.write_parquet(HERE / "celulas.parquet")
    res = {"celulas": new.height, "celulas_v161": old.height, "mudaram": moved.height,
           "por_sentido": dict(moved.group_by("sentido").len().sort("sentido").iter_rows()),
           "por_companhia_referencia": [dict(r) for r in moved.group_by("company_id", "reference_date", "sentido")
                                        .agg(pl.col("variable").unique().sort()).sort("company_id", "reference_date").iter_rows(named=True)]}
    (HERE / "conferencia.json").write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps(res, ensure_ascii=False, default=str)[:6000])


if __name__ == "__main__":
    {"configurar": configurar, "conferir": conferir}[sys.argv[1]]()
