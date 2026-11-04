"""Bloco 7, preparo: a sucessora da Brisanet (BR_CVM_027693) entra pela safra, sem preparação completa, e a antecessora não muda.

Executar da raiz: python data/audits/bloco7_20261103/conferir_brisanet.py
Monta, com os ZIPs já guardados e sem baixar nada, uma safra de sete anos (2020 a 2026) com o cadastro, como a que `fontes cvm` baixa desde 02/11/2026.
Prepara a rodada a partir das entradas da v17 e soma a safra, com a seleção nova (data/research/round20). O piloto roda só as duas Brisanet.
Aprovação:
1. a 027693 entra pela regra de história inteira na safra (registro em 2024-11-05, safra desde 2020) e traz documentos das 11 referências dela,
   da DFP 2023 ao ITR de 2026-06-30; e a DFP 125703 da Tenda, retirada pela curadoria da v11, continua fora;
2. as configurações passam a ler a seleção nova;
3. no piloto, a 027693 tem células no PIT de 2023-12-31 a 2026-06-30 (o reapresentado começa antes, nos comparativos da DFP 2023), e a 026085 é igual à v17
   em valor, situação e origem, fora o corte do reapresentado: a safra o leva de 2026-08-24 à data do download, e no reapresentado a data de conhecimento e
   result_available_from que eram o corte antigo passam a ser o novo, como em toda safra real (ATUALIZACAO.md, corte do reapresentado).
Uma rodada já feita é só avaliada de novo.
Saída: conferencia_brisanet.json. Trabalho em C:/motor_execucoes/brisanet_20261103, vivo_brisanet_base e vivo_brisanet_prova (apagar depois, com autorização).
"""
import json
import shutil
from pathlib import Path

import polars as pl

from marketdata.live import ingest, update
from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
WORK = Path("C:/motor_execucoes/brisanet_20261103")
SOURCES = [ROOT / "data/raw/safras/20261102", ROOT / "data/raw/cvm", ROOT / "data/research/round3/raw"]
REGISTRY = ROOT / "data/raw/cvm/cad/cad_cia_aberta.csv"
DOWNLOADED = "2026-11-02"
BASE, PROOF = "brisanet_base2", "brisanet_prova2"  # the first attempt (brisanet_base, brisanet_prova) stopped at the Tenda DFP 125703
NEW, OLD = "BR_CVM_027693", "BR_CVM_026085"
REFERENCES = ["2023-12-31", "2024-03-31", "2024-06-30", "2024-09-30", "2024-12-31", "2025-03-31", "2025-06-30", "2025-09-30", "2025-12-31", "2026-03-31", "2026-06-30"]
MINIMUM_GB = 10


def seven_year_vintage() -> Path:
    folder = WORK / "safra"
    files = {}
    for year in range(2020, 2027):
        for kind in ("dfp", "itr"):
            name = f"{kind}_cia_aberta_{year}.zip"
            source = next(p for p in (s / kind / name for s in SOURCES[:2]) if p.exists()) if any((s / kind / name).exists() for s in SOURCES[:2]) else SOURCES[2] / name
            target = folder / kind / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
            files[f"{kind}/{name}"] = compute_file_sha256(target)
    (folder / "cad").mkdir()
    shutil.copy2(REGISTRY, folder / "cad/cad_cia_aberta.csv")
    files["cad/cad_cia_aberta.csv"] = compute_file_sha256(folder / "cad/cad_cia_aberta.csv")
    (folder / "manifest.json").write_text(json.dumps({"baixada_em": DOWNLOADED, "arquivos": files, "nota": "montada com ZIPs guardados, para a prova"}, indent=1), encoding="utf8")
    return folder


def pilot_of_two(run) -> None:
    """The pilot lists of both variants become the two Brisanet, cut from the run's selection."""
    used, table = {}, {}
    for name, config in (("piloto", "run_pit"), ("piloto_reapresentado", "run_restated")):
        source = json.loads(run.config(f"{config}_piloto").read_text("utf8"))["selection"]
        target = run.work / "insumos" / f"{name}_brisanet.parquet"
        pl.read_parquet(json.loads(run.config(config).read_text("utf8"))["selection"]).filter(pl.col("company_id").is_in([NEW, OLD])).write_parquet(target)
        table[source] = str(target)
    for path in run.configs.glob("*piloto*.json"):
        path.write_text(json.dumps(update.replace_paths(json.loads(path.read_text("utf8")), table, used), ensure_ascii=False, indent=1), encoding="utf8")
    if set(used) != set(table):
        raise ValueError(f"listas de piloto não trocadas: {set(table) - set(used)}")


def only_the_cutoff(old: pl.DataFrame, new: pl.DataFrame, before: str, after: str) -> dict:
    """Origin columns that differ, and how many of those differences are not the restated cutoff moving from ``before`` to ``after``."""
    key = ["company_id", "reference_date", "variable"]
    joined = old.join(new, on=key, suffix="@novo")
    out = {}
    for column in update.ORIGIN:
        changed = joined.filter(~pl.col(column).eq_missing(pl.col(f"{column}@novo")))
        cutoff = (pl.col(column).cast(pl.String).str.slice(0, 10) == before) & (pl.col(f"{column}@novo").cast(pl.String).str.slice(0, 10) == after)
        if changed.height:
            out[column] = {"diferentes": changed.height, "fora_do_corte": changed.filter(~cutoff).height}
    return out


def main():
    proof = update.Run(PROOF, ROOT)
    if not (proof.work / "piloto").exists():
        for folder in (update.Run(BASE, ROOT).work, proof.work):
            if folder.exists():
                raise SystemExit(f"já existe sem piloto, apague antes: {folder}")
        vintage_folder = WORK / "safra" if (WORK / "safra/manifest.json").exists() else (WORK.mkdir() or seven_year_vintage())  # vintage.archives checks every sha256
        update.prepare(BASE, root=ROOT, minimum_gb=MINIMUM_GB)
        update.prepare_vintage(PROOF, vintage_folder, BASE, ROOT, MINIMUM_GB)
        pilot_of_two(proof)
        update.execute(PROOF, pilot=True, root=ROOT)
    receipt = json.loads((proof.work / "preparo.json").read_text("utf8"))
    configs = {name: json.loads(proof.config(name).read_text("utf8"))["selection"] for name in ("run_pit", "run_restated", "run_icpc09")}
    documents = pl.read_parquet(json.loads(proof.config("run_pit").read_text("utf8"))["documents"]).filter(pl.col("company_id") == NEW)
    before = json.loads((ROOT / update.BASE / "configs/run_restated_v17.json").read_text("utf8"))["snapshot_cutoff"]
    report = {"recibo": {k: v for k, v in receipt.items() if k != "linhas"}, "selecao_lida": configs, "documentos_027693": documents.select("document_key").to_series().sort().to_list(), "variantes": {}}
    for variant in update.VARIANTS:
        new = proof.work / "piloto" / variant / "reintegrado/analytical_long.parquet"
        cells = pl.scan_parquet(new).filter(pl.col("company_id") == NEW).group_by(pl.col("reference_date").cast(pl.String).str.slice(0, 10)).agg(pl.len().alias("celulas"), pl.col("value").is_not_null().sum().alias("com_valor")).sort("reference_date").collect()
        old_cells, new_cells = update._read_cells(proof.base / variant / "reintegrado/analytical_long.parquet", [OLD]), update._read_cells(new, [OLD])
        old = update._compare_batch(old_cells, new_cells) | {"origem": only_the_cutoff(old_cells, new_cells, before, receipt["corte_reapresentado"])}
        revenue = pl.scan_parquet(new).filter((pl.col("company_id") == NEW) & (pl.col("variable") == "revenue_ttm")).select(pl.col("reference_date").cast(pl.String).str.slice(0, 10), pl.col("value").cast(pl.String)).sort("reference_date").collect()
        report["variantes"][variant] = {"027693_por_referencia": cells.to_dicts(), "027693_receita_ttm": revenue.rows(), "026085_contra_v17": {k: old[k] for k in ("v17", "rodada", "sem_par", "valores", "situacoes", "origens", "origem")}}
    current = str((ROOT / ingest.SELECTION).resolve())
    report["tudo_ok"] = (NEW.removeprefix("BR_CVM_") in receipt["companhias_novas_inteiras_na_safra"] and list(receipt["retirados_pela_curadoria"]) == ["125703"] and sorted({k.split("|")[2] for k in report["documentos_027693"]}) == REFERENCES and all(v == current for v in configs.values())
                         and report["variantes"]["pit"]["027693_por_referencia"][0]["reference_date"] == "2023-12-31"
                         and not report["variantes"]["pit"]["026085_contra_v17"]["origens"]
                         and all(v["027693_por_referencia"][-1]["reference_date"] == "2026-06-30" and not any(v["026085_contra_v17"][k] for k in ("sem_par", "valores", "situacoes"))
                                 and not any(x["fora_do_corte"] for x in v["026085_contra_v17"]["origem"].values()) for v in report["variantes"].values()))
    (O / "conferencia_brisanet.json").write_text(json.dumps(report, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps(report, ensure_ascii=False, indent=1, default=str)[:5000])


if __name__ == "__main__":
    main()
