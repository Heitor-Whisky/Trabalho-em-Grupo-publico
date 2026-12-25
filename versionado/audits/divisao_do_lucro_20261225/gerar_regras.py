"""Gera as regras curadas que dividem o lucro entre controladores e minoritários como a mutação do patrimônio do mesmo documento (cartão de 25/12/2026, "Usar a mutação do patrimônio").

Uso: python versionado/audits/divisao_do_lucro_20261225/gerar_regras.py [--gravar]

O mecanismo está em LEIA_ME.md. ``janelas.csv`` traz, das tabelas liberadas que o motor lê, uma linha por janela consolidada em que a DRE (3.11.01 e 3.11.02) discorda da DMPL
(5.05.01), e os trimestres isolados com o mesmo fim, que a DMPL não traz. ``fora.csv`` traz as janelas que outra correção já grava. O script aplica o critério a todas, sem lista à mão. Sem ``--gravar`` só confere que as regras de
regras_curadas.json são as que ele gera. ``--resumo`` grava resumo.csv, uma linha por janela com o motivo.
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
PREFIXO, PREFIXO_VAZIO = PREFIXOS = ("OWNERS_FROM_EQUITY_STATEMENT_", "OWNERS_SPLIT_CONTRADICTED_")
VERSAO = "divisao_do_lucro_20261225"
RAD = "https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={}"
FOLGA = 2000  # reais: cada demonstração arredonda em milhares por si
SOMA = 4000  # reais: a soma das duas partes da DMPL contra o total da DRE, três arredondamentos
VALORES = ("total", "controladores", "minoritarios", "individual", "dmpl_controladores", "dmpl_minoritarios", "dmpl_minoritarios_max", "balanco_minoritarios_max",
           "dmpl_acumulado_anterior", "total_acumulado_anterior", "variacao_dos_minoritarios")
PROVADAS = ("mutação do patrimônio", "trimestre", "trimestre por diferença")
VAZIAS = ("trimestre desmentido", "o total do trimestre não fecha com os acumulados", "a parte dos minoritários na DMPL não aparece no patrimônio deles",
          "não há acumulado anterior para conferir o total do trimestre")
PARADO = Decimal("0.2")  # o patrimônio dos minoritários ficou parado: mudou menos que esta fração do lucro que a DMPL lhes dá


def ler(nome="janelas.csv"):
    with open(PASTA / nome, encoding="utf8", newline="") as f:
        return [r | {k: Decimal(r[k]) if r[k] else None for k in VALORES if k in r} for r in csv.DictReader(f)]


def perto(a, b, folga=FOLGA):
    return a is not None and b is not None and abs(a - b) <= folga


def texto(valor):
    return format(valor, "f")


def motivo_do_acumulado(r):
    """Por que a janela que a DMPL traz é corrigida ("mutação do patrimônio") ou fica como está."""
    minoritarios = r["dmpl_minoritarios"] or Decimal(0)
    if not perto(r["dmpl_controladores"] + minoritarios, r["total"], SOMA):
        return "a DMPL não soma o total"
    if not perto(r["individual"], r["dmpl_controladores"]):
        return "o lucro individual não confirma"
    if not minoritarios and (r["dmpl_minoritarios_max"] or r["balanco_minoritarios_max"]):
        return "há minoritários no patrimônio e nenhum no lucro da DMPL"
    if perto(r["controladores"], r["dmpl_controladores"]) and perto(r["minoritarios"], minoritarios):
        return "a DRE já está certa"
    if minoritarios and abs(r["dmpl_controladores"] + minoritarios - r["total"]) >= abs(minoritarios) and perto(r["controladores"], r["dmpl_controladores"], SOMA):
        return "a soma falha pelos minoritários, e a parte dos controladores difere por arredondamento"
    outra_divisao = r["minoritarios"] and not any(perto(abs(minoritarios), abs(r[k])) for k in ("controladores", "minoritarios"))
    if minoritarios and outra_divisao and r["variacao_dos_minoritarios"] is not None and abs(r["variacao_dos_minoritarios"]) < PARADO * abs(minoritarios):
        return VAZIAS[2]
    return "mutação do patrimônio"


def motivo_do_trimestre(r, acumulado):
    """O trimestre isolado não está na DMPL. Onde o acumulado do mesmo documento foi corrigido, a parte dos controladores é o lucro individual, se o que sobra também se prova:
    zero, quando a DMPL não tem minoritários, ou um valor que a companhia pôs numa das duas linhas do trimestre, com o sinal que for. A outra prova é a diferença: a parte dos
    controladores na DMPL deste documento menos a do acumulado anterior do mesmo ano, na DMPL do último documento já entregue, dá o lucro individual do trimestre. Sem nenhuma
    das duas, e com a DRE longe do lucro individual, o trimestre fica vazio, com causa: a divisão dele repete o erro do acumulado. Também fica vazio o trimestre cujo total não é o
    acumulado menos o anterior: com o total errado, a parte que sobra aos minoritários também estaria."""
    if acumulado is None:
        return "o acumulado do documento não foi corrigido"
    if r["individual"] is None:
        return "sem lucro individual"
    sobra = r["total"] - r["individual"]
    if perto(r["controladores"], r["individual"]) and perto(r["minoritarios"], sobra):
        return "a DRE já está certa"
    if r["total_acumulado_anterior"] is None:
        return VAZIAS[3]
    if not perto(acumulado["total"] - r["total"], r["total_acumulado_anterior"], SOMA):
        return VAZIAS[1]
    if perto(sobra, Decimal(0)) or (acumulado["dmpl_minoritarios"] and any(perto(abs(sobra), abs(r[k])) for k in ("controladores", "minoritarios"))):
        return "trimestre"
    if r["dmpl_acumulado_anterior"] is not None and perto(acumulado["dmpl_controladores"] - r["dmpl_acumulado_anterior"], r["individual"], SOMA):
        return "trimestre por diferença"
    if not r["controladores"] and not r["minoritarios"]:
        return "as duas linhas do trimestre zeradas"  # os controles já deixam vazio
    if perto(r["controladores"], r["individual"], SOMA):
        return "diferença de arredondamento no trimestre"
    return VAZIAS[0]


def fim(r):
    return r["document_id"], r["filing_version"], r["end_date"]


def classificar(janelas):
    """[(motivo, janela, parte dos controladores)], uma por janela."""
    fora = ler("fora.csv")
    documentos, linhas = {r["document_id"] for r in fora if not r["canonical_id"]}, {r["canonical_id"] for r in fora if r["canonical_id"]}
    motivos, acumulados = {}, {}
    for i, r in enumerate(janelas):
        if r["document_id"] in documentos or {r["id_total"], r["id_controladores"], r["id_minoritarios"]} & linhas:
            motivos[i] = "outra correção grava a janela"
        elif r["dmpl_controladores"] is not None:
            motivos[i] = "o catálogo da v17 já tem regra na linha" if r["regra_do_catalogo"] else motivo_do_acumulado(r)
            if motivos[i] in ("mutação do patrimônio", VAZIAS[2]):
                acumulados[fim(r)] = r
    for i, r in enumerate(janelas):
        if i not in motivos:
            motivos[i] = "o catálogo da v17 já tem regra na linha" if r["regra_do_catalogo"] else motivo_do_trimestre(r, acumulados.get(fim(r)))
    return [(motivos[i], r, r["dmpl_controladores"] if r["dmpl_controladores"] is not None else r["individual"]) for i, r in enumerate(janelas)]


def regras(ocupadas=frozenset()):
    """As regras das janelas provadas, menos as que têm uma das linhas em ``ocupadas`` (canonical_id com outra regra curada, que já corrige a mesma janela)."""
    saida, janelas = [], classificar(ler())
    acumulados = {fim(r): r for m, r, _ in janelas if m in (PROVADAS[0], VAZIAS[2])}
    for motivo, r, deles in janelas:
        if motivo not in PROVADAS + VAZIAS or {r["id_controladores"], r["id_minoritarios"]} & ocupadas:
            continue
        if motivo == "trimestre":
            prova = f"lucro da demonstração individual do trimestre, R$ {r['individual'] / 1000:.0f} mil; no acumulado do mesmo documento, a DMPL e a individual provam a mesma troca."
        elif motivo == "trimestre por diferença":
            prova = (f"lucro da demonstração individual do trimestre, R$ {r['individual'] / 1000:.0f} mil, igual à parte dos controladores na DMPL do acumulado menos a do acumulado "
                     f"anterior (R$ {r['dmpl_acumulado_anterior'] / 1000:.0f} mil, documento {r['documento_do_anterior']}).")
        elif motivo == VAZIAS[2]:
            prova = (f"DMPL consolidada, 5.05.01: minoritários R$ {r['dmpl_minoritarios'] / 1000:.0f} mil, valor que a DRE não traz, com o patrimônio deles mudando só "
                     f"R$ {r['variacao_dos_minoritarios'] / 1000:.0f} mil; lucro da demonstração individual de R$ {r['individual'] / 1000:.0f} mil. A divisão certa não se prova. Fica vazio.")
        elif motivo == VAZIAS[3]:
            prova = ("a companhia não publicou o acumulado anterior até a entrega, e sem ele o total do trimestre não se confere; o acumulado do mesmo documento tinha a divisão errada. "
                     "Fica vazio.")
        elif motivo == VAZIAS[1]:
            prova = ("o total do trimestre não é o acumulado menos o acumulado anterior "
                     f"(R$ {(acumulados[fim(r)]['total'] - r['total_acumulado_anterior']) / 1000:.0f} mil), e a divisão dele não se prova. Fica vazio.")
        elif motivo == VAZIAS[0]:
            prova = (f"lucro da demonstração individual do trimestre, R$ {r['individual'] / 1000:.0f} mil, que desmente a divisão; no acumulado, a DMPL mostra o mesmo erro. O número certo não "
                     "se prova. Fica vazio.")
        else:
            prova = (f"DMPL consolidada, 5.05.01: controladores R$ {r['dmpl_controladores'] / 1000:.0f} mil e minoritários R$ {(r['dmpl_minoritarios'] or 0) / 1000:.0f} mil, que somam o total; "
                     f"lucro da demonstração individual de R$ {r['individual'] / 1000:.0f} mil.")
        onde = (f"DRE consolidada, {r['start_date']} a {r['end_date']}: lucro de R$ {r['total'] / 1000:.0f} mil, 3.11.01 de R$ {r['controladores'] / 1000:.0f} mil e 3.11.02 de "
                f"R$ {r['minoritarios'] / 1000:.0f} mil. Prova, no mesmo documento: {prova} Regra {VERSAO}")
        for conta, publicado, novo, linha in (("3.11.01", r["controladores"], deles, r["id_controladores"]), ("3.11.02", r["minoritarios"], r["total"] - deles, r["id_minoritarios"])):
            if motivo not in VAZIAS and publicado == novo:
                continue
            if motivo in VAZIAS:
                acao = {"action": "restrict", "reason": "profit_split_contradicted_by_the_document_without_proof_of_the_right_one", "category": "documentary_contradiction"}
            else:
                acao = {"action": "correct", "corrected_value": texto(novo), "reason": "profit_split_from_statement_of_changes_in_equity", "category": "documentary_attribution_review"}
            match = {k: r[k] for k in ("company_id", "document_id")} | {"filing_version": int(r["filing_version"]), "statement_type": "DRE", "account_code": conta, "consolidated": True}
            match |= {k: r[k] for k in ("start_date", "end_date", "currency", "scale")} | {"equity_column": None, "exercise_order": r["exercise_order"], "canonical_id": linha}
            saida.append({"rule_id": f"{PREFIXO_VAZIO if motivo in VAZIAS else PREFIXO}{r['document_id']}_{linha[:18]}", "match": match, **acao, "review_status": "approved",
                          "expected_normalized_value": texto(publicado), "source_url": RAD.format(r["document_id"]), "source_sha256": r["source_sha256"], "source_location": onde,
                          "evidence_available_date": r["filing_date"], "review_date": "2026-12-25"})
    return saida


def main(argumentos):
    catalogo = json.loads(REGRAS.read_text(encoding="utf8"))
    antigas = [r for r in catalogo["rules"] if not r["rule_id"].startswith(PREFIXOS)]
    novas = regras({r["match"].get("canonical_id") for r in antigas})
    if "--gravar" in argumentos:
        REGRAS.write_text(json.dumps(catalogo | {"rules": antigas + novas}, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    elif [r for r in catalogo["rules"] if r["rule_id"].startswith(PREFIXOS)] != novas:
        raise SystemExit("regras_curadas.json não tem as regras que este script gera")
    if "--resumo" in argumentos:
        with open(PASTA / "resumo.csv", "w", encoding="utf8", newline="") as f:
            saida = csv.writer(f, lineterminator="\n")
            saida.writerow(["motivo", "company_id", "document_id", "filing_version", "start_date", "end_date", "total", "controladores", "minoritarios", "controladores_provados"])
            saida.writerows([m, *(r[k] for k in ("company_id", "document_id", "filing_version", "start_date", "end_date", "total", "controladores", "minoritarios")), p if m in PROVADAS else ""]
                            for m, r, p in classificar(ler()))
    print(len(novas), "regras em", len({(r["match"]["document_id"], r["match"]["filing_version"]) for r in novas}), "documentos de", len({r["match"]["company_id"] for r in novas}), "companhias")
    print(dict(Counter(m for m, _, _ in classificar(ler()))))


if __name__ == "__main__":
    main(sys.argv[1:])
