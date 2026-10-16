"""E19: recorta do IPE da CVM (zips em fontes/, registrados em fontes.json) os documentos das companhias dos sete casos,
numa janela de 240 dias antes a 60 dias depois de cada troca de código.

Executar da raiz do projeto:
  python data/audits/revisao_v11_1_20261004/evidencias/E19_sucessoes_codigos/extrair_ipe.py
Companhias (código CVM): Celesc 2461, Suzano 13986, Santos Brasil 17892, AES Tietê Energia (ex-Brasiliana) 18970 e AES Tietê S.A.
18350 (emissora do GETI3/GETI4, incorporada em 31/12/2015), Cambuci 2100, Mahle Metal Leve 8575, GPA 14826.
O arquivo da CVM é ';' em latin-1, com aspas; lido com o módulo csv para respeitar campos com quebra de linha.
Saída: ipe_casos_e19.csv nesta pasta.
"""
import csv
import io
import zipfile
from datetime import date, timedelta
from pathlib import Path

import polars as pl

O = Path(__file__).resolve().parent
# código CVM -> (caso, data da troca)
CASES = {"2461": ("Celesc", "2012-01-20"), "13986": ("Suzano", "2017-11-10"), "17892": ("Santos Brasil", "2016-08-22"),
         "18970": ("AES Tietê Energia", "2016-01-04"), "18350": ("AES Tietê S.A.", "2016-01-04"), "2100": ("Cambuci", "2019-12-23"),
         "8575": ("Metal Leve", "2011-01-12"), "14826": ("GPA", "2011-04-01")}
BEFORE, AFTER = 240, 60


def main():
    rows = []
    years = sorted({int(p.stem.rsplit("_", 1)[1]) for p in (O / "fontes").glob("cvm_ipe_cia_aberta_*.zip")})
    for year in years:
        with zipfile.ZipFile(O / "fontes" / f"cvm_ipe_cia_aberta_{year}.zip") as z:
            text = z.read(f"ipe_cia_aberta_{year}.csv").decode("latin1")
        for r in csv.DictReader(io.StringIO(text, newline=""), delimiter=";"):
            code = r["Codigo_CVM"].lstrip("0")
            if code not in CASES:
                continue
            swap = date.fromisoformat(CASES[code][1])
            ref = (r.get("Data_Referencia") or r.get("Data_Entrega") or "")[:10]
            deliv = (r.get("Data_Entrega") or "")[:10]
            days = [date.fromisoformat(d) for d in (ref, deliv) if d]
            if any(swap - timedelta(days=BEFORE) <= d <= swap + timedelta(days=AFTER) for d in days):
                rows.append({"caso": CASES[code][0], "ano_arquivo": str(year), **r})
    df = pl.DataFrame(rows).unique().sort("caso", "Data_Entrega", "Protocolo_Entrega", "Versao")
    df.write_csv(O / "ipe_casos_e19.csv")
    print(df.height, df.group_by("caso").len().sort("caso").rows())


if __name__ == "__main__":
    main()
