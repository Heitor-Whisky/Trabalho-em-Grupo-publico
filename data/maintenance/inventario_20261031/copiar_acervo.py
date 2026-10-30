"""Copia os arquivos insubstituíveis para um destino fora do OneDrive, com conferência por sha256.

Executar da raiz, depois de inventariar.py --hash: python data/maintenance/inventario_20261031/copiar_acervo.py <destino>
Para o HD externo, repita com o outro destino: python data/maintenance/inventario_20261031/copiar_acervo.py E:/acervo_fundamentos
Para conferir uma cópia sem copiar nada: acrescente --conferir.
Lê hashes_insubstituiveis.csv. Mantém os caminhos relativos ao projeto, não sobrescreve arquivo diferente, relê cada cópia e falha se algum sha256 divergir. Recusa destino dentro do OneDrive.
Saída no destino: manifesto_acervo.json e hashes_insubstituiveis.csv.
"""
import csv
import hashlib
import json
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path.cwd()
O = Path(__file__).resolve().parent


def sha(path):
    h = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def main():
    target = Path(sys.argv[1]).resolve()
    check_only = "--conferir" in sys.argv
    if "onedrive" in str(target).lower():
        raise SystemExit("destino dentro do OneDrive")
    with (O / "hashes_insubstituiveis.csv").open(encoding="utf8", newline="") as f:
        rows = list(csv.DictReader(f))
    copied, kept, bad = 0, 0, []
    for r in rows:
        source, copy = ROOT / r["arquivo"], target / r["arquivo"]
        if copy.exists():
            if sha(copy) != r["sha256"]:
                bad.append(r["arquivo"])
            else:
                kept += 1
            continue
        if check_only:
            bad.append(r["arquivo"])
            continue
        if sha(source) != r["sha256"]:
            raise SystemExit(f"a origem mudou desde o inventário: {r['arquivo']}")
        copy.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, copy)
        if sha(copy) != r["sha256"]:
            bad.append(r["arquivo"])
        copied += 1
    if bad:
        raise SystemExit(f"{len(bad)} arquivos divergentes ou ausentes: {bad[:5]}")
    if not check_only:
        shutil.copy2(O / "hashes_insubstituiveis.csv", target / "hashes_insubstituiveis.csv")
        (target / "manifesto_acervo.json").write_text(json.dumps({"data": datetime.now(timezone.utc).isoformat(), "arquivos": len(rows), "bytes": sum(int(r["bytes"]) for r in rows),
                                                                  "copiados": copied, "ja_presentes": kept, "origem": str(ROOT)}, ensure_ascii=False, indent=1), encoding="utf8")
    print(json.dumps({"arquivos": len(rows), "copiados": copied, "ja_presentes": kept, "divergentes": 0}, ensure_ascii=False))


if __name__ == "__main__":
    main()
