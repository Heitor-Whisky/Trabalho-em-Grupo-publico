"""Lista os documentos do índice IPE da CVM de cada companhia do E04 num intervalo em torno do evento (somente leitura).

Uso (da raiz do projeto): python .../listar_ipe.py  -> grava ipe_candidatos.csv na pasta do E04
"""
import io
import zipfile
from pathlib import Path

import polars as pl

PASTA = Path(__file__).resolve().parent
# (rótulo, código CVM sem zeros à esquerda, ano do índice, de, até)
ALVOS = [
    ("BRAP3_2014", 18724, 2014, "2014-03-15", "2014-05-15"),
    ("BRAP3_2020", 18724, 2020, "2020-10-01", "2020-11-30"),
    ("CSNA3_2013", 4030, 2013, "2013-10-15", "2013-11-30"),
    ("VLID3_2025", 20028, 2025, "2025-02-01", "2025-03-31"),
    ("TPIS3_2023", 19330, 2023, "2023-03-01", "2023-05-31"),
    ("GRND3_2017", 19615, 2017, "2017-03-15", "2017-05-15"),
    ("CYRE3_2015", 14460, 2015, "2015-03-15", "2015-05-15"),
    ("LEVE3_2014", 8575, 2014, "2014-03-15", "2014-05-15"),
    ("HBOR3_2025", 20877, 2025, "2025-12-01", "2025-12-31"),
    ("HBOR3_2026", 20877, 2026, "2026-01-01", "2026-01-31"),
    ("LUPA3_2014", 20060, 2014, "2014-05-01", "2014-10-15"),
]


def ler(ano):
    z = zipfile.ZipFile(PASTA / "fontes" / f"ipe_cia_aberta_{ano}.zip")
    nome = [n for n in z.namelist() if n.endswith(".csv")][0]
    import pandas as pd  # leitor tolerante: o índice tem aspas mal escapadas em alguns assuntos
    df = pd.read_csv(io.BytesIO(z.read(nome)), sep=";", encoding="latin1", dtype=str, engine="python", on_bad_lines="warn")
    return pl.from_pandas(df)


def main():
    cache, saida = {}, []
    for rot, cvm, ano, de, ate in ALVOS:
        if ano not in cache:
            cache[ano] = ler(ano)
        d = cache[ano]
        x = d.filter((pl.col("Codigo_CVM").cast(pl.Int64) == cvm)
                     & (pl.col("Data_Entrega").is_between(pl.lit(de), pl.lit(ate)) | pl.col("Data_Referencia").is_between(pl.lit(de), pl.lit(ate))))
        saida.append(x.with_columns(pl.lit(rot).alias("alvo")))
    out = pl.concat(saida, how="diagonal")
    out.write_csv(PASTA / "ipe_candidatos.csv")
    print(out.columns)
    for r in out.iter_rows(named=True):
        if r["Categoria"] in ("Aviso aos Acionistas", "Fato Relevante", "Comunicado ao Mercado") or "Ata" in str(r["Especie"]) or "Ata" in str(r["Tipo"]):
            print(r["alvo"], "|", r["Data_Entrega"], "|", r["Data_Referencia"], "|", r["Categoria"], "|", r["Tipo"], "|", r["Especie"], "|",
                  str(r["Assunto"] or "")[:110], "|", r["Protocolo_Entrega"])


if __name__ == "__main__":
    main()
