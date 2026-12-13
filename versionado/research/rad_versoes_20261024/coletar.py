"""v15, fase 2: versões dos ITR/DFP que os dados abertos da CVM não guardam, baixadas do RAD (marketdata.sources.cvm.rad_versions).

Alvos: os documentos do índice da pesquisa (documents_v12.parquet) cuja versão nos dados abertos é a 2 ou posterior. Para cada um, as
versões entregues antes da sobrevivente (a 1 e as intermediárias), que os dados abertos não guardam. A sobrevivente só é baixada numa
amostra fixa (um documento em dez pelo número do documento, e um em três dos de 2024 em diante, formato novo do RAD), para conferir a
leitura contra as partições publicadas.

Ordem (a coleta é longa, cerca de 25 s por pacote no RAD): primeiro as empresas da base v14.1, DFP antes de ITR (o atraso do lucro TTM
vem sobretudo da DFP t-1 reapresentada); depois as demais empresas do índice. Retoma de onde parou: listagens e pacotes já gravados não
são pedidos de novo; um pacote que falhou é tentado de novo na rodada seguinte.

Saídas em C:/motor_execucoes/rad_versoes_20261024 (--saida), fora do OneDrive:
- listagens/<cd_cvm>_<tipo>.json: a listagem do RAD como lida;
- pacotes/<sequencia>.zip: o pacote reduzido (contas, períodos, formulário; sem PDF);
- registro.parquet: uma linha por versão pedida (sequência, documento, versão, entrega, situação, erro, sha256 do pacote original e do
  reduzido);
- validacao.parquet: a versão sobrevivente da amostra lida e comparada com as partições publicadas (contas conferidas, ausentes,
  diferentes, zeros de cabeçalho, escala);
- progresso.json: contagens, para acompanhar a coleta.

Uso: python coletar.py [--trabalhadores 3] [--limite N] [--empresas N] [--saida PASTA] [--so-base]
"""
import argparse
import json
import sys
import threading
import time
import zlib
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
from pathlib import Path

import polars as pl

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from marketdata.sources.cvm import rad_versions as rv  # noqa: E402

HERE = Path("C:/motor_execucoes/rad_versoes_20261024")  # fora do OneDrive, que trava arquivos recém-gravados
DOCUMENTS = ROOT / "data/audits/v12_20261016/documents_v12.parquet"
BASE = ROOT / "data/exports/mestrado_didatico_v14_1_20261019/base_principal.parquet"
RELEASED = ROOT / "data/research/round5/accounting_released"
MAX_STREAK = 15  # consecutive failed packages that stop the run


def targets():
    d = pl.read_parquet(DOCUMENTS, columns=["company_id", "cd_cvm", "document_type", "reference_date", "filing_version", "document_id"])
    base = pl.read_parquet(BASE, columns=["company_id"])["company_id"].unique().implode()
    return (d.filter(pl.col("filing_version") >= 2)
            .with_columns(pl.col("document_id").cast(pl.String), pl.col("company_id").is_in(base).alias("in_base"))
            .sort(pl.col("in_base").not_(), pl.col("document_type") != "DFP", "cd_cvm", "reference_date"))


def sampled(document_id: str, reference_date: str) -> bool:
    """Fixed validation sample of the surviving versions (deterministic, so a resumed run asks for the same ones)."""
    h = zlib.crc32(document_id.encode())
    return h % 10 == 0 or (reference_date >= "2024" and h % 3 == 0)


def released_rows(document_type, reference_date, cd_cvm, document_id):
    path = RELEASED / f"{document_type.lower()}_{reference_date[:4]}.parquet"
    if not path.exists():
        return []
    return pl.scan_parquet(path).filter((pl.col("cd_cvm") == cd_cvm) & (pl.col("reference_date") == reference_date)
                                        & (pl.col("document_id") == document_id)).collect().to_dicts()


def write_tables(registry, validation, started, total, listed):
    if registry:
        pl.DataFrame(registry, infer_schema_length=None).write_parquet(HERE / "registro.parquet")
    if validation:
        pl.DataFrame(validation, infer_schema_length=None).write_parquet(HERE / "validacao.parquet")
    ok = [r for r in registry if not r.get("error")]
    rv.save_json(HERE / "progresso.json", {
        "listagens": listed, "fila": total, "pacotes_ok": len(ok), "erros": len(registry) - len(ok),
        "validadas": len(validation), "validadas_identicas": sum(1 for v in validation if v["missing"] == 0 and v["different"] == 0 and v["scale_ok"]),
        "minutos": round((time.monotonic() - started) / 60, 1), "atualizado_em": datetime.now(timezone.utc).isoformat(timespec="seconds")})


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--trabalhadores", type=int, default=3)
    parser.add_argument("--limite", type=int, help="no máximo N pacotes nesta rodada")
    parser.add_argument("--empresas", type=int, help="só as N primeiras empresas da ordem (teste)")
    parser.add_argument("--saida", type=Path)
    parser.add_argument("--so-base", action="store_true", help="só as empresas da base v14.1")
    args = parser.parse_args()
    global HERE
    if args.saida:
        HERE = args.saida
    for sub in ("", "listagens", "pacotes"):
        (HERE / sub).mkdir(parents=True, exist_ok=True)
    registry_path, validation_path = HERE / "registro.parquet", HERE / "validacao.parquet"
    # a failed sequence leaves the registry and is asked again
    registry = [r for r in (pl.read_parquet(registry_path).to_dicts() if registry_path.exists() else []) if not r.get("error")]
    validation = pl.read_parquet(validation_path).to_dicts() if validation_path.exists() else []
    done = {r["sequence"] for r in registry}
    validated = {r["sequence"] for r in validation}
    t = targets()
    if args.so_base:
        t = t.filter(pl.col("in_base"))
    if args.empresas:
        t = t.filter(pl.col("cd_cvm").is_in(list(dict.fromkeys(t["cd_cvm"].to_list()))[: args.empresas]))
    started = time.monotonic()

    # 1. listings (one per company and type), in the target order
    lister = rv.RadClient(min_interval=1.0)
    listings, pairs = {}, list(dict.fromkeys(zip(t["cd_cvm"].to_list(), t["document_type"].to_list())))
    try:
        for n, (cd, kind) in enumerate(pairs, 1):
            cache = HERE / "listagens" / f"{cd}_{kind}.json"
            if cache.exists():
                listings[(cd, kind)] = json.loads(cache.read_text(encoding="utf-8"))
                continue
            try:
                listings[(cd, kind)] = lister.list_documents(cd, kind)
                rv.save_json(cache, listings[(cd, kind)])
            except Exception as exc:  # the company's documents wait for the next run
                print(f"listagem {cd} {kind}: {exc}", flush=True)
            if n % 25 == 0:
                print(f"listagens {n}/{len(pairs)}", flush=True)
    finally:
        lister.close()

    # 2. download queue: earlier versions of each target, and the surviving version of the sample
    queue = []
    for doc in t.iter_rows(named=True):
        listing = listings.get((doc["cd_cvm"], doc["document_type"]))
        if listing is None:
            continue
        for r in (r for r in listing if r["reference_date"] == doc["reference_date"]):
            surviving = r["sequence"] == doc["document_id"]
            if r["sequence"] in done or (surviving and not sampled(doc["document_id"], doc["reference_date"])):
                continue
            if not surviving and r["version"] >= doc["filing_version"]:
                continue  # a later delivery than the open data's (filed after the snapshot): out of scope here
            queue.append((r, doc, surviving))
    queue = list({q[0]["sequence"]: q for q in queue}.values())
    if args.limite:
        queue = queue[: args.limite]
    print(f"fila: {len(queue)} pacotes ({sum(1 for q in queue if q[2])} sobreviventes da amostra)", flush=True)

    local = threading.local()
    clients = []

    def fetch(item):
        r, doc, surviving = item
        if not hasattr(local, "client"):
            local.client = rv.RadClient(min_interval=1.0)
            clients.append(local.client)
        base = r | {"company_id": doc["company_id"], "surviving_version": doc["filing_version"], "is_surviving": surviving}
        try:
            original = local.client.download(r["sequence"])
            reduced = rv.reduce_package(original)
        except Exception as exc:
            return base | {"error": str(exc)[:300], "original_sha256": None, "reduced_sha256": None, "bytes": None}, None
        (HERE / "pacotes" / f"{r['sequence']}.zip").write_bytes(reduced)
        return base | {"error": None, "original_sha256": rv.sha256(original), "reduced_sha256": rv.sha256(reduced), "bytes": len(reduced)}, reduced

    errors, streak = [], 0
    try:
        with ThreadPoolExecutor(max_workers=args.trabalhadores) as pool:
            futures = [pool.submit(fetch, q) for q in queue]
            for n, future in enumerate(as_completed(futures), 1):
                if future.cancelled():
                    continue
                record, reduced = future.result()
                (errors if record["error"] else registry).append(record)
                streak = streak + 1 if record["error"] else 0
                if streak >= MAX_STREAK:  # the RAD or the network is down: stop and let a later run resume
                    print(f"{streak} falhas seguidas ({record['error'][:120]}): coleta interrompida", flush=True)
                    pool.shutdown(wait=True, cancel_futures=True)
                    break
                if reduced is not None and record["is_surviving"] and record["sequence"] not in validated:
                    try:
                        parsed = rv.parse_package(reduced)
                        rows = released_rows(record["document_type"], record["reference_date"], record["cd_cvm"], record["sequence"])
                        check = rv.compare_with_released(parsed, rows)
                        validation.append({"sequence": record["sequence"], "cd_cvm": record["cd_cvm"], "company_id": record["company_id"],
                                           "document_type": record["document_type"], "reference_date": record["reference_date"],
                                           "version": record["version"], "released_rows": len(rows), "checked": check["checked"],
                                           "missing": check["missing"], "different": check["different"], "missing_zero": check["missing_zero"],
                                           "scale_ok": check["scale_ok"], "conflicts": len(parsed["conflicts"]), "error": None,
                                           "examples": json.dumps({"missing": check["examples_missing"], "different": check["examples_different"]},
                                                                  ensure_ascii=False, default=str)})
                    except Exception as exc:  # a parse failure is a finding of the validation, not a stop
                        validation.append({"sequence": record["sequence"], "cd_cvm": record["cd_cvm"], "company_id": record["company_id"],
                                           "document_type": record["document_type"], "reference_date": record["reference_date"],
                                           "version": record["version"], "released_rows": None, "checked": None, "missing": None,
                                           "different": None, "missing_zero": None, "scale_ok": None, "conflicts": None,
                                           "error": str(exc)[:300], "examples": None})
                    validated.add(record["sequence"])
                if n % 20 == 0 or n == len(futures):
                    write_tables(registry + errors, validation, started, len(queue), len(listings))
                    print(f"pacotes {n}/{len(futures)}, erros {len(errors)}, {round((time.monotonic() - started) / 60, 1)} min", flush=True)
    finally:
        for c in clients:
            c.close()
        write_tables(registry + errors, validation, started, len(queue), len(listings))


if __name__ == "__main__":
    main()
