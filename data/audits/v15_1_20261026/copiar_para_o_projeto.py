"""Cópia da rodada contábil v15.1 para esta pasta, conferida por sha256.

Executar da raiz, depois de rodar_v15_1.sh: python data/audits/v15_1_20261026/copiar_para_o_projeto.py
PIT, ICPC 09 e registros do staging C:/motor_execucoes/v15_1_20261026, com o recorte da v12 (o mesmo da v15, sem o reapresentado, que
é o da v15). Saída: copia_para_o_projeto.json. Falha se algum arquivo divergir ou faltar.
"""
import importlib.util
from pathlib import Path

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
SOURCE = Path("C:/motor_execucoes/v15_1_20261026")
_spec = importlib.util.spec_from_file_location("copiar_v15", ROOT / "data/audits/v15_20261024/copiar_para_o_projeto.py")
C15 = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(C15)
C15.SOURCE = C15.C.SOURCE = SOURCE
C15.O = C15.C.O = O


def selected():
    C = C15.C
    files = [f"pit/reintegrado/{n}" for n in C.REINT_FILES]
    files += [f"pit/regeneracao/{n}" for n in C.REGEN_FILES if (SOURCE / "pit" / "regeneracao" / n).exists()]
    for gaps in ("lacunas", "lacunas_final"):
        files += [p.relative_to(SOURCE).as_posix() for p in sorted((SOURCE / "pit" / gaps).rglob("*")) if p.is_file()]
    files += [p.relative_to(SOURCE).as_posix() for p in sorted((SOURCE / "icpc09" / "regeneracao").rglob("*")) if p.is_file()]
    files += [p.name for p in sorted(SOURCE.glob("*.log"))]
    missing = [f for f in files if not (SOURCE / f).exists()]
    if missing:
        raise SystemExit(f"arquivos ausentes no staging: {missing[:5]}")
    return files


C15.selected = selected

if __name__ == "__main__":
    C15.main()
