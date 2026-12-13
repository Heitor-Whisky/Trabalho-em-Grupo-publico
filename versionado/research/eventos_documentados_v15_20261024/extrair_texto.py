"""Texto dos avisos baixados (documentos/*.pdf -> texto/*.txt), com o PyMuPDF do ambiente base do Anaconda (o P314 não tem leitor de PDF).

Uso (da raiz): C:/Users/hcarr/anaconda3/python.exe -I data/research/eventos_documentados_v15_20261024/extrair_texto.py
"""
import sys
from pathlib import Path

import pymupdf

HERE = Path(sys.argv[0]).resolve().parent
for pdf in sorted((HERE / "documentos").glob("*.pdf")):
    target = HERE / "texto" / (pdf.stem + ".txt")
    with pymupdf.open(pdf) as doc:
        target.write_text("\n".join(page.get_text() for page in doc), encoding="utf8")
    print(pdf.name, target.stat().st_size)
