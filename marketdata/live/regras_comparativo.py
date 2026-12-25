"""As regras curadas do comparativo (zero desmentido pelo próprio período e saldo copiado de data posterior), geradas também para a safra nova.

As duas regras são do pesquisador (14/12/2026): versionado/live/zero_comparativo.json (``zero_comparativo``) e versionado/live/comparativo_copiado.json
(``comparativo_copiado``). Os geradores E9h e E9n liam só as linhas liberadas da v17; um documento novo da safra ficava sem regra, e um documento da
v17 desmentido por outro que só chegou na safra também (fase F, bloqueio B5; M4 das revisões dos PRs 104 e 109). Aqui a leitura junta as duas fontes:
- as tabelas liberadas da v17 (``update.released_paths``);
- as linhas de cada safra dada, tratadas como a preparação as trata (``vintage.archives`` e ``ingest.treat``), sem os documentos que a curadoria retirou.
A mesma linha (canonical_id) nas duas fica a da v17; com valor ou situação diferente entre as duas, vai para ``linhas_divergentes.csv`` e é contada.

Nada aqui escreve em regras_curadas.json: a pasta de saída traz as linhas, as regras propostas (só as que ainda não existem) e o resumo, para ler antes.
Pela memória, as linhas passam por lotes de companhias; a regra só compara linhas da mesma companhia, e o corte não muda o resultado.
"""
import json
import multiprocessing
import re
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import polars as pl

from marketdata.live import comparativo_copiado, ingest, vintage, zero_comparativo
from marketdata.utils.files import atomic_write_parquet

BUCKETS = 64  # 16 passaram de 4 GB na E9n
BUCKETS_PER_PROCESS = 8  # o polars não devolve toda a memória de um lote: num processo só, o teto de 4 GB veio no lote 42 (ensaio de 25/12/2026)
LOTS = 8  # um arquivo anual de ITR inteiro passou de 4 GB no tratamento (ensaio de 25/12/2026); por lote de companhias, não
COLUMNS = list(zero_comparativo.COLUMNS)
READ = "leitura_inteira.json"
KINDS = {"zero_comparativo": zero_comparativo, "comparativo_copiado": comparativo_copiado}


def vintage_rows(root: Path, folder: Path, target: Path, statements: list, lots: int = LOTS, columns=COLUMNS, only=None) -> list:
    """As linhas liberadas de uma safra, um parquet por arquivo dela e lote de companhias, só com as colunas e as demonstrações das regras (e as linhas de ``only``, uma
    expressão). O tratamento é por companhia, e o corte em lotes não muda a linha."""
    root = Path(root)
    targets = sorted(set(pl.read_parquet(root / ingest.SELECTION)["company_id"].to_list()))
    found, paths = vintage.archives(folder), []
    for lot in range(lots):
        if not (part := set(targets[lot::lots])):
            continue
        reference = ingest.load_reference(root, part)
        for kind, year, path in found:
            frame = ingest.treat(path, kind, year, reference, f"{year}-01-01", f"{year}-12-31")
            if frame is None:
                continue
            frame = frame.filter(pl.col("statement_type").is_in(statements) & ~pl.col("document_id").cast(pl.String).is_in(list(ingest.CURATED_OUT)))
            if only is not None:
                frame = frame.filter(only)
            if frame.height:
                target.mkdir(parents=True, exist_ok=True)
                paths.append(target / f"{Path(folder).name}_{kind}_{year}_{lot}.parquet")
                atomic_write_parquet(paths[-1], frame.select(columns))
    return paths


def ready_rows(folder: Path) -> list:
    """Os parquets da pasta safra/ de uma saída anterior, só com o recibo de leitura inteira (READ), que run() grava no fim: sem ele, ou com arquivo a mais ou a
    menos, a pasta pode ser de uma leitura que parou, e "nenhuma regra nova" não valeria (revisão do PR 236, M1)."""
    receipt = folder / READ
    if not receipt.exists():
        raise SystemExit(f"{folder}: sem {READ}, o recibo da leitura inteira da safra")
    rows, paths = json.loads(receipt.read_text("utf8"))["arquivos"], sorted(folder.glob("*.parquet"))
    if {p.name: pl.scan_parquet(p).select(pl.len()).collect().item() for p in paths} != rows:
        raise SystemExit(f"{folder}: os arquivos não são os do recibo {READ}")
    return paths


def fresh_rows(root: Path, vintages: list, out: Path, statements: list, columns=COLUMNS, only=None) -> list:
    """Os parquets das linhas das safras em ``out``/safra, com o recibo da leitura inteira. No lugar de uma safra vale a pasta safra/ de uma saída anterior."""
    fresh = []
    for folder in map(Path, vintages):
        # sem o manifesto da safra, é a pasta safra/ de uma saída anterior: linhas já tratadas
        fresh += vintage_rows(root, folder, out / "safra", statements, columns=columns, only=only) if (folder / "manifest.json").exists() else ready_rows(folder)
    if vintages and not fresh:
        raise SystemExit("as safras dadas não trazem linha das companhias selecionadas")
    if own := [p for p in fresh if p.parent == out / "safra"]:
        rows = {p.name: pl.scan_parquet(p).select(pl.len()).collect().item() for p in own}
        (out / "safra" / READ).write_text(json.dumps({"safras": [Path(v).name for v in vintages], "lotes": LOTS, "arquivos": rows}, ensure_ascii=False, indent=1), encoding="utf8")
    return fresh


def _bucket(path: Path, statements: list, bucket: int, buckets: int) -> pl.DataFrame:
    return (pl.scan_parquet(path).filter(pl.col("statement_type").is_in(statements) & (pl.col("company_id").hash(7) % buckets == bucket)).select(COLUMNS)
            .with_columns(pl.col("document_id").cast(pl.String), pl.col("filing_version").cast(pl.Int64)).collect())


def _joined(paths: list, statements: list, bucket: int, buckets: int):
    parts = [f for p in paths if (f := _bucket(p, statements, bucket, buckets)).height]
    return pl.concat(parts, how="vertical_relaxed").unique("canonical_id", keep="first", maintain_order=True) if parts else None


def divergent(old: pl.DataFrame, new: pl.DataFrame) -> pl.DataFrame:
    """As linhas que as duas fontes têm com valor ou situação diferente."""
    keep = ["analytic_value", "quality_status"]
    j = old.select("canonical_id", "company_id", "document_id", *keep).join(new.select("canonical_id", *keep), on="canonical_id", how="inner", suffix="_safra")
    return j.filter(pl.any_horizontal(pl.col(c).ne_missing(pl.col(c + "_safra")) for c in keep))


def _bucket_hits(root: Path, released: list, fresh: list, statements: list, bucket: int, buckets: int) -> dict:
    """As linhas de um lote de companhias que as regras alcançam, com as divergentes e os ids que vêm da v17."""
    old, new = (_joined(paths, statements, bucket, buckets) for paths in (released, fresh))
    both = [f for f in (old, new) if f is not None]
    result = {"lidas": 0, "divergentes": divergent(old, new) if len(both) == 2 else None, "achadas": {}, "da_v17": set()}
    if not both:
        return result
    rows = pl.concat(both, how="vertical_relaxed").unique("canonical_id", keep="first", maintain_order=True)
    result["lidas"] = rows.height
    for name, module in KINDS.items():
        rule = module.settings(root)
        mine = rows.filter(pl.col("statement_type").is_in(rule["statements"]))
        hits = (module.contradicted if name == "zero_comparativo" else module.copied)(mine, rule)
        if hits.height:
            result["achadas"][name] = hits
            if old is not None:
                result["da_v17"] |= set(hits.join(old.select("canonical_id"), on="canonical_id", how="semi")["canonical_id"].to_list())
    return result


def _results(tasks: list, separate: bool):
    """O resultado de cada lote, em ordem; ``separate`` troca de processo a cada BUCKETS_PER_PROCESS lotes, para devolver a memória."""
    if not separate:
        yield from (_bucket_hits(*t) for t in tasks)
        return
    with ProcessPoolExecutor(1, mp_context=multiprocessing.get_context("spawn"), max_tasks_per_child=BUCKETS_PER_PROCESS) as pool:
        yield from pool.map(_bucket_hits, *zip(*tasks))


def generate(root: Path, released: list, fresh: list, out: Path, buckets: int = BUCKETS, separate: bool = False) -> dict:
    """Lê as linhas da v17 (``released``) e as das safras (``fresh``) e grava em ``out``, por regra, <regra>_linhas.csv e <regra>_regras_propostas.json; mais
    linhas_divergentes.csv e resumo.json."""
    root, out = Path(root), Path(out)
    out.mkdir(parents=True, exist_ok=True)
    settings = {name: module.settings(root) for name, module in KINDS.items()}
    absent = [str(KINDS[n].RULE) for n, rule in settings.items() if rule is None]
    if absent:
        raise SystemExit(f"falta {absent}")
    for path in [*released, *fresh]:
        missing = sorted(set(COLUMNS) - set(pl.scan_parquet(path).collect_schema().names()))
        if missing:
            raise SystemExit(f"{path}: faltam {missing}")
    statements = sorted({s for rule in settings.values() for s in rule["statements"]})
    found, clashes, read, old_ids = {name: [] for name in KINDS}, [], 0, set()
    tasks = [(root, released, fresh, statements, bucket, buckets) for bucket in range(buckets)]
    for bucket, part in enumerate(_results(tasks, separate)):
        read += part["lidas"]
        old_ids |= part["da_v17"]
        if part["divergentes"] is not None:
            clashes.append(part["divergentes"])
        for name, hits in part["achadas"].items():
            found[name].append(hits)
        print(f"lote {bucket + 1}/{buckets}: {part['lidas']} linhas", flush=True)
    clash = pl.concat(clashes) if clashes else pl.DataFrame({"canonical_id": []}, schema={"canonical_id": pl.String})
    clash.write_csv(out / "linhas_divergentes.csv")
    ruled = {r["match"].get("canonical_id") for r in vintage.release_catalog(root)["rules"]}
    summary = {"arquivos_v17": len(released), "arquivos_safra": len(fresh), "linhas_lidas": read, "linhas_divergentes": clash.height, "regras": {}}
    for name, module in KINDS.items():
        rule, version = settings[name], settings[name]["version"]
        hits = pl.concat(found[name], how="vertical_relaxed") if found[name] else None
        review = "-".join(re.search(r"_(\d{4})(\d{2})(\d{2})[a-z]?$", version).groups())  # a data da regra, não a do dia (revisão do PR 104, B3)
        proposed = module.rules(hits, rule, review, ruled) if hits is not None else []
        if hits is not None:
            hits.drop([c for c in hits.columns if hits[c].dtype == pl.List]).write_csv(out / f"{name}_linhas.csv")
        (out / f"{name}_regras_propostas.json").write_text(json.dumps({"version": version, "rules": proposed}, ensure_ascii=False, indent=1), encoding="utf8")
        fresh_rules = [r for r in proposed if r["match"]["canonical_id"] not in old_ids]
        summary["regras"][name] = {"linhas": 0 if hits is None else hits.height, "companhias": 0 if hits is None else hits["company_id"].n_unique(),
                                   "linhas_ja_com_regra": 0 if hits is None else hits.filter(pl.col("canonical_id").is_in(list(ruled))).height,
                                   "regras_novas": len(proposed), "regras_novas_em_documento_da_safra": len(fresh_rules),
                                   "regras_novas_em_documento_da_v17": len(proposed) - len(fresh_rules)}
    (out / "resumo.json").write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf8")
    return summary


def run(root: Path, vintages: list, out: Path, buckets: int = BUCKETS) -> dict:
    from marketdata.live.update import RELEASED_FILES, released_paths

    root, out = Path(root), Path(out)
    if out.exists() and any(out.iterdir()):
        raise SystemExit(f"{out} já tem arquivos: use uma pasta nova")
    released = released_paths(root)
    if len(released) != RELEASED_FILES:
        raise SystemExit(f"accounting_released: {len(released)} arquivos, esperados {RELEASED_FILES}")
    statements = sorted({s for module in KINDS.values() for s in (module.settings(root) or {"statements": []})["statements"]})
    fresh = fresh_rows(root, vintages, out, statements)
    summary = generate(root, released, fresh, out, buckets, separate=True)
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    return summary
