"""Tira dos dados abertos da CVM as linhas que gerar_regras.py lê.

    python buscar.py PASTA_DOS_ZIPS LINHAS.parquet

PASTA_DOS_ZIPS tem os ``dfp_cia_aberta_AAAA.zip`` e ``itr_cia_aberta_AAAA.zip``. LINHAS.parquet são as linhas liberadas da conta 3.11, de todas as versões
(/mnt/project-files/revisao_pr231_final_20261225): dão o documento, a escala e o arquivo de origem de cada janela. O ``canonical_id`` das outras contas da DRE sai da mesma chave."""
import csv
from pathlib import Path
import re
import sys
import zipfile

import duckdb
import polars as pl

from gerar_regras import AQUI, COLUNAS as MUTACAO, NOME, SELETORES, ler_todas
from marketdata.services.accounting_treatment import KEY

COLUNAS = [*SELETORES[:3], "filing_date", *SELETORES[3:5], "account_name", *SELETORES[5:], "analytic_value", "source_sha256"]
JANELA = ["document_id", "consolidated", "start_date", "end_date"]
QUADROS = re.compile(r"_(DRE|DVA|DFC_MI|DFC_MD|DMPL)_(con|ind)_\d{4}\.csv")
DRE = ("3.05", "3.07", "3.08", "3.09", "3.10", "3.11", "3.11.01", "3.11.02")


def ler_zip(caminho):
    """As contas do critério em um zip: a DRE consolidada, o lucro da individual, a mutação, o valor adicionado e o fluxo de caixa."""
    c, partes = pl.col, []
    with zipfile.ZipFile(caminho) as z:
        def tabela(nome):
            return pl.read_csv(z.read(nome), separator=";", encoding="latin-1", quote_char=None, infer_schema=False, truncate_ragged_lines=True)
        for nome in z.namelist():
            achado = QUADROS.search(nome)
            if not achado:
                continue
            quadro, tipo = achado.groups()
            conta, minoritarios = c("CD_CONTA"), c("DS_CONTA").str.contains("(?i)" + NOME.pattern)
            se = {"DRE": conta.is_in(DRE) | conta.str.starts_with("3.04.") if tipo == "con" else conta == "3.11", "DMPL": (conta == "5.05.01") & c("COLUNA_DF").is_in(list(MUTACAO.values())) if quadro == "DMPL" else None,
                  "DVA": (conta == "7.08.04") | conta.str.contains(r"^7\.08\.0[45]\.") & minoritarios}.get(quadro, conta == "6.01.01.01")
            if tipo == "ind" and quadro != "DRE":
                continue
            t = tabela(nome).filter(se)
            coluna = c("COLUNA_DF") if "COLUNA_DF" in t.columns else pl.lit(None, pl.String)
            partes.append(t.select("CD_CVM", "DT_REFER", "VERSAO", pl.lit(quadro).alias("statement_type"), pl.lit(tipo == "con").alias("consolidated"), conta.alias("account_code"),
                                   c("DS_CONTA").alias("account_name"), c("DT_INI_EXERC").alias("start_date"), c("DT_FIM_EXERC").alias("end_date"), coluna.alias("equity_column"),
                                   (c("VL_CONTA").cast(pl.Decimal(38, 10)) * pl.when(c("ESCALA_MOEDA").str.starts_with("MIL")).then(1000).otherwise(1)).alias("analytic_value")))
        indice = next(n for n in z.namelist() if re.fullmatch(r"(itr|dfp)_cia_aberta_\d{4}\.csv", n))
        documentos = tabela(indice).select("CD_CVM", "DT_REFER", "VERSAO", c("ID_DOC").alias("document_id")).with_columns(c("CD_CVM").str.zfill(6)).unique(["CD_CVM", "DT_REFER", "VERSAO"])
    return pl.concat(partes).with_columns(c("CD_CVM").str.zfill(6)).join(documentos, on=["CD_CVM", "DT_REFER", "VERSAO"]).drop("CD_CVM", "DT_REFER", "VERSAO")


def com_id(linhas):
    with duckdb.connect() as con:
        con.register("linhas", linhas.to_arrow())
        chave = ",".join(f"{k}:={k}" for k in KEY)
        return pl.from_arrow(con.sql(f"SELECT *, sha256(to_json(struct_pack({chave}))) AS canonical_id FROM linhas").to_arrow_table())


def buscar(zips, liberadas):
    c = pl.col
    lucro = (pl.scan_parquet(liberadas).filter((c("account_code") == "3.11") & (c("statement_type") == "DRE")).select(*KEY, "filing_date", "source_sha256").collect().unique(JANELA)
             .drop("statement_type", "account_code", "equity_column"))
    candidatas = []
    for caminho in zips:
        t = ler_zip(caminho).join(lucro, on=JANELA)
        com_nome = c("account_code").str.starts_with("3.04.") & c("account_name").str.contains("(?i)" + NOME.pattern) & (c("analytic_value") != 0)
        candidatas.append(t.with_columns(com_nome.alias("com_nome")))
    t = pl.concat(candidatas)
    t = t.filter(c("company_id").is_in(t.filter("com_nome")["company_id"].unique().to_list()) & ((c("analytic_value") != 0) | ~c("account_code").str.starts_with("3.04.") | c("account_name").str.contains("(?i)" + NOME.pattern)))
    return com_id(t.unique([*JANELA, "statement_type", "account_code", "equity_column"]))


def main(pasta, liberadas):
    linhas = buscar(sorted(Path(pasta).glob("*_cia_aberta_*.zip")), liberadas)
    grupos = {}
    for r in linhas.select(COLUNAS).iter_rows(named=True):
        r = {k: "" if v is None else str(v) for k, v in r.items()} | {"analytic_value": f"{r['analytic_value'].normalize():f}"}
        grupos.setdefault((r["document_id"], r["start_date"], r["end_date"]), {})[r["consolidated"], r["statement_type"], r["account_code"], r["equity_column"]] = r
    grupos = {j: q for j, q in sorted(grupos.items()) if ("True", "DRE", "3.11", "") in q}
    lidas, fora = ler_todas(grupos)
    # Ficam também as janelas que a leitura consulta e não corrige: as que têm a conta com o nome.
    guardar = set(lidas) | {j for j, motivo in fora.items() if motivo != "nada_diz_que_e_dos_minoritarios"}
    with (AQUI / "linhas.csv").open("w", encoding="utf8", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, COLUNAS, lineterminator="\n")
        escritor.writeheader()
        for janela in sorted(guardar):
            escritor.writerows(r for _, r in sorted(grupos[janela].items()))
    print(len(guardar), "janelas;", len(lidas), "com correção")


if __name__ == "__main__":
    main(*sys.argv[1:])
