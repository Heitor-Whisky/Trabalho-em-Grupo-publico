# -*- coding: utf-8 -*-
"""E16c, passo 1: candidatos do índice IPE da CVM (fontes/ipe_cia_aberta_<ano>.zip) da GPA (CVM 14826) em 2020 e 2021.
Grava ipe_candidatos.csv. Rodar da raiz: python .../E16c_janelas_novas_instrumentos/listar_ipe.py (precisa de baixar.py antes para os zips)."""
import io
import zipfile
from pathlib import Path
import polars as pl

PASTA = Path(__file__).resolve().parent
CVM = 14826
CATEG = ["Fato Relevante", "Aviso aos Acionistas", "Comunicado ao Mercado", "Ata do Conselho de Administração", "Assembleia"]
JANELAS = [("2020-03-01", "2020-07-31"), ("2020-11-01", "2021-04-15")]


def ler(ano):
    z = zipfile.ZipFile(PASTA / "fontes" / f"ipe_cia_aberta_{ano}.zip")
    return pl.read_csv(io.BytesIO(z.read(z.namelist()[0])), separator=";", encoding="latin-1", infer_schema=False, quote_char=None, truncate_ragged_lines=True)


ipe = pl.concat([ler(a) for a in (2020, 2021)], how="diagonal").with_columns(pl.col("Codigo_CVM").cast(pl.Int64))
x = ipe.filter(pl.col("Codigo_CVM") == CVM)
x = x.filter(pl.any_horizontal([(pl.col("Data_Entrega") >= a) & (pl.col("Data_Entrega") <= b) for a, b in JANELAS])).sort("Data_Entrega")
x.write_csv(PASTA / "ipe_candidatos.csv")
print(x.height, x["Categoria"].value_counts())
