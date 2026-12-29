"""Gera as regras curadas das colunas da DRE que trazem os números de outro período (bloqueio B13 da fase F).

Uso: python versionado/audits/colunas_de_outro_periodo_20261224/gerar_regras.py [--gravar]

O mecanismo está em LEIA_ME.md. ``colunas.csv`` diz a coluna errada e as ``parcelas`` que dão os números certos: outra coluna, ou a soma e a diferença de colunas da mesma companhia
(``+documento:início:fim``, ``-documento:início:fim``). ``linhas.csv`` traz a coluna errada, das tabelas que o motor lê, e ``fontes.csv``, as parcelas. A conta que as parcelas não
trazem fica vazia, e a coluna sem parcelas fica vazia inteira. ``lucro_provado`` e ``controladores`` são os da mutação do patrimônio do próprio documento, ou os do quadro que ``prova_do_lucro`` diz. ``defeito`` diz o que está errado quando não são os números de outro período. Sem ``--gravar`` só confere que as regras de regras_curadas.json são as que ele gera.
"""
import csv
import json
import re
import sys
from decimal import Decimal
from pathlib import Path

PASTA = Path(__file__).resolve().parent
RAIZ = PASTA.parents[2]
REGRAS = RAIZ / "versionado/live/regras_curadas.json"
PREFIXO = "WRONG_PERIOD_"
DEPOIS = "INDIVIDUAL_PROFIT_CONTRADICTED_"  # lucro_da_individual_20261225 lê o catálogo e só trata o que sobra: a coluna inteira daqui vem antes do lucro sozinho de lá, que se gera de novo em seguida
VERSAO = "colunas_de_outro_periodo_20261224"
SELETORES = ("company_id", "document_id", "filing_version", "statement_type", "account_code", "consolidated", "start_date", "end_date", "currency", "scale", "equity_column",
             "exercise_order", "canonical_id")
RAD = "https://www.rad.cvm.gov.br/ENETCONSULTA/frmDownloadDocumento.aspx?CodigoInstituicao=1&NumeroSequencialDocumento={}"
FOLGA = Decimal(5000)  # reais: os quadros arredondam em milhares, cada um por si
TOTAL = re.compile(r"3\.\d\d|3\.11\.0[12]")
IDENTIDADES = ({"3.01": 1, "3.02": 1, "3.03": -1}, {"3.07": 1, "3.08": 1, "3.09": -1}, {"3.09": 1, "3.10": 1, "3.11": -1})


def ler(nome):
    with open(PASTA / nome, encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def para(caso, texto):
    raise SystemExit(f"{caso['documento']}, {caso['inicio']} a {caso['fim']}: {texto}")


def nome(texto):
    return re.sub(r"\W+", " ", texto).strip().lower()


def certos(caso, fontes):
    """({conta: (nome, valor)}, texto, data em que a última parcela já estava entregue) da coluna certa."""
    contas, textos, datas = [], [], []
    for parcela in caso["parcelas"].split():
        sinal, (documento, inicio, fim) = parcela[0], parcela[1:].split(":")
        linhas = [r for r in fontes if (r["documento"], r["consolidado"], r["inicio"], r["fim"]) == (documento, caso["consolidado"], inicio, fim)]
        if not linhas:
            para(caso, f"falta a parcela {parcela}")
        contas.append((1 if sinal == "+" else -1, {r["conta"]: (r["nome"], Decimal(r["valor"])) for r in linhas}))
        datas.append(linhas[0]["entregue"])
        textos.append(f"{'mais' if sinal == '+' else 'menos'} {inicio} a {fim} do documento {documento}, de {linhas[0]['entregue']}")
    comuns = set.intersection(*(set(c) for _, c in contas))
    valor = {c: (contas[0][1][c][0], sum(sinal * linhas[c][1] for sinal, linhas in contas)) for c in comuns if len(contas) == 1 or not c.startswith("3.99")}  # o lucro por ação não soma
    for identidade in IDENTIDADES:
        if not set(identidade) <= set(valor) or abs(sum(peso * valor[c][1] for c, peso in identidade.items())) > FOLGA:
            para(caso, f"a coluna certa não fecha em {sorted(identidade)}")
    return valor, " ".join(textos).removeprefix("mais "), max(datas)


def divisoes(caso, fontes):
    """A parte dos minoritários (3.11.02) em cada parcela."""
    for parcela in caso["parcelas"].split():
        documento, inicio, fim = parcela[1:].split(":")
        yield next((Decimal(r["valor"]) for r in fontes if (r["documento"], r["consolidado"], r["inicio"], r["fim"], r["conta"]) == (documento, caso["consolidado"], inicio, fim, "3.11.02")), Decimal(0))


def corrigir(caso, linhas, fontes):
    """[(linha, ação, valor, texto, data)] de uma coluna."""
    coluna = [r for r in linhas if (r["document_id"], r["consolidated"], r["start_date"], r["end_date"]) == (caso["documento"], caso["consolidado"], caso["inicio"], caso["fim"])]
    if not coluna:
        para(caso, "sem linhas")
    entregue, saida = coluna[0]["filing_date"], []
    valor, prova, data = certos(caso, fontes) if caso["parcelas"] else ({}, "", entregue)
    provado = Decimal(caso["lucro_provado"]) if caso["lucro_provado"] else None
    if provado is not None and valor and abs(valor["3.11"][1] - provado) > max(FOLGA, abs(provado) / 100):
        para(caso, "a coluna certa não traz o lucro que os outros quadros do documento provam")
    difere = provado is not None and valor and valor["3.11"][1] != provado
    abre = f"A coluna traz {caso['defeito'] or 'os números de outro período'}"
    minoritarios = Decimal(next((r["analytic_value"] or 0 for r in coluna if r["account_code"] == "3.11.02"), 0))
    dono = Decimal(caso["controladores"]) if caso["controladores"] else provado
    # A divisão entre os sócios só se tira por soma e diferença quando todas as parcelas a trazem.
    sem_divisao = len(caso["parcelas"].split()) > 1 and len({bool(p) for p in divisoes(caso, fontes)}) > 1
    for r in coluna:
        conta, publicado = r["account_code"], Decimal(r["analytic_value"] or 0)
        quando = max(entregue, data)
        if provado is not None and (conta in ("3.11", "3.11.01") or conta == "3.11.02" and (minoritarios or dono != provado)):  # os outros quadros do próprio documento já desmentem o lucro
            certo, texto, quando = {"3.11": provado, "3.11.01": dono, "3.11.02": provado - dono}[conta], f"{abre}. O lucro certo é o que {caso['prova_do_lucro'] or 'a mutação do patrimônio do mesmo documento traz'}", entregue
        elif provado is not None and data > entregue and not (conta in valor and valor[conta][1] == publicado):
            certo, texto, quando = None, f"{abre}. O próprio documento já desmente a conta, e o número certo só vem depois ({prova}). Ela fica vazia desde a entrega", entregue
        elif difere and conta in ("3.08", "3.09"):
            certo, texto, quando = None, f"{abre}. O documento do próprio período ({prova}) traz outro lucro, e o imposto e o lucro das operações continuadas ficam vazios", entregue
        elif sem_divisao and conta == "3.11.01" and caso["controladores"]:
            certo, texto = Decimal(caso["controladores"]), f"{abre}. A parte dos controladores vem da {caso['prova_do_lucro']}. As parcelas ({prova}) não trazem a dos minoritários, que fica vazia"
        elif sem_divisao and conta in ("3.11.01", "3.11.02"):
            certo, texto, quando = None, f"{abre}. As parcelas ({prova}) não trazem todas a divisão entre os sócios, que fica vazia", entregue
        elif conta in valor and (TOTAL.fullmatch(conta) or nome(valor[conta][0]) == nome(r["account_name"])):
            certo, texto = valor[conta][1], f"{abre}. Os números certos vêm de {prova}"
        else:
            certo, texto, quando = None, f"{abre}, e nenhum documento da companhia prova o número certo desta conta", entregue
        if r["analytic_value"] == "" or certo == publicado or (certo is None and publicado == 0 and not (sem_divisao and conta in ("3.11.01", "3.11.02"))):
            continue
        saida.append((r, "restrict" if certo is None else "correct", certo, texto, quando))
    return saida


def regras():
    linhas, fontes, saida = ler("linhas.csv"), ler("fontes.csv"), []
    desmentidas = {r["match"]["canonical_id"] for r in json.loads(REGRAS.read_text(encoding="utf8"))["rules"] if r["rule_id"].startswith("STATEMENT_PROOF_")}
    for caso in ler("colunas.csv"):
        for r, acao, valor, texto, data in corrigir(caso, linhas, fontes):
            if r["canonical_id"] in desmentidas:  # erros_de_conta_20261224 já trata esta linha; aqui só o resto da coluna
                continue
            regra = {"rule_id": f"{PREFIXO}{r['document_id']}_{r['canonical_id'][:18]}",
                     "match": {k: r[k] or None for k in SELETORES} | {"filing_version": int(r["filing_version"]), "consolidated": r["consolidated"] == "True"}, "action": acao}
            if acao == "correct":
                regra["corrected_value"] = f"{valor:f}"
            saida.append(regra | {"review_status": "approved", "reason": "column_filed_with_another_period", "category": "documentary_statement_review",
                                  "expected_normalized_value": r["analytic_value"], "source_url": RAD.format(r["document_id"]), "source_sha256": r["source_sha256"],
                                  "source_location": f"DRE, {caso['inicio']} a {caso['fim']}: {texto}. Regra {VERSAO}", "evidence_available_date": data, "review_date": "2026-12-24"})
    if len({r["match"]["canonical_id"] for r in saida}) != len(saida):
        raise SystemExit("duas regras na mesma linha")
    return saida


def main(gravar):
    novas = regras()
    catalogo = json.loads(REGRAS.read_text(encoding="utf8"))
    daqui = {r["match"]["canonical_id"] for r in novas}
    outras = [r for r in catalogo["rules"] if not r["rule_id"].startswith(PREFIXO) and not (r["rule_id"].startswith(DEPOIS) and r["match"]["canonical_id"] in daqui)]
    ocupadas = {r["match"]["canonical_id"] for r in outras} & daqui
    if ocupadas:
        raise SystemExit(f"{len(ocupadas)} linhas já têm outra regra curada")
    if gravar:
        REGRAS.write_text(json.dumps(catalogo | {"rules": outras + novas}, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    elif [r for r in catalogo["rules"] if r["rule_id"].startswith(PREFIXO)] != novas:
        raise SystemExit("regras_curadas.json não tem as regras que este script gera")
    print(len(novas), "regras em", len({r["match"]["document_id"] for r in novas}), "documentos")


if __name__ == "__main__":
    main("--gravar" in sys.argv[1:])
