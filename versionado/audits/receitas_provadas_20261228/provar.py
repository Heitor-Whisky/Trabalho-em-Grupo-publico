"""Compara os controles do motor com e sem as regras deste lote, em todas as linhas dos documentos do lote (última versão nos ITR dos dados abertos da CVM).

Uso: ``python versionado/audits/receitas_provadas_20261228/provar.py <pasta com itr_cia_aberta_AAAA.zip>``. Falha se mudar alguma linha além das corrigidas, ou se uma corrigida não valer."""
import csv
import json
from pathlib import Path
import sys

import polars as pl

from marketdata.services.accounting_controls import AccountingControls
from marketdata.services.accounting_treatment import AccountingTreatment
from marketdata.sources.cvm.parser_statements import FinancialStatementsParser

AQUI = Path(__file__).resolve().parent
PREFIXO = "WINDOW_READ_REVENUE_20261228_"


def ler(caminho):
    return json.loads(Path(caminho).read_text(encoding="utf8"))


def linhas_dos_documentos(pasta, lidas):
    partes = []
    for ano in sorted({ano for _, ano in ANOS}):
        codigos = {r["company_id"][-6:] for r in lidas if (r["document_id"], ano) in ANOS}
        tabela = FinancialStatementsParser().parse(Path(pasta) / f"itr_cia_aberta_{ano}.zip", company_cvm_codes=codigos).with_columns(pl.lit("ITR").alias("document_type"))
        partes.append(AccountingTreatment().transform(tabela.filter(pl.col("document_id").is_in([d for d, a in ANOS if a == ano])))["canonical"])
    return pl.concat(partes, how="vertical_relaxed")


ANOS = {("7970", 2011), ("10741", 2011), ("17335", 2012), ("20260", 2012), ("30741", 2013), ("40161", 2014), ("69699", 2017), ("70142", 2017), ("65789", 2017), ("68291", 2017), ("74857", 2018), ("77171", 2018), ("79226", 2018), ("83639", 2019), ("86426", 2019), ("130049", 2023), ("141113", 2024)}  # documento e ano do arquivo da CVM


def main(pasta):
    with (AQUI / "linhas.csv").open(encoding="utf8", newline="") as arquivo:
        lidas = list(csv.DictReader(arquivo))
    if {r["document_id"] for r in lidas} != {d for d, _ in ANOS}:
        raise SystemExit("ANOS não tem os documentos de linhas.csv")
    linhas = linhas_dos_documentos(pasta, lidas)
    politica = ler("versionado/audits/v17_20261030/policy_B_v17.json") | ler("versionado/live/politica_controles_provas.json")["provas"][0]["para"]
    regras = [r for r in ler("versionado/live/regras_curadas.json")["rules"] if r["match"].get("document_id") in {d for d, _ in ANOS}]
    antes, depois = ({r["canonical_id"]: r for r in AccountingControls({"rules": lista}, politica).transform(linhas)["accounts"].to_dicts()}
                     for lista in ([r for r in regras if not r["rule_id"].startswith(PREFIXO)], regras))
    certo = {r["canonical_id"]: int(r["certo"]) for r in lidas}
    for k, valor in certo.items():
        if k not in depois or depois[k]["quality_status"] != "available" or int(depois[k]["analytic_value"]) != valor:
            raise SystemExit(f"regra sem efeito: {k}")
    outras = [depois[k] for k in depois if antes[k] != depois[k] and k not in certo]
    for r in outras:
        print("mudou além das corrigidas:", r["document_id"], r["consolidated"], r["statement_type"], r["account_code"], r["start_date"], r["end_date"],
              antes[r["canonical_id"]]["analytic_value"], r["analytic_value"], antes[r["canonical_id"]]["quality_status"], r["quality_status"])
    print(f"{linhas['document_id'].n_unique()} documentos, {linhas.height} linhas: {len(certo)} corrigidas, {len(outras)} outras mudaram")
    return bool(outras)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
