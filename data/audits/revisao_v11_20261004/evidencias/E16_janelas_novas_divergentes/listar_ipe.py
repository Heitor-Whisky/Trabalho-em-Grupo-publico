"""E16, passo 2: lista, no índice IPE da CVM (cópias locais já baixadas por outros temas), os documentos de cada companhia em
torno de cada evento das janelas que têm provento ou evento societário (somente leitura fora desta pasta).

Mesmo critério do E03b (listar_ipe.py): Data_Entrega ou Data_Referencia de 100 dias antes da data com até 5 dias depois; para
aviso aos acionistas, fato relevante e comunicado ao mercado, até 60 dias depois. Categorias: aviso aos acionistas, fato
relevante, comunicado ao mercado, reunião da administração e assembleia. Índices: ipe_cia_aberta_<ano>.zip em
data/audits/revisao_v11_20261004/evidencias/*/fontes/ (o primeiro encontrado de cada ano; sha256 em ipe_indices.json).

Alvos (ticker, data com, data ex, motivo): os proventos da B3 nas janelas com componente de provento (EUCA4, GRND3, LIGT3,
SHUL4, FIQE3, RECV3, e o dividendo da DASA3, que as duas fontes tratam igual), a subscrição da IFCM3 em 2022 (direito IFCM1
negociado a partir de 17/08/2022) e o fator do Yahoo na IFCM3 em 06/12/2023 (bônus de subscrição IFCM11 a partir de 18/12/2023).

Saída: ipe_candidatos.csv (uma linha por documento e alvo) e ipe_indices.json.
Uso (da raiz, P314): python data/audits/revisao_v11_20261004/evidencias/E16_janelas_novas_divergentes/listar_ipe.py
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
ALVOS = [  # company_id, formation_date, ticker, data com, data ex, motivo
    ("BR_CVM_005770", "2012-09-30", "EUCA4", "2012-12-27", "2012-12-28", "JCP: Yahoo aplica 2 vezes o valor da B3"),
    ("BR_CVM_019615", "2012-09-30", "GRND3", "2012-11-06", "2012-11-07", "dividendo omitido pelo Yahoo"),
    ("BR_CVM_019879", "2012-09-30", "LIGT3", "2012-12-14", "2012-12-17", "dividendo + JCP: Yahoo aplica 0,73 do valor da B3"),
    ("BR_CVM_014664", "2013-09-30", "SHUL4", "2013-10-23", "2013-10-24", "JCP omitido pelo Yahoo"),
    ("BR_CVM_019623", "2016-03-31", "DASA3", "2016-04-25", "2016-04-26", "dividendo na janela (as duas fontes iguais)"),
    ("BR_CVM_025747", "2022-06-30", "IFCM3", "2022-08-16", "2022-08-17", "subscrição: direito IFCM1 de 17/08 a 12/09/2022"),
    ("BR_CVM_025747", "2023-09-30", "IFCM3", "2023-12-05", "2023-12-06", "fator do Yahoo sem evento B3; bônus IFCM11 a partir de 18/12/2023"),
    ("BR_CVM_026050", "2025-09-30", "FIQE3", "2025-12-11", "2025-12-12", "dividendo na janela (as duas fontes iguais)"),
    ("BR_CVM_026050", "2025-09-30", "FIQE3", "2025-12-29", "2025-12-30", "dividendos + bonificação: Yahoo aplica 2,2 vezes o provento da B3"),
    ("BR_CVM_025780", "2025-12-31", "RECV3", "2026-01-08", "2026-01-09", "dividendos: a B3 soma 2 registros, o Yahoo 3"),
]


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
    out = pl.concat(saida, how="diagonal").unique().sort("ticker", "com_date", "Data_Entrega")
    out.write_csv(PASTA / "ipe_candidatos.csv")
    (PASTA / "ipe_indices.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(out.height, "linhas;", out.select("ticker", "com_date").unique().height, "alvos com documento")
    faltam = sorted({(a[2], a[3]) for a in ALVOS} - set(map(tuple, out.select("ticker", "com_date").unique().rows())))
    print("alvos sem documento no intervalo:", faltam)


if __name__ == "__main__":
    main()
