"""Versão substituída até o corte, para os trimestres aceitos (achado da conferência da rota única da DRE, 08/12/2026; 014346 em 2024-09).

Os trimestres aceitos somam cada trimestre como ele foi observado no próprio corte, isto é, pela primeira versão do documento. Quando a companhia
reapresenta o documento antes do corte da linha de doze meses, o número conhecido nesse corte é o da versão nova (decisão do pesquisador de
08/12/2026: o documento reapresentado vale pela versão 1 só até a reapresentação). A soma com o número da versão antiga não é o que se sabia.

Aqui o preparo lista, para cada documento, a data de entrega da primeira versão posterior que o substitui, e a lista vai para a chave
``superseded_version_guard`` dos trimestres aceitos (marketdata/services/accepted_quarters.py), que barra a soma quando um documento dela foi
substituído até o corte. A regra é igual para todas as companhias; as constantes ficam em data/live/versao_substituida.json:

- ``statements``: as demonstrações de fluxo comparadas (DRE, DFC e DVA), no exercício corrente do documento;
- ``only_when_changed``: verdadeiro, só conta a versão posterior que muda algum número dessas demonstrações (a reapresentação que repete os
  números não muda o que se sabia); falso, conta qualquer versão posterior. A versão posterior sem contas lidas conta como mudança: sem o
  documento não há prova de que os números são os mesmos.
"""
import hashlib
import json
from pathlib import Path
from typing import Optional

import polars as pl

RULE = Path("data/live/versao_substituida.json")
KEYS = {"version", "decisao", "statements", "only_when_changed"}
COLUMNS = {"document_key": pl.String, "company_id": pl.String, "document_type": pl.String, "reference_date": pl.String, "filing_version": pl.Int64,
           "filing_date": pl.String, "next_document_key": pl.String, "next_filing_version": pl.Int64, "next_filing_date": pl.String,
           "later_versions": pl.Int64, "later_versions_equal": pl.Int64, "later_versions_without_date": pl.Int64}
SAME = ["company_id", "document_type", "reference_date"]


def validate(rule: dict) -> dict:
    if set(rule) != KEYS or not rule.get("version") or not isinstance(rule["only_when_changed"], bool):
        raise ValueError(f"{RULE}: as chaves são {sorted(KEYS)}, com version e only_when_changed (verdadeiro ou falso)")
    if not isinstance(rule["statements"], list) or not rule["statements"] or any(not isinstance(s, str) for s in rule["statements"]):
        raise ValueError(f"{RULE}: statements é a lista das demonstrações comparadas")
    return rule


def settings(root) -> Optional[dict]:
    """The rule, checked; None when the file does not exist."""
    path = Path(root) / RULE
    return validate(json.loads(path.read_text("utf8"))) if path.exists() else None


def _signatures(accounts: pl.DataFrame, statements: list) -> dict:
    """document_key -> sha256 of the current-exercise rows of the compared statements (scope, account, window and value)."""
    rows = (accounts.filter(pl.col("statement_type").is_in(statements) & (pl.col("exercise_order") == "ÚLTIMO"))
            .select("document_key", pl.concat_str([pl.col("statement_type"), pl.col("consolidated").cast(pl.String), pl.col("account_code"),
                                                   pl.col("start_date").cast(pl.String).str.slice(0, 10), pl.col("end_date").cast(pl.String).str.slice(0, 10),
                                                   pl.col("analytic_value").cast(pl.Float64).round(2).cast(pl.String)], separator="|",
                                                  ignore_nulls=False).fill_null("?").alias("row"))
            .unique().sort("document_key", "row").group_by("document_key", maintain_order=True).agg(pl.col("row").str.join("\n")))
    return {key: hashlib.sha256(text.encode()).hexdigest() for key, text in rows.iter_rows()}


def superseded(documents: pl.DataFrame, accounts: pl.DataFrame, rule: dict) -> pl.DataFrame:
    """One row per document with a later version. next_*: the first later version (by filing date) that counts under the rule; empty when every
    later version repeats the numbers, or when none that counts has a filing date.

    ``documents``: document_key, company_id, document_type, reference_date, filing_version, filing_date; ``accounts``: document_key, statement_type,
    consolidated, account_code, start_date, end_date, exercise_order, analytic_value."""
    docs = (documents.select("document_key", "company_id", "document_type", pl.col("reference_date").cast(pl.String).str.slice(0, 10),
                             pl.col("filing_version").cast(pl.Int64), pl.col("filing_date").cast(pl.String).str.slice(0, 10))
            .unique("document_key").sort(*SAME, "filing_version", "document_key"))
    signature = _signatures(accounts, rule["statements"]) if rule["only_when_changed"] else {}
    out = []
    for _, group in docs.group_by(SAME, maintain_order=True):
        versions = group.to_dicts()
        for i, doc in enumerate(versions):
            later = [v for v in versions[i + 1:] if v["filing_version"] > doc["filing_version"]]
            if not later:
                continue
            equal = [v for v in later if rule["only_when_changed"] and signature.get(doc["document_key"]) is not None
                     and signature.get(v["document_key"]) == signature[doc["document_key"]]]
            counts = [v for v in later if v not in equal]
            dated = sorted((v for v in counts if v["filing_date"]), key=lambda v: (v["filing_date"], v["filing_version"]))
            first = dated[0] if dated else None
            out.append({**doc, "next_document_key": first["document_key"] if first else None, "next_filing_version": first["filing_version"] if first else None,
                        "next_filing_date": first["filing_date"] if first else None, "later_versions": len(later), "later_versions_equal": len(equal),
                        "later_versions_without_date": len(counts) - len(dated)})
    return pl.DataFrame(out, schema=COLUMNS).sort("document_key")


def guard(found: pl.DataFrame, rule: dict) -> dict:
    """The accepted-quarter key: document_key -> filing date of the version that supersedes it. The version follows the rule and the list."""
    listed = {k: d for k, d in found.filter(pl.col("next_filing_date").is_not_null()).select("document_key", "next_filing_date").iter_rows()}
    digest = hashlib.sha256(json.dumps(listed, sort_keys=True).encode()).hexdigest()[:12]
    return {"version": f"{rule['version']}-{digest}", "rule_version": rule["version"], "only_when_changed": rule["only_when_changed"],
            "statements": list(rule["statements"]), "superseded": listed}
