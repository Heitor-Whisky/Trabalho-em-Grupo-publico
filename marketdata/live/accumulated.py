"""Acumulado do ITR contraditado pelo próprio documento (conferência de 09/12/2026 nos arquivos da CVM; 004448 no ITR do 2T25).

O ITR traz, para cada conta da DRE, o trimestre isolado e o acumulado do ano. O acumulado tem de ser o acumulado do ITR anterior mais o trimestre
isolado. Em alguns documentos o acumulado vem com o sinal trocado (004448, 2T25 consolidado: lucro de seis meses +1.937.029 mil, com o primeiro
trimestre em -1.106.905 mil e o segundo em -861.663 mil) ou em outra escala (mil vezes maior ou menor). A rota do motor que usa o acumulado
(anual anterior + acumulado corrente - acumulado do ano anterior) herda o erro.

Decisões do pesquisador de 09/12/2026, iguais para todas as companhias. Cartão "Barrar sinal trocado e fator 1.000": a regra pega o
acumulado com sinal contrário ou cerca de mil vezes diferente do acumulado anterior mais o trimestre isolado do próprio documento; nas demais
diferenças segue a regra de preferir o acumulado. Cartão "ITR seguinte desempata; sem ele, vazio": a contradição não diz qual dos dois números
está errado (na conferência da rodada4, o acumulado na 004448 e na 020036, o trimestre isolado na 008893). O ITR seguinte prova: o acumulado
dele menos o trimestre isolado dele é o acumulado da data anterior. Até o ITR seguinte ser entregue, nem a rota do acumulado nem a soma dos
trimestres valem; depois, vale a rota que ele confirma e a outra fica barrada; se ele não confirma nenhuma, as duas seguem barradas.
Conferência do PC de 09/12/2026 (parte I), duas extensões: (1) o mesmo número errado volta em outras linhas (o ITR do ano seguinte repete o
acumulado errado como comparativo, com outro ``canonical_id``; na 004448 a rota do acumulado de 2026-06 lia esse comparativo), então a trava
leva também toda linha da mesma companhia, conta e janela em que a contradição continua (``extend``); (2) com ``restated_row_decides`` (decisão do pesquisador de 09/12/2026, cartão "Linha refeita também desempata"), o
documento posterior que traz uma das duas linhas refeita de modo que a contradição some também desempata, na data de entrega dele: a linha
refeita era a errada. É o único desempate do ITR do terceiro trimestre (020036, 003077). A linha repetida igual não prova nada, porque o
erro costuma ser copiado adiante.

Primeiro trimestre contraditado pelo ITR seguinte (conferência de 09/12/2026, parte K; 004448 no 1T26: lucro consolidado de +1.403.811 mil no
ITR do 1T, com seis meses de -3.222.887 mil e segundo trimestre de -1.819.520 mil no ITR do 2T). No primeiro trimestre do exercício o
trimestre isolado e o acumulado são o mesmo número, e o documento não traz outro para conferir. A conferência só vem com o ITR do segundo
trimestre: o acumulado de seis meses menos o segundo trimestre isolado tem de dar o primeiro trimestre entregue. Quando dá o número com o
sinal contrário ou cerca de mil vezes diferente (os mesmos critérios e constantes acima), não se sabe se o errado é o primeiro trimestre ou o
par do ITR do segundo (o acumulado de seis meses e o trimestre isolado). Decisão do pesquisador de 09/12/2026 (cartão K, "Barrar e desempatar
pelo 3º tri"), igual para todas as companhias, com ``first_quarter``: a contradição começa na entrega do ITR do segundo trimestre (``desde``;
antes dela o primeiro trimestre vale, porque naquela data nada o contradizia); a partir dela nenhuma rota lê o primeiro trimestre nem o par
do ITR do segundo, até o ITR do terceiro trimestre ser entregue. O acumulado de nove meses menos o terceiro trimestre isolado dá os seis
meses que ele confirma: se batem com o acumulado do ITR do segundo, o errado era o primeiro trimestre (``first_quarter_wrong``: o par do ITR
do segundo volta a valer, e o primeiro trimestre implícito, seis meses menos o segundo trimestre, entra pela rota do acumulado); se batem
com o primeiro trimestre entregue mais o segundo trimestre isolado, o errado era o ITR do segundo (``next_document_wrong``: o primeiro
trimestre volta a valer e o par segue barrado); se não batem com nenhum, tudo segue barrado. Com ``restated_row_decides``, a linha refeita
em documento posterior também desempata: o primeiro trimestre refeito para o implícito (outra versão do ITR, o comparativo do ano seguinte),
ou o par refeito de modo que feche com o primeiro trimestre entregue. As linhas que repetem um dos três números (gêmeos) seguem a linha.
Cada par (linha do primeiro trimestre, versão do ITR seguinte) é uma entrada da seção ``first_quarter`` da trava.

A célula trimestral do próprio primeiro trimestre (decisão do pesquisador de 09/12/2026, 17:06 UTC, cartão "Trocar pelo implícito, com marca"):
com o veredito ``first_quarter_wrong``, a célula conhecida na data de entrega do documento que deu o veredito, ou depois, passa a valer o
implícito (seis meses do ITR do segundo trimestre menos o segundo trimestre isolado do mesmo ITR), com a marca
``first_quarter_implied_by_next_itr_after_contradiction``; a célula com data de conhecimento anterior não muda. Para isso cada entrada leva o
fim do primeiro trimestre (``end_date``), o implícito (``implied``) e o valor de cada linha que traz o número errado, a do primeiro trimestre
e as que o repetem (``first_quarter_values``); a troca é de marketdata/services/accepted_quarters.py (``imply_first_quarters``).

As constantes ficam em versionado/live/acumulado_contraditado.json:

- ``statements``: as demonstrações conferidas (a DRE: é a única em que o ITR traz o trimestre isolado ao lado do acumulado);
- ``mirror_tolerance``: sinal trocado quando acumulado + esperado fica dentro dessa fração do esperado;
- ``factor`` e ``factor_tolerance``: outra escala quando acumulado / esperado fica dentro dessa fração de ``factor`` ou de 1 / ``factor``;
- ``floor``: a diferença entre o acumulado e o esperado tem de passar desse valor (R$), para não pegar conta pequena;
- ``confirm_tolerance``: o ITR seguinte confirma um dos dois números quando o acumulado que ele implica fica dentro dessa fração dele;
- ``restated_row_decides``: verdadeiro, a linha refeita em documento posterior também desempata;
- ``first_quarter``: verdadeiro, a regra do primeiro trimestre contraditado pelo ITR seguinte também vale;
- ``dva_decides`` (opcional): conta da DRE -> conta da DVA com o mesmo número; a DVA do documento do primeiro trimestre desempata o par que os
  documentos seguintes deixam sem lado (decisão do pesquisador de 11/12/2026, cartão "DVA do mesmo ITR desempata"; ``dva_decides``);
- ``dva_extends_to_pair`` (opcional): verdadeiro, as outras contas do mesmo par de documentos com a mesma contradição seguem o lado que a DVA deu ao
  resultado (decisão do pesquisador de 11/12/2026, cartão "Estender o veredito do lucro");
- ``curated_rules_first`` (opcional): verdadeiro, a trava lê as linhas como os controles as deixam (decisão do pesquisador de 11/12/2026): a linha que
  uma regra curada aprovada esvazia não contradiz nem desempata, e a corrigida entra com o valor corrigido (``curated``, ``apply_curated``).

O esperado usa o acumulado de cada versão do ITR anterior: a linha só entra quando todas as versões dele dão o mesmo caso (uma versão do ITR
anterior que reconcilia o acumulado livra a linha). A lista vai para a chave ``accumulated_contradiction_guard`` dos trimestres aceitos
(marketdata/services/accepted_quarters.py), pelo ``canonical_id`` da linha do acumulado.

Limites: o primeiro trimestre não tem acumulado anterior (por isso a regra própria acima, que olha o ITR seguinte); o DFC do ITR só traz o acumulado e fica fora; o ITR do terceiro trimestre não tem
ITR seguinte no mesmo exercício (a DFP não traz o quarto trimestre isolado), então a contradição nele só é desempatada por linha refeita em
documento posterior; sem ela as duas rotas ficam barradas.
"""
import hashlib
from datetime import date, timedelta
from decimal import Decimal
import json
from pathlib import Path
from typing import Optional

import polars as pl

RULE = Path("versionado/live/acumulado_contraditado.json")
KEYS = {"version", "decisao", "statements", "mirror_tolerance", "factor", "factor_tolerance", "floor", "confirm_tolerance", "restated_row_decides", "first_quarter"}
OPTIONAL = {"curated_rules_first", "dva_decides", "dva_extends_to_pair"}  # decisões do pesquisador de 11/12/2026: as regras curadas valem antes da trava; a DVA desempata
SELECTORS = ["company_id", "document_id", "filing_version", "statement_type", "account_code", "consolidated", "start_date", "end_date", "currency", "scale",
             "equity_column", "exercise_order"]  # those of marketdata/services/accounting_controls.py, where the curated rules are applied
EMPTIED = {"restrict", "mark_not_reported_window"}  # the actions that leave the row empty
DVA_COLUMNS = ["canonical_id", "document_key", *[c for c in SELECTORS if c != "filing_version"], "analytic_value"]
CURATED_COLUMNS = {"canonical_id": pl.String, "document_key": pl.String, "company_id": pl.String, "rule_id": pl.String, "action": pl.String,
                   "evidence_available_date": pl.String, "filing_date": pl.String, "before": pl.Float64, "after": pl.Float64, "applies": pl.Boolean}
MIRROR, FACTOR = "sinal_trocado", "outra_escala"
ACCUMULATED_WRONG, ALONE_WRONG, INCONCLUSIVE = "accumulated_wrong", "quarter_alone_wrong", "inconclusive"
FIRST_WRONG, NEXT_WRONG = "first_quarter_wrong", "next_document_wrong"
COLUMNS = {"canonical_id": pl.String, "document_key": pl.String, "company_id": pl.String, "consolidated": pl.Boolean, "statement_type": pl.String,
           "account_code": pl.String, "start_date": pl.String, "end_date": pl.String, "acumulado": pl.Float64, "isolado": pl.Float64,
           "acumulado_anterior": pl.Float64, "versoes_do_anterior": pl.Int64, "esperado": pl.Float64, "razao": pl.Float64, "caso": pl.String,
           "isolado_canonical_id": pl.String, "desempates": pl.String, "mesmo_acumulado": pl.String, "mesmo_isolado": pl.String}
# one row per pair: the first-quarter row (canonical_id, document_key, primeiro) and one version of the next ITR (its year to date and quarter alone)
FIRST_COLUMNS = {"canonical_id": pl.String, "document_key": pl.String, "company_id": pl.String, "consolidated": pl.Boolean, "statement_type": pl.String,
                 "account_code": pl.String, "start_date": pl.String, "end_date": pl.String, "primeiro": pl.Float64, "documento_seguinte": pl.String,
                 "fim_seguinte": pl.String, "desde": pl.String, "acumulado_canonical_id": pl.String, "acumulado": pl.Float64,
                 "isolado_canonical_id": pl.String, "isolado": pl.Float64, "implicado": pl.Float64, "razao": pl.Float64, "caso": pl.String,
                 "desempates": pl.String, "mesmo_primeiro": pl.String, "mesmo_acumulado": pl.String, "mesmo_isolado": pl.String,
                 "valores_do_primeiro": pl.String, "desempate_dva": pl.String}


def validate(rule: dict) -> dict:
    if not KEYS <= set(rule) <= KEYS | OPTIONAL or not rule.get("version"):
        raise ValueError(f"{RULE}: as chaves são {sorted(KEYS)}, com version, e podem ter {sorted(OPTIONAL)}")
    if not isinstance(rule.get("curated_rules_first", False), bool):
        raise ValueError(f"{RULE}: curated_rules_first é verdadeiro ou falso")
    dva = rule.get("dva_decides", {})
    if not isinstance(dva, dict) or any(not isinstance(k, str) or not isinstance(v, str) or not k or not v for k, v in dva.items()):
        raise ValueError(f"{RULE}: dva_decides liga cada conta da DRE à conta da DVA que traz o mesmo número")
    if not isinstance(rule.get("dva_extends_to_pair", False), bool):
        raise ValueError(f"{RULE}: dva_extends_to_pair é verdadeiro ou falso")
    if not isinstance(rule["statements"], list) or not rule["statements"] or any(not isinstance(s, str) for s in rule["statements"]):
        raise ValueError(f"{RULE}: statements é a lista das demonstrações conferidas")
    numbers = [rule[k] for k in ("mirror_tolerance", "factor", "factor_tolerance", "floor", "confirm_tolerance")]
    if any(isinstance(n, bool) or not isinstance(n, (int, float)) for n in numbers):
        raise ValueError(f"{RULE}: mirror_tolerance, factor, factor_tolerance e floor são números")
    if not isinstance(rule["restated_row_decides"], bool) or not isinstance(rule["first_quarter"], bool):
        raise ValueError(f"{RULE}: restated_row_decides e first_quarter são verdadeiro ou falso")
    if (not 0 < rule["mirror_tolerance"] < 0.5 or not 0 < rule["factor_tolerance"] < 0.5 or not 0 < rule["confirm_tolerance"] < 0.5
            or rule["factor"] <= 1 or rule["floor"] < 0):
        raise ValueError(f"{RULE}: tolerâncias entre 0 e 0,5, factor acima de 1 e floor não negativo")
    return rule


def settings(root) -> Optional[dict]:
    """The rule, checked; None when the file does not exist."""
    path = Path(root) / RULE
    return validate(json.loads(path.read_text("utf8"))) if path.exists() else None


def itr_rows(tables: list, documents: pl.DataFrame, rule: dict) -> pl.DataFrame:
    """The current-exercise rows of the checked statements of every ITR, from every account table the engine reads (``tables``: parquet paths),
    one per canonical_id. The income of the owners (3.11.01) is only in the basic table (conference of 09/12/2026): with one table alone its
    contradicted year to date is not listed."""
    keys = documents.filter(pl.col("document_type") == "ITR")["document_key"].unique().to_list()
    columns = ["canonical_id", "document_key", "company_id", "statement_type", "consolidated", "account_code", "start_date", "end_date", "exercise_order",
               "analytic_value"]
    frames = [pl.scan_parquet(t).filter(pl.col("document_key").is_in(keys) & pl.col("statement_type").is_in(rule["statements"])
                                        & (pl.col("exercise_order") == "ÚLTIMO")).select(columns).collect() for t in tables]
    rows = pl.concat(frames, how="vertical_relaxed") if frames else pl.DataFrame(schema=columns)
    if rows.unique(["canonical_id", "analytic_value"]).height != rows["canonical_id"].n_unique():
        raise ValueError("acumulado contraditado: canonical_id com valores diferentes entre as tabelas de contas")
    return rows.unique("canonical_id", keep="first", maintain_order=True).sort("document_key", "canonical_id")


def curated(tables: list, documents: pl.DataFrame, rules: list, rule: dict) -> pl.DataFrame:
    """The rows of the checked statements that an approved curated rule reaches (``rules``: those of the v17 catalog and of versionado/live/regras_curadas.json,
    as the preparation reads them; marketdata/services/accounting_controls.py applies them after the guard is built). One row per (canonical_id, rule):
    ``after`` is the value the controls give it (None when the rule leaves it empty, or when two rules reach it), and ``applies`` is true when the rule's
    evidence date is on or before the filing date of the row's document: then the guard reads the row as the controls leave it. A rule whose evidence
    came later is not applied (the guard keeps one verdict per filing date, and the row was read as filed until the evidence; it is listed, for the
    conference). Decision of the researcher of 11/12/2026 ("Pode corrigir a trava"), after conference P5c: the restricted ITR 3T26 of 004448 (document
    162721) still decided its first quarter. A row without a value is left empty, as the controls do (precondition). Limits: what the controls do by
    equation (assets = liabilities + equity) or by the owners equal to the total without non-controlling interest is not seen (conference P6: 25 and 29
    rows), and the rows of a document of an earlier run are only as the controls leave them when the preparation redoes its controls."""
    approved = [r for r in rules if r.get("review_status") == "approved" and r["match"].get("statement_type") in rule["statements"]]
    if not approved:
        return pl.DataFrame(schema=CURATED_COLUMNS)
    companies = sorted({r["match"]["company_id"] for r in approved})
    columns = ["canonical_id", "document_key", *[c for c in SELECTORS if c != "filing_version"], "analytic_value"]
    frames = [pl.scan_parquet(t).filter(pl.col("company_id").is_in(companies) & pl.col("statement_type").is_in(rule["statements"])).select(columns).collect()
              for t in tables]
    rows = (pl.concat(frames, how="vertical_relaxed").unique("canonical_id", keep="first", maintain_order=True) if frames else pl.DataFrame(schema=columns))
    return curated_rows(rows, documents, approved)


def curated_rows(rows: pl.DataFrame, documents: pl.DataFrame, approved: list) -> pl.DataFrame:
    """``curated`` over rows already read (the account tables, or the released rows of the DVA): ``rows`` has canonical_id, document_key, the selectors
    but filing_version, and analytic_value; ``approved``, the approved curated rules."""
    docs = documents.select("document_key", pl.col("filing_version").cast(pl.Int64), pl.col("filing_date").cast(pl.String).str.slice(0, 10)).unique("document_key")
    rows = rows.with_columns(pl.col("document_id").cast(pl.String), pl.col("start_date").cast(pl.String).str.slice(0, 10),
                             pl.col("end_date").cast(pl.String).str.slice(0, 10), pl.col("equity_column").cast(pl.String),
                             pl.col("analytic_value").cast(pl.Float64)).join(docs, on="document_key", how="left")
    by_key = {}
    for r in rows.iter_rows(named=True):
        by_key.setdefault(tuple(r[k] for k in SELECTORS), []).append(r)
    out = []
    for c in approved:
        match = {**c["match"], "document_id": str(c["match"]["document_id"])}
        for r in by_key.get(tuple(match.get(k) for k in SELECTORS), []):
            if any(r.get(k) != v for k, v in match.items() if k in r):
                continue
            action = c.get("action", "correct")
            if (action in EMPTIED or r["analytic_value"] is None
                    or Decimal(str(c["expected_normalized_value"])) != Decimal(str(r["analytic_value"]))):
                after = None  # the controls leave it empty, as they do when the value is not the one the rule expects
            else:
                after = float(Decimal(str(c["corrected_value"]))) if "corrected_value" in c else r["analytic_value"] * float(Decimal(str(c["factor"])))
            out.append({"canonical_id": r["canonical_id"], "document_key": r["document_key"], "company_id": r["company_id"], "rule_id": c["rule_id"],
                        "action": action, "evidence_available_date": c["evidence_available_date"], "filing_date": r["filing_date"],
                        "before": r["analytic_value"], "after": after,
                        "applies": bool(r["filing_date"]) and c["evidence_available_date"] <= r["filing_date"]})
    found = pl.DataFrame(out, schema=CURATED_COLUMNS).sort("canonical_id", "rule_id")
    twice = found.filter(pl.col("applies")).group_by("canonical_id").len().filter(pl.col("len") > 1)["canonical_id"]
    return found.with_columns(pl.when(pl.col("canonical_id").is_in(twice.implode())).then(None).otherwise(pl.col("after")).alias("after"))


def apply_curated(rows: pl.DataFrame, found: pl.DataFrame) -> pl.DataFrame:
    """``rows`` (``itr_rows`` or ``company_rows``) as the controls leave them: a row a rule empties goes out, a corrected one takes the corrected value. Only
    the rules that apply (``curated``)."""
    applied = found.filter(pl.col("applies")).unique("canonical_id", keep="first", maintain_order=True).select("canonical_id", "after")
    if applied.is_empty():
        return rows
    kind = rows.schema["analytic_value"]
    return (rows.join(applied, on="canonical_id", how="left", maintain_order="left")
            .filter(~pl.col("canonical_id").is_in(applied["canonical_id"].implode()) | pl.col("after").is_not_null())
            .with_columns(pl.coalesce("after", pl.col("analytic_value").cast(pl.Float64)).cast(kind).alias("analytic_value")).drop("after"))


def case(accumulated: float, expected: float, rule: dict) -> Optional[str]:
    """MIRROR, FACTOR or None for one year to date against one expected value (prior year to date + quarter alone)."""
    if not accumulated or not expected or abs(accumulated - expected) <= rule["floor"]:
        return None
    if abs(accumulated + expected) <= rule["mirror_tolerance"] * abs(expected):
        return MIRROR
    ratio = accumulated / expected
    if any(abs(ratio / f - 1) <= rule["factor_tolerance"] for f in (rule["factor"], 1 / rule["factor"])):
        return FACTOR
    return None


def _windows(accounts: pl.DataFrame, documents: pl.DataFrame, rule: dict) -> tuple:
    """The frames both rules read, from the current-exercise rows of the ITRs that end at the document's date: ``rows`` (all of them), ``year``
    (the year-to-date rows: they start before the document's quarter), ``alone`` (the quarter alone of each document, scope and account) and
    ``after`` (for each date, every version of the ITR that follows it with a filing date: its year to date minus its quarter alone is the year
    to date of that date); ``same`` and ``link`` are the keys of one document and of one exercise."""
    docs = (documents.filter(pl.col("document_type") == "ITR").select("document_key", pl.col("reference_date").cast(pl.String).str.slice(0, 10).alias("ref"),
                                                                    pl.col("filing_date").cast(pl.String).str.slice(0, 10).alias("entrega"))
            .unique("document_key"))
    rows = (accounts.filter(pl.col("statement_type").is_in(rule["statements"]) & (pl.col("exercise_order") == "ÚLTIMO") & pl.col("analytic_value").is_not_null())
            .select("canonical_id", "document_key", "company_id", "consolidated", "statement_type", "account_code",
                    pl.col("start_date").cast(pl.String).str.slice(0, 10), pl.col("end_date").cast(pl.String).str.slice(0, 10),
                    pl.col("analytic_value").cast(pl.Float64).alias("valor"))
            .join(docs, on="document_key").filter(pl.col("end_date") == pl.col("ref")).drop("ref")
            .unique(["canonical_id"]).sort("document_key", "consolidated", "statement_type", "account_code", "start_date", "canonical_id"))
    end = pl.col("end_date").str.to_date()
    rows = rows.with_columns(end.dt.offset_by("-2mo").dt.month_start().cast(pl.String).alias("inicio_trimestre"),
                             end.dt.offset_by("-3mo").dt.month_end().cast(pl.String).alias("fim_anterior"))
    same = ["document_key", "consolidated", "statement_type", "account_code"]
    alone = (rows.filter(pl.col("start_date") == pl.col("inicio_trimestre")).unique(same, keep="first", maintain_order=True)
             .select(*same, pl.col("valor").alias("isolado"), pl.col("canonical_id").alias("isolado_canonical_id")))
    year = rows.filter(pl.col("start_date") < pl.col("inicio_trimestre")).rename({"valor": "acumulado"})
    link = ["company_id", "consolidated", "statement_type", "account_code", "start_date"]
    # the next ITR, every version with a filing date: its year to date (same start) minus its quarter alone is the year to date of this date
    after = (year.join(alone, on=same).filter(pl.col("entrega").is_not_null())
             .select(*link, pl.col("fim_anterior").alias("end_date"), "entrega", pl.col("document_key").alias("documento_seguinte"),
                     (pl.col("acumulado") - pl.col("isolado")).alias("implicado"))
             .sort("entrega", "documento_seguinte").group_by([*link, "end_date"], maintain_order=True)
             .agg(pl.struct("entrega", "documento_seguinte", "implicado").alias("seguintes")))
    return rows, year, alone, after, same, link


def contradicted(accounts: pl.DataFrame, documents: pl.DataFrame, rule: dict) -> pl.DataFrame:
    """One row per year-to-date row of an ITR (any version) that its own quarter alone and the prior ITR's year to date contradict.

    ``accounts``: canonical_id, document_key, company_id, statement_type, consolidated, account_code, start_date, end_date, exercise_order,
    analytic_value; ``documents``: document_key, document_type, reference_date, filing_date.

    ``desempates``: JSON list of [filing date, verdict, document_key], one per version of the next ITR that has a filing date and both its year
    to date and its quarter alone, by date: ``accumulated_wrong`` when its year to date minus its quarter alone confirms the expected value,
    ``quarter_alone_wrong`` when it confirms the year to date, ``inconclusive`` otherwise."""
    rows, year, alone, after, same, link = _windows(accounts, documents, rule)
    prior = (rows.select(*link, pl.col("end_date").alias("fim_anterior"), pl.col("document_key").alias("documento_anterior"), "valor")
             .unique([*link, "fim_anterior", "documento_anterior"], keep="first", maintain_order=True)
             .group_by([*link, "fim_anterior"], maintain_order=True).agg(pl.col("valor").alias("anteriores")))
    out = []
    for r in year.join(alone, on=same).join(prior, on=[*link, "fim_anterior"]).join(after, on=[*link, "end_date"], how="left").iter_rows(named=True):
        cases = {case(r["acumulado"], before + r["isolado"], rule) for before in r["anteriores"]}
        if len(cases) != 1 or None in cases:
            continue  # a version of the prior ITR reconciles the year to date, or the versions disagree on what is wrong
        before = r["anteriores"][0]
        near = lambda a, b: abs(a - b) <= rule["confirm_tolerance"] * abs(b)
        verdicts = [[n["entrega"], ACCUMULATED_WRONG if near(n["implicado"], before + r["isolado"]) else ALONE_WRONG if near(n["implicado"], r["acumulado"])
                     else INCONCLUSIVE, n["documento_seguinte"]] for n in r["seguintes"] or []]
        out.append({**{k: r[k] for k in COLUMNS if k in r}, "desempates": json.dumps(verdicts), "mesmo_acumulado": "[]", "mesmo_isolado": "[]",
                    "acumulado_anterior": before, "versoes_do_anterior": len(r["anteriores"]),
                    "esperado": before + r["isolado"], "razao": r["acumulado"] / (before + r["isolado"]), "caso": cases.pop()})
    return pl.DataFrame(out, schema=COLUMNS).sort("document_key", "consolidated", "statement_type", "account_code", "canonical_id")


def first_quarter(accounts: pl.DataFrame, documents: pl.DataFrame, rule: dict) -> pl.DataFrame:
    """One row per pair of a first-quarter row and a version of the next ITR whose year to date minus its quarter alone contradicts it (the
    same ``case``: opposite sign, or about a thousand times apart). Same inputs as ``contradicted``.

    The first quarter is defined by the window, not by the calendar (conference of 09/12/2026, part K): the row that starts at the start of
    its document's quarter, in a document without a longer year to date for the account, and that is the start of the year to date of the
    next ITR. ``desde``: the filing date of the next ITR (of the first-quarter document, when it was filed later): the contradiction exists
    from that date on; a next ITR without a filing date is not a proof. ``desempates``: JSON list of [filing date, verdict, document_key],
    one per version of the ITR of the third quarter with a filing date, its year to date and its quarter alone: ``first_quarter_wrong`` when
    its year to date minus its quarter alone confirms the six months of the next ITR, ``next_document_wrong`` when it confirms the first
    quarter plus the quarter alone of the next ITR, ``inconclusive`` otherwise."""
    rows, year, alone, after, same, link = _windows(accounts, documents, rule)
    first = (rows.filter(pl.col("start_date") == pl.col("inicio_trimestre")).unique(same, keep="first", maintain_order=True)
             .join(year.select(same).unique(), on=same, how="anti").rename({"valor": "primeiro"}))
    following = (year.join(alone, on=same).filter(pl.col("entrega").is_not_null())
                 .select(*link, pl.col("fim_anterior").alias("end_date"), pl.col("end_date").alias("fim_seguinte"), pl.col("entrega").alias("entrega_seguinte"),
                         pl.col("document_key").alias("documento_seguinte"), pl.col("canonical_id").alias("acumulado_canonical_id"), "acumulado",
                         "isolado_canonical_id", "isolado"))
    third = after.rename({"end_date": "fim_seguinte"})
    near = lambda a, b: abs(a - b) <= rule["confirm_tolerance"] * abs(b)
    out = []
    for r in first.join(following, on=[*link, "end_date"]).join(third, on=[*link, "fim_seguinte"], how="left").iter_rows(named=True):
        implied = r["acumulado"] - r["isolado"]
        kind = case(r["primeiro"], implied, rule)
        if not kind:
            continue
        verdicts = [[n["entrega"], FIRST_WRONG if near(n["implicado"], r["acumulado"]) else NEXT_WRONG if near(n["implicado"], r["primeiro"] + r["isolado"])
                     else INCONCLUSIVE, n["documento_seguinte"]] for n in r["seguintes"] or []]
        out.append({**{k: r[k] for k in FIRST_COLUMNS if k in r}, "desde": max(r["entrega_seguinte"], r["entrega"] or ""), "implicado": implied,
                    "razao": r["primeiro"] / implied, "caso": kind, "desempates": json.dumps(verdicts), "mesmo_primeiro": "[]", "mesmo_acumulado": "[]",
                    "mesmo_isolado": "[]", "valores_do_primeiro": json.dumps({r["canonical_id"]: _text(r["primeiro"])}), "desempate_dva": "null"})
    return pl.DataFrame(out, schema=FIRST_COLUMNS).sort("document_key", "consolidated", "statement_type", "account_code", "canonical_id", "documento_seguinte")


def company_rows(tables: list, found: pl.DataFrame, rule: dict) -> pl.DataFrame:
    """Every row (any document, any exercise column) of the checked statements of the companies of ``found``, one per canonical_id."""
    companies = found["company_id"].unique().to_list()
    columns = ["canonical_id", "document_key", "company_id", "statement_type", "consolidated", "account_code", "start_date", "end_date", "analytic_value"]
    frames = [pl.scan_parquet(t).filter(pl.col("company_id").is_in(companies) & pl.col("statement_type").is_in(rule["statements"])
                                        & pl.col("analytic_value").is_not_null()).select(columns).collect() for t in tables]
    rows = pl.concat(frames, how="vertical_relaxed") if frames else pl.DataFrame(schema=columns)
    return rows.unique("canonical_id", keep="first", maintain_order=True).sort("canonical_id")


def _text(value: float) -> str:
    """A value as the text of its decimal number (as marketdata/live/superseded.py writes the rows of its guard)."""
    return format(Decimal(str(value)).normalize(), "f")


def _filed(documents: pl.DataFrame) -> dict:
    return dict(documents.select("document_key", pl.col("filing_date").cast(pl.String).str.slice(0, 10)).unique("document_key").iter_rows())


def _by_window(rows: pl.DataFrame) -> dict:
    """The rows of ``company_rows`` by (company, scope, statement, account, start, end)."""
    by_window = {}
    for r in rows.with_columns(pl.col("start_date").cast(pl.String).str.slice(0, 10), pl.col("end_date").cast(pl.String).str.slice(0, 10),
                               pl.col("analytic_value").cast(pl.Float64)).iter_rows(named=True):
        by_window.setdefault((r["company_id"], r["consolidated"], r["statement_type"], r["account_code"], r["start_date"], r["end_date"]), []).append(r)
    return by_window


def _one_per_date(verdicts: list) -> list:
    """The verdicts without repetition, by date; two rows filed on one date that disagree prove nothing on that date."""
    verdicts = sorted({tuple(v) for v in verdicts})
    dates = {}
    for v in verdicts:
        dates.setdefault(v[0], set()).add(v[1])
    return [list(v) if len(dates[v[0]]) == 1 else [v[0], INCONCLUSIVE, v[2]] for v in verdicts]


def extend(found: pl.DataFrame, rows: pl.DataFrame, documents: pl.DataFrame, rule: dict) -> pl.DataFrame:
    """``found`` with the other rows of the same windows (``rows``: ``company_rows``):
    - ``mesmo_acumulado`` and ``mesmo_isolado``: JSON lists of the canonical_id of every other row of the window of the year to date, or of the
      quarter alone, in which the contradiction is still there (the comparative column of a later document, another version);
    - with ``restated_row_decides``, ``desempates`` also gets, by the filing date of its document, each row of one of the two windows restated so
      that the contradiction is gone: the year to date within ``confirm_tolerance`` of the expected value (``accumulated_wrong``), or the quarter
      alone that brings the expected value within it of the year to date (``quarter_alone_wrong``). Only documents filed after the ITR count."""
    filed, by_window = _filed(documents), _by_window(rows)
    near = lambda a, b: abs(a - b) <= rule["confirm_tolerance"] * abs(b)
    out = []
    for f in found.iter_rows(named=True):
        end = date.fromisoformat(f["end_date"])
        quarter = date(end.year - (end.month <= 2), (end.month - 3) % 12 + 1, 1).isoformat()
        scope = (f["company_id"], f["consolidated"], f["statement_type"], f["account_code"])
        year = [r for r in by_window.get((*scope, f["start_date"], f["end_date"]), []) if r["canonical_id"] != f["canonical_id"]]
        alone = [r for r in by_window.get((*scope, quarter, f["end_date"]), []) if r["canonical_id"] != f["isolado_canonical_id"]]
        verdicts = json.loads(f["desempates"])
        if rule["restated_row_decides"]:
            after = lambda r: filed.get(r["document_key"]) and filed.get(f["document_key"]) and filed[r["document_key"]] > filed[f["document_key"]]
            verdicts += [[filed[r["document_key"]], ACCUMULATED_WRONG, r["document_key"]] for r in year if after(r) and near(r["analytic_value"], f["esperado"])]
            verdicts += [[filed[r["document_key"]], ALONE_WRONG, r["document_key"]] for r in alone
                         if after(r) and f["acumulado"] and near(f["acumulado_anterior"] + r["analytic_value"], f["acumulado"])]
            verdicts = _one_per_date(verdicts)
        out.append({**f, "desempates": json.dumps(verdicts),
                    "mesmo_acumulado": json.dumps(sorted(r["canonical_id"] for r in year if case(r["analytic_value"], f["esperado"], rule))),
                    "mesmo_isolado": json.dumps(sorted(r["canonical_id"] for r in alone
                                                       if case(f["acumulado"], f["acumulado_anterior"] + r["analytic_value"], rule)))})
    return pl.DataFrame(out, schema=COLUMNS)


def extend_first(found: pl.DataFrame, rows: pl.DataFrame, documents: pl.DataFrame, rule: dict) -> pl.DataFrame:
    """``first_quarter`` with the other rows of its three windows (``rows``: ``company_rows``), as ``extend`` does:
    - ``mesmo_primeiro``, ``mesmo_acumulado`` and ``mesmo_isolado``: JSON lists of the canonical_id of every other row of the window of the first
      quarter, of the six months, or of the second quarter alone, in which the contradiction is still there (the comparative column of the next
      year, another version): the error is copied forward, so the row that repeats it proves nothing and is barred with it;
    - with ``restated_row_decides``, ``desempates`` also gets, by the filing date of its document: the first quarter restated to what the next
      ITR implies, in a document filed after the first-quarter one (``first_quarter_wrong``); and the document filed after the next ITR whose
      six months minus its second quarter alone close with the first quarter (``next_document_wrong``). The two numbers are read from the same
      later document, because a document in another scale is restated whole (020125 and 025399 in 2021); the one it does not bring is the
      next ITR's own;
    - ``valores_do_primeiro``: JSON object, canonical_id -> value, of the first-quarter row and of the rows of ``mesmo_primeiro``: the rows whose
      number the quarterly cell of the first quarter trades for the implied one when the verdict is ``first_quarter_wrong``."""
    filed, by_window = _filed(documents), _by_window(rows)
    near = lambda a, b: abs(a - b) <= rule["confirm_tolerance"] * abs(b)
    after = lambda r, key: bool(filed.get(r["document_key"]) and filed.get(key) and filed[r["document_key"]] > filed[key])
    out = []
    for f in found.iter_rows(named=True):
        second = (date.fromisoformat(f["end_date"]) + timedelta(days=1)).isoformat()  # the start of the second quarter
        scope = (f["company_id"], f["consolidated"], f["statement_type"], f["account_code"])
        first = [r for r in by_window.get((*scope, f["start_date"], f["end_date"]), []) if r["canonical_id"] != f["canonical_id"]]
        year = [r for r in by_window.get((*scope, f["start_date"], f["fim_seguinte"]), []) if r["canonical_id"] != f["acumulado_canonical_id"]]
        alone = [r for r in by_window.get((*scope, second, f["fim_seguinte"]), []) if r["canonical_id"] != f["isolado_canonical_id"]]
        verdicts = json.loads(f["desempates"])
        if rule["restated_row_decides"]:
            verdicts += [[filed[r["document_key"]], FIRST_WRONG, r["document_key"]] for r in first
                         if after(r, f["document_key"]) and near(r["analytic_value"], f["implicado"])]
            for key in sorted({r["document_key"] for r in year + alone if after(r, f["documento_seguinte"])}):
                six = [r["analytic_value"] for r in year if r["document_key"] == key] or [f["acumulado"]]
                two = [r["analytic_value"] for r in alone if r["document_key"] == key] or [f["isolado"]]
                if f["primeiro"] and any(near(y - a, f["primeiro"]) for y in six for a in two):
                    verdicts.append([filed[key], NEXT_WRONG, key])
            verdicts = _one_per_date(verdicts)
        twins = sorted((r["canonical_id"], r["analytic_value"]) for r in first if case(r["analytic_value"], f["implicado"], rule))
        out.append({**f, "desempates": json.dumps(verdicts), "mesmo_primeiro": json.dumps([t[0] for t in twins]),
                    "valores_do_primeiro": json.dumps({f["canonical_id"]: _text(f["primeiro"]), **{t[0]: _text(t[1]) for t in twins}}),
                    "mesmo_acumulado": json.dumps(sorted(r["canonical_id"] for r in year if case(f["primeiro"], r["analytic_value"] - f["isolado"], rule))),
                    "mesmo_isolado": json.dumps(sorted(r["canonical_id"] for r in alone if case(f["primeiro"], f["acumulado"] - r["analytic_value"], rule)))})
    return pl.DataFrame(out, schema=FIRST_COLUMNS)


def dva_rows(tables: list, found: pl.DataFrame, rule: dict) -> pl.DataFrame:
    """The rows of the value-added statement (DVA) of the first-quarter documents of ``found``, in the accounts of ``dva_decides``, one per canonical_id."""
    codes = sorted(set(rule.get("dva_decides", {}).values()))
    keys = found["document_key"].unique().to_list()
    frames = [pl.scan_parquet(t).filter(pl.col("document_key").is_in(keys) & (pl.col("statement_type") == "DVA") & pl.col("account_code").is_in(codes)
                                        & (pl.col("exercise_order") == "ÚLTIMO")).select(DVA_COLUMNS).collect() for t in tables]
    return _one_per_row(frames)


def released_dva(paths: list, found: pl.DataFrame, rule: dict) -> pl.DataFrame:
    """The same rows read from the released rows of every version of each document (``paths``: the accounting_released of v17, marketdata/live/update.py
    ``RELEASED``), which keep every DVA account; the account tables keep only those of the dictionary, without 7.08.04 (conference P6b of 11/12/2026).
    Decision of the researcher of 11/12/2026 (card "Trava lê dos documentos liberados")."""
    from marketdata.services.quarterly_research import document_key_expr

    codes = sorted(set(rule.get("dva_decides", {}).values()))
    keys = found["document_key"].unique().to_list()
    frames = [pl.scan_parquet(p).filter((pl.col("statement_type") == "DVA") & pl.col("account_code").is_in(codes) & (pl.col("exercise_order") == "ÚLTIMO")
                                        & pl.col("equity_column").fill_null("").eq(""))
              .with_columns(pl.col("document_id").cast(pl.String), document_key_expr()).filter(pl.col("document_key").is_in(keys))
              .select(DVA_COLUMNS).collect() for p in paths]
    return _one_per_row(frames)


def _one_per_row(frames: list) -> pl.DataFrame:
    rows = pl.concat(frames, how="vertical_relaxed") if frames else pl.DataFrame(schema=DVA_COLUMNS)
    if rows.unique(["canonical_id", "analytic_value"]).height != rows["canonical_id"].n_unique():
        raise ValueError("acumulado contraditado: linha da DVA com valores diferentes entre arquivos")
    return rows.unique("canonical_id", keep="first", maintain_order=True).sort("canonical_id")


def dva_decides(found: pl.DataFrame, rows: pl.DataFrame, documents: pl.DataFrame, rule: dict) -> pl.DataFrame:
    """``first_quarter`` with ``desempate_dva``: the verdict the value-added statement (DVA) of the first-quarter document gives, for the accounts of
    ``dva_decides`` (decision of the researcher of 11/12/2026, card "DVA do mesmo ITR desempata"). The DVA is in the same document as the first
    quarter and brings the same result by another route (the net income is the remuneration of own capital, 7.08.04): when it is within
    ``confirm_tolerance`` of what the next ITR implies and not of the first quarter filed, the first quarter was wrong (``first_quarter_wrong``);
    a DVA that agrees with the first quarter filed is the same document confirming itself and gives nothing (card "Só quando contradiz a DRE",
    11/12/2026), and so do a DVA far from both and two DVA rows that disagree. Dated by the start of the
    pair (``desde``). It decides only a pair that the next ITRs and the restated rows leave without a side (marketdata/services/accepted_quarters.py,
    ``_first_quarter_state``): a document filed later that proves a side wins over it. ``rows``: ``dva_rows``, as the controls leave them."""
    mapping, filed = rule.get("dva_decides", {}), _filed(documents)
    near = lambda a, b: abs(a - b) <= rule["confirm_tolerance"] * abs(b)
    by_window = {}
    for r in rows.with_columns(pl.col("start_date").cast(pl.String).str.slice(0, 10), pl.col("end_date").cast(pl.String).str.slice(0, 10),
                               pl.col("analytic_value").cast(pl.Float64)).iter_rows(named=True):
        if r["analytic_value"] is not None:
            by_window.setdefault((r["document_key"], r["consolidated"], r["account_code"], r["start_date"], r["end_date"]), []).append(r["analytic_value"])
    out = []
    for f in found.iter_rows(named=True):
        values = by_window.get((f["document_key"], f["consolidated"], mapping.get(f["account_code"]), f["start_date"], f["end_date"]), [])
        # decision of 11/12/2026 (card "Só quando contradiz a DRE"): only a DVA that contradicts the income statement of its own document proves
        # something; one that agrees with the first quarter filed may repeat the same error (021067 v1-v3, conference P6c) and decides nothing
        sides = {FIRST_WRONG if near(v, f["implicado"]) and not near(v, f["primeiro"]) else None for v in values}
        verdict = None
        if len(sides) == 1 and None not in sides and filed.get(f["document_key"]):
            # dated when the pair exists: the DVA was filed with the first quarter, but there is nothing to decide before the next ITR
            verdict = [max(filed[f["document_key"]], f["desde"]), sides.pop(), f["document_key"]]
        out.append({**f, "desempate_dva": json.dumps(verdict)})
    if rule.get("dva_extends_to_pair"):
        # decision of 11/12/2026 (card "Estender o veredito do lucro"): the other accounts of the same pair of documents (first-quarter document,
        # version of the next ITR, scope) with the same contradiction (case) follow the side the DVA gave to the result; two results that disagree give nothing
        given = {}
        for o in out:
            if o["account_code"] in mapping and json.loads(o["desempate_dva"]) is not None:
                given.setdefault((o["document_key"], o["documento_seguinte"], o["consolidated"], o["caso"]), set()).add(tuple(json.loads(o["desempate_dva"])))
        for o in out:
            sides = given.get((o["document_key"], o["documento_seguinte"], o["consolidated"], o["caso"]), set())
            if o["account_code"] not in mapping and len(sides) == 1:
                o["desempate_dva"] = json.dumps(list(next(iter(sides))))  # every other account of the pair, not only the first (conference P6c)
    return pl.DataFrame(out, schema=FIRST_COLUMNS)


def first_quarter_state(verdicts: list) -> str:
    """The state of one pair with all its verdicts, as the accepted quarters read it at a cutoff after the last of them: the last verdict filed,
    that proves a side (``decided``), but ``inconclusive`` when the verdicts name both sides (the ITR of the third quarter and a restated row that disagree prove nothing:
    025704 in 2020, conference of 09/12/2026, part K)."""
    if not verdicts:
        return "sem_desempate"
    return decided(sorted(verdicts))


def decided(known: list) -> str:
    """The state of the verdicts known, in filing order: the last decisive one (a side proven wrong); ``inconclusive`` when the decisive ones
    name both sides, or when none is decisive. An inconclusive verdict filed after a proof does not erase it (004820 in 2019: the restated
    first quarter proved it wrong in 07/08/2019 and the ITR of the third quarter closed with neither; conference K2 of 09/12/2026)."""
    sides = [v[1] for v in known if v[1] in (FIRST_WRONG, NEXT_WRONG)]
    return INCONCLUSIVE if not sides or len(set(sides)) > 1 else sides[-1]


def guard(found: pl.DataFrame, rule: dict, first: Optional[pl.DataFrame] = None) -> dict:
    """The accepted-quarter key: canonical_id of the contradicted year-to-date row -> its case, its document, the canonical_id of the quarter alone
    that contradicts it and the verdicts of the next ITR by filing date. The version follows the rule and the list.

    With ``first`` (``first_quarter``, extended), the section ``first_quarter``: one entry per pair, with the first-quarter row, its document,
    the next ITR, its two rows, the date the contradiction starts (``since``), the verdicts by filing date and the rows that repeat each of
    the three numbers; and, for the quarterly cell of the first quarter itself, the end of the first quarter (``end_date``), what the next ITR
    implies for it (``implied``: its year to date minus its quarter alone) and the value of each row that brings the wrong number
    (``first_quarter_values``). Without it the guard is the one of before the rule of the first quarter, with the same version."""
    listed = {r["canonical_id"]: {"case": r["caso"], "document_key": r["document_key"], "quarter_alone": r["isolado_canonical_id"],
                                  "verdicts": json.loads(r["desempates"]), "same_year_to_date": json.loads(r["mesmo_acumulado"]),
                                  "same_quarter_alone": json.loads(r["mesmo_isolado"])} for r in found.iter_rows(named=True)}
    if first is None:
        digest = hashlib.sha256(json.dumps(listed, sort_keys=True).encode()).hexdigest()[:12]
        return {"version": f"{rule['version']}-{digest}", "rule_version": rule["version"], "contradicted": listed}
    pairs = [{"case": r["caso"], "first_quarter": r["canonical_id"], "document_key": r["document_key"], "next_itr": r["documento_seguinte"],
              "since": r["desde"], "year_to_date": r["acumulado_canonical_id"], "quarter_alone": r["isolado_canonical_id"],
              "verdicts": json.loads(r["desempates"]), "same_first_quarter": json.loads(r["mesmo_primeiro"]),
              "same_year_to_date": json.loads(r["mesmo_acumulado"]), "same_quarter_alone": json.loads(r["mesmo_isolado"]), "end_date": r["end_date"],
              "implied": format((Decimal(str(r["acumulado"])) - Decimal(str(r["isolado"]))).normalize(), "f"),
              "first_quarter_values": json.loads(r["valores_do_primeiro"])}
             | ({} if json.loads(r["desempate_dva"] or "null") is None else {"dva_verdict": json.loads(r["desempate_dva"])}) for r in first.iter_rows(named=True)]
    digest = hashlib.sha256(json.dumps([listed, pairs], sort_keys=True).encode()).hexdigest()[:12]
    return {"version": f"{rule['version']}-{digest}", "rule_version": rule["version"], "contradicted": listed, "first_quarter": pairs}
