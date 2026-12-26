"""Lucro sem a parte dos minoritários: a companhia lançou essa parte na conta 3.10, das operações descontinuadas, e o total (3.11) virou o lucro dos controladores.

O mecanismo e o critério estão em LEIA_ME.md. ``linhas.csv`` guarda as linhas dos documentos, como o preparo as lê. Sem argumento, confere que regras_curadas.json tem as
regras que este script gera; com ``--gravar``, grava."""
import csv
import json
from collections import defaultdict
from decimal import Decimal
from pathlib import Path
import re
import sys

AQUI = Path(__file__).resolve().parent
REGRAS = AQUI.parents[1] / "live" / "regras_curadas.json"
PREFIXO = "NCI_IN_DISCONTINUED_"
RAD = "https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={}"
VERSAO = AQUI.name
# Uma linha só aceita uma regra. Nestas janelas a divisão entre os sócios partia do total publicado, sem a parte dos minoritários, ou ficava vazia por falta desta prova: a regra antiga sai da janela inteira.
SUBSTITUI = ("OWNERS_FROM_EQUITY_STATEMENT_", "OWNERS_CONFIRMED_BY_DOCUMENT_", "OWNERS_ZERO_CONTRADICTED_", "OWNERS_PROVEN_BY_OTHER_DOCUMENT_")
REFEITAS = {("78753", "2018-01-01", "2018-09-30"), ("78753", "2018-07-01", "2018-09-30"), ("89460", "2018-01-01", "2018-09-30"), ("89460", "2018-07-01", "2018-09-30"),
            ("94248", "2020-01-01", "2020-03-31"), ("108323", "2020-01-01", "2020-03-31"), ("81044", "2018-01-01", "2018-06-30"), ("140884", "2023-01-01", "2023-03-31")}
SELETORES = ("company_id", "document_id", "filing_version", "statement_type", "account_code", "consolidated", "start_date", "end_date", "currency", "scale", "equity_column", "exercise_order", "canonical_id")
NOME = re.compile(r"n[ãa]o controladores|minorit[áa]ri[oa]s?|participantes em scps", re.I)
DIVISAO = "a divisão entre os sócios, que repete a parcela com o mesmo sinal"
FOLGA = Decimal(2000)  # arredondamento de duas parcelas em milhares


def janelas():
    grupos = defaultdict(dict)
    with (AQUI / "linhas.csv").open(encoding="utf8", newline="") as arquivo:
        for r in csv.DictReader(arquivo):
            grupos[r["document_id"], r["start_date"], r["end_date"]][r["consolidated"], r["statement_type"], r["account_code"], r["equity_column"]] = r
    return grupos


def perto(a, b):
    return a is not None and b is not None and abs(a - b) <= FOLGA


def ler_janela(quadros):
    """A parcela dos minoritários dentro da 3.10 e o que prova que ela é deles, ou o motivo de não corrigir."""
    def valor(quadro, conta, coluna="", consolidado="True"):
        r = quadros.get((consolidado, quadro, conta, coluna))
        return Decimal(r["analytic_value"]) if r and r["analytic_value"] else None

    dre = {k[2]: Decimal(r["analytic_value"]) for k, r in quadros.items() if k[:2] == ("True", "DRE") and r["analytic_value"]}
    if not dre.get("3.10"):
        return None, "sem_valor_na_descontinuada"
    if not perto(dre["3.09"] + dre["3.10"], dre["3.11"]):
        return None, "a_soma_nao_fecha"
    adicionado, fluxo = valor("DVA", "7.08.04"), valor("DFC_MI", "6.01.01.01")
    mutacao = [valor("DMPL", "5.05.01", c) for c in ("Patrimônio Líquido Consolidado", "Patrimônio Líquido", "Participação dos Não Controladores")]
    individual = valor("DRE", "3.11", consolidado="False")
    igual = perto(individual, dre["3.11"])
    divisao = [dre.get("3.11.01"), dre.get("3.11.02")]
    # Quando o publicado já soma as duas partes, a 3.10 é mesmo de operação descontinuada, ainda que uma conta dentro dela fale dos minoritários.
    if not igual and all(divisao) and perto(sum(divisao), dre["3.11"]) and perto(individual, divisao[0]):
        return None, "o_publicado_ja_soma_as_duas_partes"
    nomes = {c: quadros["True", "DRE", c, ""]["account_name"] for c in dre if c.startswith("3.10.")}
    chamadas = [c for c in nomes if NOME.search(nomes[c]) and dre[c]]
    candidatas = [(sum(dre[c] for c in chamadas), " e ".join(chamadas), chamadas)] if chamadas else [(dre[c], c, []) for c in ("3.10", "3.10.01", "3.10.02") if dre.get(c)]
    for parcela, conta, chamadas in candidatas:
        if abs(parcela) <= FOLGA:
            continue
        certo, provas = dre["3.11"] - parcela, []
        if chamadas:
            provas.append("o nome da conta (" + "; ".join(nomes[c] for c in chamadas) + ")")
        if perto(valor("DVA", "7.08.04.04"), -parcela):
            provas.append("o valor adicionado (7.08.04.04)")
        if perto(valor("DMPL", "5.05.01", "Participação dos Não Controladores"), -parcela) and perto(valor("DMPL", "5.05.01", "Patrimônio Líquido Consolidado"), certo):
            provas.append("a mutação do patrimônio (5.05.01)")
        if perto(dre.get("3.11.02"), parcela) and perto(dre.get("3.11.01"), certo) or perto(dre.get("3.11.01"), parcela) and perto(dre.get("3.11.02"), certo):
            provas.append(DIVISAO)
        tres = all(map(perto, mutacao, (certo, dre["3.11"], -parcela)))
        if not provas or provas == [DIVISAO] and not igual:  # sozinha, a divisão pode ser a de uma operação descontinuada de verdade
            continue
        # O total certo soma as duas partes. Outro quadro confirma a dos controladores ou o próprio total, a individual não desmente a dos controladores, e nenhum terceiro
        # valor aparece em dois quadros.
        confirma = [nome for nome, sim in (
            ("o lucro da demonstração individual é igual à parte dos controladores", igual),
            ("a mutação do patrimônio traz a mesma parte dos controladores", perto(mutacao[1], dre["3.11"])),
            ("o valor adicionado traz o mesmo lucro total", perto(adicionado, certo)), ("o fluxo de caixa parte do mesmo lucro total", perto(fluxo, certo))) if sim]
        if individual is not None and not igual and not tres or perto(adicionado, fluxo) and not perto(adicionado, certo) and not perto(adicionado, dre["3.11"]):
            confirma = []
        return {"parcela": parcela, "conta": conta, "provas": provas, "confirma": confirma, "controladores": igual, "publicado": dre["3.11"], "certo": certo, "dre": dre,
                "novas": {"3.10": dre["3.10"] - parcela, "3.11": certo, "3.11.01": dre["3.11"], "3.11.02": -parcela}}, ""
    return None, "nada_diz_que_e_dos_minoritarios"


def mil(valor):
    return f"R$ {valor / 1000:.0f} mil"


def regras(ocupadas):
    saida, fora = [], []
    for (documento, inicio, fim), quadros in sorted(janelas().items()):
        lida, motivo = ler_janela(quadros)
        if not lida:
            fora.append((documento, inicio, fim, motivo))
            continue
        texto = (f"DRE, {inicio} a {fim}: a parte dos sócios não controladores, {mil(-lida['parcela'])}, foi lançada na conta {lida['conta']}, das operações descontinuadas, e o lucro (3.11) "
                 f"de {mil(lida['publicado'])} ficou sem ela. Mostram de quem é a parcela: {'; '.join(lida['provas'])}. ")
        texto += f"O lucro total é {mil(lida['certo'])}: {'; '.join(lida['confirma'])}" if lida["confirma"] else "Nenhum outro quadro confirma o lucro total, que fica vazio"
        if not lida["confirma"] and lida["controladores"]:
            texto += ". A parte dos controladores é o lucro da demonstração individual"
        for conta, valor in lida["novas"].items():
            r = quadros.get(("True", "DRE", conta, ""))
            provada = lida["confirma"] or conta == "3.11.01" and lida["controladores"]
            if r is None or lida["dre"].get(conta) == valor and provada or r["canonical_id"] in ocupadas:
                continue
            saida.append({"rule_id": f"{PREFIXO}{documento}_{r['canonical_id'][:18]}",
                          "match": {k: r[k] or None for k in SELETORES} | {"filing_version": int(r["filing_version"]), "consolidated": True},
                          **({"action": "correct", "corrected_value": f"{valor:.0f}"} if provada else {"action": "restrict"}), "review_status": "approved", "reason": "noncontrolling_share_filed_as_discontinued",
                          "category": "documentary_statement_review", "expected_normalized_value": f"{Decimal(r['analytic_value']):.0f}", "source_url": RAD.format(documento),
                          "source_sha256": r["source_sha256"], "source_location": f"{texto}. Regra {VERSAO}", "evidence_available_date": r["filing_date"], "review_date": "2026-12-24"})
    return saida, fora


def sai(r):
    return r["rule_id"].startswith(SUBSTITUI) and r["match"]["consolidated"] and tuple(r["match"].get(k) for k in ("document_id", "start_date", "end_date")) in REFEITAS


def main(gravar):
    catalogo = json.loads(REGRAS.read_text(encoding="utf8"))
    outras = [r for r in catalogo["rules"] if not r["rule_id"].startswith(PREFIXO) and not sai(r)]
    novas, fora = regras({r["match"]["canonical_id"] for r in outras})
    if gravar:
        REGRAS.write_text(json.dumps(catalogo | {"rules": outras + novas}, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    elif [r for r in catalogo["rules"] if r["rule_id"].startswith(PREFIXO)] != novas:
        raise SystemExit("regras_curadas.json não tem as regras que este script gera")
    print(len(novas), "regras em", len({r["match"]["document_id"] for r in novas}), "documentos")
    for janela in fora:
        print("fica como está:", *janela)


if __name__ == "__main__":
    main("--gravar" in sys.argv[1:])
