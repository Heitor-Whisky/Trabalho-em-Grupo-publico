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
As constantes ficam em data/live/acumulado_contraditado.json:

- ``statements``: as demonstrações conferidas (a DRE: é a única em que o ITR traz o trimestre isolado ao lado do acumulado);
- ``mirror_tolerance``: sinal trocado quando acumulado + esperado fica dentro dessa fração do esperado;
- ``factor`` e ``factor_tolerance``: outra escala quando acumulado / esperado fica dentro dessa fração de ``factor`` ou de 1 / ``factor``;
- ``floor``: a diferença entre o acumulado e o esperado tem de passar desse valor (R$), para não pegar conta pequena;
- ``confirm_tolerance``: o ITR seguinte confirma um dos dois números quando o acumulado que ele implica fica dentro dessa fração dele;
- ``restated_row_decides``: verdadeiro, a linha refeita em documento posterior também desempata.

O esperado usa o acumulado de cada versão do ITR anterior: a linha só entra quando todas as versões dele dão o mesmo caso (uma versão do ITR
anterior que reconcilia o acumulado livra a linha). A lista vai para a chave ``accumulated_contradiction_guard`` dos trimestres aceitos
(marketdata/services/accepted_quarters.py), pelo ``canonical_id`` da linha do acumulado.

Limites: o primeiro trimestre não tem acumulado anterior; o DFC do ITR só traz o acumulado e fica fora; o ITR do terceiro trimestre não tem
ITR seguinte no mesmo exercício (a DFP não traz o quarto trimestre isolado), então a contradição nele só é desempatada por linha refeita em
documento posterior; sem ela as duas rotas ficam barradas.
"""
import hashlib
from datetime import date
import json
from pathlib import Path
from typing import Optional

import polars as pl

RULE = Path("data/live/acumulado_contraditado.json")
KEYS = {"version", "decisao", "statements", "mirror_tolerance", "factor", "factor_tolerance", "floor", "confirm_tolerance", "restated_row_decides"}
MIRROR, FACTOR = "sinal_trocado", "outra_escala"
ACCUMULATED_WRONG, ALONE_WRONG, INCONCLUSIVE = "accumulated_wrong", "quarter_alone_wrong", "inconclusive"
COLUMNS = {"canonical_id": pl.String, "document_key": pl.String, "company_id": pl.String, "consolidated": pl.Boolean, "statement_type": pl.String,
           "account_code": pl.String, "start_date": pl.String, "end_date": pl.String, "acumulado": pl.Float64, "isolado": pl.Float64,
           "acumulado_anterior": pl.Float64, "versoes_do_anterior": pl.Int64, "esperado": pl.Float64, "razao": pl.Float64, "caso": pl.String,
           "isolado_canonical_id": pl.String, "desempates": pl.String, "mesmo_acumulado": pl.String, "mesmo_isolado": pl.String}


def validate(rule: dict) -> dict:
    if set(rule) != KEYS or not rule.get("version"):
        raise ValueError(f"{RULE}: as chaves são {sorted(KEYS)}, com version")
    if not isinstance(rule["statements"], list) or not rule["statements"] or any(not isinstance(s, str) for s in rule["statements"]):
        raise ValueError(f"{RULE}: statements é a lista das demonstrações conferidas")
    numbers = [rule[k] for k in ("mirror_tolerance", "factor", "factor_tolerance", "floor", "confirm_tolerance")]
    if any(isinstance(n, bool) or not isinstance(n, (int, float)) for n in numbers):
        raise ValueError(f"{RULE}: mirror_tolerance, factor, factor_tolerance e floor são números")
    if not isinstance(rule["restated_row_decides"], bool):
        raise ValueError(f"{RULE}: restated_row_decides é verdadeiro ou falso")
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


def contradicted(accounts: pl.DataFrame, documents: pl.DataFrame, rule: dict) -> pl.DataFrame:
    """One row per year-to-date row of an ITR (any version) that its own quarter alone and the prior ITR's year to date contradict.

    ``accounts``: canonical_id, document_key, company_id, statement_type, consolidated, account_code, start_date, end_date, exercise_order,
    analytic_value; ``documents``: document_key, document_type, reference_date, filing_date.

    ``desempates``: JSON list of [filing date, verdict, document_key], one per version of the next ITR that has a filing date and both its year
    to date and its quarter alone, by date: ``accumulated_wrong`` when its year to date minus its quarter alone confirms the expected value,
    ``quarter_alone_wrong`` when it confirms the year to date, ``inconclusive`` otherwise."""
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
    prior = (rows.select(*link, pl.col("end_date").alias("fim_anterior"), pl.col("document_key").alias("documento_anterior"), "valor")
             .unique([*link, "fim_anterior", "documento_anterior"], keep="first", maintain_order=True)
             .group_by([*link, "fim_anterior"], maintain_order=True).agg(pl.col("valor").alias("anteriores")))
    # the next ITR, every version with a filing date: its year to date (same start) minus its quarter alone is the year to date of this date
    after = (year.join(alone, on=same).filter(pl.col("entrega").is_not_null())
             .select(*link, pl.col("fim_anterior").alias("end_date"), "entrega", pl.col("document_key").alias("documento_seguinte"),
                     (pl.col("acumulado") - pl.col("isolado")).alias("implicado"))
             .sort("entrega", "documento_seguinte").group_by([*link, "end_date"], maintain_order=True)
             .agg(pl.struct("entrega", "documento_seguinte", "implicado").alias("seguintes")))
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


def company_rows(tables: list, found: pl.DataFrame, rule: dict) -> pl.DataFrame:
    """Every row (any document, any exercise column) of the checked statements of the companies of ``found``, one per canonical_id."""
    companies = found["company_id"].unique().to_list()
    columns = ["canonical_id", "document_key", "company_id", "statement_type", "consolidated", "account_code", "start_date", "end_date", "analytic_value"]
    frames = [pl.scan_parquet(t).filter(pl.col("company_id").is_in(companies) & pl.col("statement_type").is_in(rule["statements"])
                                        & pl.col("analytic_value").is_not_null()).select(columns).collect() for t in tables]
    rows = pl.concat(frames, how="vertical_relaxed") if frames else pl.DataFrame(schema=columns)
    return rows.unique("canonical_id", keep="first", maintain_order=True).sort("canonical_id")


def extend(found: pl.DataFrame, rows: pl.DataFrame, documents: pl.DataFrame, rule: dict) -> pl.DataFrame:
    """``found`` with the other rows of the same windows (``rows``: ``company_rows``):
    - ``mesmo_acumulado`` and ``mesmo_isolado``: JSON lists of the canonical_id of every other row of the window of the year to date, or of the
      quarter alone, in which the contradiction is still there (the comparative column of a later document, another version);
    - with ``restated_row_decides``, ``desempates`` also gets, by the filing date of its document, each row of one of the two windows restated so
      that the contradiction is gone: the year to date within ``confirm_tolerance`` of the expected value (``accumulated_wrong``), or the quarter
      alone that brings the expected value within it of the year to date (``quarter_alone_wrong``). Only documents filed after the ITR count."""
    filed = dict(documents.select("document_key", pl.col("filing_date").cast(pl.String).str.slice(0, 10)).unique("document_key").iter_rows())
    by_window = {}
    for r in rows.with_columns(pl.col("start_date").cast(pl.String).str.slice(0, 10), pl.col("end_date").cast(pl.String).str.slice(0, 10),
                               pl.col("analytic_value").cast(pl.Float64)).iter_rows(named=True):
        by_window.setdefault((r["company_id"], r["consolidated"], r["statement_type"], r["account_code"], r["start_date"], r["end_date"]), []).append(r)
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
            verdicts = sorted({tuple(v) for v in verdicts})
            # two rows filed on one date that disagree prove nothing on that date
            dates = {}
            for v in verdicts:
                dates.setdefault(v[0], set()).add(v[1])
            verdicts = [list(v) if len(dates[v[0]]) == 1 else [v[0], INCONCLUSIVE, v[2]] for v in verdicts]
        out.append({**f, "desempates": json.dumps(verdicts),
                    "mesmo_acumulado": json.dumps(sorted(r["canonical_id"] for r in year if case(r["analytic_value"], f["esperado"], rule))),
                    "mesmo_isolado": json.dumps(sorted(r["canonical_id"] for r in alone
                                                       if case(f["acumulado"], f["acumulado_anterior"] + r["analytic_value"], rule)))})
    return pl.DataFrame(out, schema=COLUMNS)


def guard(found: pl.DataFrame, rule: dict) -> dict:
    """The accepted-quarter key: canonical_id of the contradicted year-to-date row -> its case, its document, the canonical_id of the quarter alone
    that contradicts it and the verdicts of the next ITR by filing date. The version follows the rule and the list."""
    listed = {r["canonical_id"]: {"case": r["caso"], "document_key": r["document_key"], "quarter_alone": r["isolado_canonical_id"],
                                  "verdicts": json.loads(r["desempates"]), "same_year_to_date": json.loads(r["mesmo_acumulado"]),
                                  "same_quarter_alone": json.loads(r["mesmo_isolado"])} for r in found.iter_rows(named=True)}
    digest = hashlib.sha256(json.dumps(listed, sort_keys=True).encode()).hexdigest()[:12]
    return {"version": f"{rule['version']}-{digest}", "rule_version": rule["version"], "contradicted": listed}
