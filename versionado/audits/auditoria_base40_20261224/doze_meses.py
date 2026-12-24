"""Refaz a receita, o lucro e o caixa das operações de doze meses com os documentos entregues até a data da observação.

Parte de conferir_base.py. As contas foram escritas da regra, sem copiar a rota que a base gravou:
  anual        o exercício fecha na data: vale o número do próprio documento
  comparativo  anual anterior + acumulado do ano - o mesmo acumulado do ano anterior, como o documento atual o repete
  acumulado    igual, com o acumulado do ano anterior no documento daquela época
  trimestres   a soma dos quatro últimos trimestres, cada um no seu documento (o quarto é o anual menos os nove meses)
Quando nada foi reapresentado, as contas dão o mesmo número. Quando dão números diferentes, a base pode seguir qualquer uma, e a distância entre elas fica em
doze_meses_todas.parquet. Cada parcela vem da versão em vigor na data; se os arquivos só têm outra versão, a conta é feita com ela e marcada.
"""
from itertools import product

import numpy as np
import pandas as pd
from arquivo_cvm import Parcela, fim_de_mes
from comum import VER, data

CONTAS_TTM = {"revenue_ttm": "3.01", "net_income_total_ttm": "3.11", "cfo_ttm": "6.01"}
DISPONIVEL = {"revenue_ttm": "asset_turnover", "net_income_total_ttm": "roa_pct", "cfo_ttm": "cfo_assets_pct"}  # a regressora que diz desde quando há a conta
CONTAS = ("anual", "comparativo", "acumulado", "trimestres")
FOLGA = 5000.0  # reais: cada parcela em milhares arredonda até mil


def igual(a, b):
    return abs(a - b) <= max(FOLGA, 1e-6 * abs(b))


def acumulado(arq, cia, ref, dia, conta, escopo, ordem="ÚLT", tamanho=None, versao=None):
    """(parcela, meses) da janela mais longa que termina na data, da DFP ou do ITR; com ``ordem`` PEN, o comparativo de um ano antes."""
    alvo = ref if ordem == "ÚLT" else fim_de_mes(ref, 12)
    for tipo in ("DFP", "ITR"):
        lido = arq.tabela((cia, tipo, ref), dia, conta, escopo, versao)
        if lido is None:
            continue
        tabela, usada, exata, mista = lido
        janelas = {m: v for (o, fim, m), v in tabela.items() if o == ordem and fim == alvo and m}
        if tipo == "DFP" and set(janelas) == {1} and any(o == "PEN" and m == 12 for o, _, m in tabela):
            janelas = {12: next(iter(janelas.values()))}  # data de início digitada igual à final: o comparativo da mesma linha tem doze meses
        if tamanho is not None:
            janelas = {m: v for m, v in janelas.items() if m == tamanho}
        if janelas:
            m = max(janelas)
            return Parcela(janelas[m], exata, mista, ((cia, tipo, ref), versao or arq.em_vigor((cia, tipo, ref), dia))), m
    return None


def trimestre(arq, cia, ref, dia, conta, escopo):
    """O trimestre isolado do próprio documento; sem ele, o acumulado menos o acumulado até o trimestre anterior. (valor, parcelas)"""
    if isolado := acumulado(arq, cia, ref, dia, conta, escopo, tamanho=3):
        return isolado[0].valor, [isolado[0]]
    total = acumulado(arq, cia, ref, dia, conta, escopo)
    if not total or total[1] <= 3:
        return None
    antes = acumulado(arq, cia, fim_de_mes(ref, 3), dia, conta, escopo, tamanho=total[1] - 3)
    return (total[0].valor - antes[0].valor, [total[0], antes[0]]) if antes else None


def refazer(arq, cia, ref, versao, dia, conta, escopo):
    """{nome da conta: (valor, parcelas)}, só as que os documentos permitem."""
    saida = {}
    atual = acumulado(arq, cia, ref, dia, conta, escopo, versao=versao)
    if atual is None:
        return saida
    parcela, n = atual
    if n == 12:
        saida["anual"] = (parcela.valor, [parcela])
    elif n < 12 and (anual := acumulado(arq, cia, fim_de_mes(ref, n), dia, conta, escopo, tamanho=12)):
        for nome, antes in (("comparativo", acumulado(arq, cia, ref, dia, conta, escopo, "PEN", n, versao)),
                            ("acumulado", acumulado(arq, cia, fim_de_mes(ref, 12), dia, conta, escopo, tamanho=n))):
            if antes:
                saida[nome] = (anual[0].valor + parcela.valor - antes[0].valor, [anual[0], parcela, antes[0]])
    partes = [trimestre(arq, cia, fim_de_mes(ref, 3 * i), dia, conta, escopo) for i in range(4)]
    if all(partes):
        saida["trimestres"] = (sum(p[0] for p in partes), [x for p in partes for x in p[1]])
    return saida


def janela_publicada(arq, cia, ref, tamanho, dia, conta, escopo):
    """Todo número publicado para a janela que termina na data: {valor: primeira entrega}. O do próprio documento vale na versão em vigor; o comparativo,
    um ano depois, vem com a data em que foi entregue, que pode ser posterior ao dia."""
    achados = {}
    if (x := acumulado(arq, cia, ref, dia, conta, escopo, tamanho=tamanho)) is not None:
        chave, _ = x[0].documento
        achados[x[0].valor] = arq.recebido[chave, arq.tabela(chave, dia, conta, escopo)[1]]  # a entrega da versão lida, que pode ser a que sobrou
    seguinte = fim_de_mes(ref, -12)
    for tipo in ("ITR", "DFP"):
        chave = (cia, tipo, seguinte)
        for versao in arq.contas.get(chave, {}):  # o comparativo muda de uma versão para outra: cada número tem a data da versão que o trouxe
            lido, entrega = arq.tabela(chave, dia, conta, escopo, versao), arq.recebido.get((chave, versao))
            if entrega and lido and (valor := lido[0].get(("PEN", ref, tamanho))) is not None:
                achados[valor] = min(entrega, achados.get(valor, "9999"))
    for valor, entrega in arq.catalogo.get((cia, conta, ref, tamanho), []):
        achados[valor] = min(entrega, achados.get(valor, "9999"))
    return achados


def por_reapresentacao(arq, cia, ref, dia, conta, escopo, base):
    """O valor sai de quatro trimestres quando algum vem do comparativo de outro documento ou do catálogo documental? Devolve a menor data em que todos os números já existiam."""
    combinacoes = {0.0: ""}
    for i in range(4):
        r = fim_de_mes(ref, 3 * i)
        opcoes = janela_publicada(arq, cia, r, 3, dia, conta, escopo)
        for m in (6, 9, 12):
            for (a, da), (c, dc) in product(janela_publicada(arq, cia, r, m, dia, conta, escopo).items(),
                                            janela_publicada(arq, cia, fim_de_mes(r, 3), m - 3, dia, conta, escopo).items()):
                opcoes[a - c] = min(max(da, dc), opcoes.get(a - c, "9999"))
        novas = {}
        for (soma, ds), (valor, dv) in product(combinacoes.items(), opcoes.items()):
            total = round(soma + valor, 2)
            novas[total] = min(max(ds, dv), novas.get(total, "9999"))
        combinacoes = novas
    return min((d for v, d in combinacoes.items() if igual(base, v)), default=None)


def tabela_de_doze_meses(b, arq, cias):
    """Uma linha por célula: o que cada conta dá, com quais bate e se todas as parcelas são da versão em vigor."""
    partes = b["observation_document"].str.split("|", expand=True)
    dias = data(b["knowledge_date"]).dt.strftime("%Y-%m-%d")
    escopos = np.where(b["source_scope_label"].eq("Consolidado"), "con", "ind")
    linhas, faltam = [], []
    for coluna, conta in CONTAS_TTM.items():
        declarada = b.get(f"{DISPONIVEL[coluna]}_available_from")
        declarados = dias if declarada is None else data(declarada).dt.strftime("%Y-%m-%d").fillna("")
        for i, cia, ref, versao, dia, declarado, escopo, base in zip(b.index, cias, partes[2], partes[3], dias, declarados, escopos, b[coluna].astype(float)):
            ref = fim_de_mes(ref)
            contas = refazer(arq, cia, ref, int(versao), dia, conta, escopo)
            if escopo == "ind":  # deixou de consolidar: os trimestres de antes podem vir do consolidado da época
                contas |= {f"{k} com o consolidado de antes": v for k, v in refazer(arq, cia, ref, int(versao), dia, conta, "con").items()
                           if k not in contas or not igual(v[0], contas[k][0])}
            valores = {k: v for k, (v, _) in contas.items()}
            batem = [k for k, v in valores.items() if igual(base, v)]
            exatas = {k: all(p.exata for p in ps) for k, (_, ps) in contas.items()}
            outra = {p.documento for _, ps in contas.values() for p in ps if not p.exata}
            faltam += [(i, coluna, *d) for d in outra]
            revisto = por_reapresentacao(arq, cia, ref, dia, conta, escopo, base) if contas and base == base and not batem else None
            # a base completa a célula com documento entregue depois do balanço e declara a data; dado_posterior_ao_sinal confere se ela é anterior à formação
            depois = refazer(arq, cia, ref, int(versao), declarado, conta, escopo) if base == base and not batem and declarado > dia else {}
            completado = declarado if any(igual(base, v) and all(p.exata for p in ps) for v, ps in depois.values()) else None
            linhas.append({"i": i, "variavel": coluna, "base": base, **{k: valores.get(k) for k in CONTAS}, "bate_com": "+".join(batem), "bate_na_data": any(exatas[k] for k in batem),
                           "todas_na_data": all(exatas.values()), "contas": len(contas), "maior_distancia": max(valores.values()) - min(valores.values()) if valores else np.nan,
                           "diferenca": min((abs(v - base) for v in valores.values()), default=np.nan) / max(abs(base), 1.0),
                           "escopo_misto": any(p.mista for _, ps in contas.values() for p in ps), "numeros_existem_desde": revisto, "completado_em": completado})
    t = pd.DataFrame(linhas).reindex(columns=["i", "variavel", "base", *CONTAS, "bate_com", "bate_na_data", "todas_na_data", "contas",
                                              "maior_distancia", "diferenca", "escopo_misto", "numeros_existem_desde", "completado_em"])
    marcas = [c for c in ("ttm_perimetro_misto", "ttm_quebra_apresentacao", "cfo_ponte_substituida", "cfo_ponte_na") if c in b]
    return b[[*VER, "observation_document", "knowledge_date", *marcas]].merge(t, left_index=True, right_on="i").reset_index(drop=True), faltam


def doze_meses(b, arq, cias, r):
    """Grava as conferências e devolve as versões que faltam nos dados abertos: [(linha, variável, chave, versão)]."""
    t, faltam = tabela_de_doze_meses(b, arq, cias)
    tem, refeito, bate = t["base"].notna(), t["contas"] > 0, t["bate_com"] != ""
    com = tem & refeito
    ja_publicado = t["numeros_existem_desde"].notna() & (t["numeros_existem_desde"] <= data(t["knowledge_date"]).dt.strftime("%Y-%m-%d"))
    completado = com & ~bate & ~ja_publicado & t["completado_em"].notna()
    ja_publicado |= completado
    pergunta = "O valor de doze meses sai dos documentos entregues até a data?"
    r.grava("doze_meses_nao_refeito", pergunta, int((com & (t["todas_na_data"] | t["bate_na_data"])).sum()), t[com & ~bate & ~ja_publicado & t["todas_na_data"]].drop(columns="i"),
            nota="todas as parcelas são da versão em vigor na data, e nenhuma conta dá o valor; numeros_existem_desde diz quando a CVM passou a ter os números que o dariam")
    so_da_que_sobrou = com & bate & ~t["bate_na_data"].astype(bool)
    r.grava("doze_meses_versao_substituida", "O valor de doze meses com parcela de documento substituído sai da versão que sobrou?", int((com & ~t["todas_na_data"]).sum()),
            t[com & ~bate & ~ja_publicado & ~t["todas_na_data"]].drop(columns="i"), grave=False, 
            nota=f"outras {int(so_da_que_sobrou.sum())} células só batem com a versão que sobrou, entregue depois da data: também não estão provadas; só o pacote do RAD decide (pacotes_do_rad.csv)")
    r.grava("doze_meses_trimestre_revisto", "O valor usa um trimestre revisto, tirado do comparativo ou do release de documento já entregue?", int(com.sum()),
            t[com & ~bate & ja_publicado & ~completado].drop(columns="i"), grave=False, nota="nada é posterior à data: só mistura trimestre original e revisto")
    r.grava("doze_meses_completado_depois", "O valor usa documento entregue depois do balanço, na data que a própria base declara?", int(com.sum()), t[completado].drop(columns="i"),
            grave=False, nota="a conta fecha com as versões em vigor na data declarada (completado_em); dado_posterior_ao_sinal confere se ela é anterior à formação")
    r.grava("doze_meses_vazio", "O valor falta na base, e os documentos permitem a conta?", int((~tem).sum()), t[~tem & refeito].drop(columns="i"), grave=False)
    r.grava("doze_meses_sem_documento", "Há documento para refazer a conta?", len(t), t[tem & ~refeito].drop(columns="i"), grave=False)
    t.drop(columns="i").to_parquet(r.saida / "doze_meses_todas.parquet")  # cada conta possível de cada célula, também das que batem
    return faltam
