"""Gera as regras curadas da depreciação que a demonstração do valor adicionado traz zerada, quando o total das retenções do mesmo quadro desmente o zero.

Uso: python versionado/audits/depreciacao_zerada_20261225/gerar_regras.py [--gravar]

O mecanismo está em LEIA_ME.md. ``linhas.csv`` traz o total das retenções (7.04), a depreciação (7.04.01) e as outras retenções das janelas em que o total tem valor e a depreciação é zero,
das tabelas que o motor lê; ``provas.csv``, as linhas de depreciação que confirmam o valor: do fluxo de caixa, de outro documento ou da outra demonstração. Sem ``--gravar`` só confere que as
regras de regras_curadas.json são as que ele gera.
"""
import csv
import json
import re
import sys
from decimal import Decimal
from pathlib import Path

PASTA = Path(__file__).resolve().parent
RAIZ = PASTA.parents[2]
REGRAS = RAIZ / "versionado/live/regras_curadas.json"
PREFIXO = "DVA_DEPRECIATION_ZEROED_"
VERSAO = "depreciacao_zerada_20261225"
SELETORES = ("company_id", "document_id", "filing_version", "statement_type", "account_code", "consolidated", "start_date", "end_date", "currency", "scale", "equity_column",
             "exercise_order", "canonical_id")
RAD = "https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={}"
FOLGA, CORTE = Decimal(2000), Decimal("0.01")  # reais; e o corte de 1% das outras correções
TOTAL, DEPRECIACAO = "7.04", "7.04.01"
NOME = re.compile(r"depre|amo[rs]ti|exaust|mais.valia", re.IGNORECASE)  # "Amostização" está assim em dois documentos da 019313


def ler(nome):
    with open(PASTA / nome, encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def mil(valor):
    return f"R$ {valor / 1000:.0f} mil"


def confirma(total, provas):
    """A prova entregue primeiro cujas linhas de depreciação somam o valor: (data, texto); None se nenhuma soma."""
    grupos = {}
    for p in provas:
        grupos.setdefault((p["entregue"], p["prova"]), []).append(p)
    for (entregue, _), linhas in sorted(grupos.items()):
        soma = abs(sum(Decimal(p["valor"]) for p in linhas))
        if abs(soma - abs(total)) <= max(FOLGA if abs(total) >= 5 * FOLGA else FOLGA / 2, abs(total) * CORTE):
            demonstracao = "consolidada" if linhas[0]["consolidado"] == "True" else "individual"
            contas = " mais ".join(f"{p['conta']} ({p['nome']})" for p in linhas)
            quadro = "valor adicionado" if linhas[0]["quadro"] == "DVA" else "fluxo de caixa"
            return entregue, f"o {quadro} da demonstração {demonstracao} do documento {linhas[0]['documento']}, de {linhas[0]['entregue']}, traz {mil(soma)} na {contas}"
    return None


def corrigir(janela, provas):
    """(ação, valor, texto, data) da linha 7.04.01; None quando o zero não é desmentido."""
    zero, total = janela[DEPRECIACAO], Decimal(janela[TOTAL]["analytic_value"])
    if Decimal(zero["analytic_value"]) != 0 or total == 0:
        raise SystemExit(f"{zero['document_id']}, {zero['start_date']} a {zero['end_date']}: a depreciação não é zero, ou o total é")
    outras = {c: r for c, r in janela.items() if c not in (TOTAL, DEPRECIACAO) and Decimal(r["analytic_value"]) != 0}
    com_nome = [r for c, r in outras.items() if c.count(".") == 3 and NOME.search(r["account_name"])]
    valor = sum(Decimal(r["analytic_value"]) for r in com_nome) if com_nome else total
    abre = f"a depreciação (7.04.01) vem zerada, e o total das retenções (7.04) do mesmo quadro é {mil(total)}"
    if com_nome:
        abre += f", com {mil(valor)} na " + " mais ".join(f"{r['account_code']} ({r['account_name']})" for r in com_nome)
    desmentido = bool(com_nome) or not outras  # o próprio quadro desmente o zero, já na entrega
    prova = confirma(valor, provas)
    if prova and (prova[0] <= zero["filing_date"] or not desmentido):  # nas despesas do valor adicionado a depreciação é negativa
        return "correct", -abs(valor), f"{abre}. Confirma que o valor é depreciação: {prova[1]}", max(prova[0], zero["filing_date"])
    if not desmentido:
        return None  # outra retenção, sem nome de depreciação, explica o total
    if prova:
        fim = f"A prova só chegou depois: {prova[1]}. A conta fica vazia, e o valor certo está na linha do documento posterior"
    elif com_nome:
        fim = "Nenhuma demonstração confirma quanto disso entra na depreciação: a conta fica vazia"
    else:
        fim = "Nenhuma outra retenção tem valor, e nenhuma demonstração confirma quanto dele é depreciação: a conta fica vazia"
    return "restrict", None, f"{abre}. {fim}", zero["filing_date"]


def regras():
    janelas, provas, saida = {}, {}, []
    for r in ler("linhas.csv"):
        janelas.setdefault((r["document_id"], r["consolidated"], r["start_date"], r["end_date"]), {})[r["account_code"]] = r
    for p in ler("provas.csv"):
        provas.setdefault(p["canonical_id"], []).append(p)
    curadas = {r["match"]["canonical_id"] for r in json.loads(REGRAS.read_text(encoding="utf8"))["rules"] if not r["rule_id"].startswith(PREFIXO)}
    for janela in janelas.values():
        r = janela[DEPRECIACAO]
        feita = corrigir(janela, provas.get(r["canonical_id"], []))
        if feita is None:
            continue
        acao, certo, texto, data = feita
        regra = {"rule_id": f"{PREFIXO}{r['document_id']}_{r['canonical_id'][:18]}",
                 "match": {k: r[k] or None for k in SELETORES} | {"filing_version": int(r["filing_version"]), "consolidated": r["consolidated"] == "True"}, "action": acao}
        if acao == "correct":
            regra["corrected_value"] = f"{certo:f}"
        saida.append(regra | {"review_status": "approved", "reason": "depreciation_zero_contradicted_by_retentions_total", "category": "documentary_statement_review",
                              "expected_normalized_value": r["analytic_value"], "source_url": RAD.format(r["document_id"]), "source_sha256": r["source_sha256"],
                              "source_location": f"DVA, {r['start_date']} a {r['end_date']}: {texto}. Regra {VERSAO}", "evidence_available_date": data, "review_date": "2026-12-25"})
    if len({r["match"]["canonical_id"] for r in saida} - curadas) != len(saida):
        raise SystemExit("uma linha já tem regra curada")
    return saida


def main(gravar):
    novas = regras()
    catalogo = json.loads(REGRAS.read_text(encoding="utf8"))
    if gravar:
        outras = [r for r in catalogo["rules"] if not r["rule_id"].startswith(PREFIXO)]
        REGRAS.write_text(json.dumps(catalogo | {"rules": outras + novas}, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    elif [r for r in catalogo["rules"] if r["rule_id"].startswith(PREFIXO)] != novas:
        raise SystemExit("regras_curadas.json não tem as regras que este script gera")
    print(len(novas), "regras em", len({r["match"]["document_id"] for r in novas}), "documentos")


if __name__ == "__main__":
    main("--gravar" in sys.argv[1:])
