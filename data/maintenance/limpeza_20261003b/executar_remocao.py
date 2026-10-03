"""Limpeza aprovada em 03/10/2026, ao fim do trabalho de desempenho (data/audits/desempenho_20261003).

Executar da raiz: python data/maintenance/limpeza_20261003b/executar_remocao.py [--simular]
Remove as seis variantes de teste da amostra de desempenho. Os resultados delas (comparações, tempos, verificação das
referências, logs) estão em data/audits/desempenho_20261003 e no commit 5a61b63. Fica a rodada PIT completa de validação
(C:/motor_execucoes/desempenho_20261003/pit_completa), por decisão do pesquisador.
Mesmas proteções da limpeza de 03/10/2026: alvos explícitos, não segue junções nem links, só remove dentro do projeto ou
de C:/motor_execucoes, recusa arquivos versionados no git. Registra removidos.parquet, erros.csv e resumo_execucao.json.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import polars as pl

ROOT = Path.cwd().resolve()
OUT = Path(__file__).resolve().parent
DESEMPENHO = ROOT / "data/audits/desempenho_20261003"
MOTOR = Path("C:/motor_execucoes").resolve()
ALVOS = {
    "amostra_no_projeto": [DESEMPENHO / v for v in ("base", "base_repeticao", "novo1", "novo1b", "novo2")],
    "amostra_fora_do_onedrive": [MOTOR / "desempenho_20261003" / "novo2b"],
}
TRACKED = {os.path.normcase(str((ROOT / f).resolve())) for f in subprocess.run(
    ["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8").stdout.split("\0") if f}


def allowed(path):
    absolute = os.path.normcase(os.path.abspath(path))
    return any(absolute.startswith(os.path.normcase(str(base)) + os.sep) for base in (ROOT, MOTOR))


def walk_files(target, links):
    for d, dirs, names in os.walk(target):
        for name in list(dirs):
            full = os.path.join(d, name)
            if os.path.isjunction(full) or os.path.islink(full):
                links.append(full); dirs.remove(name)
        for name in names:
            full = os.path.join(d, name)
            if os.path.islink(full):
                links.append(full)
            else:
                yield Path(full)


def main():
    simulate = "--simular" in sys.argv
    removed, errors, links, sizes = [], [], [], {}
    for group, targets in ALVOS.items():
        sizes[group] = 0
        for target in targets:
            if not target.exists():
                errors.append({"path": str(target), "error": "inexistente"}); continue
            if not allowed(target) or os.path.isjunction(target) or os.path.islink(target) or not target.is_dir():
                errors.append({"path": str(target), "error": "fora da área permitida, link ou não é pasta"}); continue
            for f in walk_files(target, links):
                path = os.path.abspath(f)
                if not allowed(path) or os.path.normcase(path) in TRACKED:
                    errors.append({"path": path, "error": "protegido (fora da área ou versionado)"}); continue
                try:
                    size = os.stat(path).st_size
                    if not simulate:
                        os.unlink(path)
                    removed.append({"grupo": group, "path": path, "bytes": size}); sizes[group] += size
                except OSError as exc:
                    errors.append({"path": path, "error": str(exc)})
            if not simulate:
                for d, _, _ in sorted(os.walk(target), key=lambda x: -len(x[0])):
                    try:
                        if allowed(d) and not os.path.isjunction(d) and not any(Path(d).iterdir()):
                            Path(d).rmdir()
                    except OSError:
                        pass
        print(group, round(sizes[group] / 2**30, 2), "GiB", flush=True)
    errors += [{"path": l, "error": "link ou junção encontrado: não seguido nem removido"} for l in links]
    suffix = "_simulacao" if simulate else ""
    pl.DataFrame(removed, schema={"grupo": pl.String, "path": pl.String, "bytes": pl.Int64}).write_parquet(OUT / f"removidos{suffix}.parquet")
    pl.DataFrame(errors, schema={"path": pl.String, "error": pl.String}).write_csv(OUT / f"erros{suffix}.csv")
    summary = {"simulacao": simulate, "arquivos": len(removed), "gb_por_grupo": {k: round(v / 1e9, 2) for k, v in sizes.items()},
               "gb_total": round(sum(sizes.values()) / 1e9, 2), "erros": len(errors), "links_encontrados": len(links)}
    (OUT / f"resumo_execucao{suffix}.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
