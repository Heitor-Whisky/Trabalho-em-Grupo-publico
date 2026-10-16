# -*- coding: utf-8 -*-
"""PCAR3 30/06/2023: verifica se o Éxito (BDR EXCO32, código CVM 80225) pagou proventos com data ex
entre o primeiro pregão do BDR (23/08/2023) e a saída da janela (02/10/2023).

1) Filtra o índice IPE 2023 da CVM (fontes/ipe_cia_aberta_2023.zip, já registrado) pelo código 80225.
2) Baixa os dois avisos aos detentores de BDRs de 2023 (25/08 e 15/12) para ler o calendário de proventos.
3) Lê a COTAHIST: número de distribuição e fechamento do EXCO32 de 23/08 a 02/10/2023.
Grava exito_ipe_2023.csv e exito_exco32_janela.csv nesta pasta. Rodar da raiz do projeto.
"""
import csv
import io
import subprocess
import sys
import zipfile
from pathlib import Path

import polars as pl

PASTA = Path(__file__).resolve().parent
sys.path.insert(0, str(PASTA))
from baixar import baixar  # noqa: E402

ENET = ("https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?Tela=ext&descTipo=IPE&CodigoInstituicao=1"
        "&numProtocolo={p}&numSequencia={s}&numVersao={v}")
z = zipfile.ZipFile(PASTA / "fontes" / "ipe_cia_aberta_2023.zip")
linhas = [r for r in csv.DictReader(io.StringIO(z.read("ipe_cia_aberta_2023.csv").decode("latin1")), delimiter=";")
          if r["Codigo_CVM"].lstrip("0") == "80225"]
ipe = pl.DataFrame(linhas).select("Data_Entrega", "Categoria", "Tipo", "Assunto", "Protocolo_Entrega", "Link_Download").sort("Data_Entrega")
ipe.write_csv(PASTA / "exito_ipe_2023.csv")
jan = ipe.filter((pl.col("Data_Entrega") >= "2023-08-01") & (pl.col("Data_Entrega") <= "2023-10-02"))
print("documentos do Éxito no IPE entre 01/08 e 02/10/2023:", jan.height)
print(jan.select("Data_Entrega", "Categoria", "Assunto"))
print("com 'dividend'/'provento' no assunto em 2023:", ipe.filter(pl.col("Assunto").str.contains("(?i)dividend|provento|juros")).height)

alvo = ipe.filter(pl.col("Assunto").str.contains("(?i)DETENTORES DE BDR"))
(PASTA / "textos").mkdir(exist_ok=True)
for r in alvo.iter_rows(named=True):
    q = dict(kv.split("=") for kv in r["Link_Download"].split("?")[1].split("&"))
    nome = f"EXCO32_AV_{r['Data_Entrega'].replace('-', '')}_{q['numProtocolo']}.pdf"
    item = baixar(ENET.format(p=q["numProtocolo"], s=q["numSequencia"], v=q["numVersao"]), nome,
                  f"ALMACENES ÉXITO S.A. (CVM 80225) {r['Categoria']} entregue em {r['Data_Entrega']}: {r['Assunto'][:120]} "
                  f"(ENET protocolo {q['numProtocolo']}, versão {q['numVersao']})", r["Data_Entrega"])
    pdf = PASTA / item["arquivo"]
    if pdf.read_bytes()[:5] == b"%PDF-":
        subprocess.run(["pdftotext", "-layout", "-enc", "UTF-8", str(pdf), str(PASTA / "textos" / (pdf.stem + ".txt"))], check=False)
    print("ok", nome, item["bytes"])

cot = (pl.scan_parquet(Path.cwd() / "data/research/cotahist_vista_v11_20261004/anos/COTAHIST_VISTA_2023.parquet")
       .filter((pl.col("isin") == "BREXCOBDR000") & (pl.col("date") >= "2023-08-23") & (pl.col("date") <= "2023-10-02"))
       .select("date", "ticker", "isin", "close_per_unit", "volume", "trades_count", "dist_number").collect().sort("date"))
cot.write_csv(PASTA / "exito_exco32_janela.csv")
print("pregões EXCO32 na janela:", cot.height, "| números de distribuição:", sorted(cot["dist_number"].unique().to_list()))
