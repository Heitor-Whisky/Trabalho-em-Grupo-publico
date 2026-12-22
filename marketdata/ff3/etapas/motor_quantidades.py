"""Motor de quantidades por CLASSE da v2.9 (módulo puro, sem leitura de arquivos): projeta uma quantidade publicada (âncora) até uma data de determinação aplicando, em ordem
temporal e com unidades compatíveis, eventos em ações por classe, aumentos e reduções, conversões entre espécies e acréscimos por bonificação em outro papel.

Regras (cada uma responde a um achado da auditoria):
  * eventos permanecem por classe: um evento de PNA só multiplica a quantidade de PNA; um evento 'PN' sem classe multiplica todas as classes PN; PNA e PNB simultâneos NÃO se
    multiplicam entre si (UNIP/2018);
  * aumentos e reduções entram na data do fluxo, na unidade da época; os eventos POSTERIORES os multiplicam (aumento anterior a desdobramento é ajustado pelo desdobramento);
  * conversão entre espécies (PN→ON) com razão documentada move a quantidade da classe de origem (emitida e em tesouraria) para a de destino na data de vigência; a classe de
    origem fica com zero; sem razão documentada o destino fica INDETERMINADO até um documento posterior à conversão;
  * projeção para trás (âncora com referência depois de d) desfaz as mesmas operações em ordem inversa; conversões no intervalo tornam o resultado indeterminado.
Cada projeção devolve também sinalizadores usados nos indicadores de qualidade.

v2.4 (disponibilidade temporal): cada evento e cada fluxo carrega a data em que foi COMPROVADO (publicação da fonte com a quantidade). Com prova=a, a projeção só aplica
os movimentos comprovados até a (série comprovada na data); com prova=None aplica todos (série reconstruída retrospectivamente, só diagnóstico). Os movimentos datados
no intervalo e ainda não comprovados em a são contados e listados em info.
"""
from bisect import bisect_right
from datetime import date, timedelta

EPS = 1e-9
DIAS_MESMO_ATO, FOLGA_MESMO_ATO = 10, 0.01       # marketdata: chave EVENTO_DE_CLASSE_UMA_VEZ


def especie_da_classe(c):
    return "ON" if c == "ON" else "PN"


class Empresa:
    """Dados de ações de uma empresa já organizados por data (listas ordenadas)."""
    evento_uma_vez = False                       # marketdata: chave EVENTO_DE_CLASSE_UMA_VEZ (o e04 liga)

    def __init__(self, eventos, fluxos, conversoes, acrescimos, classes_docs):
        # eventos: lista (data, classe, razao, comprovado_em) ordenada; fluxos: lista (data, especie, delta, comprovado_em) ; conversoes: lista (vigencia, cls_origem, cls_destino, k|None, q_convertida|None, comprovado_em|None); q_convertida = conversão PARCIAL (voluntária: só essa quantidade migra)
        # acrescimos: lista (data, classe_beneficiada, classe_emitida, q_novas_por_antiga); classes_docs: lista ordenada (pub, {classe: proporcao})
        self.ev = sorted(eventos)
        self.fl = sorted(fluxos)
        self.cv = sorted(conversoes, key=lambda x: x[0])
        self.ac = sorted(acrescimos)
        self.cd = sorted(classes_docs, key=lambda x: x[0])
        self.cd_pubs = [x[0] for x in self.cd]

    def pesos_classe(self, especie, ref, a):
        """Proporção das classes PN: documento de classes publicado até a, de publicação mais próxima de ref."""
        if especie == "ON":
            return {"ON": 1.0}, False
        cand = [x for x in self.cd if x[0] <= a]
        if not cand:
            return {"PN": 1.0}, True
        melhor = min(cand, key=lambda x: abs((x[0] - ref).days))
        tot = sum(melhor[1].values())
        if tot <= 0:
            return {"PN": 1.0}, True
        return {k: v / tot for k, v in melhor[1].items()}, False

    def acoes_no_intervalo(self, especie, r, d, kind, prova=None, excl=None):
        """Ações datadas em (r, d]: (data, tipo, dados). prova: só as comprovadas até essa data; as demais vão para excl."""
        out = []
        for (t, c, rz, pv) in self.ev:
            if r < t <= d and (especie_da_classe(c) == especie or c == "PN" and especie == "PN"):
                if prova is not None and (pv is None or pv > prova):
                    if excl is not None:
                        excl.append((t, "evento", c, rz, pv))
                    continue
                out.append((t, 0, "evento", (c, rz)))
        if kind == "emit":
            for (t, esp, delta, pub) in self.fl:
                if r < t <= d and esp == especie:
                    if prova is not None and (pub is None or pub > prova):
                        if excl is not None:
                            excl.append((t, "fluxo", esp, delta, pub))
                        continue
                    out.append((t, 1, "fluxo", delta))
            for (t, cb, ce, qn) in self.ac:
                if r < t <= d and (especie_da_classe(cb) == especie or especie_da_classe(ce) == especie):
                    out.append((t, 2, "acrescimo", (cb, ce, qn)))
        for (v, co, cd, k, qc, pv) in self.cv:
            if r < v <= d and (especie_da_classe(co) != especie_da_classe(cd)) and (especie_da_classe(co) == especie or especie_da_classe(cd) == especie):
                if qc is not None and kind == "tes":
                    continue                                    # conversão voluntária parcial: só ações em circulação aderem
                if prova is not None and pv is not None and pv > prova:
                    if excl is not None:
                        excl.append((v, "conversao", co, k, pv))
                    continue
                out.append((v, 3, "conversao", (co, cd, k, qc)))
        return sorted(out, key=lambda x: (x[0], x[1]))


def um_por_ato(acoes, st, info):
    """marketdata (fase E, E5ah; chave EVENTO_DE_CLASSE_UMA_VEZ; 021636, grupamento de 10 para 1 de 22/11/2018 registrado na PN e na unit): sem a divisão da PN em classes, o
    evento de uma classe multiplica a espécie inteira; o mesmo ato registrado noutra classe (data ex a até 10 dias, razão igual a 1%) a multiplicaria de novo. Fica o primeiro."""
    out, inteiros = [], []
    for x in acoes:
        t, _, tipo, dados = x
        if tipo == "evento" and (dados[0] == "PN" or dados[0] not in st):
            c, rz = dados
            if any(c != c2 and (c not in st or c2 not in st) and (t - t2).days <= DIAS_MESMO_ATO and abs(rz / rz2 - 1) <= FOLGA_MESMO_ATO
                   for (t2, c2, rz2) in inteiros):
                info["n_eventos_repetidos"] += 1
                continue
            inteiros.append((t, c, rz))
        out.append(x)
    return out


def projetar(emp, especie, q0, r, d, a, kind="emit", transf_in=None, prova=None):
    """Projeta q0 (quantidade da ESPÉCIE na data de referência r) até d. Retorna (estado_por_classe, info).
    kind: 'emit' (emitidas) ou 'tes' (tesouraria: só eventos e conversões). transf_in: dict (data, classe_destino) -> quantidade recebida de outra espécie (já multiplicada por k)."""
    info = {"evento_classe_sem_divisao": False, "pn_aumento_rateado": False, "indeterminado": False, "n_eventos": 0, "n_fluxos": 0, "n_conversoes": 0, "saidas": [], "nao_comprovados": [], "n_eventos_repetidos": 0}
    pesos, sem_div = emp.pesos_classe(especie, r, a)
    st = {c: q0 * w for c, w in pesos.items()}
    if r == d:
        return st, info
    acoes = emp.acoes_no_intervalo(especie, min(r, d), max(r, d), kind, prova, info["nao_comprovados"])
    if emp.evento_uma_vez and especie == "PN":
        acoes = um_por_ato(acoes, st, info)
    if r < d:
        for (t, _, tipo, dados) in acoes:
            if tipo == "evento":
                c, rz = dados
                if c == especie or (c == "PN" and especie == "PN"):
                    for k in st:
                        st[k] *= rz
                elif c in st:
                    st[c] *= rz
                else:
                    if especie == "PN":
                        info["evento_classe_sem_divisao"] = True
                        for k in st:
                            st[k] *= rz
                info["n_eventos"] += 1
            elif tipo == "fluxo":
                tot = sum(st.values())
                if especie == "PN" and len(st) > 1:
                    info["pn_aumento_rateado"] = True
                    for k in st:
                        st[k] += dados * (st[k] / tot if tot > 0 else 1.0 / len(st))
                else:
                    k0 = next(iter(st))
                    st[k0] += dados
                info["n_fluxos"] += 1
            elif tipo == "acrescimo":
                cb, ce, qn = dados
                if especie_da_classe(cb) == especie and cb in st:
                    info["saidas"].append((t, "acrescimo", ce, qn * st[cb]))
                elif especie_da_classe(cb) == especie and especie == "PN":
                    info["saidas"].append((t, "acrescimo", ce, qn * sum(st.values())))
                if especie_da_classe(ce) == especie:
                    rec = (transf_in or {}).get((t, "acrescimo", ce))
                    if rec is None:
                        info["indeterminado"] = True
                    else:
                        st[ce] = st.get(ce, 0.0) + rec
            elif tipo == "conversao":
                co, cd_, k, qc = dados
                if especie_da_classe(co) == especie:
                    qm = st.get(co) if co in st else sum(st.values())
                    if qc is not None:
                        # conversão parcial: migra min(qc, quantidade da classe); o restante continua na classe de origem
                        mv = min(qc, qm)
                        info["saidas"].append((t, "conversao", cd_, mv * k if k is not None else None))
                        alvo = [co] if co in st else list(st)
                        tot = sum(st[c] for c in alvo)
                        for c in alvo:
                            st[c] -= mv * (st[c] / tot if tot > 0 else 1.0 / len(alvo))
                    else:
                        info["saidas"].append((t, "conversao", cd_, qm * k if k is not None else None))
                        for c in list(st):
                            if c == co or (co not in st):
                                st[c] = 0.0
                    info["n_conversoes"] += 1
                else:
                    rec = (transf_in or {}).get((t, "conversao", cd_))
                    if rec is None:
                        info["indeterminado"] = True
                    else:
                        st[cd_] = st.get(cd_, 0.0) + rec
    else:
        # projeção para trás: âncora depois de d
        for (t, _, tipo, dados) in reversed(acoes):
            if tipo == "evento":
                c, rz = dados
                if c == especie or (c == "PN" and especie == "PN") or c in st:
                    for k in (st if c == especie or c == "PN" else [c]):
                        st[k] /= rz
                else:
                    for k in st:
                        st[k] /= rz
                    info["evento_classe_sem_divisao"] = True
            elif tipo == "fluxo":
                tot = sum(st.values())
                for k in st:
                    st[k] -= dados * (st[k] / tot if tot > 0 else 1.0 / len(st))
            elif tipo == "conversao" or tipo == "acrescimo":
                info["indeterminado"] = True
        info["n_eventos"] += 0
    return st, info
