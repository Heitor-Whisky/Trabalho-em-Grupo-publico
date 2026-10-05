"""E17b, passo 2: lista, no índice IPE da CVM (cópias locais já baixadas por temas da revisão v11), os documentos de cada companhia em
torno de cada evento das 30 janelas (somente leitura fora desta pasta).

Mesmo critério do E03b e do E16 (listar_ipe.py): Data_Entrega ou Data_Referencia de 100 dias antes da data com até 5 dias depois;
para aviso aos acionistas, fato relevante e comunicado ao mercado, até 60 dias depois. Categorias: aviso aos acionistas, fato
relevante, comunicado ao mercado, reunião da administração e assembleia. Índices: ipe_cia_aberta_<ano>.zip em
data/audits/revisao_v11_20261004/evidencias/*/fontes/ (o primeiro encontrado de cada ano; sha256 em ipe_indices.json).

Alvos: os eventos de tmp/eventos.parquet (montar_alvos.py), um por (ticker, data com da COTAHIST).
Saída: ipe_candidatos.csv (uma linha por documento e alvo) e ipe_indices.json.
Uso (da raiz, P314): python data/audits/revisao_v11_1_20261004/evidencias/E17b_quebras_proventos/listar_ipe.py
"""
import hashlib
import io
import json
import zipfile
from datetime import timedelta
from pathlib import Path

import pandas as pd
import polars as pl

ROOT = Path.cwd()
PASTA = Path(__file__).resolve().parent
EVID_V11 = ROOT / "data/audits/revisao_v11_20261004/evidencias"
CATEGORIAS = ["Aviso aos Acionistas", "Fato Relevante", "Comunicado ao Mercado", "Reunião da Administração", "Assembleia"]


def indice(ano, cache, meta):
    if ano in cache:
        return cache[ano]
    achados = sorted(EVID_V11.glob(f"*/fontes/ipe_cia_aberta_{ano}.zip"))
    if not achados:
        cache[ano] = None
        return None
    p = achados[0]
    meta[str(ano)] = {"arquivo": str(p.relative_to(ROOT)).replace("\\", "/"), "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                      "url": f"https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/IPE/DADOS/ipe_cia_aberta_{ano}.zip"}
    z = zipfile.ZipFile(p)
    nome = [n for n in z.namelist() if n.endswith(".csv")][0]
    df = pd.read_csv(io.BytesIO(z.read(nome)), sep=";", encoding="latin1", dtype=str, engine="python", on_bad_lines="skip")
    cache[ano] = pl.from_pandas(df).with_columns(pl.col("Codigo_CVM").cast(pl.Int64))
    return cache[ano]


def main():
    ev = pl.read_parquet(PASTA / "tmp/eventos.parquet")
    alvos = ev.select("company_id", "ticker", "data_com_cotahist", "data_ex", "tipo").unique(["ticker", "data_com_cotahist", "tipo"]).sort("ticker", "data_com_cotahist")
    cache, meta, saida = {}, {}, []
    for a in alvos.iter_rows(named=True):
        cvm = int(a["company_id"].replace("BR_CVM_", ""))
        d_com = a["data_com_cotahist"]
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
                saida.append(x.with_columns(pl.lit(a["company_id"]).alias("company_id"), pl.lit(a["ticker"]).alias("ticker"),
                                            pl.lit(str(d_com)).alias("com_date"), pl.lit(str(a["data_ex"])).alias("data_ex"),
                                            pl.lit(a["tipo"]).alias("tipo_evento"), pl.lit(ano).alias("ano_indice")))
    out = (pl.concat(saida, how="diagonal").unique().with_columns(pl.col("Link_Download").str.extract(r"numProtocolo=(\d+)").alias("protocolo"))
           .sort("ticker", "com_date", "Data_Entrega"))
    out.write_csv(PASTA / "ipe_candidatos.csv")
    (PASTA / "ipe_indices.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(out.height, "linhas;", out.select("ticker", "com_date").unique().height, "alvos com documento de", alvos.select("ticker", "data_com_cotahist").unique().height)
    faltam = sorted({(r[0], str(r[1])) for r in alvos.select("ticker", "data_com_cotahist").rows()} - set(map(tuple, out.select("ticker", "com_date").unique().rows())))
    print("alvos sem documento no intervalo:", faltam)


if __name__ == "__main__":
    main()
