"""Procura, em todas as versões de todos os documentos, o lucro publicado sem a parte dos minoritários que ainda não foi lido.

    python versionado/audits/minoritarios_na_descontinuada_20261224/buscar.py --linhas "PASTA/accounting_released/*.parquet" --saida faltam.parquet

Aplica ``gerar_regras.ler_janela`` às linhas liberadas e tira o que já está em linhas.csv ou já tem o lucro corrigido por outra regra curada. A companhia entra
quando alguma janela dela difere 1% ou mais do publicado, e então entram todas, em todos os documentos: o trimestre, o acumulado e o ano se somam e se subtraem, e precisam estar na mesma base.
As outras só são contadas. Sai com 1 quando sobra janela sem leitura. ``--saida`` grava as linhas dos documentos que sobram, no formato de linhas.csv.
"""
import argparse
import csv
import glob
import json
from pathlib import Path

import polars as pl

import gerar_regras as gerador

COLUNAS = ["company_id", "document_id", "filing_version", "filing_date", "statement_type", "account_code", "account_name", "consolidated", "start_date", "end_date", "currency", "scale",
           "equity_column", "exercise_order", "canonical_id", "analytic_value", "source_sha256"]
JANELA = ["document_id", "start_date", "end_date"]
CORTE = 0.01
PARTES = ["Participação dos Não Controladores", "Patrimônio Líquido", "Patrimônio Líquido Consolidado"]


def interessa():
    conta, quadro, consolidado = pl.col("account_code"), pl.col("statement_type"), pl.col("consolidated")
    return ((quadro == "DRE") & (consolidado & conta.str.contains(r"^3\.(09$|10|11)") | ~consolidado & (conta == "3.11"))
            | consolidado & ((quadro == "DVA") & conta.is_in(["7.08.04", "7.08.04.04"]) | (quadro == "DFC_MI") & (conta == "6.01.01.01")
                             | (quadro == "DMPL") & (conta == "5.05.01") & pl.col("equity_column").is_in(PARTES)))


def liberadas(padrao):
    """As linhas das janelas em que a 3.10 consolidada tem valor."""
    arquivos = sorted(glob.glob(padrao))
    if not arquivos:
        raise SystemExit(f"nenhum arquivo em {padrao}")
    partes = []
    for arquivo in arquivos:
        linhas = (pl.scan_parquet(arquivo).select(COLUNAS).filter(interessa())
                  .with_columns(pl.col("analytic_value").cast(pl.Float64), *[pl.col(c).cast(pl.String) for c in ("document_id", "filing_version", "start_date", "end_date", "filing_date")]).collect())
        com_valor = linhas.filter((pl.col("account_code") == "3.10") & (pl.col("analytic_value").fill_null(0) != 0)).select(JANELA).unique()
        partes.append(linhas.join(com_valor, on=JANELA, how="semi"))
    return pl.concat(partes, how="vertical_relaxed").unique("canonical_id")


def achadas(linhas):
    """As janelas que o critério alcança, com o que ele leu."""
    grupos = {}
    for r in linhas.iter_rows(named=True):
        texto = r | {"analytic_value": "" if r["analytic_value"] is None else f"{r['analytic_value']:.0f}"}
        grupos.setdefault(tuple(r[c] for c in JANELA), {})[str(r["consolidated"]), r["statement_type"], r["account_code"], r["equity_column"] or ""] = texto
    saida = []
    for janela, quadros in sorted(grupos.items()):
        if not all(quadros.get(("True", "DRE", c, ""), {}).get("analytic_value") for c in ("3.09", "3.10", "3.11")):
            continue
        lida, _ = gerador.ler_janela(quadros)
        if lida:
            total = quadros["True", "DRE", "3.11", ""]
            saida.append(dict(zip(JANELA, janela)) | {"company_id": total["company_id"], "publicado": total["analytic_value"], "certo": f"{lida['certo']:.0f}", "conta": lida["conta"],
                                                      "provas": "; ".join(lida["provas"]), "confirma": "; ".join(lida["confirma"]), "canonical_id": total["canonical_id"]})
    return saida


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--linhas", required=True, help="padrão dos parquets de linhas liberadas")
    parser.add_argument("--saida", type=Path, help="parquet com as linhas dos documentos que sobram")
    args = parser.parse_args(argv)
    linhas = liberadas(args.linhas)
    with (gerador.AQUI / "linhas.csv").open(encoding="utf8", newline="") as arquivo:
        lidas = {r["canonical_id"] for r in csv.DictReader(arquivo)}
    catalogo = json.loads(gerador.REGRAS.read_text(encoding="utf8"))["rules"]
    lidas |= {r["match"].get("canonical_id") for r in catalogo}
    corrigidas = {r["match"]["company_id"] for r in catalogo if r["rule_id"].startswith(gerador.PREFIXO)}
    todas = achadas(linhas)
    corrigidas |= {j["company_id"] for j in todas if abs(int(j["certo"]) - int(j["publicado"])) >= CORTE * abs(int(j["publicado"]))}
    faltam = [j for j in todas if j["company_id"] in corrigidas and j["canonical_id"] not in lidas]
    print(f"{len(todas)} janelas com o erro, {sum(j['company_id'] in corrigidas for j in todas)} delas em companhias com alguma diferença de 1% ou mais; sem leitura: {len(faltam)}, em {len({j['document_id'] for j in faltam})} documentos")
    for j in faltam:
        print(" ", j["company_id"], j["document_id"], j["start_date"], "a", j["end_date"], j["publicado"], "contra", j["certo"], "|", j["provas"], "|", j["confirma"] or "sem confirmação")
    if args.saida:
        linhas.filter(pl.col("document_id").is_in({j["document_id"] for j in faltam})).write_parquet(args.saida)
    return 1 if faltam else 0


if __name__ == "__main__":
    raise SystemExit(main())
