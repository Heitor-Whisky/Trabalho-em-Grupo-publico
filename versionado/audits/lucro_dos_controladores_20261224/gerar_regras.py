"""Gera as regras curadas que passam aos controladores o lucro que a companhia lançou na linha dos sócios minoritários (cartão de 24/12/2026, "Passar para os controladores").

Uso: python versionado/audits/lucro_dos_controladores_20261224/gerar_regras.py [--gravar]

O mecanismo está em LEIA_ME.md. ``linhas.csv`` traz, das tabelas liberadas que o motor lê, o lucro total e as duas partes dele (3.11, 3.11.01 e 3.11.02 do consolidado), o
lucro da demonstração individual e a participação dos minoritários no balanço (2.03.09) de cada documento em que alguma janela tem 3.11.01 zerada e 3.11.02 não. O script
aplica o critério a todas as janelas, sem lista à mão: a que tem a prova é corrigida, e a que o lucro individual desmente sem dar a prova fica vazia, com causa. ``ja_tratadas.csv`` traz as linhas que uma regra do catálogo da v17 ou a correção minoritarios_na_descontinuada_20261224 já alcança: uma segunda regra seria conflito. ``pela_mutacao.csv`` traz as que ficariam vazias
aqui e que a mutação do patrimônio do mesmo documento prova: a correção delas é a de versionado/audits/divisao_do_lucro_20261225.
Sem ``--gravar`` só confere que as regras de regras_curadas.json são as que ele gera.
"""
import csv
import json
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path

PASTA = Path(__file__).resolve().parent
RAIZ = PASTA.parents[2]
REGRAS = RAIZ / "versionado/live/regras_curadas.json"
PREFIXO, PREFIXO_VAZIO = PREFIXOS = ("OWNERS_IN_NCI_LINE_", "OWNERS_ZERO_CONTRADICTED_")
VERSAO = "lucro_dos_controladores_20261224"
SELETORES = ("company_id", "document_id", "filing_version", "statement_type", "account_code", "consolidated", "start_date", "end_date", "currency", "scale", "equity_column",
             "exercise_order", "canonical_id")
TOTAL, CONTROLADORES, MINORITARIOS = "3.11", "3.11.01", "3.11.02"
RAD = "https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={}"
FOLGA = 2000  # reais: as duas demonstrações arredondam em milhares, cada uma por si


def ler(nome):
    with open(PASTA / nome, encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def totais_corrigidos():
    """{canonical_id: (lucro total certo, data da prova)} das linhas 3.11 que outra regra curada corrige: a divisão se decide sobre o total certo."""
    return {r["match"]["canonical_id"]: (Decimal(r["corrected_value"]), r["evidence_available_date"]) for r in json.loads(REGRAS.read_text(encoding="utf8"))["rules"]
            if r["action"] == "correct" and r["match"].get("account_code") == TOTAL}


def classificar(linhas, tratadas, pela_mutacao=frozenset(), totais={}):
    """[(motivo, {conta: linha}, lucro individual)] de cada janela com 3.11.01 zerada e o lucro inteiro em 3.11.02. ``provada`` é corrigida; ``desmentida`` fica vazia: a
    parte dos controladores não é zero, porque a demonstração individual, que é a deles, traz lucro ou prejuízo, mas o documento não prova o número."""
    documento = lambda r: (r["document_id"], r["filing_version"])
    janela = lambda r: (*documento(r), r["start_date"], r["end_date"])
    valor = lambda r: Decimal(r["analytic_value"])
    consolidado, individual, balanco = {}, {}, {}
    for r in linhas:
        if r["statement_type"] == "BPP":
            balanco.setdefault(documento(r), []).append(valor(r))
        elif r["consolidated"] == "True":
            if consolidado.setdefault(janela(r), {}).setdefault(r["account_code"], r) is not r:
                raise SystemExit(f"{janela(r)}: a conta {r['account_code']} aparece duas vezes")
        else:
            individual[janela(r)] = valor(r)
    saida = []
    for chave, contas in sorted(consolidado.items()):
        if set(contas) != {TOTAL, CONTROLADORES, MINORITARIOS} or valor(contas[CONTROLADORES]) != 0 or valor(contas[MINORITARIOS]) == 0:
            continue
        total, deles = totais.get(contas[TOTAL]["canonical_id"], (valor(contas[TOTAL]),))[0], individual.get(chave)
        sem_minoritarios = bool(balanco.get(chave[:2])) and not any(balanco[chave[:2]])
        if valor(contas[MINORITARIOS]) != total:
            motivo = "3.11.02 não é o total"  # os controles já veem a divergência e deixam vazio
        elif any(r["canonical_id"] in tratadas for r in contas.values()):
            motivo = "o catálogo da v17 já tem regra na linha"
        elif sem_minoritarios and deles is not None and abs(deles - total) <= FOLGA:
            motivo = "provada"
        elif any(r["canonical_id"] in pela_mutacao for r in contas.values()):
            motivo = "a mutação do patrimônio prova a divisão"
        elif deles:
            motivo = "desmentida"
        else:
            motivo = "o lucro individual é zero"
        saida.append((motivo, contas, deles))
    return saida


def janelas():
    return classificar(ler("linhas.csv"), *({r["canonical_id"] for r in ler(nome)} for nome in ("ja_tratadas.csv", "pela_mutacao.csv")), totais_corrigidos())


def regras():
    saida, totais = [], totais_corrigidos()
    for motivo, contas, individual in janelas():
        if motivo not in ("provada", "desmentida"):
            continue
        total, prova = totais.get(contas[TOTAL]["canonical_id"], (Decimal(contas[TOTAL]["analytic_value"]), ""))
        for conta, novo in ((CONTROLADORES, total), (MINORITARIOS, Decimal(0))):
            r = contas[conta]
            match = {k: r[k] or None for k in SELETORES} | {"filing_version": int(r["filing_version"]), "consolidated": True}
            onde = f"DRE consolidada, {r['start_date']} a {r['end_date']}: 3.11.01 zerada e o lucro inteiro (R$ {total / 1000:.0f} mil) em 3.11.02."
            if motivo == "provada":
                acao = {"action": "correct", "corrected_value": f"{novo:.0f}", "reason": "owners_profit_filed_as_non_controlling", "category": "documentary_attribution_review"}
                onde += f" Prova, no mesmo documento: 2.03.09 zerada em todas as datas do balanço e lucro da demonstração individual de R$ {individual / 1000:.0f} mil."
            else:
                acao = {"action": "restrict", "reason": "zero_owners_profit_contradicted_by_individual_statement", "category": "documentary_contradiction"}
                onde += f" A demonstração individual do mesmo documento traz R$ {individual / 1000:.0f} mil, então a parte dos controladores não é zero; o documento não prova a divisão. Fica vazio."
            saida.append({"rule_id": f"{PREFIXO if motivo == 'provada' else PREFIXO_VAZIO}{r['document_id']}_{r['canonical_id'][:18]}", "match": match, **acao, "review_status": "approved",
                          "expected_normalized_value": f"{Decimal(r['analytic_value']):.0f}", "source_url": RAD.format(r["document_id"]), "source_sha256": r["source_sha256"],
                          "source_location": f"{onde} Regra {VERSAO}", "evidence_available_date": max(r["filing_date"], prova), "review_date": "2026-12-24"})
    return saida


def main(gravar):
    novas = regras()
    catalogo = json.loads(REGRAS.read_text(encoding="utf8"))
    antigas = [r for r in catalogo["rules"] if not r["rule_id"].startswith(PREFIXOS)]
    comuns = {r["match"]["canonical_id"] for r in antigas} & {r["canonical_id"] for m, contas, _ in janelas() if m in ("provada", "desmentida") for r in contas.values() if r["account_code"] != TOTAL}
    if comuns:
        raise SystemExit(f"outra regra curada já alcança {len(comuns)} linhas destas janelas: {sorted(comuns)[:3]}")
    if gravar:
        REGRAS.write_text(json.dumps(catalogo | {"rules": antigas + novas}, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    elif [r for r in catalogo["rules"] if r["rule_id"].startswith(PREFIXOS)] != novas:
        raise SystemExit("regras_curadas.json não tem as regras que este script gera")
    print(len(novas), "regras em", len({r["match"]["document_id"] for r in novas}), "documentos de", len({r["match"]["company_id"] for r in novas}), "companhias")
    print(dict(Counter(m for m, _, _ in janelas())))


if __name__ == "__main__":
    main("--gravar" in sys.argv[1:])
