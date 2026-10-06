# -*- coding: utf-8 -*-
"""E16c, passo 2: baixa do ENET (rad.cvm.gov.br) os documentos IPE da GPA selecionados de ipe_candidatos.csv, grava o PDF em fontes/,
o texto (pdftotext) em textos/ e o registro (url, sha256, bytes, consultado_em UTC, data de entrega) em fontes.json.
Não baixa de novo o que já existe. Rodar da raiz: python .../E16c_janelas_novas_instrumentos/baixar_documentos.py"""
import subprocess
import sys
import time
from pathlib import Path
import polars as pl

sys.path.insert(0, str(Path(__file__).resolve().parent))
from baixar import PASTA, baixar  # noqa: E402

# (rótulo do arquivo, Protocolo_Entrega do índice IPE, trecho do Tipo para desempatar protocolos repetidos ou None)
SEL = [
    ("AV_dividendos_JCP", "014826IPE230420200104394412-47", None),
    ("AGOE_destinacao_resultados_edital", "014826IPE230420200104391412-82", None),
    ("AGOE_remuneracao_ata", "014826IPE230420200104394412-62", None),
    ("AV_documentacao_AGOE", "014826IPE240420200104391412-79", "Outros"),
    ("AV_aumento_capital_RCA_24032020", "014826IPE240420200104391412-79", "Aumento"),
    ("AV_aumento_capital_RCA_14052020", "014826IPE130520200104396509-67", None),
    ("AV_aumento_capital_RCA_29072020", "014826IPE290720200104404111-10", None),
    ("FR_reorganizacao_CBD_Sendas", "014826IPE141220200104417903-56", None),
    ("AGE_reorganizacao_14122020", "014826IPE311220200104417903-14", None),
    ("AV_orientacao_AGE_31122020", "014826IPE211220200104418610-66", None),
    ("FR_aprovacao_cisao", "014826IPE311220200104419610-29", None),
    ("AGE_aprovacao_cisao_27", "014826IPE311220200104419610-27", None),
    ("AGE_aprovacao_cisao_31", "014826IPE311220200104419610-31", None),
    ("FR_listagem_Sendas", "014826IPE190220210104424612-11", None),
    ("IB_listagem_Sendas", "014826IPE190220210104424612-04", None),
]
ipe = pl.read_csv(PASTA / "ipe_candidatos.csv", infer_schema=False)
(PASTA / "textos").mkdir(exist_ok=True)
for rotulo, prot, tipo in SEL:
    x = ipe.filter(pl.col("Protocolo_Entrega") == prot)
    if tipo:
        x = x.filter(pl.col("Tipo").fill_null("").str.contains(tipo))
    if x.height != 1:
        # o mesmo protocolo de entrega pode repetir (várias linhas): fica a de maior versão
        x = x.sort("Versao").tail(1) if x.height else x
    if x.height == 0:
        print("NAO ACHEI", rotulo, prot)
        continue
    r = x.row(0, named=True)
    q = dict(kv.split("=") for kv in r["Link_Download"].split("?")[1].split("&"))
    url = ("https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?Tela=ext&descTipo=IPE&CodigoInstituicao=1"
           f"&numProtocolo={q['numProtocolo']}&numSequencia={q['numSequencia']}&numVersao={q['numVersao']}")
    nome = f"GPA_{r['Data_Entrega']}_{rotulo}_{q['numProtocolo']}.pdf"
    desc = (f"{r['Nome_Companhia']} (CVM {r['Codigo_CVM']}) {r['Categoria']} entregue em {r['Data_Entrega']}: {r['Assunto'] or r['Tipo']} "
            f"(ENET protocolo {q['numProtocolo']}, versão {q['numVersao']}; IPE {prot})")
    item = baixar(url, nome, desc, r["Data_Entrega"])
    pdf = PASTA / item["arquivo"]
    if pdf.read_bytes()[:5] != b"%PDF-":
        print("NAO E PDF:", nome, pdf.read_bytes()[:20])
        continue
    subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", str(pdf), str(PASTA / "textos" / (pdf.stem + ".txt"))], check=False)
    print("ok", nome, item["bytes"])
    time.sleep(0.5)
