"""Remoção do staging da v17 (30/10/2026; regra: C:/motor_execucoes só guarda rodadas em curso; autorizada pelo pesquisador).

Executar da raiz: python data/maintenance/staging_v17_20261030/remover_staging.py [--simular]
Cópia adaptada de data/maintenance/staging_v16_2_20261030/remover_staging.py. Proteções: alvos explícitos (ALVOS, cada um
com o motivo); só dentro de C:/motor_execucoes; recusa junções e links (não segue nenhum); confere que os registros citados existem no
projeto. A mais: antes de remover, refaz o sha256 dos arquivos de copia_para_o_projeto.json no projeto e no staging, e para se algum
divergir. rad_versoes_20261024 não é alvo.
Grava removidos<sufixo>.csv (arquivo, bytes) e resumo<sufixo>.json nesta pasta (sufixo _simulacao na simulação).
"""
import csv
import json
import os
import shutil
import sys
from pathlib import Path

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd().resolve()
HERE = Path(__file__).resolve().parent
STAGING = Path("C:/motor_execucoes")
D = "data/audits/v17_20261030"
ALVOS = [
    ("v17_20261030", "Rodada contábil completa da v17 (PIT, reapresentado e ICPC 09, 429 companhias): recorte guardado copiado para o projeto "
     "com sha256 idêntico; comparador v17 × v16.2 e release do painel v17 feitos a partir da cópia. Ficam de fora o painel longo da "
     "regeneração, as etapas por companhia e as partições (o mesmo recorte das versões anteriores)",
     [f"{D}/copia_para_o_projeto.json", f"{D}/comparacao_v17_v16_2.json", "data/exports/v17_20261030/manifest.json"]),
    ("v17_piloto", "Piloto do PIT das 16 companhias da v17; conferência registrada",
     [f"{D}/conferencia_piloto_v17.json", f"{D}/piloto_celulas_v17.parquet"]),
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


def confere_copia():
    """sha256 do registro da cópia contra o arquivo do projeto e o do staging."""
    rec = json.loads((ROOT / D / "copia_para_o_projeto.json").read_text("utf8"))
    source = STAGING / "v17_20261030"
    bad = []
    for item in rec["lista"]:
        name = item["arquivo"]
        # os logs da raiz do staging vão para rodada/ (copiar_para_o_projeto.py da v15)
        copy = ROOT / D / "rodada" / name if name.endswith(".log") and "/" not in name else ROOT / D / name
        for path in (copy, source / name):
            if not path.exists() or compute_file_sha256(path) != item["sha256"]:
                bad.append(str(path))
    if bad or rec["divergentes"]:
        raise SystemExit(f"cópia divergente: {bad[:5]} ({len(bad)})")
    print("cópia conferida nas duas pontas:", len(rec["lista"]), "arquivos", flush=True)
    return len(rec["lista"])


def main():
    simulate = "--simular" in sys.argv
    suffix = "_simulacao" if simulate else ""
    conferidos = confere_copia() if (STAGING / "v17_20261030").exists() else 0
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
    (HERE / f"resumo{suffix}.json").write_text(json.dumps({"alvos": summary, "arquivos": len(removed), "gb": total, "copia_conferida": conferidos},
                                                          ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps({"arquivos": len(removed), "gb": total, "simulacao": simulate}, ensure_ascii=False))


if __name__ == "__main__":
    main()
