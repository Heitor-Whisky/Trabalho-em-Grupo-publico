# -*- coding: utf-8 -*-
"""Filtra os índices IPE da CVM (fontes/ipe_cia_aberta_<ano>.zip) por companhia e período,
para localizar fatos relevantes, avisos aos acionistas e comunicados sobre cada distribuição.
Grava ipe_candidatos.csv. Rodar da raiz do projeto."""
import io
import zipfile
from pathlib import Path
import polars as pl

PASTA = Path(__file__).resolve().parent
CASOS = {  # ticker: (código CVM, início, fim) da busca por data de entrega
    "CSAN3": (19836, "2014-06-01", "2014-12-31"),
    "GFSA3": (16101, "2017-01-01", "2017-06-30"),
    "MRVE3": (20915, "2018-09-01", "2018-12-31"),
    "BRAP3": (18724, "2021-08-01", "2021-12-31"),
    "VSTE3": (21440, "2023-01-01", "2023-03-31"),
    "PCAR3": (14826, "2023-01-01", "2023-09-30"),
    "VAMO3": (24716, "2024-08-01", "2024-12-31"),
    "AZEV3": (11975, "2024-09-01", "2025-03-31"),
    "VIVR3": (20702, "2024-10-01", "2025-05-31"),
    "AXIA3": (2437, "2025-10-01", "2026-01-31"),
    "CYRE3": (14460, "2025-10-01", "2026-01-31"),
    "RENT3": (19739, "2025-10-01", "2026-01-31"),
    "OPCT3": (25534, "2026-01-01", "2026-10-01"),
}
CATEG = ["Fato Relevante", "Aviso aos Acionistas", "Comunicado ao Mercado"]


def ler(ano):
    z = zipfile.ZipFile(PASTA / "fontes" / f"ipe_cia_aberta_{ano}.zip")
    return pl.read_csv(io.BytesIO(z.read(z.namelist()[0])), separator=";", encoding="latin-1", infer_schema=False, quote_char=None, truncate_ragged_lines=True)


anos = sorted({int(a[:4]) for _, a, b in CASOS.values()} | {int(b[:4]) for _, a, b in CASOS.values()})
ipe = pl.concat([ler(a) for a in anos if (PASTA / "fontes" / f"ipe_cia_aberta_{a}.zip").exists()], how="diagonal")
ipe = ipe.with_columns(pl.col("Codigo_CVM").cast(pl.Int64))
saida = []
for t, (cvm, ini, fim) in CASOS.items():
    x = ipe.filter((pl.col("Codigo_CVM") == cvm) & (pl.col("Data_Entrega") >= ini) & (pl.col("Data_Entrega") <= fim)
                   & pl.col("Categoria").is_in(CATEG)).with_columns(pl.lit(t).alias("caso"))
    saida.append(x)
out = pl.concat(saida).sort("caso", "Data_Entrega")
out.write_csv(PASTA / "ipe_candidatos.csv")
print(out.group_by("caso").len().sort("caso"))
