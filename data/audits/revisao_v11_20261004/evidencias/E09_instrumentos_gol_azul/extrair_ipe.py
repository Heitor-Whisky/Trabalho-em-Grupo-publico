"""Recorta do IPE da CVM (2025 e 2026, em fontes/) os documentos da GOL (CVM 19569) e da Azul (CVM 24112).

Executar da raiz do projeto:
  python data/audits/revisao_v11_20261004/evidencias/E09_instrumentos_gol_azul/extrair_ipe.py
Só lê os zips desta pasta (registrados em fontes.json) e grava ipe_gol_azul_2025_2026.csv nesta pasta.
O arquivo da CVM é ';' em latin-1, com aspas; lido com o módulo csv para respeitar campos com quebra de linha.
"""
import csv
import io
import zipfile
from pathlib import Path

import polars as pl

O = Path(__file__).resolve().parent
CODES = {"19569", "24112"}


def main():
    rows = []
    for year in (2025, 2026):
        with zipfile.ZipFile(O / "fontes" / f"cvm_ipe_cia_aberta_{year}.zip") as z:
            text = z.read(f"ipe_cia_aberta_{year}.csv").decode("latin1")
        reader = csv.DictReader(io.StringIO(text, newline=""), delimiter=";")
        rows += [r for r in reader if r["Codigo_CVM"].lstrip("0") in CODES]
    df = pl.DataFrame(rows).sort("Codigo_CVM", "Data_Entrega", "Protocolo_Entrega", "Versao")
    df.write_csv(O / "ipe_gol_azul_2025_2026.csv")
    print(df.height, df.group_by("Codigo_CVM").len().sort("Codigo_CVM").rows())


if __name__ == "__main__":
    main()
