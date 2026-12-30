"""Contas que os próprios documentos da companhia desmentem: os critérios das buscas de 24 e 25/12/2026, num lugar só.

O mecanismo, em português simples: no formulário da CVM cada demonstração é um quadro à parte, e a companhia digita o mesmo número em mais de um. O lucro está na
demonstração do resultado (DRE, 3.11), na mutação do patrimônio (DMPL, 5.05.01), no valor adicionado (DVA, 7.08.04), na abertura do fluxo de caixa (DFC, 6.01.01.01) e na
soma da parte dos sócios; a parte dos controladores é também o lucro da demonstração individual; e o trimestre isolado é a diferença entre dois acumulados. Quando um
quadro sai errado, os outros dizem o certo.

Cada critério abaixo é o de uma pasta de versionado/audits (``TIPOS``), aprovado pelo pesquisador em cartão, igual para todas as companhias. Aqui ele roda sobre as linhas de
qualquer documento, também o da safra nova. O resultado são propostas (``Achado``): com ``leitura`` vazia, a prova está completa e a regra pode ser escrita; com ``leitura``,
alguém tem de abrir o documento, e o texto diz por quê. Nada aqui grava regra: quem lê as linhas e escreve os arquivos é marketdata/live/regras_de_conta.py.

Uma linha só aceita uma regra, e um critério usa o valor que o anterior corrigiu: por isso a ordem de ``procurar`` importa, e as linhas que o catálogo já corrige entram com o
valor corrigido.
"""
import re
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Optional

FOLGA = 2000.0  # reais: cada quadro arredonda em milhares por si
SOMA = 4000.0  # uma conta com três arredondamentos
EXATA = 1000.0  # a última casa do milhar
QUADROS = 5000.0  # a DRE soma linhas arredondadas, e os outros quadros arredondam uma vez só
CORTE = 0.01  # diferença menor que 1% do lucro fica como publicada
PARADO = 0.2  # o patrimônio dos minoritários ficou parado: mudou menos que esta fração do lucro que a DMPL lhes dá
PELA_INDIVIDUAL = "o lucro da demonstração individual no trimestre"
TOTAIS = {"3.03": 2, "3.05": 4, "3.07": 6, "3.09": 8, "3.11": 10}  # o total soma as contas de primeiro nível até esse número
PARCELAS, SOCIOS = ("3.07", "3.08", "3.09", "3.10"), ("3.11.01", "3.11.02")
CONTROLADORES, MINORITARIOS, TODOS = "Patrimônio Líquido", "Participação dos Não Controladores", "Patrimônio Líquido Consolidado"  # as colunas da DMPL
DESPESA = re.compile(r"custo|despesa|provis|perda|dedu", re.I)
LUCRO = re.compile(r"lucro|preju|result", re.I)
DOS_MINORITARIOS = re.compile(r"n[ãa]o controladores|minorit[áa]rios|participantes em scps", re.I)
JUROS = re.compile(r"juros", re.I)  # a reversão dos juros sobre o capital próprio
DEPRECIACAO = re.compile(r"depre|amo[rs]ti|exaust|mais.valia", re.I)
NAO_E_DEPRECIACAO = re.compile(r"[áa]gio|capta|juros|antecipad|recuper[áa]vel|impairment|custo.{0,12}transa", re.I)  # o que a definição do EBITDA deixa fora
# tipo: (prefixo da regra, motivo, categoria, pasta do critério e da decisão)
TIPOS = {
    "sinal_trocado": ("SIGN_FLIP_", "expense_line_filed_with_flipped_sign", "documentary_sign_review", "sinal_trocado_20261224"),
    "minoritarios_na_descontinuada": ("NCI_IN_DISCONTINUED_", "noncontrolling_share_filed_as_discontinued", "documentary_statement_review", "minoritarios_na_descontinuada_20261224"),
    "lucro": ("STATEMENT_PROOF_", "income_contradicted_by_same_document", "documentary_statement_review", "erros_de_conta_20261224"),
    "receita": ("STATEMENT_PROOF_", "cost_filed_inside_revenue", "documentary_statement_review", "erros_de_conta_20261224"),
    "caixa": ("STATEMENT_PROOF_", "operating_cash_omits_component", "documentary_statement_review", "erros_de_conta_20261224"),
    "total_da_individual": ("TOTAL_IS_OWNERS_SHARE_", "total_is_owners_share", "documentary_statement_review", "total_da_individual_20261225"),
    "trimestre_em_branco": ("BLANK_QUARTER_", "quarter_left_blank_as_zero_contradicted_by_year_to_date", "documentary_contradiction", "divisao_do_lucro_complemento_20261225"),
    "trimestre_isolado": ("ISOLATED_QUARTER_", "isolated_quarter_contradicts_accumulated", "documentary_statement_review", "trimestre_isolado_20261225"),
    "subtracao_errada": ("WRONG_PERIOD_", "column_filed_with_another_period", "documentary_statement_review", "colunas_de_outro_periodo_20261224"),
    "lucro_na_linha_dos_minoritarios": ("OWNERS_IN_NCI_LINE_", "owners_profit_filed_as_non_controlling", "documentary_attribution_review", "lucro_dos_controladores_20261224"),
    "zero_dos_controladores": ("OWNERS_ZERO_CONTRADICTED_", "zero_owners_profit_contradicted_by_individual_statement", "documentary_contradiction", "lucro_dos_controladores_20261224"),
    "divisao_pela_mutacao": ("OWNERS_FROM_EQUITY_STATEMENT_", "profit_split_from_statement_of_changes_in_equity", "documentary_attribution_review", "divisao_do_lucro_20261225"),
    "divisao_desmentida": ("OWNERS_SPLIT_CONTRADICTED_", "profit_split_contradicted_by_the_document_without_proof_of_the_right_one", "documentary_contradiction", "divisao_do_lucro_20261225"),
    "divisao_confirmada": ("OWNERS_CONFIRMED_BY_DOCUMENT_", "owners_profit_confirmed_by_same_document", "documentary_attribution_review", "divisao_do_lucro_complemento_20261225"),
    "divisao_repetida": ("OWNERS_CONFIRMED_BY_DOCUMENT_", "owners_profit_confirmed_by_other_document_same_window", "documentary_attribution_review", "divisao_do_lucro_complemento_20261225"),
    "divisao_em_outro_documento": ("OWNERS_PROVEN_BY_OTHER_DOCUMENT_", "owners_profit_proven_by_other_document", "documentary_attribution_review", "divisao_do_lucro_complemento_20261225"),
    "partes_em_zero": ("OWNERS_BLANK_AS_ZERO_", "owners_profit_confirmed_by_individual_statement", "documentary_attribution_review", "janelas_fora_do_catalogo_20261225"),
    "controladores_com_o_total": ("OWNERS_REPEAT_TOTAL_", "owners_share_repeats_total", "documentary_statement_review", "controladores_com_o_total_20261224"),
    "depreciacao_zerada": ("DVA_DEPRECIATION_ZEROED_", "depreciation_zero_contradicted_by_retentions_total", "documentary_statement_review", "depreciacao_zerada_20261225"),
}
DA_DIVISAO = {"divisao_pela_mutacao", "divisao_desmentida"}  # o acumulado errado pela DMPL: o trimestre do mesmo documento repete o erro
PROVADAS = {"divisao_pela_mutacao", "divisao_confirmada", "divisao_repetida", "lucro_na_linha_dos_minoritarios"}
# a linha que fica vazia por outro motivo que o do tipo: (motivo, categoria)
VAZIAS = {"divisao_em_outro_documento": ("minority_profit_contradicted_by_same_document", "documentary_contradiction")}


@dataclass
class Achado:
    """Uma janela com erro: as linhas que mudam (``(linha, valor)``; None esvazia), a prova, e desde quando ela existe."""

    tipo: str
    janela: "Janela"
    mudancas: list
    texto: str
    desde: str
    leitura: str = ""  # por que alguém tem de ler o documento antes; vazia, a prova está completa
    mantida: str = ""  # a janela já foi lida e ficou como publicada: o porquê
    marca: bool = False  # a janela não foi informada (mark_not_reported_window), em vez de valor vazio
    apoio: tuple = ()  # as linhas de que a conta parte: se uma delas foi corrigida, o achado só vale desde a data da correção


@dataclass
class Janela:
    """As linhas de uma versão de um documento numa janela e numa coluna (ÚLTIMO ou PENÚLTIMO), do consolidado e da individual."""

    documento: str
    versao: int
    inicio: str
    fim: str
    ordem: str
    entregue: str
    linhas: dict = field(default_factory=dict)  # (consolidado, quadro, conta, coluna da DMPL) -> linha
    a_refazer: bool = False  # a coluna inteira é uma conta mal feita: o lucro sozinho não se corrige

    def linha(self, quadro, conta, coluna="", consolidado=True) -> Optional[dict]:
        return self.linhas.get((consolidado, quadro, conta, coluna))

    def valor(self, quadro, conta, coluna="", consolidado=True) -> Optional[float]:
        r = self.linha(quadro, conta, coluna, consolidado)
        return r["valor"] if r else None

    def dre(self, conta, consolidado=True) -> Optional[float]:
        return self.valor("DRE", conta, "", consolidado)

    def contas(self, quadro, consolidado=True) -> dict:
        """{conta: linha} do quadro, só das linhas com valor."""
        return {k[2]: r for k, r in self.linhas.items() if k[0] == consolidado and k[1] == quadro and not k[3] and r["valor"] is not None}

    def fluxo(self, consolidado=True) -> list:
        """As linhas do fluxo de caixa, pelo método que o documento usa."""
        return [r for k, r in sorted(self.linhas.items(), key=lambda x: x[0][:3]) if k[0] == consolidado and k[1].startswith("DFC") and r["valor"] is not None]

    @property
    def dias(self) -> int:
        return (date.fromisoformat(self.fim) - date.fromisoformat(self.inicio)).days

    @property
    def longa(self) -> bool:
        return self.dias > 100


def perto(a, b, folga=FOLGA) -> bool:
    return a is not None and b is not None and abs(a - b) <= folga


def menos(a, b) -> Optional[float]:
    """a - b; None se falta uma das parcelas."""
    return None if a is None or b is None else a - b


def mil(valor) -> str:
    return f"R$ {valor / 1000:.0f} mil"


def vespera(dia: str) -> str:
    return str(date.fromisoformat(dia) - timedelta(days=1))


class Companhia:
    """As janelas de uma companhia, em todas as versões de todos os documentos. ``linhas``: dicts com ``valor`` (o que vale depois do catálogo; None, vazio) e ``regra`` (a
    linha já tem regra curada, e não recebe outra). ``lidas``: {(documento, início, fim): (tipos, motivo, dia da leitura)} das janelas já lidas e mantidas."""

    def __init__(self, linhas: list, lidas: Optional[dict] = None):
        self.lidas = lidas or {}
        self.janelas, self.balanco, self._na_descontinuada = {}, defaultdict(dict), {}
        for r in linhas:
            if r["statement_type"] in ("BPP", "BPA"):
                self.balanco[r["document_id"], r["filing_version"], r["consolidated"], r["account_code"]][r["end_date"]] = r["valor"]
                continue
            if not r["start_date"] or not r["end_date"]:
                continue
            chave = (r["document_id"], r["filing_version"], r["start_date"], r["end_date"], r["exercise_order"])
            j = self.janelas.setdefault(chave, Janela(*chave, r["filing_date"] or ""))
            j.linhas[r["consolidated"], r["statement_type"], r["account_code"], r["equity_column"] or ""] = r
        self.por_periodo, self.por_documento, self.que_comecam, self.que_terminam = (defaultdict(list) for _ in range(4))
        for j in sorted(self.janelas.values(), key=lambda j: (j.entregue, j.versao, j.documento)):
            self.por_periodo[j.inicio, j.fim].append(j)
            self.por_documento[j.documento, j.versao, j.fim].append(j)
            self.que_comecam[j.inicio].append(j)
            self.que_terminam[j.fim].append(j)

    def na_descontinuada(self, j: Janela) -> list:
        """O tamanho da parcela dos minoritários lançada na 3.10 em cada janela do documento, medido uma vez, antes de qualquer correção dele."""
        chave = (j.documento, j.versao)
        if chave not in self._na_descontinuada:
            self._na_descontinuada[chave] = [_parcela_na_descontinuada(o, so_o_tamanho=True) for o in self.janelas.values() if (o.documento, o.versao) == chave]
        return self._na_descontinuada[chave]

    def outras(self, j: Janela) -> list:
        """A mesma janela nos outros documentos, da entrega mais antiga à mais nova."""
        return [o for o in self.por_periodo[j.inicio, j.fim] if (o.documento, o.versao) != (j.documento, j.versao)]

    def acumulado(self, j: Janela) -> Optional[Janela]:
        """O acumulado do mesmo documento que termina com o trimestre isolado ``j``."""
        achadas = [o for o in self.por_documento[j.documento, j.versao, j.fim] if o.inicio < j.inicio and o.ordem == j.ordem and o.dias < 370]
        return min(achadas, key=lambda o: o.inicio) if achadas and not j.longa else None

    def anterior(self, acumulado: Janela, trimestre: Janela, consolidado=True) -> Optional[Janela]:
        """O acumulado até o trimestre anterior, no documento mais novo já entregue."""
        achadas = [o for o in self.por_periodo[acumulado.inicio, vespera(trimestre.inicio)] if o.entregue <= trimestre.entregue and o.linha("DRE", "3.11", "", consolidado)]
        return achadas[-1] if achadas else None

    def minoritarios_no_patrimonio(self, j: Janela) -> float:
        """O maior saldo dos minoritários no balanço (2.03.09) e na DMPL do documento."""
        saldos = [v for v in self.balanco.get((j.documento, j.versao, True, "2.03.09"), {}).values() if v]
        saldos += [r["valor"] for o in self.janelas.values() if (o.documento, o.versao) == (j.documento, j.versao)
                   for (c, q, conta, coluna), r in o.linhas.items() if q == "DMPL" and c and coluna == MINORITARIOS and conta != "5.05.01" and r["valor"]]
        return max(map(abs, saldos), default=0.0)

    def variacao_dos_minoritarios(self, j: Janela) -> Optional[float]:
        saldos = self.balanco.get((j.documento, j.versao, True, "2.03.09"), {})
        abertura, fecho = saldos.get(vespera(j.inicio)), saldos.get(j.fim)
        return None if abertura is None or fecho is None else fecho - abertura

    def aceitar(self, achado: Achado) -> Optional[Achado]:
        """Tira do achado as linhas que já têm regra e leva o resto ao valor novo. None se nada sobra."""
        achado.mudancas = [(r, v) for r, v in achado.mudancas if r is not None and not r["regra"] and (achado.marca or v != r["valor"])]
        if not achado.mudancas:
            return None
        achado.desde = max([achado.desde, *(r["desde"] for r in achado.apoio if r)])
        j = achado.janela
        tipos, motivo, dia = self.lidas.get((j.documento, j.inicio, j.fim), ((), "", ""))
        if achado.tipo in tipos:
            novo = next((o for o in reversed(self.outras(j)) if o.entregue > dia), None)
            if "a ler" in motivo:  # quem leu não decidiu: ficou à espera de outro documento
                achado.leitura = f"olhada em {dia} e sem decisão: {motivo}"
            elif novo:
                achado.leitura = f"lida em {dia} e mantida ({motivo}); o documento {novo.documento}, de {novo.entregue}, é posterior à leitura e traz a mesma janela"
            else:
                achado.mantida = f"lida em {dia} e mantida: {motivo}"
        if not achado.leitura and not achado.mantida:
            for r, v in achado.mudancas:
                r["valor"], r["regra"], r["desde"] = v, achado.tipo, achado.desde
        return achado


def abre_antes(r: dict) -> bool:
    """A linha do fluxo de caixa traz o lucro antes dos impostos. A ressalva que vale só para outro ano, como "(2010 antes do imposto)" na coluna de 2011, não conta."""
    return bool(re.search("antes", re.sub(r"\((\d{4}) [^)]*\)", lambda m: m[0] if m[1] == r["end_date"][:4] else "", r["account_name"] or ""), re.I))


def abertura(j: Janela, consolidado=True) -> Optional[dict]:
    """A linha do lucro que abre o fluxo de caixa."""
    return next((r for r in j.fluxo(consolidado) if re.fullmatch(r"6\.01\.01\.\d+", r["account_code"]) and LUCRO.search(r["account_name"] or "") and r["valor"]), None)


# ---- a despesa com sinal trocado


def com_o_sinal_certo(dre: dict, conta: str) -> dict:
    """{conta: valor} da demonstração com a conta, as filhas e os totais que a somam no lugar certo; só o que muda."""
    x, nivel = dre[conta], int(conta.split(".")[1])
    novo = {c: -v for c, v in dre.items() if c == conta or c.startswith(conta + ".")}
    pai = conta.rpartition(".")[0]
    while "." in pai:
        if pai in dre:
            novo[pai] = dre[pai] - 2 * x
        pai = pai.rpartition(".")[0]
    novo |= {c: dre[c] - 2 * x for c, ate in TOTAIS.items() if nivel <= ate and c in dre}
    return {c: v for c, v in novo.items() if v != dre[c]}


def sinal_trocado(cia: Companhia, j: Janela, con: bool):
    """O lucro erra pelo dobro de uma conta. Prova: o lucro que abre o fluxo de caixa ou, sem ele, a soma da parte dos sócios com outro número da companhia que a confirme."""
    linhas = j.contas("DRE", con)
    dre = {c: r["valor"] for c, r in linhas.items()}
    if "3.11" not in dre:
        return None
    abre, partes = abertura(j, con), dre.get("3.11.01", 0) + dre.get("3.11.02", 0) if con else 0
    provas = []
    if abre and not any(perto(dre.get(c), abre["valor"], QUADROS) for c in ("3.07", "3.09", "3.11")):
        provas.append(("fluxo", abre["valor"], "3.07" if abre_antes(abre) else "3.11"))
    if partes and not perto(partes, dre["3.11"], QUADROS):
        provas.append(("partes", partes, "3.11"))
    for prova, certo, total in provas:
        dobro = dre.get(total, 0) - certo
        iguais = [c for c, v in dre.items() if c.count(".") <= 3 and not c.startswith(("3.11", "3.99")) and c not in TOTAIS and abs(v) > QUADROS and perto(2 * v, dobro, QUADROS)]
        if not iguais:
            continue
        conta = min(iguais, key=lambda c: (c.count("."), c))
        muda = com_o_sinal_certo(dre, conta)
        if total not in muda:
            continue
        nome, leitura = linhas[conta]["account_name"], ""
        desde = j.entregue
        if prova == "fluxo":
            texto = f"{abre['account_name']!r} ({abre['account_code']}) do fluxo de caixa do mesmo documento: {mil(certo)}, contra {mil(muda[total])} depois da correção"
            if dre[conta] <= 0 or not DESPESA.search(nome or ""):
                leitura = f"a conta {conta} ({nome}) pode ter mesmo esse sinal: a igualdade pode ser coincidência"
        else:
            confirma, desde = _outro_numero(cia, j, con, conta, muda)
            texto = f"a parte dos controladores mais a dos não controladores, no mesmo documento: {mil(certo)}, contra {mil(muda[total])} depois da correção; {confirma}"
            if not confirma:
                texto, leitura = texto.rstrip("; "), "só a soma das partes confirma: outro número da companhia tem de confirmar também"
        yield Achado("sinal_trocado", j, [(linhas[c], v) for c, v in muda.items()], f"a conta {conta} ({nome}) está com o sinal trocado. Prova: {texto}", desde, leitura)
        return


def _outro_numero(cia, j, con, conta, muda):
    """(texto, data) do segundo número que confirma a conta no sinal certo: no acumulado, os outros quadros; no trimestre, a diferença entre os acumulados."""
    if j.longa:
        outros = {q: j.valor(q, c, col, con) for q, c, col in (("DVA", "7.08.04", ""), ("DMPL", "5.05.01", TODOS if con else CONTROLADORES))}
        if all(perto(v, muda["3.11"], QUADROS) for v in outros.values()):
            return "o mesmo lucro está no valor adicionado (7.08.04) e na mutação do patrimônio (5.05.01)", j.entregue
        return "", j.entregue
    acumulado = cia.acumulado(j)
    antes = acumulado and cia.anterior(acumulado, j, con)
    agora, ate = (o.dre(conta, con) if o else None for o in (acumulado, antes))
    if agora is not None and ate is not None and perto(agora - ate, muda[conta], QUADROS):
        return f"o acumulado do ano menos o do documento {antes.documento} dá {mil(agora - ate)} na conta", max(j.entregue, antes.entregue)
    return "", j.entregue


# ---- a parte dos minoritários lançada nas operações descontinuadas


def minoritarios_na_descontinuada(cia: Companhia, j: Janela, con: bool):
    """A parte dos minoritários foi para a 3.10, e o total publicado é só o dos controladores. O documento entra inteiro quando uma janela dele difere 1% ou mais do publicado, para o
    trimestre e o acumulado ficarem na mesma base."""
    achado = _parcela_na_descontinuada(j) if con else None
    if achado and any(tamanho >= CORTE for tamanho in cia.na_descontinuada(j)):
        yield achado


def _parcela_na_descontinuada(j: Janela, so_o_tamanho: bool = False):
    """O ``Achado`` da janela, ou None; com ``so_o_tamanho``, a fração do lucro publicado que a parcela dos minoritários representa (0 sem achado)."""
    nada = 0.0 if so_o_tamanho else None
    linhas = j.contas("DRE")
    dre = {c: r["valor"] for c, r in linhas.items()}
    if not dre.get("3.10") or "3.09" not in dre or "3.11" not in dre or not perto(dre["3.09"] + dre["3.10"], dre["3.11"]):
        return nada
    individual, adicionado, fluxo = j.dre("3.11", False), j.valor("DVA", "7.08.04"), j.valor("DFC_MI", "6.01.01.01")
    total, deles, dos_outros = (j.valor("DMPL", "5.05.01", c) for c in (TODOS, CONTROLADORES, MINORITARIOS))
    igual, partes = perto(individual, dre["3.11"]), [dre.get(c) for c in SOCIOS]
    if not igual and all(partes) and perto(sum(partes), dre["3.11"]) and perto(individual, partes[0]):
        return nada  # o publicado já soma as duas partes: a 3.10 é mesmo de operação descontinuada
    chamadas = [c for c in dre if c.startswith("3.10.") and DOS_MINORITARIOS.search(linhas[c]["account_name"] or "") and dre[c]]
    candidatas = [(sum(dre[c] for c in chamadas), " e ".join(chamadas))] if chamadas else [(dre[c], c) for c in ("3.10", "3.10.01", "3.10.02") if dre.get(c)]
    for parcela, conta in candidatas:
        if abs(parcela) <= FOLGA:
            continue
        certo, provas, so_a_divisao = dre["3.11"] - parcela, [], False
        if chamadas:
            provas.append("o nome da conta (" + "; ".join(linhas[c]["account_name"] for c in chamadas) + ")")
        if perto(j.valor("DVA", "7.08.04.04"), -parcela):
            provas.append("o valor adicionado (7.08.04.04)")
        if perto(dos_outros, -parcela) and perto(total, certo):
            provas.append("a mutação do patrimônio (5.05.01)")
        if perto(partes[1], parcela) and perto(partes[0], certo) or perto(partes[0], parcela) and perto(partes[1], certo):
            so_a_divisao = not provas
            provas.append("a divisão entre os sócios, que repete a parcela com o mesmo sinal")
        if not provas or so_a_divisao and not igual:  # sozinha, a divisão pode ser a de uma operação descontinuada de verdade
            continue
        confirma = [nome for nome, sim in (("o lucro da demonstração individual é igual à parte dos controladores", igual),
                                           ("a mutação do patrimônio traz a mesma parte dos controladores", perto(deles, dre["3.11"])),
                                           ("o valor adicionado traz o mesmo lucro total", perto(adicionado, certo)), ("o fluxo de caixa parte do mesmo lucro total", perto(fluxo, certo))) if sim]
        tres = perto(total, certo) and perto(deles, dre["3.11"]) and perto(dos_outros, -parcela)
        if individual is not None and not igual and not tres or perto(adicionado, fluxo) and not perto(adicionado, certo) and not perto(adicionado, dre["3.11"]):
            confirma = []
        novas = {"3.10": dre["3.10"] - parcela, "3.11": certo, "3.11.01": dre["3.11"], "3.11.02": -parcela}
        texto = (f"a parte dos sócios não controladores, {mil(-parcela)}, foi lançada na conta {conta}, das operações descontinuadas, e o lucro (3.11) de {mil(dre['3.11'])} ficou sem ela. "
                 f"Mostram de quem é a parcela: {'; '.join(provas)}. " + (f"O lucro total é {mil(certo)}: {'; '.join(confirma)}" if confirma else
                                                                         "Nenhum outro quadro confirma o lucro total, que fica vazio"))
        if so_o_tamanho:
            return abs(parcela) / abs(dre["3.11"]) if dre["3.11"] else 1.0
        return Achado("minoritarios_na_descontinuada", j, [(linhas.get(c), v if confirma or c == "3.11.01" and igual else None) for c, v in novas.items()], texto, j.entregue)
    return nada


# ---- o lucro que os outros quadros do documento desmentem


def folga_da(dif: float) -> float:
    """Em diferença pequena a folga encolhe, para o arredondamento não passar por prova."""
    return max(1500.0, min(QUADROS, abs(dif) / 10))


def testemunhas(j: Janela, con: bool) -> list:
    """[(quadro, texto, valor)]: o lucro da janela nos outros quadros. Sem minoritários, a soma dos sócios e a individual só repetem o total e não são outra prova."""
    achadas = [("DMPL", "mutação do patrimônio (5.05.01)", j.valor("DMPL", "5.05.01", TODOS if con else CONTROLADORES, con)), ("DVA", "valor adicionado (7.08.04)", j.valor("DVA", "7.08.04", "", con))]
    abre = abertura(j, con)
    if abre and not abre_antes(abre):
        achadas.append(("DFC", f"fluxo de caixa ({abre['account_code']}, {abre['account_name']})", abre["valor"]))
    deles, outros, individual = j.dre("3.11.01"), j.dre("3.11.02"), j.dre("3.11", False)
    if con and deles is not None and outros:
        achadas.append(("sócios", "soma dos sócios (3.11.01 e 3.11.02)", deles + outros))
    parte = j.valor("DVA", "7.08.04.04") or outros
    if con and individual and parte:
        achadas.append(("individual", "demonstração individual e parte dos não controladores", individual + parte))
    return [t for t in achadas if t[2] is not None]


def primeira_errada(dre: dict, outro: dict, dif: float) -> Optional[dict]:
    """As contas que mudam no outro documento, todas pela mesma diferença, de uma conta até o lucro: {conta: valor certo}. None se não é esse o desenho."""
    contas = [c for c in ("3.02", "3.03", "3.05", "3.07", "3.08", "3.09", "3.10", "3.11") if dre.get(c) is not None and outro.get(c) is not None]
    muda = {c for c in contas if perto(outro[c], dre[c] + dif, folga_da(dif))}
    if any(not perto(outro[c], dre[c], folga_da(dif)) for c in contas if c not in muda and c > "3.03"):
        return None
    linha = [c for c in contas if c not in ("3.08", "3.10")]
    desenhos = [{"3.08", "3.09", "3.11"}, {"3.10", "3.11"}] + [set(linha[i:]) for i in range(len(linha))]
    return {c: dre[c] + dif for c in muda} if muda in desenhos and "3.11" in muda and len(muda) > 1 else None


def documento_inteiro(dre: dict, outro: dict, alvo: float, folga: float) -> Optional[dict]:
    """O outro documento corrige mais de uma conta: valem as dele, se a receita é a mesma e a demonstração dele fecha no lucro provado."""
    contas = ("3.05", *PARCELAS, "3.11")
    if any(outro.get(c) is None or dre.get(c) is None for c in contas) or outro.get("3.01") is None or not perto(outro["3.01"], dre.get("3.01"), 0):
        return None
    if not perto(outro["3.07"] + outro["3.08"], outro["3.09"], QUADROS) or not perto(outro["3.09"] + outro["3.10"], outro["3.11"], QUADROS) or not perto(outro["3.11"], alvo, folga):
        return None
    return {c: outro[c] for c in contas if outro[c] != dre[c]} | {"3.11": alvo}


def mais_o_trimestre(cia: Companhia, j: Janela, con: bool, dre: dict, alvo: float, folga: float) -> Optional[tuple]:
    """(acumulado anterior, {conta: valor}): o acumulado é o do trimestre anterior mais o trimestre isolado do próprio documento, conta por conta, com a mesma receita."""
    trimestre = next((i for i in cia.por_documento[j.documento, j.versao, j.fim] if i.inicio > j.inicio and i.ordem == j.ordem), None)
    antes = trimestre and cia.anterior(j, trimestre, con)
    if not antes:
        return None
    soma = {c: antes.dre(c, con) + trimestre.dre(c, con) for c in ("3.01", "3.05", *PARCELAS, "3.11") if None not in (antes.dre(c, con), trimestre.dre(c, con), dre.get(c))}
    if len(soma) < 7 or not perto(soma.pop("3.01"), dre["3.01"], EXATA) or not perto(soma["3.11"], alvo, folga):
        return None
    muda = {c: v for c, v in soma.items() if abs(v - dre[c]) > 1500}
    if "3.05" in muda and "3.06" in dre and abs(financeiro := muda.get("3.07", dre["3.07"]) - muda["3.05"] - dre["3.06"]) > 1500:
        muda["3.06"] = dre["3.06"] + financeiro  # o resultado financeiro é o que falta entre o EBIT e o lucro antes dos impostos
    return antes, muda | {"3.11": alvo}


def lucro(cia: Companhia, j: Janela, con: bool):
    """Vale o lucro que ao menos dois outros quadros do documento repetem. O que está acima dele segue a prova que houver; sem ela, fica vazio, com causa."""
    linhas = j.contas("DRE", con)
    dre = {c: r["valor"] for c, r in linhas.items()}
    if not j.longa and j.ordem == "ÚLTIMO" and cia.acumulado(j) or "3.11" not in dre or not any(dre.values()):
        return
    publicado = dre["3.11"]
    provas = [t for t in testemunhas(j, con) if t[2] or not publicado]  # zero contra um lucro publicado é quadro em branco, não prova
    descontinuada = dre.get("3.10") and perto(dre.get("3.09", 0) + dre["3.10"], publicado)
    parcela_alheia = any(c.startswith("3.10.") and dre[c] and (DOS_MINORITARIOS.search(r["account_name"] or "") or JUROS.search(r["account_name"] or "")) for c, r in linhas.items())
    alvos = []
    for quadro, _, v in provas:
        dif = v - publicado
        if abs(dif) <= max(folga_da(dif), FOLGA) or abs(dif) < CORTE * abs(publicado):
            continue
        batem = {q for q, _, w in provas if perto(w, v, folga_da(dif))}
        contra = {q for q, _, w in provas if perto(w, publicado, folga_da(dif))}
        if descontinuada and not parcela_alheia and perto(v, dre["3.09"], folga_da(dif)):
            batem -= {"DVA", "DFC"}  # o valor adicionado e o fluxo de caixa podem partir só das operações continuadas (3.09)
        if len(batem) >= 2 and batem != {"sócios", "individual"} and len(batem) > len(contra) + 1:  # a DRE também conta; sócios e individual usam a mesma parte dos minoritários
            alvos.append((len(batem), quadro == "DMPL", v))
    if not alvos:
        return
    alvo = max(alvos)[2]
    dif = alvo - publicado
    folga = folga_da(dif)
    if any(q == "sócios" and perto(v, publicado, folga) for q, _, v in provas):
        return  # com minoritários, a soma dos sócios que repete o publicado é prova a favor dele
    textos = "; ".join(f"{t}, {mil(v)}" for _, t, v in provas if perto(v, alvo, folga))
    texto = f"o lucro (3.11) é {mil(publicado)} na demonstração do resultado e {mil(alvo)} nos outros quadros do mesmo documento: {textos}"
    muda, como, vazias = {"3.11": alvo}, "", ()
    antes = [o for o in cia.outras(j) if o.dre("3.11", con) is not None and perto(o.dre("3.11", con), alvo, folga)]
    ate_aqui = [o for o in antes if o.entregue <= j.entregue]
    iguais = lambda o: {c: r["valor"] for c, r in o.contas("DRE", con).items()}
    parcela = next((c for c in dre if c.startswith("3.10.") and perto(dre[c], -dif, folga)), None)
    fluxo = next((r for r in j.fluxo(con) if abre_antes(r) and LUCRO.search(r["account_name"] or "") and r["account_code"].startswith("6.01")), None)
    pelo_vizinho = next(((o, m) for o in reversed(ate_aqui) if (m := primeira_errada(dre, iguais(o), dif))), None)
    inteiro = next(((o, m) for o in reversed(ate_aqui) if (m := documento_inteiro(dre, iguais(o), alvo, folga))), None)
    pela_soma = None if not j.longa else mais_o_trimestre(cia, j, con, dre, alvo, folga)
    if perto(dre.get("3.09", 0) + dre.get("3.10", 0), alvo, folga):
        como = ". As contas acima dele estão certas: as operações continuadas (3.09) mais as descontinuadas (3.10) já dão esse valor"
    elif parcela and DOS_MINORITARIOS.search(linhas[parcela]["account_name"] or "") or parcela and JUROS.search(linhas[parcela]["account_name"] or ""):
        muda["3.10"] = dre["3.10"] + dif
        como = f". A diferença é a conta {parcela} ({linhas[parcela]['account_name']}), que entrou nas operações descontinuadas (3.10) sem ser resultado delas"
    elif pelo_vizinho:
        muda |= pelo_vizinho[1] | {"3.11": alvo}
        como = f". O documento {pelo_vizinho[0].documento}, de {pelo_vizinho[0].entregue}, traz as mesmas contas, e a diferença começa na {min(pelo_vizinho[1])}"
    elif fluxo and dre.get("3.07") is not None and perto(fluxo["valor"], dre["3.07"] + dif, folga):
        muda |= {c: dre[c] + dif for c in ("3.07", "3.09") if c in dre}
        como = f". O fluxo de caixa ({fluxo['account_code']}, {fluxo['account_name']}) traz o lucro antes dos impostos (3.07) certo, {mil(fluxo['valor'])}"
    elif inteiro:
        muda |= inteiro[1]
        como = f". Valem as contas do documento {inteiro[0].documento}, de {inteiro[0].entregue}, que traz a mesma receita e fecha no lucro certo"
    elif pela_soma:
        muda |= pela_soma[1]
        como = f". O acumulado até {pela_soma[0].fim} (documento {pela_soma[0].documento}, de {pela_soma[0].entregue}) mais o trimestre isolado deste documento diz as contas erradas"
    else:
        confirma = fluxo and perto(fluxo["valor"], dre.get("3.07"), 1500)
        vazias = tuple(c for c in PARCELAS[1 if confirma else 0:] if c in dre)
        como = ". O documento não diz qual conta acima do lucro está errada, e elas ficam vazias"
    if con and set(SOCIOS) <= set(dre) and not perto(dre["3.11.01"] + dre["3.11.02"], alvo, folga):
        partes, fonte = [j.valor("DMPL", "5.05.01", c) for c in (CONTROLADORES, MINORITARIOS)], "da mutação do patrimônio (5.05.01)"
        if partes == [None, None]:
            partes, fonte = [j.dre("3.11", False), j.valor("DVA", "7.08.04.04") or dre["3.11.02"]], "do lucro da demonstração individual e do valor adicionado (7.08.04.04)"
        if None not in partes and perto(sum(partes), alvo, folga):
            muda |= dict(zip(SOCIOS, partes))
            como += f". A parte dos sócios vem {fonte}"
        else:
            vazias += SOCIOS
            como += ". A divisão entre os sócios não soma o lucro certo, e o documento não prova a certa"
    mudancas = [(linhas[c], v) for c, v in muda.items()] + [(linhas[c], None) for c in vazias]
    leitura = _repete(cia, j, con, alvo, publicado, folga)
    yield Achado("lucro", j, mudancas, texto + como, j.entregue, leitura)
    if vazias and "3.07" in vazias:  # o EBIT e o que está acima dele, quando só um documento posterior mostra a linha certa: vale desde a entrega dele
        for o in antes:
            if o.entregue > j.entregue and (m := primeira_errada(dre, iguais(o), dif)) and min(m) < "3.07":
                yield Achado("lucro", j, [(linhas[c], v) for c, v in m.items() if c < "3.07"], f"{texto}. A primeira conta errada é a {min(m)}: o documento {o.documento}, de {o.entregue}, "
                             "traz as mesmas contas com a diferença a partir dela", o.entregue, leitura)
                return


def _repete(cia, j, con, alvo, publicado, folga) -> str:
    """Os três casos em que os outros quadros é que estão velhos ou são de outro período: pedem leitura."""
    if j.longa:
        for i, trimestre in ((i, t) for i in cia.por_documento[j.documento, j.versao, j.fim] if i.inicio > j.inicio and i.ordem == j.ordem for t in [i.dre("3.11", con)] if t is not None):
            antes = cia.anterior(j, i, con)
            if antes and perto(antes.dre("3.11", con), alvo, folga) and perto(alvo + trimestre, publicado, folga):
                return f"os outros quadros trazem o lucro até {antes.fim} (documento {antes.documento}), e a demonstração do resultado fecha com ele: pode valer a publicada"
    depois = next((o for o in reversed(cia.outras(j)) if o.entregue > j.entregue and perto(o.dre("3.11", con), publicado, folga)), None)
    if depois:
        return f"o documento {depois.documento}, de {depois.entregue}, repete o lucro publicado: a companhia pode ter reapresentado só a demonstração do resultado"
    outra = next((o for (i, f), js in cia.por_periodo.items() if (i, f) != (j.inicio, j.fim) for o in js if any(perto(o.dre("3.11", x), alvo, min(1000.0, abs(alvo) / 1000)) for x in (con, False))), None)
    return f"o lucro dos outros quadros é também o de {outra.inicio} a {outra.fim} (documento {outra.documento}): confira se não é de outro período" if outra else ""


def receita(cia: Companhia, j: Janela, con: bool):
    """O custo lançado dentro da receita (3.01) passa para o custo (3.02); o lucro bruto não muda."""
    linhas = j.contas("DRE", con)
    dre = {c: r["valor"] for c, r in linhas.items()}
    if not {"3.01", "3.02", "3.03"} <= set(dre):
        return
    contas = [c for c in dre if re.fullmatch(r"3\.01\.\d+", c)]
    custos = [c for c in contas if dre[c] < 0 and re.search(r"^(custo|despesa)", linhas[c]["account_name"] or "", re.I)]
    x = sum(dre[c] for c in custos)
    if not x or abs(sum(dre[c] for c in contas) - dre["3.01"]) > QUADROS or abs(dre["3.01"] + dre["3.02"] - dre["3.03"]) > QUADROS:
        return
    nomes = " e ".join(f"{c} ({linhas[c]['account_name']})" for c in custos)
    yield Achado("receita", j, [(linhas["3.01"], dre["3.01"] - x), (linhas["3.02"], dre["3.02"] + x)],
                 f"a conta {nomes}, {mil(x)}, está dentro da receita (3.01). A receita antes dela é {mil(dre['3.01'] - x)}, e o lucro bruto (3.03) não muda", j.entregue)


def caixa(cia: Companhia, j: Janela, con: bool):
    """O caixa das operações (6.01) que deixa de fora uma das suas parcelas; a prova é a variação do caixa do período com os saldos."""
    linhas = {r["account_code"]: r for r in j.fluxo(con)}
    v = {c: r["valor"] for c, r in linhas.items()}
    if not {"6.01", "6.01.01", "6.01.02", "6.02", "6.03", "6.05", "6.05.01", "6.05.02"} <= set(v):
        return
    certo = sum(x for c, x in v.items() if re.fullmatch(r"6\.01\.\d+", c))
    fecha = lambda x: abs(x + v["6.02"] + v["6.03"] + v.get("6.04", 0) - v["6.05"]) <= QUADROS
    if abs(certo - v["6.01"]) <= QUADROS or fecha(v["6.01"]) or not fecha(certo) or abs(v["6.05.02"] - v["6.05.01"] - v["6.05"]) > QUADROS:
        return
    yield Achado("caixa", j, [(linhas["6.01"], certo)], f"o caixa das operações (6.01) é {mil(v['6.01'])}, e as parcelas dele somam {mil(certo)}. Só com a soma os três caixas fecham a "
                 f"variação do período (6.05), {mil(v['6.05'])}, que é a dos saldos", j.entregue)


# ---- o total que é o da individual, e o trimestre isolado


def total_da_individual(cia: Companhia, j: Janela, con: bool):
    """O total consolidado é o lucro da individual, que é só a parte dos controladores, e o fluxo de caixa o desmente. O trimestre isolado segue o acumulado do documento."""
    linhas = j.contas("DRE")
    dre = {c: r["valor"] for c, r in linhas.items()}
    total, deles, outros = (dre.get(c) for c in ("3.11", *SOCIOS))
    if not con or not perto(total, j.dre("3.11", False)) or deles is None or not outros or abs(outros) <= FOLGA or not perto(deles + outros, total):
        return
    fluxo, acumulado = j.valor("DFC_MI", "6.01.01.01"), cia.acumulado(j)
    vazias = {"3.07": None, "3.09": None, "3.11": None, "3.11.02": None}
    if acumulado and (r := acumulado.linha("DRE", "3.11")) and r["regra"] == "total_da_individual":
        texto = f"o total, {mil(total)}, é o lucro da demonstração individual, como no acumulado do mesmo documento, em que o fluxo de caixa o desmente. O total fica vazio, e os controladores recebem o lucro da individual"
        yield Achado("total_da_individual", j, [(linhas.get(c), v) for c, v in (vazias | {"3.11.01": total}).items()], texto, j.entregue)
        return
    if fluxo is None or dre.get("3.08") is None or abs(total - deles) < CORTE * abs(total) or abs(fluxo + dre["3.08"] - deles) > FOLGA + EXATA:
        return
    provado = perto(j.valor("DVA", "7.08.04"), deles) and perto(j.valor("DMPL", "5.05.01", TODOS), deles)
    texto = (f"o total, {mil(total)}, é o lucro da demonstração individual, isto é, a parte dos controladores. O fluxo de caixa ({mil(fluxo)} antes do imposto) com o imposto "
             f"({mil(dre['3.08'])}) dá {mil(deles)}, o número da linha dos controladores. "
             + ("O valor adicionado e a mutação do patrimônio trazem o mesmo número" if provado else "Os outros quadros não concordam no total certo, que fica vazio"))
    novas = {"3.11": deles, "3.11.02": deles - total} if provado else vazias
    yield Achado("total_da_individual", j, [(linhas.get(c), v) for c, v in (novas | {"3.11.01": total}).items()], texto, j.entregue)


def trimestre_em_branco(cia: Companhia, j: Janela, con: bool):
    """A coluna do trimestre veio toda em zero, e o acumulado do documento mostra que houve resultado: a janela não foi informada, e o motor a tira dos acumulados."""
    linhas = {k[2]: r for k, r in j.linhas.items() if k[0] == con and k[1] == "DRE"}
    acumulado = cia.acumulado(j)
    if not acumulado or not linhas or any(r["valor"] is None or r["valor"] for r in linhas.values()):
        return
    em_branco = con and acumulado.dre("3.11") and all(not r["valor"] for r in j.contas("DRE", False).values())
    for prova in (con, False) if em_branco else (con,):  # sem o acumulado anterior do consolidado, o branco da individual do mesmo documento
        antes, agora = cia.anterior(acumulado, j, prova), acumulado.dre("3.11", prova)
        ate = antes.dre("3.11", prova) if antes else None
        if agora and ate is not None and abs(agora - ate) > SOMA:
            break
    else:
        return
    de_quem = "" if prova == con else " da demonstração individual do mesmo documento"
    texto = (f"todas as contas em zero. O lucro acumulado{de_quem} até {j.fim} ({mil(agora)}) menos o do acumulado anterior ({mil(ate)}, documento {antes.documento}) dá {mil(agora - ate)}: a companhia "
             "não preencheu o trimestre. A janela não foi informada, e o motor a tira dos acumulados")
    leitura = "o acumulado repete o trimestre de outro documento: pode ser de outro período" if any(
        perto(o.dre("3.11", prova), agora, 0) for o in cia.outras(j)) else ""
    yield Achado("trimestre_em_branco", j, [(r, None) for r in linhas.values()], texto, max(j.entregue, antes.entregue), leitura, marca=True)


def _minoritarios_confirmados(cia: Companhia, acumulado: Janela) -> bool:
    """A mutação do patrimônio ou a variação do balanço do próprio documento dá a parte dos minoritários que a DRE traz."""
    parte = acumulado.dre("3.11.02")
    return perto(acumulado.valor("DMPL", "5.05.01", MINORITARIOS), parte, QUADROS) or perto(cia.variacao_dos_minoritarios(acumulado), parte, QUADROS)


def trimestre_isolado(cia: Companhia, j: Janela, con: bool):
    """O lucro do trimestre é o acumulado menos o acumulado anterior. Só vale com segunda prova; sem ela, fica vazio se um dos acumulados foi corrigido, e como publicado se não."""
    acumulado, linhas = cia.acumulado(j), j.contas("DRE", con)
    antes = acumulado and cia.anterior(acumulado, j, con)
    if not antes or j.a_refazer or "3.11" not in linhas or linhas["3.11"]["regra"] or not any(r["valor"] for r in linhas.values()):
        return
    dre, agora, ate = ({c: r["valor"] for c, r in o.contas("DRE", con).items()} for o in (j, acumulado, antes))
    if "3.11" not in agora or "3.11" not in ate:
        return
    diferenca = {c: agora[c] - ate[c] for c in dre if c in agora and c in ate}
    certo, publicado = diferenca["3.11"], dre["3.11"]
    if abs(publicado - certo) <= QUADROS or abs(publicado - certo) < CORTE * abs(publicado):
        return
    provas = []
    if con and dre.get("3.11.01", 0) + dre.get("3.11.02", 0) and perto(dre.get("3.11.01", 0) + dre.get("3.11.02", 0), certo, QUADROS):
        provas.append((j.entregue, "a soma dos sócios (3.11.01 e 3.11.02) do próprio trimestre", None))
    r = acumulado.linha("DRE", "3.11", "", con)
    erro = r["publicado"] - r["valor"] if r["publicado"] is not None else 0
    if abs(erro) > QUADROS and perto(publicado - certo, erro, QUADROS):
        provas.append((j.entregue, f"o erro, que é o mesmo do acumulado ({mil(erro)})", None))
    for o in cia.outras(j):
        if perto(o.dre("3.11", con), certo, QUADROS):
            provas.append((max(j.entregue, o.entregue), f"o documento {o.documento}, de {o.entregue}", o))
    individual = j.dre("3.11", False)
    if con and individual and perto(individual, certo, QUADROS) and not any(x.get("3.11.02") for x in (agora, ate, dre)):
        provas.append((j.entregue, "a demonstração individual do próprio documento, de companhia sem minoritários no lucro", None))
    if con and individual and min((p[0] for p in provas), default="9") > j.entregue and _minoritarios_confirmados(cia, antes) and _minoritarios_confirmados(cia, acumulado):
        pela_individual = individual + acumulado.dre("3.11.02") - antes.dre("3.11.02")
        if perto(pela_individual, certo, QUADROS):
            provas.append((j.entregue, f"{PELA_INDIVIDUAL} mais a variação da parte dos não controladores no acumulado ({mil(pela_individual)})", None))
    apoio = (r, antes.linha("DRE", "3.11", "", con))
    corrigido = any(x["regra"] for x in apoio)
    texto = (f"o lucro (3.11) do trimestre é {mil(publicado)}, e o acumulado do mesmo documento ({mil(agora['3.11'])}) menos o acumulado até {antes.fim} do documento {antes.documento}, de "
             f"{antes.entregue} ({mil(ate['3.11'])}), dá {mil(certo)}")
    if not provas and not corrigido and individual and con and perto(individual, dre.get("3.11.01") or publicado, QUADROS):
        return  # a demonstração individual repete o trimestre publicado, e nada confirma a diferença
    if not provas:
        contas = [c for c in ("3.11", *PARCELAS, *(SOCIOS if con else ())) if c in linhas]
        leitura = "" if corrigido else "nada mais confirma a diferença, e nenhum dos acumulados foi corrigido: pode ser reapresentação do acumulado anterior"
        yield Achado("trimestre_isolado", j, [(linhas[c], None) for c in contas], f"{texto}. Nada mais confirma a diferença", j.entregue, leitura, apoio=apoio)
        return
    desde = min(p[0] for p in provas)
    outra = next((p[2] for p in provas if p[2] is not None), None)
    novo = {c: diferenca.get(c) for c in PARCELAS if c in dre}
    if None in novo.values() or len(novo) < 4 or abs(novo["3.07"] + novo["3.08"] - novo["3.09"]) > QUADROS or abs(novo["3.09"] + novo["3.10"] - certo) > QUADROS:
        novo = dict.fromkeys(novo)
    if "3.05" in diferenca and (acumulado.linha("DRE", "3.05", "", con)["regra"] or perto(dre["3.05"] - diferenca["3.05"], publicado - certo, QUADROS)
                                or outra and perto(outra.dre("3.05", con), diferenca["3.05"], QUADROS)):
        novo["3.05"] = diferenca["3.05"]
    partes = {c: diferenca.get(c) for c in SOCIOS if con and c in dre}
    if partes and perto(sum(dre[c] for c in partes), certo, QUADROS) and any(dre[c] for c in partes):
        partes = {}
    elif partes and individual and perto(dre.get("3.11.01"), individual, QUADROS):
        partes = {"3.11.01": dre["3.11.01"], "3.11.02": certo - dre["3.11.01"]}
    elif partes and (None in partes.values() or abs(sum(partes.values()) - certo) > QUADROS or individual and partes.get("3.11.02") and not perto(partes["3.11.01"], individual, QUADROS)):
        partes = dict.fromkeys(partes)
    muda = {"3.11": certo} | {c: v for c, v in (novo | partes).items() if v is None or abs(v - dre[c]) > 1500}
    velho = _outro_acumulado_anterior(cia, j, con, acumulado, antes, [c for c in muda if c in diferenca])
    # sem nenhum acumulado corrigido, a prova só por documento posterior não separa o erro da reapresentação
    leitura = "" if corrigido or desde == j.entregue else "só um documento posterior confirma, e nenhum dos acumulados foi corrigido: confira se não houve reapresentação"
    if not corrigido and not leitura and len(provas) == 1 and provas[0][1].startswith(PELA_INDIVIDUAL):
        leitura = "a individual fecha dos dois lados, e só a parte dos minoritários no acumulado sustenta a diferença: confira se não foi ela que mudou"
    yield Achado("trimestre_isolado", j, [(linhas[c], v) for c, v in muda.items()], f"{texto}. Confirmam: {'; '.join(p[1] for p in provas)}", desde, velho or leitura, apoio=apoio)


def _outro_acumulado_anterior(cia, j, con, acumulado, antes, contas) -> str:
    """O trimestre publicado fecha com outra versão do acumulado anterior: quem mudou foi o acumulado anterior, reapresentado, e o trimestre pode estar certo. Uma conta basta."""
    for c in contas:
        agora, ate = acumulado.linha("DRE", c, "", con), antes.linha("DRE", c, "", con)
        if agora["regra"] or ate["regra"]:
            continue
        for o in cia.por_periodo[antes.inicio, antes.fim]:
            r = o.linha("DRE", c, "", con)
            if r and r["publicado"] is not None and not perto(r["publicado"], ate["valor"], QUADROS) and perto(j.dre(c, con), agora["valor"] - r["publicado"], QUADROS):
                return (f"reapresentação: a conta {c} publicada fecha com o acumulado até {o.fim} do documento {o.documento}, de {o.entregue} ({mil(r['publicado'])}); "
                        "o acumulado anterior é que mudou, e o trimestre pode estar certo")
    return ""


def subtracao_errada(cia: Companhia, j: Janela, con: bool):
    """A coluna do trimestre é uma conta mal feita da própria companhia: os nove meses menos o segundo trimestre (e não menos o semestre), ou a subtração ao contrário. Só acusa."""
    acumulado = cia.acumulado(j)
    antes = acumulado and cia.anterior(acumulado, j, con)
    if not antes:
        return
    isolado = next((o for o in reversed(cia.que_terminam[antes.fim]) if not o.longa and o.inicio > acumulado.inicio and o.entregue <= j.entregue), None)
    publicado, certo, sem_o_primeiro = {}, {}, {}
    for c in ("3.01", "3.05", "3.07", "3.11"):
        dre, agora, ate = j.dre(c, con), acumulado.dre(c, con), antes.dre(c, con)
        if dre and agora is not None and ate is not None and not perto(dre, agora - ate, QUADROS):
            publicado[c], certo[c], sem_o_primeiro[c] = dre, agora - ate, menos(agora, isolado.dre(c, con)) if isolado else None
    for conta, valores in (("o acumulado menos só o trimestre anterior, e não menos o acumulado até ele", sem_o_primeiro), ("a subtração feita ao contrário", {c: -v for c, v in certo.items()})):
        iguais = [c for c in publicado if perto(publicado[c], valores[c])]
        if len(iguais) >= 3 or len(iguais) == len(publicado) > 1:
            texto = "; ".join(f"{c} é {mil(publicado[c])}, e devia ser {mil(certo[c])}" for c in iguais)
            j.a_refazer = True
            yield Achado("subtracao_errada", j, [(j.linha("DRE", c, "", con), certo[c]) for c in iguais], f"a coluna do trimestre traz {conta}: {texto}. Acumulado anterior do documento {antes.documento}",
                         max(j.entregue, antes.entregue), "a coluna inteira tem de ser refeita, conta por conta")
            return


# ---- a divisão do lucro entre controladores e minoritários


def pela_mutacao(j: Janela, nos_saldos: bool) -> Optional[tuple]:
    """(controladores, minoritários) da DMPL, quando ela soma o total e o lucro individual a confirma; o branco dos minoritários não vale onde há minoritários no patrimônio."""
    total, individual, deles, outros = j.dre("3.11"), j.dre("3.11", False), j.valor("DMPL", "5.05.01", CONTROLADORES), j.valor("DMPL", "5.05.01", MINORITARIOS) or 0.0
    if deles is None or not total or not perto(deles + outros, total, SOMA) or not perto(individual, deles) or not outros and nos_saldos:
        return None
    return deles, outros


def divisao(cia: Companhia, j: Janela, con: bool):
    """Quem fica com o lucro. A parte dos controladores é o lucro da individual, quando outro número do documento confirma o que sobra para os minoritários."""
    linhas = {c: j.linha("DRE", c) for c in ("3.11", *SOCIOS)}
    total, deles, outros = (r["valor"] if r else None for r in linhas.values())
    individual = j.dre("3.11", False)
    if not con or not total or deles is None and outros is None or any(r and r["regra"] for c, r in linhas.items() if c != "3.11"):
        return
    if any(r and r["valor"] is None for r in linhas.values()):
        return
    deles, outros, saldo = deles or 0.0, outros or 0.0, cia.minoritarios_no_patrimonio(j)
    publicado = f"lucro de {mil(total)}, 3.11.01 de {mil(deles)} e 3.11.02 de {mil(outros)}"

    def achado(tipo, controladores, texto, desde=j.entregue, leitura=""):
        novos = (None, None) if controladores is None else (controladores, total - controladores)
        return Achado(tipo, j, list(zip((linhas[c] for c in SOCIOS), novos)), f"{publicado}. {texto}", desde, leitura, apoio=(linhas["3.11"],))

    no_balanco = cia.balanco.get((j.documento, j.versao, True, "2.03.09"))
    if not deles and perto(outros, total, 0) and individual and perto(individual, total) and no_balanco and not any(no_balanco.values()):
        yield achado("lucro_na_linha_dos_minoritarios", total, f"Prova, no mesmo documento: 2.03.09 zerada em todas as datas do balanço e lucro da demonstração individual de {mil(individual)}")
        return
    if individual and perto(deles, individual) and perto(outros, total - individual):
        return
    mutacao = pela_mutacao(j, bool(saldo))
    sobra = None if not individual else total - individual
    if mutacao:
        a, b = mutacao
        so_a_soma = b and abs(a + b - total) >= abs(b) and perto(deles, a, SOMA)
        if perto(deles, a) and perto(outros, b) or so_a_soma or not (deles or outros or saldo):
            return
        andou = cia.variacao_dos_minoritarios(j)
        if b and outros and not any(perto(abs(b), abs(x)) for x in (deles, outros)) and andou is not None and abs(andou) < PARADO * abs(b):
            yield achado("divisao_desmentida", None, f"A DMPL (5.05.01) dá {mil(b)} aos minoritários, valor que a DRE não traz, e o patrimônio deles só mudou {mil(andou)}. A divisão certa não se prova. Fica vazio")
        else:
            yield achado("divisao_pela_mutacao", a, f"DMPL consolidada, 5.05.01: controladores {mil(a)} e minoritários {mil(b)}, que somam o total; lucro da demonstração individual de {mil(individual)}")
        return
    acumulado = cia.acumulado(j)
    corrigida = acumulado and next((r["regra"] for c in SOCIOS if (r := acumulado.linha("DRE", c)) and r["regra"] in DA_DIVISAO), None)
    provada = acumulado and any((r := acumulado.linha("DRE", c)) and r["regra"] in PROVADAS and r["valor"] is not None for c in SOCIOS)
    antes = acumulado and cia.anterior(acumulado, j)
    if acumulado and individual:
        fecha = antes is not None and perto(menos(acumulado.dre("3.11"), antes.dre("3.11")), total, SOMA)
        do_acumulado, dos_minoritarios = (acumulado.valor("DMPL", "5.05.01", c) for c in (CONTROLADORES, MINORITARIOS))
        if provada and fecha and (perto(sobra, 0.0) or dos_minoritarios and any(perto(abs(sobra), abs(x)) for x in (deles, outros))):
            yield achado("divisao_confirmada", individual, f"Lucro da demonstração individual do trimestre, {mil(individual)}; no acumulado do mesmo documento, a DMPL e a individual provam a mesma troca")
            return
        com_mutacao = next((o for o in reversed(cia.por_periodo[acumulado.inicio, vespera(j.inicio)]) if o.entregue <= j.entregue and o.valor("DMPL", "5.05.01", CONTROLADORES) is not None), None)
        if fecha and com_mutacao and (deles or outros) and not perto(deles, individual, SOMA) and pela_mutacao(acumulado, bool(saldo)):
            ate = com_mutacao.valor("DMPL", "5.05.01", CONTROLADORES)
            if perto(menos(do_acumulado, ate), individual, SOMA):
                yield achado("divisao_confirmada", individual, f"Lucro da demonstração individual do trimestre, {mil(individual)}. A parte dos controladores na DMPL do acumulado ({mil(do_acumulado)}) menos a do "
                             f"acumulado anterior ({mil(ate)}, documento {com_mutacao.documento}) dá o mesmo valor")
                return
        if corrigida and (deles or outros):
            if not fecha:
                yield achado("divisao_desmentida", None, "O acumulado do mesmo documento tinha a divisão errada, e o total do trimestre não é a diferença entre os acumulados: a divisão dele não se prova. Fica vazio")
            elif not perto(deles, individual, SOMA):
                yield achado("divisao_desmentida", None, f"O lucro da demonstração individual do trimestre, {mil(individual)}, desmente a divisão; no acumulado, a DMPL mostra o mesmo erro. O número certo não se prova. Fica vazio")
            return
    adicionado, parcela = j.valor("DVA", "7.08.04"), j.valor("DVA", "7.08.04.04")
    if perto(deles, total) and perto(outros, 0.0):  # os controladores repetem o total
        if parcela and abs(parcela) > FOLGA and abs(parcela) >= CORTE * abs(total) and perto(adicionado, total) and not perto(individual, total):
            dono = total - parcela
            texto = f"O valor adicionado (7.08.04) do mesmo documento dá {mil(dono)} aos controladores e {mil(parcela)} aos não controladores. "
            if perto(individual, dono):
                yield achado("controladores_com_o_total", dono, texto + "O lucro da demonstração individual é igual à parte dos controladores")
            else:
                yield achado("controladores_com_o_total", None, texto + "O lucro da demonstração individual não confirma nenhum dos dois: a divisão fica vazia")
            return
        repete = acumulado and (r := acumulado.linha("DRE", "3.11.01")) and r["regra"] == "controladores_com_o_total"
        if repete and individual and not perto(individual, total):
            parte = [None if o is None or o.valor("DVA", "7.08.04") is None else o.valor("DVA", "7.08.04") - (o.valor("DVA", "7.08.04.04") or 0.0) for o in (acumulado, antes)]
            provada = None not in parte and perto(parte[0] - parte[1], individual, FOLGA + EXATA)
            yield achado("controladores_com_o_total", individual if provada else None, f"No acumulado do mesmo documento o valor adicionado desmente a repetição; lucro individual do trimestre de {mil(individual)}"
                         + ("" if provada else ", que a diferença entre os acumulados não confirma: fica vazio"))
            return
    if not individual:
        return
    da_mutacao, andou = j.valor("DMPL", "5.05.01", CONTROLADORES), cia.variacao_dos_minoritarios(j)
    publicada_na_mutacao = any(o.valor("DMPL", "5.05.01", CONTROLADORES) and perto(o.valor("DMPL", "5.05.01", CONTROLADORES), deles) for o in [j, *cia.outras(j)])
    if not perto(deles, individual, SOMA) and not publicada_na_mutacao:
        prova = ""
        if perto(total, individual):
            if (deles or outros) and not saldo and not _minoritarios_por_perto(cia, j):
                prova = "Ele é igual ao total, e nenhum documento da companhia traz minoritários no patrimônio até um ano antes ou depois: tudo é dos controladores"
        elif perto(deles, sobra, EXATA) and perto(outros, individual):
            prova = f"Ele está na linha dos minoritários, e o resto do lucro ({mil(sobra)}) está na dos controladores: as linhas estão trocadas"
        elif abs(sobra) > SOMA:
            if perto(outros, sobra, EXATA):
                prova = f"O resto do lucro, {mil(sobra)}, é o valor que a própria DRE dá aos minoritários"
            elif perto(j.valor("DMPL", "5.05.01", MINORITARIOS), sobra, EXATA):
                prova = f"O resto do lucro, {mil(sobra)}, é o valor que a DMPL dá aos minoritários (5.05.01)"
            elif andou is not None and perto(andou, sobra, EXATA):
                prova = f"O resto do lucro, {mil(sobra)}, é a variação do patrimônio dos minoritários no balanço (2.03.09)"
        if prova:
            yield achado("divisao_confirmada", individual, f"Lucro da demonstração individual de {mil(individual)}. {prova}")
            return
    if not deles and perto(outros, total, 0) and (da_mutacao is None or not perto(da_mutacao, 0.0)):
        yield achado("zero_dos_controladores", None, f"A demonstração individual do mesmo documento traz {mil(individual)}, então a parte dos controladores não é zero; o documento não prova a divisão. Fica vazio")


def _minoritarios_por_perto(cia, j) -> bool:
    """Se algum documento da companhia traz minoritários no balanço até 370 dias antes ou depois."""
    fim = date.fromisoformat(j.fim)
    return any(v and abs((date.fromisoformat(dia) - fim).days) <= 370 for (_, _, c, conta), saldos in cia.balanco.items() if c and conta == "2.03.09" for dia, v in saldos.items())


def divisao_em_outro_documento(cia: Companhia, j: Janela, con: bool):
    """Outro documento publica a mesma janela com o mesmo total e o mesmo individual, e dá aos controladores o lucro individual. Vale desde a entrega do mais recente dos dois."""
    linhas = {c: j.linha("DRE", c) for c in ("3.11", *SOCIOS)}
    if not con or None in linhas.values() or any(linhas[c]["regra"] for c in SOCIOS):
        return
    total, deles, outros = (linhas[c]["publicado"] if c != "3.11" else linhas[c]["valor"] for c in linhas)  # o controle da soma pode ter esvaziado a parte publicada
    individual = j.dre("3.11", False)
    saldo_no_fim = cia.balanco.get((j.documento, j.versao, True, "2.03.09"), {}).get(j.fim)
    if not total or not individual or deles is None or outros is None or perto(deles, individual, SOMA) or not (deles or outros) and saldo_no_fim == 0:
        return
    da_mutacao, resto = j.valor("DMPL", "5.05.01", CONTROLADORES), total - individual
    if da_mutacao and perto(da_mutacao, deles):
        return
    for texto, entregue, apoio in _provas_da_divisao(cia, j, total, individual):
        desmentido = abs(resto) <= FOLGA and cia.minoritarios_no_patrimonio(j) or da_mutacao and not perto(j.valor("DMPL", "5.05.01", MINORITARIOS) or 0.0, resto, SOMA)
        texto = f"lucro de {mil(total)}, 3.11.01 de {mil(deles)} e 3.11.02 de {mil(outros)}; lucro da demonstração individual de {mil(individual)}. {texto}"
        texto += ". O próprio documento desmente o resto do lucro como parte dos minoritários: a linha deles fica vazia" if desmentido else ""
        yield Achado("divisao_em_outro_documento", j, [(linhas["3.11.01"], individual), (linhas["3.11.02"], None if desmentido else resto)], texto, max(j.entregue, entregue), apoio=apoio)
        return


def partes_em_zero(cia: Companhia, j: Janela, con: bool):
    """O lucro total tem valor, as duas partes vêm em zero, e o lucro da individual é o total: tudo é dos controladores. Se o balanço do documento traz a parte dos minoritários em zero
    no último dia da janela, o motor já preenche. O ITR não traz esse dia na coluna do ano anterior; a DFP traz. Com minoritários no balanço, com a mutação dizendo outro total, ou
    com lucro pequeno num documento em unidades (a escala pode estar errada), alguém lê."""
    linhas = {c: j.linha("DRE", c) for c in ("3.11", *SOCIOS)}
    if not con or None in linhas.values() or any(linhas[c]["regra"] or linhas[c]["valor"] != 0 for c in SOCIOS):
        return
    da_individual, saldo = j.linha("DRE", "3.11", "", False), cia.minoritarios_no_patrimonio(j)
    total, individual = linhas["3.11"]["valor"], j.dre("3.11", False)
    if not total or not perto(individual, total, EXATA if abs(total) >= 1e6 else 1.0) or cia.balanco.get((j.documento, j.versao, True, "2.03.09"), {}).get(j.fim) == 0:
        return
    texto = f"lucro de {mil(total)}, com zero em 3.11.01 e em 3.11.02. O lucro da demonstração individual, que é a parte dos controladores, é de {mil(individual)}: tudo é dos controladores"
    mutacao, motivos = j.valor("DMPL", "5.05.01", TODOS), []
    if saldo:
        motivos.append(f"o documento traz minoritários no patrimônio (até {mil(saldo)}): conferir se a parte deles no lucro é mesmo zero")
    if mutacao and not perto(mutacao, total, SOMA):
        motivos.append(f"a mutação do patrimônio traz lucro de {mil(mutacao)}: conferir o total")
    if linhas["3.11"]["scale"] == "UNIDADE" and abs(total) < 1e6:
        motivos.append("o documento está em unidades e o lucro é pequeno: conferir a escala")
    yield Achado("partes_em_zero", j, [(linhas["3.11.01"], total)], texto, j.entregue, "; ".join(motivos), apoio=(linhas["3.11"], da_individual))


def _divisao_certa(o: Janela) -> bool:
    """A janela dá aos controladores o lucro da individual, e aos minoritários, o resto."""
    total, individual = o.dre("3.11"), o.dre("3.11", False)
    return bool(total and individual) and perto(o.dre("3.11.01"), individual, EXATA) and perto(o.dre("3.11.02"), total - individual, EXATA)


def _provas_da_divisao(cia: Companhia, j: Janela, total: float, individual: float):
    """(texto, entrega, linhas) de cada prova: a mesma janela em outro documento; o acumulado menos o trimestre seguinte, de um só documento; ou o acumulado do próprio documento menos o anterior."""
    socios = lambda *js: tuple(o.linha("DRE", c) for o in js for c in ("3.11", "3.11.01"))
    diferenca = lambda a, b: all(perto(menos(a.dre("3.11", c), b.dre("3.11", c)), v) for c, v in ((True, total), (False, individual)))
    fim = "e dá aos controladores o lucro individual"
    for o in cia.outras(j):
        if _divisao_certa(o) and perto(o.dre("3.11"), total) and perto(o.dre("3.11", False), individual):
            yield f"O documento {o.documento}, entregue em {o.entregue}, publica a mesma janela com o mesmo total e o mesmo lucro individual, {fim}", o.entregue, socios(o)
    seguinte = str(date.fromisoformat(j.fim) + timedelta(days=1))
    for t in cia.que_comecam[seguinte]:
        a = cia.janelas.get((t.documento, t.versao, j.inicio, t.fim, t.ordem))
        if a and not t.longa and _divisao_certa(a) and _divisao_certa(t) and diferenca(a, t):
            yield (f"O documento {t.documento}, entregue em {t.entregue}, publica o acumulado e o trimestre seguinte, cuja diferença dá esta janela, com o mesmo total e o mesmo lucro individual, {fim}",
                   t.entregue, socios(a, t))
    acumulado = cia.acumulado(j)
    if acumulado and _divisao_certa(acumulado):
        for o in reversed(cia.por_periodo[acumulado.inicio, vespera(j.inicio)]):
            if o.entregue <= j.entregue and _divisao_certa(o) and diferenca(acumulado, o):
                yield (f"O acumulado do próprio documento, menos o do documento {o.documento}, dá esta janela, com o mesmo total e o mesmo lucro individual, e os dois dão aos controladores o lucro individual",
                       o.entregue, socios(acumulado, o))


def divisao_repetida(cia: Companhia, j: Janela, con: bool):
    """Outro documento publica a mesma janela com os mesmos quatro números, e nele a divisão se provou errada: o erro é o mesmo, e a correção também."""
    linhas = {c: j.linha("DRE", c) for c in ("3.11", *SOCIOS)}
    if not con or None in linhas.values() or any(linhas[c]["regra"] for c in SOCIOS):
        return
    total, deles, outros, individual = *(linhas[c]["valor"] for c in linhas), j.dre("3.11", False)
    da_mutacao = j.valor("DMPL", "5.05.01", CONTROLADORES)
    if not total or not individual or perto(deles, individual, SOMA) or da_mutacao and perto(da_mutacao, deles):
        return
    for o in cia.outras(j):
        r = o.linha("DRE", "3.11.01")
        if not r or not r["regra"] or not perto(r["valor"], individual, EXATA) or not perto(o.dre("3.11.02"), total - individual, EXATA):
            continue
        if all(perto(a, b, 1) for a, b in ((o.dre("3.11"), total), (r["publicado"], deles), (o.linha("DRE", "3.11.02")["publicado"], outros), (o.dre("3.11", False), individual))):
            texto = (f"lucro de {mil(total)}, 3.11.01 de {mil(deles)} e 3.11.02 de {mil(outros)}; lucro da demonstração individual de {mil(individual)}. O documento {o.documento}, entregue em "
                     f"{o.entregue}, publica a mesma janela com os mesmos valores, e nele a divisão se prova")
            yield Achado("divisao_repetida", j, [(linhas["3.11.01"], individual), (linhas["3.11.02"], total - individual)], texto, max(j.entregue, o.entregue), apoio=(r,))
            return


# ---- a depreciação zerada no valor adicionado


def depreciacao_zerada(cia: Companhia, j: Janela, con: bool):
    """O total das retenções (7.04) tem valor e a depreciação (7.04.01) vem zerada. Com prova já entregue, corrige; se o próprio quadro desmente o zero, esvazia."""
    dva = j.contas("DVA", con)
    if "7.04" not in dva or "7.04.01" not in dva or dva["7.04.01"]["valor"] or not dva["7.04"]["valor"]:
        return
    outras = {c: r for c, r in dva.items() if c.startswith("7.04.") and c != "7.04.01" and r["valor"]}
    com_nome = [r for c, r in outras.items() if c.count(".") == 3 and DEPRECIACAO.search(r["account_name"] or "")]
    valor = sum(r["valor"] for r in com_nome) if com_nome else dva["7.04"]["valor"]
    texto = f"a depreciação (7.04.01) vem zerada, e o total das retenções (7.04) do mesmo quadro é {mil(dva['7.04']['valor'])}"
    if com_nome:
        texto += f", com {mil(valor)} na " + " mais ".join(f"{r['account_code']} ({r['account_name']})" for r in com_nome)
    limite = max(FOLGA if abs(valor) >= 5 * FOLGA else FOLGA / 2, abs(valor) * CORTE)
    provas = []
    for o in [j, *cia.outras(j)]:
        for escopo in (True, False):
            r = o.linha("DVA", "7.04.01", "", escopo)
            fluxo = [x for x in o.fluxo(escopo) if x["account_code"].count(".") == 3 and x["account_code"].startswith("6.01.01.") and x["valor"]
                     and DEPRECIACAO.search(x["account_name"] or "") and not NAO_E_DEPRECIACAO.search(x["account_name"] or "")]
            grupos = [("valor adicionado", [r])] if r and r["valor"] and not r["regra"] else []
            grupos += [("fluxo de caixa", g) for g in ([[x] for x in fluxo] + [fluxo])]
            for quadro, linhas in grupos:
                if linhas and abs(abs(sum(x["valor"] for x in linhas)) - abs(valor)) <= limite:
                    provas.append((max(o.entregue, j.entregue), o.documento != j.documento, f"o {quadro} da demonstração {'consolidada' if escopo else 'individual'} do documento {o.documento}, de {o.entregue}, "
                                   f"traz {mil(abs(sum(x['valor'] for x in linhas)))} na " + " mais ".join(f"{x['account_code']} ({x['account_name']})" for x in linhas)))
    desmentido, prova = bool(com_nome) or not outras, min(provas, default=None)
    if prova and (prova[0] <= j.entregue or not desmentido):
        yield Achado("depreciacao_zerada", j, [(dva["7.04.01"], -abs(valor))], f"{texto}. Confirma que o valor é depreciação: {prova[2]}", prova[0])
    elif desmentido:
        fim = f"A prova só chegou depois: {prova[2]}. A conta fica vazia, e o valor certo está na linha do documento posterior" if prova else "Nenhuma demonstração confirma quanto dele é depreciação: a conta fica vazia"
        yield Achado("depreciacao_zerada", j, [(dva["7.04.01"], None)], f"{texto}. {fim}", j.entregue)


# a ordem importa: primeiro o que muda o total do acumulado, depois o trimestre que se tira dele, depois quem fica com o lucro
PASSOS = ((sinal_trocado,), (minoritarios_na_descontinuada,), (total_da_individual,), (lucro, receita, caixa), (trimestre_em_branco,), (subtracao_errada,), (trimestre_isolado,), (divisao,), (divisao_repetida,), (divisao_em_outro_documento,), (partes_em_zero,),
          (depreciacao_zerada,))


def procurar(cia: Companhia) -> list:
    """Os achados de uma companhia, na ordem de ``PASSOS``; dentro de cada um, o acumulado antes do trimestre isolado, e o documento mais antigo antes."""
    saida, janelas = [], sorted(cia.janelas.values(), key=lambda j: (j.fim, -j.dias, j.entregue, j.versao, j.documento, j.ordem))
    com_consolidado = {(j.documento, j.versao) for j in janelas if any(k[0] and k[1] == "DRE" for k in j.linhas)}
    for passo in PASSOS:
        for j in janelas:
            tem = (j.documento, j.versao) in com_consolidado
            for criterio in passo:
                for con in (True, False):
                    if con and not tem or not con and tem and criterio not in (trimestre_em_branco, subtracao_errada, depreciacao_zerada):
                        continue  # a base lê a individual só de quem não consolida
                    saida += [a for x in criterio(cia, j, con) or () if (a := cia.aceitar(x))]
    return saida


__all__ = ["Achado", "Companhia", "Janela", "TIPOS", "VAZIAS", "procurar"]
