"""Gera as regras curadas que corrigem a demonstração do resultado com uma despesa de sinal trocado (cartão de 24/12/2026, "Corrigir só o resultado").

Uso: python versionado/audits/sinal_trocado_20261224/gerar_regras.py [--gravar]

O mecanismo está em LEIA_ME.md. Cada linha de ``casos.csv`` diz o documento, a janela e a conta com o sinal trocado. O script refaz a demonstração com a conta (e as
filhas dela) no sinal certo, leva a diferença aos totais que a somam e confere a prova: o lucro que abre o fluxo de caixa de ``prova_documento`` (o mesmo documento, ou o
do próprio período quando a conta é a de um comparativo sem prova nele), na mesma janela, tem de ser o corrigido. Sem a prova ele para. As linhas vêm de ``linhas.csv``, copiadas das tabelas liberadas que o motor lê (``canonical_id`` e sha256 da fonte).
Sem ``--gravar`` só confere que as regras de regras_curadas.json são as que ele gera.
"""
import csv
import json
import sys
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

PASTA = Path(__file__).resolve().parent
RAIZ = PASTA.parents[2]
REGRAS = RAIZ / "versionado/live/regras_curadas.json"
PREFIXO = "SIGN_FLIP_"
PREFIXO_VAZIO = "DFC_CONTRADICTS_"
PREFIXO_VAZIO_DVA = "DVA_CONTRADICTS_"
PREFIXOS = (PREFIXO, PREFIXO_VAZIO)
VERSAO = "sinal_trocado_20261224"
SELETORES = ("company_id", "document_id", "filing_version", "statement_type", "account_code", "consolidated", "start_date", "end_date", "currency", "scale", "equity_column",
             "exercise_order", "canonical_id")
TOTAIS = {"3.03": 2, "3.05": 4, "3.07": 6, "3.09": 8, "3.11": 10}  # o total soma as contas de primeiro nível até esse número
QUADROS = {"4.01": "resultado abrangente", "5.05.01": "mutações do patrimônio", "7.08.04": "DVA"}  # onde o lucro consolidado se repete
PARTES_DVA = {"3.11.01": "7.08.04.03", "3.11.02": "7.08.04.04"}  # controladores e não controladores, na DRE e na DVA
RAD = "https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={}"
FOLGA = 5000  # reais: a DRE soma linhas arredondadas em milhares, e o fluxo de caixa arredonda uma vez só


def ler(nome):
    with open(PASTA / nome, encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def janela(linhas, documento, escopo, inicio, fim):
    return [r for r in linhas if (r["document_id"], r["consolidated"], r["start_date"], r["end_date"]) == (documento, escopo, inicio, fim)]


def corrigida(dre, conta, espelhado=False):
    """{conta: valor certo}, só das contas que mudam. ``espelhado``: a conta pode estar negativa, e a certa ser positiva."""
    valor = {r["account_code"]: Decimal(r["analytic_value"]) for r in dre}
    x, nivel = valor[conta], int(conta.split(".")[1])
    if x <= 0 and not espelhado:
        raise SystemExit(f"{conta}: a conta não está positiva")
    novo = {c: -v for c, v in valor.items() if c == conta or c.startswith(conta + ".")}
    pai = conta.rpartition(".")[0]
    while "." in pai:
        novo[pai] = valor[pai] - 2 * x
        pai = pai.rpartition(".")[0]
    novo |= {c: valor[c] - 2 * x for c, ate in TOTAIS.items() if nivel <= ate and c in valor}
    return {c: v for c, v in novo.items() if v != valor[c]}, valor | novo


def provar(caso, linhas, tudo):
    """O texto da prova, ou para. ``tudo``: a demonstração corrigida, {conta: valor}."""
    fluxo = [r for r in janela(linhas, caso["prova_documento"], caso["consolidado"], caso["inicio"], caso["fim"])
             if r["statement_type"].startswith("DFC") and r["account_code"] == "6.01.01.01"]
    if len(fluxo) != 1:
        raise SystemExit(f"{caso['documento']}: o fluxo de caixa não tem uma linha de abertura só")
    achado = Decimal(fluxo[0]["analytic_value"])
    certo = sum(tudo.get(c, Decimal(0)) for c in caso["prova_contas"].split("+"))
    if abs(achado - certo) > FOLGA:
        raise SystemExit(f"{caso['documento']}: o fluxo de caixa traz {achado}, e a correção dá {certo}")
    texto = f"{fluxo[0]['account_name']!r} (6.01.01.01) do fluxo de caixa do documento {caso['prova_documento']}: R$ {achado / 1000:.0f} mil, contra R$ {certo / 1000:.0f} mil depois da correção"
    return texto, fluxo[0]["filing_date"]


def provar_pelas_partes(caso, linhas, tudo):
    """A segunda prova (cartão de 24/12/2026 23:02 UTC, "Aceitar a soma das partes"): a parte dos controladores mais a dos não controladores, no mesmo documento, dá o
    lucro corrigido. A soma pode bater por coincidência, então outro número da companhia tem de confirmar: no trimestre, a conta no acumulado do ano menos o do documento
    ``confirma``; na demonstração anual, o lucro na DVA, no resultado abrangente e nas mutações do patrimônio do mesmo documento. E o fluxo de caixa da mesma janela, se
    houver, não pode desmentir. A data é a do documento mais novo entre os que a prova usa."""
    documento, escopo, inicio, fim, conta = (caso[k] for k in ("documento", "consolidado", "inicio", "fim", "conta"))
    aqui = janela(linhas, documento, escopo, inicio, fim)
    partes = [r for r in aqui if r["statement_type"] == "DRE" and r["account_code"] in ("3.11.01", "3.11.02")]
    soma = sum(Decimal(r["analytic_value"]) for r in partes)
    if not partes or abs(soma - tudo["3.11"]) > FOLGA:
        raise SystemExit(f"{documento}: as partes do lucro somam {soma}, e a correção dá {tudo['3.11']}")

    def linha(doc, de, ate):
        achado = [r for r in janela(linhas, doc, escopo, de, ate) if r["statement_type"] == "DRE" and r["account_code"] == conta]
        if len(achado) != 1:
            raise SystemExit(f"{doc}: falta a conta {conta} de {de} a {ate}")
        return achado[0]

    janeiro, entregue = f"{inicio[:4]}-01-01", partes[0]["filing_date"]
    if inicio == janeiro:
        quadros = {r["account_code"]: Decimal(r["analytic_value"]) for r in aqui if r["account_code"] in QUADROS}
        if set(quadros) != set(QUADROS) or any(abs(v - tudo["3.11"]) > FOLGA for v in quadros.values()):
            raise SystemExit(f"{documento}: os outros quadros trazem {quadros}, e a correção dá {tudo['3.11']}")
        confirma = "o mesmo lucro está em " + ", ".join(f"{QUADROS[c]} ({c})" for c in sorted(quadros))
    else:
        antes = linha(caso["confirma"], janeiro, str(date.fromisoformat(inicio) - timedelta(days=1)))
        outro, entregue = Decimal(linha(documento, janeiro, fim)["analytic_value"]) - Decimal(antes["analytic_value"]), max(entregue, antes["filing_date"])
        if abs(outro - tudo[conta]) > FOLGA:
            raise SystemExit(f"{documento}: o acumulado do ano menos o do documento {caso['confirma']} dá {outro}, e a correção dá {tudo[conta]}")
        confirma = f"o acumulado do ano menos o do documento {caso['confirma']} dá R$ {outro / 1000:.0f} mil na conta"
    fluxo = [Decimal(r["analytic_value"]) for r in aqui if r["statement_type"].startswith("DFC")]
    if fluxo and not any(abs(f - tudo[c]) <= FOLGA for f in fluxo for c in ("3.07", "3.09", "3.11")):
        raise SystemExit(f"{documento}: o fluxo de caixa desmente a correção: {fluxo}")
    texto = f"a parte dos controladores mais a dos não controladores, no mesmo documento: R$ {soma / 1000:.0f} mil, contra R$ {tudo['3.11'] / 1000:.0f} mil depois da correção; {confirma}"
    return texto, entregue


def provar_pelo_valor_adicionado(caso, linhas, tudo):
    """A soma das partes tirada do valor adicionado (DVA), para quando a companhia trocou também o sinal da parte dos controladores na DRE: na DVA do mesmo documento, o
    lucro (7.08.04) e a soma da parte dos controladores (7.08.04.03) com a dos não controladores (7.08.04.04) têm de ser o lucro corrigido, e cada parte da DRE tem de ser
    a da DVA, a menos do sinal. A parte com o sinal trocado também é corrigida. Devolve o texto, a data e {conta: valor certo} das partes que mudam."""
    documento = caso["documento"]
    aqui = {r["account_code"]: r for r in janela(linhas, documento, caso["consolidado"], caso["inicio"], caso["fim"]) if r["statement_type"] in ("DRE", "DVA")}
    faltam = {"7.08.04", *PARTES_DVA, *PARTES_DVA.values()} - set(aqui)
    if faltam:
        raise SystemExit(f"{documento}: faltam as linhas {sorted(faltam)}")
    valor = {c: Decimal(r["analytic_value"]) for c, r in aqui.items()}
    soma = sum(valor[c] for c in PARTES_DVA.values())
    if abs(valor["7.08.04"] - tudo["3.11"]) > FOLGA or abs(soma - tudo["3.11"]) > FOLGA:
        raise SystemExit(f"{documento}: a DVA traz lucro de {valor['7.08.04']} e partes de {soma}, e a correção dá {tudo['3.11']}")
    if any(abs(abs(valor[a]) - abs(valor[b])) > FOLGA for a, b in PARTES_DVA.items()):
        raise SystemExit(f"{documento}: as partes da DRE não são as da DVA")
    trocadas = {a: valor[b] for a, b in PARTES_DVA.items() if abs(valor[a] - valor[b]) > FOLGA}
    texto = (f"lucro na DVA (7.08.04) do mesmo documento, R$ {valor['7.08.04'] / 1000:.0f} mil, igual à soma da parte dos controladores ({valor['7.08.04.03'] / 1000:.0f}) com a dos "
             f"não controladores ({valor['7.08.04.04'] / 1000:.0f}), contra R$ {tudo['3.11'] / 1000:.0f} mil depois da correção")
    return texto, aqui["7.08.04"]["filing_date"], trocadas


def regras():
    linhas, saida = ler("linhas.csv"), []
    for caso in ler("casos.csv"):
        dre = [r for r in janela(linhas, caso["documento"], caso["consolidado"], caso["inicio"], caso["fim"]) if r["statement_type"] == "DRE"]
        partes = caso["prova_contas"] == "partes"
        muda, tudo = corrigida(dre, caso["conta"], partes)
        if caso["prova_contas"] == "valor_adicionado":
            prova, entregue, trocadas = provar_pelo_valor_adicionado(caso, linhas, tudo)
            muda |= trocadas
        else:
            prova, entregue = (provar_pelas_partes if partes else provar)(caso, linhas, tudo)
        for r in sorted(dre, key=lambda r: r["account_code"]):
            if r["account_code"] not in muda:
                continue
            match = {k: r[k] or None for k in SELETORES} | {"filing_version": int(r["filing_version"]), "consolidated": r["consolidated"] == "True"}
            nome = f"{PREFIXO}{r['document_id']}_{r['canonical_id'][:18]}"
            saida.append({"rule_id": nome, "match": match, "action": "correct", "corrected_value": f"{muda[r['account_code']]:.0f}", "review_status": "approved",
                          "reason": "expense_line_filed_with_flipped_sign", "category": "documentary_sign_review", "expected_normalized_value": f"{Decimal(r['analytic_value']):.0f}",
                          "source_url": RAD.format(r["document_id"]), "source_sha256": r["source_sha256"],
                          "source_location": f"DRE, {caso['inicio']} a {caso['fim']}: a conta {caso['conta']} {'está com o sinal trocado' if partes else 'está positiva e soma onde devia descontar'}. Prova: {prova}. Regra {VERSAO}",
                          "evidence_available_date": max(r["filing_date"], entregue), "review_date": "2026-12-24"})
    return saida


def abertura(linhas, documento, escopo, inicio, fim):
    """A linha que abre o fluxo de caixa (6.01.01.01), ou para."""
    achado = [r for r in janela(linhas, documento, escopo, inicio, fim) if r["statement_type"].startswith("DFC") and r["account_code"] == "6.01.01.01"]
    if len(achado) != 1:
        raise SystemExit(f"{documento}: o fluxo de caixa não tem uma linha de abertura só")
    return achado[0]


def regras_de_vazio():
    """A demonstração que o fluxo de caixa do mesmo documento desmente sem que uma conta trocada explique: fica vazia, com causa (``contraditas.csv``). No acumulado, a prova
    é o lucro que abre o fluxo de caixa; no trimestre isolado, esse lucro menos o do fluxo de caixa do documento do trimestre anterior (``anterior``)."""
    linhas, saida = ler("linhas.csv"), []
    for caso in ler("contraditas.csv"):
        documento, escopo, inicio, fim = (caso[k] for k in ("documento", "consolidado", "inicio", "fim"))
        janeiro = f"{inicio[:4]}-01-01"
        fluxo = abertura(linhas, documento, escopo, janeiro, fim)
        certo, entregue, como = Decimal(fluxo["analytic_value"]), fluxo["filing_date"], f"o fluxo de caixa do mesmo documento abre com R$ {Decimal(fluxo['analytic_value']):.0f}"
        if inicio != janeiro:
            antes = abertura(linhas, caso["anterior"], escopo, janeiro, str(date.fromisoformat(inicio) - timedelta(days=1)))
            certo, entregue = certo - Decimal(antes["analytic_value"]), max(entregue, antes["filing_date"])
            como = f"o acumulado do fluxo de caixa menos o do documento {caso['anterior']} dá R$ {certo:.0f}"
        dre = [r for r in janela(linhas, documento, escopo, inicio, fim) if r["statement_type"] == "DRE"]
        lucro = next(Decimal(r["analytic_value"]) for r in dre if r["account_code"] == "3.11")
        if abs(lucro - certo) <= FOLGA:
            raise SystemExit(f"{documento}: o fluxo de caixa confirma o lucro de {inicio} a {fim}")
        for r in sorted(dre, key=lambda r: r["account_code"]):
            match = {k: r[k] or None for k in SELETORES} | {"filing_version": int(r["filing_version"]), "consolidated": r["consolidated"] == "True"}
            saida.append({"rule_id": f"{PREFIXO_VAZIO}{documento}_{r['canonical_id'][:18]}", "match": match, "action": "restrict", "review_status": "approved",
                          "reason": "income_statement_contradicted_by_same_document_cash_flow", "category": "documentary_contradiction",
                          "expected_normalized_value": f"{Decimal(r['analytic_value']):.0f}", "source_url": RAD.format(documento), "source_sha256": r["source_sha256"],
                          "source_location": f"DRE, {inicio} a {fim}: lucro de R$ {lucro:.0f}, mas {como}. {caso['nota']} Nenhum valor da demonstração tem prova: fica vazio. Regra {VERSAO}",
                          "evidence_available_date": max(r["filing_date"], entregue), "review_date": "2026-12-24"})
    return saida


def regras_de_vazio_pela_dva():
    """A demonstração que a DVA do mesmo documento desmente, com contas de sinal trocado (``contas``) que explicam quase toda a diferença, mas não dentro da folga
    (``contraditas_pela_dva.csv``): nenhum valor exato tem prova. Ficam vazias, com causa, as contas trocadas, as filhas, os totais que as somam e a divisão do lucro."""
    linhas, saida = ler("linhas.csv"), []
    for caso in ler("contraditas_pela_dva.csv"):
        documento, escopo, inicio, fim = (caso[k] for k in ("documento", "consolidado", "inicio", "fim"))
        aqui = janela(linhas, documento, escopo, inicio, fim)
        dre = {r["account_code"]: r for r in aqui if r["statement_type"] == "DRE"}
        dva = next(Decimal(r["analytic_value"]) for r in aqui if r["account_code"] == "7.08.04")
        lucro, certo, fora = Decimal(dre["3.11"]["analytic_value"]), Decimal(dre["3.11"]["analytic_value"]), {"3.11.01", "3.11.02"}
        for conta in caso["contas"].split("+"):
            muda = corrigida(list(dre.values()), conta)[0]
            certo += muda["3.11"] - lucro
            fora |= set(muda)
        if abs(lucro - dva) <= FOLGA:
            raise SystemExit(f"{documento}: a DVA confirma o lucro de {inicio} a {fim}")
        if abs(certo - dva) <= FOLGA:
            raise SystemExit(f"{documento}: a correção tem prova na DVA, e o caso é de casos.csv")
        for conta in sorted(fora & set(dre)):
            r = dre[conta]
            match = {k: r[k] or None for k in SELETORES} | {"filing_version": int(r["filing_version"]), "consolidated": r["consolidated"] == "True"}
            saida.append({"rule_id": f"{PREFIXO_VAZIO_DVA}{documento}_{r['canonical_id'][:18]}", "match": match, "action": "restrict", "review_status": "approved",
                          "reason": "income_statement_contradicted_by_same_document_dva", "category": "documentary_contradiction",
                          "expected_normalized_value": f"{Decimal(r['analytic_value']):.0f}", "source_url": RAD.format(documento), "source_sha256": r["source_sha256"],
                          "source_location": f"DRE, {inicio} a {fim}: lucro de R$ {lucro / 1000:.0f} mil, mas a DVA (7.08.04) do mesmo documento traz R$ {dva / 1000:.0f} mil. Com o sinal de "
                                             f"{caso['contas'].replace('+', ' e ')} trocado, a conta dá R$ {certo / 1000:.0f} mil, fora da folga: nenhum valor exato tem prova, e a linha fica vazia. Regra {VERSAO}",
                          "evidence_available_date": r["filing_date"], "review_date": "2026-12-25"})
    return saida


def e_daqui(regra, vazias):
    """As DVA_CONTRADICTS_ do documento 162721 são de outra decisão (10/12/2026): só contam as dos documentos de ``vazias``."""
    return regra["rule_id"].startswith(PREFIXOS) or (regra["rule_id"].startswith(PREFIXO_VAZIO_DVA) and regra["match"]["document_id"] in vazias)


def main(gravar):
    novas = regras() + regras_de_vazio() + regras_de_vazio_pela_dva()
    vazias = {c["documento"] for c in ler("contraditas_pela_dva.csv")}
    catalogo = json.loads(REGRAS.read_text(encoding="utf8"))
    antigas = [r for r in catalogo["rules"] if not e_daqui(r, vazias)]
    lugar = next((i for i, r in enumerate(catalogo["rules"]) if e_daqui(r, vazias)), len(antigas))  # no lugar de sempre, para o diff trazer só o que mudou
    if gravar:
        REGRAS.write_text(json.dumps(catalogo | {"rules": antigas[:lugar] + novas + antigas[lugar:]}, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    elif [r for r in catalogo["rules"] if e_daqui(r, vazias)] != novas:
        raise SystemExit("regras_curadas.json não tem as regras que este script gera")
    print(len(novas), "regras em", len({r["match"]["document_id"] for r in novas}), "documentos")


if __name__ == "__main__":
    main("--gravar" in sys.argv[1:])
