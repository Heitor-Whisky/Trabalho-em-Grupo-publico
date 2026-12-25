"""Gera as regras curadas das contas que o próprio documento desmente: lucro, receita e caixa das operações (cartão de 24/12/2026, "Corrigir lucro, receita e caixa").

Uso: python versionado/audits/erros_de_conta_20261224/gerar_regras.py [--gravar]

O mecanismo e o critério estão em LEIA_ME.md. ``casos_lucro.csv``, ``casos_receita.csv`` e ``casos_caixa.csv`` dizem o documento, a janela e a forma da correção; ``linhas.csv``
traz as linhas das tabelas que o motor lê (``canonical_id`` e sha256 da fonte), e ``vizinhos.csv``, a demonstração do resultado de outro documento da mesma companhia para
a mesma janela. ``repeticoes.csv`` traz os lucros provados que são também o de outra janela, já lidos. O script confere cada prova e para na primeira que falta. Sem ``--gravar`` só confere que as regras de regras_curadas.json são as que ele gera.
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
PREFIXO = "STATEMENT_PROOF_"
VERSAO = "erros_de_conta_20261224"
SELETORES = ("company_id", "document_id", "filing_version", "statement_type", "account_code", "consolidated", "start_date", "end_date", "currency", "scale", "equity_column",
             "exercise_order", "canonical_id")
RESULTADO = ("3.05", "3.07", "3.09", "3.11")  # os totais, do EBIT ao lucro; 3.08 e 3.10 são parcelas
SEM_CONTA = ("conta_sem_prova", "antes_dos_impostos", "lucro_de_outro_periodo")  # formas em que o documento não prova o EBIT
RAD = "https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={}"
FOLGA = Decimal(5000)  # reais: os quadros arredondam em milhares, cada um por si


def ler(nome):
    with open(PASTA / nome, encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def para(caso, texto):
    raise SystemExit(f"{caso['documento']}, {caso['inicio']} a {caso['fim']}: {texto}")


def mil(valor):
    return f"R$ {valor / 1000:.0f} mil"


def janela(linhas, caso):
    return [r for r in linhas if (r["document_id"], r["consolidated"], r["start_date"], r["end_date"]) == (caso["documento"], caso["consolidado"], caso["inicio"], caso["fim"])]


def folga(dif):
    """Em diferença pequena a folga encolhe, para o arredondamento não passar por prova."""
    return max(Decimal(1500), min(FOLGA, abs(dif) / 10))


def da_individual(linhas, caso, quadros, dre):
    """(lucro da demonstração individual, parte dos não controladores) do mesmo documento e da mesma janela, ou None: o lucro da individual é a parte dos controladores. A parte
    dos não controladores vem do valor adicionado (7.08.04.04) ou, quando ele a deixa em branco, da 3.11.02."""
    lucro = next((Decimal(r["analytic_value"]) for r in janela(linhas, caso | {"consolidado": "False"}) if r["statement_type"] == "DRE" and r["account_code"] == "3.11"), None)
    if caso["consolidado"] != "True" or lucro is None:
        return None
    fora = next((Decimal(r["analytic_value"]) for r in quadros if r["statement_type"] == "DVA" and r["account_code"] == "7.08.04.04"), Decimal(0)) or dre.get("3.11.02", Decimal(0))
    return lucro, fora


def abre_antes(r):
    """A linha do fluxo de caixa traz o lucro antes dos impostos. A ressalva que vale só para outro ano, como "(2010 antes do imposto)" na coluna de 2011, não conta."""
    return re.search("antes", re.sub(r"\((\d{4}) [^)]*\)", lambda m: m[0] if m[1] == r["end_date"][:4] else "", r["account_name"]), re.I)


def testemunhas(quadros, dre, individual=None):
    """O lucro da janela nos outros quadros do mesmo documento: [(quadro, valor)]. Sem não controladores, a individual só repete a 3.11.01 e não é outra prova."""
    achadas = [("demonstração individual e parte dos não controladores", sum(individual))] if individual and individual[1] else []
    for r in quadros:
        valor, conta = Decimal(r["analytic_value"]), r["account_code"]
        if r["statement_type"] == "DMPL" and conta == "5.05.01" and r["equity_column"] in ("Patrimônio Líquido Consolidado", "Patrimônio Líquido"):
            achadas.append((f"mutação do patrimônio ({r['equity_column']}, 5.05.01)", valor))
        elif r["statement_type"] == "DVA" and conta == "7.08.04":
            achadas.append(("valor adicionado (7.08.04)", valor))
        elif r["statement_type"].startswith("DFC") and re.search(r"lucro|preju|result", r["account_name"], re.I) and not abre_antes(r):
            achadas.append((f"fluxo de caixa ({conta}, {r['account_name']})", valor))
    if {"3.11.01", "3.11.02"} <= set(dre) and dre["3.11.01"] + dre["3.11.02"] != 0:
        achadas.append(("soma dos sócios (3.11.01 e 3.11.02)", dre["3.11.01"] + dre["3.11.02"]))
    return achadas


def provar_lucro(caso, quadros, dre, individual):
    """(lucro certo, texto): o valor que ao menos dois outros quadros do documento repetem."""
    alvo, dif = Decimal(caso["lucro_certo"]), Decimal(caso["lucro_certo"]) - dre["3.11"]
    batem = [(nome, v) for nome, v in testemunhas(quadros, dre, individual) if abs(v - alvo) <= folga(dif)]
    if len({nome.split(" (")[0] for nome, _ in batem}) < 2:
        para(caso, f"só {len(batem)} quadro traz o lucro de {alvo}")
    if not any(v == alvo for _, v in batem):
        para(caso, "nenhum quadro traz o lucro exato")
    return alvo, "; ".join(f"{nome}, {mil(v)}" for nome, v in batem)


def conferir_semestre_velho(caso, publicado, anteriores):
    """Os outros quadros podem trazer o acumulado do trimestre anterior, sem atualizar: para quando é ele, e a demonstração do resultado publicada fecha com ele mais o trimestre."""
    alvo = Decimal(caso["lucro_certo"])
    limite = folga(alvo - publicado)
    for r in anteriores:
        if all(r[k] == caso[k] for k in ("documento", "consolidado", "inicio", "fim")):
            antes = Decimal(r["lucro_anterior"])
            if abs(antes - alvo) <= limite and abs(antes + Decimal(r["lucro_do_trimestre"]) - publicado) <= limite:
                para(caso, f"os outros quadros trazem o lucro até {r['anterior_fim']}, e a demonstração do resultado fecha com ele: vale a publicada")


def conferir_reapresentacao(caso, publicado, seguintes):
    """A companhia pode ter reapresentado o período e atualizado só a demonstração do resultado: para quando um documento posterior, pelo acumulado seguinte menos o trimestre, repete o publicado."""
    limite = folga(Decimal(caso["lucro_certo"]) - publicado)
    for r in seguintes:
        if all(r[k] == caso[k] for k in ("documento", "consolidado", "inicio", "fim")) and abs(Decimal(r["lucro_acumulado"]) - Decimal(r["lucro_do_trimestre"]) - publicado) <= limite:
            para(caso, f"o documento {r['posterior']}, de {r['posterior_entregue']}, repete o lucro publicado: vale a publicada")


def vizinho(caso, coluna, vizinhos):
    achado = [r for r in vizinhos if r["documento"] == caso[coluna] and all(r[k] == caso[k] for k in ("companhia", "consolidado", "inicio", "fim"))]
    if len(achado) != 1:
        para(caso, f"documento vizinho {caso[coluna]}: {len(achado)} linhas")
    return achado[0]


def primeira_errada(caso, viz, dre, alvo):
    """As contas até o lucro que mudam no vizinho, todas pela mesma diferença: a primeira é a errada. {conta: valor certo}."""
    dif = alvo - dre["3.11"]
    if abs(Decimal(viz["3.11"]) - alvo) > folga(dif):
        para(caso, "o vizinho não traz o lucro provado")
    muda = {c: dre[c] + dif for c in ("3.02", "3.03", *RESULTADO, "3.08", "3.10") if c in dre and abs(Decimal(viz[c]) - dre[c] - dif) <= folga(dif)}
    outras = [c for c in ("3.05", "3.07", "3.08", "3.09", "3.10") if c not in muda and abs(Decimal(viz[c]) - dre[c]) > folga(dif)]
    inicio = caso["conta"]
    esperadas = {"3.08": {"3.08", "3.09", "3.11"}, "3.10": {"3.10", "3.11"}}.get(inicio) or {c for c in ("3.02", "3.03", *RESULTADO) if c >= inicio}
    if outras or set(muda) != esperadas:
        para(caso, f"o vizinho muda {sorted(muda)} e {outras}, não {sorted(esperadas)}")
    return muda


def fluxo_antes(quadros, valor, limite):
    """A linha do fluxo de caixa que abre pelo lucro antes dos impostos, quando traz ``valor``."""
    return next((r for r in quadros if r["statement_type"].startswith("DFC") and abre_antes(r) and abs(Decimal(r["analytic_value"]) - valor) <= limite), None)


def pelo_documento_inteiro(caso, viz, dre, alvo):
    """O documento anterior corrige mais de uma conta: valem as contas dele, se a receita é a mesma e a demonstração dele fecha no lucro provado."""
    certo = {c: Decimal(viz[c]) for c in ("3.05", "3.07", "3.08", "3.09", "3.10", "3.11")}
    fecha = abs(certo["3.07"] + certo["3.08"] - certo["3.09"]) <= FOLGA and abs(certo["3.09"] + certo["3.10"] - certo["3.11"]) <= FOLGA
    if not fecha or Decimal(viz["3.01"]) != dre["3.01"] or abs(certo["3.11"] - alvo) > folga(alvo - dre["3.11"]):
        para(caso, "o documento anterior não fecha no lucro provado, ou traz outra receita")
    return {c: v for c, v in certo.items() if v != dre[c]} | {"3.11": alvo}


def pelo_trimestre(caso, linhas, viz, dre, alvo):
    """O acumulado é o do trimestre anterior mais o trimestre isolado do próprio documento, conta por conta. {conta: valor certo}, só das que mudam."""
    inicio = f"{caso['fim'][:5]}{int(caso['fim'][5:7]) - 2:02d}-01"
    trimestre = {r["account_code"]: Decimal(r["analytic_value"]) for r in janela(linhas, caso | {"inicio": inicio}) if r["statement_type"] == "DRE" and r["analytic_value"]}
    if (viz["inicio"], viz["fim"][:7]) != (caso["inicio"], f"{caso['fim'][:5]}{int(caso['fim'][5:7]) - 3:02d}") or not trimestre:
        para(caso, "falta o trimestre isolado ou o acumulado até o trimestre anterior")
    dif = alvo - dre["3.11"]
    muda = {c: trimestre[c] + Decimal(viz[c]) for c in ("3.05", "3.07", "3.08", "3.09", "3.10") if abs(trimestre[c] + Decimal(viz[c]) - dre[c]) > 1500}
    if abs(trimestre["3.11"] + Decimal(viz["3.11"]) - alvo) > folga(dif) or trimestre["3.01"] + Decimal(viz["3.01"]) != dre["3.01"]:
        para(caso, "o trimestre anterior mais o isolado não dá o lucro provado, ou dá outra receita")
    if "3.05" in muda and "3.06" in dre:  # o resultado financeiro é o que falta entre o EBIT e o lucro antes dos impostos
        financeiro = muda.get("3.07", dre["3.07"]) - muda["3.05"]
        muda |= {"3.06": financeiro} if abs(financeiro - dre["3.06"]) > 1500 else {}
    return muda | {"3.11": alvo}


def corrigir_lucro(caso, linhas, vizinhos):
    """[(conta, ação, valor, texto, data)] de um caso."""
    quadros = janela(linhas, caso)
    dre = {r["account_code"]: Decimal(r["analytic_value"]) for r in quadros if r["statement_type"] == "DRE"}
    entregue = quadros[0]["filing_date"]
    individual = da_individual(linhas, caso, quadros, dre)
    alvo, prova = provar_lucro(caso, quadros, dre, individual)
    dif, forma = alvo - dre["3.11"], caso["forma"]
    abre = f"o lucro (3.11) é {mil(dre['3.11'])} na demonstração do resultado e {mil(alvo)} nos outros quadros do mesmo documento: {prova}"
    saida = []
    if forma == "documento_anterior":
        viz = vizinho(caso, "vizinho", vizinhos)
        if viz["entregue"] > entregue:
            para(caso, "o vizinho é posterior")
        muda = primeira_errada(caso, viz, dre, alvo)
        abre += f". A primeira conta errada é a {caso['conta']}: o documento {viz['documento']}, de {viz['entregue']}, traz as mesmas contas com {mil(dre[caso['conta']] + dif)} nela"
    elif forma == "documento_anterior_inteiro":
        viz = vizinho(caso, "vizinho", vizinhos)
        if viz["entregue"] > entregue:
            para(caso, "o vizinho é posterior")
        muda = pelo_documento_inteiro(caso, viz, dre, alvo)
        abre += f". Valem as contas do documento {viz['documento']}, de {viz['entregue']}, que traz a mesma receita e fecha no lucro certo"
    elif forma == "pelo_trimestre":
        viz = next((r for r in vizinhos if (r["documento"], r["companhia"], r["consolidado"], r["inicio"]) == (caso["vizinho"], caso["companhia"], caso["consolidado"], caso["inicio"])
                    and r["fim"] < caso["fim"]), None)
        if not viz or viz["entregue"] > entregue:
            para(caso, "falta o documento do trimestre anterior")
        muda = pelo_trimestre(caso, linhas, viz, dre, alvo)
        abre += f". O acumulado até {viz['fim']} (documento {viz['documento']}, de {viz['entregue']}) mais o trimestre isolado deste documento diz as contas erradas"
    elif forma == "soma_da_propria_demonstracao":
        if abs(dre["3.09"] + dre["3.10"] - alvo) > folga(dif):
            para(caso, "a 3.09 mais a 3.10 não dá o lucro provado")
        muda = {"3.11": alvo}
        abre += ". As contas acima dele estão certas: as operações continuadas (3.09) mais as descontinuadas (3.10) já dão esse valor"
    elif forma == "antes_dos_impostos":
        certo = dre["3.07"] + dif
        fluxo = fluxo_antes(quadros, certo, folga(dif))
        if not fluxo:
            para(caso, "o fluxo de caixa não traz o lucro antes dos impostos")
        muda = {c: dre[c] + dif for c in ("3.07", "3.09", "3.11")}
        abre += f". O fluxo de caixa ({fluxo['account_code']}, {fluxo['account_name']}) traz o lucro antes dos impostos (3.07) certo, {mil(certo)}"
    elif forma == "parcela_na_descontinuada":
        if abs(dre[caso["conta"]] + dif) > folga(dif) or not caso["conta"].startswith("3.10."):
            para(caso, "a parcela não explica a diferença")
        nome = next(r["account_name"] for r in quadros if r["account_code"] == caso["conta"])
        muda = {"3.10": dre["3.10"] + dif, "3.11": alvo}
        abre += f". A diferença é a conta {caso['conta']} ({nome}), que entrou nas operações descontinuadas (3.10) sem ser resultado delas"
    elif forma == "conta_sem_prova":
        muda = {"3.11": alvo}
        fluxo = fluxo_antes(quadros, dre["3.07"], Decimal(1500))
        if fluxo:
            abre += f". O fluxo de caixa ({fluxo['account_code']}, {fluxo['account_name']}) confirma o lucro antes dos impostos (3.07) publicado"
        for c in ("3.08", "3.09", "3.10") if fluxo else ("3.07", "3.08", "3.09", "3.10"):
            saida.append((c, "restrict", None, abre + f". O documento não diz qual conta acima do lucro está errada, e a {c} fica vazia", entregue))
    elif forma == "lucro_de_outro_periodo":
        outra = next((r for r in ler("repeticoes.csv") if r["leitura"] == "outro_periodo" and all(r[k] == caso[k] for k in ("documento", "consolidado", "inicio", "fim"))), None)
        if not outra:
            para(caso, "falta a leitura em repeticoes.csv")
        muda = {}
        abre += f". Nenhum dos dois é o desta janela: o dos outros quadros é o lucro de {outra['outro_inicio']} a {outra['outro_fim']} no documento {outra['outro_documento']}"
        for c in ("3.07", "3.08", "3.09", "3.10", "3.11", *(c for c in ("3.11.01", "3.11.02") if dre.get(c))):
            saida.append((c, "restrict", None, abre + f". A {c} fica vazia", entregue))
    else:
        para(caso, f"forma {forma!r}")
    saida += [(c, "correct", v, abre, entregue) for c, v in muda.items()]
    # A divisão entre os sócios que acompanha o lucro errado, ou que veio zerada: a certa vem da mutação do patrimônio, que tem uma coluna para cada parte. As versões
    # substituídas estão nas tabelas sem a mutação: nelas a parte dos controladores é o lucro da individual, e a dos não controladores, a do valor adicionado.
    if forma != "lucro_de_outro_periodo" and {"3.11.01", "3.11.02"} <= set(dre) and abs(dre["3.11.01"] + dre["3.11.02"] - alvo) > folga(dif):
        partes = {r["equity_column"]: Decimal(r["analytic_value"]) for r in quadros if r["statement_type"] == "DMPL" and r["account_code"] == "5.05.01"}
        fonte = "da mutação do patrimônio (5.05.01)"
        if not partes and individual:
            partes, fonte = {"Patrimônio Líquido": individual[0], "Participação dos Não Controladores": individual[1]}, "do lucro da demonstração individual e do valor adicionado (7.08.04.04)"
        partes = {"3.11.01": partes.get("Patrimônio Líquido"), "3.11.02": partes.get("Participação dos Não Controladores")}
        provada = None not in partes.values() and abs(sum(partes.values()) - alvo) <= folga(dif)
        for c, v in partes.items():
            if provada and v != dre[c]:
                saida.append((c, "correct", v, abre + f". A parte dos sócios vem {fonte}", entregue))
            elif not provada:
                saida.append((c, "restrict", None, abre + ". A divisão entre os sócios não soma o lucro certo, e o documento não prova a certa", entregue))
    # O EBIT que nenhum documento confirma fica como publicado (cartão de 24/12/2026, "Manter o publicado"); ``ebit`` diz quais são, ou o documento que o confirma.
    if caso["ebit"] == "sem_prova":
        if forma not in SEM_CONTA or caso["vizinho_posterior"] or (forma == "conta_sem_prova" and fluxo):
            para(caso, "o EBIT tem prova")
    elif caso["ebit"]:
        viz = vizinho(caso, "ebit", vizinhos)
        if abs(Decimal(viz["3.11"]) - alvo) > folga(dif) or abs(Decimal(viz["3.05"]) - dre["3.05"]) > 1500:
            para(caso, "o documento não confirma o EBIT")
    elif forma in SEM_CONTA and not caso["vizinho_posterior"] and not (forma == "conta_sem_prova" and fluxo):
        para(caso, "falta dizer o que prova o EBIT")
    # O EBIT e as contas acima dele, quando só um documento posterior mostra a linha certa: vale desde a entrega dele.
    if caso["vizinho_posterior"]:
        viz = vizinho(caso, "vizinho_posterior", vizinhos)
        for c, v in primeira_errada(caso, viz, dre, alvo).items():
            if c < "3.07":
                texto = abre + f". A primeira conta errada é a {caso['conta']}: o documento {viz['documento']}, de {viz['entregue']}, traz a {c} com {mil(Decimal(viz[c]))}"
                saida.append((c, "correct", v, texto, max(entregue, viz["entregue"])))
    return quadros, "DRE", saida


def conferir_repeticoes(casos, linhas, vizinhos, lidas):
    """O valor que os outros quadros repetem também pode ser de outro período: para quando ele é o lucro de outra janela da companhia e a repetição não foi lida."""
    chave = ("documento", "consolidado", "inicio", "fim")
    leitura = {(*(r[k] for k in chave), r["outro_inicio"], r["outro_fim"]): r["leitura"] for r in lidas}
    lucros = {(r["company_id"][-6:], r["start_date"], r["end_date"], Decimal(r["analytic_value"])) for r in linhas if r["statement_type"] == "DRE" and r["account_code"] == "3.11" and r["analytic_value"]}
    lucros |= {(r["companhia"], r["inicio"], r["fim"], Decimal(r["3.11"])) for r in vizinhos}
    lucros |= {(r["companhia"], r["outro_inicio"], r["outro_fim"], Decimal(r["outro_lucro"])) for r in lidas}
    for caso in casos:
        alvo = Decimal(caso["lucro_certo"])
        repete = {leitura.get((*(caso[k] for k in chave), i, f)) for c, i, f, v in lucros
                  if c == caso["companhia"] and (i, f) != (caso["inicio"], caso["fim"]) and abs(v - alvo) <= min(1000, abs(alvo) / 1000)}
        if None in repete or (caso["forma"] == "lucro_de_outro_periodo") != ("outro_periodo" in repete or any(
                r["leitura"] == "outro_periodo" and all(r[k] == caso[k] for k in chave) for r in lidas)):
            para(caso, "o lucro provado repete o de outra janela, e repeticoes.csv não diz que ele é o certo")


def corrigir_receita(caso, linhas):
    """O custo que está dentro da receita (3.01) passa para o custo (3.02); o lucro bruto não muda."""
    quadros = janela(linhas, caso)
    dre = {r["account_code"]: r for r in quadros if r["statement_type"] == "DRE"}
    custo, valor = dre[caso["conta"]], {c: Decimal(r["analytic_value"]) for c, r in dre.items()}
    x = valor[caso["conta"]]
    if x >= 0 or not re.search(r"^(custo|despesa)", custo["account_name"], re.I) or not caso["conta"].startswith("3.01."):
        para(caso, f"{caso['conta']} não é um custo dentro da receita")
    if abs(sum(v for c, v in valor.items() if re.fullmatch(r"3\.01\.\d+", c)) - valor["3.01"]) > FOLGA or abs(valor["3.01"] + valor["3.02"] - valor["3.03"]) > FOLGA:
        para(caso, "a receita não soma as filhas, ou o lucro bruto não fecha")
    texto = f"a conta {caso['conta']} ({custo['account_name']}), {mil(x)}, está dentro da receita (3.01). A receita antes dela é {mil(valor['3.01'] - x)}, e o lucro bruto (3.03) não muda"
    return quadros, "DRE", [("3.01", "correct", valor["3.01"] - x, texto, custo["filing_date"]), ("3.02", "correct", valor["3.02"] + x, texto, custo["filing_date"])]


def corrigir_caixa(caso, linhas):
    """O caixa das operações (6.01) que não soma uma das suas parcelas; a prova é a soma dos três caixas com a variação do período."""
    quadros = [r for r in janela(linhas, caso) if r["statement_type"].startswith("DFC")]
    valor = {r["account_code"]: Decimal(r["analytic_value"]) for r in quadros}
    certo = valor["6.01.01"] + valor["6.01.02"] + valor["6.01.03"]
    if certo == valor["6.01"] or abs(certo + valor["6.02"] + valor["6.03"] + valor.get("6.04", 0) - valor["6.05"]) > FOLGA or abs(valor["6.05.02"] - valor["6.05.01"] - valor["6.05"]) > FOLGA:
        para(caso, "a soma das parcelas não fecha a variação do caixa")
    texto = (f"o caixa das operações (6.01) é {mil(valor['6.01'])}, e as parcelas dele somam {mil(certo)}: falta a conta {caso['conta']}, {mil(valor[caso['conta']])}. "
             f"Só com ela os três caixas fecham a variação do período (6.05), {mil(valor['6.05'])}, que é a dos saldos")
    return quadros, quadros[0]["statement_type"], [("6.01", "correct", certo, texto, quadros[0]["filing_date"])]


def regras():
    linhas, vizinhos, saida = ler("linhas.csv"), ler("vizinhos.csv"), []
    conferir_repeticoes([c for c in ler("casos_lucro.csv") if c["forma"]], linhas, vizinhos, ler("repeticoes.csv"))
    for c in ler("casos_lucro.csv"):
        if c["forma"]:
            conferir_semestre_velho(c, Decimal(c["lucro_publicado"]), ler("acumulado_anterior.csv"))
            conferir_reapresentacao(c, Decimal(c["lucro_publicado"]), ler("acumulado_seguinte.csv"))
    casos = [("lucro", c, corrigir_lucro(c, linhas, vizinhos)) for c in ler("casos_lucro.csv") if c["forma"]]
    casos += [("receita", c, corrigir_receita(c, linhas)) for c in ler("casos_receita.csv")]
    casos += [("caixa", c, corrigir_caixa(c, linhas)) for c in ler("casos_caixa.csv")]
    for nome, caso, (quadros, quadro, mudancas) in casos:
        for conta, acao, valor, texto, data in sorted(mudancas, key=lambda m: m[0]):
            achadas = [r for r in quadros if r["statement_type"] == quadro and r["account_code"] == conta]
            if len(achadas) != 1:
                para(caso, f"{len(achadas)} linhas da conta {conta}")
            r = achadas[0]
            regra = {"rule_id": f"{PREFIXO}{r['document_id']}_{r['canonical_id'][:18]}",
                     "match": {k: r[k] or None for k in SELETORES} | {"filing_version": int(r["filing_version"]), "consolidated": r["consolidated"] == "True"}, "action": acao}
            if acao == "correct":
                regra["corrected_value"] = f"{valor:.0f}"
            saida.append(regra | {"review_status": "approved", "reason": {"lucro": "income_contradicted_by_same_document", "receita": "cost_filed_inside_revenue",
                                                                         "caixa": "operating_cash_omits_component"}[nome],
                                  "category": "documentary_statement_review", "expected_normalized_value": f"{Decimal(r['analytic_value']):.0f}",
                                  "source_url": RAD.format(r["document_id"]), "source_sha256": r["source_sha256"],
                                  "source_location": f"{quadro}, {caso['inicio']} a {caso['fim']}: {texto}. Regra {VERSAO}", "evidence_available_date": data, "review_date": "2026-12-24"})
    if len({r["match"]["canonical_id"] for r in saida}) != len(saida):
        raise SystemExit("duas regras na mesma linha")
    # Onde lucro_dos_controladores_20261224 já esvazia a divisão entre os sócios, a mesma ação aqui seria uma segunda regra na linha.
    vazias = {r["match"]["canonical_id"] for r in json.loads(REGRAS.read_text(encoding="utf8"))["rules"] if r["rule_id"].startswith("OWNERS_ZERO_CONTRADICTED_")}
    return [r for r in saida if r["action"] != "restrict" or r["match"]["canonical_id"] not in vazias]


def main(gravar):
    novas = regras()
    catalogo = json.loads(REGRAS.read_text(encoding="utf8"))
    outras = [r for r in catalogo["rules"] if not r["rule_id"].startswith(PREFIXO)]
    ocupadas = {r["match"]["canonical_id"] for r in outras} & {r["match"]["canonical_id"] for r in novas}
    if ocupadas:
        raise SystemExit(f"{len(ocupadas)} linhas já têm outra regra curada")
    if gravar:
        REGRAS.write_text(json.dumps(catalogo | {"rules": outras + novas}, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    elif [r for r in catalogo["rules"] if r["rule_id"].startswith(PREFIXO)] != novas:
        raise SystemExit("regras_curadas.json não tem as regras que este script gera")
    print(len(novas), "regras em", len({r["match"]["document_id"] for r in novas}), "documentos")


if __name__ == "__main__":
    main("--gravar" in sys.argv[1:])
