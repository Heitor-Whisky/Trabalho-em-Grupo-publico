"""Obra de concessão em ativo contratual contada no capex (decisão do pesquisador de 09/12/2026, cartão M: "Contar como capex, com marca").

A concessionária que constrói a rede da concessão lança a obra em curso, desde o CPC 47, como ativo de contrato (ou ativo contratual), e a saída
de caixa aparece na DFC numa linha de investimento com esse nome. O motor só contava imobilizado e intangível, e o capex dela ficava zero ou
quase zero. A regra, o mecanismo e o que fica fora (linha mista, transmissão, o que não é concessão, entrada de caixa) estão em
marketdata/analytics/concession_works.py, que é quem classifica o nome da linha e soma a obra.

Este módulo guarda a regra em versionado/live/capex_obra_concessao.json e a leva ao dicionário da rodada:

- ``statements`` e ``prefix``: onde a linha é lida (as duas DFC, atividades de investimento);
- ``pattern``: o nome fala de ativo de contrato ou contratual; ``not_contract_pattern``: nomes parecidos que não são ativo de contrato;
- ``inflow_pattern``: o nome fala de entrada de caixa;
- ``mixed_pattern``: o nome junta o ativo contratual com intangível, imobilizado ou ativo financeiro/indenizável (linha mista);
- ``transmission_pattern``: o nome fala de transmissão (o ativo contratual da transmissora é recebível);
- ``not_concession_pattern``: ativo de contrato que não é de concessão (direito de uso).

Os padrões são expressões regulares sobre o nome sem acento e em minúsculas. O preparo (marketdata/live/update.py) grava uma cópia do
dicionário do estágio corrente com a chave ``capex_concession_works`` e versão própria: é mudança igual para todas as companhias, então só vale
na rodada inteira. As linhas que a regra lê já estão nas contas candidatas da v17: o padrão da ausência do capex ampliado (v10d) traz toda linha
6.02 com "contrat" no nome.
"""
import json
import re
from pathlib import Path
from typing import Optional

from marketdata.analytics import concession_works

RULE = Path("versionado/live/capex_obra_concessao.json")
KEYS = {"version", "decisao", "statements", "prefix", *concession_works.PATTERNS}


def validate(rule: dict) -> dict:
    if set(rule) != KEYS or not rule.get("version") or not rule.get("decisao"):
        raise ValueError(f"{RULE}: as chaves são {sorted(KEYS)}, com version e decisao")
    if not isinstance(rule["statements"], list) or not rule["statements"] or any(not isinstance(s, str) for s in rule["statements"]):
        raise ValueError(f"{RULE}: statements é a lista das demonstrações lidas")
    if not isinstance(rule["prefix"], str) or not rule["prefix"]:
        raise ValueError(f"{RULE}: prefix é o começo do código das linhas lidas")
    for key in concession_works.PATTERNS:
        if not isinstance(rule[key], str) or not rule[key]:
            raise ValueError(f"{RULE}: {key} é uma expressão regular não vazia")
        try:
            re.compile(rule[key])
        except re.error as error:
            raise ValueError(f"{RULE}: {key} não é uma expressão regular válida: {error}") from None
    return rule


def settings(root) -> Optional[dict]:
    """The rule, checked; None when the file does not exist."""
    path = Path(root) / RULE
    return validate(json.loads(path.read_text("utf8"))) if path.exists() else None


def policy(rule: dict) -> dict:
    """The dictionary key ``capex_concession_works`` of a checked rule."""
    return {"enabled": True, "version": rule["version"], "hypothesis": concession_works.HYPOTHESIS, "source": rule["decisao"],
            **{k: rule[k] for k in ("statements", "prefix", *concession_works.PATTERNS)}}


def with_rule(dictionary: dict, rule: dict) -> dict:
    """A copy of ``dictionary`` with the key of the rule and a version of its own (the old version plus the rule's)."""
    if dictionary.get(concession_works.KEY) not in (None, policy(rule)):
        raise ValueError(f"o dicionário já traz {concession_works.KEY} diferente de {RULE}")
    return {**dictionary, "version": f"{dictionary['version']}-{rule['version']}", concession_works.KEY: policy(rule)}
