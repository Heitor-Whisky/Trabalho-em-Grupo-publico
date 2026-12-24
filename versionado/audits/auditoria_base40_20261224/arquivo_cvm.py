"""Os documentos da CVM por companhia, tipo, data e versão, com a versão em vigor em cada dia. Usado por doze_meses.py e documentos_substituidos.py.

As contas vêm de janelas.parquet (dados abertos, só a versão que sobreviveu) e, quando existe, de janelas_rad.parquet (as versões substituídas, lidas dos
pacotes do RAD por extrair_rad.py). Nada aqui importa o pacote marketdata.
"""
from collections import namedtuple
from functools import lru_cache

import numpy as np
import pandas as pd

Parcela = namedtuple("Parcela", "valor exata mista documento")
ESCOPOS = {"con": ("con", "ind"), "ind": ("ind",)}  # companhia sem consolidado na época: a parcela é a individual, marcada
VIZINHOS = 4  # documentos de cada lado, na prova da escala


@lru_cache(None)
def fim_de_mes(ref, menos=0):
    return str((pd.Period(ref[:7], "M") - menos).end_time.date())


@lru_cache(None)
def meses(inicio, fim):
    """Meses da janela pelo calendário: o primeiro e o último entram inteiros. Quando sobra um mês e o início é o último dia do mês, vale o seguinte."""
    n = (int(fim[:4]) - int(inicio[:4])) * 12 + int(fim[5:7]) - int(inicio[5:7]) + 1
    return n - (n > 1 and n % 3 == 1 and inicio == fim_de_mes(inicio))


def escalas(contas):
    """Documento que declara unidade e escreve em milhares: o ativo fica mil vezes menor que o dos vizinhos. Devolve {(chave, versão): 1000}."""
    ativos = {}
    for (cia, tipo, ref), versoes in contas.items():
        for versao, tabelas in versoes.items():
            valor = next((t[("ÚLT", ref, 0)] for e in ("con", "ind") if (t := tabelas.get((e, "1"))) and t.get(("ÚLT", ref, 0))), None)
            if valor:
                ativos.setdefault(cia, []).append((ref, tipo, versao, abs(valor)))
    saida = {}
    for cia, linhas in ativos.items():
        linhas.sort()
        logs = np.log10([x[3] for x in linhas])
        for i, (ref, tipo, versao, _) in enumerate(linhas):
            perto = np.delete(logs[max(0, i - VIZINHOS):i + VIZINHOS + 1], min(i, VIZINHOS))
            if len(perto) >= 2 and 2.5 < np.median(perto) - logs[i] < 3.5:
                saida[((cia, tipo, ref), versao)] = 1000.0
    return saida


class Arquivo:
    def __init__(self, documentos, janelas, companhias=None, catalogo=()):
        """``companhias``: só estas (códigos do índice da CVM). O código do documento pode diferir do da base, quando a companhia trocou de registro.
        ``catalogo``: registros do catálogo documental (números lidos de anexos, como o release do quarto trimestre), cada um com a data de entrega."""
        if companhias is not None:
            documentos, janelas = documentos[documentos["company_id"].isin(companhias)], janelas[janelas["company_id"].isin(companhias)]
        self.versoes, self.contas, self.recebido, self.id_doc = {}, {}, {}, {}
        for cia, tipo, ref, versao, recebido, id_doc in documentos[["company_id", "tipo", "DT_REFER", "VERSAO", "DT_RECEB", "ID_DOC"]].itertuples(index=False):
            chave = (cia, tipo, fim_de_mes(ref))
            self.versoes.setdefault(chave, []).append((int(versao), recebido))
            self.recebido[chave, int(versao)], self.id_doc[chave, int(versao)] = recebido, id_doc
        colunas = ["company_id", "tipo", "DT_REFER", "VERSAO", "escopo", "CD_CONTA", "ordem", "inicio", "fim", "valor"]
        for cia, tipo, ref, versao, escopo, conta, ordem, inicio, fim, valor in janelas[colunas].itertuples(index=False):
            if not isinstance(fim, str) or not isinstance(valor, float) or valor != valor:
                continue
            fluxo = isinstance(inicio, str)
            if fluxo and not "1990" < inicio <= fim:
                continue
            tabela = self.contas.setdefault((cia, tipo, fim_de_mes(ref)), {}).setdefault(int(versao), {}).setdefault((escopo, conta), {})
            janela = (ordem, fim_de_mes(fim), meses(inicio, fim) if fluxo else 0)
            if abs(valor) >= abs(tabela.get(janela, 0.0)):  # a mesma conta às vezes vem repetida com zero: vale a que tem número
                tabela[janela] = valor
        self.escala = escalas(self.contas)
        self.catalogo = {}
        for x in catalogo:
            if x.get("start_date") and x.get("status") == "validated":
                janela = (x["company_id"], x["account_code"], fim_de_mes(x["end_date"]), meses(x["start_date"], x["end_date"]))
                self.catalogo.setdefault(janela, []).append((float(x["value_original"]) * float(x["factor_to_brl"]), x["available_date"]))

    def em_vigor(self, chave, dia):
        entregues = [v for v, recebido in self.versoes.get(chave, []) if recebido <= dia]
        return max(entregues) if entregues else None

    def tabela(self, chave, dia, conta, escopo, versao=None):
        """(janelas da conta, versão usada, é a que estava em vigor, trocou de escopo), já na escala certa; None se nada tinha sido entregue até o dia."""
        versao = versao or self.em_vigor(chave, dia)
        guardadas = self.contas.get(chave)
        if versao is None or not guardadas:
            return None
        usada = versao if versao in guardadas else max(guardadas)
        fator = self.escala.get((chave, usada), 1.0)
        lidas = [(e, t) for e in ESCOPOS[escopo] if (t := guardadas[usada].get((e, conta)))]
        if not lidas:
            return None
        escolhido, tabela = lidas[0]
        misto = escolhido != escopo
        vazia = not any(tabela.values())
        for _, outra in lidas[1:]:  # quem ainda não consolidava entregou o consolidado zerado, ou só o ano anterior dele: vale o individual
            if trocadas := {k: v for k, v in outra.items() if v and not tabela.get(k) and (vazia or k[0] == "PEN")}:
                tabela, misto = {**tabela, **trocadas}, True
        return ({k: v * fator for k, v in tabela.items()} if fator != 1 else tabela), usada, usada == versao, misto


def codigos_do_indice(documentos, documento_da_linha):
    """A companhia de cada linha pelo índice da CVM (pelo número do documento), porque a base pode usar o código novo de quem trocou de registro."""
    por_id = documentos.drop_duplicates("ID_DOC").set_index("ID_DOC")["company_id"]
    partes = documento_da_linha.str.split("|", expand=True)
    return partes[4].map(por_id).fillna(partes[0])
