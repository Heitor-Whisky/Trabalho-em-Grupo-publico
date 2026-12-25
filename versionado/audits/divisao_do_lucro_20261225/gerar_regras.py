"""Gera as regras curadas que dividem o lucro entre controladores e minoritários como a mutação do patrimônio do mesmo documento (cartão de 25/12/2026, "Usar a mutação do patrimônio").

Uso: python versionado/audits/divisao_do_lucro_20261225/gerar_regras.py [--gravar]

O mecanismo está em LEIA_ME.md. ``janelas.csv`` traz, das tabelas liberadas que o motor lê, uma linha por janela consolidada em que a DRE (3.11.01 e 3.11.02) discorda da DMPL
(5.05.01), e os trimestres isolados com o mesmo fim, que a DMPL não traz. O script aplica o critério a todas, sem lista à mão. Sem ``--gravar`` só confere que as regras de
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
PREFIXO = "OWNERS_FROM_EQUITY_STATEMENT_"
VERSAO = "divisao_do_lucro_20261225"
RAD = "https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={}"
FOLGA = 2000  # reais: cada demonstração arredonda em milhares por si
SOMA = 4000  # reais: a soma das duas partes da DMPL contra o total da DRE, três arredondamentos
VALORES = ("total", "controladores", "minoritarios", "individual", "dmpl_controladores", "dmpl_minoritarios", "dmpl_minoritarios_max", "balanco_minoritarios_max")
PROVADAS = ("mutação do patrimônio", "trimestre")


def ler():
    with open(PASTA / "janelas.csv", encoding="utf8", newline="") as f:
        return [r | {k: Decimal(r[k]) if r[k] else None for k in VALORES} for r in csv.DictReader(f)]


def perto(a, b, folga=FOLGA):
    return a is not None and b is not None and abs(a - b) <= folga


def motivo_do_acumulado(r):
    """Por que a janela que a DMPL traz é corrigida ("mutação do patrimônio") ou fica como está."""
    minoritarios = r["dmpl_minoritarios"] or Decimal(0)
    if not perto(r["dmpl_controladores"] + minoritarios, r["total"], SOMA):
        return "a DMPL não soma o total"
    if not perto(r["individual"], r["dmpl_controladores"]):
        return "o lucro individual não confirma"
    if not minoritarios and r["dmpl_minoritarios_max"]:
        return "a DMPL tem minoritários no patrimônio e nenhum no lucro"
    if perto(r["controladores"], r["dmpl_controladores"]) and perto(r["minoritarios"], minoritarios):
        return "a DRE já está certa"
    return "mutação do patrimônio"


def motivo_do_trimestre(r, acumulado):
    """O trimestre isolado não está na DMPL. Onde o acumulado do mesmo documento foi corrigido, a parte dos controladores é o lucro individual, se o que sobra também se prova:
    zero, quando a DMPL não tem minoritários, ou um valor que a companhia pôs numa das duas linhas do trimestre, com o sinal que for."""
    if acumulado is None:
        return "o acumulado do documento não foi corrigido"
    if r["individual"] is None:
        return "sem lucro individual"
    sobra = r["total"] - r["individual"]
    if perto(r["controladores"], r["individual"]) and perto(r["minoritarios"], sobra):
        return "a DRE já está certa"
    if perto(sobra, Decimal(0)) or (acumulado["dmpl_minoritarios"] and any(perto(abs(sobra), abs(r[k])) for k in ("controladores", "minoritarios"))):
        return "trimestre"
    return "o trimestre não se prova"


def classificar(janelas):
    """[(motivo, janela, parte dos controladores)], uma por janela."""
    fim = lambda r: (r["document_id"], r["filing_version"], r["end_date"])
    motivos, acumulados = {}, {}
    for i, r in enumerate(janelas):
        if r["dmpl_controladores"] is not None:
            motivos[i] = "o catálogo da v17 já tem regra na linha" if r["regra_do_catalogo"] else motivo_do_acumulado(r)
            if motivos[i] == "mutação do patrimônio":
                acumulados[fim(r)] = r
    for i, r in enumerate(janelas):
        if i not in motivos:
            motivos[i] = "o catálogo da v17 já tem regra na linha" if r["regra_do_catalogo"] else motivo_do_trimestre(r, acumulados.get(fim(r)))
    return [(motivos[i], r, r["dmpl_controladores"] if r["dmpl_controladores"] is not None else r["individual"]) for i, r in enumerate(janelas)]


def regras(ocupadas=frozenset()):
    """As regras das janelas provadas, menos as que têm uma das linhas em ``ocupadas`` (canonical_id com outra regra curada, que já corrige a mesma janela)."""
    saida = []
    for motivo, r, deles in classificar(ler()):
        if motivo not in PROVADAS or {r["id_controladores"], r["id_minoritarios"]} & ocupadas:
            continue
        if motivo == "trimestre":
            prova = f"lucro da demonstração individual do trimestre, R$ {r['individual'] / 1000:.0f} mil; no acumulado do mesmo documento, a DMPL e a individual provam a mesma troca."
        else:
            prova = (f"DMPL consolidada, 5.05.01: controladores R$ {r['dmpl_controladores'] / 1000:.0f} mil e minoritários R$ {(r['dmpl_minoritarios'] or 0) / 1000:.0f} mil, que somam o total; "
                     f"lucro da demonstração individual de R$ {r['individual'] / 1000:.0f} mil.")
        onde = (f"DRE consolidada, {r['start_date']} a {r['end_date']}: lucro de R$ {r['total'] / 1000:.0f} mil, 3.11.01 de R$ {r['controladores'] / 1000:.0f} mil e 3.11.02 de "
                f"R$ {r['minoritarios'] / 1000:.0f} mil. Prova, no mesmo documento: {prova} Regra {VERSAO}")
        for conta, publicado, novo, linha in (("3.11.01", r["controladores"], deles, r["id_controladores"]), ("3.11.02", r["minoritarios"], r["total"] - deles, r["id_minoritarios"])):
            if publicado == novo:
                continue
            match = {k: r[k] for k in ("company_id", "document_id")} | {"filing_version": int(r["filing_version"]), "statement_type": "DRE", "account_code": conta, "consolidated": True}
            match |= {k: r[k] for k in ("start_date", "end_date", "currency", "scale")} | {"equity_column": None, "exercise_order": r["exercise_order"], "canonical_id": linha}
            saida.append({"rule_id": f"{PREFIXO}{r['document_id']}_{linha[:18]}", "match": match, "action": "correct", "corrected_value": f"{novo:.0f}",
                          "reason": "profit_split_from_statement_of_changes_in_equity", "category": "documentary_attribution_review", "review_status": "approved",
                          "expected_normalized_value": f"{publicado:.0f}", "source_url": RAD.format(r["document_id"]), "source_sha256": r["source_sha256"], "source_location": onde,
                          "evidence_available_date": r["filing_date"], "review_date": "2026-12-25"})
    return saida


def main(argumentos):
    catalogo = json.loads(REGRAS.read_text(encoding="utf8"))
    antigas = [r for r in catalogo["rules"] if not r["rule_id"].startswith(PREFIXO)]
    novas = regras({r["match"].get("canonical_id") for r in antigas})
    if "--gravar" in argumentos:
        REGRAS.write_text(json.dumps(catalogo | {"rules": antigas + novas}, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    elif [r for r in catalogo["rules"] if r["rule_id"].startswith(PREFIXO)] != novas:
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
