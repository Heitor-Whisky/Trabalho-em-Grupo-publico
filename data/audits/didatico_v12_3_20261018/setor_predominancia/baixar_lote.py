"""Baixa do RAD/CVM as demonstrações anuais escolhidas em candidatos.csv (listar.py) para fontes/, registradas em fontes.json.

Executar da raiz: python data/audits/didatico_v12_3_20261018/setor_predominancia/baixar_lote.py
Usa baixar.py desta pasta (domínios permitidos e limites); quando o frmDownloadDocumento devolve a página de erro, usa o visualizador
público do IPE (baixar_visualizador_ipe). Depois, extrai o texto com pdftotext para textos/.
"""
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import pandas as pd

O = Path(__file__).resolve().parent
sys.path.insert(0, str(O))
import baixar  # noqa: E402

PDFTOTEXT = shutil.which("pdftotext") or r"C:\Program Files\Git\mingw64\bin\pdftotext.exe"


def texto(origem: Path, destino: Path):
    with tempfile.TemporaryDirectory() as tmp:  # o pdftotext do Git não abre caminhos com acentos
        p, s = Path(tmp) / "a.pdf", Path(tmp) / "a.txt"
        p.write_bytes(origem.read_bytes())
        subprocess.run([PDFTOTEXT, "-enc", "UTF-8", "-layout", str(p), str(s)], check=False, capture_output=True)
        if s.exists():
            destino.write_bytes(s.read_bytes())


def main():
    c = pd.read_csv(O / "candidatos.csv", dtype=str)
    c = c[c.escolhido.eq("True")]
    (O / "textos").mkdir(exist_ok=True)
    for r in c.itertuples():
        nome = f"{r.company_id}_{r.exercicio}_DF.pdf"
        desc = f"RAD/CVM {r.name} ({r.company_id}): {r.Tipo}, exercício {r.exercicio}, entregue em {r.Data_Entrega}"
        f = baixar.baixar(r.Link_Download, nome, desc, r.Data_Entrega)
        if baixar.eh_pagina_de_erro(f) or not f.read_bytes()[:4] == b"%PDF":
            f = baixar.baixar_visualizador_ipe(r.numProtocolo, nome, desc, r.Data_Entrega, reaproveitar=False)
        texto(f, O / "textos" / (nome[:-4] + ".txt"))


if __name__ == "__main__":
    main()
