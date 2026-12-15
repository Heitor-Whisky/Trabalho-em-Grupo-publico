"""Zero do comparativo desmentido pelo próprio período (conferências E9b e E9g da fase E, 13 e 14/12/2026).

O mecanismo, em português simples: cada ITR ou DFP traz, ao lado dos números do período, a coluna comparativa com os números do mesmo período
um ano antes (ou do trimestre anterior, no balanço do ITR). Quando a companhia reapresenta, a visão reapresentada fica com a linha mais
recente, que é a coluna comparativa do documento seguinte. Às vezes essa coluna vem toda zerada: a companhia não preencheu o comparativo
(020540, DFP 2011: PL e ativo consolidados de 2010 iguais a zero, contra R$ 882,6 milhões na própria DFP 2010; 023140, DFP 2013: PL
individual de 2012 igual a zero, contra R$ 100 na DFP 2012). O zero entra no painel como número informado, sem regra.

Decisões do pesquisador, iguais para todas as companhias: cartão de 14/12/2026 00:55 UTC, "NA sem confirmação própria" (o zero do
comparativo que o documento do próprio período não confirma não vale), e cartão de 14/12/2026 08:21 UTC, "Só o bloco todo zerado",
depois de a medição E9g mostrar que a regra literal pegava 13.788 células da visão reapresentada, quase todas de conta isolada
reclassificada de propósito no comparativo reapresentado (1.01.02 e 2.01.04 em 2018 a 2020): ali o zero é a reapresentação.

A regra: um bloco é uma demonstração, um escopo, uma moeda e uma janela da coluna comparativa (ordem do exercício diferente de ÚLTIMO) de
uma versão de um documento, com as linhas de valor em dinheiro (sem a DMPL por coluna e sem o lucro por ação, 3.99). Quando todas as linhas
do bloco são zero e o documento do próprio período (o da mesma companhia cuja data de referência é o fim da janela, coluna ÚLTIMO, mesma
demonstração, escopo, moeda e janela, na versão mais recente entregue até a data da regra) traz valor diferente de zero em alguma das mesmas
contas, cada linha zero do bloco vira NA com causa: uma regra curada ``mark_not_reported_window`` com o prefixo ``PREFIX`` (o mesmo efeito
das janelas zeradas da v17). A conta zero isolada num bloco com outras linhas não zero fica como está, e o bloco sem documento do próprio
período também (primeira DFP da companhia, janelas de 2009 e 2010).
A linha nula do bloco não conta como não zero; a linha zero não disponível entra no bloco, mas não recebe regra. ``so_arredondamento`` marca
o bloco desmentido só por valores abaixo de meia unidade da escala do comparativo (R$ 100 contra zero em milhares): uma contagem para a
decisão, que não muda a regra.

A prova é dos dois documentos, então a regra vale desde a entrega do mais recente dos dois (``evidence_available_date``, ``data_regra``):
nenhuma data de conhecimento anterior muda. Pelo cartão de 14/12/2026 09:33 UTC ("Sim, desde a entrega"), o documento do próprio período entregue
depois do comparativo também desmente, a partir da entrega dele (003190: o próprio período reentregue em 21/11/2014, depois do comparativo);
em cada data vale a versão mais recente do próprio período entregue até ela, e a primeira data em que essa versão traz valor decide. As regras vão para versionado/live/regras_curadas.json, e os
controles as aplicam como as outras (marketdata/live/vintage.py). As constantes ficam em versionado/live/zero_comparativo.json.
"""
import hashlib
import json
from pathlib import Path
from typing import Optional

import polars as pl

RULE = Path("versionado/live/zero_comparativo.json")
KEYS = {"version", "decisao", "prefix", "statements", "reason", "category"}
OPTIONAL = {"own_period_also"}  # prefixes of older zero marks whose zero the engine also replaces by the own period (E9l; cards of 14/12/2026 19:20 UTC)
# the older zero marks (v16, v17) and the comparative copied from a later balance (comparativo_copiado.py; review of PR 109, A1: where the balance
# of the comparative's own date exists, it stands)
OLDER_PREFIXES = {"MECHANICAL_ZERO_COMPARATIVE_", "MECHANICAL_ZERO_WINDOW_", "MECHANICAL_COMPARATIVE_COPY_"}
SELECTORS = ["company_id", "document_id", "filing_version", "statement_type", "account_code", "consolidated", "start_date", "end_date", "currency", "scale",
             "equity_column", "exercise_order"]  # accounting_controls.SELECTORS: a curated rule selects one row of one version of one document
COLUMNS = [*SELECTORS, "canonical_id", "reference_date", "filing_date", "analytic_value", "quality_status"]
CURRENT = "ÚLTIMO"
RAD = "https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={}"


def validate(rule: dict) -> dict:
    if not isinstance(rule, dict) or not KEYS <= set(rule) <= KEYS | OPTIONAL or not rule["version"]:
        raise ValueError(f"{RULE}: chaves esperadas {sorted(KEYS)} (opcional {sorted(OPTIONAL)})")
    also = rule.get("own_period_also", [])
    if not isinstance(also, list) or len(set(also)) != len(also) or not set(also) <= OLDER_PREFIXES:
        raise ValueError(f"{RULE}: own_period_also só com prefixos das marcas antigas de zero e da cópia, {sorted(OLDER_PREFIXES)}")
    if not rule["prefix"].startswith("MECHANICAL_") or rule["prefix"] == "MECHANICAL_ZERO_WINDOW_" or not rule["prefix"].endswith("_"):
        raise ValueError(f"{RULE}: prefix próprio, MECHANICAL_..._, diferente do das janelas zeradas da v17")
    if not rule["statements"] or not set(rule["statements"]) <= {"DRE", "DRA", "DFC_MI", "DFC_MD", "DVA", "BPA", "BPP"}:
        raise ValueError(f"{RULE}: statements entre as demonstrações das janelas zeradas")
    return rule


def replaced_prefixes(rule: dict) -> list:
    """The prefixes whose marked zero the engine replaces by the own period: the rule's own, then the older zero marks it extends to."""
    return [rule["prefix"], *rule.get("own_period_also", [])]


def settings(root) -> Optional[dict]:
    path = Path(root) / RULE
    return validate(json.loads(path.read_text("utf8"))) if path.exists() else None


def _day(column: str) -> pl.Expr:
    return pl.col(column).cast(pl.String).str.slice(0, 10)


def _shaped(rows: pl.DataFrame) -> pl.DataFrame:
    return rows.select(COLUMNS).with_columns(pl.col("document_id").cast(pl.String), pl.col("filing_version").cast(pl.Int64), *[_day(c).alias(c) for c in
                                             ("reference_date", "filing_date", "start_date", "end_date")],
                                             pl.col("analytic_value").cast(pl.Float64), pl.col("equity_column").cast(pl.String))


def contradicted(rows: pl.DataFrame, rule: dict) -> pl.DataFrame:
    """The zero rows of the comparative blocks all zero that the document of their own period contradicts. ``rows``: released rows of every
    version of every document of the companies (``COLUMNS``). One row per zero row, with the block (``bloco_linhas``) and the evidence of the
    own period (``proprio_*``): the first state of it, from the filing of the comparative on, whose latest version has a non-zero amount in an account
    of the block, and the date of that state (``data_regra``, the later of the two filings)."""
    rows = _shaped(rows)
    money = rows.filter(pl.col("statement_type").is_in(rule["statements"]) & pl.col("equity_column").fill_null("").eq("")
                        & ~pl.col("account_code").str.starts_with("3.99") & pl.col("analytic_value").is_not_null())
    block = ["company_id", "document_id", "filing_version", "statement_type", "consolidated", "currency", "start_date", "end_date", "exercise_order"]
    comparative = money.filter(pl.col("exercise_order") != CURRENT)
    zero = (comparative.group_by(block).agg((pl.col("analytic_value") != 0).sum().alias("nao_zero"), pl.len().alias("bloco_linhas"),
                                            pl.col("scale").first().alias("escala_comparativo"),
                                            pl.col("account_code").unique().alias("contas"), pl.col("filing_date").max().alias("entrega"))
            .filter(pl.col("nao_zero") == 0).drop("nao_zero"))
    # every row of the own period (zeros too): the version that counts is the latest one filed up to the comparative, not any of them (review of PR 104,
    # A1: a version 1 with values and a version 2 that zeroed the same accounts before the comparative do not contradict the zero)
    own = (money.filter((pl.col("exercise_order") == CURRENT) & (pl.col("reference_date") == pl.col("end_date")) & (pl.col("quality_status") == "available"))
           .select("company_id", "statement_type", "consolidated", "currency", "start_date", "end_date", "account_code", pl.col("document_id").alias("proprio_documento"),
                   pl.col("filing_version").alias("proprio_versao"), pl.col("filing_date").alias("proprio_entrega"), pl.col("analytic_value").alias("proprio_valor"),
                   pl.col("canonical_id").alias("proprio_canonical_id"), pl.col("scale").alias("proprio_escala")))
    window = ["company_id", "statement_type", "consolidated", "currency", "start_date", "end_date"]
    pairs = (zero.explode("contas").rename({"contas": "account_code"})
             .join(own, on=[*window, "account_code"], how="inner", nulls_equal=True)
             .filter((pl.col("proprio_documento") != pl.col("document_id")) & pl.col("proprio_entrega").is_not_null() & pl.col("entrega").is_not_null())
             .with_columns(pl.max_horizontal("entrega", "proprio_entrega").alias("data_regra")))
    # the states of the own period that count: the one known when the comparative was filed (latest version filed up to it) and each one filed later,
    # from its own filing (card of 14/12/2026 09:33 UTC, "Sim, desde a entrega": 003190, own period refiled after the comparative). At each date the
    # version that counts is the latest filed up to it (A1 of the review: a superseded version does not contradict)
    states = (pairs.select(*block, "proprio_documento", "proprio_versao", "proprio_entrega", "data_regra").unique()
              .sort("proprio_entrega", "proprio_versao", "proprio_documento").group_by([*block, "data_regra"], maintain_order=True)
              .agg(pl.col("proprio_documento").last(), pl.col("proprio_versao").last(), pl.col("proprio_entrega").last()))
    # in each state, the non-zero accounts of the block; the first state that has one decides the date of the rule; none, and the own period confirms the zero
    evidence = (pairs.join(states, on=[*block, "data_regra", "proprio_documento", "proprio_versao", "proprio_entrega"], how="semi", nulls_equal=True)
                .filter(pl.col("proprio_valor") != 0)
                .with_columns((pl.col("proprio_valor").abs() < pl.when(pl.col("escala_comparativo") == "MIL").then(500.0).otherwise(0.5)).alias("_miudo"))
                .sort("account_code", "proprio_canonical_id")
                .group_by([*block, "data_regra", "proprio_documento", "proprio_versao", "proprio_entrega"], maintain_order=True)
                .agg(pl.len().alias("proprio_contas_nao_zero"), pl.col("account_code").first().alias("proprio_conta"), pl.col("proprio_valor").first(),
                     # M1 of the review: every non-zero own amount below half a unit of the comparative's scale (R$ 100 against zero in thousands)
                     pl.col("_miudo").all().alias("so_arredondamento"),
                     pl.struct(pl.col("proprio_canonical_id"), pl.col("proprio_valor")).alias("_prova")))
    evidence = evidence.sort("data_regra", "proprio_entrega", "proprio_versao").group_by(block, maintain_order=True).first()
    found = zero.select(block + ["bloco_linhas", "entrega"]).join(evidence, on=block, how="inner", nulls_equal=True)
    out = comparative.join(found, on=block, how="inner", nulls_equal=True).filter(pl.col("analytic_value") == 0)
    digest = out.select(pl.col("_prova").map_elements(lambda p: hashlib.sha256(json.dumps(sorted((x["proprio_canonical_id"], x["proprio_valor"]) for x in p))
                                                                                  .encode()).hexdigest(), return_dtype=pl.String).alias("prova_sha256"))
    return pl.concat([out.drop("_prova"), digest], how="horizontal").sort("company_id", "document_id", "filing_version", "statement_type", "consolidated",
                                                                         "end_date", "account_code", "canonical_id")


def rules(found: pl.DataFrame, rule: dict, review_date: str, ruled=()) -> list:
    """A curated rule (marketdata/services/accounting_controls.py, ``mark_not_reported_window``) for each zero row of ``found`` still available and without a rule
    (``ruled``: the canonical ids that already have one). The evidence is the document of the own period: its RAD address, the sha256 of its non-zero rows of
    the block (canonical id and value, ``prova_sha256``), and the date the comparative was filed."""
    ruled = set(ruled)
    out = []
    for r in found.filter(pl.col("quality_status") == "available").iter_rows(named=True):
        if r["canonical_id"] in ruled:
            continue
        scope = "consolidado" if r["consolidated"] else "individual"
        out.append({"rule_id": f"{rule['prefix']}{r['document_id']}_{r['canonical_id'][:18]}",
                    "match": {k: r[k] for k in SELECTORS} | {"canonical_id": r["canonical_id"]}, "action": "mark_not_reported_window", "review_status": "approved",
                    "reason": rule["reason"], "category": rule["category"], "expected_normalized_value": "0",
                    "source_url": RAD.format(r["proprio_documento"]), "source_sha256": r["prova_sha256"],
                    "source_location": (f"{r['statement_type']} {scope}, janela {r['start_date'] or ''} a {r['end_date']}, coluna {r['exercise_order']}: as "
                                        f"{r['bloco_linhas']} linhas do bloco são zero; o documento do próprio período {r['proprio_documento']} "
                                        f"v{r['proprio_versao']} (entregue em {r['proprio_entrega']}) traz {r['proprio_contas_nao_zero']} delas diferentes "
                                        f"de zero ({r['proprio_conta']} = {r['proprio_valor']:.2f}). Regra {rule['version']}"),
                    "evidence_available_date": r["data_regra"], "review_date": review_date})
    return out
