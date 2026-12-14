"""Comparativo copiado de um saldo posterior (conferência E9m da fase E, 14/12/2026).

O mecanismo, em português simples: o balanço de um ITR ou DFP traz, ao lado do saldo do período, a coluna comparativa com o saldo de uma data
anterior (o fim do exercício anterior). Às vezes a companhia não preenche essa coluna com o saldo daquela data e repete nela o saldo de uma data
posterior. Na 003174, os ITRs do 1º ao 3º trimestre de 2011 trazem como balanço consolidado de 31/12/2010 o balanço consolidado de 31/03/2011,
idêntico nas 7 contas com valor (PL de R$ 85,3 milhões; o individual de 31/12/2010 é −R$ 72,6 milhões em todos os documentos, e a companhia só
passou a publicar o consolidado em 2011). Depois da troca do zero pelo próprio período (PR 107 e 108, cartão "Aceitar o comparativo"), esse número
entrava como saldo de 2010: tem documento, mas é de outra data.

Decisão do pesquisador, igual para todas as companhias (cartão de 14/12/2026 20:59 UTC, "Recusar a cópia (NA)"): o comparativo consolidado do
balanço idêntico, em todas as contas diferentes de zero, ao saldo consolidado de uma data posterior fica NA com causa.

A regra: um bloco é o balanço inteiro (BPA e BPP juntos), um escopo, uma moeda e uma data da coluna comparativa (ordem do exercício diferente
de ÚLTIMO) de uma versão de um documento, com as linhas de valor em dinheiro. A comparação é feita nos totais de 1º e 2º nível (``totals``: ativo,
circulante, não circulante, passivo e PL), porque a companhia pode reclassificar subcontas ao copiar (003174, ITR 3T11: 41 de 44 contas iguais,
ativo e PL iguais; conferência E9n). O bloco é cópia quando tem pelo menos ``min_accounts`` desses totais
diferentes de zero e existe um saldo do próprio período (coluna ÚLTIMO, data de referência igual à do saldo) da mesma companhia,
escopo e moeda, com data posterior à do comparativo, entregue até o comparativo (a versão mais recente entregue até ele), que traz cada um
desses totais com o mesmo valor, e o saldo do próprio período da data do comparativo, se existe e foi entregue até ele, não traz esses mesmos
valores (aí o saldo só não mudou, como numa companhia casca com o mesmo caixa e o mesmo PL por um ano). Cada linha disponível do bloco (as zero também) vira NA com causa: regra curada ``mark_not_reported_window``
com o prefixo da regra. Como nas marcas de zero, o prefixo está na chave da troca pelo próprio período (zero_comparativo.json,
``own_period_also``; revisão do PR 109, A1): a célula lê o balanço do próprio período da data, quando existe, e fica NA sem ele (003174, 2010). A prova está no próprio documento do comparativo e no do saldo
posterior, ambos conhecidos na entrega do comparativo, então a regra vale desde ela. As constantes ficam em versionado/live/comparativo_copiado.json.
"""
import hashlib
import json
from pathlib import Path
from typing import Optional

import polars as pl

from marketdata.live.zero_comparativo import COLUMNS, CURRENT, RAD, SELECTORS, _shaped

RULE = Path("versionado/live/comparativo_copiado.json")
KEYS = {"version", "decisao", "prefix", "statements", "consolidated", "totals", "min_accounts", "reason", "category"}
BLOCK = ["company_id", "document_id", "filing_version", "consolidated", "currency", "end_date", "exercise_order"]  # the whole balance, BPA and BPP


def validate(rule: dict) -> dict:
    if not isinstance(rule, dict) or set(rule) != KEYS or not rule["version"]:
        raise ValueError(f"{RULE}: chaves esperadas {sorted(KEYS)}")
    if not rule["prefix"].startswith("MECHANICAL_") or not rule["prefix"].endswith("_") or rule["prefix"].startswith("MECHANICAL_ZERO_"):
        raise ValueError(f"{RULE}: prefix próprio, MECHANICAL_..._, fora dos prefixos de zero que a troca pelo próprio período alcança")
    if not rule["statements"] or not set(rule["statements"]) <= {"BPA", "BPP"}:
        raise ValueError(f"{RULE}: statements só do balanço (BPA, BPP)")
    if not rule["consolidated"] or not set(rule["consolidated"]) <= {True, False}:
        raise ValueError(f"{RULE}: consolidated é uma lista com true e/ou false")
    if not rule["totals"] or len(set(rule["totals"])) != len(rule["totals"]) or not all(isinstance(c, str) and c[:1] in "12" for c in rule["totals"]):
        raise ValueError(f"{RULE}: totals são contas do balanço (1..., 2...), sem repetir")
    if not isinstance(rule["min_accounts"], int) or not 1 <= rule["min_accounts"] <= len(rule["totals"]):
        raise ValueError(f"{RULE}: min_accounts inteiro, de 1 ao número de totals")
    return rule


def settings(root) -> Optional[dict]:
    path = Path(root) / RULE
    return validate(json.loads(path.read_text("utf8"))) if path.exists() else None


def copied(rows: pl.DataFrame, rule: dict) -> pl.DataFrame:
    """The rows of the comparative balance blocks that repeat, in every non-zero account, the own balance of a later date known when the comparative was
    filed. ``rows``: released rows of every version of every document of the companies (``COLUMNS``). One row per available row of the block, with the
    block (``bloco_linhas``, ``bloco_contas_nao_zero``) and the later balance copied (``posterior_*``; the latest date when several match)."""
    rows = _shaped(rows)
    money = rows.filter(pl.col("statement_type").is_in(rule["statements"]) & pl.col("consolidated").is_in(rule["consolidated"])
                        & pl.col("equity_column").fill_null("").eq("") & pl.col("analytic_value").is_not_null())
    comparative = money.filter(pl.col("exercise_order") != CURRENT)
    blocks = (comparative.group_by(BLOCK).agg(pl.len().alias("bloco_linhas"), pl.col("filing_date").max().alias("entrega"),
                                              pl.struct("account_code", "analytic_value").filter((pl.col("analytic_value") != 0)
                                                                                                    & pl.col("account_code").is_in(rule["totals"])).alias("_nao_zero"))
              .with_columns(pl.col("_nao_zero").list.len().alias("bloco_contas_nao_zero"))
              .filter((pl.col("bloco_contas_nao_zero") >= rule["min_accounts"]) & pl.col("entrega").is_not_null()))
    later = (money.filter((pl.col("exercise_order") == CURRENT) & (pl.col("reference_date") == pl.col("end_date")) & (pl.col("quality_status") == "available")
                          & pl.col("filing_date").is_not_null())
             .select("company_id", "consolidated", "currency", pl.col("end_date").alias("posterior_data"), "account_code",
                     pl.col("document_id").alias("posterior_documento"), pl.col("filing_version").alias("posterior_versao"),
                     pl.col("filing_date").alias("posterior_entrega"), pl.col("analytic_value").alias("posterior_valor")))
    scope = ["company_id", "consolidated", "currency"]  # BPA and BPP account codes do not overlap (1.x, 2.x)
    pairs = (blocks.explode("_nao_zero").unnest("_nao_zero")
             .join(later, on=[*scope, "account_code"], how="inner", nulls_equal=True)
             .filter((pl.col("posterior_data") > pl.col("end_date")) & (pl.col("posterior_entrega") <= pl.col("entrega"))))
    # the version of the later balance that counts is the latest one filed up to the comparative (as in zero_comparativo, review of PR 104, A1)
    latest = (pairs.select(*BLOCK, "posterior_data", "posterior_documento", "posterior_versao", "posterior_entrega").unique()
              .sort("posterior_entrega", "posterior_versao", "posterior_documento").group_by([*BLOCK, "posterior_data"], maintain_order=True).last())
    same = (pairs.join(latest, on=[*BLOCK, "posterior_data", "posterior_documento", "posterior_versao", "posterior_entrega"], how="semi", nulls_equal=True)
            .group_by([*BLOCK, "posterior_data", "posterior_documento", "posterior_versao", "posterior_entrega"])
            .agg((pl.col("analytic_value") == pl.col("posterior_valor")).sum().alias("_iguais"), pl.col("bloco_contas_nao_zero").first(),
                 pl.struct("account_code", "posterior_valor").sort_by("account_code").alias("_prova"))
            .filter(pl.col("_iguais") == pl.col("bloco_contas_nao_zero"))
            .sort("posterior_data", "posterior_entrega").group_by(BLOCK, maintain_order=True).last().drop("_iguais"))
    # a balance that did not change is not a copy: when the own balance of the comparative's date, in its latest version filed up to the comparative, has
    # the same amounts in those accounts, the block stays (a shell company with the same cash and equity for a year)
    own = (later.rename({"posterior_data": "end_date"}).join(blocks.select(*BLOCK, "entrega", "_nao_zero").explode("_nao_zero").unnest("_nao_zero"),
                                                             on=[*scope, "end_date", "account_code"], how="inner", nulls_equal=True)
           .filter(pl.col("posterior_entrega") <= pl.col("entrega")))
    own_latest = (own.select(*BLOCK, "posterior_documento", "posterior_versao", "posterior_entrega").unique()
                  .sort("posterior_entrega", "posterior_versao", "posterior_documento").group_by(BLOCK, maintain_order=True).last())
    constant = (own.join(own_latest, on=[*BLOCK, "posterior_documento", "posterior_versao", "posterior_entrega"], how="semi", nulls_equal=True)
                .group_by(BLOCK).agg((pl.col("analytic_value") == pl.col("posterior_valor")).sum().alias("_iguais"))
                .join(blocks.select(*BLOCK, "bloco_contas_nao_zero"), on=BLOCK, nulls_equal=True)
                .filter(pl.col("_iguais") == pl.col("bloco_contas_nao_zero")).select(BLOCK))
    found = (blocks.select(*BLOCK, "bloco_linhas", "entrega", "bloco_contas_nao_zero").join(same.drop("bloco_contas_nao_zero"), on=BLOCK, how="inner", nulls_equal=True)
             .join(constant, on=BLOCK, how="anti", nulls_equal=True))
    out = comparative.join(found, on=BLOCK, how="inner", nulls_equal=True).filter(pl.col("quality_status") == "available")
    digest = out.select(pl.col("_prova").map_elements(lambda p: hashlib.sha256(json.dumps(sorted((x["account_code"], x["posterior_valor"]) for x in p))
                                                                                  .encode()).hexdigest(), return_dtype=pl.String).alias("prova_sha256"))
    return pl.concat([out.drop("_prova"), digest], how="horizontal").sort("company_id", "document_id", "filing_version", "statement_type", "consolidated",
                                                                         "end_date", "account_code", "canonical_id")


def rules(found: pl.DataFrame, rule: dict, review_date: str, ruled=()) -> list:
    """A curated rule (``mark_not_reported_window``) for each row of ``found`` without a rule (``ruled``: the canonical ids that already have one). The
    expected value is the row's own (a copied comparative is not zero). The evidence is the document of the later balance: its RAD address and the sha256
    of its accounts copied (account and value, ``prova_sha256``); the rule holds from the filing of the comparative."""
    ruled = set(ruled)
    out = []
    for r in found.iter_rows(named=True):
        if r["canonical_id"] in ruled:
            continue
        scope = "consolidado" if r["consolidated"] else "individual"
        out.append({"rule_id": f"{rule['prefix']}{r['document_id']}_{r['canonical_id'][:18]}",
                    "match": {k: r[k] for k in SELECTORS} | {"canonical_id": r["canonical_id"]}, "action": "mark_not_reported_window", "review_status": "approved",
                    "reason": rule["reason"], "category": rule["category"], "expected_normalized_value": repr(float(r["analytic_value"])),
                    "source_url": RAD.format(r["posterior_documento"]), "source_sha256": r["prova_sha256"],
                    "source_location": (f"{r['statement_type']} {scope}, coluna {r['exercise_order']} de {r['end_date']} do documento {r['document_id']} "
                                        f"v{r['filing_version']}: os {r['bloco_contas_nao_zero']} totais de 1º e 2º nível diferentes de zero são iguais aos do saldo de "
                                        f"{r['posterior_data']} do documento {r['posterior_documento']} v{r['posterior_versao']} (entregue em "
                                        f"{r['posterior_entrega']}). Regra {rule['version']}"),
                    "evidence_available_date": r["entrega"], "review_date": review_date})
    return out


__all__ = ["COLUMNS", "RULE", "copied", "rules", "settings", "validate"]
