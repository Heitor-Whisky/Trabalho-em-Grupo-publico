"""Acumulado do ITR contraditado pelo próprio documento (conferência de 09/12/2026 nos arquivos da CVM; 004448 no ITR do 2T25).

O ITR traz, para cada conta da DRE, o trimestre isolado e o acumulado do ano. O acumulado tem de ser o acumulado do ITR anterior mais o trimestre
isolado. Em alguns documentos o acumulado vem com o sinal trocado (004448, 2T25 consolidado: lucro de seis meses +1.937.029 mil, com o primeiro
trimestre em -1.106.905 mil e o segundo em -861.663 mil) ou em outra escala (mil vezes maior ou menor). A rota do motor que usa o acumulado
(anual anterior + acumulado corrente - acumulado do ano anterior) herda o erro.

Decisão do pesquisador de 09/12/2026 (cartão "Barrar sinal trocado e fator 1.000"), igual para todas as companhias: o acumulado com sinal
contrário ou cerca de mil vezes diferente do acumulado anterior mais o trimestre isolado do próprio documento não vale como rota; vale a soma
dos trimestres. Nas demais diferenças segue a regra de preferir o acumulado. As constantes ficam em data/live/acumulado_contraditado.json:

- ``statements``: as demonstrações conferidas (a DRE: é a única em que o ITR traz o trimestre isolado ao lado do acumulado);
- ``mirror_tolerance``: sinal trocado quando acumulado + esperado fica dentro dessa fração do esperado;
- ``factor`` e ``factor_tolerance``: outra escala quando acumulado / esperado fica dentro dessa fração de ``factor`` ou de 1 / ``factor``;
- ``floor``: a diferença entre o acumulado e o esperado tem de passar desse valor (R$), para não pegar conta pequena.

O esperado usa o acumulado de cada versão do ITR anterior: a linha só entra quando todas as versões dele dão o mesmo caso (uma versão do ITR
anterior que reconcilia o acumulado livra a linha). A lista vai para a chave ``accumulated_contradiction_guard`` dos trimestres aceitos
(marketdata/services/accepted_quarters.py), pelo ``canonical_id`` da linha do acumulado.

Limites: o primeiro trimestre não tem acumulado anterior; a regra não diz qual dos dois números está errado (se o errado for o trimestre isolado,
a soma dos trimestres também herda o erro: cada caso listado deve ser lido no documento); o DFC do ITR só traz o acumulado e fica fora.
"""
import hashlib
import json
from pathlib import Path
from typing import Optional

import polars as pl

RULE = Path("data/live/acumulado_contraditado.json")
KEYS = {"version", "decisao", "statements", "mirror_tolerance", "factor", "factor_tolerance", "floor"}
MIRROR, FACTOR = "sinal_trocado", "outra_escala"
COLUMNS = {"canonical_id": pl.String, "document_key": pl.String, "company_id": pl.String, "consolidated": pl.Boolean, "statement_type": pl.String,
           "account_code": pl.String, "start_date": pl.String, "end_date": pl.String, "acumulado": pl.Float64, "isolado": pl.Float64,
           "acumulado_anterior": pl.Float64, "versoes_do_anterior": pl.Int64, "esperado": pl.Float64, "razao": pl.Float64, "caso": pl.String}


def validate(rule: dict) -> dict:
    if set(rule) != KEYS or not rule.get("version"):
        raise ValueError(f"{RULE}: as chaves são {sorted(KEYS)}, com version")
    if not isinstance(rule["statements"], list) or not rule["statements"] or any(not isinstance(s, str) for s in rule["statements"]):
        raise ValueError(f"{RULE}: statements é a lista das demonstrações conferidas")
    numbers = [rule[k] for k in ("mirror_tolerance", "factor", "factor_tolerance", "floor")]
    if any(isinstance(n, bool) or not isinstance(n, (int, float)) for n in numbers):
        raise ValueError(f"{RULE}: mirror_tolerance, factor, factor_tolerance e floor são números")
    if not 0 < rule["mirror_tolerance"] < 0.5 or not 0 < rule["factor_tolerance"] < 0.5 or rule["factor"] <= 1 or rule["floor"] < 0:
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
    analytic_value; ``documents``: document_key, document_type, reference_date."""
    docs = (documents.filter(pl.col("document_type") == "ITR").select("document_key", pl.col("reference_date").cast(pl.String).str.slice(0, 10).alias("ref"))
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
             .select(*same, pl.col("valor").alias("isolado")))
    year = rows.filter(pl.col("start_date") < pl.col("inicio_trimestre")).rename({"valor": "acumulado"})
    link = ["company_id", "consolidated", "statement_type", "account_code", "start_date"]
    prior = (rows.select(*link, pl.col("end_date").alias("fim_anterior"), pl.col("document_key").alias("documento_anterior"), "valor")
             .unique([*link, "fim_anterior", "documento_anterior"], keep="first", maintain_order=True)
             .group_by([*link, "fim_anterior"], maintain_order=True).agg(pl.col("valor").alias("anteriores")))
    out = []
    for r in year.join(alone, on=same).join(prior, on=[*link, "fim_anterior"]).iter_rows(named=True):
        cases = {case(r["acumulado"], before + r["isolado"], rule) for before in r["anteriores"]}
        if len(cases) != 1 or None in cases:
            continue  # a version of the prior ITR reconciles the year to date, or the versions disagree on what is wrong
        before = r["anteriores"][0]
        out.append({**{k: r[k] for k in COLUMNS if k in r}, "acumulado_anterior": before, "versoes_do_anterior": len(r["anteriores"]),
                    "esperado": before + r["isolado"], "razao": r["acumulado"] / (before + r["isolado"]), "caso": cases.pop()})
    return pl.DataFrame(out, schema=COLUMNS).sort("document_key", "consolidated", "statement_type", "account_code", "canonical_id")


def guard(found: pl.DataFrame, rule: dict) -> dict:
    """The accepted-quarter key: canonical_id of the contradicted year-to-date row -> its case and document. The version follows the rule and the list."""
    listed = {r["canonical_id"]: {"case": r["caso"], "document_key": r["document_key"]} for r in found.iter_rows(named=True)}
    digest = hashlib.sha256(json.dumps(listed, sort_keys=True).encode()).hexdigest()[:12]
    return {"version": f"{rule['version']}-{digest}", "rule_version": rule["version"], "contradicted": listed}
