"""Ensaio geral do Bloco 7: o roteiro do dia (docs/operacao/ATUALIZACAO.md, "Primeira atualização com seleção nova") com a safra baixada em 04/11/2026.

Executar da raiz, depois de `atualizar publicar ensaio --anterior v17 --so-montar`:
    python data/audits/bloco7_ensaio_20261104/conferir_ensaio.py [--rotulo ensaio]
Lê a rodada e o release montado em C:/motor_execucoes/vivo_<rotulo>, sem registrar nada. Aprovação:
1. preparo: a única companhia nova é a 027693, a DFP 125703 da Tenda continua retirada, e todo documento sumido tem versão mais nova no índice da safra ou veio só dos pacotes do RAD;
2. a companhia de cada documento reversionado está entre as com entrada nova;
3. pit_no_rewrite contra a v17 sem reescrita; nenhuma mudança INESPERADA; mudanças só em companhias com entrada nova ou vistas pelo corte;
4. a 027693 está na tabela de companhias com nome, CNPJ e setor, tem chaves novas, e o deliver a conta como a única companhia nova;
5. a leitura sobre a pasta montada: a Ficha da 027693 abre; BRST3 sem data é ambíguo; com data em 2025, até o Bloco 8, responde a 026085;
6. conferir_leitura e conferir_catalogo aprovados na publicação;
7. a última tarefa da rodada terminou com código 0 (a pasta de tarefas guarda também as tentativas relançadas).
Também registra a fila de curadoria por detector, o tempo da rodada e o disco. Saída: conferencia_<rotulo>.json.
"""
import argparse
import json
import shutil
from datetime import datetime
from pathlib import Path

import polars as pl

from marketdata.fundamentals import Fundamentals
from marketdata.fundamentals.instruments import IdentifierError
from marketdata.live import update
from marketdata.live.download import archive_index

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
NEW = "BR_CVM_027693"
OLD = "BR_CVM_026085"
STATEMENT = ["cd_cvm", "document_type", "reference_date"]


def vanished_are_superseded(run: update.Run, receipt: dict) -> dict:
    """Each vanished document against the vintage index: superseded when the index has a later version of the same statement. The guide also accepts a document that came only from the RAD
    packages (C:/motor_execucoes/rad_versoes_*), which the CVM archives never had: counted apart, it does not fail the check."""
    gone = set(receipt["sumidos"])
    documents = pl.read_parquet(json.loads(run.config("run_pit").read_text("utf8"))["documents"])
    rows = documents.filter(pl.col("document_id").cast(pl.String).is_in(gone)).select(pl.col("cd_cvm").cast(pl.String).str.zfill(6), "document_type",
                                                                                         pl.col("reference_date").cast(pl.String).str.slice(0, 10), "filing_version",
                                                                                         pl.col("source_file").list.first().str.contains("rad_versoes").alias("rad"))
    folder = ROOT / receipt["safra"]
    index = pl.concat([archive_index(folder / kind / f"{kind}_cia_aberta_{year}.zip", kind, year) for kind in ("dfp", "itr") for year in receipt["anos_cobertos"]])
    latest = index.select(pl.col("cd_cvm").str.zfill(6), "document_type", pl.col("reference_date").str.slice(0, 10), "filing_version").group_by(STATEMENT).agg(pl.col("filing_version").max().alias("vmax"))
    joined = rows.join(latest, on=STATEMENT, how="left")
    newer = pl.col("vmax").fill_null(-1) > pl.col("filing_version")
    superseded, rad_only = joined.filter(newer).height, joined.filter(~newer & pl.col("rad")).height
    return {"sumidos": len(gone), "no_arquivo_da_rodada": rows.height, "com_versao_mais_nova": superseded, "so_dos_pacotes_do_rad": rad_only,
            "ok": rows.height == len(gone) and superseded + rad_only == rows.height}


def reversioned(run: update.Run, receipt: dict, changed: list) -> dict:
    """The statements of the vintage with a version newer than the one the earlier run knew, by company."""
    earlier = update.Run(receipt["a_partir"], ROOT)
    known = pl.read_parquet(json.loads(earlier.config("run_pit").read_text("utf8"))["documents"]).select(
        pl.col("cd_cvm").cast(pl.String).str.zfill(6), "document_type", pl.col("reference_date").cast(pl.String).str.slice(0, 10), "filing_version", "company_id")
    now = pl.read_parquet(json.loads(run.config("run_pit").read_text("utf8"))["documents"]).select(
        pl.col("cd_cvm").cast(pl.String).str.zfill(6), "document_type", pl.col("reference_date").cast(pl.String).str.slice(0, 10), "filing_version", "company_id", pl.col("document_id").cast(pl.String))
    before = known.group_by(STATEMENT).agg(pl.col("filing_version").max().alias("conhecida"))
    newer = now.join(before, on=STATEMENT).filter(pl.col("filing_version") > pl.col("conhecida"))
    companies = sorted(set(newer["company_id"].to_list()))
    return {"documentos": newer.select("company_id", "document_type", "reference_date", "filing_version", "document_id").rows(), "todas_com_entrada_nova": set(companies) <= set(changed),
            "esperado_no_recibo": receipt["reversionados"], "ok": set(companies) <= set(changed) and newer.height == receipt["reversionados"]}


def reading(folder: Path) -> dict:
    """The reader over the assembled release."""
    f = Fundamentals(str(folder))
    out = {}
    sheet = f.company_sheet(NEW)
    out["ficha_027693"] = {k: sheet.identity.get(k) for k in ("current_name", "cvm", "cnpj", "current_sector", "tickers")} | {"referencias": sheet.coverage["references"]}
    try:
        f.instruments.resolve("BRST3")
        out["brst3_sem_data"] = "resolvido"
    except IdentifierError as error:
        out["brst3_sem_data"] = "ambiguo" if "ambíguo" in str(error) else f"erro: {error}"
    out["brst3_em_2025_06_30"] = f.instruments.resolve("BRST3", on="2025-06-30")
    out["ok"] = bool(sheet.identity.get("current_name")) and sheet.coverage["references"] > 0 and out["brst3_sem_data"] == "ambiguo" and out["brst3_em_2025_06_30"] == OLD
    return out


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--rotulo", default="ensaio")
    args = parser.parse_args(argv)
    run = update.Run(args.rotulo, ROOT)
    receipt = json.loads((run.work / "preparo.json").read_text("utf8"))
    staging = run.work / "publicacao" / "release"
    published = json.loads((staging / "release.json").read_text("utf8"))
    manifest = json.loads((staging / "manifest.json").read_text("utf8"))
    changed, by_cutoff = published["companhias_com_entrada_nova"], published["companhias_pelo_corte"]
    report = {"rotulo": args.rotulo, "conferido_em": datetime.now().isoformat(timespec="seconds")}

    report["preparo"] = {"companhias_novas": receipt["companhias_novas_inteiras_na_safra"], "retirados_pela_curadoria": sorted(receipt["retirados_pela_curadoria"]),
                         "novos": receipt["novos"], "selecao": receipt.get("selecao"), "sumidos": vanished_are_superseded(run, receipt)}
    report["preparo"]["ok"] = receipt["companhias_novas_inteiras_na_safra"] == ["027693"] and "125703" in receipt["retirados_pela_curadoria"] and report["preparo"]["sumidos"]["ok"]
    report["reversionados"] = reversioned(run, receipt, changed)

    changes = pl.read_parquet(staging / f"mudancas_vs_{published['anterior'].replace('.', '_')}.parquet")
    touched = sorted(set(changes["company_id"].to_list()))
    report["publicacao"] = {"pit_no_rewrite": published["pit_no_rewrite"], "companhias_com_entrada_nova": len(changed), "companhias_pelo_corte": len(by_cutoff),
                            "mudancas_inesperadas": changes.filter(pl.col("causa") == "INESPERADA").height, "companhias_que_mudaram": len(touched),
                            "fora_das_esperadas": sorted(set(touched) - set(changed) - set(by_cutoff)), "chaves_novas": published["chaves_novas"],
                            "linhas": published["linhas"], "companhias": published["companhias"],
                            "deliver_companhias_novas": manifest["new_companies"], "deliver_companhias_novas_com_linhas": manifest["new_companies_with_rows"]}
    p = report["publicacao"]
    p["ok"] = p["pit_no_rewrite"]["reescritas"] == 0 and not p["mudancas_inesperadas"] and not p["fora_das_esperadas"] and p["deliver_companhias_novas"] == 1

    companies = pl.read_parquet(staging / published["arquivos"]["companies"])
    row = companies.filter(pl.col("company_id") == NEW)
    keys = pl.read_parquet(staging / "painel_fundamentos.parquet", columns=["company_id", "reference_date"]).filter(pl.col("company_id") == NEW)
    report["companhia_nova"] = {"linha": row.to_dicts(), "referencias_no_painel": keys.height, "entre_as_com_entrada_nova": NEW in changed}
    report["companhia_nova"]["ok"] = row.height == 1 and all(row.row(0, named=True)[c] for c in ("name", "cnpj", "sector")) and keys.height > 0 and NEW in changed

    report["leitura"] = reading(staging)
    report["conferencias"] = published.get("conferencias")
    queue = pl.read_parquet(staging / published["arquivos"]["curation"])
    report["fila_de_curadoria"] = {"itens": queue.height, "por_detector": dict(queue["detector"].value_counts().sort("detector").iter_rows()),
                                   "achados_fora_de_linha_nova": queue.filter(pl.col("detector") != "linha_nova").to_dicts()}
    jobs = sorted((run.work / "tarefas").glob("*/job.json"))  # folders named by start time: the last is the run being checked, even after a relaunch
    job = json.loads(jobs[-1].read_text("utf8"))
    started, finished = (datetime.fromisoformat(job[k]) for k in ("started_at", "finished_at"))
    report["rodada"] = {"tarefas": len(jobs), "inicio": job["started_at"], "fim": job["finished_at"], "minutos": round((finished - started).total_seconds() / 60), "status": job["status"],
                        "codigo_de_saida": job.get("returncode"),
                        "pasta_gb": round(sum(p.stat().st_size for p in run.work.rglob("*") if p.is_file()) / 1e9, 1),
                        "livre_gb": round(shutil.disk_usage(run.work.anchor).free / 1e9, 1)}
    parts = [report[k]["ok"] for k in ("preparo", "reversionados", "publicacao", "companhia_nova", "leitura")]
    report["rodada"]["ok"] = job["status"] == "finished" and job.get("returncode") == 0
    parts.append(report["rodada"]["ok"])
    report["tudo_ok"] = all(parts) and bool(report["conferencias"]) and all(c["ok"] for c in report["conferencias"].values())
    (O / f"conferencia_{args.rotulo}.json").write_text(json.dumps(report, ensure_ascii=False, indent=1, default=str), encoding="utf8")
    print(json.dumps({k: (v.get("ok") if isinstance(v, dict) else v) for k, v in report.items()}, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
