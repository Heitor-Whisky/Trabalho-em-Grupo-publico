"""Gera as regras curadas que corrigem a demonstração do resultado com uma despesa de sinal trocado (cartão de 24/12/2026, "Corrigir só o resultado").

Uso: python versionado/audits/sinal_trocado_20261224/gerar_regras.py [--gravar]

O mecanismo está em LEIA_ME.md. Cada linha de ``casos.csv`` diz o documento, a janela e a conta com o sinal trocado. O script refaz a demonstração com a conta (e as
filhas dela) no sinal certo, leva a diferença aos totais que a somam e confere a prova: o lucro que abre o fluxo de caixa de ``prova_documento`` (o mesmo documento, ou o
do próprio período quando a conta é a de um comparativo sem prova nele), na mesma janela, tem de ser o corrigido. Sem a prova ele para. As linhas vêm de ``linhas.csv``, copiadas das tabelas liberadas que o motor lê (``canonical_id`` e sha256 da fonte).
Sem ``--gravar`` só confere que as regras de regras_curadas.json são as que ele gera.
"""
import csv
import json
import sys
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

PASTA = Path(__file__).resolve().parent
RAIZ = PASTA.parents[2]
REGRAS = RAIZ / "versionado/live/regras_curadas.json"
PREFIXO = "SIGN_FLIP_"
PREFIXO_VAZIO = "DFC_CONTRADICTS_"
PREFIXOS = (PREFIXO, PREFIXO_VAZIO)
VERSAO = "sinal_trocado_20261224"
SELETORES = ("company_id", "document_id", "filing_version", "statement_type", "account_code", "consolidated", "start_date", "end_date", "currency", "scale", "equity_column",
             "exercise_order", "canonical_id")
TOTAIS = {"3.03": 2, "3.05": 4, "3.07": 6, "3.09": 8, "3.11": 10}  # o total soma as contas de primeiro nível até esse número
RAD = "https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={}"
FOLGA = 5000  # reais: a DRE soma linhas arredondadas em milhares, e o fluxo de caixa arredonda uma vez só


def ler(nome):
    with open(PASTA / nome, encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def janela(linhas, documento, escopo, inicio, fim):
    return [r for r in linhas if (r["document_id"], r["consolidated"], r["start_date"], r["end_date"]) == (documento, escopo, inicio, fim)]


def corrigida(dre, conta):
    """{conta: valor certo}, só das contas que mudam."""
    valor = {r["account_code"]: Decimal(r["analytic_value"]) for r in dre}
    x, nivel = valor[conta], int(conta.split(".")[1])
    if x <= 0:
        raise SystemExit(f"{conta}: a conta não está positiva")
    novo = {c: -v for c, v in valor.items() if c == conta or c.startswith(conta + ".")}
    pai = conta.rpartition(".")[0]
    while "." in pai:
        novo[pai] = valor[pai] - 2 * x
        pai = pai.rpartition(".")[0]
    novo |= {c: valor[c] - 2 * x for c, ate in TOTAIS.items() if nivel <= ate and c in valor}
    return {c: v for c, v in novo.items() if v != valor[c]}, valor | novo


def provar(caso, linhas, tudo):
    """O texto da prova, ou para. ``tudo``: a demonstração corrigida, {conta: valor}."""
    fluxo = [r for r in janela(linhas, caso["prova_documento"], caso["consolidado"], caso["inicio"], caso["fim"])
             if r["statement_type"].startswith("DFC") and r["account_code"] == "6.01.01.01"]
    if len(fluxo) != 1:
        raise SystemExit(f"{caso['documento']}: o fluxo de caixa não tem uma linha de abertura só")
    achado = Decimal(fluxo[0]["analytic_value"])
    certo = sum(tudo.get(c, Decimal(0)) for c in caso["prova_contas"].split("+"))
    if abs(achado - certo) > FOLGA:
        raise SystemExit(f"{caso['documento']}: o fluxo de caixa traz {achado}, e a correção dá {certo}")
    texto = f"{fluxo[0]['account_name']!r} (6.01.01.01) do fluxo de caixa do documento {caso['prova_documento']}: R$ {achado / 1000:.0f} mil, contra R$ {certo / 1000:.0f} mil depois da correção"
    return texto, fluxo[0]["filing_date"]


def regras():
    linhas, saida = ler("linhas.csv"), []
    for caso in ler("casos.csv"):
        dre = [r for r in janela(linhas, caso["documento"], caso["consolidado"], caso["inicio"], caso["fim"]) if r["statement_type"] == "DRE"]
        muda, tudo = corrigida(dre, caso["conta"])
        prova, entregue = provar(caso, linhas, tudo)
        for r in sorted(dre, key=lambda r: r["account_code"]):
            if r["account_code"] not in muda:
                continue
            match = {k: r[k] or None for k in SELETORES} | {"filing_version": int(r["filing_version"]), "consolidated": r["consolidated"] == "True"}
            nome = f"{PREFIXO}{r['document_id']}_{r['canonical_id'][:18]}"
            saida.append({"rule_id": nome, "match": match, "action": "correct", "corrected_value": f"{muda[r['account_code']]:.0f}", "review_status": "approved",
                          "reason": "expense_line_filed_with_flipped_sign", "category": "documentary_sign_review", "expected_normalized_value": f"{Decimal(r['analytic_value']):.0f}",
                          "source_url": RAD.format(r["document_id"]), "source_sha256": r["source_sha256"],
                          "source_location": f"DRE, {caso['inicio']} a {caso['fim']}: a conta {caso['conta']} está positiva e soma onde devia descontar. Prova: {prova}. Regra {VERSAO}",
                          "evidence_available_date": max(r["filing_date"], entregue), "review_date": "2026-12-24"})
    return saida


def abertura(linhas, documento, escopo, inicio, fim):
    """A linha que abre o fluxo de caixa (6.01.01.01), ou para."""
    achado = [r for r in janela(linhas, documento, escopo, inicio, fim) if r["statement_type"].startswith("DFC") and r["account_code"] == "6.01.01.01"]
    if len(achado) != 1:
        raise SystemExit(f"{documento}: o fluxo de caixa não tem uma linha de abertura só")
    return achado[0]


def regras_de_vazio():
    """A demonstração que o fluxo de caixa do mesmo documento desmente sem que uma conta trocada explique: fica vazia, com causa (``contraditas.csv``). No acumulado, a prova
    é o lucro que abre o fluxo de caixa; no trimestre isolado, esse lucro menos o do fluxo de caixa do documento do trimestre anterior (``anterior``)."""
    linhas, saida = ler("linhas.csv"), []
    for caso in ler("contraditas.csv"):
        documento, escopo, inicio, fim = (caso[k] for k in ("documento", "consolidado", "inicio", "fim"))
        janeiro = f"{inicio[:4]}-01-01"
        fluxo = abertura(linhas, documento, escopo, janeiro, fim)
        certo, entregue, como = Decimal(fluxo["analytic_value"]), fluxo["filing_date"], f"o fluxo de caixa do mesmo documento abre com R$ {Decimal(fluxo['analytic_value']):.0f}"
        if inicio != janeiro:
            antes = abertura(linhas, caso["anterior"], escopo, janeiro, str(date.fromisoformat(inicio) - timedelta(days=1)))
            certo, entregue = certo - Decimal(antes["analytic_value"]), max(entregue, antes["filing_date"])
            como = f"o acumulado do fluxo de caixa menos o do documento {caso['anterior']} dá R$ {certo:.0f}"
        dre = [r for r in janela(linhas, documento, escopo, inicio, fim) if r["statement_type"] == "DRE"]
        lucro = next(Decimal(r["analytic_value"]) for r in dre if r["account_code"] == "3.11")
        if abs(lucro - certo) <= FOLGA:
            raise SystemExit(f"{documento}: o fluxo de caixa confirma o lucro de {inicio} a {fim}")
        for r in sorted(dre, key=lambda r: r["account_code"]):
            match = {k: r[k] or None for k in SELETORES} | {"filing_version": int(r["filing_version"]), "consolidated": r["consolidated"] == "True"}
            saida.append({"rule_id": f"{PREFIXO_VAZIO}{documento}_{r['canonical_id'][:18]}", "match": match, "action": "restrict", "review_status": "approved",
                          "reason": "income_statement_contradicted_by_same_document_cash_flow", "category": "documentary_contradiction",
                          "expected_normalized_value": f"{Decimal(r['analytic_value']):.0f}", "source_url": RAD.format(documento), "source_sha256": r["source_sha256"],
                          "source_location": f"DRE, {inicio} a {fim}: lucro de R$ {lucro:.0f}, mas {como}. {caso['nota']} Nenhum valor da demonstração tem prova: fica vazio. Regra {VERSAO}",
                          "evidence_available_date": max(r["filing_date"], entregue), "review_date": "2026-12-24"})
    return saida


def main(gravar):
    novas = regras() + regras_de_vazio()
    catalogo = json.loads(REGRAS.read_text(encoding="utf8"))
    antigas = [r for r in catalogo["rules"] if not r["rule_id"].startswith(PREFIXOS)]
    if gravar:
        REGRAS.write_text(json.dumps(catalogo | {"rules": antigas + novas}, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    elif [r for r in catalogo["rules"] if r["rule_id"].startswith(PREFIXOS)] != novas:
        raise SystemExit("regras_curadas.json não tem as regras que este script gera")
    print(len(novas), "regras em", len({r["match"]["document_id"] for r in novas}), "documentos")


if __name__ == "__main__":
    main("--gravar" in sys.argv[1:])
