"""Compara os controles do motor com e sem as regras deste lote, em todas as linhas dos documentos do lote.

Uso: ``python versionado/audits/lucro_proxima_versao_20261228/provar.py <pasta com as linhas normalizadas em parquet>``. Falha se mudar algo além da conta corrigida e do que dependia dela."""
import csv
import json
from pathlib import Path
import sys

import polars as pl

from marketdata.services.accounting_controls import AccountingControls

AQUI = Path(__file__).resolve().parent
PREFIXO = "WINDOW_READ_20261228_"


def ler(caminho):
    return json.loads(Path(caminho).read_text(encoding="utf8"))


def main(pasta):
    with (AQUI / "linhas.csv").open(encoding="utf8", newline="") as arquivo:
        lidas = list(csv.DictReader(arquivo))
    documentos = sorted({r["document_id"] for r in lidas})
    partes = [pl.scan_parquet(p).filter(pl.col("document_id").is_in(documentos)).collect() for p in sorted(Path(pasta).glob("*.parquet"))]
    linhas = pl.concat([p for p in partes if p.height], how="diagonal_relaxed").unique("canonical_id", keep="first", maintain_order=True)
    politica = ler("versionado/audits/v17_20261030/policy_B_v17.json") | ler("versionado/live/politica_controles_provas.json")["provas"][0]["para"]
    regras = [r for r in ler("versionado/live/regras_curadas.json")["rules"] if r["match"].get("document_id") in documentos]
    antes, depois = ({r["canonical_id"]: r for r in AccountingControls({"rules": lista}, politica).transform(linhas)["accounts"].to_dicts()}
                     for lista in ([r for r in regras if not r["rule_id"].startswith(PREFIXO)], regras))
    alvo = {r["canonical_id"] for r in lidas} & set(depois)
    vazias = {r["canonical_id"] for r in lidas if r["criterio"] == "SEM_PROVA"}
    janelas = {tuple(depois[k][c] for c in ("document_id", "start_date", "end_date")) for k in alvo}
    mudou = {k for k in depois if antes[k] != depois[k]}
    totais = zeros = 0
    for k in mudou - alvo:
        a, d = antes[k], depois[k]
        if not d["consolidated"] or d["statement_type"] != "DRE" or tuple(d[c] for c in ("document_id", "start_date", "end_date")) not in janelas:
            raise SystemExit(f"mudou fora das janelas do lote: {d['document_id']} {d['account_code']}")
        if d["account_code"] == "3.11" and a["analytic_value"] == d["analytic_value"]:
            totais += 1  # só sai o aviso de que as partes não somavam o total
        elif d["account_code"] == "3.11.02" and a["analytic_value"] is None and d["analytic_value"] == 0:
            zeros += 1  # o zero publicado dos minoritários volta a valer
        else:
            raise SystemExit(f"mudança não esperada: {d['document_id']} {d['account_code']}")
    if not alvo <= mudou or any((depois[k]["analytic_value"] is None) != (k in vazias) for k in alvo):
        raise SystemExit("há regra sem efeito")
    print(f"{linhas['document_id'].n_unique()} de {len(documentos)} documentos, {linhas.height} linhas: {len(alvo - vazias)} corrigidas, {len(alvo & vazias)} vazias com causa, {totais} totais sem o aviso, {zeros} zeros dos minoritários de volta")
    print("Documentos sem linhas na pasta:", ", ".join(sorted(set(documentos) - set(linhas["document_id"]))) or "nenhum")


if __name__ == "__main__":
    main(sys.argv[1])
