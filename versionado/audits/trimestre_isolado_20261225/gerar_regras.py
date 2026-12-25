"""Gera as regras curadas do trimestre isolado que não é a diferença entre os acumulados: o lucro certo é o acumulado provado menos o do trimestre anterior.

Uso: python versionado/audits/trimestre_isolado_20261225/gerar_regras.py [--gravar]

O mecanismo está em LEIA_ME.md. ``casos.csv`` diz o trimestre e o documento do acumulado anterior; ``linhas.csv`` traz o trimestre e o acumulado do documento, das tabelas que o motor
lê; ``anteriores.csv``, o acumulado anterior, já com as regras curadas dele; ``confirmacoes.csv``, o mesmo trimestre em outra demonstração da companhia; e ``minoritarios.csv``,
a mutação do patrimônio e o balanço que confirmam, ou não, a parte dos não controladores de cada acumulado. A conta entre o lucro antes dos
impostos e o lucro só fica quando fecha; sem prova, fica vazia. O resultado operacional segue a diferença só onde o do acumulado já foi corrigido, onde o erro dele é o mesmo do lucro ou onde
a outra demonstração traz a diferença. Sem ``--gravar`` só confere que as regras de regras_curadas.json são as que ele gera.
"""
import csv
import json
import sys
from decimal import Decimal
from pathlib import Path

PASTA = Path(__file__).resolve().parent
RAIZ = PASTA.parents[2]
REGRAS = RAIZ / "versionado/live/regras_curadas.json"
PREFIXO = "ISOLATED_QUARTER_"
VERSAO = "trimestre_isolado_20261225"
SELETORES = ("company_id", "document_id", "filing_version", "statement_type", "account_code", "consolidated", "start_date", "end_date", "currency", "scale", "equity_column",
             "exercise_order", "canonical_id")
RAD = "https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={}"
FOLGA = Decimal(5000)  # reais: os quadros arredondam em milhares, cada um por si
PARCELAS = ("3.07", "3.08", "3.09", "3.10")
SOCIOS = ("3.11.01", "3.11.02")


def ler(nome):
    with open(PASTA / nome, encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def para(caso, texto):
    raise SystemExit(f"{caso['documento']}, {caso['inicio']} a {caso['fim']}: {texto}")


def mil(valor):
    return f"R$ {valor / 1000:.0f} mil"


def janela(linhas, caso, inicio):
    chave = (caso["documento"], caso["consolidado"], inicio, caso["fim"])
    return {r["account_code"]: r for r in linhas if (r["document_id"], r["consolidated"], r["start_date"], r["end_date"]) == chave}


def valor(texto):
    return Decimal(texto) if texto != "" else None


def com_regra(linha, curadas):
    """O valor da linha depois da regra curada que já existe para ela; None quando a regra a esvazia."""
    regra = curadas.get(linha["canonical_id"])
    return valor(regra.get("corrected_value", "")) if regra else valor(linha["analytic_value"])


def confirmado(documento, inicio, parte, minoritarios):
    """Se a mutação do patrimônio (5.05.01) ou a variação dos minoritários no balanço (2.03.09) do próprio documento dá a parte dos não controladores do acumulado."""
    for r in minoritarios:
        if (r["documento"], r["inicio"]) == (documento, inicio):
            mutacao, abertura, fecho = (valor(r[k]) for k in ("mutacao", "balanco_na_abertura", "balanco_no_fim"))
            return mutacao is not None and abs(mutacao - parte) <= FOLGA or None not in (abertura, fecho) and abs(fecho - abertura - parte) <= FOLGA
    return False


def pela_individual(caso, socios, desmentidas, minoritarios):
    """O lucro da individual no trimestre, que é a parte dos controladores, mais o que a parte dos não controladores andou no acumulado; None onde falta uma parcela.

    A conta repete a própria diferença sempre que a individual bate com os controladores: só prova alguma coisa se a parte dos não controladores dos dois acumulados está confirmada."""
    individual, antes, agora = valor(caso["individual"]), *socios
    if not individual or None in (antes, agora) or {caso["documento"], caso["anterior"]} & desmentidas:
        return None
    if not all(confirmado(caso[k], caso["inicio_do_acumulado"], parte, minoritarios) for k, parte in (("anterior", antes), ("documento", agora))):
        return None
    return individual + agora - antes


def outra_demonstracao(caso, certo, confirmacoes):
    """A linha de confirmacoes.csv que traz o mesmo trimestre com o lucro da diferença; None se não há."""
    return next((r for r in confirmacoes if all(r[k] == caso[k] for k in ("documento", "consolidado", "inicio", "fim")) and abs(Decimal(r["lucro"]) - certo) <= FOLGA), None)


def provas(caso, publicado, erro, certo, outra, individual=None):
    """O que confirma o lucro pela diferença, além da conta: ([texto], data). Vale desde a entrega se há prova já entregue; senão, desde a entrega da outra demonstração."""
    achadas, datas = [], []
    entregue = caso["entregue"]
    if set(SOCIOS) <= set(publicado) and publicado["3.11.01"] + publicado["3.11.02"] != 0 and abs(publicado["3.11.01"] + publicado["3.11.02"] - certo) <= FOLGA:
        achadas.append("a soma dos sócios (3.11.01 e 3.11.02) do próprio trimestre")
        datas.append(entregue)
    if outra:
        achadas.append(f"{outra['conta']}a demonstração {'consolidada' if outra['outro_consolidado'] == 'True' else 'individual'} do documento {outra['outro_documento']}, de {outra['outro_entregue']}")
        datas.append(max(entregue, outra["outro_entregue"]))
    if erro and abs(publicado["3.11"] - certo - erro) <= FOLGA:
        achadas.append(f"o erro, que é o mesmo do acumulado ({mil(erro)})")
        datas.append(entregue)
    if min(datas, default="9999") > entregue and individual is not None and abs(individual - certo) <= FOLGA:  # só quando nenhuma das outras já existia na entrega
        achadas.insert(0, f"o lucro da demonstração individual no trimestre mais a variação da parte dos não controladores no acumulado ({mil(individual)})")
        datas.append(entregue)
    return achadas, min(datas, default=entregue)


def corrigir(caso, linhas, anteriores, confirmacoes, curadas, desmentidas=frozenset(), minoritarios=()):
    """[(linha, ação, valor, texto, data)] de um trimestre."""
    trimestre, acumulado = janela(linhas, caso, caso["inicio"]), janela(linhas, caso, caso["inicio_do_acumulado"])
    antes = [r for r in anteriores if (r["documento"], r["consolidado"], r["inicio"]) == (caso["anterior"], caso["consolidado"], caso["inicio_do_acumulado"]) and r["fim"] < caso["fim"]]
    if "3.11" not in trimestre or "3.11" not in acumulado or not antes:
        para(caso, "faltam linhas")
    entregue = trimestre["3.11"]["filing_date"]
    if antes[0]["entregue"] > entregue:
        para(caso, "o acumulado anterior é posterior ao documento")
    ate = {r["conta"]: valor(r["valor"]) for r in antes}
    agora = {c: com_regra(r, curadas) for c, r in acumulado.items()}
    if agora["3.11"] is None or ate["3.11"] is None:
        para(caso, "o lucro de um dos acumulados está vazio")
    publicado = {c: Decimal(r["analytic_value"]) for c, r in trimestre.items() if r["analytic_value"] != ""}
    diferenca = {c: agora[c] - ate[c] for c in trimestre if agora.get(c) is not None and ate.get(c) is not None}
    certo = diferenca["3.11"]
    outra = outra_demonstracao(caso, certo, confirmacoes)
    confirma, desde = provas(caso | {"entregue": entregue}, publicado, Decimal(acumulado["3.11"]["analytic_value"]) - agora["3.11"], certo, outra,
                              pela_individual(caso, (ate.get("3.11.02"), agora.get("3.11.02")), desmentidas, minoritarios))
    if bool(confirma) == bool(caso["sem_prova"]) or abs(publicado["3.11"] - certo) <= FOLGA < abs(certo):
        para(caso, "nada confirma a diferença, ou o trimestre já é ela, ou casos.csv diz que falta a prova e ela existe")
    abre = (f"o lucro (3.11) do trimestre é {mil(publicado['3.11'])}, e o acumulado certo do mesmo documento ({mil(agora['3.11'])}) menos o acumulado até {antes[0]['fim']} do documento "
            f"{caso['anterior']}, de {antes[0]['entregue']} ({mil(ate['3.11'])}), dá {mil(certo)}")
    if caso["sem_prova"] == "só os controladores":  # a individual do próprio documento desmente o publicado, mas a parte dos não controladores de um dos acumulados não tem prova
        individual = valor(caso["individual"])
        if not individual or abs(publicado["3.11.01"] - individual) <= FOLGA:
            para(caso, "a individual não prova os controladores")
        falta = (f"{abre}. A mutação do patrimônio e o balanço não confirmam a parte dos não controladores de um dos dois acumulados, e a diferença não prova o lucro. A demonstração "
                 f"individual do documento prova só os controladores ({mil(individual)})")
        vazias = [(trimestre[c], "restrict", None, f"{falta}. A {c} fica vazia", entregue) for c in ("3.11", *PARCELAS, "3.11.02") if c in publicado]
        return [*vazias, (trimestre["3.11.01"], "correct", individual, falta, entregue)]
    if not confirma:  # o publicado não é a diferença, e nada mais a confirma: nenhum dos dois vale
        return [(trimestre[c], "restrict", None, f"{abre}. Nada mais confirma a diferença, e a {c} fica vazia", entregue) for c in ("3.11", *PARCELAS, *SOCIOS) if c in publicado]
    abre += f". Confirmam: {'; '.join(confirma)}"
    novo = {c: diferenca.get(c) for c in PARCELAS if c in publicado}
    if None in novo.values() or abs(novo["3.07"] + novo["3.08"] - novo["3.09"]) > FOLGA or abs(novo["3.09"] + novo["3.10"] - certo) > FOLGA:
        novo = dict.fromkeys(novo)
    # O EBIT só segue a diferença quando o do acumulado já foi corrigido, quando o erro dele é o mesmo do lucro, já provado, ou quando a outra demonstração também o traz.
    if "3.05" in diferenca and (acumulado["3.05"]["canonical_id"] in curadas or abs(publicado["3.05"] - diferenca["3.05"] - publicado["3.11"] + certo) <= FOLGA
                                or outra and outra["ebit"] and abs(Decimal(outra["ebit"]) - diferenca["3.05"]) <= FOLGA):
        novo = {"3.05": diferenca["3.05"]} | novo
    if outra and outra["mesmo_erro"]:  # a diferença mistura uma reclassificação do trimestre anterior; a coluna publicada erra o mesmo valor do EBIT ao lucro, e a 3.08 e a 3.10 dela ficam
        novo = {c: publicado[c] - publicado["3.11"] + certo for c in ("3.05", "3.07", "3.09")}
        if abs(novo["3.07"] + publicado["3.08"] - novo["3.09"]) > FOLGA or abs(novo["3.09"] + publicado["3.10"] - certo) > FOLGA:
            para(caso, "a coluna não fecha com o mesmo erro em todas as linhas")
        abre += ". O erro é o mesmo do resultado operacional ao lucro"
    partes = {c: diferenca.get(c) for c in SOCIOS if c in publicado}
    if partes and abs(sum(publicado[c] for c in partes) - certo) <= FOLGA and any(publicado[c] for c in partes):
        partes = {}
    elif partes and outra and outra["controladores"]:  # a individual do próprio documento repete o erro: a divisão vem do documento que prova o trimestre
        partes = {"3.11.01": Decimal(outra["controladores"]), "3.11.02": certo - Decimal(outra["controladores"])}
    elif partes:
        individual = valor(caso["individual"])  # o lucro da demonstração individual do trimestre é a parte dos controladores
        if individual is not None and individual != 0 and abs(publicado["3.11.01"] - individual) <= FOLGA:
            partes = {"3.11.01": publicado["3.11.01"], "3.11.02": certo - publicado["3.11.01"]}
        elif None in partes.values() or abs(sum(partes.values()) - certo) > FOLGA or individual and partes["3.11.02"] != 0 and abs(partes["3.11.01"] - individual) > FOLGA:
            partes = dict.fromkeys(partes)
    saida = []
    for conta, v in ({"3.11": certo} | novo | partes).items():
        if v is None:
            saida.append((trimestre[conta], "restrict", None, f"{abre}. A diferença não prova a {conta}, que fica vazia", desde))
        elif abs(v - publicado[conta]) > (0 if conta == "3.11" else 1500):
            regra = curadas.get(acumulado[conta]["canonical_id"]) if conta in acumulado else None  # a diferença não vale antes da prova que corrigiu o acumulado
            saida.append((trimestre[conta], "correct", v, abre, max(desde, regra["evidence_available_date"]) if regra else desde))
    return saida


def regras():
    linhas, anteriores, confirmacoes, minoritarios, saida = ler("linhas.csv"), ler("anteriores.csv"), ler("confirmacoes.csv"), ler("minoritarios.csv"), []
    curadas = {r["match"]["canonical_id"]: r for r in json.loads(REGRAS.read_text(encoding="utf8"))["rules"] if not r["rule_id"].startswith(PREFIXO)}
    desmentidas = {r["documento"] for r in ler("../erros_de_conta_20261224/individual_desmentido_com_consolidado.csv")}  # individual que os quadros do próprio documento desmentem
    for caso in ler("casos.csv"):
        for r, acao, certo, texto, data in corrigir(caso, linhas, anteriores, confirmacoes, curadas, desmentidas, minoritarios):
            if r["canonical_id"] in curadas and com_regra(r, curadas) == certo:  # a regra de outra leitura já dá o mesmo valor
                continue
            regra = {"rule_id": f"{PREFIXO}{r['document_id']}_{r['canonical_id'][:18]}",
                     "match": {k: r[k] or None for k in SELETORES} | {"filing_version": int(r["filing_version"]), "consolidated": r["consolidated"] == "True"}, "action": acao}
            if acao == "correct":
                regra["corrected_value"] = f"{certo:f}"
            saida.append(regra | {"review_status": "approved", "reason": "isolated_quarter_contradicts_accumulated", "category": "documentary_statement_review",
                                  "expected_normalized_value": r["analytic_value"], "source_url": RAD.format(r["document_id"]), "source_sha256": r["source_sha256"],
                                  "source_location": f"DRE, {caso['inicio']} a {caso['fim']}: {texto}. Regra {VERSAO}", "evidence_available_date": data, "review_date": "2026-12-25"})
    if len({r["match"]["canonical_id"] for r in saida} - set(curadas)) != len(saida):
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
