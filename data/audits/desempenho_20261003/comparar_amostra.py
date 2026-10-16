"""Compara, célula a célula, as saídas de duas variantes da amostra de desempenho.

Executar da raiz: python data/audits/desempenho_20261003/comparar_amostra.py <variante_a> <variante_b> [--saida nome]

Para cada rodada (pit, restated, icpc09) compara todos os arquivos parquet das etapas (por companhia e
concatenados), da integração, da reintegração e das lacunas. A conferência lê cada arquivo em lotes pequenos
(as partições das companhias mais pesadas têm vários GB de trilha descomprimida) e guarda um hash por célula,
calculado no mesmo processo para os dois lados. Reporta esquema, número de linhas e, por coluna, quantas
células diferem, com as primeiras chaves divergentes. O resultado vai para comparacao_<a>_<b>.json.

O critério "idêntico" é: mesmos arquivos, mesmo esquema, mesmas linhas na mesma ordem e todas as células iguais.
Os hashes de arquivo (sha256 de manifestos e pontos de controle) não entram: mudam com o agrupamento de linhas
mesmo quando o conteúdo é igual.
"""
import argparse
import json
from pathlib import Path

import polars as pl
import pyarrow.parquet as pq

O = Path(__file__).resolve().parent
import sys
sys.path.insert(0, str(O))
from pastas import pasta
RUNS = ["pit", "restated", "icpc09"]
KEYS = ["company_id", "reference_date", "variable"]
SKIP = {"execution_identity.json", "regeneration_manifest.json", "regeneration_checkpoints.json", "checkpoints.json", "manifest.json"}
BATCH = 256
IGNORE = set()  # columns left out of the comparison (--ignorar-colunas), e.g. the lineage in phase 2
# Tables whose row order varied between two runs of the same code (03/10/2026: a join without
# maintain_order and a sort with ties); compared as sets of rows. The code was then made
# deterministic, but runs of the old code keep the varying order.
ORDER_FREE = {"regeneracao/analytical_wide.parquet", "lacunas/taxonomia.parquet"}


def compare_unordered(a, b):
    fa, fb = pl.read_parquet(a), pl.read_parquet(b)
    fa, fb = fa.drop([c for c in IGNORE if c in fa.columns]), fb.drop([c for c in IGNORE if c in fb.columns])
    out = {"rows": [fa.height, fb.height], "order_free": True}
    if fa.schema != fb.schema:
        out["schema"] = {"a": str(fa.schema), "b": str(fb.schema)}
        out["identical"] = False
        return out
    columns = [c for c, t in fa.schema.items() if not t.is_nested()]
    out["identical"] = fa.sort(columns, nulls_last=True).equals(fb.sort(columns, nulls_last=True))
    return out


def cell_hashes(path):
    """Per-cell 64-bit hashes (same seeds on both sides), plus key columns for reporting."""
    reader = pq.ParquetFile(path)
    names = [n for n in reader.schema_arrow.names if n not in IGNORE]
    keys = [k for k in KEYS if k in names]
    parts, key_parts = [], []
    for batch in reader.iter_batches(batch_size=BATCH, columns=names):
        frame = pl.from_arrow(batch)
        parts.append(frame.select(pl.all().hash(seed=7, seed_1=11, seed_2=13, seed_3=17)))
        if keys:
            key_parts.append(frame.select(keys).cast(pl.String))
    empty = pl.DataFrame(schema={n: pl.UInt64 for n in names})
    # Schema as polars reads it (what every consumer sees); the embedded Arrow metadata
    # differs between writers (e.g. string_view vs large_string) for the same content.
    schema = pl.Schema({n: t for n, t in pl.read_parquet_schema(path).items() if n not in IGNORE})
    return (pl.concat(parts) if parts else empty), (pl.concat(key_parts) if key_parts else None), schema


def compare_file(a, b):
    ha, ka, sa = cell_hashes(a)
    hb, _, sb = cell_hashes(b)
    out = {"rows": [ha.height, hb.height]}
    if sa != sb:
        out["schema"] = {"a": str(sa), "b": str(sb)}
        common = [c for c in ha.columns if c in hb.columns]
    else:
        common = ha.columns
    if ha.height != hb.height:
        out["identical"] = False
        return out
    diff = {}
    for c in common:
        bad = ha[c] != hb[c]
        n = int(bad.sum())
        if n:
            sample = ka.filter(bad).head(3).to_dicts() if ka is not None else []
            diff[c] = {"cells": n, "examples": sample}
    if diff:
        out["columns"] = diff
    out["identical"] = not diff and "schema" not in out
    return out


def fast_equal(a, b):
    """Column-by-column Arrow comparison (C++), aligned by row position across the two
    files' different row groupings; string types are cast to a common type first. Exact:
    a False here (which NaN values can also cause) falls back to the per-cell report."""
    ra, rb = pq.ParquetFile(a), pq.ParquetFile(b)
    kept = lambda path: {n: t for n, t in pl.read_parquet_schema(path).items() if n not in IGNORE}
    if ra.metadata.num_rows != rb.metadata.num_rows or list(kept(a).items()) != list(kept(b).items()):
        return False
    names = [n for n in ra.schema_arrow.names if n not in IGNORE]
    ita, itb = ra.iter_batches(batch_size=BATCH, columns=names), rb.iter_batches(batch_size=BATCH, columns=names)
    ba = bb = None
    oa = ob = 0
    while True:
        while ba is not None and oa >= ba.num_rows or ba is None:
            ba, oa = next(ita, None), 0
            if ba is None:
                break
        while bb is not None and ob >= bb.num_rows or bb is None:
            bb, ob = next(itb, None), 0
            if bb is None:
                break
        if ba is None or bb is None:
            return ba is None and bb is None
        n = min(ba.num_rows - oa, bb.num_rows - ob)
        for name in names:
            ca = ba.column(ba.schema.get_field_index(name)).slice(oa, n)
            cb = bb.column(bb.schema.get_field_index(name)).slice(ob, n)
            if ca.type != cb.type:
                cb = cb.cast(ca.type)
            if not ca.equals(cb):
                return False
        oa += n
        ob += n


def judge(args):
    rel, a, b, ignore = args
    IGNORE.clear(); IGNORE.update(ignore)  # worker processes start without the parent's setting
    if rel in ORDER_FREE:
        return rel, compare_unordered(a, b)
    if fast_equal(a, b):
        return rel, {"identical": True}
    return rel, compare_file(a, b)


def files(root):
    return sorted(p.relative_to(root).as_posix() for p in root.rglob("*.parquet")) if root.exists() else []


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("a")
    parser.add_argument("b")
    parser.add_argument("--saida")
    parser.add_argument("--rodadas", nargs="*", default=RUNS)
    parser.add_argument("--processos", type=int, default=3)
    parser.add_argument("--ignorar-colunas", nargs="*", default=[])
    parser.add_argument("--rodada-a", help="nome da pasta da rodada no lado A (ex.: pit_completo2 na v10f)")
    parser.add_argument("--rodada-b", help="nome da pasta da rodada no lado B")
    args = parser.parse_args()
    IGNORE.update(args.ignorar_colunas)
    report = {"a": args.a, "b": args.b, "ignored_columns": sorted(IGNORE), "runs": {}}
    all_ok = True
    for run in args.rodadas:
        ra, rb = pasta(args.a) / (args.rodada_a or run), pasta(args.b) / (args.rodada_b or run)
        fa, fb = files(ra), files(rb)
        result = {"only_a": sorted(set(fa) - set(fb)), "only_b": sorted(set(fb) - set(fa)), "files": {}}
        from concurrent.futures import ProcessPoolExecutor
        common = sorted(set(fa) & set(fb), key=lambda rel: -(ra / rel).stat().st_size)  # largest first
        with ProcessPoolExecutor(max_workers=args.processos) as pool:
            for rel, r in pool.map(judge, [(rel, ra / rel, rb / rel, sorted(IGNORE)) for rel in common]):
                if not r["identical"]:
                    result["files"][rel] = r
                print(run, rel, "ok" if r["identical"] else "DIFERENTE", flush=True)
        result["compared"] = len(set(fa) & set(fb))
        result["identical"] = not result["only_a"] and not result["only_b"] and not result["files"] and result["compared"] > 0
        all_ok &= result["identical"]
        report["runs"][run] = result
    report["identical"] = all_ok
    out = O / f"comparacao_{args.saida or args.a + '_' + args.b}.json"
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2, default=str), "utf8")
    print(json.dumps({"identical": all_ok, **{r: {"compared": v["compared"], "different": len(v["files"]),
          "only_a": len(v["only_a"]), "only_b": len(v["only_b"])} for r, v in report["runs"].items()}}, ensure_ascii=False))


if __name__ == "__main__":
    main()
