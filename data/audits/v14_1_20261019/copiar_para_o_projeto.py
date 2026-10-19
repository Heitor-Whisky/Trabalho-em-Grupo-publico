"""Cópia da rodada contábil v14.1 para esta pasta, conferida por sha256.

Executar da raiz, depois de rodar_v14_1.sh e da auditoria final de lacunas: python data/audits/v14_1_20261019/copiar_para_o_projeto.py
- PIT, ICPC 09 e registros: do staging C:/motor_execucoes/v14_1_20261019, com o recorte da v12 (data/audits/v12_20261016/copiar_para_o_projeto.py,
  importado sem mudança de regra);
- reapresentado: a cópia conferida da v14 (data/audits/v14_20261019/restated), porque a v14.1 não o refaz (sem conhecimento adiado).
Saída: copia_para_o_projeto.json. Falha se algum arquivo divergir.
"""
import importlib.util
import json
import shutil
from pathlib import Path

from marketdata.utils.files import compute_file_sha256

ROOT = Path.cwd()
O = Path(__file__).resolve().parent
SOURCE = Path("C:/motor_execucoes/v14_1_20261019")
V14 = ROOT / "data/audits/v14_20261019"
_spec = importlib.util.spec_from_file_location("copiar_v12", ROOT / "data/audits/v12_20261016/copiar_para_o_projeto.py")
C = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(C)
C.SOURCE, C.O = SOURCE, O


def selected():
    """The v12 cut (copiar_para_o_projeto.py da v12) for the PIT, ICPC 09 and the round logs only."""
    files = [f"pit/reintegrado/{n}" for n in C.REINT_FILES]
    files += [f"pit/regeneracao/{n}" for n in C.REGEN_FILES if (SOURCE / "pit" / "regeneracao" / n).exists()]
    for gaps in ("lacunas", "lacunas_final"):
        folder = SOURCE / "pit" / gaps
        if folder.exists():
            files += [p.relative_to(SOURCE).as_posix() for p in sorted(folder.rglob("*")) if p.is_file()]
    files += [p.relative_to(SOURCE).as_posix() for p in sorted((SOURCE / "icpc09" / "regeneracao").rglob("*")) if p.is_file()]
    files += [p.name for p in sorted(SOURCE.glob("*.log"))]
    missing = [f for f in files if not (SOURCE / f).exists()]
    if missing:
        raise SystemExit(f"arquivos ausentes no staging: {missing[:5]}")
    return files


def main():
    files = selected()
    restated = sorted(p.relative_to(V14).as_posix() for p in (V14 / "restated").rglob("*") if p.is_file())
    rows, different = [], []
    for name, src_root in [(f, SOURCE) for f in files] + [(f, V14) for f in restated]:
        src = src_root / name
        dst = O / "rodada" / name if name.endswith(".log") else O / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        before = compute_file_sha256(src)
        shutil.copy2(src, dst)
        if compute_file_sha256(dst) != before:
            different.append(name)
        rows.append({"arquivo": name, "origem": str(src_root), "bytes": src.stat().st_size, "sha256": before})
    record = {"origem": [str(SOURCE), str(V14 / "restated")], "destino": str(O.relative_to(ROOT)), "arquivos": len(rows),
              "bytes": sum(r["bytes"] for r in rows), "sha256_diferente": different, "identica": not different,
              "arquivos_conferidos": rows, "code_sha256": compute_file_sha256(Path(__file__))}
    (O / "copia_para_o_projeto.json").write_text(json.dumps(record, ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps({k: v for k, v in record.items() if k != "arquivos_conferidos"}, ensure_ascii=False, indent=1))
    if different:
        raise SystemExit("cópia divergente")


if __name__ == "__main__":
    main()
