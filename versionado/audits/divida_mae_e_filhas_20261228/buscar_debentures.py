"""Procura, em todas as companhias do painel, a linha de empréstimos que traz também as debêntures quando outro documento da mesma data as separa.

Uso: ``python buscar_debentures.py <painel_fundamentos.parquet> <pasta com os zips de DFP e ITR da CVM> <csv de saída>``. Só o consolidado e a última versão de cada documento."""
import io
from pathlib import Path
import sys
import zipfile

import polars as pl

CONTAS = r"^2\.0(1\.04|2\.01)(\.0[123])?$"
PASSO = 1.0  # R$ mil


def ler(pasta):
    partes = []
    for caminho in sorted(Path(pasta).glob("*_cia_aberta_*.zip")):
        with zipfile.ZipFile(caminho) as z:
            for nome in z.namelist():
                if "BPP_con" in nome:
                    partes.append(pl.read_csv(io.BytesIO(z.read(nome).decode("latin1").encode()), separator=";", infer_schema=False, quote_char=None)
                                  .filter(pl.col("CD_CONTA").str.contains(CONTAS)))
    return pl.concat(partes, how="diagonal_relaxed").select(
        pl.format("BR_CVM_{}", pl.col("CD_CVM").str.zfill(6)).alias("company_id"), pl.col("DT_REFER").alias("documento_de"), pl.col("VERSAO").alias("versao"),
        pl.col("DT_FIM_EXERC").alias("data"), pl.when(pl.col("CD_CONTA").str.starts_with("2.01")).then(pl.lit("curto")).otherwise(pl.lit("longo")).alias("prazo"),
        pl.when(pl.col("CD_CONTA").str.len_chars() == 7).then(pl.lit("mae")).otherwise(
            pl.col("CD_CONTA").str.tail(2).replace_strict({"01": "emprestimos", "02": "debentures", "03": "arrendamento"}, default="mae")).alias("parcela"),
        (pl.col("VL_CONTA").cast(pl.Float64) / pl.when(pl.col("ESCALA_MOEDA") == "MIL").then(1).otherwise(1000)).alias("valor"))


def main(painel, pasta, saida):
    companhias = pl.scan_parquet(painel).select(pl.col("company_id").unique()).collect()["company_id"].to_list()
    chave = ["company_id", "documento_de", "versao", "data", "prazo"]
    colunas = ler(pasta).filter(pl.col("company_id").is_in(companhias)).pivot("parcela", index=chave, values="valor", aggregate_function="last").fill_null(0)
    juntas = colunas.filter((pl.col("emprestimos") > 0) & (pl.col("debentures") == 0) & ((pl.col("emprestimos") + pl.col("arrendamento") - pl.col("mae")).abs() <= PASSO))
    separadas = colunas.filter((pl.col("emprestimos") > 0) & (pl.col("debentures") > 0)
                               & ((pl.col("emprestimos") + pl.col("debentures") + pl.col("arrendamento") - pl.col("mae")).abs() <= PASSO))
    achadas = (juntas.join(separadas, on=["company_id", "data", "prazo"], suffix="_prova")
               .filter((pl.col("emprestimos") - pl.col("emprestimos_prova") - pl.col("debentures_prova")).abs() <= PASSO)
               .sort(*chave, "documento_de_prova").unique(chave, keep="first", maintain_order=True)
               .select(*chave, "mae", "emprestimos", "arrendamento", "documento_de_prova", "versao_prova", "emprestimos_prova", "debentures_prova"))
    achadas.write_csv(saida)
    proprias = achadas.filter(pl.col("documento_de") == pl.col("data"))
    print(f"{achadas.height} colunas de {achadas['company_id'].n_unique()} companhias; {proprias.height} são do período do próprio documento, de {proprias['company_id'].n_unique()} companhias")


if __name__ == "__main__":
    main(*sys.argv[1:4])
