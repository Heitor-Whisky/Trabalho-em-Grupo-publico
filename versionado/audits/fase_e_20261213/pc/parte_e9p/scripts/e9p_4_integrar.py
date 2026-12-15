"""E9p (cópia do e9l_4_integrar.py; o código medido é o do worktree em E9K_CODIGO, 4762f8f ou 3422548). E9l (cópia do passo 4 da E9k, código 49c129a). E9k (cópia do passo da E9j, código b958e45; só o estado C é refeito, A e B vêm da E9j). E9j, passo 4 (visão reapresentada): a integração de cada companhia a partir das partições das etapas, como integrate_analytical faz com
company_sources (marketdata.services.analytical_export), sem juntar tudo num arquivo só. Na reapresentada a regeneração passou do teto de 4 GB
ao concatenar as etapas ou as partições integradas; as partições de cada companhia de cada etapa já estavam gravadas (regeneration_checkpoints).
O preâmbulo (variáveis ocupadas, renomeações e esquema) é o de integrate_analytical, lido por varredura das partições.
Uso: python e9j_4_integrar.py <pasta regeneracao do estado> <saida>"""
import json, os, sys
from pathlib import Path
import polars as pl
import os
import marketdata
assert Path(marketdata.__file__).resolve().parents[1] == Path(os.environ['E9K_CODIGO']).resolve(), marketdata.__file__  # PYTHONPATH no worktree do código medido (E9k: b958e45)
assert __import__('subprocess').run(['git', '-C', os.environ['E9K_CODIGO'], 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout[:7] in ('4762f8f', '3422548')
from marketdata.services.analytical_export import _integrate_company_from_parts
reg, saida = Path(sys.argv[1]), Path(sys.argv[2])
run = json.loads(next((reg.parent / "configs").glob("run_*.json")).read_text("utf8"))
integ = run["integration"]
cur = reg / integ["current"] / "companies"
prev = {label: reg / name / "companies" for label, name in integ["additional"].items()}
selec = sorted(pl.read_parquet(run["selection"])["company_id"].to_list())
for d in [cur, *prev.values()]:
    falta = [x for x in selec if not (d / f"{x}.parquet").exists()]
    assert not falta, (d, falta)
keys = ["company_id", "reference_date"]
main = pl.scan_parquet([cur / f"{x}.parquet" for x in selec])
mainkeys = main.select(*keys, "variable").collect()
assert not mainkeys.is_duplicated().any()
occupied, renames = set(mainkeys["variable"]), {}
frames = [main.with_columns(pl.lit("current").alias("integration_source"))]
for label, d in prev.items():
    old = pl.scan_parquet([d / f"{x}.parquet" for x in selec])
    oldkeys = old.select(*keys, "variable").collect()
    rename = {v: (label + "__" + v if v in occupied else v) for v in set(oldkeys["variable"])}
    occupied.update(rename.values()); renames[label] = rename
    frames.append(old.with_columns(pl.col("variable").alias("original_variable"), pl.col("variable").replace_strict(rename).alias("variable"),
                                   pl.lit(label).alias("integration_source"), pl.lit("preserved_legacy").alias("definition_kind"),
                                   pl.concat_str(pl.lit(label + ":"), pl.col("variable")).alias("definition_id")))
schema = dict(pl.concat(frames, how="diagonal_relaxed").collect_schema())
sources = {"current": str(cur), **{k: str(v) for k, v in prev.items()}}
destino = saida / "integration_partitions"
destino.mkdir(parents=True, exist_ok=True)
for n, company in enumerate(selec, 1):
    _integrate_company_from_parts(sources, company, renames, schema, integ["dependency_contract"], str(destino / f"{company}.parquet"))
    print(n, "/", len(selec), company, flush=True)
