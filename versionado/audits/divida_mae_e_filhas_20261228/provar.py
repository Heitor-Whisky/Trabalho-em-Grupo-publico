"""Compara os controles do motor com e sem as regras deste lote, em todas as linhas dos documentos do lote.

Uso: ``python versionado/audits/divida_mae_e_filhas_20261228/provar.py <pasta com as linhas normalizadas em parquet>``. Falha se mudar algo além das contas corrigidas."""
import csv
import json
from pathlib import Path
import sys

import polars as pl

from marketdata.services.accounting_controls import AccountingControls

AQUI = Path(__file__).resolve().parent
PREFIXO = "DEBT_PARENT_CHILDREN_"


def ler(caminho):
    return json.loads(Path(caminho).read_text(encoding="utf8"))


def main(pasta):
    with (AQUI / "linhas.csv").open(encoding="utf8", newline="") as arquivo:
        lidas = {r["canonical_id"]: r for r in csv.DictReader(arquivo)}
    documentos = sorted({r["document_id"] for r in lidas.values()})
    partes = [pl.scan_parquet(p).filter(pl.col("document_id").is_in(documentos)).collect() for p in sorted(Path(pasta).rglob("*.parquet"))]
    linhas = pl.concat([p for p in partes if p.height], how="diagonal_relaxed").unique("canonical_id", keep="first", maintain_order=True)
    politica = ler("versionado/audits/v17_20261030/policy_B_v17.json") | ler("versionado/live/politica_controles_provas.json")["provas"][0]["para"]
    regras = [r for r in ler("versionado/live/regras_curadas.json")["rules"] if r["match"].get("document_id") in documentos]
    antes, depois = ({r["canonical_id"]: r for r in AccountingControls({"rules": lista}, politica).transform(linhas)["accounts"].to_dicts()}
                     for lista in ([r for r in regras if not r["rule_id"].startswith(PREFIXO)], regras))
    # a regra provada por documento posterior acrescenta uma data ao histórico das outras linhas do documento, com os mesmos valores
    sem_historico = lambda r: {c: v for c, v in r.items() if c != "treatment_timeline"}
    mudou = {k for k in depois if sem_historico(antes[k]) != sem_historico(depois[k])}
    if mudou != set(lidas):
        raise SystemExit(f"mudaram {len(mudou)} linhas, e o lote tem {len(lidas)}: {[(depois[k]['document_id'], depois[k]['account_code']) for k in mudou ^ set(lidas) if k in depois]}")
    for k in sorted(mudou, key=lambda k: (depois[k]["document_id"], depois[k]["end_date"], depois[k]["account_code"])):
        print(depois[k]["document_id"], depois[k]["end_date"], depois[k]["account_code"], int(antes[k]["analytic_value"]) // 1000, "->", int(depois[k]["analytic_value"]) // 1000)
    print(f"{linhas['document_id'].n_unique()} de {len(documentos)} documentos, {linhas.height} linhas: {len(mudou)} corrigidas, nenhuma outra mudou")


if __name__ == "__main__":
    main(sys.argv[1])
