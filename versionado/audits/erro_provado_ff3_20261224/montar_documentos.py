"""Os documentos que a rodada da FF3 leu em cada linha em que ela e o registro do erro provado divergem: escreve documentos_da_base.csv, que gerar.py lê.

Só entra a linha já lida: a que estava no arquivo anterior, a que difere só por arredondamento e as de NOVAS, lidas uma a uma nesta rodada. As outras saem na tela e, em gerar.py, vão a
nao_lidas.csv. A linha que já estava lida e mudou de documento ou de quantidade também sai na tela, para ser conferida de novo.

Uso, na raiz do repositório: python versionado/audits/erro_provado_ff3_20261224/montar_documentos.py <pasta tabelas da rodada> <sufixo dos arquivos, como final ou final3>
"""
import sys
from pathlib import Path

import polars as pl

from marketdata.live import capitalizacao as cap

REGRAS, AQUI = Path("versionado/live/capitalizacao"), Path(__file__).resolve().parent
DOCS = AQUI / "documentos_da_base.csv"
COLUNAS = ["q_ON", "q_PN_total", "em_doc", "em_tipo", "em_pub", "t_doc", "t_tipo", "t_ref", "t_pub"]
# Linhas lidas nesta rodada em que a tesouraria do documento do registro é a mais recente na data (companhia, mês)
TESOURARIA_DO_REGISTRO = {
    ("022187", "2023-03"): "a DFP de 2022 (entregue em 01/03/2023) traz 39.152.365 na nota e dez vezes isso no quadro; a base recua ao ITR de setembro de 2022",
    ("021148", "2026-09"): "o ITR de 30/06/2026 traz 65.148 ações na nota e mil vezes isso no quadro; a base recua ao ITR de março",
    ("023485", "2017-12"): "o FRE 70535 traz a posição de 518.650 ações, e a base usa a do fim de 2016, 869.900",
}


def ler(pasta: Path, nome: str, sufixo: str) -> pl.DataFrame:
    return pl.read_csv(pasta / f"{nome}_{sufixo}.csv.gz", infer_schema_length=0)


def divergencias(tabela: pl.DataFrame) -> pl.DataFrame:
    partes = []
    for reg, finalidade in ((cap.ler_erro_provado(REGRAS), "mensal"), (cap.ler_erro_provado_dezembro(REGRAS), "dezembro_formacao")):
        _, _, div, _ = cap.erro_provado_base_inteira(tabela, reg, finalidade)
        partes.append(div.with_columns(pl.lit(finalidade).alias("finalidade")).select(*cap.KEY, "depois", "me_linha_base"))
    return pl.concat(partes)


def documentos(pasta: Path, sufixo: str, tabela: pl.DataFrame, chaves: pl.DataFrame) -> pl.DataFrame:
    docs = pl.concat([ler(pasta, f"acoes_docs_{x}", sufixo).select("company_id", "doc_id", "tipo_doc", "data_ref", "data_pub") for x in ("emitidas", "tesouraria")]
                     ).unique(["company_id", "doc_id"], keep="first", maintain_order=True)
    saida = chaves.join(tabela, on=cap.KEY, how="left").rename({"doc_ON": "em_doc", "tes_doc_ON": "t_doc"})
    for p in ("em", "t"):
        saida = saida.join(docs.rename({"doc_id": f"{p}_doc", "tipo_doc": f"{p}_tipo", "data_ref": f"{p}_ref", "data_pub": f"{p}_pub"}), on=["company_id", f"{p}_doc"], how="left")
    return saida.select(*cap.KEY, *COLUNAS)


def main():
    pasta, sufixo = Path(sys.argv[1]), sys.argv[2]
    tabela = ler(pasta, "linhas_e04", sufixo)
    div = divergencias(tabela.with_columns(pl.col("me_documental").cast(pl.Float64)))
    antes = pl.read_csv(DOCS, infer_schema_length=0)
    agora = documentos(pasta, sufixo, tabela, div.select(cap.KEY)).join(antes, on=cap.KEY, how="left", suffix="_antes").join(div, on=cap.KEY)
    novas = pl.struct("company_id", "ano_mes").map_elements(lambda x: (x["company_id"][-6:], x["ano_mes"]) in TESOURARIA_DO_REGISTRO, return_dtype=pl.Boolean) & (pl.col("finalidade") == "mensal")
    redondo = ((pl.col("me_linha_base") / pl.col("depois") - 1).abs() <= cap.ARREDONDAMENTO).fill_null(False)
    lida = agora.select(cap.KEY).join(antes.select(*cap.KEY, pl.lit(True).alias("lida")), on=cap.KEY, how="left")["lida"].fill_null(False)
    agora = agora.with_columns(lida.alias("lida"), redondo.alias("redondo"), novas.alias("nova"))
    mudou = pl.any_horizontal([pl.col(c).ne_missing(pl.col(f"{c}_antes")) for c in ("em_doc", "t_doc", "q_ON", "q_PN_total")])
    with pl.Config(tbl_rows=-1, tbl_cols=-1, tbl_width_chars=250):
        print("sem leitura:", agora.filter(~pl.col("lida") & ~pl.col("redondo") & ~pl.col("nova")).select(*cap.KEY, "depois", "me_linha_base"))
        print("já lidas e mudadas, a conferir:", agora.filter(pl.col("lida") & mudou & ~pl.col("redondo") & ~pl.col("nova")).select(
            *cap.KEY, "depois", "me_linha_base", "em_doc_antes", "em_doc", "t_doc_antes", "t_doc", "q_ON_antes", "q_ON", "q_PN_total_antes", "q_PN_total"))
    print("deixaram de divergir:", antes.join(div, on=cap.KEY, how="anti").select(cap.KEY).rows())
    agora.filter(pl.col("lida") | pl.col("redondo") | pl.col("nova")).with_columns(
        pl.when("nova").then(pl.lit("registro")).otherwise("tesouraria_mais_nova").alias("tesouraria_mais_nova")
    ).select(*cap.KEY, *COLUNAS, "tesouraria_mais_nova").sort(cap.KEY).write_csv(DOCS)


if __name__ == "__main__":
    main()
