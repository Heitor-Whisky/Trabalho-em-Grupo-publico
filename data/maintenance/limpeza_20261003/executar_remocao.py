"""Limpeza aprovada em 03/10/2026 (depois da entrega v10f e da base didática v8).

Executar da raiz: python data/maintenance/limpeza_20261003/executar_remocao.py [--simular]
Alvos explícitos (ALVOS), nos grupos aprovados pelo pesquisador (A a F). Não segue junções nem links;
confere que cada caminho fica dentro da área permitida (projeto ou temporários das sessões do Claude)
e recusa arquivos versionados no git. Registra removidos.parquet, erros.csv e resumo_execucao.json.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

import polars as pl

ROOT = Path.cwd().resolve()
OUT = Path(__file__).resolve().parent
TEMP = Path(os.environ["TEMP"]).resolve()
CLAUDE = TEMP / "claude/c--Users-hcarr-OneDrive-Documentos-Mestrado-CI-NCIAS-E-DADOS-APLICADA-Trabalho-em-Grupo"
SESSION = CLAUDE / "02401a8a-3ca3-496f-82f6-245f1b639bc8"
V10F, V10D = ROOT / "data/audits/v10f_20261002", ROOT / "data/audits/v10d_20261001"
ALVOS = {
    "A_v10f_rodada_pit_descartada": [V10F / "pit_completo"],
    "B_v10f_linhagem_duplicada": [V10F / f"{run}/regeneracao/analytical_long.parquet" for run in ("pit_completo2", "restated_completo2")],
    "C_v10f_etapas_intermediarias": [V10F / f"{run}/regeneracao/{stage}" for run in ("pit_completo2", "restated_completo2")
                                     for stage in ("basic", "current", "legacy")],
    "D_v10d_rodadas": [V10D / f"{run}/{part}" for run in ("pit_completo", "restated_completo")
                       for part in ("reintegrado/analytical_long.parquet", "reintegrado/partitions", "regeneracao/integration_partitions")],
    "E_v10f_piloto": [V10F / "pit_piloto"],
    "F_temporarios": [ROOT / "PAINEL_FUNDAMENTOS_MESTRADO_v10d_export", ROOT / "PAINEL_FUNDAMENTOS_MESTRADO_v10f_export", SESSION / "scratchpad"]
                     + [d for d in sorted(CLAUDE.iterdir()) if d.is_dir() and d != SESSION],
}
KEEP_EMPTY = {SESSION / "scratchpad"}  # a pasta de rascunhos da sessão continua existindo, vazia
TRACKED = {os.path.normcase(str((ROOT / f).resolve())) for f in subprocess.run(
    ["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8").stdout.split("\0") if f}


def allowed(path):
    """Absolute, unresolved path strictly inside the project or the Claude temporaries."""
    absolute = os.path.normcase(os.path.abspath(path))
    return any(absolute.startswith(os.path.normcase(str(base)) + os.sep) for base in (ROOT, CLAUDE))


def walk_files(target, links):
    if target.is_file():
        yield target
        return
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
            if not allowed(target) or os.path.isjunction(target) or os.path.islink(target):
                errors.append({"path": str(target), "error": "fora da área permitida ou link"}); continue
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
            if target.is_dir() and not simulate:
                for d, _, _ in sorted(os.walk(target), key=lambda x: -len(x[0])):
                    try:
                        if allowed(d) and not os.path.isjunction(d) and not any(Path(d).iterdir()):
                            Path(d).rmdir()
                    except OSError:
                        pass
                for keep in KEEP_EMPTY:
                    if target == keep:
                        target.mkdir(exist_ok=True)
        print(group, round(sizes[group] / 2**30, 2), "GB", flush=True)
    if links:
        errors += [{"path": l, "error": "link ou junção encontrado: não seguido nem removido"} for l in links]
    suffix = "_simulacao" if simulate else ""
    pl.DataFrame(removed, schema={"grupo": pl.String, "path": pl.String, "bytes": pl.Int64}).write_parquet(OUT / f"removidos{suffix}.parquet")
    pl.DataFrame(errors, schema={"path": pl.String, "error": pl.String}).write_csv(OUT / f"erros{suffix}.csv")
    summary = {"simulacao": simulate, "arquivos": len(removed), "gb_por_grupo": {k: round(v / 2**30, 2) for k, v in sizes.items()},
               "gb_total": round(sum(sizes.values()) / 2**30, 2), "erros": len(errors), "links_encontrados": len(links)}
    (OUT / f"resumo_execucao{suffix}.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
