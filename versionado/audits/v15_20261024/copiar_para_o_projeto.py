"""Cópia da rodada contábil v15 para esta pasta, conferida por sha256.

Executar da raiz, depois de rodar_v15.sh: python data/audits/v15_20261024/copiar_para_o_projeto.py
PIT, reapresentado, ICPC 09 e registros do staging C:/motor_execucoes/v15_20261024, com o recorte da v12
(data/audits/v12_20261016/copiar_para_o_projeto.py, importado sem mudança de regra). Na v15 o reapresentado é refeito (controles v10,
curadoria C2, DFP 2026 e dicionário v15). Saída: copia_para_o_projeto.json. Falha se algum arquivo divergir.
"""
import importlib.util
import json
import shutil
from pathlib import Path

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
SOURCE = Path("C:/motor_execucoes/v15_20261024")
_spec = importlib.util.spec_from_file_location("copiar_v12", ROOT / "data/audits/v12_20261016/copiar_para_o_projeto.py")
C = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(C)
C.SOURCE, C.O = SOURCE, O


def selected():
    files = []
    for run in ("pit", "restated"):
        files += [f"{run}/reintegrado/{n}" for n in C.REINT_FILES]
        files += [f"{run}/regeneracao/{n}" for n in C.REGEN_FILES if (SOURCE / run / "regeneracao" / n).exists()]
        for gaps in ("lacunas", "lacunas_final"):
            folder = SOURCE / run / gaps
            if folder.exists():
                files += [p.relative_to(SOURCE).as_posix() for p in sorted(folder.rglob("*")) if p.is_file()]
    files += [p.relative_to(SOURCE).as_posix() for p in sorted((SOURCE / "icpc09" / "regeneracao").rglob("*")) if p.is_file()]
    files += [p.name for p in sorted(SOURCE.glob("*.log"))]
    missing = [f for f in files if not (SOURCE / f).exists()]
    if missing:
        raise SystemExit(f"arquivos ausentes no staging: {missing[:5]}")
    return files


def main():
    rows, different = [], []
    for name in selected():
        src = SOURCE / name
        dst = O / "rodada" / name if name.endswith(".log") else O / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        before = compute_file_sha256(src)
        shutil.copyfile(src, dst)
        after = compute_file_sha256(dst)
        rows.append({"arquivo": name, "sha256": before, "bytes": dst.stat().st_size})
        if before != after:
            different.append(name)
    (O / "copia_para_o_projeto.json").write_text(json.dumps({"origem": str(SOURCE), "arquivos": len(rows), "divergentes": different,
                                                              "lista": rows}, ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps({"arquivos": len(rows), "divergentes": len(different)}))
    if different:
        raise SystemExit("cópia divergente")


if __name__ == "__main__":
    main()
