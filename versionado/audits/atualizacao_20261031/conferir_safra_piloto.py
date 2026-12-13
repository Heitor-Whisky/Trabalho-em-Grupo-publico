"""Bloco 4: as entradas feitas por uma safra dão as células da v17? Roda o motor no piloto sobre o resultado de conferir_safra.py.

Executar da raiz, depois de conferir_safra.py: python data/audits/atualizacao_20261031/conferir_safra_piloto.py
O conjunto de linhas de controle difere da v17 em cerca de 13 mil linhas sem efeito, e só o motor diz se elas mudam alguma célula.
O piloto é a união das listas da v17 mais as companhias onde a diferença é maior: as dos cinco documentos recalculados inteiros na v17 e a BR_CVM_025461, com dois documentos sem controle.
As companhias dos 10 documentos de pacotes do RAD ficam sem esses documentos, então a diferença nelas é esperada e sai em separado.
A célula é valor, situação e origem: data de conhecimento, documento, versão, data do resultado e documentos componentes.
Saída: conferencia_safra_piloto.json.
"""
import json
import shutil
from pathlib import Path

import polars as pl

from marketdata.live import update

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
V17 = ROOT / "data/audits/v17_20261030"
PROOF = "safra_prova"
EXTRA = ["BR_CVM_003549", "BR_CVM_023426", "BR_CVM_008818", "BR_CVM_005207", "BR_CVM_021393", "BR_CVM_025461"]


def widen(run):
    """As duas variantes têm listas próprias de piloto: as duas passam à união delas com as companhias acima."""
    used, table = {}, {}
    sources = {name: V17 / f"{name}_empresas_v17.parquet" for name in ("piloto", "piloto_reapresentado")}
    companies = sorted({c for s in sources.values() for c in pl.read_parquet(s)["company_id"].to_list()} | set(EXTRA))
    for (name, source), config in zip(sources.items(), ("run_pit", "run_restated")):
        target = run.work / "insumos" / source.name
        full = pl.read_parquet(json.loads(run.config(config).read_text("utf8"))["selection"])
        full.filter(pl.col("company_id").is_in(companies)).write_parquet(target)
        table[str(source)] = str(target)
    for path in run.configs.glob("*piloto*.json"):
        path.write_text(json.dumps(update.replace_paths(json.loads(path.read_text("utf8")), table, used), ensure_ascii=False, indent=1), encoding="utf8")
    selections = {json.loads(run.config(f"{name}_piloto").read_text("utf8"))["selection"] for name in ("run_pit", "run_restated")}
    if selections != set(table.values()):
        raise ValueError(f"listas de piloto lidas: {selections}")
    return companies


def main():
    run = update.Run(PROOF, ROOT)
    if (run.work / "piloto").exists():
        shutil.rmtree(run.work / "piloto")
    companies = widen(run)
    update.execute(PROOF, pilot=True, root=ROOT)
    documents = pl.read_parquet(ROOT / update.DOCUMENTS)
    held = documents.filter(pl.col("filing_date").cast(pl.String).str.slice(0, 10) > "2026-07-31").with_columns(pl.col("source_file").list.first().alias("arquivo"))
    rad = held.filter(~(pl.col("arquivo").str.ends_with(".zip") & pl.col("arquivo").str.contains("cia_aberta")))["company_id"].to_list()
    report = {"companhias": companies, "com_pacote_rad": sorted(set(companies) & set(rad)), "variantes": {}}
    for variant in update.VARIANTS:
        old, new = run.base / variant / "reintegrado/analytical_long.parquet", run.work / "piloto" / variant / "reintegrado/analytical_long.parquet"
        total = {"celulas": 0, "diferencas_sem_rad": 0, "por_companhia": {}}
        for company in companies:
            batch = update._compare_batch(update._read_cells(old, [company]), update._read_cells(new, [company]))
            total["celulas"] += batch["v17"]
            different = batch["sem_par"] + batch["valores"] + batch["situacoes"] + batch["origens"]
            if different:
                total["por_companhia"][company] = {k: batch[k] for k in ("v17", "rodada", "sem_par", "valores", "situacoes", "origens", "exemplos")}
                total["diferencas_sem_rad"] += 0 if company in rad else different
        report["variantes"][variant] = total
    report["tudo_ok"] = all(not v["diferencas_sem_rad"] for v in report["variantes"].values()) and all(v["celulas"] for v in report["variantes"].values())
    (O / "conferencia_safra_piloto.json").write_text(json.dumps(report, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps(report, ensure_ascii=False, indent=1, default=str)[:4000], flush=True)


if __name__ == "__main__":
    main()
