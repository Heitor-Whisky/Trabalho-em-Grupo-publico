"""Gera as regras curadas do trimestre isolado que a companhia deixou em branco na DRE inteira (revisão de 25/12/2026, condição A2).

Uso: python versionado/audits/divisao_do_lucro_complemento_20261225/gerar_trimestres_em_branco.py [--gravar]

O mecanismo está em LEIA_ME.md. A janela em branco conta como não informada, e o motor a tira da diferença dos acumulados. Onde o acumulado está provado como de outro período
(``acumulado_de_outro_periodo``), a diferença sairia errada, e a linha fica vazia (``restrict``). Onde outra regra curada já corrige esse acumulado (``acumulado_corrigido_em``: documento/início/fim),
o motor a tira do número certo; ``sem_acumulado_corrigido`` confere que a correção está no catálogo. ``trimestres_em_branco.csv`` traz uma linha por conta da DRE desses trimestres, tirada das tabelas liberadas. O script confere em cada linha que o valor
é zero e que o acumulado do lucro desmente o zero, e para se uma não atende. Sem ``--gravar`` só confere que as regras de regras_curadas.json são as que ele gera.
"""
import csv
import json
import sys
from decimal import Decimal
from pathlib import Path

PASTA = Path(__file__).resolve().parent
RAIZ = PASTA.parents[2]
REGRAS = RAIZ / "versionado/live/regras_curadas.json"
PREFIXO = "BLANK_QUARTER_"
RAD = "https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={}"
SOMA = 4000  # reais: uma conta com três arredondamentos


def ler():
    with open(PASTA / "trimestres_em_branco.csv", encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def desmentido(r):
    """O trimestre é zero, e o lucro acumulado até o fim dele, que não é zero, difere do acumulado até o trimestre anterior."""
    return not Decimal(r["valor"]) and not Decimal(r["maior_valor_da_dre"]) and bool(Decimal(r["acumulado"])) and abs(Decimal(r["acumulado"]) - Decimal(r["anterior"])) > SOMA


def mil(valor):
    return f"R$ {Decimal(valor) / 1000:.0f} mil"


def regras(ocupadas=frozenset()):
    """Uma regra por linha, menos as de ``ocupadas`` (canonical_id com outra regra curada)."""
    saida = []
    for r in ler():
        if not desmentido(r):
            raise SystemExit(f"linha sem prova: {r['document_id']} {r['end_date']} {r['account_code']}")
        if r["canonical_id"] in ocupadas:
            continue
        consolidado = r["consolidated"] == "true"
        match = {k: r[k] for k in ("company_id", "document_id")} | {"filing_version": int(r["filing_version"]), "statement_type": "DRE", "account_code": r["account_code"], "consolidated": consolidado}
        match |= {k: r[k] for k in ("start_date", "end_date", "currency", "scale")} | {"equity_column": None, "exercise_order": r["exercise_order"], "canonical_id": r["canonical_id"]}
        trocado = r["acumulado_de_outro_periodo"] == "sim"
        da_individual = " da demonstração individual do mesmo documento" if consolidado and r["prova_no_escopo"] == "individual" else ""
        onde = (f"DRE {'consolidada' if consolidado else 'individual'}, {r['start_date']} a {r['end_date']}: todas as contas em zero. O lucro acumulado{da_individual} até {r['end_date']} "
                f"({mil(r['acumulado'])}) menos o do acumulado anterior ({mil(r['anterior'])}, documento {r['anterior_documento']}) dá {mil(Decimal(r['acumulado']) - Decimal(r['anterior']))}: "
                "a companhia não preencheu o trimestre. "
                + ("O acumulado publicado é o de outro período, e a diferença não vale: a linha fica vazia." if trocado else
                   "O acumulado publicado é o de outro período, e essa diferença não vale: o motor tira a linha do acumulado corrigido por outra regra curada." if r["acumulado_corrigido_em"] else
                   "A janela não foi informada, e o motor a tira dos acumulados."))
        saida.append({"rule_id": f"{PREFIXO}{r['document_id']}_{r['canonical_id'][:18]}", "match": match, "action": "restrict" if trocado else "mark_not_reported_window", "review_status": "approved",
                      "reason": "quarter_left_blank_as_zero_contradicted_by_year_to_date", "category": "documentary_contradiction", "expected_normalized_value": "0",
                      "source_url": RAD.format(r["document_id"]), "source_sha256": r["source_sha256"], "source_location": onde,
                      "evidence_available_date": max(r["filing_date"], r["anterior_entrega"]), "review_date": "2026-12-25"})
    return saida


def sem_acumulado_corrigido(catalogo):
    """Linhas marcadas que dependem de um acumulado corrigido por outra regra curada, quando a correção não está em ``catalogo``."""
    corrigidas = {tuple(r["match"].get(k) for k in ("document_id", "consolidated", "start_date", "end_date", "account_code")) for r in catalogo
                  if r["action"] == "correct" and r["match"]["statement_type"] == "DRE"}
    return [(r["document_id"], r["end_date"], r["account_code"], onde) for r in ler() for onde in r["acumulado_corrigido_em"].split()
            if (onde.split("/")[0], r["consolidated"] == "true", *onde.split("/")[1:], r["account_code"]) not in corrigidas]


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
