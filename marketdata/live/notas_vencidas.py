"""Aviso de nota explicativa vencida: a conta que o motor só soma com a nota lida, num balanço posterior à última leitura.

O mecanismo, em português simples: algumas companhias lançam dívida em "Outras obrigações" (recebível vendido em que ela ainda responde pelo pagamento), e outras deixam fora
do caixa aplicações que a nota explicativa diz serem equivalentes de caixa. O nome da conta não prova nenhuma das duas coisas; quem prova é a nota, lida documento por
documento. Por isso cada leitura no dicionário (``debt_by_note`` e ``cash_from_cash_flow``) vale só entre duas datas, e depois da última o motor volta a ler só a conta
padronizada: a dívida, ou o caixa, cai de um trimestre para o outro sem que nada na companhia tenha mudado, e nada acusava.

Este módulo só avisa. Ele lista as linhas dos balanços da safra em que a companhia tem leitura, a última já venceu e a conta continua lá:
- dívida: a mesma conta (o nome que a leitura gravou), com saldo positivo, nos lugares do passivo em que o motor a procura;
- caixa: a conta ainda é a do motor (``balance_evidence.cash_from_cash_flow``): o saldo final do fluxo de caixa passa do caixa do balanço, e a diferença são as aplicações
  financeiras (1.01.02) ou até três contas delas. Só falta a nota.

O balanço que a leitura já olhou e respondeu outra coisa (``ainda_responde`` diferente de ``sim``) não é avisado: ``readings`` dá a data da última resposta de cada companhia.
"""
import csv
import json
import re
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import Optional

import polars as pl

from marketdata.analytics.balance_evidence import CASH, CASH_FLOW, FINAL_BALANCE, NOTE, NOTE_PARENTS, _outermost, _plain, cash_from_cash_flow, enabled, from_cash_flow
from marketdata.analytics.knowledge_quarters import Cell
from marketdata.utils.insumos import insumo

DICTIONARY = Path("versionado/live/dicionario_rodada6.json")
READINGS = Path(insumo("leituras_divida_pela_nota"))
CASH_LINE, CURRENT = "1.01.01", "ÚLTIMO"
DOCUMENT = ["company_id", "document_id", "filing_version", "consolidated", "end_date"]
SCHEMA = {"chave": pl.String, "company_id": pl.String, "document_id": pl.String, "filing_version": pl.Int64, "consolidated": pl.Boolean, "end_date": pl.String, "filing_date": pl.String,
          "lida_ate": pl.String, "conta": pl.String, "nome": pl.String, "valor": pl.Float64, "leitura": pl.String}


def load(root: Path, path: Optional[Path] = None) -> dict:
    return json.loads((Path(root) / (path or DICTIONARY)).read_text("utf8"))


def readings(root: Path) -> dict:
    """{(chave, companhia): data do último balanço cuja nota foi lida, qualquer que seja a resposta}."""
    path, out = Path(root) / READINGS, {}
    with open(path, encoding="utf8", newline="") as f:
        for r in csv.DictReader(f):
            key = (NOTE, r["company_id"])
            out[key] = max(out.get(key, ""), r["reference_date"])
    return out


def balance_rows() -> pl.Expr:
    """As linhas que o aviso lê."""
    quadro, conta = pl.col("statement_type"), pl.col("account_code")
    return ((quadro == "BPP") & conta.str.contains(r"^2\.0[12]\.") | (quadro == "BPA") & ((conta == CASH_LINE) | conta.str.contains(r"^1\.01\.02(\.|$)")) | quadro.is_in(list(CASH_FLOW)) & (conta == FINAL_BALANCE))


def _cash_if_read(company: str, end: str, lines: list, dictionary: dict) -> Optional[tuple]:
    """(linha do saldo final, diferença) quando o motor trocaria o caixa deste balanço se a nota estivesse lida; None se não trocaria."""
    rows = {r["canonical_id"]: r | {"document_key": "", "analytic_value": Decimal(str(r["analytic_value"]))} for r in lines if r["statement_type"] != "BPP" and r["analytic_value"] is not None}
    cash = next((r for r in rows.values() if r["account_code"] == CASH_LINE), None)
    if cash is None:
        return None
    policy = dictionary[CASH] | {"notes": [{"company_id": company, "start": end, "end": end, "source": "a ler"}]}
    before = Cell(cash["analytic_value"], origins={cash["canonical_id"]})
    after = cash_from_cash_flow(SimpleNamespace(observation={"company_id": company}, history_by_origin=rows), before, policy, end, dictionary["restricted_cash_words"])
    if not from_cash_flow(after):
        return None
    return next(r for r in lines if r["account_code"] == FINAL_BALANCE), float(after.value - before.value)


def expired(paths: list, dictionary: dict, read: Optional[dict] = None) -> pl.DataFrame:
    """Uma linha por conta e balanço sem leitura vigente. ``paths``: parquets de linhas liberadas; ``read``: ``readings``."""
    last, names = {}, {}
    for key in (NOTE, CASH):
        for n in (dictionary[key].get("notes") or []) if enabled(dictionary, key) else []:
            k = (key, n["company_id"])
            last[k] = max(last.get(k, (read or {}).get(k, "")), n["end"])
            names.setdefault(k, set()).add(n.get("name", ""))
    companies = sorted({c for _, c in last})
    parts = [pl.scan_parquet(p).filter(balance_rows() & pl.col("company_id").is_in(companies) & (pl.col("exercise_order") == CURRENT))
             .select(*DOCUMENT, "canonical_id", "filing_date", "statement_type", "account_code", "account_name", "analytic_value")
             .with_columns(pl.col("document_id").cast(pl.String), pl.col("filing_version").cast(pl.Int64), pl.col("analytic_value").cast(pl.Float64),
                           *[pl.col(c).cast(pl.String).str.slice(0, 10) for c in ("end_date", "filing_date")]).collect() for p in paths]
    out = []
    if parts and (rows := pl.concat(parts, how="vertical_relaxed").unique("canonical_id")).height:
        for (company, document, version, consolidated, end), part in rows.partition_by(DOCUMENT, as_dict=True).items():
            lines = part.sort("account_code", "canonical_id").to_dicts()
            shown = []
            if end > last.get((NOTE, company), "9999"):
                found = [r for r in lines if r["statement_type"] == "BPP" and (r["analytic_value"] or 0) > 0 and r["account_code"].startswith(tuple(NOTE_PARENTS[r["account_code"][:4]]))
                         and any(re.search(n, _plain(r["account_name"])) for n in names[NOTE, company])]
                shown += [(NOTE, r, r["analytic_value"], "ler a nota deste balanço: a companhia ainda responde pelo recebível vendido, ou a obrigação paga juros?") for r in _outermost(found)]
            if end > last.get((CASH, company), "9999"):
                if found := _cash_if_read(company, end, lines, dictionary):
                    shown.append((CASH, *found, "ler a nota deste balanço: ela chama as aplicações financeiras de equivalentes de caixa?"))
            out += [{"chave": key, "company_id": company, "document_id": document, "filing_version": version, "consolidated": consolidated, "end_date": end, "filing_date": r["filing_date"],
                     "lida_ate": last[key, company], "conta": r["account_code"], "nome": r["account_name"], "valor": value, "leitura": question} for key, r, value, question in shown]
    return pl.DataFrame(out, schema=SCHEMA, orient="row").sort("chave", "company_id", "end_date", "document_id", "consolidated", "conta")


__all__ = ["balance_rows", "expired", "load", "readings"]
