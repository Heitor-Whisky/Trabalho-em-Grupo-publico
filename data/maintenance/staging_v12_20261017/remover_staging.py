"""Remoção do staging da v12 (17/10/2026; regra: C:/motor_execucoes só guarda rodadas em curso).

Executar da raiz: python data/maintenance/staging_v12_20261017/remover_staging.py [--simular]
Cópia adaptada de data/maintenance/staging_desempenho_20261016/remover_staging.py. Proteções: alvos explícitos (ALVOS, cada um com o
motivo); só dentro de C:/motor_execucoes; recusa junções e links (não segue nenhum). Antes de remover, confere que os registros citados
existem no projeto.
Grava removidos<sufixo>.csv (arquivo, bytes) e resumo<sufixo>.json nesta pasta (sufixo _simulacao na simulação).
"""
import csv
import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path.cwd().resolve()
HERE = Path(__file__).resolve().parent
STAGING = Path("C:/motor_execucoes")
D = "data/audits/v12_20261016"
ALVOS = [
    ("v12_20261016", "Rodada contábil completa da v12 (PIT, reapresentado e ICPC 09, 428 companhias): recorte guardado copiado para o projeto com "
     "sha256 idêntico; comparador v12 × v11.2 e release do painel v12 feitos a partir da cópia. Ficam de fora o painel longo da regeneração, "
     "as etapas por companhia e as partições (o mesmo recorte da v11.2)",
     [f"{D}/copia_para_o_projeto.json", f"{D}/comparacao_v12_v11_2.json", "data/exports/v12_20261017/manifest.json"]),
    ("v12_piloto", "Piloto da fase 1 (A0, A, B e B2, PIT e reapresentado, 26 companhias); comparações e medição da trilha registradas",
     [f"{D}/piloto/comparacao_piloto.json", f"{D}/piloto/trilha.json"]),
    ("v12_piloto_novas", "Piloto das companhias novas da fase 2 (GATE idêntico ao piloto B); configuração e registro no projeto",
     [f"{D}/piloto_novas/regeneracao.log", f"{D}/piloto_novas/run_pit_piloto_novas.json"]),
    ("v12_codigo_base", "Cópia do commit beaf48e (git archive) usada como código anterior (A0) do piloto; recuperável pelo git",
     [f"{D}/piloto/comparacao_piloto.json"]),
]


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
    for name, reason, records in ALVOS:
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
            if target.is_file():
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
