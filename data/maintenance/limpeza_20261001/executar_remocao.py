"""Executa a limpeza aprovada em 01/10/2026 (quatro categorias do plano_remocao).

Executar da raiz: python data/maintenance/limpeza_20261001/executar_remocao.py
Preserva: manter.txt (fecho de dependências + política), arquivos versionados no
git, data/analysis, data/work, data/maintenance, a geração ativa do extrator e
.test_runs/round11_env. Registra removidos.parquet, erros.csv e resumo_execucao.json.
"""
import json
import os
import subprocess
from pathlib import Path

import polars as pl

ROOT = Path.cwd().resolve()
OUT = Path(__file__).resolve().parent
KEEP = {(ROOT / line).resolve() for line in (OUT / "manter.txt").read_text(encoding="utf-8").splitlines() if line}
KEEP_DIRS = [k for k in KEEP if k.is_dir()]
TRACKED = {(ROOT / f).resolve() for f in subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, text=True,
                                                         encoding="utf-8").stdout.split("\0") if f}
CURRENT = json.loads((ROOT / "data/current.json").read_text(encoding="utf-8"))["generation"]
PROTECTED = [ROOT / "data/analysis", ROOT / "data/work", ROOT / "data/maintenance", ROOT / ".test_runs/round11_env",
             ROOT / "data/generations" / CURRENT]
ROOT_EXCEL_KEEP = {"PAINEL_FUNDAMENTOS_MESTRADO_v9.xlsx", "PAINEL_FUNDAMENTOS_MESTRADO_v10b.xlsx"}


def keep(path):
    return (path in KEEP or path in TRACKED or any(d in path.parents for d in KEEP_DIRS)
            or any(p == path or p in path.parents for p in PROTECTED))


def units():
    for area in ["data/audits", "data/exports", "data/research", "data/generations"]:
        yield from sorted((ROOT / area).iterdir())
    yield ROOT / ".test_runs"
    for name in sorted(os.listdir(ROOT)):
        if name.startswith("PAINEL_FUNDAMENTOS_MESTRADO") and name not in ROOT_EXCEL_KEEP:
            yield ROOT / name


def inside(path):
    """Absolute, unresolved path strictly inside the project (never follows links)."""
    absolute = os.path.normcase(os.path.abspath(path))
    return absolute.startswith(os.path.normcase(str(ROOT)) + os.sep)


def walk_files(unit, links):
    """Files of a unit without descending into junctions or symlinks (recorded separately)."""
    if unit.is_file():
        yield unit
        return
    for d, dirs, names in os.walk(unit):
        for name in list(dirs):
            full = os.path.join(d, name)
            if os.path.isjunction(full) or os.path.islink(full):
                links.append(Path(full))
                dirs.remove(name)
        for name in names:
            full = os.path.join(d, name)
            if not os.path.islink(full):
                yield Path(full)


def main():
    removed, errors, links = [], [], []
    for unit in units():
        for f in walk_files(unit, links):
            path = Path(os.path.abspath(f))
            if keep(path) or not inside(path):
                continue
            try:
                size = path.stat().st_size
                path.unlink()
                removed.append({"path": str(path.relative_to(ROOT)), "bytes": size})
            except OSError as exc:
                errors.append({"path": str(path.relative_to(ROOT)), "error": str(exc)})
        print(unit.relative_to(ROOT), len(removed), flush=True)
    # Junctions inside removed folders: delete only the link entry, never its target.
    removed_links = []
    for link in links:
        if keep(Path(os.path.abspath(link))) or not inside(link):
            continue
        target = os.path.realpath(link)
        try:
            os.rmdir(link)
            removed_links.append({"link": str(link.relative_to(ROOT)), "target_preserved": os.path.exists(target)})
        except OSError as exc:
            errors.append({"path": str(link.relative_to(ROOT)), "error": str(exc)})
    for unit in units():
        if unit.is_dir():
            for d, _, _ in sorted(os.walk(unit), key=lambda x: -len(x[0])):
                try:
                    if inside(d) and not os.path.isjunction(d) and not any(Path(d).iterdir()):
                        Path(d).rmdir()
                except OSError:
                    pass
    frame = pl.DataFrame(removed, schema={"path": pl.String, "bytes": pl.Int64})
    frame.write_parquet(OUT / "removidos.parquet")
    pl.DataFrame(errors, schema={"path": pl.String, "error": pl.String}).write_csv(OUT / "erros.csv")
    summary = {"arquivos_removidos": frame.height, "gb_removidos": round((frame["bytes"].sum() or 0) / 2**30, 2), "erros": len(errors),
               "juncoes_removidas_sem_tocar_destino": removed_links,
               "observacao": ("Primeira execução interrompida: seguiu uma junção e apagou um arquivo externo "
                              "(C:/Users/hcarr/.cache/codex-runtimes/codex-primary-runtime/dependencies/node/node_modules/.modules.yaml); "
                              "removeu ~26 GB do projeto sem registrar a lista. Esta execução não segue junções."),
               "preservados": {"fecho": len(KEEP), "versionados_git": len(TRACKED), "protegidos": [str(p.relative_to(ROOT)) for p in PROTECTED]}}
    (OUT / "resumo_execucao.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "preservados"}, ensure_ascii=False))


if __name__ == "__main__":
    main()
