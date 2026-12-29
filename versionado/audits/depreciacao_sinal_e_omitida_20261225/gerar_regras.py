"""Gera as regras da depreciação (7.04.01) que a demonstração do valor adicionado traz positiva, ou zerada junto com o total das retenções.

O mecanismo e o critério estão em LEIA_ME.md. ``linhas.csv`` traz as contas do valor adicionado e ``provas.csv``, as linhas da mesma janela que dizem quanto é a depreciação; ``restos.csv``, os custos mostrados à parte; buscar.py faz os três.
Sem argumento, confere que regras_curadas.json tem as regras que este script gera; com ``--gravar``, grava."""
import csv
import json
from collections import defaultdict
from datetime import date, timedelta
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
CUSTO_DE_VENDA = re.compile(r"custo.*vend", re.IGNORECASE)
PERTO_NO_TEMPO = timedelta(days=370)  # a janela vizinha de uma corrigida termina a até um ano dela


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


def do_custo(janela, provas):
    """(depreciação do fluxo de caixa, {conta de insumos: valor}) da janela; None sem um dos dois."""
    documento = janela["7.04.01"]["document_id"]
    proprias = [f for f in do_fluxo([p for p in provas if p["documento"] == documento]) if f[1] >= MINIMO_DO_CUSTO]
    custos = {p["conta"]: abs(Decimal(p["valor"])) for p in provas if p["quadro"] == "DVA" and p["conta"].startswith("7.02")}
    return (proprias[0][1], custos) if proprias and custos else None


def corrigir_pelo_resto(linha, dose, restos):
    """A depreciação dentro de um custo maior: a conta de insumos menos a depreciação é o custo de venda que a companhia mostra à parte, no mesmo ano, em documento já entregue."""
    servem = [p for p in restos if CUSTO_DE_VENDA.search(p["nome"]) and re.match(r"3\.02\.|7\.02\.\d\d\.\d\d", p["conta"]) and p["entregue"] <= linha["filing_date"]]
    if not servem:
        return None
    # Primeiro o próprio documento e a mesma demonstração.
    p = min(servem, key=lambda p: (p["documento"] != linha["document_id"], p["consolidado"].lower() != linha["consolidated"].lower(), p["entregue"], p["documento"], p["conta"]))
    quadro = "o valor adicionado" if p["quadro"] == "DVA" else "a demonstração do resultado"
    return "correct", -dose[0], (f"o total das retenções (7.04) e a depreciação (7.04.01) vêm zerados, mas o fluxo de caixa traz {mil(dose[0])}, que estão dentro dos insumos: a {p['insumos']} menos a depreciação dá "
                                 f"{mil(abs(Decimal(p['valor'])))}, que são o custo que {quadro} {'consolidado' if p['consolidado'].lower() == 'true' else 'individual'} do documento {p['documento']}, de {p['entregue']}, "
                                 f"mostra à parte na {p['conta']} ({p['nome']}), de {p['ini']} a {p['fim']}: a depreciação foi lançada como custo"), linha["filing_date"]


def corrigir_pelo_ano(chave, doses, linhas):
    """A depreciação dentro de um custo maior: a conta de insumos menos a depreciação dá o mesmo número em outra janela acumulada do mesmo ano, e só a depreciação cresceu.

    Se o par só é entregue depois, a conta fica vazia desde a entrega: o zero, somado às janelas vizinhas, daria doze meses errados na visão da época."""
    if chave not in doses:
        return None
    valor, custos = doses[chave]
    linha, pares = linhas[chave], []
    for outra, (dela, dos_custos) in doses.items():
        mesmo_ano = outra[1:3] == chave[1:3] and outra[3] != chave[3] and linhas[outra]["company_id"] == linha["company_id"]
        if mesmo_ano and abs(dela - valor) >= MINIMO_DO_CUSTO:
            pares += [(max(linha["filing_date"], linhas[outra]["filing_date"]), outra, conta, custos[conta] - valor) for conta in sorted(set(custos) & set(dos_custos))
                      if custos[conta] - valor > FOLGA and abs((custos[conta] - valor) - (dos_custos[conta] - dela)) <= FOLGA / 2]
    if not pares:
        return None
    data, outra, conta, resto = min(pares)
    if data > linha["filing_date"]:
        return "restrict", None, (f"o total das retenções (7.04) e a depreciação (7.04.01) vêm zerados, e o fluxo de caixa traz {mil(valor)}, que estão dentro dos insumos ({conta}). "
                                  f"A prova só chega em {data}, com o documento {outra[0]}: a conta fica vazia"), linha["filing_date"]
    return "correct", -valor, (f"o total das retenções (7.04) e a depreciação (7.04.01) vêm zerados, mas o fluxo de caixa traz {mil(valor)}, que estão dentro dos insumos: a {conta} menos a depreciação dá "
                               f"{mil(resto)} aqui e também de {outra[2]} a {outra[3]}, no documento {outra[0]}. O que cresce de uma janela para a outra é a depreciação, lançada como custo"), data


def corrigir_omitida(janela, provas):
    """O total das retenções e a depreciação são zero, e o fluxo de caixa do mesmo documento traz depreciação. None quando nada diz que ela devia estar aqui."""
    linha = janela["7.04.01"]
    entrega = linha["filing_date"]
    proprias = [f for f in do_fluxo([p for p in provas if p["documento"] == linha["document_id"]]) if f[1] > FOLGA / 2]
    abre = "o total das retenções (7.04) e a depreciação (7.04.01) vêm zerados"
    outras = sorted((p for p in provas if p["quadro"] == "DVA" and p["conta"] == "7.04.01"), key=lambda p: p["entregue"])
    custos = sorted((p for p in provas if p["quadro"] == "DVA" and p["conta"].startswith("7.02")), key=lambda p: p["conta"])
    for _, valor, texto in proprias:  # primeiro o próprio documento, que prova desde a entrega
        for p in custos:
            if valor >= MINIMO_DO_CUSTO and abs(abs(Decimal(p["valor"])) - valor) <= FOLGA / 2:
                return "correct", -valor, f"{abre}, mas {texto}, e esse mesmo valor está entre os insumos do valor adicionado, na {p['conta']} ({p['nome']}): a depreciação foi lançada como custo", entrega
        for p in outras:
            if igual(Decimal(p["valor"]), valor):
                return "correct", Decimal(p["valor"]), f"{abre}, mas {texto}, e {descrever(p)}", max(entrega, p["entregue"])
    em_branco = all(Decimal(janela[c]["analytic_value"] or 0) == 0 for c in ("7.03", "7.05") if c in janela)
    if em_branco and proprias:
        return "restrict", None, f"o quadro inteiro do valor adicionado vem em branco, mas {proprias[0][2]}. O zero da depreciação (7.04.01) é falta de preenchimento: a conta fica vazia", entrega
    return None


def ler_janelas():
    """({janela: {conta: linha}}, {canonical_id da 7.04.01: provas})"""
    janelas, provas = defaultdict(dict), defaultdict(list)
    for r in ler("linhas.csv"):
        janelas[r["document_id"], r["consolidated"], r["start_date"], r["end_date"]][r["account_code"]] = r
    for p in ler("provas.csv"):
        provas[p["canonical_id"]].append(p)
    return janelas, provas


def omitidas():
    """({janela: linha da 7.04.01}, {janela: provas}, {janela: do_custo}) das que vêm zeradas."""
    janelas, provas = ler_janelas()
    linhas = {j: q["7.04.01"] for j, q in janelas.items() if Decimal(q["7.04.01"]["analytic_value"]) == 0}
    das_janelas = {j: provas[r["canonical_id"]] for j, r in linhas.items()}
    return linhas, das_janelas, {j: d for j in linhas if (d := do_custo(janelas[j], das_janelas[j]))}


def regras(ocupadas):
    saida = []
    janelas, provas = ler_janelas()
    linhas, das_janelas, doses = omitidas()
    restos = defaultdict(list)
    for p in ler("restos.csv"):
        restos[p["canonical_id"]].append(p)
    feitas = {j: f for j, r in linhas.items() if (f := corrigir_omitida(janelas[j], das_janelas[j]) or corrigir_pelo_resto(r, doses.get(j), restos[r["canonical_id"]]) or corrigir_pelo_ano(j, doses, linhas))}
    como_custo = [(linhas[j]["company_id"], j[1], date.fromisoformat(j[3])) for j, f in feitas.items()
                  if f[2].endswith("como custo") or j in doses and any(abs(custo - doses[j][0]) <= FOLGA / 2 for custo in doses[j][1].values())]
    for j in [j for j in doses if j not in feitas]:
        if any((linhas[j]["company_id"], j[1]) == c[:2] and abs(date.fromisoformat(j[3]) - c[2]) <= PERTO_NO_TEMPO for c in como_custo):
            feitas[j] = ("restrict", None, f"o total das retenções (7.04) e a depreciação (7.04.01) vêm zerados, o fluxo de caixa traz {mil(doses[j][0])}, e nas janelas vizinhas a companhia lança a depreciação "
                         "como custo. Nada prova quanto dela está nos insumos desta janela: a conta fica vazia", linhas[j]["filing_date"])
    for chave, janela in janelas.items():
        r = janela["7.04.01"]
        if r["canonical_id"] in ocupadas:
            continue
        if Decimal(r["analytic_value"]) > 0:
            prefixo, razao, feita = SINAL, "depreciation_sign_contradicted", (*corrigir_sinal(r, provas[r["canonical_id"]]), r["filing_date"])
        else:
            prefixo, razao, feita = OMITIDA, "depreciation_omitted_from_value_added", feitas.get(chave)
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
