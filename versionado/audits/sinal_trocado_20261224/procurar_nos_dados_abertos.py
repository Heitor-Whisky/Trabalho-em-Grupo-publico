"""Procura despesa com sinal trocado em todo documento dos dados abertos da CVM, também no que a companhia nunca corrigiu.

Uso: python -I procurar_nos_dados_abertos.py <pasta dos zips anuais> <parquet da seleção de companhias> <saida.csv>

Não importa o pacote marketdata. Duas perguntas, em cada demonstração, a do período do próprio documento (ÚLTIMO) e a do ano anterior que ele repete (PENÚLTIMO):
- fluxo: o lucro que abre o fluxo de caixa (6.01.01.xx) difere do lucro da DRE (3.07, 3.09 e 3.11)?
- atribuicao: a parte dos controladores mais a dos não controladores (3.11.01 e 3.11.02) difere do lucro consolidado (3.11)?
Só é candidato quando a diferença é o dobro de uma linha da DRE. Candidato não é erro: cada um é lido (candidatos_lidos.csv).
"""
import io
import re
import sys
import zipfile
from pathlib import Path

import pandas as pd

MINIMO, FOLGA = 5000.0, 4000.0  # reais
JANELA = ["company_id", "tipo", "DT_REFER", "VERSAO", "escopo", "ORDEM_EXERC", "DT_INI_EXERC"]
SUBTOTAIS = ["3.03", "3.05", "3.07", "3.09"]
LUCRO = re.compile("lucro|preju|resultado", re.I)


def ler(z, nome, tipo, escopo, companhias):
    if nome not in z.namelist():
        return None
    t = pd.read_csv(io.BytesIO(z.read(nome)), sep=";", encoding="latin-1", dtype=str, quoting=3)
    t = t.assign(company_id="BR_CVM_" + t["CD_CVM"].str.zfill(6), tipo=tipo, escopo=escopo)
    t = t[t["company_id"].isin(companhias)]
    return t.assign(valor=t["VL_CONTA"].astype(float) * t["ESCALA_MOEDA"].eq("MIL").map({True: 1000.0, False: 1.0}).astype(float))


def candidatos(dre, fluxo):
    """(candidatos, janelas comparadas pelo fluxo, janelas comparadas pela atribuição)"""
    def conta(codigo):
        return dre[dre["CD_CONTA"].eq(codigo)].groupby(JANELA)["valor"].first().rename(codigo)

    totais = pd.concat([conta(c) for c in ("3.07", "3.09", "3.11")], axis=1)
    abre = fluxo[fluxo["CD_CONTA"].str.fullmatch(r"6\.01\.01\.\d+") & fluxo["DS_CONTA"].str.contains(LUCRO) & fluxo["valor"].ne(0)].sort_values("CD_CONTA")
    abre = abre.groupby(JANELA)["valor"].first().rename("outro")
    pelo_fluxo = totais.join(abre, how="inner")
    bate = pd.concat([(pelo_fluxo[c] - pelo_fluxo["outro"]).abs().le(FOLGA) for c in totais], axis=1).any(axis=1)
    partes = dre[dre["CD_CONTA"].isin(["3.11.01", "3.11.02"])].groupby(JANELA)["valor"].sum().rename("outro")
    atribuido = totais[["3.11"]].join(partes[partes.ne(0)], how="inner")
    perguntas = [("fluxo", c, pelo_fluxo[~bate], c) for c in ("3.07", "3.11")] + [("atribuicao", "3.11", atribuido, "3.11")]
    linhas = dre[~dre["CD_CONTA"].str.startswith(("3.11", "3.99")) & ~dre["CD_CONTA"].isin(SUBTOTAIS) & dre["valor"].abs().gt(MINIMO)]
    achados = []
    for prova, total, t, coluna in perguntas:
        t = t.assign(diferenca=t[coluna] - t["outro"])
        t = t[t["diferenca"].abs().gt(MINIMO)].reset_index()
        j = linhas.merge(t[[*JANELA, coluna, "outro", "diferenca"]], on=JANELA)
        j = j[(2 * j["valor"] - j["diferenca"]).abs().le(FOLGA)]
        achados.append(j.assign(prova=prova, total=total, na_dre=j[coluna])[[*JANELA, "DENOM_CIA", "prova", "total", "na_dre", "outro", "CD_CONTA", "DS_CONTA", "valor"]])
    return pd.concat(achados, ignore_index=True), len(pelo_fluxo), len(atribuido)


def principal(zips, selecao, saida):
    companhias, partes, contagem = set(pd.read_parquet(selecao, columns=["company_id"])["company_id"]), [], [0, 0]
    for caminho in sorted(Path(zips).glob("*_cia_aberta_20*.zip")):
        achado = re.fullmatch(r"(dfp|itr)_cia_aberta_(\d{4})", caminho.stem)
        if not achado:
            continue
        with zipfile.ZipFile(caminho) as z:
            for escopo in ("con", "ind"):
                nome = "{}_cia_aberta_{}_{}_{}.csv"
                dre, *dfc = (ler(z, nome.format(achado[1], q, escopo, achado[2]), achado[1].upper(), escopo, companhias) for q in ("DRE", "DFC_MD", "DFC_MI"))
                t, a, b = candidatos(dre, pd.concat([x for x in dfc if x is not None]))
                partes.append(t)
                contagem = [contagem[0] + a, contagem[1] + b]
    t = pd.concat(partes, ignore_index=True).sort_values([*JANELA, "prova", "total", "CD_CONTA"])
    t.to_csv(saida, index=False)
    print(len(companhias), "companhias;", contagem[0], "janelas com fluxo de caixa e", contagem[1], "com atribuição;", len(t), "candidatos em", len(t.drop_duplicates(JANELA)), "janelas")
    return 0


if __name__ == "__main__":
    raise SystemExit(principal(*sys.argv[1:]))
