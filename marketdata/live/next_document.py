"""Desempate do conflito de rotas pelo documento seguinte, na visão reapresentada (decisão do pesquisador de 13/12/2026, 18:20 UTC).

A linha de doze meses tem duas rotas que o motor calcula dos mesmos documentos: a do acumulado (anual anterior + acumulado do ano corrente
- acumulado do mesmo período do ano anterior) e a soma dos quatro trimestres. Quando as duas discordam, a regra de 08/12/2026
(versionado/live/conflito_rotas.json, ``route_conflict_accumulated``) fica com o acumulado. A medição M1 estendida de 13/12/2026
(versionado/audits/fase_e_20261213/pc/parte_e2, ``m1b_desempate_todas.py``) perguntou ao documento seguinte qual dos dois lados ele repete:
na visão PIT, 587 a 34 para o acumulado; na reapresentada, 589 a 505. Cartão "O documento seguinte desempata" (13/12/2026), igual para todas as
companhias: na visão reapresentada vale o lado que um documento posterior independente confirma, com tolerância de 5%; sem confirmação, fica
o acumulado, como hoje. A visão PIT não muda.

O mecanismo. A diferença entre as rotas está numa das duas pernas do exercício:

- perna corrente: o acumulado do ano corrente (Yc) contra a soma dos trimestres do ano corrente que entram na janela (Sc);
- perna anterior: o anual anterior menos o acumulado do ano anterior (anual - Yp), isto é, o que falta do ano anterior, contra a soma dos
  trimestres do ano anterior que entram na janela (Sp). Dito de outro modo, o acumulado do ano anterior pela rota do acumulado é Yp; pela soma
  dos trimestres, é anual - Sp.

Fica a perna de maior diferença. O ITR seguinte à data da linha dessa perna (do mesmo exercício) traz o acumulado até a data dele e o
trimestre isolado; o acumulado dele menos o isolado dele é o acumulado da data da linha segundo esse documento. Esse número é a testemunha.
Ela confirma um lado quando fica a 5% dele (``max(|lado|, 1)``, como na medição). Só confirma o acumulado: fica o acumulado. Só confirma a
soma: vale a soma dos trimestres aceitos. Os dois, nenhum, testemunha ausente: fica o acumulado.

A testemunha precisa ser independente: não pode ser o documento de onde a rota do acumulado tirou a linha da perna, nem um dos documentos de
onde a soma tirou algum trimestre (na perna anterior o 4º trimestre derivado, anual menos nove meses, usa o ITR de setembro, que é o ITR
seguinte de junho). A testemunha que é um desses documentos repete por construção um dos lados e não desempata nada. Também não serve o
comparativo do documento do ano seguinte, porque a visão reapresentada já lê o acumulado nele (806 células na medição, todas com o mesmo
documento de A), nem o documento original da data de doze meses antes, que é anterior, não seguinte. Na reapresentada a testemunha é a
última versão do ITR seguinte entregue até o corte.

Aqui o preparo lista, para cada linha da DRE (qualquer documento, qualquer coluna) cujo período tem testemunha que discorda dela além da
tolerância em alguma versão, o valor da linha, o documento dela e as testemunhas datadas. A lista vai para a chave
``route_conflict_next_document`` só do contrato da visão reapresentada; os trimestres aceitos (marketdata/services/accepted_quarters.py)
decidem a linha em conflito com ela. A linha da perna que não está na lista não tem testemunha que discorde dela: fica o acumulado.

As constantes ficam em versionado/live/conflito_rotas_desempate.json:

- ``views``: as visões em que a regra vale (``["reapresentado"]``);
- ``confirm_tolerance``: a fração do lado dentro da qual a testemunha o confirma (0,05).

As linhas e as testemunhas vêm das mesmas tabelas de contas que a trava do acumulado contraditado lê (marketdata/live/accumulated.py), as
linhas do ITR como os controles as deixam quando aquela regra tem ``curated_rules_first``; por isso esta regra pede aquela.
"""
import json
from decimal import Decimal
from pathlib import Path
from typing import Optional

import polars as pl

from marketdata.live import accumulated
from marketdata.services.accepted_quarters import next_document_near as near

RULE = Path("versionado/live/conflito_rotas_desempate.json")
KEYS = {"version", "decisao", "views", "confirm_tolerance"}
OPTIONAL = {"only_original_annual"}
VIEWS = {"reapresentado"}
LINK = ["company_id", "consolidated", "statement_type", "account_code", "start_date", "end_date"]


def validate(rule: dict) -> dict:
    if not KEYS <= set(rule) <= KEYS | OPTIONAL or not rule.get("version"):
        raise ValueError(f"{RULE}: as chaves são {sorted(KEYS)}, com version, e podem ter {sorted(OPTIONAL)}")
    if not isinstance(rule.get("only_original_annual", False), bool):
        raise ValueError(f"{RULE}: only_original_annual é verdadeiro ou falso")
    if not isinstance(rule["views"], list) or not rule["views"] or set(rule["views"]) - VIEWS:
        raise ValueError(f"{RULE}: views é a lista das visões em que a regra vale, entre {sorted(VIEWS)} (a PIT não muda)")
    tolerance = rule["confirm_tolerance"]
    if isinstance(tolerance, bool) or not isinstance(tolerance, (int, float)) or not 0 < tolerance < 0.5:
        raise ValueError(f"{RULE}: confirm_tolerance é um número entre 0 e 0,5")
    return rule


def settings(root) -> Optional[dict]:
    """The rule, checked; None when the file does not exist."""
    path = Path(root) / RULE
    return validate(json.loads(path.read_text("utf8"))) if path.exists() else None


def _text(value: float) -> str:
    return format(Decimal(str(value)).normalize(), "f")


def witnesses(itr: pl.DataFrame, documents: pl.DataFrame, accumulated_rule: dict) -> pl.DataFrame:
    """For each window (company, scope, statement, account, start, end) that an ITR's year to date ends one quarter after, every version of that
    ITR with a filing date: ``seguintes``, a list of (entrega, documento_seguinte, implicado), implicado being its year to date minus its quarter
    alone. ``itr``: the rows of ``accumulated.itr_rows`` (as the controls leave them, with curated_rules_first)."""
    _, _, _, after, _, _ = accumulated._windows(itr, documents, accumulated_rule)
    return after


def candidate_rows(tables: list, windows: pl.DataFrame, statements: list, curated_rows: Optional[pl.DataFrame] = None) -> pl.DataFrame:
    """Every row (any document, any exercise column) of ``statements`` in the account tables whose window has a witness, one per canonical_id,
    as the controls leave them when ``curated_rows`` is given."""
    keys = windows.select(LINK).unique()
    columns = ["canonical_id", "document_key", *LINK, "analytic_value"]
    frames = []
    for t in tables:
        frame = (pl.scan_parquet(t).filter(pl.col("statement_type").is_in(statements) & pl.col("analytic_value").is_not_null())
                 .select("canonical_id", "document_key", "company_id", "consolidated", "statement_type", "account_code",
                         pl.col("start_date").cast(pl.String).str.slice(0, 10), pl.col("end_date").cast(pl.String).str.slice(0, 10), "analytic_value")
                 .join(keys.lazy(), on=LINK, how="semi").collect())
        frames.append(frame)
    rows = pl.concat(frames, how="vertical_relaxed") if frames else pl.DataFrame(schema=columns)
    rows = rows.unique("canonical_id", keep="first", maintain_order=True)
    if curated_rows is not None:
        rows = accumulated.apply_curated(rows, curated_rows)
    return rows.with_columns(pl.col("analytic_value").cast(pl.Float64)).sort("canonical_id")


def guard(rows: pl.DataFrame, windows: pl.DataFrame, rule: dict, documents: pl.DataFrame) -> dict:
    """The contract key route_conflict_next_document: ``rows`` (canonical_id to [value, document_key, index of its list of witnesses]) only for
    the rows some version of a witness disagrees with beyond the tolerance, ``lists`` ([filing date, implied value, document_key] by filing date
    and version) and ``documents`` (document_key to company|type|reference date, every document of the companies listed: the accepted quarters
    compare documents by it, so another version of the same document is not independent; review of PR 91, A3). A row whose witnesses all
    confirm it is left out: the accumulated route stays whatever the quarter sum says."""
    docs = documents.select("document_key", "company_id", "document_type", pl.col("reference_date").cast(pl.String).str.slice(0, 10),
                            pl.col("filing_version").cast(pl.Int64)).unique("document_key")
    version = dict(zip(docs["document_key"], docs["filing_version"]))
    out, lists, index = {}, [], {}
    for r in rows.join(windows, on=LINK).iter_rows(named=True):
        found = sorted((w["entrega"][:10], version.get(w["documento_seguinte"]) or 0, w["documento_seguinte"], w["implicado"])
                       for w in r["seguintes"] or [] if w["entrega"] and w["implicado"] is not None)
        value = Decimal(str(r["analytic_value"]))
        if not found or all(near(Decimal(str(w[3])), value, rule["confirm_tolerance"]) for w in found):
            continue
        entries = tuple((d, _text(v), k) for d, _, k, v in found)
        if entries not in index:
            index[entries] = len(lists)
            lists.append([list(e) for e in entries])
        out[r["canonical_id"]] = [_text(r["analytic_value"]), r["document_key"], index[entries]]
    companies = set(rows.filter(pl.col("canonical_id").is_in(list(out)))["company_id"].to_list())
    same = {k: f"{c}|{t}|{d}" for k, c, t, d in docs.filter(pl.col("company_id").is_in(list(companies)))
            .select("document_key", "company_id", "document_type", "reference_date").iter_rows()}
    return {"version": rule["version"], "views": list(rule["views"]), "confirm_tolerance": rule["confirm_tolerance"],
            "rows": dict(sorted(out.items())), "lists": lists, "documents": dict(sorted(same.items()))}


def original_annuals(tables: list, rows: pl.DataFrame, listed: dict, documents: pl.DataFrame, statements: list) -> list:
    """With only_original_annual: the canonical_ids of the annual rows read in the annual document of their own date (the original DFP, any
    version), for the twelve months of the exercise of each listed row (same company, scope, statement and account; the exercise starts at the
    row's start). The accumulated route whose prior annual is one of them mixes the original annual with a restated year to date, and only there
    may the sum win (the researcher's decision on Q1 of the review of PR 91, D1 of 13/12/2026)."""
    chosen = rows.filter(pl.col("canonical_id").is_in(list(listed)))
    if chosen.is_empty():
        return []
    start = pl.col("start_date").str.to_date()
    years = (chosen.select("company_id", "consolidated", "statement_type", "account_code", "start_date")
             .unique().with_columns(start.dt.offset_by("12mo").dt.offset_by("-1d").cast(pl.String).alias("end_date")))
    docs = documents.select("document_key", pl.col("reference_date").cast(pl.String).str.slice(0, 10).alias("ref_doc")).unique("document_key")
    found = []
    for t in tables:
        frame = (pl.scan_parquet(t).filter(pl.col("statement_type").is_in(statements))
                 .select("canonical_id", "document_key", "company_id", "consolidated", "statement_type", "account_code",
                         pl.col("start_date").cast(pl.String).str.slice(0, 10), pl.col("end_date").cast(pl.String).str.slice(0, 10))
                 .join(years.lazy(), on=LINK, how="semi").join(docs.lazy(), on="document_key")
                 .filter(pl.col("ref_doc") == pl.col("end_date")).select("canonical_id").collect())
        found += frame["canonical_id"].to_list()
    return sorted(set(found))
