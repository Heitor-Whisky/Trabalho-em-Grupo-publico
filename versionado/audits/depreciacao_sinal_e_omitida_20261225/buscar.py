"""Tira das linhas liberadas de todas as versões as janelas e as provas que gerar_regras.py lê.

    python buscar.py LINHAS_DEPRECIACAO.parquet CONTROLES.parquet PASTA_DOS_ZIPS

LINHAS_DEPRECIACAO.parquet tem as contas 7.03 a 7.05 do valor adicionado e as linhas de depreciação do fluxo de caixa; CONTROLES.parquet, as linhas que o catálogo já trata, que ficam de fora;
PASTA_DOS_ZIPS, os dados abertos da CVM, de onde saem os custos do valor adicionado (7.02), que as linhas liberadas do estudo não trazem. Os dados abertos só guardam a última versão."""
import csv
from pathlib import Path
import re
import sys
import zipfile

import polars as pl

from gerar_regras import AQUI, FOLGA, NOME, SELETORES, omitidas

c = pl.col
JANELA = ["document_id", "consolidated", "start_date", "end_date"]
FORA = r"(?i)[áa]gio|capta|juros|antecipad|impairment|recuper|custo|deb[êe]nture|empr[ée]st|financ|transa|comiss|valor presente|receita|stand|remensura"
COLUNAS = [*SELETORES[:3], "filing_date", *SELETORES[3:5], "account_name", *SELETORES[5:], "analytic_value", "source_sha256"]
PROVA = ["canonical_id", "documento", "entregue", "consolidado", "quadro", "conta", "nome", "valor"]


def custos(pasta, documentos):
    partes = []
    for caminho in sorted(Path(pasta).glob("*_cia_aberta_*.zip")):
        with zipfile.ZipFile(caminho) as z:
            def tabela(nome):
                return pl.read_csv(z.read(nome), separator=";", encoding="latin-1", quote_char=None, infer_schema=False, truncate_ragged_lines=True)
            indice = next(n for n in z.namelist() if re.fullmatch(r"(itr|dfp)_cia_aberta_\d{4}\.csv", n))
            chave = tabela(indice).select(c("CD_CVM").str.zfill(6), "DT_REFER", "VERSAO", c("ID_DOC").alias("document_id")).filter(c("document_id").is_in(documentos)).unique()
            for nome in z.namelist():
                if chave.height and (achado := re.search(r"_DVA_(con|ind)_\d{4}\.csv", nome)):
                    partes.append(tabela(nome).filter(c("CD_CONTA").str.contains(r"^7\.02\.\d\d(\.\d\d)?$")).with_columns(c("CD_CVM").str.zfill(6)).join(chave, on=["CD_CVM", "DT_REFER", "VERSAO"]).select(
                        "document_id", pl.lit(achado[1] == "con").alias("consolidated"), c("DT_INI_EXERC").alias("start_date"), c("DT_FIM_EXERC").alias("end_date"), c("CD_CONTA").alias("account_code"),
                        c("DS_CONTA").alias("account_name"), (c("VL_CONTA").cast(pl.Decimal(38, 10)) * pl.when(c("ESCALA_MOEDA").str.starts_with("MIL")).then(1000).otherwise(1)).alias("analytic_value")))
    return pl.concat(partes)


def restos(pasta):
    """Lê linhas.csv e provas.csv já escritos. Os custos mostrados à parte (3.02.xx da demonstração do resultado, 7.02.xx do valor adicionado), da mesma companhia e com o mesmo começo de período,
    iguais à conta de insumos menos a depreciação."""
    linhas, _, doses = omitidas()
    casos = pl.DataFrame([{"canonical_id": linhas[j]["canonical_id"], "empresa": linhas[j]["company_id"][-6:], "ini": j[2], "ate": j[3], "insumos": conta, "resto": custo - valor}
                          for j, (valor, contas) in doses.items() for conta, custo in contas.items() if custo - valor > FOLGA], schema_overrides={"resto": pl.Decimal(38, 10)})
    partes = []
    for caminho in sorted(Path(pasta).glob("*_cia_aberta_*.zip")):
        with zipfile.ZipFile(caminho) as z:
            def tabela(nome):
                return pl.read_csv(z.read(nome), separator=";", encoding="latin-1", quote_char=None, infer_schema=False, truncate_ragged_lines=True).with_columns(c("CD_CVM").str.zfill(6)).filter(
                    c("CD_CVM").is_in(casos["empresa"].unique().to_list()))
            indice = next(n for n in z.namelist() if re.fullmatch(r"(itr|dfp)_cia_aberta_\d{4}\.csv", n))
            chave = tabela(indice).select("CD_CVM", "DT_REFER", "VERSAO", c("ID_DOC").alias("documento"), c("DT_RECEB").alias("entregue")).unique()
            for nome in z.namelist():
                if achado := re.search(r"_(DVA|DRE)_(con|ind)_\d{4}\.csv", nome):
                    t = tabela(nome).filter(c("CD_CONTA").str.contains(r"^(3|7)\.02\.\d\d(\.\d\d)?$")).join(chave, on=["CD_CVM", "DT_REFER", "VERSAO"])
                    partes.append(t.select(c("CD_CVM").alias("empresa"), "documento", "entregue", pl.lit(achado[2] == "con").alias("consolidado"), pl.lit(achado[1]).alias("quadro"), c("CD_CONTA").alias("conta"),
                                           c("DS_CONTA").alias("nome"), c("DT_INI_EXERC").alias("ini"), c("DT_FIM_EXERC").alias("fim"),
                                           (c("VL_CONTA").cast(pl.Decimal(38, 10)) * pl.when(c("ESCALA_MOEDA").str.starts_with("MIL")).then(1000).otherwise(1)).alias("valor")))
    iguais = casos.join(pl.concat(partes), on=["empresa", "ini"]).filter((c("fim") >= c("ate")) & ((c("valor").abs() - c("resto")).abs() <= FOLGA / 2))
    escrever("restos.csv", iguais.select("canonical_id", "insumos", *PROVA[1:7], "ini", "fim", "valor").unique().sort("canonical_id", "insumos", "entregue", "documento", "consolidado", "conta"), "valor")


def main(depreciacao, controles, pasta):
    linhas = pl.read_parquet(depreciacao).join(pl.scan_parquet(controles).filter(c("treatment_timeline").is_not_null()).select("canonical_id", pl.lit(True).alias("tratada")).collect(), on="canonical_id", how="left")
    dva = linhas.filter(c("statement_type") == "DVA")
    contas = dva.filter(c("account_code").is_in(["7.03", "7.04", "7.04.01", "7.05"])).pivot("account_code", index=JANELA, values="analytic_value", aggregate_function="first")
    fluxo = linhas.filter(c("statement_type").str.starts_with("DFC") & c("account_name").str.contains("(?i)" + NOME.pattern) & ~c("account_name").str.contains(FORA) & (c("analytic_value") != 0))
    zero = (c("7.04.01") == 0) & (c("7.04").fill_null(0) == 0)
    casos = contas.filter((c("7.04.01") > 0) | zero).join(fluxo.select(JANELA).unique(), on=JANELA, how="left", coalesce=True)
    com_fluxo = fluxo.select(JANELA).unique().with_columns(pl.lit(True).alias("com_fluxo"))
    casos = casos.join(com_fluxo, on=JANELA, how="left").filter((c("7.04.01") > 0) | c("com_fluxo").fill_null(False))
    alvo = dva.filter((c("account_code") == "7.04.01") & c("tratada").is_null()).join(casos.select(JANELA), on=JANELA, how="semi")
    periodo = ["company_id", "consolidated", "start_date", "end_date"]
    chave = alvo.select("canonical_id", *JANELA, "company_id")
    candidatas = pl.concat([fluxo, dva.filter((c("account_code") == "7.04.01") & (c("analytic_value") < 0) & c("tratada").is_null())])
    da_janela = chave.join(candidatas.rename({"canonical_id": "outro"}).select("outro", "document_id", *periodo, "filing_date", "statement_type", "account_code", "account_name", "analytic_value"),
                           on=periodo, suffix="_p")
    provas = da_janela.select("canonical_id", c("document_id_p").alias("documento"), c("filing_date").alias("entregue"), c("consolidated").alias("consolidado"), c("statement_type").alias("quadro"),
                              c("account_code").alias("conta"), c("account_name").alias("nome"), c("analytic_value").alias("valor"))
    zeradas = alvo.filter(c("analytic_value") == 0)
    custo = zeradas.select("canonical_id", "filing_date", *JANELA).join(custos(pasta, zeradas["document_id"].unique().to_list()).filter(c("analytic_value") < 0), on=JANELA)
    provas = pl.concat([provas, custo.select("canonical_id", c("document_id").alias("documento"), c("filing_date").alias("entregue"), c("consolidated").alias("consolidado"), pl.lit("DVA").alias("quadro"),
                                            c("account_code").alias("conta"), c("account_name").alias("nome"), c("analytic_value").alias("valor"))], how="vertical_relaxed").unique()
    quadro = dva.filter(c("account_code").is_in(["7.03", "7.04", "7.04.01", "7.05"])).join(alvo.select(JANELA), on=JANELA, how="semi")
    escrever("linhas.csv", quadro.select(COLUNAS).sort("document_id", "consolidated", "start_date", "end_date", "account_code"), "analytic_value")
    escrever("provas.csv", provas.select(PROVA).sort(PROVA), "valor")
    restos(pasta)


def escrever(nome, tabela, valor):
    with (AQUI / nome).open("w", encoding="utf8", newline="") as arquivo:
        escritor = csv.DictWriter(arquivo, tabela.columns, lineterminator="\n")
        escritor.writeheader()
        for r in tabela.iter_rows(named=True):
            escritor.writerow({k: "" if v is None else v for k, v in r.items()} | {valor: f"{r[valor].normalize():f}"})
    print(nome, tabela.height)


if __name__ == "__main__":
    main(*sys.argv[1:])
