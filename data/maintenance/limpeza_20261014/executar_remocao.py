"""Limpeza de 14/10/2026: rodadas contábeis da v11 superadas pela v11.2 (grupo A, o único aprovado pelo pesquisador).

Executar da raiz: python data/maintenance/limpeza_20261014/executar_remocao.py [--simular]
Modelo: data/maintenance/limpeza_20261005/executar_remocao.py, com as mesmas proteções:
- alvos explícitos (ALVOS);
- não segue junções nem links;
- só remove dentro do projeto;
- recusa arquivos versionados no git;
- registra as pastas que negam acesso.
Grava removidos<sufixo>.parquet (com sha256 de cada arquivo), erros<sufixo>.csv e resumo_execucao<sufixo>.json (sufixo _simulacao
na simulação). Antes e depois, confere o sha256 dos arquivos que ficam (FICAM) e o número de arquivos das pastas que ficam
(PASTAS_FICAM); se algum mudar ou sumir, o resumo registra e o script termina com erro.
Por que pode sair: as 368 companhias da v11 são idênticas, partição a partição, nos cinco conjuntos da rodada v11.2
(data/audits/v11_2_20261005/conferencia_368.json). Os leitores das rodadas da v11 (busca no projeto inteiro, ver LEIA_ME.md) só usam
pit/reintegrado/analytical_long.parquet e pit/lacunas_final, que ficam.
"""
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

import polars as pl

ROOT = Path.cwd().resolve()
OUT = Path(__file__).resolve().parent
V11 = ROOT / "data/audits/v11_20261004"
V112 = ROOT / "data/audits/v11_2_20261005"
FICAM = [V11 / "pit/reintegrado/analytical_long.parquet", V11 / "pit/lacunas_final/celulas.parquet", V11 / "documents_v11.parquet",
         V11 / "pit/reintegrado/manifest.json", V11 / "restated/reintegrado/manifest.json", V11 / "pit/reintegrado/analytical_wide.parquet",
         V11 / "pit/regeneracao/regeneration_manifest.json", V11 / "restated/regeneracao/regeneration_manifest.json",
         V11 / "pit/regeneracao/basic_config.json", ROOT / "data/audits/didatico_v11_20261004/metadados_v11.parquet",
         ROOT / "data/exports/v11_20261004/painel_fundamentos.parquet", ROOT / "data/exports/v11_2_20261005/painel_fundamentos.parquet",
         V112 / "conferencia_368.json"]
# pastas que ficam inteiras: o ICPC 09 da v11, as rodadas vigentes da v11.2 e as partições do PIT da v10g (lidas pelo E07 da revisão v11)
PASTAS_FICAM = [V11 / "icpc09", V11 / "pit/lacunas_final", V112 / "pit", V112 / "restated", V112 / "icpc09",
                ROOT / "data/audits/v10g_20261003/pit/reintegrado/partitions"]
ALVOS = {
    "A_v11_rodadas": [V11 / p for p in ("pit/regeneracao/integration_partitions", "pit/reintegrado/partitions",
                                         "restated/regeneracao/integration_partitions", "restated/reintegrado/partitions",
                                         "restated/reintegrado/analytical_long.parquet")],
}
TRACKED = {os.path.normcase(str((ROOT / f).resolve())) for f in subprocess.run(
    ["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8").stdout.split("\0") if f}


def allowed(path):
    """Absolute, unresolved path strictly inside the project."""
    return os.path.normcase(os.path.abspath(path)).startswith(os.path.normcase(str(ROOT)) + os.sep)


def walk_files(target, links, denied):
    if target.is_file():
        yield target
        return
    for d, dirs, names in os.walk(target, onerror=lambda e: denied.append(e.filename)):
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


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(8 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def keep_state():
    files = {str(p.relative_to(ROOT)): sha256(p) if p.exists() else None for p in FICAM}
    folders = {str(p.relative_to(ROOT)): sum(len(n) for _, _, n in os.walk(p)) if p.exists() else None for p in PASTAS_FICAM}
    return files, folders


def main():
    simulate = "--simular" in sys.argv
    suffix = "_simulacao" if simulate else ""
    if not simulate and (OUT / "removidos.parquet").exists():
        raise SystemExit("removidos.parquet já existe: a remoção já foi feita")
    removed, errors, links, denied, sizes = [], [], [], [], {}
    before = keep_state()
    for group, targets in ALVOS.items():
        sizes[group] = 0
        for target in targets:
            if not target.exists():
                errors.append({"path": str(target), "error": "inexistente"}); continue
            if not allowed(target) or os.path.isjunction(target) or os.path.islink(target):
                errors.append({"path": str(target), "error": "fora da área permitida ou link"}); continue
            for f in walk_files(target, links, denied):
                path = os.path.abspath(f)
                if not allowed(path) or os.path.normcase(path) in TRACKED:
                    errors.append({"path": path, "error": "protegido (fora da área ou versionado)"}); continue
                try:
                    size, digest = os.stat(path).st_size, None
                    if not simulate:
                        digest = sha256(path)
                        os.unlink(path)
                    removed.append({"grupo": group, "path": path, "bytes": size, "sha256": digest}); sizes[group] += size
                except OSError as exc:
                    errors.append({"path": path, "error": str(exc)})
            if target.is_dir() and not simulate:
                for d, _, _ in sorted(os.walk(target), key=lambda x: -len(x[0])):
                    try:
                        if allowed(d) and not os.path.isjunction(d) and not any(Path(d).iterdir()):
                            Path(d).rmdir()
                    except OSError:
                        pass  # pastas vazias com ponto de reanálise do OneDrive: o Windows pode negar; não ocupam espaço
        print(group, round(sizes[group] / 2**30, 3), "GiB", flush=True)
    errors += [{"path": l, "error": "link ou junção encontrado: não seguido nem removido"} for l in links]
    errors += [{"path": d, "error": "acesso negado à listagem: não removido"} for d in denied]
    after = keep_state()
    pl.DataFrame(removed, schema={"grupo": pl.String, "path": pl.String, "bytes": pl.Int64, "sha256": pl.String}).write_parquet(OUT / f"removidos{suffix}.parquet")
    pl.DataFrame(errors, schema={"path": pl.String, "error": pl.String}).write_csv(OUT / f"erros{suffix}.csv")
    intact = all(v is not None for v in before[0].values()) and all(v is not None for v in before[1].values()) and before == after
    summary = {"simulacao": simulate, "grupos": list(ALVOS), "arquivos": len(removed),
               "gib_total": round(sum(sizes.values()) / 2**30, 3), "gb_total": round(sum(sizes.values()) / 1e9, 3),
               "erros": len(errors), "links_encontrados": len(links), "pastas_negadas": len(denied),
               "ficam_intactos": intact, "ficam_sha256": after[0], "pastas_ficam_arquivos": after[1]}
    (OUT / f"resumo_execucao{suffix}.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "ficam_sha256"}, ensure_ascii=False))
    if not intact:
        raise SystemExit("um arquivo ou pasta que deveria ficar mudou ou não existe: ver ficam_sha256 e pastas_ficam_arquivos no resumo")


if __name__ == "__main__":
    main()
