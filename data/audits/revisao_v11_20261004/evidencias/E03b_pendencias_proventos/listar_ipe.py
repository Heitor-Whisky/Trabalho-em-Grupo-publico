"""E03b: lista, no índice IPE da CVM (dados abertos, cópias locais já baixadas por outros temas), os documentos de cada
companhia pendente em torno de cada provento da janela (somente leitura fora desta pasta).

Índices: ipe_cia_aberta_<ano>.zip em data/audits/revisao_v11_20261004/evidencias/*/fontes/ (o primeiro encontrado de cada ano;
o sha256 de cada um é gravado em ipe_indices.json). Intervalo: Data_Entrega ou Data_Referencia de 100 dias antes da data com
até 5 dias depois; para aviso aos acionistas, fato relevante e comunicado ao mercado, até 60 dias depois (retificações do
valor por ação). Categorias: aviso aos acionistas, fato relevante, comunicado ao mercado, reunião da administração e
assembleia (todas as espécies), sem filtro de assunto (o filtro fica na seleção do download).

Saída: ipe_candidatos.csv (uma linha por documento e alvo) e ipe_indices.json.
Uso (da raiz do projeto, P314): python data/audits/revisao_v11_20261004/evidencias/E03b_pendencias_proventos/listar_ipe.py
"""
import hashlib
import io
import json
import zipfile
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import polars as pl

PASTA = Path(__file__).resolve().parent
EVID = PASTA.parent
CATEGORIAS = ["Aviso aos Acionistas", "Fato Relevante", "Comunicado ao Mercado", "Reunião da Administração", "Assembleia"]
# Proventos sem registro na B3 (E03-V01 a V03): data ex marcada na COTAHIST; a data com é o pregão anterior.
SEM_REGISTRO = [("BR_CVM_004030", "2018-06-30", "CSNA3", "2018-08-22", "2018-08-23"),
                ("BR_CVM_005770", "2020-12-31", "EUCA3", "2021-01-06", "2021-01-07"),
                ("BR_CVM_019623", "2022-09-30", "DASA3", "2022-12-26", "2022-12-27")]


def indice(ano, cache, meta):
    if ano in cache:
        return cache[ano]
    achados = sorted(EVID.glob(f"*/fontes/ipe_cia_aberta_{ano}.zip"))
    if not achados:
        cache[ano] = None
        return None
    p = achados[0]
    meta[str(ano)] = {"arquivo": str(p.relative_to(Path.cwd())).replace("\\", "/"), "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                      "url": f"https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/IPE/DADOS/ipe_cia_aberta_{ano}.zip"}
    z = zipfile.ZipFile(p)
    nome = [n for n in z.namelist() if n.endswith(".csv")][0]
    df = pd.read_csv(io.BytesIO(z.read(nome)), sep=";", encoding="latin1", dtype=str, engine="python", on_bad_lines="warn")
    cache[ano] = pl.from_pandas(df).with_columns(pl.col("Codigo_CVM").cast(pl.Int64))
    return cache[ano]


def main():
    ev = pl.read_csv(PASTA / "eventos_alvo.csv", infer_schema_length=0)
    alvos = [(r["company_id"], r["formation_date"], r["ticker"], r["com_date"], r["data_ex"]) for r in
             ev.select("company_id", "formation_date", "ticker", "com_date", "data_ex").unique().iter_rows(named=True)] + SEM_REGISTRO
    cache, meta, saida = {}, {}, []
    for cid, fd, tk, com, ex in sorted(set(alvos)):
        cvm = int(cid.replace("BR_CVM_", ""))
        d_com = date.fromisoformat(com)
        de, ate = (d_com - timedelta(days=100)).isoformat(), (d_com + timedelta(days=5)).isoformat()
        ate_aviso = (d_com + timedelta(days=60)).isoformat()
        for ano in sorted({d_com.year - 1, d_com.year, (d_com + timedelta(days=60)).year}):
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
                                            pl.lit(com).alias("com_date"), pl.lit(ex).alias("data_ex"), pl.lit(ano).alias("ano_indice")))
    out = pl.concat(saida, how="diagonal").unique().sort("ticker", "com_date", "Data_Entrega")
    out.write_csv(PASTA / "ipe_candidatos.csv")
    (PASTA / "ipe_indices.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(out.height, "linhas;", out.select("ticker", "com_date").unique().height, "alvos com documento")
    faltam = sorted({(tk, com) for _, _, tk, com, _ in alvos} - set(map(tuple, out.select("ticker", "com_date").unique().rows())))
    print("alvos sem documento no intervalo:", faltam)


if __name__ == "__main__":
    main()
