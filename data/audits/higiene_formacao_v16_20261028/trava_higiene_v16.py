"""Trava da Fase 2 da v16 (higiene da formação): a formação e a base v15.5, refeitas com o código novo, saem iguais às entregues.

Executar da raiz, no P314: python data/audits/higiene_formacao_v16_20261028/trava_higiene_v16.py <pasta_temporaria>
1. Copia data/audits/formacao_v15_5_20261028/formacao_v15_5.json com os caminhos absolutos e a saída em <pasta>/formacao; roda a formação.
2. Copia examples/prepare_didactic_panel_v15_5.json com a formação de (1) no lugar da entregue e a saída em <pasta>/base; roda a base.
   Uma rodada já feita na pasta é reaproveitada.
3. Compara arquivo a arquivo com data/audits/formacao_v15_5_20261028/resultado e data/exports/mestrado_didatico_v15_5_20261028:
   - parquet e CSV como tabelas: nulos iguais, NaN e infinitos iguais a si mesmos, números com diferença absoluta ou relativa de até
     1e-12, linhas em qualquer ordem quando só a ordem difere (por_data.csv);
   - as colunas *_snapshot guardam o texto do caminho da configuração (relativo na entrega, absoluto aqui) e são comparadas pelo
     caminho resolvido;
   - JSON campo a campo, sem os campos de caminho, código e assinatura (os arquivos de saída são comparados um a um).
4. Se existir <pasta>/formacao_head (a mesma formação rodada com o código do commit anterior, numa cópia do pacote), compara as duas
   formações byte a byte: separa o que vem do código novo do que já vinha do ambiente (ruído de ponto flutuante das regressões).
Grava trava_higiene_v16.json nesta pasta. Nada é escrito em data/ além desse JSON e do log.
"""
import json
import math
import os
import subprocess
import sys
from pathlib import Path

import polars as pl

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
HERE = Path(__file__).resolve().parent
FORMATION_CFG = ROOT / "data/audits/formacao_v15_5_20261028/formacao_v15_5.json"
FORMATION_OUT = ROOT / "data/audits/formacao_v15_5_20261028/resultado"
BASE_CFG = ROOT / "examples/prepare_didactic_panel_v15_5.json"
BASE_OUT = ROOT / "data/exports/mestrado_didatico_v15_5_20261028"
VOLATILE = {"config", "inputs", "code", "code_identity", "code_sha256", "configuration_sha256", "config_sha256",
            "configuration_sha256_line_endings", "output", "outputs", "signature", "base"}
ENV = {"MKL_THREADING_LAYER": "sequential", "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
TOL = 1e-12


def absolute(value, base):
    if isinstance(value, list):
        return [absolute(v, base) for v in value]
    return str((base / value).resolve())


def run(args, log, done):
    if done.exists():
        return
    with open(log, "w", encoding="utf8") as f:
        r = subprocess.run([sys.executable, "-m", "marketdata", *args], cwd=ROOT, stdout=f, stderr=subprocess.STDOUT, env={**os.environ, **ENV})
    if r.returncode:
        raise SystemExit(f"falhou: {args} (ver {log})")


def snapshot_path(column):
    return column.map_elements(lambda v: str((FORMATION_CFG.parent / v).resolve()), return_dtype=pl.String)


def normalized(f):
    return f.with_columns(snapshot_path(pl.col(c)).alias(c) for c in f.columns if c.endswith("snapshot") and f.schema[c] == pl.String)


def cells_equal(x, y):
    if x.dtype.is_float() and y.dtype.is_float():
        diff = (x - y).abs()
        scale = pl.DataFrame({"x": x.abs(), "y": y.abs()}).max_horizontal()
        close = (diff <= TOL) | (diff <= TOL * scale)
        same =(x == y) | (x.is_null() & y.is_null()) | (x.is_nan() & y.is_nan()) | close
    else:
        same = (x == y) | (x.is_null() & y.is_null())
    return int((~same.fill_null(False)).sum())


def frames_equal(a, b):
    a, b = normalized(a), normalized(b)
    if a.columns != b.columns or a.height != b.height:
        return False, f"forma: {a.shape} {b.shape}; colunas iguais: {a.columns == b.columns}"
    if a.equals(b):
        return True, "identico"
    order = ""
    diffs = {c: cells_equal(a[c], b[c]) for c in a.columns if a[c].dtype == b[c].dtype and not a[c].equals(b[c])}
    diffs |= {c: "tipo" for c in a.columns if a[c].dtype != b[c].dtype}
    if any(diffs.values()):
        sa, sb = a.sort(a.columns, nulls_last=True), b.sort(b.columns, nulls_last=True)
        resorted = {c: cells_equal(sa[c], sb[c]) for c in sa.columns if sa[c].dtype == sb[c].dtype and not sa[c].equals(sb[c])}
        if not any(resorted.values()):
            diffs, order = resorted, "; linhas em outra ordem"
    bad = {c: n for c, n in diffs.items() if n}
    if bad:
        return False, "; ".join(f"{c}: {n} células" for c, n in bad.items())
    noisy = sorted(c for c, n in diffs.items() if a[c].dtype.is_float())
    return True, (f"igual dentro de {TOL:g} (ruído em {', '.join(noisy)})" if noisy else "igual após normalizar caminhos") + order


def json_equal(a, b, path=""):
    if isinstance(a, dict) and isinstance(b, dict):
        keys = (set(a) | set(b)) - VOLATILE
        return [d for k in sorted(keys) for d in (json_equal(a.get(k), b.get(k), f"{path}.{k}") if k in a and k in b else [f"{path}.{k} ausente"])]
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return [f"{path}: {len(a)} contra {len(b)} itens"]
        return [d for i, (x, y) in enumerate(zip(a, b)) for d in json_equal(x, y, f"{path}[{i}]")]
    if isinstance(a, float) and isinstance(b, float) and (math.isclose(a, b, rel_tol=TOL, abs_tol=TOL) or (math.isnan(a) and math.isnan(b))):
        return []
    return [] if a == b else [f"{path}: {str(a)[:60]} | {str(b)[:60]}"]


def compare(new, old):
    rows = []
    for f in sorted(p for p in new.rglob("*") if p.is_file()):
        rel = f.relative_to(new).as_posix()
        g = old / rel
        if not g.exists():
            rows.append({"arquivo": rel, "igual": False, "detalhe": "ausente na entrega"})
            continue
        if compute_file_sha256(f) == compute_file_sha256(g):
            ok, detail = True, "bytes iguais"
        elif f.suffix == ".parquet":
            ok, detail = frames_equal(pl.read_parquet(f), pl.read_parquet(g))
        elif f.suffix == ".csv":
            read = lambda p: pl.read_csv(p, infer_schema_length=None)
            ok, detail = frames_equal(read(f), read(g))
            detail = "CSV " + detail
        elif f.suffix == ".json":
            d = json_equal(json.loads(f.read_text("utf8")), json.loads(g.read_text("utf8")))
            ok, detail = not d, "igual fora dos campos de caminho, código e assinatura" if not d else "; ".join(d[:5])
        else:
            ok, detail = False, "bytes diferentes"
        rows.append({"arquivo": rel, "igual": ok, "detalhe": detail})
    return rows


def main(tmp):
    tmp = Path(tmp).resolve()
    tmp.mkdir(parents=True, exist_ok=True)
    fc = json.loads(FORMATION_CFG.read_text("utf8"))
    fc["inputs"] = {k: absolute(v, FORMATION_CFG.parent) for k, v in fc["inputs"].items()}
    fc["output"] = str(tmp / "formacao")
    (tmp / "formacao.json").write_text(json.dumps(fc, ensure_ascii=False, indent=1), encoding="utf8")
    run(["formation", str(tmp / "formacao.json")], tmp / "formacao.log", tmp / "formacao" / "manifest.json")
    bc = json.loads(BASE_CFG.read_text("utf8"))
    bc["inputs"] = {k: absolute(v, BASE_CFG.parent) for k, v in bc["inputs"].items()}
    swapped = {}
    for k, v in bc["inputs"].items():
        if isinstance(v, str) and Path(v).parent == FORMATION_OUT.resolve():
            bc["inputs"][k] = str(tmp / "formacao" / Path(v).name)
            swapped[k] = Path(v).name
    bc["output"] = str(tmp / "base")
    (tmp / "base.json").write_text(json.dumps(bc, ensure_ascii=False, indent=1), encoding="utf8")
    run(["prepare-estimation", str(tmp / "base.json")], tmp / "base.log", tmp / "base" / "manifest.json")
    res = {"formacao": compare(tmp / "formacao", FORMATION_OUT), "base": compare(tmp / "base", BASE_OUT), "insumos_trocados": swapped}
    head = tmp / "formacao_head"
    if (head / "manifest.json").exists():
        res["formacao_codigo_novo_contra_codigo_anterior"] = [
            {"arquivo": r["arquivo"], "bytes_iguais": compute_file_sha256(tmp / "formacao" / r["arquivo"]) == compute_file_sha256(head / r["arquivo"])}
            for r in res["formacao"] if r["arquivo"] != "manifest.json"]
    res["resumo"] = {k: {"arquivos": len(res[k]), "iguais": sum(r["igual"] for r in res[k])} for k in ("formacao", "base")}
    if "formacao_codigo_novo_contra_codigo_anterior" in res:
        x = res["formacao_codigo_novo_contra_codigo_anterior"]
        res["resumo"]["formacao_codigo_novo_contra_codigo_anterior"] = {"arquivos": len(x), "bytes_iguais": sum(r["bytes_iguais"] for r in x)}
    res["aprovada"] = all(r["igual"] for k in ("formacao", "base") for r in res[k])
    (HERE / "trava_higiene_v16.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps(res["resumo"], ensure_ascii=False), "aprovada:", res["aprovada"])
    for k in ("formacao", "base"):
        for r in res[k]:
            if not r["igual"] or r["detalhe"] not in ("bytes iguais",):
                print(k, r["arquivo"], "|", r["detalhe"])


if __name__ == "__main__":
    main(sys.argv[1])
