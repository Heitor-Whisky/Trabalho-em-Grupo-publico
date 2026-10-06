"""E21: recorta do IPE da CVM (zips de 2013 a 2017 em fontes/, registrados em fontes.json) todos os documentos da Smiles S.A.
(CVM 23140, CNPJ 15.912.764/0001-20) e os da Smiles Fidelidade (CVM 24252, CNPJ 05.730.375/0001-20) entregues até 31/12/2017
(reorganização de 2017). Padrão de leitura do extrair_ipe.py da E19 (data/audits/revisao_v11_1_20261004/evidencias/E19_sucessoes_codigos).

Executar da raiz do projeto:
  python data/audits/revisao_v11_2_20261005/evidencias/E21_smiles_sa/extrair_ipe.py
O arquivo da CVM é ';' em latin-1, com aspas; lido com o módulo csv para respeitar campos com quebra de linha.
Saída: ipe_smiles.csv nesta pasta (uma linha por documento e versão).
"""
import csv
import io
import zipfile
from pathlib import Path

import polars as pl

O = Path(__file__).resolve().parent
CODES = {"23140": "Smiles S.A. (023140)", "24252": "Smiles Fidelidade (024252)"}


def main():
    rows = []
    for p in sorted((O / "fontes").glob("cvm_ipe_cia_aberta_*.zip")):
        year = p.stem.rsplit("_", 1)[1]
        with zipfile.ZipFile(p) as z:
            text = z.read(f"ipe_cia_aberta_{year}.csv").decode("latin1")
        for r in csv.DictReader(io.StringIO(text, newline=""), delimiter=";"):
            code = r["Codigo_CVM"].lstrip("0")
            if code in CODES:
                rows.append({"emissor": CODES[code], "ano_arquivo": year, **r})
    df = pl.DataFrame(rows).unique().sort("emissor", "Data_Entrega", "Protocolo_Entrega", "Versao")
    df.write_csv(O / "ipe_smiles.csv")
    print(df.height, df.group_by("emissor").len().sort("emissor").rows())


if __name__ == "__main__":
    main()
