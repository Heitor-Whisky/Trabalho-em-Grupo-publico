# -*- coding: utf-8 -*-
"""Baixa do ENET (rad.cvm.gov.br, via ENETCONSULTA) os documentos IPE selecionados em
ipe_candidatos.csv e extrai o texto com pdftotext para textos/. Rodar da raiz do projeto.
Seleção: (caso, Data_Entrega, trecho do assunto ou None, categoria ou None)."""
import re
import subprocess
import sys
import time
from pathlib import Path
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))
from baixar import baixar, PASTA  # noqa: E402

ENET = ("https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?Tela=ext&descTipo=IPE&CodigoInstituicao=1"
        "&numProtocolo={p}&numSequencia={s}&numVersao={v}")
SEL = [
    ("PCAR3", "2023-02-14", "AGE", None), ("PCAR3", "2023-08-08", "segrega", None),
    ("AXIA3", "2025-11-27", "bonifica", None), ("AXIA3", "2025-12-08", None, None), ("AXIA3", "2025-12-19", None, None),
    ("CYRE3", "2025-12-10", None, None), ("CYRE3", "2025-12-31", None, None),
    ("RENT3", "2025-12-06", None, None), ("RENT3", "2025-12-29", None, None), ("RENT3", "2026-01-05", "Bonifica", None),
    ("VAMO3", "2024-09-29", "Fato Relevante - Reorganiza", None), ("VAMO3", "2024-11-22", None, None),
    ("VAMO3", "2024-11-26", None, None), ("VAMO3", "2024-11-30", None, None), ("VAMO3", "2024-12-03", None, None),
    ("AZEV3", "2025-01-30", None, None), ("AZEV3", "2025-02-11", None, None),
    ("OPCT3", "2026-02-27", None, None), ("OPCT3", "2026-03-30", "combina", None), ("OPCT3", "2026-09-01", None, None),
    ("OPCT3", "2026-09-10", None, None), ("OPCT3", "2026-09-16", None, None), ("OPCT3", "2026-09-17", None, None),
]
if len(sys.argv) > 1:  # seleção extra: caso:data[:trecho]
    SEL = []
    for a in sys.argv[1:]:
        c, d, *t = a.split(":")
        SEL.append((c, d, t[0] if t else None, None))

ipe = pl.read_csv(PASTA / "ipe_candidatos.csv", infer_schema=False)
abrev = {"Fato Relevante": "FR", "Aviso aos Acionistas": "AV", "Comunicado ao Mercado": "CM"}
(PASTA / "textos").mkdir(exist_ok=True)
for caso, data, trecho, cat in SEL:
    x = ipe.filter((pl.col("caso") == caso) & (pl.col("Data_Entrega") == data))
    if trecho:
        x = x.filter(pl.col("Assunto").fill_null("").str.contains("(?i)" + re.escape(trecho)))
    for r in x.iter_rows(named=True):
        q = dict(kv.split("=") for kv in r["Link_Download"].split("?")[1].split("&"))
        url = ENET.format(p=q["numProtocolo"], s=q["numSequencia"], v=q["numVersao"])
        nome = f"{caso}_{abrev.get(r['Categoria'], 'DOC')}_{data.replace('-', '')}_{q['numProtocolo']}.pdf"
        desc = f"{r['Nome_Companhia']} (CVM {r['Codigo_CVM']}) {r['Categoria']} entregue em {data}: {r['Assunto']} (ENET protocolo {q['numProtocolo']}, versão {q['numVersao']})"
        item = baixar(url, nome, desc, data)
        pdf = PASTA / item["arquivo"]
        head = pdf.read_bytes()[:5]
        if head != b"%PDF-":
            print("NAO E PDF:", nome, head)
            continue
        subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", str(pdf), str(PASTA / "textos" / (pdf.stem + ".txt"))], check=False)
        print("ok", nome, item["bytes"])
        time.sleep(0.5)
