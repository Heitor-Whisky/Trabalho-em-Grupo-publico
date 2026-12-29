"""Lucro e resultado operacional sem a parte dos minoritários: a companhia lançou essa parte numa conta de despesa operacional (3.04.xx), e o total (3.11) virou o lucro dos controladores.

O mecanismo e o critério estão em LEIA_ME.md. ``linhas.csv`` guarda as linhas dos documentos, que ``buscar.py`` tira dos dados abertos da CVM. Sem argumento, confere que
regras_curadas.json tem as regras que este script gera; com ``--gravar``, grava."""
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
PREFIXO = "NCI_IN_OPERATING_RESULT_"
# Uma linha só aceita uma regra. Estas davam aos controladores a parte certa e deixavam o total ou os minoritários vazios, ou zerados, por falta desta prova.
SUBSTITUI = ("TOTAL_IS_OWNERS_SHARE_", "OWNERS_PROVEN_BY_OTHER_DOCUMENT_", "OWNERS_CONFIRMED_BY_DOCUMENT_", "ISOLATED_QUARTER_")
RAD = "https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={}"
VERSAO = AQUI.name
SELETORES = ("company_id", "document_id", "filing_version", "statement_type", "account_code", "consolidated", "start_date", "end_date", "currency", "scale", "equity_column", "exercise_order", "canonical_id")
NOME = re.compile(r"n[ãa]o.controla|minorit", re.I)
JANELA = ("document_id", "start_date", "end_date")
FOLGA = Decimal(2000)  # arredondamento de duas parcelas em milhares
CORTE = Decimal("0.01")
PARCELA_SEM_NOME = Decimal(100_000)  # abaixo disso, um número igual pode ser coincidência
UM_DIA = timedelta(days=1)
PERTO_NO_TEMPO = timedelta(days=370)  # a janela vizinha de uma corrigida termina a até um ano dela
COLUNAS = {"total": "Patrimônio Líquido Consolidado", "controladores": "Patrimônio Líquido", "minoritarios": "Participação dos Não Controladores"}


def janelas():
    grupos = defaultdict(dict)
    with (AQUI / "linhas.csv").open(encoding="utf8", newline="") as arquivo:
        for r in csv.DictReader(arquivo):
            grupos[r["document_id"], r["start_date"], r["end_date"]][r["consolidated"], r["statement_type"], r["account_code"], r["equity_column"]] = r
    return dict(sorted(grupos.items()))


def perto(a, b, folga=FOLGA):
    return a is not None and b is not None and abs(a - b) <= folga


def mil(valor):
    return f"R$ {valor / 1000:.0f} mil"


def trimestre_isolado(janela):
    """O trimestre que não começa o exercício: o documento não traz fluxo de caixa, valor adicionado nem mutação para ele."""
    return janela[1][5:7] != "01"  # nenhuma das companhias tem exercício fora do ano civil


def ler_janela(quadros):
    """A parte dos minoritários dentro do resultado operacional e o que a prova; ou o motivo de não corrigir. ``parte`` é None quando os quadros não deixam saber qual é."""
    def valor(quadro, conta, coluna="", consolidado="True"):
        r = quadros.get((consolidado, quadro, conta, coluna))
        return Decimal(r["analytic_value"]) if r and r["analytic_value"] else None

    dre = {k[2]: Decimal(r["analytic_value"]) for k, r in quadros.items() if k[:2] == ("True", "DRE") and r["analytic_value"]}
    total, individual = dre["3.11"], valor("DRE", "3.11", consolidado="False")
    mutacao = {k: valor("DMPL", "5.05.01", c) for k, c in COLUNAS.items()}
    adicionado = next((v for v in (Decimal(r["analytic_value"]) for k, r in sorted(quadros.items()) if k[1] == "DVA" and k[2] != "7.08.04" and r["analytic_value"]) if v), None)
    dos_controladores = [nome for nome, sim in (("o lucro publicado é o da demonstração individual, que é a parte dos controladores", perto(individual, total)),
                                                ("a mutação do patrimônio traz o lucro publicado como a parte dos controladores", perto(mutacao["controladores"], total))) if sim]
    chamadas = sorted(c for c in dre if c.startswith("3.04.") and NOME.search(quadros["True", "DRE", c, ""]["account_name"]) and dre[c])
    if chamadas:
        parte = -sum(dre[c] for c in chamadas)
    elif len(dos_controladores) == 2 and mutacao["minoritarios"] and not perto(dre.get("3.10"), -mutacao["minoritarios"]) and perto(total + mutacao["minoritarios"], mutacao["total"]):
        parte = mutacao["minoritarios"]  # sem o nome, só a mutação diz quanto é
    else:
        return None, "nada_diz_que_e_dos_minoritarios"
    if abs(parte) <= FOLGA:
        return None, "parcela_ate_2_mil"
    lida = {"linha": parte, "contas": chamadas, "publicado": total, "dre": dre, "dos_controladores": dos_controladores, "individual": individual, "adicionado": adicionado}
    fluxo, lucros = valor("DFC_MI", "6.01.01.01"), {"o valor adicionado": valor("DVA", "7.08.04"), "a mutação do patrimônio": mutacao["total"]}

    def provar(parte):
        certo, larga = total + parte, max(FOLGA, abs(total + parte) * CORTE)
        # O valor adicionado às vezes repete o número da linha sem trocar o sinal: ele confirma quanto é, e a conta da DRE, de que lado entra.
        return [nome for nome, sim in (
            ("o valor adicionado traz a mesma parte dos minoritários", adicionado is not None and perto(abs(adicionado), abs(parte), larga)),
            ("a mutação do patrimônio traz a mesma parte dos minoritários", perto(mutacao["minoritarios"], parte, larga)),
            *((f"{nome} traz esse lucro total", perto(v, certo)) for nome, v in lucros.items()),
            ("o fluxo de caixa parte desse lucro total", perto(fluxo, certo) or fluxo is not None and perto(fluxo + dre.get("3.08", 0), certo, FOLGA + 1000))) if sim]

    provas = provar(parte)
    if not provas and mutacao["minoritarios"]:  # outro quadro desmente a linha
        if perto(adicionado, mutacao["minoritarios"]):  # a linha mistura outros ganhos, e os dois quadros trazem a mesma parte
            parte, provas = adicionado, provar(adicionado)
        else:
            return lida | {"parte": None, "provas": [], "porque": f"a mutação do patrimônio traz {mil(mutacao['minoritarios'])}" + (f", e o valor adicionado, {mil(adicionado)}" if adicionado else "")}, ""
    elif not provas and perto(*lucros.values()) and not perto(lucros["o valor adicionado"], total):
        return lida | {"parte": None, "provas": [], "porque": f"o valor adicionado e a mutação do patrimônio trazem outro lucro, {mil(lucros['o valor adicionado'])}"}, ""
    if not chamadas:
        iguais = [c for c in sorted(dre) if c.startswith("3.04.") and perto(dre[c], -parte, FOLGA / 2) and abs(parte) >= PARCELA_SEM_NOME]
        if iguais:
            provas.append(f"a conta {iguais[0]} da DRE ({quadros['True', 'DRE', iguais[0], '']['account_name']}) traz esse mesmo número")
        elif "o valor adicionado traz a mesma parte dos minoritários" not in provas:
            lida["falta_a_linha"] = True
    return lida | {"parte": parte, "provas": provas}, ""


def a_um_ano(fim, outro):
    return abs(date.fromisoformat(fim) - date.fromisoformat(outro)) <= PERTO_NO_TEMPO


def ler_vizinha(quadros):
    """O que a janela sem prova própria traz, se o lucro publicado é o da individual (só a parte dos controladores) e a parte dos minoritários não está noutro lugar; ou None."""
    dre = {k[2]: Decimal(r["analytic_value"]) for k, r in quadros.items() if k[:2] == ("True", "DRE") and r["analytic_value"]}
    individual, total = quadros.get(("False", "DRE", "3.11", "")), dre["3.11"]
    individual = Decimal(individual["analytic_value"]) if individual and individual["analytic_value"] else None
    if not total or not individual:
        return None
    if dre.get("3.10") and perto(abs(dre["3.10"]), abs(dre.get("3.11.02", 0))):
        return None  # está nas operações descontinuadas (3.10), que outra regra trata
    def partes(quadro, conta):
        return [Decimal(r["analytic_value"]) for k, r in sorted(quadros.items()) if k[:2] == ("True", quadro) and conta(k, r) and r["analytic_value"]]
    adicionado, mutacao = partes("DVA", lambda k, _: k[2] != "7.08.04"), partes("DMPL", lambda k, _: k[3] == COLUNAS["minoritarios"])
    com_nome = partes("DRE", lambda k, r: k[2].startswith("3.04.") and NOME.search(r["account_name"]))
    return {"linha": Decimal(0), "contas": [], "publicado": total, "dre": dre, "individual": individual, "dos_controladores": ["o lucro publicado é o da demonstração individual, que é a parte dos controladores"],
            "companhia": quadros["True", "DRE", "3.11", ""]["company_id"], "data": quadros["True", "DRE", "3.11", ""]["filing_date"], "adicionado": next((v for v in adicionado if v), None), "total_adicionado": (partes("DVA", lambda k, _: k[2] == "7.08.04") or [None])[0],
            "mutacao_em_branco": not any(mutacao), "declara_zero": all(quadro and not any(quadro) for quadro in (adicionado, mutacao, com_nome))}


def provar_vizinha(janela, v, lidas):
    """[(data, parte, prova)] na ordem em que valem: o valor adicionado do próprio documento, a mesma janela em outro documento e a conta entre acumulados e trimestre.

    A data é a da entrega que completa a prova."""
    _, inicio, fim = janela
    da_companhia = {j: o for j, o in lidas.items() if o["companhia"] == v["companhia"] and o["parte"] is not None}

    def outras(inicio, fim):
        return [(j, o) for j, o in da_companhia.items() if j[1:] == (inicio, fim)]

    def mesma(parte, publicado, ebit):
        """O publicado é o mesmo, e a parte está dentro do resultado operacional desta janela também."""
        return perto(publicado, v["publicado"]) and abs(ebit - v["dre"]["3.05"]) < max(FOLGA, abs(parte) / 2)

    provas = []
    vizinhas = [o for j, o in da_companhia.items() if o["parte"] and o["adicionado"] and a_um_ano(j[2], fim)]
    if v["adicionado"] and v["mutacao_em_branco"] and vizinhas and all((o["adicionado"] > 0) == (o["parte"] > 0) for o in vizinhas) and any(
            perto(v["total_adicionado"], t) for t in (v["publicado"], v["publicado"] + v["adicionado"])):
        provas.append((max(v["data"], min(o["data"] for o in vizinhas)), v["adicionado"],
                       "o valor adicionado traz essa parte, com o sinal que tem nas janelas vizinhas da companhia, e a mutação do patrimônio está em branco"))
    provas += [(max(v["data"], o["data"]), o["parte"], f"o documento {j[0]} traz a mesma janela, com o mesmo lucro, e nele a parte está provada")
               for j, o in outras(inicio, fim) if mesma(o["parte"], o["publicado"], o["dre"]["3.05"])]
    contas = []
    if trimestre_isolado(janela):
        anterior = (date.fromisoformat(inicio) - UM_DIA).isoformat()
        contas = [(a, b, f"o acumulado até {fim} menos o acumulado até {anterior}") for _, a in outras(f"{fim[:4]}-01-01", fim) for _, b in outras(f"{fim[:4]}-01-01", anterior)]
    else:
        for j, isolado in lidas.items():  # o trimestre seguinte, isolado, e o acumulado até ele
            if isolado["companhia"] == v["companhia"] and j[1] == (date.fromisoformat(fim) + UM_DIA).isoformat() and isolado["contas"]:
                contas += [(a, isolado | {"parte": isolado["linha"]}, f"o acumulado até {j[2]} menos o trimestre isolado de {j[1]} a {j[2]}") for _, a in outras(inicio, j[2])]
    for a, b, texto in contas:
        parte = a["parte"] - b["parte"]
        if mesma(parte, a["publicado"] - b["publicado"], a["dre"]["3.05"] - b["dre"]["3.05"]):
            provas.append((max(v["data"], a["data"], b["data"]), parte, f"{texto} dá essa parte ({mil(a['parte'])} menos {mil(b['parte'])}) e o lucro publicado"))
    return provas


def trimestre_pela_conta(janela, v, lidas):
    """O trimestre isolado que não publica nem o lucro da individual: se o acumulado menos o anterior dá o da individual, vale essa conta. O resultado operacional fica como publicado."""
    _, inicio, fim = janela
    anterior = (date.fromisoformat(inicio) - UM_DIA).isoformat()
    acumulados = {d: [o for j, o in lidas.items() if o["companhia"] == v["companhia"] and j[1:] == (f"{fim[:4]}-01-01", d) and o["parte"] is not None] for d in (fim, anterior)}
    for a in acumulados[fim]:
        for b in acumulados[anterior]:
            lucro, parte = a["publicado"] - b["publicado"], a["parte"] - b["parte"]
            if perto(lucro, v["individual"]) and abs(parte) > FOLGA:
                erro = lucro - v["publicado"]
                dre = {c: valor + (erro if c in ("3.07", "3.09", "3.11") else 0) for c, valor in v["dre"].items() if c != "3.05"}
                return v | {"publicado": lucro, "dre": dre, "linha": parte, "parte": parte, "data": max(v["data"], a["data"], b["data"]),
                            "provas": [f"o acumulado até {fim} menos o acumulado até {anterior} dá essa parte ({mil(a['parte'])} menos {mil(b['parte'])}) e o lucro da individual, e não os {mil(v['publicado'])} publicados"]}
    return None


def ler_vizinhas(grupos, lidas, fora, isoladas):
    """As janelas a até um ano de uma corrigida da mesma companhia que publicam só a parte dos controladores. Sem prova da parte, o lucro total fica vazio."""
    fins = defaultdict(set)
    for j, v in lidas.items():
        fins[v["companhia"]].add(j[2])
    candidatas = {}
    for j in fora:
        if trimestre_isolado(j) == isoladas and (v := ler_vizinha(grupos[j])) and any(a_um_ano(j[2], f) for f in fins[v["companhia"]]):
            candidatas[j] = v
    if isoladas:
        for j in [j for j, v in candidatas.items() if not perto(v["publicado"], v["individual"])]:
            if feita := trimestre_pela_conta(j, candidatas[j], lidas):
                lidas[j] = feita
                del fora[j]
    candidatas = {j: v for j, v in candidatas.items() if perto(v["publicado"], v["individual"])}
    zeradas = {(v["companhia"], *j[1:]) for j, v in candidatas.items() if v["declara_zero"]}
    antes = dict(lidas)
    for j, v in candidatas.items():
        provas = provar_vizinha(j, v, antes)
        if (v["companhia"], *j[1:]) in zeradas or provas and abs(min(provas, key=lambda p: p[0])[1]) <= FOLGA:
            fora[j] = "a_parte_e_zero_ou_ate_2_mil"
            continue
        del fora[j]
        if provas:
            data, parte, prova = min(provas, key=lambda p: p[0])  # a que fica pronta primeiro
            lidas[j] = v | {"parte": parte, "linha": parte, "provas": [prova], "data": data}
        else:
            lidas[j] = v | {"parte": None, "provas": [], "porque": "nenhum quadro diz quanto é a parte"}


def ler_todas(grupos):
    """As janelas com o erro. A que não tem a conta com o nome precisa de outro documento que traga, para a mesma janela, a mesma parte. O trimestre isolado segue os acumulados."""
    lidas, fora = {}, {}
    for janela, quadros in grupos.items():
        lida, motivo = ler_janela(quadros)
        if lida and not trimestre_isolado(janela) and not lida["provas"] and not lida["dos_controladores"]:
            lida, motivo = None, "nada_confirma"
        if lida:
            lidas[janela] = lida | {"companhia": quadros["True", "DRE", "3.11", ""]["company_id"], "data": quadros["True", "DRE", "3.11", ""]["filing_date"]}
        else:
            fora[janela] = motivo
    com_nome = {(v["companhia"], j[1], j[2], v["parte"]) for j, v in lidas.items() if v["contas"]}
    for j in [j for j, v in lidas.items() if v.get("falta_a_linha") and not any((v["companhia"], j[1], j[2]) == c[:3] and perto(v["parte"], c[3]) for c in com_nome)]:
        del lidas[j]
        fora[j] = "nada_diz_que_e_dos_minoritarios"
    ler_vizinhas(grupos, lidas, fora, isoladas=False)
    acumuladas = defaultdict(list)
    for j, v in lidas.items():
        if not trimestre_isolado(j):
            acumuladas[v["companhia"], j[2]].append((j[0], v["parte"]))
    for j in [j for j in lidas if trimestre_isolado(j)]:
        v = lidas[j]
        do_documento = [p for d, p in acumuladas[v["companhia"], j[2]] if d == j[0]]
        anterior = {p for _, p in acumuladas[v["companhia"], (date.fromisoformat(j[1]) - UM_DIA).isoformat()]}
        anterior = anterior - {None} or anterior  # a versão que não deixa saber não apaga a que prova
        v["provas"] = []
        if do_documento == [None] or None in anterior and not v["dos_controladores"]:
            v |= {"parte": None, "porque": "o acumulado do mesmo documento também não deixa saber qual é"}
        elif do_documento and None not in anterior and len(anterior) == 1:
            parte = do_documento[0] - next(iter(anterior))
            if not perto(parte, v["parte"], 2 * FOLGA):
                v["trocada"] = True
                v["parte"] = parte
            v["provas"] = [f"o acumulado do mesmo documento, {mil(do_documento[0])}, menos o do trimestre anterior, {mil(next(iter(anterior)))}"]
        elif do_documento:
            v["provas"] = ["o acumulado do mesmo documento tem a mesma conta, confirmada"]
        elif not v["dos_controladores"]:
            del lidas[j]
            fora[j] = "nada_confirma"
    ler_vizinhas(grupos, lidas, fora, isoladas=True)
    grandes = {j[0] for j, v in lidas.items() if abs(v["parte"] or v["linha"]) >= CORTE * abs(v["publicado"])}  # o documento entra quando alguma janela muda 1% ou mais
    companhias = {v["companhia"] for j, v in lidas.items() if j[0] in grandes}
    grandes |= {j[0] for j, v in lidas.items() if v["parte"] is None and v["companhia"] in companhias}  # a vizinha sem prova fica vazia, e não há parte para medir
    fora |= {j: "documento_com_diferenca_abaixo_de_1%" for j in lidas if j[0] not in grandes}
    return {j: v for j, v in lidas.items() if j[0] in grandes}, fora


def contas_certas(lida):
    """{conta: valor certo}; None na que fica vazia. O resultado operacional (3.05) que nada confirma fica como publicado."""
    parte, dre = lida["parte"], lida["dre"]
    if parte is None:
        novas = dict.fromkeys(("3.07", "3.09", "3.11", "3.11.02"))
    else:
        novas = {c: dre[c] + parte for c in ("3.05", "3.07", "3.09", "3.11") if c in dre} | {"3.11.02": parte}
    return novas | {"3.11.01": lida["publicado"]} if parte is not None or lida["dos_controladores"] else novas


def explicar(janela, lida):
    onde = f"na conta {' e '.join(lida['contas'])}, do resultado operacional," if lida["contas"] else "no resultado operacional, sem conta com o nome,"
    texto = f"DRE, {janela[1]} a {janela[2]}: a parte dos sócios não controladores foi lançada {onde} e o lucro (3.11) de {mil(lida['publicado'])} ficou sendo só a parte dos controladores. "
    if lida["parte"] is None and not lida["contas"]:
        texto += f"As janelas vizinhas da companhia têm o mesmo erro, mas {lida['porque']} nesta: o lucro total fica vazio"
    elif lida["parte"] is None:
        texto += f"A conta diz que a parte dos minoritários é {mil(lida['linha'])}, mas {lida['porque']}: o lucro total fica vazio"
    else:
        texto += f"A parte dos minoritários é {mil(lida['parte'])}, e o lucro total, {mil(lida['publicado'] + lida['parte'])}"
        texto += (", o que confirma: " if len(lida["provas"]) == 1 else ", o que confirmam: ") + "; ".join(lida["provas"]) if lida["provas"] else ", pelo nome da conta"
    return texto + "".join(f". Além disso, {p}" for p in lida["dos_controladores"][:1])


def regras(ocupadas):
    saida, grupos = [], janelas()
    lidas, fora = ler_todas(grupos)
    for janela, lida in lidas.items():
        texto = explicar(janela, lida)
        for conta, certo in sorted(contas_certas(lida).items()):
            r = grupos[janela].get(("True", "DRE", conta, ""))
            if r is None or r["analytic_value"] and Decimal(r["analytic_value"]) == certo or r["canonical_id"] in ocupadas:
                continue
            saida.append({"rule_id": f"{PREFIXO}{janela[0]}_{r['canonical_id'][:18]}",
                          "match": {k: r[k] or None for k in SELETORES} | {"filing_version": int(r["filing_version"]), "consolidated": True},
                          **({"action": "restrict"} if certo is None else {"action": "correct", "corrected_value": f"{certo:f}"}), "review_status": "approved",
                          "reason": "noncontrolling_share_filed_in_operating_result", "category": "documentary_statement_review", "expected_normalized_value": r["analytic_value"],
                          "source_url": RAD.format(janela[0]), "source_sha256": r["source_sha256"], "source_location": f"{texto}. Regra {VERSAO}",
                          "evidence_available_date": lida["data"], "review_date": "2026-12-25"})
    return saida, fora


def main(gravar):
    catalogo = json.loads(REGRAS.read_text(encoding="utf8"))
    outras = [r for r in catalogo["rules"] if not r["rule_id"].startswith(PREFIXO)]
    novas, _ = regras({r["match"].get("canonical_id") for r in outras if not r["rule_id"].startswith(SUBSTITUI)})
    if gravar:
        # A regra antiga sai da janela inteira, também da linha que já estava certa no documento e que ela mudava.
        feitas = {tuple(r["match"][k] for k in JANELA) for r in novas}
        outras = [r for r in outras if not (r["rule_id"].startswith(SUBSTITUI) and tuple(r["match"][k] for k in JANELA) in feitas)]
        REGRAS.write_text(json.dumps(catalogo | {"rules": outras + novas}, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    elif [r for r in catalogo["rules"] if r["rule_id"].startswith(PREFIXO)] != novas:
        raise SystemExit("regras_curadas.json não tem as regras que este script gera")
    print(len(novas), "regras em", len({r["match"]["document_id"] for r in novas}), "documentos")


if __name__ == "__main__":
    main("--gravar" in sys.argv[1:])
