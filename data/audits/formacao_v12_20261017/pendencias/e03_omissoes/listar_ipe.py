"""Pendência E03 (v12): lista, no índice IPE da CVM (dados abertos, cópias locais já baixadas pela revisão v11), os documentos
de cada companhia em torno dos proventos das 10 omissões totais do E03 que falhavam só no C6b (somente leitura fora desta pasta).

Alvos: os eventos de data/audits/revisao_v11_20261004/evidencias/E03_omissoes_proventos/eventos_janela.csv das 10 janelas
(ticker, data com, data de aprovação na B3). Busca pelo Codigo_CVM (parte numérica do company_id), nunca pelo nome.
Intervalo: Data_Entrega ou Data_Referencia de 100 dias antes da aprovação até 60 dias depois da data com. Categorias: aviso aos
acionistas, fato relevante, comunicado ao mercado, reunião da administração e assembleia.

Saída: ipe_candidatos.csv (uma linha por documento e alvo) e ipe_indices.json (arquivo, sha256 e url de cada índice anual).
Uso (da raiz do projeto, P314): python data/audits/formacao_v12_20261017/pendencias/e03_omissoes/listar_ipe.py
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
EVID = Path("data/audits/revisao_v11_20261004/evidencias")
E03 = EVID / "E03_omissoes_proventos"
CATEGORIAS = ["Aviso aos Acionistas", "Fato Relevante", "Comunicado ao Mercado", "Reunião da Administração", "Assembleia"]
JANELAS = [("BR_CVM_004170", "2011-09-30"), ("BR_CVM_007870", "2012-09-30"), ("BR_CVM_008575", "2013-03-31"),
           ("BR_CVM_008575", "2013-09-30"), ("BR_CVM_018627", "2012-03-31"), ("BR_CVM_018627", "2012-09-30"),
           ("BR_CVM_018724", "2012-09-30"), ("BR_CVM_020982", "2013-06-30"), ("BR_CVM_021091", "2013-12-31"),
           ("BR_CVM_023264", "2025-06-30")]


def eventos():
    e = pl.read_csv(E03 / "eventos_janela.csv", infer_schema_length=0)
    k = pl.DataFrame(JANELAS, schema=["company_id", "formation_date"], orient="row")
    return e.join(k, on=["company_id", "formation_date"]).with_columns(
        pl.col("provider_symbol").str.replace(r"\.B3$", "").alias("ticker"),
        pl.col("b3_data_aprovacao").str.to_date("%d/%m/%Y").cast(pl.String).alias("aprovacao"))


def indice(ano, cache, meta):
    if ano in cache:
        return cache[ano]
    achados = sorted(EVID.glob(f"*/fontes/ipe_cia_aberta_{ano}.zip"))
    if not achados:
        cache[ano] = None
        return None
    p = achados[0]
    meta[str(ano)] = {"arquivo": str(p).replace("\\", "/"), "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                      "url": f"https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/IPE/DADOS/ipe_cia_aberta_{ano}.zip"}
    z = zipfile.ZipFile(p)
    nome = [n for n in z.namelist() if n.endswith(".csv")][0]
    df = pd.read_csv(io.BytesIO(z.read(nome)), sep=";", encoding="latin1", dtype=str, engine="python", on_bad_lines="warn")
    cache[ano] = pl.from_pandas(df).with_columns(pl.col("Codigo_CVM").cast(pl.Int64))
    return cache[ano]


def main():
    ev = eventos()
    ev.write_csv(PASTA / "eventos_alvo.csv")
    alvos = ev.select("company_id", "formation_date", "ticker", "com_date", "data_ex_b3", "aprovacao").unique().sort("ticker", "com_date")
    cache, meta, saida = {}, {}, []
    for r in alvos.iter_rows(named=True):
        cvm = int(r["company_id"].replace("BR_CVM_", ""))
        d_com, d_apr = date.fromisoformat(r["com_date"]), date.fromisoformat(r["aprovacao"])
        de, ate = (min(d_com, d_apr) - timedelta(days=100)).isoformat(), (d_com + timedelta(days=60)).isoformat()
        for ano in sorted({date.fromisoformat(de).year, d_com.year, date.fromisoformat(ate).year}):
            d = indice(ano, cache, meta)
            if d is None:
                continue
            x = d.filter((pl.col("Codigo_CVM") == cvm) & pl.col("Categoria").is_in(CATEGORIAS)
                         & ((pl.col("Data_Entrega") >= de) & (pl.col("Data_Entrega") <= ate)
                            | (pl.col("Data_Referencia") >= de) & (pl.col("Data_Referencia") <= ate)))
            if x.height:
                saida.append(x.with_columns(*[pl.lit(r[k]).alias(k) for k in ["company_id", "formation_date", "ticker", "com_date", "data_ex_b3", "aprovacao"]],
                                            pl.lit(ano).alias("ano_indice")))
    out = pl.concat(saida, how="diagonal").unique().sort("ticker", "com_date", "Data_Entrega")
    out.write_csv(PASTA / "ipe_candidatos.csv")
    (PASTA / "ipe_indices.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
    print(out.height, "linhas;", out.select("ticker", "com_date").unique().height, "alvos com documento de", alvos.height)


if __name__ == "__main__":
    main()
