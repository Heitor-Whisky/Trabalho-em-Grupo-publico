"""Limpeza de 04/10/2026 (b): o que deixou de ser necessário depois da base v9 e do painel v10g.

Executar da raiz: python data/maintenance/limpeza_20261004b/executar_remocao.py [--simular] [--grupos A,C,...] [--rodada nome]
Alvos explícitos (ALVOS), um grupo por verificação de leitores (ver LEIA_ME.md). Não segue junções nem links;
confere que cada caminho fica dentro da área permitida (projeto ou temporários das sessões do Claude), recusa
arquivos versionados no git e registra as pastas que negam acesso em vez de pulá-las em silêncio.
Grava removidos<sufixo>.parquet (com sha256 de cada arquivo), erros<sufixo>.csv e resumo_execucao<sufixo>.json; o
sufixo é _simulacao e/ou _<rodada>. Antes de apagar as saídas das travas (D), copia os manifest.json e summary.json
delas para travas_manifestos/. Antes e depois, confere o sha256 dos arquivos que ficam e são lidos pela entrega v10g
(FICAM); se algum mudar ou sumir, o resumo registra e o script termina com erro.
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
V10F = ROOT / "data/audits/v10f_20261002"
TRAVAS = [ROOT / "data/audits/didatico_v9_20261003/travas", ROOT / "data/audits/didatico_v8_20261002/travas"]
# só em data/, fora da cópia arquivada por hash (data/work/arquivo/20260926/rascunhos_legados)
PYCACHE_SKIP = [ROOT / "data/work/arquivo"]
# pastas acessíveis de .test_runs sem nenhum arquivo (esqueletos da limpeza de 01/10); round11_env e as negadas ficam
TEST_RUNS_EMPTY = ["round11_smoke", "round11_standalone", "wheels", "basics_artifact", "basics_resume_authorized",
                   "basics_verified", "didactic_pre_documentation_label", "didactic_prototype_20260926",
                   "didactic_v2_import_check_01", "documented_export_runtime", "documented_text_smoke", "operational_yahoo_cache"]
FICAM = [V10F / "pit_completo2/lacunas_final/celulas.parquet", V10F / "pit_completo2/reintegrado/manifest.json",
         V10F / "restated_completo2/reintegrado/manifest.json", V10F / "pit_completo2/regeneracao/regeneration_manifest.json",
         V10F / "restated_completo2/regeneracao/regeneration_manifest.json", V10F / "documents_v10f.parquet",
         ROOT / "data/audits/didatico_v8_20261002/metadados_v10f.parquet",
         ROOT / "data/research/round14/universo_v9.parquet", ROOT / "data/research/cotahist_b3_recuperadas_20261003/cotacoes.parquet",
         ROOT / "data/research/cotahist_b3_20261002/cotacoes.parquet"]


def pycaches():
    found = []
    for d, dirs, _ in os.walk(ROOT / "data"):
        here = Path(d)
        for name in list(dirs):
            full = here / name
            if os.path.isjunction(full) or os.path.islink(full) or any(full == s for s in PYCACHE_SKIP):
                dirs.remove(name)
            elif name == "__pycache__":
                found.append(full); dirs.remove(name)
    return sorted(found)


ALVOS = {
    "A_v10f_rodadas": [V10F / f"{run}/{part}" for run in ("pit_completo2", "restated_completo2")
                       for part in ("reintegrado/analytical_long.parquet", "reintegrado/partitions", "regeneracao/integration_partitions")],
    "B_test_runs_vazias": [ROOT / ".test_runs" / name for name in TEST_RUNS_EMPTY],
    "C_exportador_excel": [ROOT / f"PAINEL_FUNDAMENTOS_MESTRADO_{v}_export" for v in ("v10c", "v10g", "v10a", "v6", "v7", "v8", "v9")],
    "D_travas_saidas": [p for t in TRAVAS for p in sorted(t.glob("saida_*"))] + [ROOT / "data/audits/didatico_v5_20261002/trava_v4/saida"],
    "E_caches": [ROOT / "data/research/round14/cotahist/anos", ROOT / "data/research/cotahist_b3_recuperadas_20261003/anos",
                 ROOT / "data/research/cotahist_b3_20261002/anos"] + pycaches(),
    "F_rascunho_sessao": [SESSION / "scratchpad"],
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


def save_trava_manifests(targets, suffix):
    """Run identity of each trava output (only inside saida_*): keep manifest.json and summary.json."""
    kept = []
    for target in targets:
        for name in ("manifest.json", "summary.json"):
            src = target / name
            if src.exists():
                dst = OUT / f"travas_manifestos{suffix}" / target.parent.parent.name / target.name / name
                if dst.exists():
                    raise SystemExit(f"manifesto já guardado, não sobrescrevo: {dst}")
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dst); kept.append(str(dst.relative_to(ROOT)))
    return kept


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(8 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def keep_hashes():
    return {str(p.relative_to(ROOT)): sha256(p) if p.exists() else None for p in FICAM}


def main():
    simulate = "--simular" in sys.argv
    groups = sys.argv[sys.argv.index("--grupos") + 1].split(",") if "--grupos" in sys.argv else None
    run = sys.argv[sys.argv.index("--rodada") + 1] if "--rodada" in sys.argv else None
    alvos = {g: t for g, t in ALVOS.items() if groups is None or g.split("_")[0] in groups}
    suffix = ("_simulacao" if simulate else "") + (f"_{run}" if run else "")
    if not simulate and (OUT / f"removidos{suffix}.parquet").exists():
        raise SystemExit(f"removidos{suffix}.parquet já existe: use outra --rodada para não sobrescrever o registro")
    removed, errors, links, denied, sizes = [], [], [], [], {}
    before = keep_hashes()
    if "D_travas_saidas" in alvos and not simulate:
        print("manifestos das travas guardados:", len(save_trava_manifests(alvos["D_travas_saidas"], suffix)), flush=True)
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
        print(group, round(sizes[group] / 2**30, 3), "GB", flush=True)
    errors += [{"path": l, "error": "link ou junção encontrado: não seguido nem removido"} for l in links]
    errors += [{"path": d, "error": "acesso negado à listagem: não removido"} for d in denied]
    after = keep_hashes()
    pl.DataFrame(removed, schema={"grupo": pl.String, "path": pl.String, "bytes": pl.Int64, "sha256": pl.String}).write_parquet(OUT / f"removidos{suffix}.parquet")
    pl.DataFrame(errors, schema={"path": pl.String, "error": pl.String}).write_csv(OUT / f"erros{suffix}.csv")
    summary = {"simulacao": simulate, "grupos": list(alvos), "arquivos": len(removed),
               "gb_por_grupo": {k: round(v / 2**30, 3) for k, v in sizes.items()},
               "gb_total": round(sum(sizes.values()) / 2**30, 3), "erros": len(errors), "links_encontrados": len(links),
               "pastas_negadas": len(denied),
               "ficam_intactos": all(v is not None for v in before.values()) and before == after, "ficam_sha256": after}
    (OUT / f"resumo_execucao{suffix}.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "ficam_sha256"}, ensure_ascii=False))
    if not summary["ficam_intactos"]:
        raise SystemExit("um arquivo que deveria ficar mudou ou não existe: ver ficam_sha256 no resumo")


if __name__ == "__main__":
    main()
