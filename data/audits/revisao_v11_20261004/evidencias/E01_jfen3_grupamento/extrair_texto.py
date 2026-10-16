"""Extrai o texto dos PDFs de fontes/ para texto/ com o pdftotext (Poppler, -layout). Rodar da raiz do projeto."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

PASTA = Path(__file__).resolve().parent
SAIDA = PASTA / "texto"


def main() -> None:
    exe = shutil.which("pdftotext")
    if not exe:
        raise SystemExit("pdftotext não encontrado")
    SAIDA.mkdir(exist_ok=True)
    for pdf in sorted((PASTA / "fontes").glob("*.pdf")):
        destino = SAIDA / (pdf.stem + ".txt")
        subprocess.run([exe, "-layout", "-enc", "UTF-8", str(pdf), str(destino)], check=True)
        print(destino.name, destino.stat().st_size)


if __name__ == "__main__":
    main()
