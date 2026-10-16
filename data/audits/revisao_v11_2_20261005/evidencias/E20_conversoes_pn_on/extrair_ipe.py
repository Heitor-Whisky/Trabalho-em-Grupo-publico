"""E20 (revisão v11.2): baixa os índices IPE da CVM (Dados Abertos) dos anos das três conversões e recorta os documentos das
três companhias numa janela de 240 dias antes a 60 dias depois de cada troca de código.

Executar da raiz do projeto (ambiente P314, PYTHONUTF8=1):
  python data/audits/revisao_v11_2_20261005/evidencias/E20_conversoes_pn_on/extrair_ipe.py
Companhias (código CVM): Ultrapar 18465 (troca em 17/08/2011), Eletropaulo 14176 (27/11/2017), GPA 14826 (02/03/2020).
Os zips vão para fontes/ e ficam registrados em fontes.json (baixar.py). O arquivo da CVM é ';' em latin-1, com aspas; lido com
o módulo csv para respeitar campos com quebra de linha. Saída: ipe_casos_e20.csv nesta pasta.
"""
import csv
import io
import sys
import zipfile
from datetime import date, timedelta
from pathlib import Path

import polars as pl

O = Path(__file__).resolve().parent
sys.path.insert(0, str(O))
import baixar  # noqa: E402

URL = "https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/IPE/DADOS/ipe_cia_aberta_{y}.zip"
# código CVM -> (caso, data da troca)
CASES = {"18465": ("Ultrapar", "2011-08-17"), "14176": ("Eletropaulo", "2017-11-27"), "14826": ("GPA", "2020-03-02")}
YEARS = [2011, 2017, 2019, 2020]
BEFORE, AFTER = 240, 60


def main():
    for y in YEARS:
        baixar.main(URL.format(y=y), f"cvm_ipe_cia_aberta_{y}.zip",
                    f"CVM Dados Abertos: índice de documentos periódicos e eventuais (IPE) das companhias abertas, {y} (fatos relevantes, "
                    "comunicados, avisos, atas), com links do ENET")
    rows = []
    for y in YEARS:
        with zipfile.ZipFile(O / "fontes" / f"cvm_ipe_cia_aberta_{y}.zip") as z:
            text = z.read(f"ipe_cia_aberta_{y}.csv").decode("latin1")
        for r in csv.DictReader(io.StringIO(text, newline=""), delimiter=";"):
            code = r["Codigo_CVM"].lstrip("0")
            if code not in CASES:
                continue
            swap = date.fromisoformat(CASES[code][1])
            ref = (r.get("Data_Referencia") or r.get("Data_Entrega") or "")[:10]
            deliv = (r.get("Data_Entrega") or "")[:10]
            days = [date.fromisoformat(d) for d in (ref, deliv) if d]
            if any(swap - timedelta(days=BEFORE) <= d <= swap + timedelta(days=AFTER) for d in days):
                rows.append({"caso": CASES[code][0], "ano_arquivo": str(y), **r})
    df = pl.DataFrame(rows).unique().sort("caso", "Data_Entrega", "Protocolo_Entrega", "Versao")
    df.write_csv(O / "ipe_casos_e20.csv")
    print(df.height, df.group_by("caso").len().sort("caso").rows())


if __name__ == "__main__":
    main()
