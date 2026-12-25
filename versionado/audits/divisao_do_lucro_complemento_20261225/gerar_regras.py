"""Gera as regras curadas do complemento da divisão do lucro entre controladores e minoritários (cartões de 24 e 25/12/2026).

Uso: python versionado/audits/divisao_do_lucro_complemento_20261225/gerar_regras.py [--gravar]

O mecanismo e a decisão de cada critério estão em LEIA_ME.md. ``janelas.csv`` traz as janelas consolidadas a corrigir, tiradas das tabelas liberadas de todas as companhias e todas as
versões. O script aplica os critérios a cada linha, sem lista à mão, e para se uma linha não atende a nenhum. Sem ``--gravar`` só confere que as regras de regras_curadas.json são as
que ele gera.
"""
import csv
import json
import sys
from collections import Counter
from decimal import Decimal
from pathlib import Path

PASTA = Path(__file__).resolve().parent
RAIZ = PASTA.parents[2]
REGRAS = RAIZ / "versionado/live/regras_curadas.json"
PREFIXO, PREFIXO_VAZIO = PREFIXOS = ("OWNERS_CONFIRMED_BY_DOCUMENT_", "PROFIT_BLANK_QUARTER_")
VERSAO = "divisao_do_lucro_complemento_20261225"
RAD = "https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={}"
FOLGA = 2000  # reais: cada demonstração arredonda em milhares por si
SOMA = 4000  # reais: uma conta com três arredondamentos
EXATA = 1000  # reais: a confirmação exata só admite a última casa do milhar
VALORES = ("total", "controladores", "minoritarios", "individual", "dmpl_controladores", "dmpl_minoritarios", "dmpl_minoritarios_max", "balanco_minoritarios_max", "balanco_fim",
           "balanco_inicio", "acumulado_total", "acumulado_controladores", "acumulado_minoritarios", "acumulado_individual", "acumulado_dmpl_controladores",
           "acumulado_dmpl_minoritarios", "anterior_total", "anterior_dmpl_controladores", "outro_total", "outro_controladores", "outro_minoritarios", "outro_individual")
MUTACAO, TRIMESTRE, DIFERENCA = "mutação do patrimônio", "trimestre", "trimestre por diferença"
PARTIDO = "lucro partido sem minoritários"
TROCADAS, LINHA, DMPL, BALANCO = "linhas trocadas", "a outra linha da DRE", "os minoritários da DMPL", "a variação dos minoritários no balanço"
ZERADO = "trimestre todo zerado"
REPETIDA = "a mesma janela provada em outro documento"


def converter(linhas):
    return [r | {k: Decimal(r[k]) if r[k] else None for k in VALORES} for r in linhas]


def ler():
    with open(PASTA / "janelas.csv", encoding="utf8", newline="") as f:
        return converter(csv.DictReader(f))


def perto(a, b, folga=FOLGA):
    return a is not None and b is not None and abs(a - b) <= folga


def provada_pela_dmpl(total, individual, dos_controladores, dos_minoritarios, nos_saldos):
    """A regra do cartão "Usar a mutação do patrimônio": a DMPL soma o total, o lucro individual confirma, e o branco dos minoritários não esconde minoritários de verdade."""
    dos_minoritarios = dos_minoritarios or Decimal(0)
    return perto(None if dos_controladores is None else dos_controladores + dos_minoritarios, total, SOMA) and perto(individual, dos_controladores) and bool(dos_minoritarios or not nos_saldos)


def errada_pela_dmpl(total, publicado, outros, dos_controladores, dos_minoritarios, nos_saldos):
    """Com a DMPL provada, a DRE discorda dela. Não conta a soma que só falha pelos minoritários, nem as duas linhas zeradas de quem não tem minoritários: o motor já as resolve."""
    dos_minoritarios = dos_minoritarios or Decimal(0)
    if perto(publicado, dos_controladores) and perto(outros, dos_minoritarios):
        return False
    if dos_minoritarios and abs(dos_controladores + dos_minoritarios - total) >= abs(dos_minoritarios) and perto(publicado, dos_controladores, SOMA):
        return False
    return bool(publicado or outros or nos_saldos)


def motivo(r):
    """A prova do próprio documento; sem ela, a de outro documento da companhia que publica a mesma janela com os mesmos quatro números e foi corrigido."""
    qual = motivo_do_documento(r)
    if qual or not r["outro_documento"]:
        return qual
    iguais = all(perto(r[k], r["outro_" + k], 1) for k in ("total", "controladores", "minoritarios", "individual"))
    return REPETIDA if iguais and not a_dmpl_repete_a_dre(r) else ""


def a_dmpl_repete_a_dre(r):
    """A DMPL do documento, ou a de outro da companhia na mesma janela, traz a parte dos controladores publicada: duas demonstrações contra a individual."""
    return r["dmpl_repete_a_dre_em_outro_documento"] == "sim" or bool(r["dmpl_controladores"]) and perto(r["dmpl_controladores"], r["controladores"])


def motivo_do_documento(r):
    total, deles, outros, individual = r["total"], r["controladores"], r["minoritarios"], r["individual"]
    anterior = None if r["acumulado_total"] is None or r["anterior_total"] is None else r["acumulado_total"] - r["anterior_total"]
    if not total:
        zerado = not deles and not outros and anterior is not None and abs(anterior) > SOMA and r["acumulado_total"] and not individual
        return ZERADO if zerado else ""
    if not individual:
        return ""
    sobra, zeradas = total - individual, not deles and not outros
    nos_saldos = bool(r["dmpl_minoritarios_max"] or r["balanco_minoritarios_max"] or r["minoritarios_em_documento_vizinho"])
    if perto(deles, individual) and perto(outros, sobra):
        return ""
    if provada_pela_dmpl(total, individual, r["dmpl_controladores"], r["dmpl_minoritarios"], nos_saldos):
        return MUTACAO if errada_pela_dmpl(total, deles, outros, r["dmpl_controladores"], r["dmpl_minoritarios"], nos_saldos) else ""
    if r["dmpl_controladores"] is None and perto(anterior, total, SOMA):
        do, dn = r["acumulado_dmpl_controladores"], r["acumulado_dmpl_minoritarios"]
        provado = provada_pela_dmpl(r["acumulado_total"], r["acumulado_individual"], do, dn, nos_saldos)
        corrigido = r["acumulado_ja_corrigido"] or (
            provado and errada_pela_dmpl(r["acumulado_total"], r["acumulado_controladores"], r["acumulado_minoritarios"], do, dn, nos_saldos))
        if corrigido and (perto(sobra, Decimal(0)) or (dn and any(perto(abs(sobra), abs(x)) for x in (deles, outros)))):
            return TRIMESTRE
        if provado and not zeradas and not perto(deles, individual, SOMA) and r["anterior_dmpl_controladores"] is not None and perto(do - r["anterior_dmpl_controladores"], individual, SOMA):
            return DIFERENCA
    if perto(deles, individual, SOMA) or a_dmpl_repete_a_dre(r):
        return ""
    if perto(total, individual):
        return PARTIDO if not zeradas and not nos_saldos else ""
    if perto(deles, sobra, EXATA) and perto(outros, individual):
        return TROCADAS
    if abs(sobra) <= SOMA:
        return ""
    if perto(outros, sobra, EXATA):
        return LINHA
    if perto(r["dmpl_minoritarios"], sobra, EXATA):
        return DMPL
    if r["balanco_inicio"] is not None and r["balanco_fim"] is not None and perto(r["balanco_fim"] - r["balanco_inicio"], sobra, EXATA):
        return BALANCO
    return ""


def classificar(janelas):
    return [(motivo(r), r) for r in janelas]


def mil(valor):
    return f"R$ {valor / 1000:.0f} mil"


def prova(motivo, r):
    individual, sobra = mil(r["individual"] or Decimal(0)), mil(r["total"] - (r["individual"] or Decimal(0)))
    if motivo == ZERADO:
        return (f"as três linhas do trimestre estão zeradas, e o acumulado do mesmo documento ({mil(r['acumulado_total'])}) menos o anterior ({mil(r['anterior_total'])}, documento "
                f"{r['anterior_documento']}) dá {mil(r['acumulado_total'] - r['anterior_total'])}: a companhia não preencheu o trimestre. Fica vazio.")
    return f"lucro da demonstração individual de {individual}. " + {
        MUTACAO: lambda: f"DMPL consolidada, 5.05.01: controladores {mil(r['dmpl_controladores'])} e minoritários {mil(r['dmpl_minoritarios'] or Decimal(0))}, que somam o total.",
        TRIMESTRE: lambda: "No acumulado do mesmo documento, a DMPL e a individual provam a mesma troca.",
        DIFERENCA: lambda: (f"A parte dos controladores na DMPL do acumulado ({mil(r['acumulado_dmpl_controladores'])}) menos a do acumulado anterior "
                            f"({mil(r['anterior_dmpl_controladores'])}, documento {r['anterior_dmpl_documento']}) dá o mesmo valor."),
        PARTIDO: lambda: "Ele é igual ao total, e nenhum documento da companhia traz minoritários no patrimônio até um ano antes ou depois: tudo é dos controladores.",
        TROCADAS: lambda: f"Ele está na linha dos minoritários, e o resto do lucro ({sobra}) está na dos controladores: as linhas estão trocadas.",
        LINHA: lambda: f"O resto do lucro, {sobra}, é o valor que a própria DRE dá aos minoritários.",
        DMPL: lambda: f"O resto do lucro, {sobra}, é o valor que a DMPL dá aos minoritários (5.05.01).",
        BALANCO: lambda: (f"O resto do lucro, {sobra}, é a variação do patrimônio dos minoritários no balanço (2.03.09), de {mil(r['balanco_inicio'])} para {mil(r['balanco_fim'])}."),
        REPETIDA: lambda: (f"O documento {r['outro_documento']}, entregue em {r['outra_entrega']}, publica a mesma janela com os mesmos valores, e nele a divisão se prova. "
                           "A regra vale desde a entrega do mais recente dos dois."),
    }[motivo]()


def regras(ocupadas=frozenset()):
    """As regras das janelas, menos as que têm uma das linhas em ``ocupadas`` (canonical_id com outra regra curada)."""
    saida = []
    for qual, r in classificar(ler()):
        if not qual:
            raise SystemExit(f"janela sem critério: {r['document_id']} {r['start_date']} {r['end_date']}")
        if {r["id_total"], r["id_controladores"], r["id_minoritarios"]} & ocupadas:
            continue
        onde = (f"DRE consolidada, {r['start_date']} a {r['end_date']}: lucro de {mil(r['total'])}, 3.11.01 de {mil(r['controladores'])} e 3.11.02 de {mil(r['minoritarios'])}. "
                f"Prova ({qual}): {prova(qual, r)} Regra {VERSAO}")
        individual = r["individual"]
        linhas = [("3.11.01", r["controladores"], individual, r["id_controladores"]), ("3.11.02", r["minoritarios"], r["total"] - (individual or 0), r["id_minoritarios"])]
        if qual == ZERADO:
            linhas.insert(0, ("3.11", r["total"], None, r["id_total"]))
        for conta, publicado, novo, linha in linhas:
            if qual != ZERADO and publicado == novo:
                continue
            if qual == ZERADO:
                acao = {"action": "restrict", "reason": "quarter_left_blank_as_zero_contradicted_by_year_to_date", "category": "documentary_contradiction"}
            else:
                acao = {"action": "correct", "corrected_value": format(novo, "f"), "reason": "owners_profit_confirmed_by_other_document_same_window" if qual == REPETIDA else "owners_profit_confirmed_by_same_document", "category": "documentary_attribution_review"}
            match = {k: r[k] for k in ("company_id", "document_id")} | {"filing_version": int(r["filing_version"]), "statement_type": "DRE", "account_code": conta, "consolidated": True}
            match |= {k: r[k] for k in ("start_date", "end_date", "currency", "scale")} | {"equity_column": None, "exercise_order": r["exercise_order"], "canonical_id": linha}
            saida.append({"rule_id": f"{PREFIXO_VAZIO if qual == ZERADO else PREFIXO}{r['document_id']}_{linha[:18]}", "match": match, **acao, "review_status": "approved",
                          "expected_normalized_value": format(publicado, "f"), "source_url": RAD.format(r["document_id"]), "source_sha256": r["source_sha256"], "source_location": onde,
                          "evidence_available_date": max(r["filing_date"], r["outra_entrega"]) if qual == REPETIDA else r["filing_date"], "review_date": "2026-12-25"})
    return saida


def main(argumentos):
    catalogo = json.loads(REGRAS.read_text(encoding="utf8"))
    antigas = [r for r in catalogo["rules"] if not r["rule_id"].startswith(PREFIXOS)]
    novas = regras({r["match"].get("canonical_id") for r in antigas})
    if "--gravar" in argumentos:
        REGRAS.write_text(json.dumps(catalogo | {"rules": antigas + novas}, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    elif [r for r in catalogo["rules"] if r["rule_id"].startswith(PREFIXOS)] != novas:
        raise SystemExit("regras_curadas.json não tem as regras que este script gera")
    print(len(novas), "regras em", len({(r["match"]["document_id"], r["match"]["filing_version"]) for r in novas}), "documentos de", len({r["match"]["company_id"] for r in novas}), "companhias")
    print(dict(Counter(m for m, _ in classificar(ler()))))


if __name__ == "__main__":
    main(sys.argv[1:])
