"""Tira dos dados abertos da CVM as linhas que gerar_regras.py lê, nos documentos lidos um a um.

    python buscar.py PASTA_DOS_ZIPS LINHAS.parquet

Os argumentos são os de minoritarios_no_operacional_20261225/buscar.py, que lê os quadros. Aqui entra também o saldo dos minoritários no balanço da Sondotécnica (010880),
que não separa a parte deles na mutação."""
import csv
import importlib.util
from pathlib import Path
import sys
import zipfile

import polars as pl

AQUI = Path(__file__).resolve().parent
IRMA = AQUI.parent / "minoritarios_no_operacional_20261225"
DOCUMENTOS = ("135845", "137477", "141081", "141200", "143292", "145667", "147818", "151186", "151292", "153343", "155846", "156903")
SEM_MUTACAO_SEPARADA = "BR_CVM_010880"


def leitor():
    sys.path.insert(0, str(IRMA))
    spec = importlib.util.spec_from_file_location("buscar_minoritarios", IRMA / "buscar.py")
    modulo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(modulo)
    return modulo


def balanco(caminho):
    """O saldo dos minoritários (2.03.09) dos documentos lidos."""
    c = pl.col
    with zipfile.ZipFile(caminho) as z:
        def tabela(nome):
            return pl.read_csv(z.read(nome), separator=";", encoding="latin-1", quote_char=None, infer_schema=False, truncate_ragged_lines=True)
        nomes = z.namelist()
        indice = tabela(next(n for n in nomes if n.count("_") == 3 and n[:3] in ("itr", "dfp"))).filter(c("ID_DOC").is_in(DOCUMENTOS)).select("CD_CVM", "DT_REFER", "VERSAO", c("ID_DOC").alias("document_id"))
        chave = c("CD_CVM").str.zfill(6)
        t = tabela(next(n for n in nomes if "_BPP_con_" in n)).filter(c("CD_CONTA") == "2.03.09").with_columns(chave)
        return t.join(indice.with_columns(chave), on=["CD_CVM", "DT_REFER", "VERSAO"]).select(
            "document_id", pl.lit(True).alias("consolidated"), c("DT_FIM_EXERC").alias("end_date"), pl.lit("BPP").alias("statement_type"), c("CD_CONTA").alias("account_code"),
            c("DS_CONTA").alias("account_name"), (c("VL_CONTA").cast(pl.Decimal(38, 10)) * pl.when(c("ESCALA_MOEDA").str.starts_with("MIL")).then(1000).otherwise(1)).alias("analytic_value"))


def main(pasta, liberadas):
    irma, c = leitor(), pl.col
    lucro = (pl.scan_parquet(liberadas).filter((c("account_code") == "3.11") & (c("statement_type") == "DRE") & c("document_id").is_in(DOCUMENTOS))
             .select(*irma.KEY, "filing_date", "source_sha256").collect().unique(irma.JANELA).drop("statement_type", "account_code", "equity_column"))
    zips = sorted(p for p in Path(pasta).glob("*_cia_aberta_*.zip") if int(p.stem[-4:]) >= 2022)  # os documentos lidos são de 2022 em diante
    linhas = pl.concat([irma.ler_zip(p).join(lucro, on=irma.JANELA) for p in zips]).filter(~c("account_code").str.starts_with("3.04"))
    linhas = irma.com_id(linhas.unique([*irma.JANELA, "statement_type", "account_code", "equity_column"]))
    do_documento = lucro.filter(c("consolidated") & (c("company_id") == SEM_MUTACAO_SEPARADA)).select("document_id", "company_id", "filing_version", "filing_date", "currency", "scale", "source_sha256").unique("document_id")
    saldos = pl.concat([balanco(p) for p in zips]).unique(["document_id", "end_date"]).join(do_documento, on="document_id")
    todas = pl.concat([linhas, saldos], how="diagonal_relaxed").select(irma.COLUNAS)
    ordem = ("document_id", "start_date", "end_date", "consolidated", "statement_type", "account_code", "equity_column")
    with (AQUI / "linhas.csv").open("w", encoding="utf8", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, irma.COLUNAS, lineterminator="\n")
        escritor.writeheader()
        for r in todas.sort(*ordem).iter_rows(named=True):
            escritor.writerow({k: "" if v is None else v for k, v in r.items()} | {"analytic_value": f"{r['analytic_value'].normalize():f}"})
    print(todas.height, "linhas")


if __name__ == "__main__":
    main(*sys.argv[1:])
