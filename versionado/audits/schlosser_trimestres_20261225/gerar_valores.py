"""Gera as entradas "valores" de datas_de_prova.json para os trimestres isolados da Schlosser (003549) que repetem o acumulado.

Uso: python versionado/audits/schlosser_trimestres_20261225/gerar_valores.py [--gravar]

O mecanismo está em LEIA_ME.md. ``janelas.csv`` diz a coluna errada e o documento, já entregue, que traz o acumulado até o trimestre anterior; ``linhas.csv`` traz a DRE consolidada
desses documentos, em R$ mil, com o ``canonical_id`` das linhas que a regra de escala do catálogo ocupa. O script confere cada coluna com a variação do patrimônio e para na
primeira que não fecha. Sem ``--gravar`` só confere que o arquivo tem as entradas que ele gera.
"""
import csv
import json
import sys
from pathlib import Path

PASTA = Path(__file__).resolve().parent
ARQUIVO = PASTA.parents[1] / "live/datas_de_prova.json"
MOTIVO = "quarter_column_repeats_year_to_date"
FOLGA = 2  # R$ mil: arredondamento
IDENTIDADES = (("3.01", "3.02", "3.03"), ("3.03", "3.04", "3.05"), ("3.05", "3.06", "3.07"), ("3.07", "3.08", "3.09"), ("3.09", "3.10", "3.11"))
# O patrimônio não varia pelo lucro nestas janelas (R$ 4 mil e R$ 30 mil de diferença); a prova é o acumulado, que o fluxo de caixa ou o valor adicionado repete nas duas pontas.
OUTRA_PROVA = {("2020-04-01", "2020-06-30"): (-65, -114), ("2021-04-01", "2021-06-30"): (-240, -415)}
# O ITR 03/2021 traz no comparativo de 03/2020 os números do ano inteiro de 2020: vale o documento do próprio período.
COMPARATIVO = ("104648", "2020-01-01", "2020-03-31", "97720")


def ler(nome):
    with open(PASTA / nome, encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def colunas():
    """({(documento, início, fim): {conta: linha}}, {documento: entrega})."""
    saida, entregue = {}, {}
    for r in ler("linhas.csv"):
        saida.setdefault((r["documento"], r["inicio"], r["fim"]), {})[r["conta"]] = r
        entregue[r["documento"]] = r["entregue"]
    return saida, entregue


def mil(coluna):
    return {c: int(r["valor_mil"]) for c, r in coluna.items()}


def fechar(caso, valor, publicado):
    """A divisão entre os sócios acompanha o total quando o documento a publica (não há minoritários no balanço); as duas zeradas ficam para a política do motor."""
    if publicado.get("3.11.01") or publicado.get("3.11.02") or caso["fim"] < "2021":
        valor |= {"3.11.01": valor["3.11"], "3.11.02": 0}
    else:
        valor |= {"3.11.01": 0, "3.11.02": 0}
    for a, b, total in IDENTIDADES:
        if abs(valor[a] + valor[b] - valor[total]) > FOLGA:
            raise SystemExit(f"{caso['documento']}, {caso['inicio']} a {caso['fim']}: {a} mais {b} não dá {total}")
    return valor


def valores():
    """{documento: ({canonical_id: valor em reais}, [texto de cada coluna], entrega)}, só das linhas que mudam."""
    todas, entregue = colunas()
    novas = []
    for caso in ler("janelas.csv"):
        doc, inicio, fim, anterior = caso["documento"], caso["inicio"], caso["fim"], caso["documento_anterior"]
        ano, antes = f"{fim[:4]}-01-01", {"06": "03-31", "09": "06-30"}[fim[5:7]]
        trocada = caso["acumulado_no_lugar_do_trimestre"] == "sim"
        if entregue[anterior] > entregue[doc]:
            raise SystemExit(f"{doc}: o documento {anterior} é posterior")
        acumulado, velho = mil(todas[doc, inicio if trocada else ano, fim]), mil(todas[anterior, ano, f"{fim[:4]}-{antes}"])
        publicado = {j: mil(todas[doc, j, fim]) for j in (ano, inicio)}
        certo = {c: acumulado.get(c, 0) - velho.get(c, 0) for c in set(acumulado) | set(velho)}
        if (inicio, fim) in OUTRA_PROVA:
            if (velho["3.11"], acumulado["3.11"]) != OUTRA_PROVA[inicio, fim]:
                raise SystemExit(f"{doc}, {fim}: o acumulado não é o provado")
        elif abs(certo["3.11"] - int(caso["variacao_do_patrimonio_no_trimestre_mil"])) > FOLGA:
            raise SystemExit(f"{doc}, {fim}: o lucro do trimestre não é a variação do patrimônio")
        if trocada:
            if publicado[ano]["3.11"] != 0 or abs(acumulado["3.11"] - int(caso["variacao_do_patrimonio_no_ano_mil"])) > FOLGA:
                raise SystemExit(f"{doc}, {fim}: a coluna do trimestre não é o acumulado")
            novas.append((doc, ano, fim, fechar(caso, dict(acumulado), publicado[ano]), "o acumulado, publicado zerado, é o que está na coluna do trimestre"))
        novas.append((doc, inicio, fim, fechar(caso, certo, publicado[inicio]), f"o trimestre é o acumulado menos o do documento {anterior}, de {entregue[anterior]}"))
    doc, inicio, fim, proprio = COMPARATIVO
    novas.append((doc, inicio, fim, fechar({"documento": doc, "inicio": inicio, "fim": fim}, mil(todas[proprio, inicio, fim]), mil(todas[doc, inicio, fim])),
                  f"o comparativo traz o ano de 2020; valem os números do documento {proprio}, do próprio período"))
    saida = {}
    for doc, inicio, fim, valor, texto in sorted(novas, key=lambda n: (int(n[0]), n[2], n[1])):
        linhas = {r["canonical_id"]: valor.get(c, 0) for c, r in todas[doc, inicio, fim].items() if valor.get(c, 0) != int(r["valor_mil"])}
        if "" in linhas:
            raise SystemExit(f"{doc}: linha sem canonical_id")
        antigas = saida.setdefault(doc, ({}, [], entregue[doc]))
        antigas[0].update({c: str(v * 1000) for c, v in linhas.items()})
        antigas[1].append(f"{inicio} a {fim}, lucro de R$ {todas[doc, inicio, fim]['3.11']['valor_mil']} mil para R$ {valor['3.11']} mil: {texto}")
    return saida


def documentos(atuais):
    """As entradas de datas_de_prova.json com as desta pasta. A linha que já tem entrada de outra correção fica com o valor daqui, e uma linha tem uma entrada só."""
    novas = valores()
    donas = {c for ids, _, _ in novas.values() for c in ids}
    saida = []
    for e in atuais:
        if e["reason"] == MOTIVO:
            continue
        if "valores" in e and donas & set(e["valores"]):
            e = e | {"valores": {c: v for c, v in e["valores"].items() if c not in donas}}
        if e.get("valores") != {}:
            saida.append(e)
    for doc, (ids, textos, data) in novas.items():
        saida.append({"company_id": "BR_CVM_003549", "document_id": doc, "filing_version": 1, "prefixo": f"V12-SCALE-{doc}-", "de": data, "para": data, "valores": dict(sorted(ids.items())),
                      "reason": MOTIVO, "source_location": "DRE consolidada. A coluna do trimestre isolado repete o acumulado do ano. " + "; ".join(textos) + ". A escala declarada (UNIDADE) está "
                      "errada, e os números são milhares: a regra de escala do catálogo só multiplicava por mil a coluna errada. Prova em versionado/audits/schlosser_trimestres_20261225"})
    return saida


def main(gravar):
    registro = json.loads(ARQUIVO.read_text(encoding="utf8"))
    novo = registro | {"documentos": documentos(registro["documentos"])}
    if gravar:
        ARQUIVO.write_text(json.dumps(novo, ensure_ascii=False, indent=1) + "\n", encoding="utf8")
    elif novo != registro:
        raise SystemExit("datas_de_prova.json não tem as entradas que este script gera")
    novas = valores()
    print(sum(len(ids) for ids, _, _ in novas.values()), "linhas em", len(novas), "documentos")


if __name__ == "__main__":
    main("--gravar" in sys.argv[1:])
