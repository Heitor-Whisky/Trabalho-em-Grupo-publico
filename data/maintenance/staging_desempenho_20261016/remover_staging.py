"""Remoção do staging da revisão de desempenho e qualidade de 16/10/2026 (regra: C:/motor_execucoes só guarda rodadas em curso).

Executar da raiz: python data/maintenance/staging_desempenho_20261016/remover_staging.py [--simular]
Proteções: alvos explícitos (ALVOS, cada um com o motivo); só dentro de C:/motor_execucoes; recusa junções e links (não segue nenhum);
o worktree do código anterior sai por git worktree remove. Antes de remover, confere que os registros citados existem no projeto.
Grava removidos<sufixo>.csv (arquivo, bytes) e resumo<sufixo>.json nesta pasta (sufixo _simulacao na simulação).
"""
import csv
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path.cwd().resolve()
HERE = Path(__file__).resolve().parent
STAGING = Path("C:/motor_execucoes")
D = "data/audits/desempenho_20261016"
ALVOS = [
    ("desempenho_20261016", "Rodada completa de conferência: idêntica à v11.2 oficial (data/audits/v11_2_20261005); registros copiados com sha256",
     [f"{D}/rodada_completa/conferencia_rodada.json", f"{D}/rodada_completa/registros/copia.json"]),
    ("piloto_desempenho", "Piloto do motor (PIT e reapresentado, 5 companhias); comparações registradas",
     [f"{D}/piloto/comparacao_pit.json", f"{D}/piloto/comparacao_restated.json"]),
    ("semente_0", "Piloto PIT da fase 4 (semente 0), usado hoje como referência do código anterior; comparação registrada",
     ["data/audits/melhorias_20261016/semente/comparacao_pilotos.json", f"{D}/piloto/comparacao_pit.json"]),
    ("semente_12345", "Piloto PIT da fase 4 (semente 12345); comparação registrada", ["data/audits/melhorias_20261016/semente/comparacao_pilotos.json"]),
    ("qualidade_teste", "Saída de teste do portão de qualidade; registro definitivo em data/audits/qualidade_20261016", ["data/audits/qualidade_20261016/LEIA_ME.md"]),
    ("perfil_base_c0", "Base v11.3.1 de teste (código da fase C sem as chaves novas), conferida idêntica à oficial", [f"{D}/LEIA_ME.md"]),
    ("perfil_base_c0.json", "Configuração da base de teste acima", [f"{D}/LEIA_ME.md"]),
    ("medir_reintegracao_antes", "Saídas da medição da reintegração (código anterior); sha256 registrado", [f"{D}/medicoes/reintegracao_antes.json"]),
    ("medir_reintegracao_depois", "Saídas da medição da reintegração (código novo); sha256 registrado", [f"{D}/medicoes/reintegracao_depois.json"]),
    ("travas_fase_a1.log", "Log das travas da fase A1, copiado", [f"{D}/travas_fase_a1/execucao.log"]),
    ("travas_final.log", "Log das travas finais, copiado", [f"{D}/travas_final/execucao.log"]),
]
WORKTREE = ("codigo_anterior", "Worktree do commit 1ae48a0, usado na medição controlada do motor", [f"{D}/medicoes/motor_antes.json"])


def inside(path):
    return os.path.normcase(os.path.abspath(path)).startswith(os.path.normcase(os.path.abspath(STAGING)) + os.sep)


def files_of(target):
    if os.path.isjunction(target) or os.path.islink(target):
        raise SystemExit(f"junção ou link: {target}")
    if target.is_file():
        return [(str(target), target.stat().st_size)]
    out = []
    for current, dirs, names in os.walk(target):
        for name in dirs:
            full = os.path.join(current, name)
            if os.path.isjunction(full) or os.path.islink(full):
                raise SystemExit(f"junção ou link: {full}")
        for name in names:
            full = os.path.join(current, name)
            if os.path.islink(full):
                raise SystemExit(f"link: {full}")
            out.append((full, os.path.getsize(full)))
    return out


def main():
    simulate = "--simular" in sys.argv
    suffix = "_simulacao" if simulate else ""
    removed, summary = [], []
    for name, reason, records in ALVOS + [WORKTREE]:
        target = STAGING / name
        missing = [r for r in records if not (ROOT / r).exists()]
        if missing:
            raise SystemExit(f"{name}: registro ausente no projeto: {missing}")
        if not target.exists():
            summary.append({"alvo": name, "motivo": reason, "situacao": "já ausente"})
            continue
        if not inside(target):
            raise SystemExit(f"fora do staging: {target}")
        files = files_of(target)
        size = sum(b for _, b in files)
        if not simulate:
            if (name, reason, records) == WORKTREE:
                # git may remove the folder and then fail on .git/worktrees/<name> (OneDrive lock): the folder must be gone either way
                subprocess.run(["git", "worktree", "remove", "--force", str(target)], cwd=ROOT)
                if target.exists():
                    raise SystemExit(f"o worktree {target} não foi removido")
                shutil.rmtree(ROOT / ".git/worktrees" / name, ignore_errors=True)
                subprocess.run(["git", "worktree", "prune"], cwd=ROOT, check=True)
            elif target.is_file():
                target.unlink()
            else:
                shutil.rmtree(target)
        removed += [{"arquivo": f, "bytes": b} for f, b in files]
        summary.append({"alvo": name, "motivo": reason, "registros": records, "arquivos": len(files), "gb": round(size / 1e9, 2),
                        "situacao": "simulado" if simulate else "removido"})
        print(name, len(files), "arquivos", round(size / 1e9, 2), "GB", "(simulado)" if simulate else "removido", flush=True)
    with (HERE / f"removidos{suffix}.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=["arquivo", "bytes"])
        writer.writeheader()
        writer.writerows(removed)
    total = round(sum(r["bytes"] for r in removed) / 1e9, 2)
    (HERE / f"resumo{suffix}.json").write_text(json.dumps({"alvos": summary, "arquivos": len(removed), "gb": total}, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({"arquivos": len(removed), "gb": total, "simulacao": simulate}, ensure_ascii=False))


if __name__ == "__main__":
    main()
