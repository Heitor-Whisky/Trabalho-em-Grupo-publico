"""Gera as regras da depreciação (7.04.01) que a demonstração do valor adicionado traz positiva, ou zerada junto com o total das retenções.

O mecanismo e o critério estão em LEIA_ME.md. ``linhas.csv`` traz as contas do valor adicionado e ``provas.csv``, as linhas da mesma janela que dizem quanto é a depreciação; buscar.py faz os dois.
Sem argumento, confere que regras_curadas.json tem as regras que este script gera; com ``--gravar``, grava."""
import csv
import json
from collections import defaultdict
from decimal import Decimal
from pathlib import Path
import re
import sys

AQUI = Path(__file__).resolve().parent
REGRAS = AQUI.parents[1] / "live" / "regras_curadas.json"
SINAL, OMITIDA = "DVA_DEPRECIATION_SIGN_", "DVA_DEPRECIATION_OMITTED_"
VERSAO = AQUI.name
RAD = "https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={}"
SELETORES = ("company_id", "document_id", "filing_version", "statement_type", "account_code", "consolidated", "start_date", "end_date", "currency", "scale", "equity_column", "exercise_order", "canonical_id")
NOME = re.compile(r"depre|amo[rs]ti|exaust|mais.valia", re.IGNORECASE)
FOLGA, CORTE = Decimal(2000), Decimal("0.01")  # as mesmas da depreciação zerada
MINIMO_DO_CUSTO = Decimal(100_000)  # abaixo disso, um custo igual à depreciação pode ser coincidência


def ler(nome):
    with (AQUI / nome).open(encoding="utf8", newline="") as arquivo:
        return list(csv.DictReader(arquivo))


def mil(valor):
    return f"R$ {valor / 1000:.0f} mil"


def igual(a, b):
    a, b = abs(a), abs(b)
    return abs(a - b) <= max(FOLGA if b >= 5 * FOLGA else FOLGA / 2, b * CORTE)


def descrever(p):
    quadro = "valor adicionado" if p["quadro"] == "DVA" else "fluxo de caixa"
    return f"o {quadro} do documento {p['documento']}, de {p['entregue']}, traz {mil(abs(Decimal(p['valor'])))} na {p['conta']} ({p['nome']})"


def do_fluxo(provas):
    """[(entregue, valor, texto)]: em cada documento, a soma das linhas de depreciação do fluxo de caixa, e cada uma delas."""
    grupos = defaultdict(list)
    for p in provas:
        if p["quadro"] != "DVA":
            grupos[p["entregue"], p["documento"]].append(p)
    saida = []
    for (entregue, _), linhas in sorted(grupos.items()):
        saida.append((entregue, abs(sum(Decimal(p["valor"]) for p in linhas)), " mais ".join(descrever(p) for p in linhas)))
        saida += [(entregue, abs(Decimal(p["valor"])), descrever(p)) for p in linhas] if len(linhas) > 1 else []
    return saida


def corrigir_sinal(linha, provas):
    """A depreciação reduz o valor adicionado: positiva, está com o sinal trocado se outra linha confirma quanto é; se nenhuma confirma até a entrega, a conta fica vazia."""
    valor = Decimal(linha["analytic_value"])
    candidatas = do_fluxo(provas) + [(p["entregue"], abs(Decimal(p["valor"])), descrever(p)) for p in provas if p["quadro"] == "DVA" and p["conta"] == "7.04.01"]
    abre = f"a depreciação (7.04.01) vem positiva, {mil(valor)}, e nesse quadro ela é uma redução"
    prova = next((t for entregue, v, t in sorted(candidatas) if entregue <= linha["filing_date"] and igual(v, valor)), None)
    if prova:
        return "correct", -valor, f"{abre}. O sinal está trocado: {prova}"
    return "restrict", None, f"{abre}. Nenhuma linha entregue até a data do documento confirma esse valor: a conta fica vazia"


def corrigir_omitida(janela, provas):
    """O total das retenções e a depreciação são zero, e o fluxo de caixa do mesmo documento traz depreciação. None quando nada diz que ela devia estar aqui."""
    linha = janela["7.04.01"]
    entrega = linha["filing_date"]
    proprias = [f for f in do_fluxo([p for p in provas if p["documento"] == linha["document_id"]]) if f[1] > FOLGA / 2]
    abre = "o total das retenções (7.04) e a depreciação (7.04.01) vêm zerados"
    outras = sorted((p for p in provas if p["quadro"] == "DVA" and p["conta"] == "7.04.01"), key=lambda p: p["entregue"])
    custos = sorted((p for p in provas if p["quadro"] == "DVA" and p["conta"].startswith("7.02")), key=lambda p: p["conta"])
    for _, valor, texto in proprias:
        for p in outras:
            if igual(Decimal(p["valor"]), valor):
                return "correct", Decimal(p["valor"]), f"{abre}, mas {texto}, e {descrever(p)}", max(entrega, p["entregue"])
        for p in custos:
            if valor >= MINIMO_DO_CUSTO and abs(abs(Decimal(p["valor"])) - valor) <= FOLGA / 2:
                return "correct", -valor, f"{abre}, mas {texto}, e esse mesmo valor está entre os insumos do valor adicionado, na {p['conta']} ({p['nome']}): a depreciação foi lançada como custo", entrega
    em_branco = all(Decimal(janela[c]["analytic_value"] or 0) == 0 for c in ("7.03", "7.05") if c in janela)
    if em_branco and proprias:
        return "restrict", None, f"o quadro inteiro do valor adicionado vem em branco, mas {proprias[0][2]}. O zero da depreciação (7.04.01) é falta de preenchimento: a conta fica vazia", entrega
    return None


def regras(ocupadas):
    janelas, provas, saida = defaultdict(dict), defaultdict(list), []
    for r in ler("linhas.csv"):
        janelas[r["document_id"], r["consolidated"], r["start_date"], r["end_date"]][r["account_code"]] = r
    for p in ler("provas.csv"):
        provas[p["canonical_id"]].append(p)
    for janela in janelas.values():
        r = janela["7.04.01"]
        if r["canonical_id"] in ocupadas:
            continue
        if Decimal(r["analytic_value"]) > 0:
            prefixo, razao, feita = SINAL, "depreciation_sign_contradicted", (*corrigir_sinal(r, provas[r["canonical_id"]]), r["filing_date"])
        else:
            prefixo, razao, feita = OMITIDA, "depreciation_omitted_from_value_added", corrigir_omitida(janela, provas[r["canonical_id"]])
        if not feita:
            continue
        acao, certo, texto, data = feita
        saida.append({"rule_id": f"{prefixo}{r['document_id']}_{r['canonical_id'][:18]}",
                      "match": {k: r[k] or None for k in SELETORES} | {"filing_version": int(r["filing_version"]), "consolidated": r["consolidated"] == "True"}, "action": acao,
                      **({} if certo is None else {"corrected_value": f"{certo:f}"}), "review_status": "approved", "reason": razao, "category": "documentary_statement_review",
                      "expected_normalized_value": r["analytic_value"], "source_url": RAD.format(r["document_id"]), "source_sha256": r["source_sha256"],
                      "source_location": f"DVA, {r['start_date']} a {r['end_date']}: {texto}. Regra {VERSAO}", "evidence_available_date": data, "review_date": "2026-12-25"})
    return saida


def main(gravar):
    catalogo = json.loads(REGRAS.read_text(encoding="utf8"))
    outras = [r for r in catalogo["rules"] if not r["rule_id"].startswith((SINAL, OMITIDA))]
    novas = regras({r["match"].get("canonical_id") for r in outras})
    if gravar:
        REGRAS.write_text(json.dumps(catalogo | {"rules": outras + novas}, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    elif [r for r in catalogo["rules"] if r["rule_id"].startswith((SINAL, OMITIDA))] != novas:
        raise SystemExit("regras_curadas.json não tem as regras que este script gera")
    print(len(novas), "regras em", len({r["match"]["document_id"] for r in novas}), "documentos")


if __name__ == "__main__":
    main("--gravar" in sys.argv[1:])
