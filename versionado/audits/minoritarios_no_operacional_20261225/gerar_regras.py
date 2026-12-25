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
SUBSTITUI = ("TOTAL_IS_OWNERS_SHARE_", "OWNERS_PROVEN_BY_OTHER_DOCUMENT_", "OWNERS_CONFIRMED_BY_DOCUMENT_")
RAD = "https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={}"
VERSAO = AQUI.name
SELETORES = ("company_id", "document_id", "filing_version", "statement_type", "account_code", "consolidated", "start_date", "end_date", "currency", "scale", "equity_column", "exercise_order", "canonical_id")
NOME = re.compile(r"n[ãa]o.controla|minorit", re.I)
JANELA = ("document_id", "start_date", "end_date")
FOLGA = Decimal(2000)  # arredondamento de duas parcelas em milhares
CORTE = Decimal("0.01")
PARCELA_SEM_NOME = Decimal(100_000)  # abaixo disso, um número igual pode ser coincidência
UM_DIA = timedelta(days=1)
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
    lida = {"linha": parte, "contas": chamadas, "publicado": total, "dre": dre, "dos_controladores": dos_controladores, "individual": individual}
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


def ler_todas(grupos):
    """As janelas com o erro. A que não tem a conta com o nome precisa de outro documento que traga, para a mesma janela, a mesma parte. O trimestre isolado segue os acumulados."""
    lidas, fora = {}, {}
    for janela, quadros in grupos.items():
        lida, motivo = ler_janela(quadros)
        if lida and not trimestre_isolado(janela) and not lida["provas"] and not lida["dos_controladores"]:
            lida, motivo = None, "nada_confirma"
        if lida:
            lidas[janela] = lida | {"companhia": quadros["True", "DRE", "3.11", ""]["company_id"]}
        else:
            fora[janela] = motivo
    com_nome = {(v["companhia"], j[1], j[2], v["parte"]) for j, v in lidas.items() if v["contas"]}
    for j in [j for j, v in lidas.items() if v.get("falta_a_linha") and not any((v["companhia"], j[1], j[2]) == c[:3] and perto(v["parte"], c[3]) for c in com_nome)]:
        del lidas[j]
        fora[j] = "nada_diz_que_e_dos_minoritarios"
    acumuladas = defaultdict(list)
    for j, v in lidas.items():
        if not trimestre_isolado(j):
            acumuladas[v["companhia"], j[2]].append((j[0], v["parte"]))
    for j in [j for j in lidas if trimestre_isolado(j)]:
        v = lidas[j]
        do_documento = [p for d, p in acumuladas[v["companhia"], j[2]] if d == j[0]]
        anterior = {p for _, p in acumuladas[v["companhia"], (date.fromisoformat(j[1]) - UM_DIA).isoformat()]}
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
    grandes = {j[0] for j, v in lidas.items() if abs(v["parte"] or v["linha"]) >= CORTE * abs(v["publicado"])}  # o documento entra quando alguma janela muda 1% ou mais
    fora |= {j: "documento_com_diferenca_abaixo_de_1%" for j in lidas if j[0] not in grandes}
    return {j: v for j, v in lidas.items() if j[0] in grandes}, fora


def contas_certas(lida):
    """{conta: valor certo}; None na que fica vazia. O resultado operacional (3.05) que nada confirma fica como publicado."""
    parte, dre = lida["parte"], lida["dre"]
    if parte is None:
        novas = dict.fromkeys(("3.07", "3.09", "3.11", "3.11.02"))
    else:
        novas = {c: dre[c] + parte for c in ("3.05", "3.07", "3.09", "3.11")} | {"3.11.02": parte}
    return novas | {"3.11.01": lida["publicado"]} if parte is not None or lida["dos_controladores"] else novas


def explicar(janela, lida):
    onde = f"na conta {' e '.join(lida['contas'])}, do resultado operacional," if lida["contas"] else "no resultado operacional, sem conta com o nome,"
    texto = f"DRE, {janela[1]} a {janela[2]}: a parte dos sócios não controladores foi lançada {onde} e o lucro (3.11) de {mil(lida['publicado'])} ficou sendo só a parte dos controladores. "
    if lida["parte"] is None:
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
            if r is None or lida["dre"].get(conta) == certo or r["canonical_id"] in ocupadas:
                continue
            saida.append({"rule_id": f"{PREFIXO}{janela[0]}_{r['canonical_id'][:18]}",
                          "match": {k: r[k] or None for k in SELETORES} | {"filing_version": int(r["filing_version"]), "consolidated": True},
                          **({"action": "restrict"} if certo is None else {"action": "correct", "corrected_value": f"{certo:f}"}), "review_status": "approved",
                          "reason": "noncontrolling_share_filed_in_operating_result", "category": "documentary_statement_review", "expected_normalized_value": r["analytic_value"],
                          "source_url": RAD.format(janela[0]), "source_sha256": r["source_sha256"], "source_location": f"{texto}. Regra {VERSAO}",
                          "evidence_available_date": r["filing_date"], "review_date": "2026-12-25"})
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
