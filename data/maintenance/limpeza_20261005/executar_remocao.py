"""Limpeza de 05/10/2026: o que ficou defasado depois da base v11.1 (grupos A, B e C aprovados pelo pesquisador).

Executar da raiz: python data/maintenance/limpeza_20261005/executar_remocao.py [--simular] [--grupos A,B,C] [--rodada nome]
Modelo: data/maintenance/limpeza_20261004b/executar_remocao.py. Alvos explícitos (ALVOS), um grupo por verificação de leitores
(ver LEIA_ME.md). Não segue junções nem links; confere que cada caminho fica dentro da área permitida (projeto ou temporários
das sessões do Claude); recusa arquivos versionados no git; registra as pastas que negam acesso em vez de pulá-las em silêncio.
Grava removidos<sufixo>.parquet (com sha256 de cada arquivo), erros<sufixo>.csv e resumo_execucao<sufixo>.json; o sufixo é
_simulacao e/ou _<rodada>. Antes de esvaziar o rascunho da sessão (C), copia os scripts .py e as notas .md para rascunho_scripts/.
Antes e depois, confere o sha256 dos arquivos que ficam (FICAM) e o número de arquivos das pastas que ficam (PASTAS_FICAM); se
algum mudar ou sumir, o resumo registra e o script termina com erro.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import polars as pl

ROOT = Path.cwd().resolve()
OUT = Path(__file__).resolve().parent
TEMP = Path(os.environ["TEMP"]).resolve()
CLAUDE = TEMP / "claude/c--Users-hcarr-OneDrive-Documentos-Mestrado-CI-NCIAS-E-DADOS-APLICADA-Trabalho-em-Grupo"
SESSION = CLAUDE / "02401a8a-3ca3-496f-82f6-245f1b639bc8"
V10G = ROOT / "data/audits/v10g_20261003"
# __pycache__ do projeto, fora da cópia arquivada por hash, das ferramentas e dos ambientes
PYCACHE_SKIP = {ROOT / "data/work/arquivo", ROOT / ".git", ROOT / ".test_runs", ROOT / ".audit_coleta_work"}
FICAM = [V10G / "pit/lacunas_final/celulas.parquet", V10G / "pit/reintegrado/manifest.json", V10G / "restated/reintegrado/manifest.json",
         V10G / "pit/reintegrado/analytical_wide.parquet", V10G / "pit/regeneracao/regeneration_manifest.json",
         V10G / "restated/regeneracao/regeneration_manifest.json", V10G / "pit/regeneracao/basic_config.json", V10G / "documents_v10g.parquet",
         ROOT / "data/audits/didatico_v9_20261003/metadados_v10g.parquet", ROOT / "data/exports/v10g_20261003/painel_fundamentos.parquet",
         ROOT / "data/exports/v11_20261004/painel_fundamentos.parquet", ROOT / "data/audits/v11_20261004/pit/reintegrado/analytical_long.parquet",
         ROOT / "data/audits/didatico_v11_20261004/metadados_v11.parquet"]
# pastas que ficam inteiras: as partições do PIT da v10g (lidas pelos scripts 01 e 03 do E07 da revisão v11), as rodadas da v11 e o ICPC 09
PASTAS_FICAM = [V10G / "pit/reintegrado/partitions", V10G / "icpc09", ROOT / "data/audits/v11_20261004/pit", ROOT / "data/audits/v11_20261004/restated"]


def pycaches():
    found = []
    for d, dirs, _ in os.walk(ROOT):
        here = Path(d)
        for name in list(dirs):
            full = here / name
            if os.path.isjunction(full) or os.path.islink(full) or full in PYCACHE_SKIP or name == "node_modules":
                dirs.remove(name)
            elif name == "__pycache__":
                found.append(full); dirs.remove(name)
    return sorted(found)


ALVOS = {
    "A_v10g_rodadas": [V10G / p for p in ("pit/reintegrado/analytical_long.parquet", "pit/regeneracao/integration_partitions",
                                           "restated/reintegrado/analytical_long.parquet", "restated/reintegrado/partitions",
                                           "restated/regeneracao/integration_partitions")],
    "B_exportador_caches": [p for p in sorted(ROOT.glob("PAINEL_FUNDAMENTOS_MESTRADO_*_export")) if p.is_dir()] + pycaches() + [ROOT / ".pytest_cache"],
    "C_rascunho_sessao": [SESSION / "scratchpad"],
}
KEEP_EMPTY = {SESSION / "scratchpad"}  # a pasta de rascunhos da sessão continua existindo, vazia
TRACKED = {os.path.normcase(str((ROOT / f).resolve())) for f in subprocess.run(
    ["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, text=True, encoding="utf-8").stdout.split("\0") if f}


def allowed(path):
    """Absolute, unresolved path strictly inside the project or the Claude temporaries."""
    absolute = os.path.normcase(os.path.abspath(path))
    return any(absolute.startswith(os.path.normcase(str(base)) + os.sep) for base in (ROOT, CLAUDE))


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


def save_scratch_scripts(scratch, suffix):
    """Verification and working scripts of the session (only .py and .md), kept before the scratchpad is emptied."""
    kept = []
    for d, dirs, names in os.walk(scratch):
        dirs[:] = [n for n in dirs if not (os.path.isjunction(os.path.join(d, n)) or os.path.islink(os.path.join(d, n)))]
        for name in names:
            if Path(name).suffix.lower() in (".py", ".md"):
                src = Path(d) / name
                dst = OUT / f"rascunho_scripts{suffix}" / src.relative_to(scratch)
                if dst.exists():
                    raise SystemExit(f"script já guardado, não sobrescrevo: {dst}")
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst); kept.append(str(dst.relative_to(ROOT)))
    return kept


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
    groups = sys.argv[sys.argv.index("--grupos") + 1].split(",") if "--grupos" in sys.argv else None
    run = sys.argv[sys.argv.index("--rodada") + 1] if "--rodada" in sys.argv else None
    alvos = {g: t for g, t in ALVOS.items() if groups is None or g.split("_")[0] in groups}
    suffix = ("_simulacao" if simulate else "") + (f"_{run}" if run else "")
    if not simulate and (OUT / f"removidos{suffix}.parquet").exists():
        raise SystemExit(f"removidos{suffix}.parquet já existe: use outra --rodada para não sobrescrever o registro")
    removed, errors, links, denied, sizes = [], [], [], [], {}
    before = keep_state()
    if "C_rascunho_sessao" in alvos and not simulate:
        print("scripts do rascunho guardados:", len(save_scratch_scripts(SESSION / "scratchpad", suffix)), flush=True)
    for group, targets in alvos.items():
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
                if target in KEEP_EMPTY:
                    target.mkdir(exist_ok=True)
        print(group, round(sizes[group] / 2**30, 3), "GiB", flush=True)
    errors += [{"path": l, "error": "link ou junção encontrado: não seguido nem removido"} for l in links]
    errors += [{"path": d, "error": "acesso negado à listagem: não removido"} for d in denied]
    after = keep_state()
    pl.DataFrame(removed, schema={"grupo": pl.String, "path": pl.String, "bytes": pl.Int64, "sha256": pl.String}).write_parquet(OUT / f"removidos{suffix}.parquet")
    pl.DataFrame(errors, schema={"path": pl.String, "error": pl.String}).write_csv(OUT / f"erros{suffix}.csv")
    intact = all(v is not None for v in before[0].values()) and all(v is not None for v in before[1].values()) and before == after
    summary = {"simulacao": simulate, "grupos": list(alvos), "arquivos": len(removed),
               "gib_por_grupo": {k: round(v / 2**30, 3) for k, v in sizes.items()}, "gb_por_grupo": {k: round(v / 1e9, 3) for k, v in sizes.items()},
               "gib_total": round(sum(sizes.values()) / 2**30, 3), "gb_total": round(sum(sizes.values()) / 1e9, 3),
               "erros": len(errors), "links_encontrados": len(links), "pastas_negadas": len(denied),
               "ficam_intactos": intact, "ficam_sha256": after[0], "pastas_ficam_arquivos": after[1]}
    (OUT / f"resumo_execucao{suffix}.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k not in ("ficam_sha256",)}, ensure_ascii=False))
    if not intact:
        raise SystemExit("um arquivo ou pasta que deveria ficar mudou ou não existe: ver ficam_sha256 e pastas_ficam_arquivos no resumo")


if __name__ == "__main__":
    main()
