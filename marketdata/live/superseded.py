"""Versão substituída até o corte, para os trimestres aceitos (achado da conferência da rota única da DRE, 08/12/2026; 014346 em 2024-09).

Os trimestres aceitos somam cada trimestre como ele foi observado no próprio corte, isto é, pela primeira versão do documento. Quando a companhia
reapresenta o documento antes do corte da linha de doze meses, o número conhecido nesse corte é o da versão nova (decisão do pesquisador de
08/12/2026: o documento reapresentado vale pela versão 1 só até a reapresentação). A soma com o número da versão antiga não é o que se sabia.

Aqui o preparo lista, para cada documento, a data de entrega da primeira versão posterior que o substitui, e a lista vai para a chave
``superseded_version_guard`` dos trimestres aceitos (marketdata/services/accepted_quarters.py), que barra a soma quando um documento dela foi
substituído até o corte. A regra é igual para todas as companhias; as constantes ficam em versionado/live/versao_substituida.json:

- ``statements``: as demonstrações de fluxo comparadas (DRE, DFC e DVA), no exercício corrente do documento;
- ``only_when_changed``: verdadeiro, só conta a versão posterior que muda algum número dessas demonstrações (a reapresentação que repete os
  números não muda o que se sabia); falso, conta qualquer versão posterior. A versão posterior sem contas lidas conta como mudança: sem o
  documento não há prova de que os números são os mesmos;
- ``reread_in_force``: verdadeiro, a trava leva também o que é preciso para reler o trimestre na versão vigente no corte (decisão do pesquisador
  de 09/12/2026, cartão "Recuperar com a versão nova"): para cada documento da trava, as versões posteriores com data de entrega
  (``versions``) e, para cada linha das demonstrações comparadas cujo valor muda ou some em alguma versão posterior, o valor dela em cada uma
  (``rows``, pelo ``canonical_id`` da linha). Com isso os trimestres aceitos refazem a conta do trimestre com as mesmas linhas, lidas na
  última versão de cada documento entregue até o corte (marketdata/services/version_in_force.py). A linha que não está em ``rows`` tem o mesmo
  valor em todas as versões posteriores. O documento com versão posterior sem data de entrega (``undated``) não é relido.
  O trimestre que é diferença de dois períodos (anual menos nove meses, acumulado menos o acumulado anterior) junta dois documentos. Quando a
  versão vigente só muda um dos lados, o outro pode estar na apresentação antiga (015539: capex de intangível do 4T18 relido em −2.148.915 mil).
  Decisão do pesquisador de 09/12/2026 (cartão "Só com prova dos nove meses"): esse trimestre só é relido quando um documento entregue depois
  da versão vigente do lado que mudou, e até o corte, repete o valor do lado que não mudou; sem isso continua barrado, com causa. A trava leva
  a lista datada das linhas da mesma conta e janela (``proofs``; a mesma conta é a seção do código mais o nome, porque o código da subconta
  muda de um documento para outro).
- ``block_both_sides_when_later_differs``: verdadeiro (só com ``reread_in_force``), a trava leva a marca de mesmo nome e o trimestre que é
  diferença de dois períodos com os DOIS lados reapresentados deixa de valer sem condição (decisão do pesquisador de 09/12/2026, cartão "Barrar
  se houver linha diferente", medição L da conferência): continua relido, salvo se a linha mais recente da mesma conta e janela (as mesmas
  listas de ``proofs``), entregue depois da mais tardia das duas versões vigentes e até o corte, traz valor diferente do valor vigente de um
  dos lados; aí fica barrado, com a causa ``both_sides_restated_later_document_differs``. Sem linha posterior, com linha que repete o valor
  ou com linha ambígua, vale. Falso ou ausente, o trimestre de dois lados vale como antes.
"""
import hashlib
import json
import re
import unicodedata
from datetime import date
from decimal import Decimal
from pathlib import Path
from typing import Optional

import polars as pl

RULE = Path("versionado/live/versao_substituida.json")
KEYS = {"version", "decisao", "statements", "only_when_changed", "reread_in_force", "block_both_sides_when_later_differs"}
OPTIONAL = {"reread_in_force", "block_both_sides_when_later_differs"}
COLUMNS = {"document_key": pl.String, "company_id": pl.String, "document_type": pl.String, "reference_date": pl.String, "filing_version": pl.Int64,
           "filing_date": pl.String, "next_document_key": pl.String, "next_filing_version": pl.Int64, "next_filing_date": pl.String,
           "later_versions": pl.Int64, "later_versions_equal": pl.Int64, "later_versions_without_date": pl.Int64}
SAME = ["company_id", "document_type", "reference_date"]


def validate(rule: dict) -> dict:
    if (set(rule) | OPTIONAL != KEYS or not rule.get("version") or not isinstance(rule["only_when_changed"], bool)
            or any(not isinstance(rule.get(k, False), bool) for k in OPTIONAL)):
        raise ValueError(f"{RULE}: as chaves são {sorted(KEYS)}, com version, only_when_changed, reread_in_force e "
                         "block_both_sides_when_later_differs (verdadeiro ou falso)")
    if rule.get("block_both_sides_when_later_differs") and not rule.get("reread_in_force"):
        raise ValueError(f"{RULE}: block_both_sides_when_later_differs só vale com reread_in_force verdadeiro")
    if not isinstance(rule["statements"], list) or not rule["statements"] or any(not isinstance(s, str) for s in rule["statements"]):
        raise ValueError(f"{RULE}: statements é a lista das demonstrações comparadas")
    return rule


def settings(root) -> Optional[dict]:
    """The rule, checked; None when the file does not exist."""
    path = Path(root) / RULE
    return validate(json.loads(path.read_text("utf8"))) if path.exists() else None


def flow_rows(tables: list, documents: pl.DataFrame, rule: dict) -> pl.DataFrame:
    """The rows of the compared statements of every document that has another version, from every account table the engine reads (``tables``:
    parquet paths), one per canonical_id. A document can have rows in one table that another does not have (the income of the owners, 3.11.01, is
    only in the basic one: conference of 09/12/2026), so a list built from one table misses changes and reads a changed row as unchanged."""
    docs = documents.select("document_key", *SAME).with_columns(pl.col("reference_date").cast(pl.String).str.slice(0, 10)).unique("document_key")
    several = docs.join(docs.group_by(SAME).len().filter(pl.col("len") > 1), on=SAME)["document_key"].to_list()
    columns = ["canonical_id", "document_key", "statement_type", "consolidated", "account_code", "account_name", "start_date", "end_date", "exercise_order",
               "equity_column", "quality_status", "analytic_value"]
    frames = [pl.scan_parquet(t).filter(pl.col("document_key").is_in(several) & pl.col("statement_type").is_in(rule["statements"])).select(columns).collect()
              for t in tables]
    rows = pl.concat(frames, how="vertical_relaxed") if frames else pl.DataFrame(schema=columns)
    if rows.unique(["canonical_id", "analytic_value", "quality_status"]).height != rows["canonical_id"].n_unique():
        raise ValueError("versão substituída: canonical_id com valores diferentes entre as tabelas de contas")
    return rows.unique("canonical_id", keep="first", maintain_order=True).sort("document_key", "canonical_id")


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


ROW = ["statement_type", "consolidated", "account_code", "start_date", "end_date", "exercise_order", "equity_column"]


def _text(value) -> Optional[str]:
    """A value as the text of its decimal number, the same for a float and for a decimal column."""
    return None if value is None else format(Decimal(str(value)).normalize(), "f")


def in_force(documents: pl.DataFrame, accounts: pl.DataFrame, found: pl.DataFrame, rule: dict) -> dict:
    """What the accepted quarters need to read a quarter again in the version in force at a cutoff, for the documents of the guard:

    - ``versions``: document_key -> [[filing date, document_key of the later version], ...], every later version with a filing date, by date;
    - ``rows``: canonical_id of a row of the compared statements (any exercise column) -> {"document_key", "value": its value, "later": [[value, canonical_id], ...]},
      one entry per version of ``versions`` in the same order (None, None when that version does not have the row or has it more than once, its
      value is not available or the name of the account changed), only for the rows whose value changes or goes missing in some later version;
    - ``undated``: the documents with a later version that has no filing date (nothing proves which version was in force).

    ``accounts`` also needs canonical_id, quality_status and account_name."""
    listed = found.filter(pl.col("next_filing_date").is_not_null())["document_key"].to_list()
    docs = (documents.select("document_key", "company_id", "document_type", pl.col("reference_date").cast(pl.String).str.slice(0, 10),
                             pl.col("filing_version").cast(pl.Int64), pl.col("filing_date").cast(pl.String).str.slice(0, 10)).unique("document_key"))
    by_group = {}
    for d in docs.sort(*SAME, "filing_version", "document_key").iter_rows(named=True):
        by_group.setdefault(tuple(d[k] for k in SAME), []).append(d)
    where = {d["document_key"]: tuple(d[k] for k in SAME) for group in by_group.values() for d in group}
    versions, undated, wanted = {}, [], set()
    for key in listed:
        own = next(d for d in by_group[where[key]] if d["document_key"] == key)
        later = [d for d in by_group[where[key]] if d["filing_version"] > own["filing_version"]]
        if any(not d["filing_date"] for d in later):
            undated.append(key)
            continue
        versions[key] = [[d["filing_date"], d["document_key"]] for d in sorted(later, key=lambda d: (d["filing_date"], d["filing_version"]))]
        wanted |= {key} | {k for _, k in versions[key]}
    table = (accounts.filter(pl.col("document_key").is_in(sorted(wanted)) & pl.col("statement_type").is_in(rule["statements"]))
             .select("canonical_id", "document_key", "quality_status", "analytic_value", "account_name",
                     *[pl.col(c).cast(pl.String).str.slice(0, 10) if c in ("start_date", "end_date") else pl.col(c).cast(pl.String) for c in ROW])
             .unique("canonical_id").sort("document_key", "canonical_id"))
    by_document = {}
    for r in table.iter_rows(named=True):
        by_document.setdefault(r["document_key"], {}).setdefault(tuple(r[c] for c in ROW), []).append(r)
    rows = {}
    for key, later in versions.items():
        for identity, own in by_document.get(key, {}).items():
            if len(own) != 1:
                continue  # the same row twice in one document: the engine does not take it either
            values = []
            for _, other in later:
                same = by_document.get(other, {}).get(identity) or []
                # the engine checks the label of the account against its dictionary: a row whose name changed is not taken for the same one
                usable = (len(same) == 1 and same[0]["quality_status"] == "available" and same[0]["analytic_value"] is not None
                          and same[0]["account_name"] == own[0]["account_name"])
                values.append([_text(same[0]["analytic_value"]), same[0]["canonical_id"]] if usable else [None, None])
            value = _text(own[0]["analytic_value"])
            if any(v != value for v, _ in values):
                rows[own[0]["canonical_id"]] = {"document_key": key, "value": value, "later": values}
    return {"versions": dict(sorted(versions.items())), "rows": dict(sorted(rows.items())), "undated": sorted(undated)}


def _name(text) -> str:
    """An account name without accents, case or repeated spaces."""
    plain = "".join(c for c in unicodedata.normalize("NFD", text or "") if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", plain).strip().lower()


ACCOUNT = ["company_id", "statement_type", "consolidated", "section", "name"]
PARTNER_DAYS = 366


def proofs(tables: list, documents: pl.DataFrame, accounts: pl.DataFrame, reread: dict, rule: dict) -> dict:
    """What proves the side of a difference of two periods that a later version did not change (marketdata/services/version_in_force.py):
    - ``lists``: one list per account and window, [[filing date, value, canonical_id], ...] by date, of the rows of that account and window in
      every document of the company (the row's own document too), available and with a filing date after the first later version of a document
      of the guard of the company (an earlier row cannot prove: the proof is filed after the version in force of the side that changed). On one
      date the document with the highest version counts; when it has the name more than once in the section, with different codes or values,
      the entry is [date, None, None]. Equal lists are kept once (rows whose list is empty share one);
    - ``of``: canonical_id -> index of its list, for the current-exercise rows of the documents of the company with a reference date less than a
      year from a document of the guard, in the accounts that change in the guard.
    The same account is the statement, the scope, the section of the code (its two first levels) and the name without accents or case, not the
    code: the code of a cash-flow line moves from one document to another (015539: the acquisition of intangibles is 6.02.04 in the ITR of the
    third quarter of 2018 and 6.02.06 in the one of 2019, where 6.02.04 is property; conference of 09/12/2026, part H).

    ``tables``: the account tables the engine reads (parquet paths); ``accounts``: ``flow_rows``; ``reread``: ``in_force``."""
    docs = (documents.select("document_key", "company_id", pl.col("reference_date").cast(pl.String).str.slice(0, 10), pl.col("filing_version").cast(pl.Int64),
                             pl.col("filing_date").cast(pl.String).str.slice(0, 10)).unique("document_key"))
    company = dict(docs.select("document_key", "company_id").iter_rows())
    listed = {}
    reference = dict(docs.select("document_key", "reference_date").iter_rows())
    for key in reread["versions"]:
        listed.setdefault(company[key], set()).add(reference[key])
    wanted = docs.filter(pl.col("company_id").is_in(sorted(listed)))
    columns = ["canonical_id", "document_key", "statement_type", "consolidated", "account_code", "account_name", "start_date", "end_date", "exercise_order",
               "quality_status", "analytic_value"]
    keys = wanted["document_key"].to_list()
    frames = [pl.scan_parquet(t).filter(pl.col("document_key").is_in(keys) & pl.col("statement_type").is_in(rule["statements"])).select(columns).collect()
              for t in tables]
    rows = pl.concat(frames, how="vertical_relaxed").unique("canonical_id", keep="first", maintain_order=True) if frames else pl.DataFrame(schema=columns)
    names = {n: _name(n) for n in rows["account_name"].unique().to_list()}
    rows = (rows.join(wanted, on="document_key")
            .with_columns(pl.col("account_code").cast(pl.String).str.split(".").list.slice(0, 2).list.join(".").alias("section"),
                          pl.col("account_name").replace_strict(names, default=None, return_dtype=pl.String).alias("name"),
                          pl.col("start_date").cast(pl.String).str.slice(0, 10), pl.col("end_date").cast(pl.String).str.slice(0, 10)))
    changed = rows.filter(pl.col("canonical_id").is_in(sorted(reread["rows"]))).select(ACCOUNT).unique()
    rows = rows.join(changed, on=ACCOUNT, how="semi").sort("canonical_id")
    window = [*ACCOUNT, "start_date", "end_date"]
    by_window = {}
    for r in rows.filter((pl.col("quality_status") == "available") & pl.col("analytic_value").is_not_null() & pl.col("filing_date").is_not_null()).iter_rows(named=True):
        by_window.setdefault(tuple(r[c] for c in window), {}).setdefault(r["filing_date"], []).append(r)
    # the side that did not change is proven only by a row filed after the version in force of the side that changed, a later version of a
    # document of the guard of the same company (version_in_force: "depois" estrito); a row filed on or before the first of them proves nothing
    first = {}
    for key, later in reread["versions"].items():
        for filed, _ in later:
            first[company[key]] = min(first.get(company[key], filed), filed)
    lists, index, of, same = [], {}, {}, {}
    for r in rows.filter(pl.col("exercise_order") == "ÚLTIMO").iter_rows(named=True):
        near = any(abs((date.fromisoformat(r["reference_date"]) - date.fromisoformat(d)).days) < PARTNER_DAYS for d in listed[r["company_id"]])
        key = tuple(r[c] for c in window)
        if not near or key not in by_window:
            continue
        if key not in index:
            entries = []
            for filed, dated in sorted(by_window[key].items()):
                if filed <= first.get(r["company_id"], ""):
                    continue
                last = max((x["filing_version"] if x["filing_version"] is not None else -1, x["document_key"]) for x in dated)[1]
                top = [x for x in dated if x["document_key"] == last]
                one = len({_text(x["analytic_value"]) for x in top}) == 1 and len({x["account_code"] for x in top}) == 1
                entries.append([filed, _text(top[0]["analytic_value"]), top[0]["canonical_id"]] if one else [filed, None, None])
            # equal lists are kept once (an empty one too: the row keeps its place in ``of``, and with it its "no later row")
            text = json.dumps(entries)
            if text not in same:
                same[text] = len(lists)
                lists.append(entries)
            index[key] = same[text]
        of[r["canonical_id"]] = index[key]
    return {"of": dict(sorted(of.items())), "lists": lists}


def guard(found: pl.DataFrame, rule: dict, reread: Optional[dict] = None) -> dict:
    """The accepted-quarter key: document_key -> filing date of the version that supersedes it, and, with ``reread`` (``in_force``), what reads a
    quarter again in the version in force at the cutoff (with the mark of the rule of the two sides restated, when it is on). The version
    follows the rule and the lists."""
    if reread and rule.get("block_both_sides_when_later_differs"):
        reread = {**reread, "block_both_sides_when_later_differs": True}
    listed = {k: d for k, d in found.filter(pl.col("next_filing_date").is_not_null()).select("document_key", "next_filing_date").iter_rows()}
    digest = hashlib.sha256(json.dumps([listed, reread], sort_keys=True).encode()).hexdigest()[:12] if reread else \
        hashlib.sha256(json.dumps(listed, sort_keys=True).encode()).hexdigest()[:12]
    return {"version": f"{rule['version']}-{digest}", "rule_version": rule["version"], "only_when_changed": rule["only_when_changed"],
            "statements": list(rule["statements"]), "superseded": listed, **({"reread_in_force": reread} if reread else {})}
