"""Tira dos dados abertos da CVM as linhas que gerar_regras.py lê.

    python buscar.py PASTA_DOS_ZIPS LINHAS.parquet [PASTA_DO_RAD]

PASTA_DOS_ZIPS tem os ``dfp_cia_aberta_AAAA.zip`` e ``itr_cia_aberta_AAAA.zip``. LINHAS.parquet são as linhas liberadas da conta 3.11, de todas as versões
(/mnt/project-files/revisao_pr231_final_20261225): dão o documento, a escala e o arquivo de origem de cada janela. O ``canonical_id`` das outras contas da DRE sai da mesma chave.

Os dados abertos só guardam a última versão de cada documento. PASTA_DO_RAD tem os pacotes das versões substituídas, um ``ID_DO_DOCUMENTO.zip`` por entrega, como o RAD os serve."""
import csv
from decimal import Decimal
import io
from pathlib import Path
import re
import sys
import zipfile

import duckdb
import polars as pl

from gerar_regras import AQUI, COLUNAS as MUTACAO, NOME, SELETORES, ler_todas
from marketdata.services.accounting_treatment import KEY
from marketdata.sources.cvm import rad_versions as rad

COLUNAS = [*SELETORES[:3], "filing_date", *SELETORES[3:5], "account_name", *SELETORES[5:], "analytic_value", "source_sha256"]
JANELA = ["document_id", "consolidated", "start_date", "end_date"]
QUADROS = re.compile(r"_(DRE|DVA|DFC_MI|DFC_MD|DMPL)_(con|ind)_\d{4}\.csv")
# A coluna de cada parte na mutação do pacote: o número dela até 2023, e o campo do XML de 2024 em diante.
COLUNAS_DO_RAD = {MUTACAO["controladores"]: ("6", "PatrimonioLiquido"), MUTACAO["minoritarios"]: ("7", "PatrimonioLiquidoAcionistasNaoControl"), MUTACAO["total"]: ("8", "PatrimonioLiquidoConsolidado")}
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


def do_criterio(quadro, consolidado, conta, nome):
    """O mesmo recorte de ``ler_zip``."""
    if quadro == "DRE":
        return conta == "3.11" or consolidado and (conta in DRE or conta.startswith("3.04."))
    if not consolidado:
        return False
    if quadro == "DVA":
        return conta == "7.08.04" or bool(re.match(r"7\.08\.0[45]\.", conta) and NOME.search(nome))
    return quadro in ("DFC_MI", "DFC_MD") and conta == "6.01.01.01"


def mutacao_do_rad(reduzido, periodos):
    """O lucro na mutação do patrimônio consolidada, que ``parse_package`` não lê: (conta, nome, início, fim, coluna, valor)."""
    with zipfile.ZipFile(io.BytesIO(reduzido)) as z:
        if novo := rad._statements_xml(z.namelist()):
            for quadro in rad._xml(z.read(novo[0])).iterfind("*/Formulario/DfConsolidadas/DemonstracaoMutacoesPatrimonioLiquido/DMPL"):
                inicio, fim = (rad._br_date(quadro.findtext(f"Periodo/{k}")).isoformat() for k in ("DtInicio", "DtFim"))
                for conta in quadro.iterfind("Contas/Conta"):
                    if conta.findtext("CodigoConta") == "5.05.01":
                        yield from (("5.05.01", conta.findtext("DescricaoConta"), inicio, fim, coluna, rad._br_number(conta.findtext(campo))) for coluna, (_, campo) in COLUNAS_DO_RAD.items())
            return
        for item in rad._xml(z.read("InfoFinaDFin.xml")):
            plano, periodo = item.find("PlanoConta"), int(item.findtext("PeriodoDemonstracaoFinanceira/NumeroIdentificacaoPeriodo") or 0)
            quadro, tipo, conta = (plano.findtext(k) for k in ("VersaoPlanoConta/CodigoTipoDemonstracaoFinanceira", "VersaoPlanoConta/CodigoTipoInformacaoFinanceira", "NumeroConta"))
            if (quadro, tipo, conta) == ("8", "2", "5.05.01") and periodo in periodos:
                yield from ((conta, item.findtext("DescricaoConta1"), *periodos[periodo], coluna, Decimal(item.findtext(f"ValorConta{k}"))) for coluna, (k, _) in COLUNAS_DO_RAD.items())


def ler_rad(caminho):
    """As mesmas contas em um pacote do RAD, de uma versão que os dados abertos não guardam mais."""
    reduzido = rad.reduce_package(caminho.read_bytes())
    lido = rad.parse_package(reduzido)
    escala = {"UNIDADE": 1, "MIL": 1000, "MILHAO": 1_000_000}[lido["scale"]]
    linhas = [(r["statement_type"], r["consolidated"], r["account_code"], r["account_name"], r["start_date"], r["end_date"], None, r["value"] * escala)
              for r in lido["rows"] if do_criterio(r["statement_type"], r["consolidated"], r["account_code"], r["account_name"])]
    linhas += [("DMPL", True, conta, nome, inicio, fim, coluna, valor * escala) for conta, nome, inicio, fim, coluna, valor in mutacao_do_rad(reduzido, lido["periods"])]
    return pl.DataFrame(linhas, orient="row", schema={"statement_type": pl.String, "consolidated": pl.Boolean, "account_code": pl.String, "account_name": pl.String, "start_date": pl.String, "end_date": pl.String,
                                                      "equity_column": pl.String, "analytic_value": pl.Decimal(38, 10)}).with_columns(pl.lit(caminho.stem).alias("document_id"))


def com_id(linhas):
    with duckdb.connect() as con:
        con.register("linhas", linhas.to_arrow())
        chave = ",".join(f"{k}:={k}" for k in KEY)
        return pl.from_arrow(con.sql(f"SELECT *, sha256(to_json(struct_pack({chave}))) AS canonical_id FROM linhas").to_arrow_table())


def buscar(zips, liberadas, pacotes=()):
    c = pl.col
    lucro = (pl.scan_parquet(liberadas).filter((c("account_code") == "3.11") & (c("statement_type") == "DRE")).select(*KEY, "filing_date", "source_sha256").collect().unique(JANELA)
             .drop("statement_type", "account_code", "equity_column"))
    candidatas = []
    for ler, caminho in [(ler_zip, z) for z in zips] + [(ler_rad, p) for p in pacotes]:
        t = ler(caminho).join(lucro, on=JANELA)
        com_nome = c("account_code").str.starts_with("3.04.") & c("account_name").str.contains("(?i)" + NOME.pattern) & (c("analytic_value") != 0)
        candidatas.append(t.with_columns(com_nome.alias("com_nome")).select(pl.col(sorted([*t.columns, "com_nome"]))))
    t = pl.concat(candidatas)
    t = t.filter(c("company_id").is_in(t.filter("com_nome")["company_id"].unique().to_list()) & ((c("analytic_value") != 0) | ~c("account_code").str.starts_with("3.04.") | c("account_name").str.contains("(?i)" + NOME.pattern)))
    return com_id(t.unique([*JANELA, "statement_type", "account_code", "equity_column"]))


def main(pasta, liberadas, do_rad=None):
    linhas = buscar(sorted(Path(pasta).glob("*_cia_aberta_*.zip")), liberadas, sorted(Path(do_rad).glob("*.zip")) if do_rad else ())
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
