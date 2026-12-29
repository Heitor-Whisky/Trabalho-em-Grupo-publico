"""Lucro total (3.11) que a soma das partes dos sócios e a mutação do patrimônio do mesmo documento desmentem.

O mecanismo e o critério estão em LEIA_ME.md. ``linhas.csv`` guarda as linhas dos documentos, como o preparo as lê. Sem argumento, confere que regras_curadas.json tem as regras que
este script gera; com ``--gravar``, grava."""
import csv
import json
from collections import defaultdict
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path
import sys

AQUI = Path(__file__).resolve().parent
REGRAS = AQUI.parents[1] / "live" / "regras_curadas.json"
PREFIXO = "TOTAL_NOT_OWNERS_SUM_"
SUBSTITUI = ("OWNERS_PROVEN_BY_OTHER_DOCUMENT_",)  # davam aos controladores a parte certa e deixavam a dos minoritários vazia, por falta do total; uma linha só aceita uma regra
RAD = "https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={}"
VERSAO = AQUI.name
SELETORES = ("company_id", "document_id", "filing_version", "statement_type", "account_code", "consolidated", "start_date", "end_date", "currency", "scale", "equity_column", "exercise_order", "canonical_id")
CONSOLIDADO, CONTROLADORES, MINORITARIOS = "Patrimônio Líquido Consolidado", "Patrimônio Líquido", "Participação dos Não Controladores"
JANELA = ("document_id", "start_date", "end_date")
FOLGA = Decimal(2000)  # arredondamento de duas parcelas em milhares
CORTE = Decimal("0.01")


def janelas():
    """({janela: quadros}, {(documento, data): saldo dos minoritários no balanço})"""
    grupos, saldos = defaultdict(dict), {}
    with (AQUI / "linhas.csv").open(encoding="utf8", newline="") as arquivo:
        for r in csv.DictReader(arquivo):
            if r["statement_type"] == "BPP":
                saldos[r["document_id"], r["end_date"]] = Decimal(r["analytic_value"])
                continue
            grupos[r["document_id"], r["start_date"], r["end_date"]][r["consolidated"], r["statement_type"], r["account_code"], r["equity_column"]] = r
    return dict(sorted(grupos.items())), saldos


def vespera(dia):
    return (date.fromisoformat(dia) - timedelta(days=1)).isoformat()


def perto(a, b):
    return a is not None and b is not None and abs(a - b) <= FOLGA


def mil(valor):
    return f"R$ {valor / 1000:.0f} mil"


def valores(quadros):
    return {k: Decimal(r["analytic_value"]) for k, r in quadros.items() if r["analytic_value"]}


def dre(quadros):
    return {k[2]: v for k, v in valores(quadros).items() if k[:2] == ("True", "DRE")}


def ler_acumulado(quadros, variacao=None):
    """O lucro da individual, que é a parte dos controladores, mais a dos minoritários; os quadros que trazem esse total. None quando o publicado não é desmentido."""
    v = valores(quadros)
    individual, mutacao = v.get(("False", "DRE", "3.11", "")), {c: v.get(("True", "DMPL", "5.05.01", c)) for c in (CONSOLIDADO, CONTROLADORES, MINORITARIOS)}
    if individual is None or not perto(individual, mutacao[CONTROLADORES]):
        return None
    adicionado = v.get(("True", "DVA", "7.08.04", ""))
    parte = mutacao[MINORITARIOS] or v.get(("True", "DVA", "7.08.04.04", "")) or Decimal(0)
    certo, publicado = individual + parte, dre(quadros)
    if perto(certo, publicado["3.11"]):
        return None
    provas = [nome for nome, sim in (
        ("a mutação do patrimônio", perto(mutacao[CONSOLIDADO], certo)), ("o valor adicionado", perto(adicionado, certo)),
        ("a soma das partes publicadas (3.11.01 e 3.11.02)", perto(publicado.get("3.11.01", 0) + publicado.get("3.11.02", 0), certo)),
        ("a variação do saldo dos minoritários no balanço, que é a parte deles", parte != 0 and variacao == parte)) if sim]
    return {"certo": certo, "controladores": individual, "parte": parte, "provas": provas} if provas else None


def ler_todas(grupos, saldos):
    """{janela: leitura}. O total precisa de dois quadros, ou de um e de outro documento que o traga com dois. O trimestre isolado segue os acumulados."""
    variacao = {j: saldos[j[0], j[2]] - saldos[j[0], vespera(j[1])] for j in grupos if (j[0], j[2]) in saldos and (j[0], vespera(j[1])) in saldos}
    lidas = {j: lida | {"companhia": q["True", "DRE", "3.11", ""]["company_id"]} for j, q in grupos.items() if (lida := ler_acumulado(q, variacao.get(j)))}
    provadas = {(v["companhia"], j[1], j[2], v["certo"]): j[0] for j, v in lidas.items() if len(v["provas"]) >= 2}
    for j, v in list(lidas.items()):
        if len(v["provas"]) < 2:
            irmao = next((d for (c, a, b, certo), d in provadas.items() if (c, a, b) == (v["companhia"], j[1], j[2]) and perto(certo, v["certo"])), None)
            if irmao is None:
                del lidas[j]
            else:
                v["provas"].append(f"o documento {irmao}, com a mesma janela")
    for j, q in grupos.items():
        do_ano = next((v for k, v in lidas.items() if k[0] == j[0] and k[2] == j[2] and k[1] < j[1]), None)
        if not do_ano:
            continue
        individual, publicado = valores(q).get(("False", "DRE", "3.11", "")), dre(q)
        anterior = next((v for k, v in lidas.items() if v["companhia"] == do_ano["companhia"] and k[2] == vespera(j[1]) and "inicio" not in v), None)
        if anterior:
            certo, dono = do_ano["certo"] - anterior["certo"], do_ano["controladores"] - anterior["controladores"]
            prova = f"o acumulado do mesmo documento, {mil(do_ano['certo'])}, menos o do trimestre anterior, {mil(anterior['certo'])}"
        else:
            certo, dono = publicado["3.11.01"] + publicado["3.11.02"], publicado["3.11.01"]
            prova = "a soma das partes publicadas (3.11.01 e 3.11.02), como no acumulado do mesmo documento"
        if individual is None or not perto(dono, individual):
            raise SystemExit(f"{j}: a parte dos controladores no trimestre não é o lucro da individual")
        if not perto(certo, publicado["3.11"]):
            lidas[j] = {"certo": certo, "controladores": individual, "parte": certo - individual, "provas": [prova], "companhia": do_ano["companhia"], "inicio": j[1]}
    # O exercício entra quando algum período dele muda 1% ou mais: corrigir só uma das parcelas dos doze meses criaria outro erro.
    grandes = {(v["companhia"], j[2][:4]) for j, v in lidas.items() if abs(v["certo"] - dre(grupos[j])["3.11"]) >= CORTE * abs(v["certo"])}
    return {j: v for j, v in lidas.items() if (v["companhia"], j[2][:4]) in grandes}


def contas_certas(lida, quadros):
    """{conta: valor}; None na que fica vazia. Como na regra das contas que o documento desmente: o resultado antes do imposto fica quando o fluxo de caixa o confirma,
    e as contas entre ele e o total, que não se sabe qual errou, ficam vazias."""
    publicado, fluxo = dre(quadros), valores(quadros).get(("True", "DFC_MI", "6.01.01.01", ""))
    novas = {"3.11": lida["certo"], "3.11.01": lida["controladores"], "3.11.02": lida["parte"]}
    if perto(publicado["3.09"], lida["certo"]):
        return novas | {"3.10": None}  # as continuadas já dão o total: a descontinuada foi somada duas vezes
    if not perto(fluxo, publicado["3.07"]):
        novas["3.07"] = None
    return novas | {"3.08": None, "3.09": None, "3.10": None}


def regras(ocupadas):
    (grupos, saldos), saida = janelas(), []
    lidas = ler_todas(grupos, saldos)
    for janela, lida in lidas.items():
        quadros = grupos[janela]
        publicado = dre(quadros)
        texto = (f"DRE, {janela[1]} a {janela[2]}: o lucro (3.11) é {mil(publicado['3.11'])} na demonstração do resultado, mas a parte dos controladores, que é o lucro da individual, "
                 f"{mil(lida['controladores'])}, mais a dos minoritários, {mil(lida['parte'])}, dá {mil(lida['certo'])}. Trazem esse total: {'; '.join(lida['provas'])}. ")
        texto += ("O resultado das operações continuadas (3.09) já é esse total, e a conta 3.10 foi somada de novo" if perto(publicado["3.09"], lida["certo"])
                  else "O documento não mostra qual conta acima do lucro está errada, e as que nada confirma ficam vazias")
        for conta, certo in sorted(contas_certas(lida, quadros).items()):
            r = quadros.get(("True", "DRE", conta, ""))
            if r is None or publicado.get(conta) == certo or r["canonical_id"] in ocupadas:
                continue
            saida.append({"rule_id": f"{PREFIXO}{janela[0]}_{r['canonical_id'][:18]}",
                          "match": {k: r[k] or None for k in SELETORES} | {"filing_version": int(r["filing_version"]), "consolidated": True},
                          **({"action": "restrict"} if certo is None else {"action": "correct", "corrected_value": f"{certo:f}"}), "review_status": "approved",
                          "reason": "total_contradicted_by_owners_sum", "category": "documentary_statement_review", "expected_normalized_value": r["analytic_value"],
                          "source_url": RAD.format(janela[0]), "source_sha256": r["source_sha256"], "source_location": f"{texto}. Regra {VERSAO}",
                          "evidence_available_date": r["filing_date"], "review_date": "2026-12-25"})
    return saida


def main(gravar):
    catalogo = json.loads(REGRAS.read_text(encoding="utf8"))
    outras = [r for r in catalogo["rules"] if not r["rule_id"].startswith(PREFIXO)]
    novas = regras({r["match"].get("canonical_id") for r in outras if not r["rule_id"].startswith(SUBSTITUI)})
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
