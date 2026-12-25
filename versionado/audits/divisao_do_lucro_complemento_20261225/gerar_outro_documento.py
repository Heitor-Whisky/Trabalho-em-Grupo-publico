"""Gera as regras curadas da divisão do lucro provada por outro documento da mesma companhia (revisão de 25/12/2026).

Uso: python versionado/audits/divisao_do_lucro_complemento_20261225/gerar_outro_documento.py [--gravar]

O mecanismo está em LEIA_ME.md. ``outro_documento.csv`` traz uma linha por janela, com os números do documento errado e os do que serve de prova, tirados das tabelas liberadas. O
script confere a prova em cada linha e para se uma não atende. Sem ``--gravar`` só confere que as regras de regras_curadas.json são as que ele gera.
"""
import csv
import json
import sys
from decimal import Decimal
from pathlib import Path

PASTA = Path(__file__).resolve().parent
RAIZ = PASTA.parents[2]
REGRAS = RAIZ / "versionado/live/regras_curadas.json"
PREFIXO = "OWNERS_PROVEN_BY_OTHER_DOCUMENT_"
RAD = "https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={}"
FOLGA = 2000  # reais: cada demonstração arredonda em milhares por si
SOMA = 4000  # reais: uma conta com três arredondamentos
EXATA = 1000  # reais: a última casa do milhar
CONTAS = ("total", "controladores", "minoritarios", "individual")
VALORES = CONTAS + ("dmpl_controladores", "dmpl_minoritarios", "balanco_inicio", "balanco_fim", "balanco_minoritarios_max", "dmpl_minoritarios_max") + tuple(
    f"{de}_{conta}" for de in ("prova", "trimestre") for conta in CONTAS)


def converter(linhas):
    return [r | {k: Decimal(r[k]) if r[k] else None for k in VALORES} for r in linhas]


def ler():
    with open(PASTA / "outro_documento.csv", encoding="utf8", newline="") as f:
        return converter(csv.DictReader(f))


def perto(a, b, folga):
    return a is not None and b is not None and abs(a - b) <= folga


def divisao_certa(r, de):
    """O documento de prova dá aos controladores o lucro individual, e aos minoritários, o resto."""
    return perto(r[de + "_controladores"], r[de + "_individual"], EXATA) and perto(r[de + "_minoritarios"], r[de + "_total"] - r[de + "_individual"], EXATA)


def em_reais(r, conta):
    """O valor em reais. Onde a escala declarada está errada, o catálogo da v17 já multiplica as linhas por ``escala_do_catalogo`` (ITR 130096)."""
    return r[conta] * int(r["escala_do_catalogo"] or 1)


def provada(r):
    """Outro documento traz a mesma janela (ou o acumulado e o trimestre seguinte, cuja diferença é a janela; ou o acumulado anterior, que se tira do acumulado deste documento) com o mesmo
    total e o mesmo individual, e a divisão certa. Não vale onde a mutação do patrimônio do próprio documento confirma a parte publicada: são duas demonstrações contra a individual. Partes em branco (zero nas duas, com lucro no total) entram,
    salvo se o balanço do próprio documento mostra que não há minoritários: aí o motor já resolve."""
    if perto(r["controladores"], r["individual"], SOMA):
        return False
    if not (r["controladores"] or r["minoritarios"]) and r["balanco_fim"] == 0:  # o motor já passa o total aos controladores (owners_total_without_nci)
        return False
    if r["dmpl_controladores"] and perto(r["dmpl_controladores"], r["controladores"], FOLGA):
        return False
    if r["modo"] == "janela":
        iguais = all(perto(r["prova_" + k], em_reais(r, k), FOLGA) for k in ("total", "individual"))
        return iguais and divisao_certa(r, "prova")
    iguais = all(perto(r["prova_" + k] - r["trimestre_" + k], em_reais(r, k), FOLGA) for k in ("total", "individual"))
    return iguais and divisao_certa(r, "prova") and divisao_certa(r, "trimestre")


def minoritarios(r):
    """O valor da linha dos minoritários: o resto do lucro. None se o próprio documento o desmente: resto zero com minoritários no patrimônio, ou outra parte deles na mutação."""
    resto = r["total"] - r["individual"]
    if abs(resto) <= FOLGA and (r["balanco_minoritarios_max"] or r["dmpl_minoritarios_max"]):
        return None
    if r["dmpl_controladores"] and not perto(r["dmpl_minoritarios"] or Decimal(0), resto, SOMA):
        return None
    return resto


def mil(valor):
    return f"R$ {valor / 1000:.0f} mil"


def regras(ocupadas=frozenset()):
    """As regras das janelas, menos as que têm uma das linhas em ``ocupadas`` e as de escala do catálogo da v17 (vão em datas_de_prova.json, campo valores)."""
    saida = []
    for r in ler():
        if not provada(r):
            raise SystemExit(f"janela sem prova: {r['document_id']} {r['start_date']} {r['end_date']}")
        if r["escala_do_catalogo"] or {r["id_total"], r["id_controladores"], r["id_minoritarios"]} & ocupadas:
            continue
        prova = f"O documento {r['prova_documento']}, entregue em {r['prova_entrega']}, publica {{}} e dá aos controladores o lucro individual."
        prova = {"janela": prova.format("a mesma janela com o mesmo total e o mesmo lucro individual"),
                 "diferenca": prova.format("o acumulado e o trimestre seguinte, cuja diferença dá esta janela, com o mesmo total e o mesmo lucro individual,"),
                 "acumulado": f"O acumulado do próprio documento, menos o do documento {r['trimestre_documento']}, dá esta janela, com o mesmo total e o mesmo lucro individual, "
                              "e os dois dão aos controladores o lucro individual."}[r["modo"]]
        onde = (f"DRE consolidada, {r['start_date']} a {r['end_date']}: lucro de {mil(r['total'])}, 3.11.01 de {mil(r['controladores'])} e 3.11.02 de {mil(r['minoritarios'])}; lucro da "
                f"demonstração individual de {mil(r['individual'])}. {prova}")
        resto = minoritarios(r)
        for conta, publicado, novo, linha in (("3.11.01", r["controladores"], r["individual"], r["id_controladores"]), ("3.11.02", r["minoritarios"], resto, r["id_minoritarios"])):
            if publicado == novo:
                continue
            match = {k: r[k] for k in ("company_id", "document_id")} | {"filing_version": int(r["filing_version"]), "statement_type": "DRE", "account_code": conta, "consolidated": True}
            match |= {k: r[k] for k in ("start_date", "end_date", "currency", "scale")} | {"equity_column": None, "exercise_order": r["exercise_order"], "canonical_id": linha}
            acao = {"action": "restrict"} if novo is None else {"action": "correct", "corrected_value": format(novo, "f")}
            fonte = " O próprio documento desmente o resto do lucro como parte dos minoritários: a linha deles fica vazia." if novo is None else ""
            saida.append({"rule_id": f"{PREFIXO}{r['document_id']}_{linha[:18]}", "match": match, **acao,
                          "reason": "minority_profit_contradicted_by_same_document" if novo is None else "owners_profit_proven_by_other_document",
                          "category": "documentary_contradiction" if novo is None else "documentary_attribution_review", "review_status": "approved",
                          "expected_normalized_value": format(publicado, "f"), "source_url": RAD.format(r["prova_documento"]), "source_sha256": r["source_sha256"],
                          "source_location": onde + fonte, "evidence_available_date": max(r["filing_date"], r["prova_entrega"]), "review_date": "2026-12-25"})
    return saida


def main(argumentos):
    catalogo = json.loads(REGRAS.read_text(encoding="utf8"))
    antigas = [r for r in catalogo["rules"] if not r["rule_id"].startswith(PREFIXO)]
    novas = regras({r["match"].get("canonical_id") for r in antigas})
    if "--gravar" in argumentos:
        REGRAS.write_text(json.dumps(catalogo | {"rules": antigas + novas}, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    elif [r for r in catalogo["rules"] if r["rule_id"].startswith(PREFIXO)] != novas:
        raise SystemExit("regras_curadas.json não tem as regras que este script gera")
    print(len(novas), "regras em", len({(r["match"]["document_id"], r["match"]["filing_version"]) for r in novas}), "documentos de", len({r["match"]["company_id"] for r in novas}), "companhias")


if __name__ == "__main__":
    main(sys.argv[1:])
