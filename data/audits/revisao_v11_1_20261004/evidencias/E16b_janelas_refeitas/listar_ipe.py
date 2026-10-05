"""E16b, passo 2: lista, no índice IPE da CVM (cópias locais já baixadas por outros temas), os documentos de cada companhia em
torno de cada provento das três janelas refeitas (somente leitura fora desta pasta).

Mesmo critério do E16 e do E03b (listar_ipe.py): Data_Entrega ou Data_Referencia de 100 dias antes da data com até 5 dias
depois; para aviso aos acionistas, fato relevante e comunicado ao mercado, até 60 dias depois. Categorias: aviso aos
acionistas, fato relevante, comunicado ao mercado, reunião da administração e assembleia. Índices: ipe_cia_aberta_<ano>.zip em
data/audits/revisao_v11_1_20261004/evidencias/*/fontes/ e, se não houver, em data/audits/revisao_v11_20261004/evidencias/*/fontes/
(o primeiro encontrado de cada ano; sha256 em ipe_indices.json).

Alvos (ticker, data com, data ex, motivo):
  - Braskem (BRKM3): dividendo de 2013 aprovado na AGO de 09/04/2014, ex na B3 em 10/04/2014; o Yahoo o aplica em 27/03/2014,
    dentro da janela de 31/12/2013 e fora da de 31/03/2014;
  - Celesc (CLSC4): JCP aprovado em 12/12/2013, ex na B3 em 02/01/2014 (pregão de saída da janela de 30/09/2013); o Yahoo aplica
    o dobro do valor da B3.

Saída: ipe_candidatos.csv (uma linha por documento e alvo) e ipe_indices.json.
Uso (da raiz, P314): python data/audits/revisao_v11_1_20261004/evidencias/E16b_janelas_refeitas/listar_ipe.py
"""
import hashlib
import io
import json
import zipfile
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import polars as pl

ROOT = Path.cwd()
PASTA = Path(__file__).resolve().parent
EVIDS = [PASTA.parent, ROOT / "data/audits/revisao_v11_20261004/evidencias"]
CATEGORIAS = ["Aviso aos Acionistas", "Fato Relevante", "Comunicado ao Mercado", "Reunião da Administração", "Assembleia"]
ALVOS = [  # company_id, formation_date, ticker, data com, data ex, motivo
    ("BR_CVM_004820", "2013-12-31", "BRKM3", "2014-04-09", "2014-04-10",
     "dividendo de 2013: a B3 tem ex em 10/04/2014 (fora da janela); o Yahoo o aplica em 27/03/2014 (dentro)"),
    ("BR_CVM_004820", "2014-03-31", "BRKM3", "2014-04-09", "2014-04-10",
     "dividendo de 2013: a B3 tem ex em 10/04/2014 (dentro da janela); o Yahoo o aplica em 27/03/2014 (fora)"),
    ("BR_CVM_002461", "2013-09-30", "CLSC4", "2013-12-30", "2014-01-02",
     "JCP com ex em 02/01/2014, pregão de saída: o Yahoo aplica o dobro do valor da B3"),
]


def indice(ano, cache, meta):
    if ano in cache:
        return cache[ano]
    achados = [p for e in EVIDS for p in sorted(e.glob(f"*/fontes/ipe_cia_aberta_{ano}.zip"))]
    if not achados:
        cache[ano] = None
        return None
    p = achados[0]
    meta[str(ano)] = {"arquivo": str(p.relative_to(ROOT)).replace("\\", "/"), "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                      "url": f"https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/IPE/DADOS/ipe_cia_aberta_{ano}.zip"}
    z = zipfile.ZipFile(p)
    nome = [n for n in z.namelist() if n.endswith(".csv")][0]
    df = pd.read_csv(io.BytesIO(z.read(nome)), sep=";", encoding="latin1", dtype=str, engine="python", on_bad_lines="warn")
    cache[ano] = pl.from_pandas(df).with_columns(pl.col("Codigo_CVM").cast(pl.Int64))
    return cache[ano]


def main():
    cache, meta, saida = {}, {}, []
    for cid, fd, tk, com, ex, motivo in ALVOS:
        cvm = int(cid.replace("BR_CVM_", ""))
        d_com = date.fromisoformat(com)
        de, ate = (d_com - timedelta(days=100)).isoformat(), (d_com + timedelta(days=5)).isoformat()
        ate_aviso = (d_com + timedelta(days=60)).isoformat()
        for ano in sorted({(d_com - timedelta(days=100)).year, d_com.year, (d_com + timedelta(days=60)).year}):
            d = indice(ano, cache, meta)
            if d is None:
                continue
            aviso = pl.col("Categoria").is_in(CATEGORIAS[:3])
            limite = pl.when(aviso).then(pl.lit(ate_aviso)).otherwise(pl.lit(ate))
            x = d.filter((pl.col("Codigo_CVM") == cvm) & pl.col("Categoria").is_in(CATEGORIAS)
                         & ((pl.col("Data_Entrega") >= de) & (pl.col("Data_Entrega") <= limite)
                            | (pl.col("Data_Referencia") >= de) & (pl.col("Data_Referencia") <= limite)))
            if x.height:
                saida.append(x.with_columns(pl.lit(cid).alias("company_id"), pl.lit(fd).alias("formation_date"), pl.lit(tk).alias("ticker"),
                                            pl.lit(com).alias("com_date"), pl.lit(ex).alias("data_ex"), pl.lit(motivo).alias("motivo"),
                                            pl.lit(ano).alias("ano_indice")))
    out = pl.concat(saida, how="diagonal").unique().sort("ticker", "formation_date", "com_date", "Data_Entrega")
    out.write_csv(PASTA / "ipe_candidatos.csv")
    (PASTA / "ipe_indices.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(out.height, "linhas;", out.select("ticker", "formation_date", "com_date").unique().height, "alvos com documento")
    faltam = sorted({(a[2], a[1], a[3]) for a in ALVOS} - set(map(tuple, out.select("ticker", "formation_date", "com_date").unique().rows())))
    print("alvos sem documento no intervalo:", faltam)
    with pl.Config(tbl_rows=200, tbl_width_chars=250, fmt_str_lengths=80):
        print(out.filter(pl.col("Categoria").is_in(["Aviso aos Acionistas", "Fato Relevante", "Reunião da Administração", "Assembleia"]))
              .select("ticker", "formation_date", "Data_Entrega", "Data_Referencia", "Categoria", "Especie", "Assunto",
                      pl.col("Link_Download").str.extract(r"numProtocolo=(\d+)").alias("protocolo")).unique().sort("ticker", "Data_Entrega"))


if __name__ == "__main__":
    main()
