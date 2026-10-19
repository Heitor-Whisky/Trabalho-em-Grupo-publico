"""Limpeza geral de 19/10/2026, depois da v14.1: grupos A, B, D e a raiz, aprovados pelo pesquisador (o C, staging fora do projeto, é
removido à parte e registrado no LEIA_ME).

Executar da raiz: python data/maintenance/limpeza_20261019/executar_remocao.py [--simular]
Modelo: data/maintenance/limpeza_20261016/executar_remocao.py, com as mesmas proteções:
- alvos explícitos (ALVOS);
- não segue junções nem links (registra e deixa);
- só remove dentro do projeto;
- recusa arquivos versionados no git (esses saem por git rm, listados em git_rm.txt, e ficam no histórico);
- registra as pastas que negam acesso.
Grava removidos<sufixo>.parquet (sha256 de cada arquivo), erros<sufixo>.csv e resumo_execucao<sufixo>.json. Antes e depois, confere o
sha256 dos arquivos que ficam (FICAM) e o número de arquivos das pastas que ficam (PASTAS_FICAM).
Grupos:
- A: painéis longos (analytical_long.parquet) do PIT e do reapresentado das rodadas superadas v11.2, v12, v13 e v14. Ficam os painéis
  entregues (data/exports), as configurações, os comparadores, as lacunas e os demais arquivos de cada rodada; a rodada vigente é a v14.1;
- B: pastas PAINEL_FUNDAMENTOS_MESTRADO_*_export da raiz (intermediárias do Excel), __pycache__, .pytest_cache, .ruff_cache e debug.log;
- D: entregas anteriores à v12 em data/exports (bases didáticas v2 a v11.4, painéis v10a a v11.2 e os experimentos de setembro);
- R: planilhas superadas da raiz (Excel do painel v11.2 a v14; as planilhas de leitura e os manifestos são versionados e saem por git rm).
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
A = ROOT / "data/audits"
E = ROOT / "data/exports"
V141 = A / "v14_1_20261019"
FICAM = [V141 / "pit/reintegrado/analytical_long.parquet", V141 / "restated/reintegrado/analytical_long.parquet",
         V141 / "pit/reintegrado/analytical_wide.parquet", V141 / "pit/lacunas_final/celulas.parquet", V141 / "icpc09/regeneracao/analytical_long.parquet",
         A / "v14_20261019/pit/lacunas_final/celulas.parquet", A / "v14_20261019/pit/reintegrado/analytical_wide.parquet",
         A / "v12_20261016/documents_v12.parquet", A / "v12_20261016/current_candidate_accounts_v12.parquet",
         A / "didatico_v14_1_20261019/metadados_v14_1.parquet", A / "formacao_v14_1_20261019/resultado/painel_formacao.parquet",
         E / "v14_1_20261019/painel_fundamentos.parquet", E / "v14_1_20261019/painel_reapresentado.parquet",
         E / "mestrado_didatico_v14_1_20261019/base_principal.parquet", E / "mestrado_didatico_v14_1_criterios_anteriores_20261019/base_principal.parquet",
         E / "mestrado_didatico_v14_20261019/base_principal.parquet", E / "mestrado_didatico_v13_20261018/base_principal.parquet",
         ROOT / "PAINEL_FUNDAMENTOS_MESTRADO_v14_1.xlsx", ROOT / "BASE_ESTUDO_MESTRADO_v14_1.xlsx", ROOT / "data/current.json"]
PASTAS_FICAM = [V141 / "icpc09", V141 / "pit/lacunas_final", A / "formacao_v14_1_20261019/resultado", ROOT / "data/research/round5",
                ROOT / "data/research/round6", E / "mestrado_didatico_v14_1_20261019", E / "v14_1_20261019", E / "mestrado_didatico_v12_4_20261018",
                A / "revisao_v11_20261004/evidencias", ROOT / "data/generations/20260913T165537_8473f323"]
SKIP_DIRS = {".git", ".test_runs"}
caches = sorted(Path(d) / n for d, ds, _ in os.walk(ROOT) for n in ds
                if n in ("__pycache__", ".pytest_cache", ".ruff_cache") and not set(Path(d).relative_to(ROOT).parts) & SKIP_DIRS
                and not os.path.isjunction(os.path.join(d, n)) and not os.path.islink(os.path.join(d, n)))
OLD_EXPORTS = ["mestrado_20260916_200025", "mestrado_didatico_20260926_final", "mestrado_didatico_v2_20260927", "mestrado_didatico_v3_20260930",
               "mestrado_didatico_v3_sobre_v10b_20261001", "mestrado_didatico_v4_sobre_v10d_20261002", "mestrado_didatico_v5_datas_comuns_20261002",
               "mestrado_didatico_v6_classe_on_20261002", "mestrado_didatico_v7_20261002", "mestrado_didatico_v8_20261002",
               "mestrado_didatico_v9_20261003", "mestrado_didatico_v11_20261004", "mestrado_didatico_v11_1_20261004", "mestrado_didatico_v11_2_20261005",
               "mestrado_didatico_v11_3_20261006", "mestrado_didatico_v11_3_1_20261016", "mestrado_didatico_v11_4_20261016",
               "painel_unificado_20260926", "ttm_integrado_20260926", "v10a_20260930", "v10b_20260930", "v10c_20261001", "v10d_20261001",
               "v10f_20261002", "v10g_20261003", "v11_20261004", "v11_2_20261005"]
ALVOS = {
    "A_paineis_longos_superados": [A / v / r / "reintegrado/analytical_long.parquet" for v in ("v11_2_20261005", "v12_20261016", "v13_20261018", "v14_20261019")
                                   for r in ("pit", "restated")],
    "B_intermediarios_e_caches": sorted(ROOT.glob("PAINEL_FUNDAMENTOS_MESTRADO_*_export")) + caches + [ROOT / "debug.log"],
    "D_entregas_anteriores_v12": [E / n for n in OLD_EXPORTS],
    "R_planilhas_superadas": [ROOT / f"PAINEL_FUNDAMENTOS_MESTRADO_{v}.xlsx" for v in ("v11_2", "v12", "v13", "v14")],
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
        print(group, round(sizes[group] / 1e9, 3), "GB", flush=True)
    errors += [{"path": l, "error": "link ou junção encontrado: não seguido nem removido"} for l in links]
    errors += [{"path": d, "error": "acesso negado à listagem: não removido"} for d in denied]
    after = keep_state()
    pl.DataFrame(removed, schema={"grupo": pl.String, "path": pl.String, "bytes": pl.Int64, "sha256": pl.String}).write_parquet(OUT / f"removidos{suffix}.parquet")
    pl.DataFrame(errors, schema={"path": pl.String, "error": pl.String}).write_csv(OUT / f"erros{suffix}.csv")
    intact = all(v is not None for v in before[0].values()) and all(v is not None for v in before[1].values()) and before == after
    summary = {"simulacao": simulate, "grupos": list(ALVOS), "arquivos": len(removed), "gb_por_grupo": {g: round(s / 1e9, 3) for g, s in sizes.items()},
               "gb_total": round(sum(sizes.values()) / 1e9, 3), "erros": len(errors), "links_encontrados": len(links), "pastas_negadas": len(denied),
               "ficam_intactos": intact, "ficam_sha256": after[0], "pastas_ficam_arquivos": after[1]}
    (OUT / f"resumo_execucao{suffix}.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k not in ("ficam_sha256",)}, ensure_ascii=False))
    if not intact:
        raise SystemExit("um arquivo ou pasta que deveria ficar mudou ou não existe: ver ficam_sha256 e pastas_ficam_arquivos no resumo")


if __name__ == "__main__":
    main()
