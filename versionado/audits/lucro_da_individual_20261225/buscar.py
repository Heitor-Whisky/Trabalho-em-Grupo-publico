"""Tira dos dados abertos da CVM as linhas que gerar_regras.py lê, nas janelas de erros_de_conta_20261224/individual_desmentido_com_consolidado.csv.

    python buscar.py PASTA_DOS_ZIPS LINHAS.parquet

Os argumentos são os de minoritarios_no_operacional_20261225/buscar.py. A janela de documento que não está em LINHAS.parquet fica de fora: ela ainda não entrou numa rodada."""
import csv
import importlib.util
from pathlib import Path
import sys
import zipfile

import polars as pl

AQUI = Path(__file__).resolve().parent
IRMA = AQUI.parent / "minoritarios_no_operacional_20261225"
LISTA = AQUI.parent / "erros_de_conta_20261224" / "individual_desmentido_com_consolidado.csv"
COLUNAS_DA_MUTACAO = ("Patrimônio Líquido", "Participação dos Não Controladores")
CONTAS = {"DRE": ("3.07", "3.08", "3.09", "3.10", "3.11", "3.11.01", "3.11.02"), "DVA": ("7.08.04",), "DMPL": ("5.05.01",), "DFC_MI": ("6.01.01.01",), "DFC_MD": ("6.01.01.01",)}


def leitor():
    sys.path.insert(0, str(IRMA))
    spec = importlib.util.spec_from_file_location("buscar_minoritarios", IRMA / "buscar.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def ler_zip(caminho, quadros, documentos):
    c, partes = pl.col, []
    with zipfile.ZipFile(caminho) as z:
        def tabela(nome):
            return pl.read_csv(z.read(nome), separator=";", encoding="latin-1", quote_char=None, infer_schema=False, truncate_ragged_lines=True).with_columns(c("CD_CVM").str.zfill(6))
        nomes = z.namelist()
        chave = ["CD_CVM", "DT_REFER", "VERSAO"]
        indice = tabela(next(n for n in nomes if n.count("_") == 3)).filter(c("ID_DOC").is_in(documentos)).select(*chave, c("ID_DOC").alias("document_id")).unique(chave)
        for nome in nomes:
            achado = quadros.search(nome)
            if not achado or indice.is_empty():
                continue
            quadro, tipo = achado.groups()
            t = tabela(nome).filter(c("CD_CONTA").is_in(CONTAS[quadro])).join(indice, on=chave)
            coluna = c("COLUNA_DF") if "COLUNA_DF" in t.columns else pl.lit(None, pl.String)
            t = t.filter(coluna.is_in(COLUNAS_DA_MUTACAO)) if quadro == "DMPL" else t
            partes.append(t.select("document_id", pl.lit(quadro).alias("statement_type"), pl.lit(tipo == "con").alias("consolidated"), c("CD_CONTA").alias("account_code"),
                                   c("DS_CONTA").alias("account_name"), c("DT_INI_EXERC").alias("start_date"), c("DT_FIM_EXERC").alias("end_date"), coluna.alias("equity_column"),
                                   (c("VL_CONTA").cast(pl.Decimal(38, 10)) * pl.when(c("ESCALA_MOEDA").str.starts_with("MIL")).then(1000).otherwise(1)).alias("analytic_value")))
    return partes


def main(pasta, liberadas):
    irma, c = leitor(), pl.col
    lista = pl.read_csv(LISTA, infer_schema=False).select(c("documento").alias("document_id"), c("inicio").alias("start_date"), c("fim").alias("end_date"))
    documentos = lista["document_id"].unique().to_list()
    lucro = (pl.scan_parquet(liberadas).filter((c("account_code") == "3.11") & (c("statement_type") == "DRE") & c("document_id").is_in(documentos))
             .select(*irma.KEY, "filing_date", "source_sha256").collect().unique(irma.JANELA).drop("statement_type", "account_code", "equity_column"))
    partes = [p for zipado in sorted(Path(pasta).glob("*_cia_aberta_*.zip")) for p in ler_zip(zipado, irma.QUADROS, documentos)]
    linhas = pl.concat(partes).join(lista, on=["document_id", "start_date", "end_date"], how="semi").join(lucro, on=irma.JANELA)
    linhas = irma.com_id(linhas.unique([*irma.JANELA, "statement_type", "account_code", "equity_column"])).select(irma.COLUNAS)
    with (AQUI / "linhas.csv").open("w", encoding="utf8", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, irma.COLUNAS, lineterminator="\n")
        escritor.writeheader()
        for r in linhas.sort("document_id", "start_date", "end_date", "consolidated", "statement_type", "account_code", "equity_column").iter_rows(named=True):
            escritor.writerow({k: "" if v is None else v for k, v in r.items()} | {"analytic_value": f"{r['analytic_value'].normalize():f}"})
    print(linhas.height, "linhas;", linhas.select("document_id", "start_date", "end_date").n_unique(), "janelas")


if __name__ == "__main__":
    main(*sys.argv[1:])
