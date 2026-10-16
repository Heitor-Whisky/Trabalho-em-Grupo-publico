"""Limpeza profunda de 16/10/2026, antes da v12: grupos A a E, todos aprovados pelo pesquisador.

Executar da raiz: python data/maintenance/limpeza_20261016/executar_remocao.py [--simular]
Modelo: data/maintenance/limpeza_20261014/executar_remocao.py, com as mesmas proteções:
- alvos explícitos (ALVOS);
- não segue junções nem links (registra e deixa);
- só remove dentro do projeto;
- recusa arquivos versionados no git;
- registra as pastas que negam acesso.
Grava removidos<sufixo>.parquet (sha256 de cada arquivo), erros<sufixo>.csv e resumo_execucao<sufixo>.json. Antes e depois, confere o
sha256 dos arquivos que ficam (FICAM) e o número de arquivos das pastas que ficam (PASTAS_FICAM).
Grupos:
- A: partições da integração e da reintegração da rodada v11.2 (PIT e reapresentado). Ficam os painéis longos e largos, as lacunas, os
  manifestos, as contas candidatas, os documentos e o ICPC 09, que a entrega v11.2, as bases e o catálogo leem;
- B: painel longo do PIT da v11 e partições do PIT da v10g (só lidos por scripts históricos); ficam lacunas, painéis largos e manifestos;
- C: saídas refeitas na verificação de 16/10 (release-panel, semente, extends); as comparações ficam em JSON;
- D: Excel do painel v9 a v11 (fica o v11.2), pastas *_export da raiz, gerações vazias, __pycache__ e .pytest_cache;
- E: .test_runs/round11_env (ambiente de teste antigo; o atual é o P314).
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
V112 = A / "v11_2_20261005"
FICAM = [V112 / "pit/reintegrado/analytical_long.parquet", V112 / "restated/reintegrado/analytical_long.parquet",
         V112 / "pit/reintegrado/analytical_wide.parquet", V112 / "restated/reintegrado/analytical_wide.parquet",
         V112 / "pit/lacunas_final/celulas.parquet", V112 / "documents_v11_2.parquet", V112 / "current_candidate_accounts_v11_2.parquet",
         V112 / "pit/regeneracao/regeneration_manifest.json", V112 / "conferencia_368.json",
         A / "v11_20261004/pit/lacunas_final/celulas.parquet", A / "v11_20261004/pit/reintegrado/analytical_wide.parquet",
         A / "v10g_20261003/pit/lacunas_final/celulas.parquet", A / "didatico_v11_2_20261005/metadados_v11_2.parquet",
         ROOT / "data/exports/v11_2_20261005/painel_fundamentos.parquet", ROOT / "data/exports/v11_2_20261005/painel_reapresentado.parquet",
         ROOT / "data/exports/mestrado_didatico_v11_4_20261016/base_principal.parquet", ROOT / "PAINEL_FUNDAMENTOS_MESTRADO_v11_2.xlsx",
         ROOT / "BASE_ESTUDO_MESTRADO_v11_4.xlsx", ROOT / "data/current.json"]
PASTAS_FICAM = [V112 / "icpc09", V112 / "pit/lacunas_final", A / "formacao_v11_2_20261005/resultado", ROOT / "data/research/round5",
                ROOT / "data/research/round3", ROOT / "data/generations/20260913T165537_8473f323", ROOT / "data/exports/mestrado_didatico_v11_4_20261016",
                A / "revisao_v11_20261004/evidencias"]
SKIP_DIRS = {".git", ".test_runs"}
pycache = sorted(Path(d) / n for d, ds, _ in os.walk(ROOT) for n in ds
                 if n in ("__pycache__",) and not set(Path(d).relative_to(ROOT).parts) & SKIP_DIRS
                 and not os.path.isjunction(os.path.join(d, n)))
ALVOS = {
    "A_v11_2_particoes": [V112 / p for p in ("pit/regeneracao/integration_partitions", "pit/reintegrado/partitions",
                                             "restated/regeneracao/integration_partitions", "restated/reintegrado/partitions")],
    "B_rodadas_superadas": [A / "v11_20261004/pit/reintegrado/analytical_long.parquet", A / "v10g_20261003/pit/reintegrado/partitions"],
    "C_reproducoes_20261016": [A / "melhorias_20261016/release/saida_v11_2", A / "melhorias_20261016/semente/base_semente_12345",
                               A / "melhorias_20261016/extends/base_v11_3_1_por_extends"],
    "D_excel_antigos_e_caches": [ROOT / f"PAINEL_FUNDAMENTOS_MESTRADO_{v}.xlsx" for v in ("v9", "v10d", "v10f", "v10g", "v11")]
                                + sorted(ROOT.glob("PAINEL_FUNDAMENTOS_MESTRADO_*_export")) + [ROOT / ".pytest_cache"]
                                + [p for p in sorted((ROOT / "data/generations").iterdir()) if p.name != "20260913T165537_8473f323"] + pycache,
    "E_round11_env": [ROOT / ".test_runs/round11_env"],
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
