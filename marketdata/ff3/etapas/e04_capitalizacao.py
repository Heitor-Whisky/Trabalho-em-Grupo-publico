"""e04: quantidade de ações e valor de mercado por CLASSE, só com documentos disponíveis na data de informação, com o motor por classe (motor_quantidades.py).

Para cada empresa e data de determinação d (último pregão do mês; dez/31 para o B/M) e data de informação a (fim do mês; 30/jun seguinte para o B/M de dezembro):
  1. âncora de ações emitidas por espécie: documento utilizável em a (utilizavel_desde <= a: versão > 1 só vale desde a primeira entrega se corroborada por documento contemporâneo)
     e referência mais próxima de d (empate: referência <= d); zeros documentados são âncoras válidas (VIVT: PN = 0 depois da conversão);
  2. âncora de tesouraria: do MESMO documento quando existe; senão o documento de tesouraria de referência mais próxima;
  3. projeção até d pelo motor: eventos por classe, aumentos/reduções na unidade da época, conversões entre espécies com razão documentada, acréscimos por bonificação em outro papel;
  4. tesouraria de classe extinta: se a tesouraria da classe de origem supera as ações emitidas dela depois de uma conversão documentada, a tesouraria é reclassificada para o destino
     pela razão documentada (VALE 2018/2019; confirmada por reconciliação com a tesouraria inicial de 2018 do FRE seguinte);
  5. circulação = emitidas − tesouraria por espécie; negativa além da tolerância = INCONSISTENTE (valor nulo, nunca zero); ausente = sem documento; indeterminado = conversão sem razão;
  6. valor de mercado por classe = quantidade da classe × fechamento da classe em d (até 90 dias); classe sem preço usa a de negociação mais recente e é marcada; o total é a soma.
Estados por espécie: positivo, zero_documentado, ausente, indeterminado, inconsistente. me_documental só existe quando os dois estados são conhecidos (positivo ou zero_documentado).
v2.4:
  * DUAS séries por espécie: COMPROVADA NA DATA (só eventos e fluxos cuja fonte com a quantidade foi publicada até a data de informação a; é a usada nos pesos) e RECONSTRUÍDA
    (todos os movimentos conhecidos hoje, inclusive os publicados depois; só diagnóstico). Uma âncora contemporânea não certifica a projeção: os movimentos datados entre a âncora e d
    e ainda não comprovados em a são contados (n_mov_nao_comprovados_*) e a quantidade fica marcada quantidade_comprovada_completa = False;
  * tesouraria projetada a partir da sua referência EFETIVA (base antes/depois do evento decidida separadamente; MGLU 3T20);
  * 'sem tesouraria publicada' só quando há ações emitidas da espécie (classe com zero emitidas não é penalizada);
  * reconciliação de documentos consecutivos EM UNIDADES, tolerância = max(1.000 ações; 0,2%), com categorias: concordancia_positiva, concordancia_em_zero, extincao_nao_projetada,
    emissao_nao_projetada, divergencia, indeterminada (sem taxa agregada única).
Saídas (dados/): capitalizacao_documental, reconciliacao_quantidades
"""
import bisect
import math
from datetime import date, timedelta

import polars as pl

import motor_quantidades as MQ
from comum import Etapa

LIM_REF_APOS = 200
DIAS_PRECO = 90
CLASSES = ["ON", "PN", "PNA", "PNB", "PNC", "PND"]
TOL_REL = 1e-6
TOL_ABS_REC, TOL_REL_REC = 1000.0, 0.002          # reconciliação em unidades (pré-registrada no PLANO_V2_4.md)


def categoria_rec(qo, qpub, qproj, indet):
    if indet or qproj is None:
        return "indeterminada"
    tol = max(TOL_ABS_REC, TOL_REL_REC * max(abs(qpub), abs(qproj)))
    if qpub == 0 and qproj == 0:
        return "concordancia_em_zero"
    if qpub == 0 and qproj > 0:
        return "extincao_nao_projetada"
    if qpub > 0 and qproj == 0:
        return "emissao_nao_projetada"
    return "concordancia_positiva" if abs(qpub - qproj) <= tol else "divergencia"


def fim_do_mes(d):
    return (d.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)


def escolher(docs, a, d, incluir_descartados=False, preferir_doc=None, a_estado=None):
    """a: data até a qual o documento precisa estar publicado; a_estado: data em que o ESTADO do documento é avaliado (contemporânea; padrão = a). A âncora sintética de
    sucessão escolhe os documentos publicados até o início da sucessora, mas com o estado conhecido na data de informação da requisição (v2.14, T4)."""
    best = None
    ae = a if a_estado is None else a_estado
    for x in docs:
        # v2.14 (T1): na contemporânea cada documento tem ESTADOS por intervalo [estado_desde, estado_ate) decididos só com os documentos publicados até então
        if "estado_desde" in x and (ae < x["estado_desde"] or (x["estado_ate"] is not None and ae >= x["estado_ate"])):
            continue
        if x["descartado"] and not incluir_descartados:
            continue
        if x["pub"] > a:
            continue
        # distância medida pela DATA DA QUANTIDADE (ref_sel); a base de unidades (ref, efetiva) só entra na projeção: um FRE de 2011 que reexpressa a tesouraria de 2008
        # na base pós-evento continua sendo a tesouraria de 2008
        dist = (x.get("ref_sel", x["ref"]) - d).days
        if dist > LIM_REF_APOS:
            continue
        # v2.4: a preferência pelo MESMO documento da âncora de emitidas só vale se a referência dele estiver a até 135 dias de d (um FRE traz tesourarias de vários exercícios;
        # SLCE mai/2022 usava a de dez/2020 do mesmo FRE com o ITR 1T22 já publicado). Desempate determinístico (reprodução): ITR/DFP antes de FRE, maior versão, doc_id.
        key = (0 if (preferir_doc is not None and x["doc_id"] == preferir_doc and abs(dist) <= 135) else 1, abs(dist), dist > 0, -x["pub"].toordinal(),
               0 if x.get("tipo") in ("ITR", "DFP") else 1, -(x.get("versao") or 0), str(x["doc_id"]))
        if preferir_doc is None:
            key = key[1:]
        if best is None or key < best[0]:
            best = (key, x)
    return best[1] if best else None


def estado_q(q, emitida_doc):
    if q is None:
        return "ausente"
    return "zero_documentado" if q == 0 else "positivo"


def main():
    with Etapa(__file__) as E:
        calcular(E)



def prova_distribuicao_rad(ext, docs, a, d):
    """revisão do PR 128 (M1): ext são as versões do FRE do RAD que a DISTRIBUICAO_NO_RAD tira com a prova (balanço que confirma a distribuição) entregue depois
    delas, na forma dos documentos da seleção, com a data da prova em "_prova". Na linha de data de informação a, entre a entrega da versão e a da prova, se a
    seleção da âncora com essas versões escolhe uma delas, a linha usa informação posterior: devolve a data da prova; senão None."""
    ext_ = [x for x in ext if x["pub"] <= a < x["_prova"]]
    if not ext_:
        return None
    anc_ = escolher(list(docs) + ext_, a, d)
    return anc_["_prova"] if anc_ is not None and "_prova" in anc_ else None


def prova_contra_a_conversao(origem, destino, vigencia, fator=lambda d1, d2: 1.0):
    """marketdata (chave CONVERSAO_DESMENTIDA_PELO_BALANCO; 008818, MMAQ3 e MMAQ4 em 27/12/2024): conversão entre espécies inferida só pela troca de código e pelo preço, sem
    documento da razão, não houve se todos os ITR/DFP com balanço na vigência ou até 400 dias depois ainda trazem a espécie de origem com ao menos metade das ações do documento
    anterior, e no primeiro deles a de destino não recebeu metade delas. origem e destino: documentos das duas espécies; fator(d1, d2): eventos de ações entre as referências.
    Devolve a entrega do primeiro desses ITR/DFP, ou None (sem as duas espécies nos documentos, nada se conclui)."""
    ok = [x for x in origem if not x["descartado"] and x["q"] is not None]
    ant = [x for x in ok if x["ref_doc"] < vigencia and x["q"] > 0]
    seg = sorted((x for x in ok if x["tipo"] in ("ITR", "DFP") and 0 <= (x["ref_doc"] - vigencia).days <= 400), key=lambda x: (x["ref_doc"], x["pub_versao"]))
    if not ant or not seg:
        return None
    q0, r0 = ant[-1]["q"], ant[-1]["ref_doc"]
    if any(x["q"] < 0.5 * q0 * fator(r0, x["ref_doc"]) for x in seg):
        return None
    dq = {str(x["doc_id"]): x["q"] for x in destino if not x["descartado"] and x["q"] is not None}
    d0, d1 = dq.get(str(ant[-1]["doc_id"])), dq.get(str(seg[0]["doc_id"]))
    f = fator(r0, seg[0]["ref_doc"])
    return None if d0 is None or d1 is None or d1 - d0 * f >= 0.5 * q0 * f else seg[0]["pub_versao"]


def prova_da_mudanca_sem_data(quant, d, a):
    """marketdata ("quantidades_curadas"): o total escrito numa ata pode já valer antes dela, desde a data em que a mudança ficou possível (009989: subscrição encerrada em
    21/09/2015, total novo só na proposta de 15/12/2015, homologação sem data lida). Na linha entre as duas, devolve a entrega da ata, o total (ON mais PN) que ela traz e a referência.
    quant: [(desde, ref, entrega, total)]; vale a ata mais próxima da linha."""
    r_, e_, t_ = min(((r, e, t) for s, r, e, t in quant if s <= d < r and e > a), default=(None, None, None))
    return e_, t_, r_


def razao_da_mudanca_sem_data(total, emitidas, eventos, d, ref):
    """Quantas vezes o total da ata (referência ref) difere do da linha (data d), para mais ou para menos, na mesma base: as emitidas de cada espécie ({"ON": q, "PN": q})
    são levadas à base da ata pelos eventos de ações com data ex entre as duas, uma vez por ato (atos_da_especie). eventos: [(data ex, classe, razão, ...)]. None sem quantidade na linha."""
    base = 0.0
    for esp, q in emitidas.items():
        atos = MQ.atos_da_especie([e_[:3] for e_ in eventos if e_[2] and d < e_[0] <= ref and MQ.especie_da_classe(e_[1]) == esp])
        base += (q or 0.0) * math.prod({t_: r_ for t_, _c, r_ in atos}.values())
    return max(total / base, base / total) if total > 0 and base > 0 else None


def sucessao_sem_a_unit(maps):
    """marketdata (chave SUCESSAO_SEM_A_UNIT; 025640 03/2021): a unit é um pacote de ações já contadas nas linhas de ON e PN da mesma companhia de origem; a linha da unit
    (classe UNT na origem) sai quando a origem tem linha própria de alguma espécie. maps: (origem, classe na origem, classe no destino, k, datas)."""
    com_acoes = {m[0] for m in maps if m[1] != "UNT"}
    return [m for m in maps if m[1] != "UNT" or m[0] not in com_acoes]


def prova_da_leitura_corrigida(provas, ent, docs, a):
    """marketdata ("leituras_curadas"): data da prova, quando posterior ao corte a, da leitura corrigida que é a âncora de alguma espécie (docs = {espécie: doc_id})."""
    pv = [provas[(ent, e, str(i))] for e, i in docs.items() if (ent, e, str(i)) in provas]
    return max((p for p in pv if p > a), default=None)


def conversoes_sem_classe(curadas, classes):
    """marketdata (chave CONVERSAO_PARCIAL_DESFEITA; E5at, 021636, que só tem PNA e recebia a conversão numa "PN" que não existe): linhas de conversoes_curadas cuja classe de PN
    não está entre as que os documentos da companhia dão na data (o documento mais próximo). Origem "PN" sem letra é a espécie inteira e vale; companhia sem documento de
    classes tem uma PN só, e vale. curadas: [(companhia, vigência, origem, destino)]; classes: {companhia: [(entrega, {classe: quantidade})]}. A rodada para se houver alguma."""
    fora = []
    for (cid, v, co, cd_) in curadas:
        docs = [x for x in classes.get(cid, ()) if sum(q or 0 for q in x[1].values()) > 0]
        tem = set(min(docs, key=lambda x: abs((x[0] - v).days))[1]) if docs else None
        if tem is not None and ((cd_ != "ON" and cd_ not in tem) or (co not in ("ON", "PN") and co not in tem)):
            fora.append((cid, v, co, cd_, sorted(tem)))
    return fora


def descartadas_com_prova(docs, provas):
    """marketdata ("descartes_curados"): leituras da seleção tiradas pelo lote curado, de volta como válidas e com a data da prova, na forma que prova_distribuicao_rad
    espera. provas: {doc_id: data da prova} da companhia e espécie."""
    return [{**x, "descartado": False, "_prova": provas[str(x["doc_id"])]} for x in docs if str(x["doc_id"]) in provas and str(x.get("evid_excl") or "").startswith("documental_")]


def prova_da_tesouraria_descartada(ta, docs, provas, a, d, doc_ancora=None):
    """marketdata ("descartes_curados", só o campo tesouraria): data da prova quando a linha de data de informação a deixa de usar, por prova ainda não entregue, a
    tesouraria de um documento já entregue; senão None. O documento segue em docs pelas emitidas e conta se a seleção o põe à frente da posição usada (ta) ou se não há
    outra posição; doc_ancora: documento da âncora das emitidas, preferido como na seleção da tesouraria. provas: {doc_id: data da prova} da companhia e espécie."""
    fora = [{**x, "descartado": False, "_prova": provas[str(x["doc_id"])]} for x in docs if str(x["doc_id"]) in provas and x["pub"] <= a < provas[str(x["doc_id"])]]
    esc = escolher(fora + ([ta] if ta is not None else []), a, d, preferir_doc=doc_ancora) if fora else None
    return esc["_prova"] if esc is not None and "_prova" in esc else None


LIMITE_MOVIMENTO_SEM_DOCUMENTO = 0.20          # chave MOVIMENTO_SEM_DOCUMENTO_NA (cartão do pesquisador de 21/12/2026 23:18 UTC, "NA se mudar mais de 20%")


def transferencias_conhecidas(conversoes, a):
    """(data, "conversao", classe de destino) -> ações recebidas, das conversões com a quantidade escrita em documento conhecido em a (chave transf_in do motor)."""
    return {(v_, "conversao", cd_): qc_ * k_ for (v_, _co, cd_, k_, qc_, pv_) in conversoes if qc_ is not None and k_ is not None and (pv_ is None or pv_ <= a)}


def ancora_ja_inclui(q_ancora, pares):
    """chave "fluxos_curados" (revisão do PR 133, A1, A5 e A6): a quantidade da âncora já traz o aumento provado? pares: iterável de (sem, com) dos documentos com referência
    antes do aumento, do mais recente para trás, levados até a referência da âncora, com os eventos na ordem, sem e com o aumento. A 0,5%: igual à soma, sim; igual à de
    antes, só é "não" se a última quantidade diferente, mais o aumento, não dá a âncora (022500: o FRE de 30/05/2014 já trazia a oferta de 24/06/2014, e o anterior a ele,
    256.384.419 + 106.666.667, dá a âncora) e a mudança entre as duas é o próprio aumento, a 0,5%: em aumentos seguidos de tamanho parecido, a mudança anterior mais este
    aumento também cai a 0,5% da âncora (_r66: 015636, aumentos de 26/04/2016 e 20/04/2017; também 007595, 020060 e 020710). Igual à soma, só é "sim" se a mudança que a âncora traz é o próprio
    aumento: a 020060 em 02/2019 já trazia o aumento anterior, de 369.542, que só um FRE posterior prova, e ele passava pelo de 375.225 da ata de 28/02. Devolve (True, False ou None quando nenhuma
    bate ou falta documento, o primeiro par)."""
    it_ = iter(pares)
    p0_ = next(it_, None)
    if not q_ancora or p0_ is None:
        return None, p0_
    e0_, e1_ = abs(q_ancora / p0_[0] - 1), abs(q_ancora / p0_[1] - 1)
    if min(e0_, e1_) > 0.005:
        return None, p0_
    if e1_ < e0_:
        # a mudança que a âncora traz tem de ser o próprio aumento (0,5%, mais mil ações de documento em milhares)
        return (True if abs(q_ancora - p0_[1]) <= 0.005 * abs(p0_[1] - p0_[0]) + 1000 else None), p0_
    if abs(p0_[1] / p0_[0] - 1) > 0.01:
        p1_ = next((p_ for p_ in it_ if abs(p_[0] / p0_[0] - 1) > 0.005), None)
        if p1_ is not None and abs(q_ancora / p1_[1] - 1) <= 0.005 and abs((p0_[0] - p1_[0]) / (p0_[1] - p0_[0]) - 1) <= 0.005:
            return True, p0_
    return False, p0_


def sequencia_ate_o_ato(seq, atos):
    """chave "fluxos_curados" (_r51, 011258): quando os FRE discordam sobre um aumento, vale em cada data o número mais recente. O ato lido que confere com um deles (1%) encerra a
    discussão: a partir da entrega dele, o FRE que traz outro número não conta mais (PN de 11/01/2018: 8.232.412 na ata, 18.232.412 no FRE de 04/2018, corrigido só em 2020).
    seq: [(entrega, quantidade)] em ordem, já com o ato; atos: [(entrega, quantidade)] do aumento. Devolve a sequência até o ato, inclusive."""
    conf_ = min(((d_, v_) for (d_, v_) in atos if v_ and any(abs(v_ / q_ - 1) <= 0.01 for (_d, q_) in seq if q_)), default=None)
    return seq if conf_ is None else [x_ for x_ in seq if x_[0] < conf_[0]] + [conf_]


def fluxos_na_homologacao(fl, homol, eventos, esp, ref, q_ancora=None, anteriores=None, na_base=()):
    """chave "fluxos_curados": o FRE data o aumento pela aprovação, e o documento curado prova a emissão (homologação) depois. fl: fluxos da companhia
    (data, espécie, delta, comprovado_em); homol: {(espécie, data do FRE): entrega do documento}; ref e q_ancora: referência e quantidade da âncora da linha;
    anteriores(fluxos sem, fluxos com, data): os pares de ancora_ja_inclui, dos documentos com referência antes da data. Devolve (fluxos, em_duvida).
    O fluxo passa a valer na entrega do documento (014133: aprovado em 20/12/2017, homologado em 23/02/2018; em 12/2017 as ações não existiam), salvo com evento de ações
    da espécie no meio (a quantidade é da base de antes). Com a âncora entre as duas datas, decide a quantidade dela (revisão do PR 133, A1), a 0,5%: igual à anterior,
    sem as ações, o fluxo vai para a homologação (016101 2018-02, que ficava sem o aumento); igual à soma, já o inclui e ele fica na data do FRE; nenhuma das duas, fica na
    data do FRE e a linha leva a marca (em_duvida). na_base: chaves de homol com a data das ações escrita no documento ("data_das_acoes"), em que a quantidade já está na
    base dessa data, e o evento no meio não impede (022330: 29 milhões "já desdobradas" na mesma assembleia do desdobramento de 25 para 1)."""
    muda = {k_ for k_, f_ in enumerate(fl) if f_[1] == esp and homol.get((esp, f_[0])) is not None and homol[(esp, f_[0])] > f_[0]
            and ((esp, f_[0]) in na_base or not any(f_[0] < e_[0] <= homol[(esp, f_[0])] and MQ.especie_da_classe(e_[1]) == esp for e_ in eventos))}

    def com(ks_):
        return [(homol[(esp, f_[0])], *f_[1:]) if k_ in ks_ else f_ for k_, f_ in enumerate(fl)]
    meio = {k_ for k_ in muda if fl[k_][0] <= ref < homol[(esp, fl[k_][0])]}
    if not meio:
        return com(muda), False
    ja_ = ancora_ja_inclui(q_ancora, anteriores(com(muda), com(muda - meio), min(fl[k_][0] for k_ in meio)))[0] if anteriores is not None else None
    return com(muda if ja_ is False else muda - meio), ja_ is None


LIMITE_DIAS_AUMENTO_NA_ANCORA = 548            # 18 meses: os FRE de dois exercícios já saíram, e a projeção mais longa acumula erro maior do que o aumento que procura


def conferir_aumento_na_ancora(orig, fl, homol, eventos, esp, ref, q_ancora, anteriores, q_no_meio=None, totais=None, sem_conversao=None, na_base=(), quadro=None, total_no_ato=None):
    """chave "fluxos_curados" (revisão do PR 133, A3 a A6): a âncora fora do intervalo entre a data do FRE e a homologação também pode trazer, ou não, o aumento provado.
    orig: fluxos com a data do FRE; fl: os mesmos, na mesma ordem, depois de fluxos_na_homologacao; anteriores: como em fluxos_na_homologacao. Só aumentos acima de 1%.
    - âncora até 120 dias antes do aumento que já o inclui (022500, âncora de 23/06/2014): o aumento não entra de novo. Também quando ela é igual ao total de depois escrito no
      ato (total_no_ato(chave), sem projeção; 0,5%), sem evento da espécie até a homologação, mesmo que o documento anterior não decida (011258, PN da DFP de 12/2017);
    - âncora depois da homologação que não o inclui (014451: FRE de 2015 com o quadro de antes do aumento): o aumento soma-se à quantidade da âncora, na base dela (os
      eventos entre o aumento e a âncora já aplicados). Fica só a marca se um documento entre a homologação e a âncora já o incluía (q_no_meio(data): as quantidades desses
      documentos levadas até ref) ou se a quantidade de antes é igual ao próprio aumento (o quadro pode trazer só ele). Com o total de depois do aumento escrito no
      documento curado (totais(chave): esse total levado até ref), nem menor que a soma, vale ele (015458 e 012319: o quadro do FRE é o de antes). Só até 18 meses depois
      da homologação: a quantidade de anos antes levada até a âncora erra mais do que o aumento (prova _r45: 021636, nove anos; 011312, dois a três);
    - âncora até 400 dias depois da homologação com menos ações do que só o aumento (012572: FRE de 11/05/2020): fica o valor com a marca.
    - sem documento anterior que decida, o próprio ato decide: a âncora igual ao total de depois menos o aumento (0,5%) é o quadro de antes, e vale o total do ato (025704,
      04/2021: FRE entregue em 28/04 com o quadro de fevereiro, e a ata de 27/04 vai de 70.675.680 para 111.079.720);
    - sem o total no ato e sem nenhuma quantidade anterior da espécie, decide a data do quadro 17.1 da âncora (quadro; só FRE): de antes do aumento, sem evento da espécie
      entre as duas datas, o quadro não o traz, e ele se soma (025208, PN de 10/2020: FRE de 23/10 com o quadro de 13/08, e a ata de 22/10 emite 19.718.000);
    - âncora igual ao total de depois escrito no ato (0,5%): já o inclui, mesmo igual ao documento anterior, que pode ter data de antes do aumento e entrega de depois, com
      o capital novo (025500, DFP de 12/2020 entregue depois da oferta de 02/2021; 011258, DFP de 12/2017 entregue depois da homologação de 11/01/2018);
    - com conversão curada entre a homologação e a âncora (sem_conversao: os pares de anteriores sem ela), o quadro que só bate sem a conversão, com ou sem o aumento, é de
      antes dela; vale o total escrito no ato levado até a âncora, com a conversão (015458, FRE de 2017 e 2018).
    Devolve (fluxos, quantidade a somar à âncora, em_duvida)."""
    cur = [k_ for k_, f_ in enumerate(orig) if f_[1] == esp and homol.get((esp, f_[0])) is not None
           and ((esp, f_[0]) in na_base or not any(f_[0] < e_[0] <= homol[(esp, f_[0])] and MQ.especie_da_classe(e_[1]) == esp for e_ in eventos))]
    if not q_ancora or not cur:
        return fl, 0.0, False

    def comparar(ks_, com_, antes_de):
        ja_, p_ = ancora_ja_inclui(q_ancora, anteriores([f_ for j_, f_ in enumerate(fl) if j_ not in ks_], com_, antes_de))
        return (None, None) if p_ is None or abs(p_[1] / p_[0] - 1) <= 0.01 else (ja_, p_[1] - p_[0])
    antes = [k_ for k_ in cur if ref < orig[k_][0] <= ref + timedelta(days=120)
             and not any(ref < e_[0] <= orig[k_][0] and MQ.especie_da_classe(e_[1]) == esp for e_ in eventos)]
    if antes:
        k_ = min(antes, key=lambda j_: orig[j_][0])
        na_ref_ = [f_ if j_ != k_ else (ref, *f_[1:]) for j_, f_ in enumerate(fl)]
        t_ = total_no_ato((esp, orig[k_][0])) if total_no_ato is not None else None
        do_ato = bool(t_ and orig[k_][2] > 0.01 * t_ and abs(q_ancora / t_ - 1) <= 0.005
                      and not any(ref < e_[0] <= homol[(esp, orig[k_][0])] and MQ.especie_da_classe(e_[1]) == esp for e_ in eventos))
        if comparar({k_}, na_ref_, ref)[0] or do_ato:
            fl = na_ref_
    depois = [k_ for k_ in cur if max(orig[k_][0], homol[(esp, orig[k_][0])]) <= ref <= homol[(esp, orig[k_][0])] + timedelta(days=LIMITE_DIAS_AUMENTO_NA_ANCORA)]
    if depois:
        k_ = max(depois, key=lambda j_: homol[(esp, orig[j_][0])])
        h_ = homol[(esp, orig[k_][0])]
        # os aumentos da mesma homologação entram ou faltam juntos (020060: duas conversões no aviso de 06/03/2018, e o FRE 72406, com o quadro de antes das duas)
        juntos = {j_ for j_ in depois if homol[(esp, orig[j_][0])] == h_}
        de_ = min(orig[j_][0] for j_ in juntos)
        tot_ = max((t_ for j_ in juntos if (t_ := totais((esp, orig[j_][0])))), default=None) if totais is not None else None
        ja_, soma_ = comparar(juntos, fl, de_)
        if ja_ is None and sem_conversao is not None:
            if tot_ and abs(tot_ / q_ancora - 1) > 0.005 and ancora_ja_inclui(q_ancora, sem_conversao([f_ for j_, f_ in enumerate(fl) if j_ not in juntos], fl, de_))[0] is not None:
                return fl, tot_ - q_ancora, False
        if ja_ is None and tot_ and not any(h_ < e_[0] <= ref and MQ.especie_da_classe(e_[1]) == esp for e_ in eventos):
            antes_ = tot_ - sum(orig[j_][2] for j_ in juntos)
            if antes_ > 0 and abs(tot_ / antes_ - 1) > 0.01 and abs(q_ancora / antes_ - 1) <= 0.005:
                voltou = any(q_ and abs(q_ / tot_ - 1) <= 0.005 for q_ in (q_no_meio(h_) if q_no_meio is not None else []))
                return (fl, 0.0, True) if voltou else (fl, tot_ - q_ancora, False)
        if ja_ is None and not tot_ and quadro is not None and quadro < de_ and not any(quadro < e_[0] <= ref and MQ.especie_da_classe(e_[1]) == esp for e_ in eventos):
            soma_q = sum(orig[j_][2] for j_ in depois if orig[j_][0] > quadro)
            if soma_q > 0.01 * q_ancora and next(iter(anteriores(fl, fl, de_)), None) is None:
                voltou = any(q_ and abs(q_ / (q_ancora + soma_q) - 1) <= 0.005 for q_ in (q_no_meio(h_) if q_no_meio is not None else []))
                return (fl, 0.0, True) if voltou else (fl, soma_q, False)
        if ja_ is False and tot_ and abs(q_ancora / tot_ - 1) <= 0.005:
            return fl, 0.0, False
        if ja_ is False:
            if tot_ and tot_ >= 0.995 * (q_ancora + soma_):
                return fl, tot_ - q_ancora, False
            voltou = any(q_ and abs(q_ / (q_ancora + soma_) - 1) <= 0.005 for q_ in (q_no_meio(h_) if q_no_meio is not None else []))
            return (fl, 0.0, True) if voltou or abs(q_ancora / soma_ - 1) <= 0.005 else (fl, soma_, False)
        if ja_ is None and soma_ is not None and q_ancora < 0.995 * soma_ and (ref - h_).days <= 400:
            return fl, 0.0, True
    return fl, 0.0, False


def leitura_do_documento(docs, doc_id, a, d):
    """A leitura da espécie no próprio documento, mesmo tirada pela triagem (o total dos dois documentos a confirma), menos a que um descarte documental provou errada."""
    return escolher([x for x in docs if str(x["doc_id"]) == str(doc_id) and not str(x.get("evid_excl") or "").startswith("documental_")], a, d, incluir_descartados=True)


def mesmo_documento_nas_especies(escolhidos, do_documento, levar, d):
    """chave EMITIDAS_DO_MESMO_DOCUMENTO: a ON e a PN escolhidas em documentos diferentes, que trazem as duas espécies e concordam no total (0,5%) mas não na divisão
    (houve conversão entre eles sem data registrada), contam duas vezes, ou perdem, as ações convertidas (015458 12/2018, 014311 12/2025). Quando a soma da linha não bate
    com o total de nenhum dos dois, as duas espécies vêm do documento mais próximo de d. escolhidos: {espécie: documento}; do_documento(doc_id, espécie) e
    levar(espécie, documento) -> quantidade em d ou None. Devolve {espécie: documento}, ou {} se nada muda."""
    on, pn = escolhidos.get("ON"), escolhidos.get("PN")
    if on is None or pn is None or str(on["doc_id"]) == str(pn["doc_id"]):
        return {}
    pares = [{esp: do_documento(x["doc_id"], esp) for esp in ("ON", "PN")} for x in (on, pn)]
    if any(x is None or x["q"] is None for p in pares for x in p.values()):
        return {}                                                   # documento que só traz uma espécie não diz o total (012319 09/2014)
    qs = [[levar(esp, p[esp]) for esp in ("ON", "PN")] for p in (*pares, {"ON": on, "PN": pn})]
    if any(q is None for par in qs for q in par):
        return {}
    t_on, t_pn, t_linha = (sum(par) for par in qs)
    if min(t_on, t_pn) <= 0 or abs(t_on / t_pn - 1) > 0.005 or any(abs(t_linha / t - 1) <= 0.005 for t in (t_on, t_pn)):
        return {}

    def distancia(x):
        n = (x.get("ref_sel", x["ref"]) - d).days
        return abs(n), n > 0
    return pares[0] if distancia(on) <= distancia(pn) else pares[1]


def aumento_repetido_na_homologacao(data, delta, curados):
    """chave "fluxos_curados": o FRE de um ano data o aumento pela aprovação e o do ano seguinte, pela homologação, e os dois registros são o mesmo aumento (020346: 24/03 e
    20/06/2016; 021636: 23/12/2016 e 20/06/2017). curados: (data do FRE, entrega do ato que homologa, quantidade do ato). É repetido o fluxo de outra data, a até 5 dias da
    entrega do ato e com a quantidade dele (1%); um aumento seguinte de tamanho parecido, em outra data, fica (016861, 22/09/2022)."""
    return any(t_ < data and abs((data - h_).days) <= 5 and (data - t_).days > 5 and q_ and delta and abs(delta / q_ - 1) <= 0.01 for t_, h_, q_ in curados)


def aumento_sem_os_da_mesma_homologacao(data, delta, curados):
    """chave "fluxos_curados": o FRE soma na data da homologação dois aumentos homologados no mesmo dia, e um deles já está na data da aprovação (027740: 799.633.206 de
    02/10/2017 e 1.732.538.613 de 21/12/2017, homologados em 21/12; o FRE 76000 traz 2.532.171.819 nessa data). curados: como em aumento_repetido_na_homologacao. Quando
    delta é a soma do aumento curado desta data com os aprovados antes e homologados até 5 dias dela (0,1%), devolve só o desta data; senão, delta."""
    proprio = sum(q_ for t_, _h, q_ in curados if t_ == data)
    outros = sum(q_ for t_, h_, q_ in curados if t_ < data and abs((data - h_).days) <= 5)
    return proprio if delta and proprio > 0 and outros > 0 and abs(delta / (proprio + outros) - 1) <= 0.001 else delta


def aumento_ja_documentado(data, delta, documentados):
    """chave "fluxos_curados": aumento do FRE que repete, na mesma data e a 1%, o de fluxos_documentados: conta uma vez, com a prova do documento (021040, 28/10/2019: os
    40.000.000 da oferta vinham dos dois, e a linha dava 199.663.612, contra 159.663.612 na ata). documentados: [(data, delta)] da companhia e espécie."""
    return any(data == t_ and delta and abs(q_ / delta - 1) <= 0.01 for (t_, q_) in documentados)


def fluxo_nao_ocorreu(delta, curados):
    """chave "fluxos_curados", efeito "nao_ocorreu": curados = (quantidade do FRE, entrega da prova) dos movimentos que o documento da época prova não ter havido. Devolve a
    data da prova do que tem o mesmo sinal e a mesma quantidade (1%), ou None."""
    return min((p_ for c_, p_ in curados if delta and c_ and delta * c_ > 0 and abs(delta / c_ - 1) <= 0.01), default=None)


def prova_do_que_nao_houve(nao_houve, refs, a, d):
    """O movimento provado falso sai em toda data, como os descartes; a linha que ele alteraria (entre a referência da âncora da espécie e d) com informação de antes da prova
    leva a data da prova. nao_houve: {(data, espécie, entrega da prova)}; refs: {espécie: referência da âncora}."""
    return max((p_ for t_, e_, p_ in nao_houve if refs.get(e_) is not None and min(refs[e_], d) < t_ <= max(refs[e_], d) and a < p_), default=None)


def razao_movimento_sem_documento(especies):
    """chave MOVIMENTO_SEM_DOCUMENTO_NA: quanto a linha mudaria (razão >= 1, para mais ou para menos) com os aumentos e reduções que só um FRE entregue depois da data
    de informação registra. especies: [(valor de mercado, circulação, circulação com os movimentos)], uma por espécie. A redução que zera a espécie não conta: nas
    lidas, o FRE pôs no campo das ações canceladas a quantidade que restou (reduções do valor do capital, sem cancelar ações: 021393 07/2020, 020141 02/2016). Sem valor
    na espécie que passa a existir, compara as quantidades. None se nada pode ser comparado."""
    esp_ = [(me or 0.0, ci or 0.0, (ci or 0.0) if (ci or 0.0) > 0 and (cr or 0.0) <= 0 else (cr if cr is not None else ci) or 0.0) for (me, ci, cr) in especies]
    if any(ci <= 0 < cr for (_m, ci, cr) in esp_):
        antes, depois = sum(ci for (_m, ci, _c) in esp_), sum(cr for (_m, _c, cr) in esp_)
        if antes <= 0:
            return float("inf")
    else:
        antes, depois = sum(m for (m, _c, _r) in esp_), sum(m * cr / ci for (m, ci, cr) in esp_ if ci > 0)
    if antes <= 0 or depois <= 0:
        return None
    return max(depois / antes, antes / depois)


def aumentos_fora_do_quadro_da_ancora(anc, fl, esp, d, a, curados, atos, q_anterior, totais=()):
    """chave ANCORA_COM_QUADRO_ANTERIOR (alertas da _r47: 020362 01 a 05/2020, 023248 01/2020, 025895 07/2021): o FRE é datado pela entrega, e o motor só vê movimentos
    depois dessa data. Se o quadro 17.1 foi aprovado antes de um aumento ou redução e repete a quantidade do documento anterior, a âncora não o inclui; e, enquanto só um FRE
    futuro o registra, QUADRO_ANTES_DO_FLUXO ainda não age (depende da mesma prova). O movimento volta a contar como não comprovado.
    anc: âncora da linha; fl: fluxos (data, espécie, delta, comprovado_em); curados: datas dos fluxos com documento curado (regra própria); atos: datas dos eventos e
    conversões da espécie; q_anterior(antes_de): quantidade do último documento conhecido em a com referência antes da data, levada até a âncora, ou None.
    totais: [(referência, quantidade)] dos documentos não descartados, fora a âncora; a referência do FRE é a data do quadro, para o quadro antigo que repete o capital de antes
    não servir de prova. O "aumento" não menor que a quantidade é o total de ações no campo do aumento quando um documento da data dele ou posterior mostra essa quantidade
    (0,5%) e nenhum, em 800 dias, mostra a soma: conta só a diferença, uma vez (007811 12/2014: 240.928.258, com 63.157.895 em outra linha; 012319: diferença zero). Sem essa
    prova, conta inteiro. Com evento ou conversão entre o quadro e a entrega a base do número é incerta, e nada muda.
    Devolve os fluxos."""
    au_, q_ = anc.get("aut_17_1"), anc["q"]
    if anc.get("tipo") != "FRE" or au_ is None or not q_ or q_ <= 0:
        return []
    out = [f_ for f_ in fl if f_[1] == esp and au_ < f_[0] <= min(anc["ref"], d) and (f_[3] is None or f_[3] > a) and f_[0] not in curados]

    def visto(f_, alvo, ate=date.max):
        return any(x_ and f_[0] <= t_ <= ate and abs(alvo / x_ - 1) <= 0.005 for (t_, x_) in totais)
    e_total = [f_[2] >= 0.995 * q_ and visto(f_, f_[2]) and not visto(f_, q_ + f_[2], f_[0] + timedelta(days=800)) for f_ in out]
    outros = [f_ for f_, e_ in zip(out, e_total) if not e_]
    vistos = set()
    for f_ in (f_ for f_, e_ in zip(out, e_total) if e_):
        dif_ = f_[2] - q_
        if f_[0] not in vistos and not any(o_[0] == f_[0] and abs(o_[2] - dif_) <= 0.01 * abs(dif_) for o_ in outros):
            outros.append((f_[0], esp, dif_, f_[3]))
            vistos.add(f_[0])
    out = [f_ for f_ in outros if abs(f_[2]) > 0.005 * q_]
    if not out or any(au_ < t_ <= anc["ref"] for t_ in atos):
        return []
    q_ant = q_anterior(min(f_[0] for f_ in out))
    return out if q_ant and abs(q_ / q_ant - 1) <= 0.005 else []


def total_da_ata_na_sucessao(ata, eventos, fluxos_, esp, primeiro_pregao, a):
    """chave "fluxos_curados", efeito "sucessao": total de ações de depois da operação, escrito na ata da própria sucessora que aprova a troca. Vale no lugar da conta (relação de
    troca x ações da antiga) da âncora sintética, desde a entrega da ata: a antiga pode emitir ações, já sob a sucessora, que não são trocadas (025003, 09/2020). ata:
    (quantidade, entrega, protocolo). Evento ou outro movimento da sucessora entre a entrega e o primeiro pregão deixa o total em outra base: a rodada para."""
    if ata is None:
        return None
    meio = [x_[0] for x_ in eventos if MQ.especie_da_classe(x_[1]) == esp and ata[1] < x_[0] <= primeiro_pregao] + \
           [f_[0] for f_ in fluxos_ if f_[1] == esp and ata[1] < f_[0] <= primeiro_pregao]
    if meio or ata[1] > primeiro_pregao:
        raise SystemExit(f"fluxos_curados: sucessao com movimento entre a ata {ata[2]} e o primeiro pregão {primeiro_pregao}, ou ata posterior a ele: {sorted(meio)}")
    return ata[0] if ata[1] <= a else None


DIAS_DESMENTIDA = 400                          # chave QUANTIDADE_DESMENTIDA_DEPOIS: entrega do documento posterior a até 400 dias da data da linha


def quantidade_desmentida_depois(docs, anc, q_linha, d, a, levar, isentos=None):
    """chave QUANTIDADE_DESMENTIDA_DEPOIS (alertas da _r47; 007811 07/2024, 003050 12/2024): o formulário de referência novo (2023 em diante) não traz os quadros 17.2 a 17.4, e
    sem eles nenhum movimento de capital aparece como não comprovado. O que resta é a data do quadro 17.1 (ou a referência do ITR/DFP): um documento entregue depois da data de
    informação que mostra outra quantidade numa data entre a da âncora e d prova que o capital já tinha mudado.
    Duas forças de prova. ITR/DFP com referência até d é posição: vale o de referência mais próxima de d. Só o FRE é data de aprovação, que muitas vezes vem antes da
    homologação: vale o primeiro entregue, e a linha leva outra causa, para o ato ser lido antes. Nos dois casos, um ITR/DFP com referência na data da mudança ou depois que ainda
    mostra a quantidade da linha (0,5%), entregue antes ou depois, anula o desmentido: naquela data as ações novas não existiam.
    docs: documentos da espécie; anc: âncora; levar(documento): quantidade dele levada até d, ou None. O documento seguinte confirma se fica mais perto do número novo do que da
    linha (erro de um documento só não basta). Devolve (quantidade, documento, confirmado, "posicao" ou "so_fre"), ou None. isentos: lista que recebe (documento que desmentia,
    ITR/DFP que anula), para a linha levar a marca: o balanço também pode repetir o capital velho (025720), e o ato decide."""
    def data_(x):
        return x.get("aut_17_1") if x["tipo"] == "FRE" else x["ref_doc"]

    def igual_(x):
        q_ = levar(x)
        return bool(q_ and q_ > 0 and abs(q_ / q_linha - 1) <= 0.005)
    d0 = data_(anc) or anc["ref"]
    if not q_linha or q_linha <= 0:
        return None
    val = sorted((x for x in docs if x.get("estado_ate") is None and not x["descartado"] and x["q"] and x["q"] > 0 and x["pub"] <= d + timedelta(days=DIAS_DESMENTIDA)),
                 key=lambda x: (x["pub"], x["ref_doc"], str(x["doc_id"])))
    fin = [x for x in val if x["pub"] > a]
    na_janela = [x for x in fin if data_(x) is not None and d0 < data_(x) <= d]
    pos_ = [x for x in na_janela if x["tipo"] != "FRE"]
    if not na_janela:
        return None
    x = max(pos_, key=lambda y: y["ref_doc"]) if pos_ else na_janela[0]      # na mesma referência, o primeiro entregue
    q_, dt_ = levar(x), data_(x)
    if q_ is None or q_ <= 0 or igual_(x):
        return None
    anula = next((y for y in val if y["tipo"] != "FRE" and y["ref_doc"] >= dt_ and igual_(y)), None)
    if anula is not None:
        if isentos is not None:
            isentos.append((x, anula, q_ / q_linha))
        return None
    seg_ = next((y for y in fin if y["doc_id"] != x["doc_id"] and y["pub"] > x["pub"] and (data_(y) or y["ref_doc"]) >= dt_), None)
    q2_ = levar(seg_) if seg_ is not None else None
    return q_, x, bool(q2_ and q2_ > 0 and abs(math.log(q2_ / q_)) < abs(math.log(q2_ / q_linha))), "posicao" if pos_ else "so_fre"


DELTA_MIN_SERIE, FOLGA_SERIE, DIAS_SEGUINTE_SERIE = 0.01, 0.10, 400      # chave TESOURARIA_DA_SERIE_DAS_EMITIDAS
FOLGA_CANCELADO = 0.005                                                  # chave TESOURARIA_SEM_O_CANCELADO
SEM_ATO_ATE = 1.25                       # queda das emitidas de até 1,25 vez a tesouraria, sem ato lido: marca tesouraria_queda_sem_ato (revisão do PR 152, M4)


def eventos_do_preco(evd, negocios):
    """marketdata (chave PRECO_COM_EVENTO_DA_CLASSE_PN; E5ap, 011070 em 29/09/2015): eventos que levam o preço de cada classe à base de d. O FRE registrou o desdobramento na PNA,
    a companhia negocia a PN sem letra, e o preço ficava na base de antes com a quantidade já na de depois. O evento da PN sem letra vale para o preço de toda PN com letra; o de uma
    PN com letra vale para o preço da PN sem letra, se aquela letra não tem negócio a até DIAS_PRECO dias da data ex. O ato já registrado na própria classe (razão a 1%, data ex a até
    10 dias) não entra de novo. Se duas letras trazem razões diferentes a até 10 dias, não há como saber qual vale para a PN sem letra: nenhuma entra e o caso vai para a lista.
    evd: {(companhia, classe): [(data ex, razão)]}; negocios: {(companhia, classe): datas de negócio dos preços mensais}. Devolve (eventos por classe, conflitos)."""
    letras = ("PNA", "PNB", "PNC", "PND")
    perto = lambda a, b: abs((a - b).days) <= MQ.DIAS_MESMO_ATO
    igual = lambda a, b: abs(a / b - 1) <= MQ.FOLGA_MESMO_ATO
    out, conflitos = dict(evd), []
    for cid, c in sorted(negocios):
        ficam = [x for x in evd.get((cid, c), []) if x[1]]
        cand = sorted((dx, rz, k) for k in (letras if c == "PN" else ("PN",) if c in letras else ()) for dx, rz in evd.get((cid, k), [])
                      if rz and not (c == "PN" and any(abs((n - dx).days) <= DIAS_PRECO for n in negocios.get((cid, k), ()))))
        for dx, rz, k in cand:
            if any(perto(dx, d2) and igual(rz, r2) for d2, r2 in ficam):
                continue
            if any(k2 != k and perto(dx, d2) and not igual(rz, r2) for d2, r2, k2 in cand):
                conflitos.append((cid, c, k, dx, rz))
            else:
                ficam.append((dx, rz))
        if ficam:
            out[(cid, c)] = sorted(ficam)
    return out, conflitos


def defasagem_das_emitidas(em, esp, q_linha, anc, ta, emit_docs, a, d, minimo=DELTA_MIN_SERIE):
    """fase E, E5ac: as emitidas da linha (q_linha, com os fluxos até d) contra as do próprio documento da tesouraria (ta), na base de d, só com os eventos de ações.
    Devolve (diferença, tesouraria de ta em d, função que leva uma quantidade a d), ou None quando a diferença é de até minimo (1%) ou a linha não é julgada: mesmo documento,
    documento de ta sem as próprias emitidas, evento ainda não comprovado em a ou conversão entre espécies no meio."""
    if anc["doc_id"] == ta["doc_id"] or anc.get("capa_liquida") or not q_linha or ta["q"] is None:
        return None

    def levar(q_, ref_, prova=None):
        st_, inf_ = MQ.projetar(em, esp, q_, ref_, d, a, "tes", None, prova=prova)
        return None if inf_["indeterminado"] or inf_["n_conversoes"] else sum(st_.values())
    proprio = escolher([x for x in emit_docs if x["doc_id"] == ta["doc_id"] and x["q"] and not x.get("capa_liquida")], a, d)
    if proprio is None:
        return None
    a_, p_, t_ = levar(anc["q"], anc["ref"]), levar(proprio["q"], proprio["ref"]), levar(ta["q"], ta["ref"])
    if None in (a_, p_, t_) or a_ != levar(anc["q"], anc["ref"], a) or t_ != levar(ta["q"], ta["ref"], a):
        return None
    dif_ = q_linha - p_
    return None if abs(dif_) <= minimo * p_ else (dif_, t_, levar)


def tesouraria_da_serie_das_emitidas(em, esp, q_linha, anc, ta, emit_docs, tes_docs, a, d):
    """fase E, E5ac (chave TESOURARIA_DA_SERIE_DAS_EMITIDAS; cartão do pesquisador de 21/12/2026 23:48 UTC, "Corrigir, com a data da prova"): a linha tira as emitidas do
    documento mais recente (anc) e a tesouraria de outro (ta). Se um mostra ações novas que nasceram em tesouraria, ou ações em tesouraria já canceladas, e o outro ainda
    não, a circulação sai errada (011312: 644 mi de ON a mais; 006173: o cancelamento é descontado duas vezes). A prova é a posição de tesouraria seguinte: ela muda,
    a 10%, a mesma quantidade em que as emitidas da linha diferem das emitidas do próprio documento de ta (diferença acima de 1%). Aumento de capital comum não mexe na
    tesouraria e não passa. Tudo é comparado na base de d, só com os eventos de ações; linha com evento ainda não comprovado em a, ou com conversão no meio, não é julgada.
    q_linha: emitidas da linha em d, com os aumentos e reduções entre a âncora e d (revisão do PR 134, A1): com a âncora depois de d, a linha já devolve o cancelamento
    posterior e está na série da tesouraria antiga; a quantidade crua da âncora acusaria uma diferença que a linha não tem.
    emit_docs: documentos de emitidas da espécie (o de ta vale se publicado e no estado de a); tes_docs: posições que podem provar (sem as que estão para leitura).
    Devolve a posição seguinte, que passa a valer na linha, ou None."""
    def_ = defasagem_das_emitidas(em, esp, q_linha, anc, ta, emit_docs, a, d)
    if def_ is None:
        return None
    dif_, t_, levar = def_
    r0_ = ta.get("ref_sel", ta["ref"])
    seg_ = min((x for x in tes_docs if x["q"] is not None and x.get("estado_ate") is None and x["doc_id"] != ta["doc_id"]
                and 0 < (x.get("ref_sel", x["ref"]) - r0_).days <= DIAS_SEGUINTE_SERIE),
               key=lambda x: (x.get("ref_sel", x["ref"]), x["pub"], 0 if x.get("tipo") in ("ITR", "DFP") else 1, str(x["doc_id"])), default=None)
    s_ = levar(seg_["q"], seg_["ref"]) if seg_ is not None else None
    return seg_ if s_ is not None and abs((s_ - t_) / dif_ - 1) <= FOLGA_SERIE else None


def tesouraria_sem_o_cancelado(em, esp, q_linha, anc, ta, emit_docs, curados, a, d):
    """fase E, E5ad (chave TESOURARIA_SEM_O_CANCELADO; cartão do pesquisador de 22/12/2026 01:08 UTC, "Corrigir com ato ou prova"): a companhia cancela ações em tesouraria
    e recompra outras antes da posição seguinte. As emitidas da linha já não têm as canceladas e a tesouraria de ta ainda tem: a linha as desconta duas vezes, e a
    posição seguinte não prova nada, porque a recompra repõe parte do saldo. O cancelamento vem do ato ou do FRE lido (curados, por companhia e espécie), levado à base de
    d, e vale para a posição da referência curada e para as posteriores a ela e anteriores ao ato: todas ainda têm as canceladas (revisão do PR 152, M2; 022020 05/2016,
    cuja tesouraria passou a vir do ITR de 31/03/2016). Se é igual à queda das emitidas a 0,5%, a tesouraria perde a queda, por menor que seja; se a queda passa da
    tesouraria, a companhia comprou mais antes de cancelar tudo, e fica zero (023825 05/2025). Se o ato é maior que a queda, cabe na tesouraria e já foi entregue em a, a
    companhia também emitiu ações no meio (020931: cancelou 5.230.532, e as emitidas caem 2.601.154 no mês seguinte): perde a quantidade do ato, com a queda acima de 1% ou
    de pelo menos metade do ato (020990 12/2022: a queda de 0,8% é 87% do ato; o arredondamento não chega a isso).
    Se é menor, não explica a queda. Soma de atos (documentos separados por ";") só vale igual à queda: na linha em que só o primeiro ato já saiu das emitidas, a soma
    tiraria demais (revisão do PR 136, B1). A tesouraria nunca fica negativa.
    curados: [{"ref": referência da tesouraria, "q": quantidade na base dessa referência, "doc", "entrega", "ate": data do ato ou None}].
    Devolve (tesouraria na base de ta, curado), (None, None) se não há o que corrigir, ou (None, "sem_ato") quando a queda, acima de 1%, é de até SEM_ATO_ATE vezes a
    tesouraria (a companhia compra mais antes de cancelar; revisão do PR 152, M4) e nenhum curado a explica."""
    def_ = defasagem_das_emitidas(em, esp, q_linha, anc, ta, emit_docs, a, d, minimo=0.0)
    if def_ is None:
        return None, None
    dif_, t_, levar = def_
    if dif_ >= 0 or t_ <= 0:
        return None, None
    acima_ = -dif_ > DELTA_MIN_SERIE * (q_linha - dif_)
    r0_, cand_ = ta.get("ref_sel", ta["ref"]), []
    for c_ in curados:
        if c_["ref"] == r0_:
            q_ = levar(c_["q"], ta["ref"])
        else:
            q_ = levar(c_["q"], c_["ref"]) if c_.get("ate") is not None and c_["ref"] < r0_ < c_["ate"] else None
        if q_ is None:
            continue
        if abs(q_ / -dif_ - 1) <= FOLGA_CANCELADO:
            cand_.append((0, abs(q_ / -dif_ - 1), c_["entrega"], c_["doc"], -dif_, c_))
        elif (acima_ or -dif_ >= q_ / 2) and -dif_ < q_ <= t_ * (1 + DELTA_MIN_SERIE) and c_["entrega"] <= a and ";" not in c_["doc"]:
            cand_.append((1, q_ / -dif_ - 1, c_["entrega"], c_["doc"], q_, c_))
    if not cand_:
        return None, "sem_ato" if acima_ and -dif_ <= SEM_ATO_ATE * t_ else None
    q_c_, cur_ = min(cand_, key=lambda x: x[:4])[4:]
    return ta["q"] * max(0.0, 1 - q_c_ / t_), cur_


def marcas_fre_posterior(des_p, conf_p, sop, a, anc_all, docs, soc=None):
    """revisão do PR 117 (N4) e do PR 121 (B1, B2): marcas de prova e de confirmação posterior de uma linha (data de informação a).
    des_p: [(entrega, data da prova, doc_id, data_ref)] dos FRE desmentidos da companhia; conf_p: [(entrega, data da confirmação, doc_id)] dos confirmados depois;
    sop: (cortes ordenados, [doc_ids que só a principal tira em cada corte]) da companhia, ou None; anc_all: doc_ids que a seleção da âncora, com os FRE que só a principal tira,
    escolhe nas espécies da linha; docs: doc_ids das âncoras da linha. Prova posterior: o FRE é um dos que só a principal tira no último corte refeito até a
    (o registro do próprio corte não o tiraria) e a seleção com os FRE que só a principal tira o escolhe ("seria o documento usado"; o mesmo critério da seleção: 006211
    04/2016, FRE entregue depois de d e antes da informação). Confirmação posterior: a âncora é o próprio FRE confirmado depois."""
    so_ = set()
    if sop is not None:
        k_ = bisect.bisect_right(sop[0], a) - 1
        so_ = sop[1][k_] if k_ >= 0 else set()
    dp_ = [pv for (pb, pv, dd_, _fr) in des_p if pb <= a < pv and dd_ in so_ and dd_ in anc_all]
    dc_ = [cv for (pb, cv, dd_) in conf_p if pb <= a < cv and dd_ in docs]
    # marca do documento depois retificado (008672 08/2022): soc = (cortes ordenados, [{doc_id: data da informação posterior}]) dos FRE que o registro do corte
    # tira e a principal mantém; a linha cuja âncora é um deles usa informação posterior (a retificação da prova); data = a entrega da última versão da prova,
    # ou, sem retificação identificada, o primeiro corte seguinte em que o registro do corte já não tira o FRE
    mt_ = {}
    if soc is not None:
        k_ = bisect.bisect_right(soc[0], a) - 1
        mt_ = {d_: v_ for d_, v_ in (soc[1][k_] if k_ >= 0 else {}).items() if d_ in docs}
        # prova _r23: sem retificação identificada (a principal mantém o FRE por outro documento posterior: confirmação, fluxo, prova de outro FRE), a data é a do
        # primeiro corte seguinte em que o registro do corte já não tira o FRE (a informação estava conhecida até essa data); nenhum, fica vazia
        # revisão do PR 123 (B1): FRE confirmado depois leva a data exata da confirmação (a mesma de fre_data_confirmacao), não a do corte
        cf_ = {dd_: cv for (pb, cv, dd_) in conf_p if pb <= a < cv}
        for d_ in [d_ for d_, v_ in mt_.items() if v_ is None]:
            mt_[d_] = cf_.get(d_) or next((soc[0][j_] for j_ in range(k_ + 1, len(soc[0])) if d_ not in soc[1][j_]), None)
    dm_ = [v_ for v_ in mt_.values() if v_ is not None]
    return {"fre_desmentido_data_prova": max(dp_) if dp_ else None, "fre_desmentido_prova_posterior": bool(dp_),
            "fre_data_confirmacao": max(dc_) if dc_ else None, "fre_confirmacao_posterior": bool(dc_),
            "fre_data_informacao_posterior": max(dm_) if dm_ else None, "fre_mantido_por_informacao_posterior": bool(mt_)}

def calcular(E, emit=None, tes=None, contemporanea=None, usar_estados=True, so_a=None, gravar=True, tabelas=None):
    """corpo da etapa (v2.14, T4: reutilizado pelo teste de truncamento). emit/tes: documentos (None = tabelas desta rodada); contemporanea: critério (None = comum.CRITERIO);
    usar_estados: na contemporânea, lê os estados por intervalo do e02 (o teste de truncamento passa documentos de um único estado); so_a: só as requisições com essa data
    de informação; gravar: grava as tabelas da etapa. Devolve capitalizacao_documental."""
    if True:
        emp_m = E.ler_dado("empresa_meses")
        emit = E.ler_dado("acoes_docs_emitidas") if emit is None else emit
        tes = E.ler_dado("acoes_docs_tesouraria") if tes is None else tes
        tabelas = tabelas or {}                       # v2.15 (T4 ampliado): classes, fluxos e eventos truncados no corte
        cls = tabelas["cls"] if "cls" in tabelas else E.ler_dado("acoes_docs_classes")
        fl = (tabelas["fl"] if "fl" in tabelas else E.ler_dado("acoes_docs_fluxos")).filter(~pl.col("duplicata_de_bonificacao"))
        # eventos: a razão do desdobramento/grupamento/bonificação é divulgada no anúncio (B3, aviso aos acionistas/fato relevante no IPE) antes da data ex, e o PREÇO muda na data ex;
        # ignorar um evento anunciado misturaria preço depois do evento com quantidade antes dele (MGLU 8:1 em 08/2019). Por isso, para eventos, vale a data da divulgação contemporânea
        # (comprovado_ou_divulgado_em); para aumentos/reduções de capital vale só a publicação da quantidade (regra estrita).
        evc = (tabelas["evc"] if "evc" in tabelas else E.ler_dado("eventos_comprovacao")).select("evento_id", pl.col("comprovado_ou_divulgado_em").alias("comprovado_em"))
        comp = tabelas["comp"] if "comp" in tabelas else __import__("comum").eventos_da_quantidade(E.ler_dado("eventos_composicao"))
        conv = E.ler_dado("conversoes_classe")
        conv_c = E.ler_csv(__import__("comum").CONVERSOES_CURADAS, infer_schema_length=0).with_columns(pl.col("data_vigencia").str.to_date(), pl.col("k").cast(pl.Float64, strict=False)) \
            if __import__("comum").CONVERSOES_CURADAS.exists() else None
        acr = E.ler_dado("eventos_acrescimos_outro_papel")
        px = E.ler_dado("precos_classe")
        mc = E.ler_v2("mktcap_mensal", columns=["company_id", "ano_mes", "mktcap_total"])

        # --- estruturas por empresa (entidade das ações) ---
        def docs_por(df, extra):
            out = {}
            for r in df.iter_rows(named=True):
                out.setdefault((r["company_id"], r["especie"]), []).append(extra(r))
            for v in out.values():
                v.sort(key=lambda x: (x["ref"], x["pub"], str(x["doc_id"]), x.get("versao") or 0, x["q"] if x["q"] is not None else -1.0))
            return out
        import comum as _cm0
        CONTEMP = (_cm0.CRITERIO == "contemporanea") if contemporanea is None else contemporanea
        # v2.16 (D19): status de evidência das correções por regra; na variante só documentadas as inferidas não são aplicadas (salvo documento verificado por leitura)
        VERIF = _cm0.verificados_por_leitura(E)
        CONTEST = _cm0.contestados_por_leitura(E)          # v2.18 (D36): a leitura contradiz a regra -> a regra não se aplica ao documento
        # v2.17 (DECLARACOES_V2_17.md, D27): registro de tesourarias com incerteza conhecida (empresa, espécie, meses); (D25/D30) operações com documento que liga a emissão
        # à troca (lote v217 conferido por script)
        tes_inc = {}
        a27_ = _cm0.FONTES / "recuperacoes_v217" / "tesouraria" / "tesourarias_com_incerteza_v217.csv"
        # v2.18 (D38): registro atualizado (NTCO3 sai: tesouraria documentada pelo formulário CVM 358; LLIS e EALT ficam, com o motivo da coleta)
        if (_cm0.FONTES / "recuperacoes_v218" / "tesouraria" / "tesourarias_com_incerteza_v218.csv").exists():
            a27_ = _cm0.FONTES / "recuperacoes_v218" / "tesouraria" / "tesourarias_com_incerteza_v218.csv"
        if a27_.exists():
            for r_ in E.ler_csv(a27_, infer_schema_length=0).iter_rows(named=True):
                tes_inc.setdefault((r_["company_id"], r_["especie"]), []).append((r_["mes_inicio"], r_["mes_fim"], r_["caso"]))
        L25 = _cm0.FONTES / "recuperacoes_v217" / "cestas"
        conf25 = set(E.ler_csv(L25 / "conferencia_trechos_v217.csv", infer_schema_length=0).filter(pl.col("conferencia") == "conferido")["caso"].to_list()) \
            if (L25 / "conferencia_trechos_v217.csv").exists() else set()
        evid25 = {(r_["company_id"], date.fromisoformat(r_["primeiro_pregao_novo"])) for r_ in E.ler_csv(L25 / "evidencias_operacao_v217.csv", infer_schema_length=0).iter_rows(named=True)
                  if r_["caso"] in conf25} if (L25 / "evidencias_operacao_v217.csv").exists() else set()
        SO_DOC = _cm0.SO_DOCUMENTADAS and contemporanea is None
        emit_d = docs_por(emit, lambda r: {"doc_id": r["doc_id"], "versao": r["versao"], "tipo": r["tipo_doc"], "ref": r["data_ref_efetiva"], "ref_doc": r["data_ref"], "base": r["base_do_documento"], "pub": r["utilizavel_desde"], "pub_versao": r["data_pub"], "q": r["emitidas"],
                                           "estado": r["estado_emitidas"], "descartado": r["descartado_por_inconsistencia"], "evid_excl": r["evidencia_exclusao"], "escala": r["escala_corrigida_x1000"], "escala_ev": r["escala_evidencia"],
                                           "uso_post": r["uso_de_versao_posterior_possivel"], "versao_gt1": r["versao_maior_que_1"],
                                           # v2.22 (D60): fonte comprobatória do uso antes da publicação da versão
                                           "corrob_doc": r.get("corroboracao_doc_id"), "corrob_pub": r.get("corroboracao_publicacao"),
                                           "livrado": r.get("livrado_do_documento"), "livrado_leitura": r.get("livrado_para_leitura")})
        tes_d = docs_por(tes, lambda r: {"doc_id": r["doc_id"], "versao": r["versao"], "tipo": r["tipo_doc"], "ref": r["data_ref_efetiva"], "ref_sel": r["data_ref"], "ref_doc": r["data_ref"], "pub": r["utilizavel_desde"], "pub_versao": r["data_pub"], "q": r["tesouraria"], "estado": r.get("estado_tesouraria"),
                                         "base": r["base_tesouraria"], "descartado": False, "corrob_doc": r.get("corroboracao_doc_id"), "corrob_pub": r.get("corroboracao_publicacao")})
        emit_rec = emit_d                     # reconciliação entre documentos consecutivos: estado final (diagnóstico)
        # fase E, E5i/E5j (TESOURARIA_POSICAO_MAIS_RECENTE): posições de tesouraria do FRE para leitura (e02), com a data desde a qual a causa é conhecida
        LEIT_T = {}
        IND_E5Z = (_cm0.TESOURARIA_ESCALA_PELOS_VIZINHOS or _cm0.TESOURARIA_NEGATIVA_PELO_MODULO or _cm0.TESOURARIA_ESPECIE_DO_FRE_OU_ANTERIOR
                   or _cm0.TESOURARIA_ACIMA_DE_10PCT_CONFIRMADA)
        if _cm0.TESOURARIA_POSICAO_MAIS_RECENTE:
            for r_ in E.ler_dado("acoes_docs_tesouraria_fre_para_leitura").filter(pl.col("causa_leitura") != "tesouraria_em_especie_sem_acoes").iter_rows(named=True):
                k_ = (r_["company_id"], r_["especie"], str(r_["doc_id"]), r_["data_ref"])
                if k_ not in LEIT_T or r_["leitura_desde"] < LEIT_T[k_][0]:
                    LEIT_T[k_] = (r_["leitura_desde"], r_["causa_leitura"])
        SEM_DATA_T = set()                    # E5n: posições do RAD sem data no XML (exercício em curso), do e02
        if _cm0.TESOURARIA_POSICAO_MAIS_RECENTE:
            SEM_DATA_T = {(r_["company_id"], r_["especie"], str(r_["doc_id"]), r_["data_ref"]) for r_ in E.ler_dado("acoes_docs_tesouraria_fre_sem_data").iter_rows(named=True)}
        LEIT_DOC = {}                         # documento e data com alguma espécie para leitura (E5m: a outra espécie do mesmo documento também troca pelo ITR/DFP da data)
        CONTRA_ = "fre_contraditorio_entre_versoes"   # cartão do pesquisador de 20/12/2026 03:23 UTC (Q1 da revisão do PR 114): fora também antes da entrega da versão que contradiz
        for (c_, e_, d_, r_), (ld_, ca_) in LEIT_T.items():
            if ca_ != "mesmo_saldo_na_outra_especie":
                v_ = LEIT_DOC.get((c_, d_, r_))
                LEIT_DOC[(c_, d_, r_)] = (min(ld_, v_[0]) if v_ else ld_, bool(v_ and v_[1]) or ca_ == CONTRA_)
        # revisão do PR 117 (A3, cartão de 20/12/2026 14:00 UTC, "Fora também antes, com a data"; N2): linhas com FRE desmentido já entregue e prova ainda não
        # entregue levam a data da prova e a marca de prova posterior; FRE que repete número já desmentido e é confirmado depois leva a marca de confirmação posterior
        DES_P, CONF_P, SOP, SOC = {}, {}, {}, {}
        if CONTEMP and _cm0.FRE_DESMENTIDO_PELO_SEGUINTE:
            for r_ in E.ler_dado("acoes_docs_fre_desmentido").iter_rows(named=True):
                if r_.get("data_pub") is not None and r_.get("data_prova") is not None and r_["data_pub"] < r_["data_prova"]:
                    DES_P.setdefault(r_["company_id"], []).append((r_["data_pub"], r_["data_prova"], str(r_["doc_id"]), r_.get("data_ref")))
            # N4: FRE que só o registro da principal tira, por companhia, no último corte em que a cadeia da companhia foi refeita
            for r_ in E.ler_dado("acoes_docs_fre_desmentido_so_pela_principal").iter_rows(named=True):
                h_ = SOP.setdefault(r_["company_id"], {})
                h_.setdefault(r_["corte"], set())
                if r_["doc_id"] is not None:
                    h_[r_["corte"]].add(r_["doc_id"])
            SOP = {c_: (sorted(h_), [h_[k_] for k_ in sorted(h_)]) for c_, h_ in SOP.items()}
            # FRE que o registro do corte tira e a principal mantém (documento depois retificado), por companhia e corte
            for r_ in E.ler_dado("acoes_docs_fre_mantido_so_pela_principal").iter_rows(named=True):
                h_ = SOC.setdefault(r_["company_id"], {})
                h_.setdefault(r_["corte"], {})
                if r_["doc_id"] is not None:
                    h_[r_["corte"]][r_["doc_id"]] = r_["data_informacao_posterior"]
            SOC = {c_: (sorted(h_), [h_[k_] for k_ in sorted(h_)]) for c_, h_ in SOC.items()}
            for r_ in E.ler_dado("acoes_docs_fre_confirmado_depois").iter_rows(named=True):
                if r_.get("data_pub") is not None and r_.get("data_confirmacao") is not None:
                    CONF_P.setdefault(r_["company_id"], []).append((r_["data_pub"], r_["data_confirmacao"], str(r_["doc_id"])))
        # revisão do PR 128 (M1): versões do FRE do RAD tiradas pela DISTRIBUICAO_NO_RAD com o balanço que confirma a distribuição entregue depois do FRE; entre as
        # duas entregas a versão fica fora (registro da principal, como no FRE desmentido: "Fora também antes, com a data") e a linha que a usaria leva a data da prova
        DESC_P, DESC_T = {}, {}                         # marketdata: descartes curados, {(companhia, espécie): {doc_id: data da prova}}; DESC_T, só a tesouraria
        if CONTEMP and _cm0.DESCARTES_CURADOS is not None:
            for r_ in E.ler_csv(_cm0.DESCARTES_CURADOS, infer_schema_length=0).iter_rows(named=True):
                (DESC_P if "emitidas" in r_["campos"] else DESC_T).setdefault((r_["company_id"], r_["especie"]), {})[r_["doc_id"]] = date.fromisoformat(r_["evidencia_disponivel_desde"])
        LEIT_P = {}                                     # marketdata: leituras corrigidas, {(companhia, espécie, doc_id): data da prova}
        if CONTEMP and _cm0.LEITURAS_CURADAS is not None:
            for r_ in E.ler_csv(_cm0.LEITURAS_CURADAS, infer_schema_length=0).iter_rows(named=True):
                LEIT_P[(r_["company_id"], r_["especie"], r_["doc_id"])] = date.fromisoformat(r_["evidencia_disponivel_desde"])
        QUANT_D = {}                                    # marketdata: "quantidades_curadas", {companhia: [(mudança possível desde, referência, entrega, total escrito)]}
        if CONTEMP and _cm0.QUANTIDADES_CURADAS is not None:
            tot_d = {}
            for r_ in E.ler_csv(_cm0.QUANTIDADES_CURADAS, infer_schema_length=0).iter_rows(named=True):
                if r_["mudanca_possivel_desde"]:
                    k_ = (r_["company_id"], *(date.fromisoformat(r_[c_]) for c_ in ("mudanca_possivel_desde", "data_ref", "data_pub")))
                    tot_d[k_] = tot_d.get(k_, 0.0) + float(r_["emitidas"])
            for k_, t_ in tot_d.items():
                QUANT_D.setdefault(k_[0], []).append((*k_[1:], t_))
        DIST_P = {}
        if CONTEMP and _cm0.DISTRIBUICAO_NO_RAD:
            for r_ in E.ler_dado("acoes_docs_fre_rad_distribuicao").iter_rows(named=True):
                if r_["data_prova"] is None or r_["data_pub"] >= r_["data_prova"]:
                    continue
                for e_ in ("ON", "PN"):
                    if r_[e_] is not None:
                        DIST_P.setdefault(r_["company_id"], {}).setdefault(e_, []).append(
                            {"doc_id": r_["doc_id"], "versao": r_["versao"], "tipo": "FRE", "ref": r_["data_pub"], "ref_doc": r_["data_pub"], "pub": r_["data_pub"], "q": r_[e_],
                             "descartado": False, "_prova": r_["data_prova"]})
        if CONTEMP and usar_estados:
            # v2.14 (T1): seleção da âncora pelos estados contemporâneos (acoes_docs_*_temporal, e02); a versão armazenada só vale desde a própria entrega
            st_e = E.ler_dado("acoes_docs_emitidas_temporal").with_columns((pl.col("versao") > 1).alias("versao_maior_que_1"))
            # a data do quadro 17.1 só está em acoes_docs_emitidas (chave ANCORA_COM_QUADRO_ANTERIOR)
            AUT_17_1 = {}
            if _cm0.ANCORA_COM_QUADRO_ANTERIOR or _cm0.QUANTIDADE_DESMENTIDA_DEPOIS:
                AUT_17_1 = {(c_, e_, str(i_), v_): au_ for (c_, e_, i_, v_, au_) in E.ler_dado("acoes_docs_emitidas").filter(pl.col("tipo_doc") == "FRE")
                            .select("company_id", "especie", "doc_id", "versao", "data_autorizacao_17_1").drop_nulls("data_autorizacao_17_1").iter_rows()}
            emit_d = docs_por(st_e, lambda r: {"doc_id": r["doc_id"], "versao": r["versao"], "tipo": r["tipo_doc"], "ref": r["data_ref_efetiva"], "ref_doc": r["data_ref"], "base": r["base_do_documento"],
                                               "pub": r["data_pub"], "pub_versao": r["data_pub"], "q": r["emitidas"], "estado": r["estado_emitidas"], "descartado": r["descartado_por_inconsistencia"],
                                               "evid_excl": r["evidencia_exclusao"], "escala": r["escala_corrigida_x1000"], "escala_ev": r["escala_evidencia"], "uso_post": False,
                                               "aut_17_1": AUT_17_1.get((r["company_id"], r["especie"], str(r["doc_id"]), r["versao"])),
                                               "versao_gt1": r["versao_maior_que_1"], "estado_desde": r["estado_desde"], "estado_ate": r["estado_ate"],
                                               "livrado": r.get("livrado_do_documento"), "livrado_leitura": r.get("livrado_para_leitura")})
            st_t = E.ler_dado("acoes_docs_tesouraria_temporal")
            tes_d = docs_por(st_t, lambda r: {"doc_id": r["doc_id"], "versao": r["versao"], "tipo": r["tipo_doc"], "ref": r["data_ref_efetiva"], "ref_sel": r["data_ref"], "ref_doc": r["data_ref"],
                                              "pub": r["data_pub"], "pub_versao": r["data_pub"], "q": r["tesouraria"], "base": r["base_tesouraria"], "descartado": False,
                                              "estado": r.get("estado_tesouraria"), "estado_desde": r["estado_desde"], "estado_ate": r["estado_ate"]})
        # v2.18 (DECLARACOES_V2_18.md, D38): tesouraria da própria companhia pelo formulário mensal da Instrução CVM 358 (posição individual; saldo final do mês; publicação =
        # entrega), lote v218 conferido por script. Entra na lista de documentos de tesouraria em todas as execuções; a escolha da âncora segue a regra existente.
        L38 = _cm0.FONTES / "recuperacoes_v218" / "tesouraria"
        if (L38 / "tesouraria_documental_v218.csv").exists() and (L38 / "conferencia_trechos_v218.csv").exists():
            ok38 = set(E.ler_csv(L38 / "conferencia_trechos_v218.csv", infer_schema_length=0).filter(pl.col("conferencia") == "conferido")["caso"].to_list())
            for r_ in E.ler_csv(L38 / "tesouraria_documental_v218.csv", infer_schema_length=0).iter_rows(named=True):
                if r_["caso"] not in ok38:
                    continue
                rf_, pb_ = date.fromisoformat(r_["data_ref"]), date.fromisoformat(r_["data_pub"])
                tes_d.setdefault((r_["company_id"], r_["especie"]), []).append({"doc_id": r_["doc_id"], "versao": 1, "tipo": "CURADO_IPE_358", "ref": rf_, "ref_sel": rf_, "ref_doc": rf_,
                                                                               "pub": pb_, "pub_versao": pb_, "q": float(r_["tesouraria"]), "base": "sem_evento_no_intervalo",
                                                                               "descartado": False})
            for v_ in tes_d.values():
                v_.sort(key=lambda x: (x["ref"], x["pub"], str(x["doc_id"]), x.get("versao") or 0, x["q"] if x["q"] is not None else -1.0))
        # v2.18 (D36): tesouraria VIGENTE lida no documento contestado (FRE com o saldo de tesouraria de exercício encerrado, já cancelado) substitui a do próprio documento
        for (c_, d_, rg_, e_), t_ in CONTEST.items():
            if rg_ == "D14" and t_ is not None:
                for x in tes_d.get((c_, e_), []):
                    if str(x["doc_id"]) == d_:
                        x["q"], x["base_lida_v218"] = t_, True
        eventos, fluxos, conversoes, acresc, clsd = {}, {}, {}, {}, {}
        prov = {r["evento_id"]: r["comprovado_em"] for r in evc.iter_rows(named=True)}
        for r in comp.iter_rows(named=True):
            ids = r["evento_ids"] if isinstance(r["evento_ids"], list) else [x for x in __import__("re").split(r"[;,|+ ]+", r["evento_ids"] or "") if x]
            pv = [prov.get(i) for i in ids]
            pv_ = None if (not pv or any(x is None for x in pv)) else max(pv)      # evento composto: comprovado quando TODOS os componentes estão
            eventos.setdefault(r["company_id"], []).append((r["data_ex"], r["classe"], r["razao_composta"], pv_))
        # v2.4: documento contemporâneo (IPE: ata, aviso, fato relevante, anúncio) que informa a MESMA quantidade do FRE (1%) comprova o aumento desde a sua entrega
        # (fontes/fluxos_v24/fluxos_curados_v24.csv, trecho literal e sha256 por linha); 'nao'/'parcial'/'NAO_LOCALIZADO' ficam só como evidência
        import comum as _cm
        arq_fc = _cm.FONTES / "fluxos_v24" / "fluxos_curados_v24.csv"
        doc_ok = {}
        if arq_fc.exists():
            fc = E.ler_csv(arq_fc, infer_schema_length=0)
            for r in fc.iter_rows(named=True):
                if (r.get("confere_com_fre") or "").strip().lower() == "sim" and r.get("documento_data_entrega"):
                    try:
                        # v2.19 (D43): a prova guarda a quantidade conferida (delta do FRE) e só vale para o fluxo com essa quantidade
                        doc_ok.setdefault((r["company_id"], r["especie"], date.fromisoformat(r["data_fluxo"][:10])), []).append(
                            (date.fromisoformat(r["documento_data_entrega"][:10]), float(r["delta_fre"]) if r.get("delta_fre") else None))
                    except ValueError:
                        pass
        # marketdata ("fluxos_curados" na configuração): documentos da época lidos para os aumentos que só um FRE posterior registra. efeito "confere": prova desde a
        # entrega, e o fluxo vale na homologação (fluxos_na_homologacao); "substitui": o FRE pôs o máximo ou o total depois do aumento, e vale a quantidade do documento
        homol, homol_total, fc_sub, fc_nao, NAO_HOUVE, fc_hom, homol_base, INC_CURADA, SUC_CURADA, fc_ato = {}, {}, [], {}, {}, {}, {}, {}, {}, {}
        if _cm.FLUXOS_CURADOS is not None:
            for r in E.ler_csv(_cm.FLUXOS_CURADOS, infer_schema_length=0).iter_rows(named=True):
                ch_, ent_ = (r["company_id"], r["especie"], date.fromisoformat(r["data_fluxo"])), date.fromisoformat(r["documento_data_entrega"])
                if r["efeito"] == "incorporacao":           # ações que a incorporadora de fato emitiu, no primeiro pregão delas: vale no lugar do limite k x circulação
                    INC_CURADA[ch_] = (float(r["quantidade_documento_especie"]), ent_)
                    continue
                if r["efeito"] == "sucessao":               # total da ata da sucessora que aprova a troca, no primeiro pregão dela
                    SUC_CURADA[ch_] = (float(r["quantidade_documento_especie"]), ent_, r["numProtocolo"])
                    continue
                if r["efeito"] != "nao_ocorreu":
                    fc_hom.setdefault(ch_[:2], []).append((ch_[2], ent_, float(r["quantidade_documento_especie"])))
                if r["efeito"] == "confere":
                    doc_ok.setdefault(ch_, []).append((ent_, float(r["delta_fre"])))
                    fc_ato.setdefault(ch_, []).append((ent_, float(r["delta_fre"])))
                    # "data_das_acoes" (cartão de 13/12/2026, "Contar desde a entrega"): primeiro pregão das ações novas escrito no documento, ou a liquidação; sem ela, a do documento
                    homol.setdefault(ch_[0], {})[ch_[1:]] = date.fromisoformat(r["data_das_acoes"]) if r.get("data_das_acoes") else ent_
                    if r.get("data_das_acoes"):
                        homol_base.setdefault(ch_[0], set()).add(ch_[1:])
                    if r.get("total_depois_especie"):
                        homol_total[ch_] = float(r["total_depois_especie"])
                elif r["efeito"] == "nao_ocorreu":          # o documento prova que o FRE registrou ação que não foi emitida nem cancelada: o movimento sai em toda data
                    fc_nao.setdefault(ch_, []).append((float(r["delta_fre"]), ent_))
                else:
                    fc_sub.append((*ch_, float(r["quantidade_documento_especie"]), ent_, date.fromisoformat(r["data_das_acoes"]) if r.get("data_das_acoes") else max(ch_[2], ent_)))
        # marketdata ("cancelamentos_curados" na configuração; fase E, E5ad): atos e FRE lidos que provam o cancelamento de ações em tesouraria seguido de recompra
        CANCELADOS, CANCELADOS_USO = {}, {}
        if _cm.TESOURARIA_SEM_O_CANCELADO:
            for r in E.ler_csv(_cm.CANCELAMENTOS_CURADOS, infer_schema_length=0).iter_rows(named=True):
                CANCELADOS.setdefault((r["company_id"], r["especie"]), []).append({"ref": date.fromisoformat(r["ref_tesouraria"]), "q": float(r["quantidade_cancelada"]),
                                                                                   "doc": r["numProtocolo"], "entrega": date.fromisoformat(r["documento_data_entrega"]),
                                                                                   "ate": min((date.fromisoformat(x_) for x_ in (r["data_deliberacao"] or "").split(";") if x_), default=None)})
        if arq_fc.exists():
            # TLPP4 2011: o documento só traz o total após a incorporação; a quantidade anterior não consta de nenhum documento baixado -> conferência indireta, não usada como prova
            # (marketdata: a ata curada em "fluxos_curados", que traz o total por espécie, vale)
            doc_ok = {k: v for k, v in doc_ok.items() if not (k[0] == "BR_CVM_017671" and k[2] == date(2011, 4, 27)) or k in homol_total}

        def prova_doc(r_, q_):
            """v2.19 (D43): data do documento curado que confere com a quantidade q_ do fluxo (1%; também a quantidade informada no FRE); None se nenhum confere."""
            ds_ = [d_ for (d_, v_) in doc_ok.get((r_["company_id"], r_["especie"], r_["data"]), []) if v_ and q_ and (abs(q_ / v_ - 1) <= 0.01
                   or (r_.get("delta_informado") and abs(r_["delta_informado"] / v_ - 1) <= 0.01 and q_ == r_["delta"]))]
            return min(ds_) if ds_ else None
        # fluxos DOCUMENTADOS que substituem os do FRE (FRE com data ou quantidade erradas: GFSA3 2020, ONCO3 2022, CCPR3 2019), com documento e sha256 em fontes/fluxos_v24
        arq_fd = _cm.FONTES / "fluxos_v24" / "fluxos_documentados_v24.csv"
        substituir, documentados = set(), []
        # v2.15 (D15): fluxos documentados da v2.15 (trecho conferido por script), no mesmo esquema
        arq_fd15 = _cm.FONTES / "recuperacoes_v215" / "fluxos" / "fluxos_documentados_v215.csv"
        fd15 = None
        if arq_fd15.exists():
            ok15 = E.ler_csv(arq_fd15.parent / "conferencia_trechos_v215.csv", infer_schema_length=0).filter(pl.col("conferencia") == "conferido").select("caso")
            fd15 = E.ler_csv(arq_fd15, infer_schema_length=0).join(ok15, on="caso", how="inner").select("company_id", "especie", "data", "delta", "comprovado_em", "substitui_fluxos_fre_datas")
        if arq_fd.exists():
            fd = E.ler_csv(arq_fd, infer_schema_length=0)
            if fd15 is not None:
                fd = pl.concat([fd, fd15], how="diagonal_relaxed")
            for r in fd.iter_rows(named=True):
                for dsub in (r["substitui_fluxos_fre_datas"] or "").split(";"):
                    if dsub:
                        substituir.add((r["company_id"], r["especie"], date.fromisoformat(dsub)))
                documentados.append((r["company_id"], date.fromisoformat(r["data"]), r["especie"], float(r["delta"]), date.fromisoformat(r["comprovado_em"])))
        PROVA_NO_FRE = {}                          # chave ANCORA_COM_QUADRO_ANTERIOR: entrega do FRE que registra o fluxo já provado por ato da época
        if _cm0.ANCORA_COM_QUADRO_ANTERIOR:
            fre_ = {}
            for r in fl.iter_rows(named=True):
                if r["tipo_fluxo"] == "aumento" and r["publicado_em"] is not None:
                    fre_.setdefault((r["company_id"], r["especie"]), []).append((r["data"], r["publicado_em"]))
            for (cid_, dt_, esp_, dl_, pv_) in documentados:
                PROVA_NO_FRE[(cid_, esp_, dt_, dl_)] = min((p_ for (t_, p_) in fre_.get((cid_, esp_), []) if abs((t_ - dt_).days) <= 60), default=None)
        DOC_FLUXO = {}
        if _cm0.FLUXOS_CURADOS is not None:
            for (cid_, dt_, esp_, dl_, _pv) in documentados:
                DOC_FLUXO.setdefault((cid_, esp_), []).append((dt_, dl_))
        for (cid_, esp_, dt_, q_, ent_, das_) in fc_sub:
            substituir.add((cid_, esp_, dt_))
            documentados.append((cid_, das_, esp_, q_, ent_))
        for (cid_, dt_, esp_, dl_, pv_) in documentados:
            fluxos.setdefault(cid_, []).append((dt_, esp_, dl_, pv_))
        for r in fl.iter_rows(named=True):
            if (r["company_id"], r["especie"], r["data"]) in substituir and r["tipo_fluxo"] == "aumento":
                continue
            if r["tipo_fluxo"] == "aumento" and aumento_ja_documentado(r["data"], r["delta"], DOC_FLUXO.get((r["company_id"], r["especie"]), ())):
                print("aumento do FRE já em fluxos_documentados, contado uma vez:", r["company_id"], r["especie"], r["data"], r["delta"], r["doc_id"])
                continue
            if r["tipo_fluxo"] == "aumento" and aumento_repetido_na_homologacao(r["data"], r["delta"], fc_hom.get((r["company_id"], r["especie"]), ())):
                print("aumento repetido na data da homologação, contado uma vez:", r["company_id"], r["especie"], r["data"], r["delta"], r["doc_id"])
                continue
            so_o_da_data = (lambda q_, r_=r: aumento_sem_os_da_mesma_homologacao(r_["data"], q_, fc_hom.get((r_["company_id"], r_["especie"]), ())) if r_["tipo_fluxo"] == "aumento" else q_)
            if so_o_da_data(r["delta"]) != r["delta"]:
                print("aumento somado no FRE a outro da mesma homologação, contado só o da data:", r["company_id"], r["especie"], r["data"], r["delta"], "->", so_o_da_data(r["delta"]), r["doc_id"])
                r = {**r, "delta": so_o_da_data(r["delta"])}
            pn_ = fluxo_nao_ocorreu(r["delta"], fc_nao.get((r["company_id"], r["especie"], r["data"]), ()))
            if pn_ is not None:
                NAO_HOUVE.setdefault(r["company_id"], set()).add((r["data"], r["especie"], pn_))
                continue
            # v2.19 (D43): aumento informado por FRE conflitantes. Contemporânea: em cada data vale o número mais recente já disponível (primeiro FRE, documento curado
            # que confere, último FRE) -> fluxo inicial + ajustes na data do aumento; principal: o número escolhido no e02 (com a prova curada se conferir)
            if CONTEMP and r.get("conflito_entre_fre") and r["tipo_fluxo"] == "aumento" and r.get("delta_primeiro_fre") is not None:
                # v2.21 (DECLARACOES_V2_21.md, D57): a sequência completa das entregas (A->B->A volta a A na entrega do último FRE), não só o primeiro e o último candidato
                seq_ = [(date.fromisoformat(s_.split("@")[0]), float(s_.split("@")[1])) for s_ in (r.get("sequencia_entregas_fre") or "").split(";") if s_] \
                    or [(r["entrega_primeiro_fre"], r["delta_primeiro_fre"]), (r["entrega_ultimo_fre"], r["delta_ultimo_fre"])]
                seq_ = [(d_, so_o_da_data(v_)) for (d_, v_) in seq_]
                seq_ += [(d_, v_) for (d_, v_) in doc_ok.get((r["company_id"], r["especie"], r["data"]), []) if v_ and any(abs(v_ / q_ - 1) <= 0.01 for (_d, q_) in seq_)]
                seq_ = sequencia_ate_o_ato(sorted((d_, v_) for (d_, v_) in seq_ if d_ is not None), fc_ato.get((r["company_id"], r["especie"], r["data"]), ()))
                ant_ = 0.0
                for (d_, v_) in seq_:
                    if abs(v_ - ant_) > 0.5:
                        fluxos.setdefault(r["company_id"], []).append((r["data"], r["especie"], v_ - ant_, d_))
                        ant_ = v_
                continue
            dd_ = prova_doc(r, r["delta"])
            if dd_ is not None and not r["delta_parece_total_apos"]:
                if dd_ < r["publicado_em"]:
                    PROVA_NO_FRE[(r["company_id"], r["especie"], r["data"], r["delta"])] = r["publicado_em"]
                fluxos.setdefault(r["company_id"], []).append((r["data"], r["especie"], r["delta"], min(dd_, r["publicado_em"])))
                continue
            if r["delta_parece_total_apos"] and CONTEMP:
                # v2.15 (contemporânea): até o documento da correção ser publicado só se conhece o delta INFORMADO no FRE; depois dele, o corrigido (ajuste como fluxo à parte)
                fluxos.setdefault(r["company_id"], []).append((r["data"], r["especie"], r["delta"], r["publicado_em"]))
                if r["delta_corrigido"] is not None and r["delta_corrigido_disponivel_em"] is not None:
                    pub_c = max(x for x in (r["publicado_em"], r["delta_corrigido_disponivel_em"]) if x is not None)
                    fluxos.setdefault(r["company_id"], []).append((r["data"], r["especie"], r["delta_corrigido"] - r["delta"], pub_c))
            elif r["delta_parece_total_apos"]:
                # delta informado como total após o aumento: usa o delta corrigido, comprovado só quando o documento usado na correção também está publicado
                pub = max(x for x in (r["publicado_em"], r["delta_corrigido_disponivel_em"]) if x is not None)
                fluxos.setdefault(r["company_id"], []).append((r["data"], r["especie"], r["delta_corrigido"], pub))
            else:
                fluxos.setdefault(r["company_id"], []).append((r["data"], r["especie"], r["delta"], r["publicado_em"]))
        # v2.18 (DECLARACOES_V2_18.md, D40): aumento de capital seguido de desdobramento/grupamento/bonificação antes do documento seguinte. O motor aplica o evento ao aumento
        # (aumento na base anterior ao evento). Quando SÓ a forma sem esse ajuste reconcilia com o documento seguinte (0,5%; um único fluxo entre os documentos, anterior a até
        # 200 dias do aumento e seguinte a até 200 dias do último evento — o mesmo recorte do teste Q7), a quantidade do aumento está na base POSTERIOR ao evento: o aumento fica na
        # sua data e na base anterior (delta / fator dos eventos entre o aumento e o documento seguinte), e o evento o leva à quantidade informada (a publicação não muda).
        # Usa o documento seguinte: só nas execuções retrospectivas com regras inferidas (não na contemporânea nem na sensibilidade só com documentadas).
        base_pos_fluxo = []
        # v2.19 (D45): na sensibilidade só documentadas, a D40 vale para o aumento cujo documento seguinte foi verificado por leitura (regra D40)
        if not CONTEMP:
            ev_sp = {}
            for cid_, lst_ in eventos.items():
                pn_ = [(x_[0], x_[1], x_[2]) for x_ in lst_ if x_[2] and MQ.especie_da_classe(x_[1]) == "PN"]
                saem_ = set(pn_) - set(MQ.atos_da_especie(pn_)) if _cm0.EVENTO_DE_CLASSE_UMA_VEZ else set()      # revisão do PR 138 (A2)
                for (dx_, cl_, rz_, _pv) in lst_:
                    if rz_ and (dx_, cl_, rz_) not in saem_:
                        ev_sp.setdefault((cid_, MQ.especie_da_classe(cl_)), {}).setdefault(dx_, []).append(rz_)
            ev_sp = {k_: sorted((d_, sum(v_) / len(v_)) for d_, v_ in d.items()) for k_, d in ev_sp.items()}
            for cid_, lst_ in list(fluxos.items()):
                novos_ = []
                for f_ in lst_:
                    (dt_, esp_, dl_, pv_) = f_
                    evs_ = ev_sp.get((cid_, esp_), [])
                    pos_ = [(d_, r_) for (d_, r_) in evs_ if dt_ < d_ <= dt_ + timedelta(days=400)]
                    docs_ = [x for x in emit_d.get((cid_, esp_), []) if not x["descartado"] and x["q"]]
                    ant_ = [x for x in docs_ if x["ref"] <= dt_]
                    dep_ = [x for x in docs_ if pos_ and x["ref"] >= max(d_ for d_, _ in pos_)]
                    if not dl_ or dl_ <= 0 or not pos_ or not ant_ or not dep_:
                        novos_.append(f_)
                        continue
                    r0_, r2_ = ant_[-1], dep_[0]
                    outros_ = [g_ for g_ in lst_ if g_[1] == esp_ and r0_["ref"] < g_[0] <= r2_["ref"]]
                    if (dt_ - r0_["ref"]).days > 200 or (r2_["ref"] - max(d_ for d_, _ in pos_)).days > 200 or len(outros_) != 1:
                        novos_.append(f_)
                        continue
                    fa_ = math.prod(r_ for (d_, r_) in evs_ if r0_["ref"] < d_ <= dt_)
                    fd_ = math.prod(r_ for (d_, r_) in evs_ if dt_ < d_ <= r2_["ref"])
                    e_mot = abs(math.log(r2_["q"] / ((r0_["q"] * fa_ + dl_) * fd_)))
                    e_ing = abs(math.log(r2_["q"] / (r0_["q"] * fa_ * fd_ + dl_)))
                    if e_ing <= 0.005 < e_mot and (not SO_DOC or (cid_, str(r2_["doc_id"]), "D40") in VERIF):
                        novos_.append((dt_, esp_, dl_ / fd_, pv_))
                        base_pos_fluxo.append({"company_id": cid_, "especie": esp_, "data_fluxo": dt_, "delta": dl_, "fator_eventos": fd_, "delta_base_anterior": dl_ / fd_,
                                               "doc_anterior": str(r0_["doc_id"]), "ref_anterior": r0_["ref"], "doc_seguinte": str(r2_["doc_id"]), "ref_seguinte": r2_["ref"],
                                               "erro_base_anterior": e_mot, "erro_base_posterior": e_ing})
                    else:
                        novos_.append(f_)
                fluxos[cid_] = novos_
        if gravar:
            E.gravar(pl.DataFrame(base_pos_fluxo, schema={"company_id": pl.String, "especie": pl.String, "data_fluxo": pl.Date, "delta": pl.Float64, "fator_eventos": pl.Float64,
                                                          "delta_base_anterior": pl.Float64, "doc_anterior": pl.String, "ref_anterior": pl.Date, "doc_seguinte": pl.String,
                                                          "ref_seguinte": pl.Date, "erro_base_anterior": pl.Float64, "erro_base_posterior": pl.Float64}),
                     "fluxos_base_posterior_ao_evento")
        convs = conv.select("company_id", "classe_origem", "classe_destino", "data_vigencia", "k", "situacao_razao")
        CONV_DESM = {}                                  # marketdata: {companhia: [(vigência, data da prova)]} das conversões desmentidas
        for r in convs.iter_rows(named=True):
            if _cm0.CONVERSAO_DESMENTIDA_PELO_BALANCO and r["situacao_razao"] != "razao_documentada" and r["data_vigencia"] is not None:
                eo_, ed_ = MQ.especie_da_classe(r["classe_origem"]), MQ.especie_da_classe(r["classe_destino"])
                fe_ = lambda d1, d2, c_=r["company_id"], e_=eo_: math.prod({dx_: rz_ for (dx_, cl_, rz_, _p) in eventos.get(c_, []) if rz_ and d1 < dx_ <= d2 and MQ.especie_da_classe(cl_) == e_}.values())
                pv_ = prova_contra_a_conversao(emit_d.get((r["company_id"], eo_), []), emit_d.get((r["company_id"], ed_), []), r["data_vigencia"], fe_) if eo_ != ed_ else None
                if pv_ is not None:
                    CONV_DESM.setdefault(r["company_id"], []).append((r["data_vigencia"], pv_))
                    continue
            if r["data_vigencia"] is not None and MQ.especie_da_classe(r["classe_origem"]) != MQ.especie_da_classe(r["classe_destino"]):
                conversoes.setdefault(r["company_id"], []).append((r["data_vigencia"], r["classe_origem"], r["classe_destino"], r["k"] if r["situacao_razao"] == "razao_documentada" else None, None, r["data_vigencia"]))
        sem_data_d2 = []
        if conv_c is not None:
            for r in conv_c.iter_rows(named=True):
                if CONTEMP and not r.get("comprovado_em"):
                    sem_data_d2.append((r["company_id"], r["classe_origem"], r["classe_destino"], r["data_vigencia"]))      # D2: sem data de disponibilidade documentada
                    continue
                qc = float(r["q_convertida"]) if r.get("q_convertida") else None
                pv = date.fromisoformat(r["comprovado_em"]) if r.get("comprovado_em") else r["data_vigencia"]
                conversoes.setdefault(r["company_id"], []).append((r["data_vigencia"], r["classe_origem"], r["classe_destino"], r["k"], qc, pv))
        for r in acr.iter_rows(named=True):
            cb = r["classe_beneficiada"]
            ce = None
            acresc.setdefault(r["company_id"], []).append((r["data_ex"], cb, r.get("classe_emitida"), r["q_novas_por_antiga"]))
        for (cid, doc, ver, pub), g in cls.group_by(["company_id", "doc_id", "versao", "data_pub"], maintain_order=True):
            clsd.setdefault(cid, []).append((pub, {r["classe"]: r["q"] for r in g.iter_rows(named=True)}))
        if _cm0.CONVERSAO_PARCIAL_DESFEITA and conv_c is not None:
            sem_ = conversoes_sem_classe(conv_c.select("company_id", "data_vigencia", "classe_origem", "classe_destino").rows(), clsd)
            assert not sem_, f"conversoes_curadas com classe que a companhia não tem na data: {sem_}"
        emps = {}

        MQ.Empresa.desfaz_conversao = _cm0.CONVERSAO_PARCIAL_DESFEITA  # revisão do PR 144 (A1): conversão parcial com quantidade e razão documentadas se desfaz para trás
        MQ.Empresa.evento_uma_vez = _cm0.EVENTO_DE_CLASSE_UMA_VEZ      # fase E, E5ah: o mesmo ato registrado em duas classes de PN, sem a divisão em classes, vale uma vez
        def empresa(cid):
            if cid not in emps:
                emps[cid] = MQ.Empresa(eventos.get(cid, []), fluxos.get(cid, []), conversoes.get(cid, []),
                                       [x for x in acresc.get(cid, []) if x[2] is not None], clsd.get(cid, []))
            return emps[cid]
        # preços por (empresa, ano_mes, classe)
        pxd = {}
        # v2.13 (MTIG3 2015): preço sem negócio recente que atravessa um evento da classe (data ex depois do último negócio e até d) é levado à base de d pela razão do evento
        # (a quantidade de d já está depois do evento); sem isso, quantidade pós-grupamento x preço pré-grupamento
        evd = {}
        for r in comp.select("company_id", "classe", "data_ex", "razao_composta").sort("company_id", "classe", "data_ex").iter_rows(named=True):
            evd.setdefault((r["company_id"], r["classe"]), []).append((r["data_ex"], r["razao_composta"]))
        if _cm0.PRECO_COM_EVENTO_DA_CLASSE_PN:
            negocios = {}
            for c_, k_, n_ in px.filter(pl.col("data_negocio").is_not_null()).select("company_id", "classe", "data_negocio").unique().iter_rows():
                negocios.setdefault((c_, k_), []).append(n_)
            evd, conf_ = eventos_do_preco(evd, negocios)
            print("eventos de PN com letras de razões diferentes, fora do preço da PN sem letra:", len(conf_), conf_)
        n_aj = 0
        for r in px.iter_rows(named=True):
            f_ = 1.0
            for dx, rz in evd.get((r["company_id"], r["classe"]), []):
                if r["data_negocio"] is not None and r["d"] is not None and r["data_negocio"] < dx <= r["d"] and rz:
                    f_ *= rz
            n_aj += int(f_ != 1.0)
            pxd[(r["company_id"], r["ano_mes"], r["classe"])] = (r["fechamento"] / f_ if r["fechamento"] is not None else None, r["dias_desde_ultimo_negocio"], r["ticker"])
        print("preços levados à base de d por evento depois do último negócio:", n_aj, "| critério:", _cm0.CRITERIO, "| D2 conversões curadas sem data (fora da contemporânea):", sem_data_d2)
        mcd = {(r["company_id"], r["ano_mes"]): r["mktcap_total"] for r in mc.iter_rows(named=True)}
        mcd_sem = None                                  # marketdata (E5aj): a série refeita pelo v2_08 com os eventos do razão; a da camada fica em mktcap_serie_sem_curados
        if _cm0.SERIE_DE_REFERENCIA_PELO_RAZAO:
            mcd_sem = mcd
            mcd = {(r["company_id"], r["ano_mes"]): r["mktcap_total"]
                   for r in E.ler(_cm0.V2_DADOS.parent / "referencia" / "mktcap_mensal.parquet", columns=["company_id", "ano_mes", "mktcap_total"]).iter_rows(named=True)}

        # --- reconciliação com totais publicados: projeção de cada documento até o documento seguinte ---
        def reconciliar():
          rec = []
          sai = {}
          for (ent, esp), docs in sorted(emit_rec.items(), key=lambda kv: 0 if kv[0][1] == "PN" else 1):   # PN primeiro: as saídas de conversão/acréscimo alimentam a ON
            em = empresa(ent)
            ok = [x for x in docs if not x["descartado"]]
            for i in range(len(ok) - 1):
                x, y = ok[i], ok[i + 1]
                if y["ref"] <= x["ref"]:
                    continue
                transf = {}
                if esp == "ON":
                    transf = sai.get((ent, x["doc_id"], y["doc_id"]), {})
                st, info = MQ.projetar(em, esp, x["q"], x["ref"], y["ref"], date(2100, 1, 1), "emit", transf)
                if esp == "PN":
                    sai[(ent, x["doc_id"], y["doc_id"])] = {(t, tp, cd): q for (t, tp, cd, q) in info["saidas"] if q is not None}
                qp = sum(st.values())
                lr = math.log(y["q"] / qp) if qp > 0 and y["q"] > 0 and not info["indeterminado"] else None
                cat = categoria_rec(x["q"], y["q"], qp, info["indeterminado"])
                rec.append({"company_id": ent, "especie": esp, "doc_origem": x["doc_id"], "doc_destino": y["doc_id"], "ref_origem": x["ref"], "ref_destino": y["ref"], "tipo_destino": y["tipo"],
                            "q_origem": x["q"], "q_destino_publicado": y["q"], "q_projetado": qp, "ln_publicado_sobre_projetado": lr, "n_eventos": info["n_eventos"], "n_fluxos": info["n_fluxos"],
                            "n_conversoes": info["n_conversoes"], "indeterminado": info["indeterminado"], "versao_destino": y["versao"], "base_destino": y["base"],
                            "dif_unidades": (y["q"] - qp) if not info["indeterminado"] else None, "tolerancia_unidades": max(TOL_ABS_REC, TOL_REL_REC * max(abs(y["q"]), abs(qp))), "categoria": cat,
                            "pub_destino": y["pub"]})
          return rec
        rec = reconciliar()
        # v2.15 (PLANO_V2_15.md, item 3; D14, achado BLAU3 2026): capa informada LÍQUIDA de tesouraria. A quantidade do documento + a tesouraria do MESMO documento reconcilia com o
        # documento anterior projetado (|ln| < 0,05%) e a quantidade sozinha não (|ln| > 0,2%) -> a emitida é quantidade + tesouraria (a tesouraria continua a do documento).
        # Prova: o documento anterior (publicado antes) e o próprio documento; sem exceção por empresa.
        tes_doc = {(r["company_id"], r["especie"], r["doc_id"], r["versao"]): r["tesouraria"] for r in tes.select("company_id", "especie", "doc_id", "versao", "tesouraria").iter_rows(named=True)
                   if r["tesouraria"] is not None and r["tesouraria"] > 0}
        # v2.15 (D16, achados FESA4/RAPT4/EALT4): espécies TROCADAS no documento. Sequência dos documentos não descartados com as duas espécies (referência efetiva, entrega),
        # fração de ON s = ON/(ON+PN). Em cada trecho máximo em que todos os documentos têm a fração s0 ou a inversa 1 - s0 (< 0,1%; |s0 - 0,5| > 0,5%), a fração da MAIORIA
        # é a correta e os documentos da minoria têm as espécies trocadas (empate: nada muda). A comparação com um só vizinho trocava em cadeia documentos corretos.
        # v2.15: D14 e D16 só na principal. Na contemporânea a decisão exigiria a sequência de documentos válida em cada data (os estados por intervalo); a sequência final
        # (com descartes decididos por documentos posteriores) e a truncada no corte divergiam (T4, BR_CVM_019992 nov/2021). A contemporânea fica com as quantidades publicadas.
        troca = {}
        for (ent_, esp_), lst_ in ([] if CONTEMP else list(emit_rec.items())):
            if esp_ != "ON" or (ent_, "PN") not in emit_rec:
                continue
            pn_ = {(x["doc_id"], x["versao"]): x for x in emit_rec[(ent_, "PN")] if not x["descartado"]}
            seq = [(x, pn_[(x["doc_id"], x["versao"])]) for x in lst_ if not x["descartado"] and (x["doc_id"], x["versao"]) in pn_ and x["q"] and pn_[(x["doc_id"], x["versao"])]["q"]
                   and x["q"] > 0 and pn_[(x["doc_id"], x["versao"])]["q"] > 0]
            fr0 = [o_["q"] / (o_["q"] + p_["q"]) for o_, p_ in seq]
            i_ = 0
            while i_ < len(seq):
                s0 = fr0[i_]
                j_ = i_ + 1
                while j_ < len(seq) and (abs(fr0[j_] - s0) < 0.001 or abs(fr0[j_] - (1 - s0)) < 0.001):
                    j_ += 1
                if abs(s0 - 0.5) > 0.005:
                    a_ = [k for k in range(i_, j_) if abs(fr0[k] - s0) < 0.001]
                    b_ = [k for k in range(i_, j_) if abs(fr0[k] - s0) >= 0.001]
                    if a_ and b_ and len(a_) != len(b_):
                        for k in (b_ if len(a_) > len(b_) else a_):
                            o_, p_ = seq[k]
                            troca[(ent_, o_["doc_id"], o_["versao"])] = (o_["q"], p_["q"], f"maioria_{max(len(a_), len(b_))}_de_{j_ - i_}", seq[i_][0]["doc_id"])
                i_ = j_
        troca_n = {k_: v_ for k_, v_ in troca.items() if not SO_DOC or (k_[0], str(k_[1]), "D16") in VERIF}
        if troca_n != troca:
            print("v2.16 D19: D16 não aplicada (inferida) na variante só documentadas:", len(troca) - len(troca_n))
        troca = troca_n
        if troca:
            for dd_ in {id(emit_rec): emit_rec, id(emit_d): emit_d}.values():
                for (ent_, esp_), lst_ in dd_.items():
                    for x in lst_:
                        w_ = troca.get((ent_, x["doc_id"], x["versao"]))
                        if w_ is not None and not x.get("especies_trocadas"):
                            x["q"] = w_[1] if esp_ == "ON" else w_[0]
                            x["especies_trocadas"] = True
            rec = reconciliar()
        # D14, detecção repetida depois de cada correção (documentos líquidos alternados com brutos: FRAS3). Exclusão: o documento SEGUINTE mantém a quantidade líquida e a sua
        # própria tesouraria caiu abaixo da metade -> cancelamento real das ações em tesouraria, não capa líquida.
        liq, nao_liq = {}, {}
        pub_doc = {(ent_, esp_, x["doc_id"], x["versao"]): x["pub"] for (ent_, esp_), lst_ in emit_rec.items() for x in lst_}
        pub_doc1 = {(k_[0], k_[1], k_[2]): v_ for k_, v_ in pub_doc.items()}
        seg_ = {}
        for (ent_, esp_), lst_ in emit_rec.items():
            ok_ = [x for x in lst_ if not x["descartado"]]
            for a_, b_ in zip(ok_, ok_[1:]):
                seg_[(ent_, esp_, a_["doc_id"], a_["versao"])] = b_
        for _it in range(0 if CONTEMP else 6):
            novos = 0
            for r in rec:
                k_ = (r["company_id"], r["especie"], r["doc_destino"], r["versao_destino"])
                if k_ in liq or k_ in nao_liq or r["indeterminado"] or not r["q_projetado"] or r["q_projetado"] <= 0 or not r["q_destino_publicado"] or r["q_destino_publicado"] <= 0:
                    continue
                t_ = tes_doc.get(k_)
                if CONTEMP and (pub_doc1.get((k_[0], k_[1], r["doc_origem"])) or date(2100, 1, 1)) > (pub_doc.get(k_) or date(1900, 1, 1)):
                    continue                                   # contemporânea: o documento anterior precisa estar publicado até a entrega deste
                if SO_DOC and (k_[0], str(k_[2]), "D14") not in VERIF:
                    continue                                   # v2.16 (D19): D14 inferida não se aplica na variante só documentadas
                if (k_[0], str(k_[2]), "D14", k_[1]) in CONTEST:
                    continue                                   # v2.18 (D36): leitura do documento contradiz a capa líquida
                if t_ and abs(math.log((r["q_destino_publicado"] + t_) / r["q_projetado"])) < 0.0005 and abs(math.log(r["q_destino_publicado"] / r["q_projetado"])) > 0.002:
                    nx_ = seg_.get(k_)
                    t_nx = tes_doc.get((k_[0], k_[1], nx_["doc_id"], nx_["versao"]), 0.0) if nx_ else None
                    if not CONTEMP and nx_ and nx_["q"] and abs(math.log(nx_["q"] / r["q_destino_publicado"])) < 0.0005 and t_nx < 0.5 * t_:   # documento seguinte: só na principal
                        nao_liq[k_] = True
                        continue
                    liq[k_] = (t_, r["q_destino_publicado"], r["q_projetado"], r["doc_origem"])
                    novos += 1
            if not novos:
                break
            for dd_ in {id(emit_rec): emit_rec, id(emit_d): emit_d}.values():
                for (ent_, esp_), lst_ in dd_.items():
                    for x in lst_:
                        v_ = liq.get((ent_, esp_, x["doc_id"], x["versao"]))
                        if v_ is not None and not x.get("capa_liquida"):
                            x["q"] = x["q"] + v_[0]
                            x["capa_liquida"] = True
            rec = reconciliar()
        print("v2.15 D14: reduções confirmadas pelo documento seguinte (cancelamento real, não corrigidas):", len(nao_liq))
        if gravar:
            E.gravar(pl.DataFrame([{"company_id": k[0], "doc_id": k[1], "versao": k[2], "emitidas_ON_no_documento": v[0], "emitidas_PN_no_documento": v[1], "regra": v[2],
                                    "doc_referencia": v[3], "status_evidencia": "documentada" if (k[0], str(k[1]), "D16") in VERIF else "inferida_por_reconciliacao"}
                                   for k, v in sorted(troca.items())],
                                  schema={"company_id": pl.String, "doc_id": pl.String, "versao": pl.Int64, "emitidas_ON_no_documento": pl.Float64, "emitidas_PN_no_documento": pl.Float64,
                                          "regra": pl.String, "doc_referencia": pl.String, "status_evidencia": pl.String}), "especies_trocadas_no_documento")
        print("v2.15 D16: documentos com as espécies trocadas:", len(troca))
        if gravar:
            E.gravar(pl.DataFrame([{"company_id": k[0], "especie": k[1], "doc_id": k[2], "versao": k[3], "emitidas_no_documento": v[1], "tesouraria_no_documento": v[0],
                                    "emitidas_usadas": v[1] + v[0], "projetado_do_anterior": v[2], "doc_anterior": v[3],
                                    "status_evidencia": "documentada" if (k[0], str(k[2]), "D14") in VERIF else "inferida_por_reconciliacao"} for k, v in sorted(liq.items())],
                                  schema={"company_id": pl.String, "especie": pl.String, "doc_id": pl.String, "versao": pl.Int64, "emitidas_no_documento": pl.Float64,
                                          "tesouraria_no_documento": pl.Float64, "emitidas_usadas": pl.Float64, "projetado_do_anterior": pl.Float64, "doc_anterior": pl.String,
                                          "status_evidencia": pl.String}),
                    "capa_liquida_de_tesouraria")
        print("v2.15 D14: documentos com a capa líquida de tesouraria (emitidas = capa + tesouraria):", len(liq))
        recd = pl.DataFrame(rec, infer_schema_length=None).with_columns(
            pl.when(pl.col("categoria").is_in(["concordancia_positiva", "concordancia_em_zero"])).then(True).when(pl.col("categoria") == "indeterminada").then(None).otherwise(False).alias("reconciliado"))
        if gravar:
            E.gravar(recd, "reconciliacao_quantidades")
        recp = {(r["company_id"], r["especie"], r["doc_destino"]): r["reconciliado"] for r in recd.iter_rows(named=True)}
        recc = {(r["company_id"], r["especie"], r["doc_destino"]): r["categoria"] for r in recd.iter_rows(named=True)}
        recn = {(r["company_id"], r["especie"], r["doc_origem"]): r["reconciliado"] for r in recd.iter_rows(named=True)}
        print("reconciliação:", recd.height, "pares;", recd["categoria"].value_counts().sort("count", descending=True).to_dicts())

        # --- sucessão ENTRE EMPRESAS (incorporação de ações / troca de CNPJ com razão documentada): antes do primeiro documento da empresa nova, a quantidade é a da antiga na vigência x k ---
        ins_ = E.ler_dado("instrumentos").select("instrumento_id", "company_id", "classe")
        suc_ = E.ler_dado("sucessoes_instrumentos").filter(pl.col("prova").is_in(["documentada_oficial", "documentada_E19"]), pl.col("k").is_not_null())
        suc_ = suc_.join(ins_.rename({"instrumento_id": "instr_origem", "company_id": "company_a", "classe": "classe_a"}), on="instr_origem").join(ins_.rename({"instrumento_id": "instr_destino", "company_id": "company_n", "classe": "classe_n"}), on="instr_destino")
        especies_instr = {}
        for r in E.ler_dado("instrumentos").select("company_id", "entidade_acoes", "classe").iter_rows(named=True):
            for k_ in {r["company_id"], r["entidade_acoes"]} - {None}:
                especies_instr.setdefault(k_, set()).add(MQ.especie_da_classe(r["classe"]) if r["classe"] else None)
        suc_emp = {}
        for r in suc_.filter(pl.col("company_a") != pl.col("company_n")).iter_rows(named=True):
            suc_emp.setdefault(r["company_n"], []).append((r["company_a"], r["classe_a"], r["classe_n"], r["k"], r["ultimo_pregao_antigo"], r["primeiro_pregao_novo"]))
        # v2.15 (PLANO_V2_15.md, item 1; D8): TIPO de cada reorganização documentada, decidido pelos instrumentos:
        #   mudanca_de_emissor  — mesma cadeia (company_id) e entidade das ações diferente (RUMO3 2015/2016): regra C1 (documento da nova entidade anterior à troca não ancora sozinho);
        #   nova_holding        — empresas diferentes e a sucessora sem instrumento negociado antes da operação (MEGA3, NTCO3): C1 e âncora sintética k x ações da antiga;
        #   incorporacao_por_empresa_existente — a sucessora já negociava (ELET/LIPR, KROT/AEDU, RENT/LCAM...): documentos anteriores da sucessora VALEM; a operação entra como
        #                         fluxo k x ações em circulação da incorporada (classes mapeadas), salvo aumento de capital da sucessora a até 60 dias (sem dupla contagem).
        ins_all = E.ler_dado("instrumentos").select("instrumento_id", "company_id", "entidade_acoes", "primeiro_pregao", "ultimo_pregao")
        ent_ins = {r["instrumento_id"]: (r["company_id"], r["entidade_acoes"]) for r in ins_all.iter_rows(named=True)}
        prim_ent = {}
        for r in ins_all.iter_rows(named=True):
            for k_ in {r["entidade_acoes"], r["company_id"]} - {None}:
                prim_ent.setdefault(k_, []).append((r["primeiro_pregao"], r["ultimo_pregao"]))
        reorg_ent, tipos_reorg, incorp_exist = {}, [], []
        # v2.17 (DECLARACOES_V2_17.md, D25): componentes em ações listadas das saídas S4 (eA5: trocas_por_ativos_listados) e parcelas do lote v217 de cestas entram como
        # linhas no formato das sucessões, classificadas pela MESMA regra da D8; só as incorporações por empresa existente geram fluxo (as demais ficam registradas com motivo).
        # A tabela de sucessões (junções de retorno) não muda.
        ins_tk = E.ler_dado("instrumentos").select("ticker", "instrumento_id", "primeiro_pregao", "ultimo_pregao")

        def _instr(tk_, d_, origem_):
            c_ = ins_tk.filter(pl.col("ticker") == tk_, pl.col("primeiro_pregao") <= d_)
            if not origem_:
                c_ = c_.filter(pl.col("ultimo_pregao").is_null() | (pl.col("ultimo_pregao") >= d_))
            c_ = c_.sort("ultimo_pregao", "instrumento_id")
            return c_["instrumento_id"][-1] if c_.height else None
        rows25 = [dict(r_, fonte_d25="S4") for r_ in E.ler_dado("trocas_por_ativos_listados").filter(pl.col("regra") == "S4").iter_rows(named=True)]
        if (L25 / "cestas_troca_v217.csv").exists():
            for r_ in E.ler_csv(L25 / "cestas_troca_v217.csv", infer_schema_length=0).iter_rows(named=True):
                if r_["caso"] in conf25:
                    rows25.append({"caso": r_["caso"], "ticker_origem": r_["ticker_origem"], "ultimo_pregao_antigo": date.fromisoformat(r_["ultimo_pregao_antigo"]),
                                   "ticker_destino": r_["ticker_destino"], "k": float(r_["k"]), "primeiro_pregao_novo": date.fromisoformat(r_["primeiro_pregao_novo"]), "fonte_d25": "lote_v217"})
        trocas_d25, dec_d25 = [], []
        for r_ in rows25:
            io_ = _instr(r_["ticker_origem"], r_["ultimo_pregao_antigo"], True) if r_["ultimo_pregao_antigo"] else None
            id_ = _instr(r_["ticker_destino"], r_["primeiro_pregao_novo"], False) if r_["primeiro_pregao_novo"] else None
            d_ = {"caso": r_["caso"], "fonte": r_["fonte_d25"], "ticker_origem": r_["ticker_origem"], "ticker_destino": r_["ticker_destino"], "k": r_["k"],
                  "ultimo_pregao_antigo": r_["ultimo_pregao_antigo"], "primeiro_pregao_novo": r_["primeiro_pregao_novo"], "instr_origem": io_, "instr_destino": id_}
            if io_ is None or id_ is None:
                dec_d25.append({**d_, "tipo_reorganizacao": None, "decisao": "fora_D25_instrumento_nao_resolvido_na_base"})
                continue
            trocas_d25.append({"instr_origem": io_, "instr_destino": id_, "k": r_["k"], "ultimo_pregao_antigo": r_["ultimo_pregao_antigo"],
                               "primeiro_pregao_novo": r_["primeiro_pregao_novo"], "fonte_d25": r_["fonte_d25"], "_dec": d_})
        for r in [*E.ler_dado("sucessoes_instrumentos").filter(pl.col("prova").is_in(["documentada_oficial", "documentada_E19"])).iter_rows(named=True), *trocas_d25]:
            (ca_, ea_), (cn_, en_) = ent_ins.get(r["instr_origem"], (None, None)), ent_ins.get(r["instr_destino"], (None, None))
            if not ea_ or not en_ or ea_ == en_ or r["ultimo_pregao_antigo"] is None:
                if r.get("fonte_d25"):
                    dec_d25.append({**r["_dec"], "tipo_reorganizacao": None, "decisao": "fora_D25_mesma_entidade_das_acoes"})
                continue
            if ca_ == cn_:
                tipo_ = "mudanca_de_emissor"
            elif any(p_ is not None and p_ < r["ultimo_pregao_antigo"] and (u_ is None or u_ >= r["ultimo_pregao_antigo"]) for p_, u_ in prim_ent.get(en_, [])):
                # a sucessora negociava instrumento próprio NA DATA da operação (começou antes e ainda negociava no último pregão da antiga); quem deixou de negociar antes
                # (NATU3 2019 -> 2025) é tratada como nova holding: o capital anterior era de subsidiária integral
                tipo_ = "incorporacao_por_empresa_existente"
            else:
                tipo_ = "nova_holding"
            if r.get("fonte_d25"):
                # v2.17 (D25): troca por ação listada fora das sucessões; mudança de emissor não entra.
                # v2.18 (D33): nova holding entra na regra C1 (documento da sucessora anterior à reorganização não ancora sozinho), sem âncora sintética (a cesta pode ter
                # incorporada não listada: CESP + VTRM -> AURE)
                dec_ = "incorporada_ao_motor" if tipo_ == "incorporacao_por_empresa_existente" else ("nova_holding_regra_C1" if tipo_ == "nova_holding" else f"fora_D25_{tipo_}")
                dec_d25.append({**r["_dec"], "tipo_reorganizacao": tipo_, "decisao": dec_})
                if tipo_ == "nova_holding":
                    reorg_ent[en_] = min(reorg_ent.get(en_, r["ultimo_pregao_antigo"]), r["ultimo_pregao_antigo"])
                if tipo_ != "incorporacao_por_empresa_existente":
                    continue
            tipos_reorg.append({"instr_origem": r["instr_origem"], "instr_destino": r["instr_destino"], "entidade_antiga": ea_, "entidade_nova": en_, "ultimo_pregao_antigo": r["ultimo_pregao_antigo"],
                                "primeiro_pregao_novo": r["primeiro_pregao_novo"], "k": r["k"], "tipo_reorganizacao": tipo_, "fonte": r.get("fonte_d25") or "sucessao_documentada"})
            if tipo_ == "incorporacao_por_empresa_existente":
                incorp_exist.append(r)
            else:
                reorg_ent[en_] = min(reorg_ent.get(en_, r["ultimo_pregao_antigo"]), r["ultimo_pregao_antigo"])

        for (en_, e_, t_) in SUC_CURADA:
            if en_ not in reorg_ent or t_ != min((m_[5] for m_ in suc_emp.get(en_, [])), default=None):
                raise SystemExit(f"fluxos_curados: sucessao sem a operação (sucessora, espécie, primeiro pregão): {(en_, e_, t_)}")

        def ancora_sintetica(ent_, esp_, a_, d_):
            maps = suc_emp.get(ent_)
            if maps and _cm0.SUCESSAO_SEM_A_UNIT:
                maps = sucessao_sem_a_unit(maps)
            if not maps or ent_ not in reorg_ent:         # v2.15 (D8): incorporação por empresa existente não tem âncora sintética (a sucessora tem capital próprio)
                return None
            prim = min(m[5] for m in maps)
            if d_ < prim:
                return None
            q, achou, origens = 0.0, False, []
            sdocs_, spubs_, scorr_, s_sem_ = [], [], [], False         # v2.23 (D67): documentos-base da âncora sintética, entregas e corroboração
            for (ca, cla, cln, k_, ult_a, prim_n) in maps:
                if MQ.especie_da_classe(cln) != esp_:
                    continue
                eo = MQ.especie_da_classe(cla)
                dd = emit_d.get((ca, eo), [])
                x = escolher(dd, prim_n, ult_a, a_estado=a_)
                if x is None:
                    continue
                st_e, _ = MQ.projetar(empresa(ca), eo, x["q"], x["ref"], ult_a, prim_n, "emit", None)
                td = tes_d.get((ca, eo), [])
                t_ = escolher(td, prim_n, ult_a, preferir_doc=x["doc_id"], a_estado=a_)
                st_t = MQ.projetar(empresa(ca), eo, t_["q"], t_["ref"], ult_a, prim_n, "tes", None)[0] if t_ else {}
                q += k_ * (sum(st_e.values()) - sum(st_t.values()))
                achou = True
                origens.append(ca)
                for u_, tk_ in ((x, f"E:{x['doc_id']}:{eo}:{x.get('versao')}"), (t_, f"T:{t_['doc_id']}:{eo}:{t_.get('ref_doc')}" if t_ else None)):
                    if u_ is None:
                        continue
                    sdocs_.append(tk_)
                    spubs_.append(u_.get("pub_versao"))
                    if u_.get("pub_versao") is not None and a_ < u_["pub_versao"]:
                        if u_.get("corrob_pub") is None:
                            s_sem_ = True
                        else:
                            scorr_.append(u_["corrob_pub"])
            if not achou:
                # espécie sem classe mapeada na sucessão: zero por sucessão SÓ se a empresa nova não tem nenhum instrumento dessa espécie (classe inexistente);
                # v2.14 (C6, GETI4 -> TIET11): se a sucessora negocia a espécie, a quantidade é DESCONHECIDA (nunca zero)
                if esp_ in especies_instr.get(ent_, set()):
                    return None
                if any(MQ.especie_da_classe(m[2]) != esp_ for m in maps):
                    return {"suc_docs": "", "suc_pub": prim, "suc_corrob": None,
                            "doc_id": f"SUC:{maps[0][0]}>{ent_}:{esp_}", "versao": 1, "tipo": "SUCESSAO", "ref_doc": prim, "base": "sintetica", "ref": prim, "pub": prim, "pub_versao": prim, "q": 0.0, "estado": "zero_documentado", "descartado": False,
                            "evid_excl": "nenhuma", "escala": False, "escala_ev": "n.a.", "uso_post": False, "versao_gt1": False}
                return None
            ata_, q_conta = SUC_CURADA.get((ent_, esp_, prim)), None
            q_ata = total_da_ata_na_sucessao(ata_, empresa(ent_).ev, empresa(ent_).fl, esp_, prim, a_)
            if q_ata is not None:
                # o total da ata é bruto: não desconta a tesouraria, como a conta desconta a da antiga (025003: 192.700 ações, 0,1%)
                q_conta, q = q, q_ata
                sdocs_, spubs_, scorr_, s_sem_ = [f"ATA:{ata_[2]}:{esp_}"], [ata_[1]], [ata_[1]], False
            return {"suc_docs": ";".join(sorted(str(t__) for t__ in sdocs_)), "suc_pub": max((d__ for d__ in spubs_ if d__ is not None), default=None),
                    "suc_corrob": None if (s_sem_ or not scorr_) else max(scorr_), "suc_conta": q_conta,
                    "doc_id": f"SUC:{','.join(sorted(set(origens)))}>{ent_}:{esp_}", "versao": 1, "tipo": "SUCESSAO", "ref_doc": prim, "base": "sintetica", "ref": prim, "pub": prim, "pub_versao": prim, "q": q, "estado": "positivo", "descartado": False,
                    "evid_excl": "nenhuma", "escala": False, "escala_ev": "n.a.", "uso_post": False, "versao_gt1": False}

        # v2.15 (D8, D9): fluxo da incorporação por empresa existente. Limite = k x ações em circulação da incorporada na última data (documentos publicados até o primeiro
        # pregão da sucessora, estado nessa data), somado sobre as classes/empresas incorporadas na mesma data e espécie de destino. O fluxo é CONCILIADO com os documentos da
        # sucessora (o anterior à operação projetado até o seguinte, a até 200 dias): a diferença documentada entre 0 e o limite é o aumento (ações da incorporada detidas pela
        # sucessora são canceladas, não trocadas: ELET/LIPR); diferença nula = sem aumento; sem documento seguinte ou fora do limite = o limite. Não entra se a sucessora já tem
        # aumento de capital registrado (fluxo do FRE ou documentado) a até 60 dias da operação.
        fl_inc, grp_inc = [], {}
        # v2.16 (D18): fluxos de incorporação aplicados na principal pela VIGÊNCIA econômica (troca das ações) antes da publicação da quantidade: (entidade, espécie,
        # vigência, publicação real). A requisição que os usa antes da publicação não é dada como comprovada na data (quantidade_comprovada_completa = False)
        inc_tardio = []
        sem_reg = []          # v2.17 (D25b): documentos posteriores que não registram a emissão identificada
        fl_antes = {k_: list(v_) for k_, v_ in fluxos.items()}      # aumentos registrados ANTES dos fluxos de incorporação (várias classes da incorporada não se bloqueiam)
        # v2.17 (D25): uma contribuição ao limite por (incorporada, espécie de origem, sucessora, espécie de destino, primeiro pregão) — TMAR5 e TMAR6 são a mesma espécie PN da
        # Telemar; classes da mesma espécie de origem com relações diferentes, ou sem o componente de algum destino, deixam o grupo pendente (sem limite)
        cls_ = dict(zip(ins_["instrumento_id"].to_list(), ins_["classe"].to_list()))
        k_cls = {}
        for r in incorp_exist:
            ca0, cn0 = cls_.get(r["instr_origem"]), cls_.get(r["instr_destino"])
            if not ca0 or not cn0 or r["k"] is None or r["primeiro_pregao_novo"] is None or "UNT" in (ca0, cn0):
                continue
            ko_ = (ent_ins[r["instr_origem"]][1], MQ.especie_da_classe(ca0), ent_ins[r["instr_destino"]][1], r["primeiro_pregao_novo"])
            k_cls.setdefault(ko_, {}).setdefault(MQ.especie_da_classe(cn0), {}).setdefault(ca0, set()).add(round(r["k"], 10))
        pend_k = set()
        for ko_, por_d in k_cls.items():
            todas_ = set().union(*[set(v_) for v_ in por_d.values()])
            for ed_, v_ in por_d.items():
                if set(v_) != todas_ or len(set().union(*v_.values())) > 1:
                    pend_k.add((ko_[0], ko_[1], ko_[2], ed_, ko_[3]))
        ja_lim = set()
        for r in incorp_exist:
            (ca_, ea_), (cn_, en_) = ent_ins[r["instr_origem"]], ent_ins[r["instr_destino"]]
            cla_ = ins_.filter(pl.col("instrumento_id") == r["instr_origem"])["classe"].to_list()
            cln_ = ins_.filter(pl.col("instrumento_id") == r["instr_destino"])["classe"].to_list()
            ult_a, prim_n = r["ultimo_pregao_antigo"], r["primeiro_pregao_novo"]
            if not cla_ or not cln_ or r["k"] is None or prim_n is None:
                continue
            if cln_[0] == "UNT" or cla_[0] == "UNT":
                # unit: a composição por espécie não está na sucessão; sem fluxo (os documentos e o FRE da sucessora decidem)
                fl_inc.append({"entidade_nova": en_, "entidade_antiga": ea_, "data": prim_n, "especie": None, "limite_k_circulacao": None, "delta": None, "comprovado_em": None,
                               "situacao": "unit_sem_composicao_por_especie"})
                continue
            eo_, en_esp = MQ.especie_da_classe(cla_[0]), MQ.especie_da_classe(cln_[0])
            g_ = grp_inc.setdefault((en_, en_esp, prim_n), {"origens": [], "limite": 0.0, "sem_doc": []})
            g_.setdefault("fontes", set()).add(r.get("fonte_d25") or "sucessao_documentada")
            kd_ = (ea_, eo_, en_, en_esp, prim_n)
            if kd_ in pend_k:
                g_.setdefault("pend_k", []).append(f"{ea_}:{eo_}")
                continue
            if kd_ in ja_lim:
                continue
            ja_lim.add(kd_)
            x_ = escolher(emit_d.get((ea_, eo_), []), prim_n, ult_a, a_estado=prim_n)
            if x_ is None:
                g_["sem_doc"].append(f"{ea_}:{eo_}")
                continue
            st_e, _ = MQ.projetar(empresa(ea_), eo_, x_["q"], x_["ref"], ult_a, prim_n, "emit", None)
            t_ = escolher(tes_d.get((ea_, eo_), []), prim_n, ult_a, preferir_doc=x_["doc_id"], a_estado=prim_n)
            st_t = MQ.projetar(empresa(ea_), eo_, t_["q"], t_["ref"], ult_a, prim_n, "tes", None)[0] if t_ else {}
            g_["limite"] += r["k"] * (sum(st_e.values()) - sum(st_t.values()))
            g_["origens"].append(f"{ea_}:{eo_}")
        # v2.16 (DECLARACOES_V2_16.md, D18): IDENTIFICAÇÃO DA OPERAÇÃO. Os fluxos (FRE ou documentados) da sucessora na mesma espécie a até 60 dias do primeiro pregão são
        # candidatos; o subconjunto (até 4) cuja soma Δ mais se aproxima do limite k x circulação é a própria incorporação se |ln(Δ/limite)| < 2% ou — só na principal, porque
        # usa o documento seguinte — se 0 < Δ <= 1,01 x limite e a projeção do documento anterior com todos os fluxos reconcilia com o documento seguinte (< 0,1%).
        # Identificado: os fluxos absorvidos saem da lista e voltam como fluxo da incorporação (Δ documentado): na principal, cada um na própria data (vigência econômica);
        # na contemporânea, o limite desde o primeiro pregão (D9) e o ajuste até Δ desde a publicação dos fluxos. Não identificados: são outra operação e ficam; o fluxo da
        # incorporação segue a D8 (conciliado com o documento seguinte, líquido dos demais fluxos, ou o limite). A v2.15 descartava o fluxo da incorporação quando havia
        # qualquer aumento a até 60 dias, e esse aumento podia não estar comprovado na data (RENT/LCAM jul–out/2022: FRE entregue em mai/2023).
        from itertools import combinations as _comb
        if set(INC_CURADA) - set(grp_inc):
            raise SystemExit(f"fluxos_curados: incorporacao sem a operação (sucessora, espécie, primeiro pregão): {sorted(set(INC_CURADA) - set(grp_inc))}")
        for (en_, en_esp, prim_n), g_ in sorted(grp_inc.items()):
            lim_ = g_["limite"] if g_["origens"] and not g_["sem_doc"] and not g_.get("pend_k") else None
            base_ = {"entidade_nova": en_, "entidade_antiga": ";".join(sorted(set(g_["origens"] + g_["sem_doc"] + g_.get("pend_k", [])))), "data": prim_n, "especie": en_esp,
                     "limite_k_circulacao": lim_, "fonte_da_troca": ";".join(sorted(g_.get("fontes", set())))}
            if (en_, en_esp, prim_n) in INC_CURADA:
                # marketdata ("fluxos_curados", efeito "incorporacao"): a incorporadora que já controlava a incorporada só emite para os minoritários (017914 e PortX, 08/2012);
                # a linha de antes da entrega da prova leva a data dela, como a do movimento que não houve
                lim_, pv_inc = INC_CURADA[(en_, en_esp, prim_n)]
                NAO_HOUVE.setdefault(en_, set()).add((prim_n, en_esp, pv_inc))
            cand = [f_ for f_ in fl_antes.get(en_, []) if f_[1] == en_esp and abs((f_[0] - prim_n).days) <= 60 and f_[2] and f_[2] > 0]
            dn_ = [x for x in emit_d.get((en_, en_esp), []) if not x["descartado"] and x["q"]]
            ant_ = [x for x in dn_ if x["ref"] < min([prim_n] + [f_[0] for f_ in cand])]
            seg_ = [x for x in dn_ if prim_n <= x["ref"] <= prim_n + timedelta(days=200)]
            xa_, xs_ = (ant_[-1] if ant_ else None), (seg_[0] if seg_ else None)
            rec_ = {"capital_anterior_doc": xa_["doc_id"] if xa_ else None, "capital_anterior": xa_["q"] if xa_ else None,
                    "capital_posterior_doc": xs_["doc_id"] if xs_ else None, "capital_posterior": xs_["q"] if xs_ else None, "fluxos_candidatos": len(cand)}
            dif_todos = None
            if xa_ and xs_:
                st_p, inf_p = MQ.projetar(empresa(en_), en_esp, xa_["q"], xa_["ref"], xs_["ref"], date(2100, 1, 1), "emit", None)
                dif_todos = None if inf_p["indeterminado"] else xs_["q"] - sum(st_p.values())
            ident, modo = None, None
            if lim_ and lim_ > 0 and cand:
                subs = [c_ for n_ in range(1, min(4, len(cand)) + 1) for c_ in _comb(cand, n_)]
                melhor = min(subs, key=lambda c_: abs(math.log(sum(f_[2] for f_ in c_) / lim_)))
                d_m = sum(f_[2] for f_ in melhor)
                if abs(math.log(d_m / lim_)) < 0.02:
                    ident, modo = melhor, "identificado_por_quantidade"
                elif not CONTEMP and dif_todos is not None and abs(dif_todos) <= max(1000.0, 0.001 * xs_["q"]):
                    # Δ material (>= 10% do limite): abaixo disso a reconciliação indica ausência de emissão líquida (ações da incorporada detidas pela sucessora canceladas)
                    # e os candidatos são outras operações (AMER/LAME 2022: Δ = 0,5% do limite)
                    ok_ = [c_ for c_ in subs if 0.10 * lim_ <= sum(f_[2] for f_ in c_) <= 1.01 * lim_]
                    if ok_:
                        ident, modo = min(ok_, key=lambda c_: abs(math.log(sum(f_[2] for f_ in c_) / lim_))), "identificado_por_reconciliacao"
            if ident:
                d_id = sum(f_[2] for f_ in ident)
                for f_ in ident:
                    fluxos[en_].remove(f_)
                # (b) emissão já contida no capital anterior: o salto entre os dois documentos anteriores à operação (só documentos passados; vale nas duas variantes)
                #     é a própria emissão (KROT/AEDU 2014: o fato relevante de 03/07 já traz o total depois da incorporação)
                contido = False
                if xa_ is not None and len(ant_) >= 2:
                    xb_ = ant_[-2]
                    st_b, inf_b = MQ.projetar(empresa(en_), en_esp, xb_["q"], xb_["ref"], xa_["ref"], date(2100, 1, 1), "emit", None)
                    q_b = sum(st_b.values())
                    if not inf_b["indeterminado"] and q_b > 0 and abs(math.log((q_b + d_id) / xa_["q"])) < 0.005 and abs(math.log(q_b / xa_["q"])) > 0.005:
                        contido = True
                # (c) vigência econômica = troca das ações: a data do fluxo ou, se depois dela, o dia seguinte ao último pregão da incorporada (o FRE data o aumento
                #     pela AGE; antes da troca as ações da incorporada ainda negociam e seriam contadas duas vezes: OIBR 2012, RADL 2011)
                ult_inc = max(r_["ultimo_pregao_antigo"] for r_ in incorp_exist if ent_ins[r_["instr_destino"]][1] == en_ and r_["primeiro_pregao_novo"] == prim_n)
                vig_ = lambda t_: max(t_, ult_inc + timedelta(days=1))
                if contido:
                    modo += "_ja_contido_no_capital_anterior"
                elif CONTEMP:
                    fluxos[en_].append((prim_n, en_esp, lim_, prim_n))
                    fluxos[en_].append((prim_n, en_esp, d_id - lim_, max(f_[3] or prim_n for f_ in ident)))
                else:
                    for f_ in ident:
                        fluxos[en_].append((vig_(f_[0]), en_esp, f_[2], vig_(f_[0])))
                        inc_tardio.append((en_, en_esp, vig_(f_[0]), f_[3]))
                emps.pop(en_, None)
                # v2.17 (DECLARACOES_V2_17.md, D25b, depois da primeira execução): documento da sucessora com referência depois da vigência da emissão identificada que
                # NÃO a registra — fica a menos de 1% do capital anterior e a mais de 2% da projeção com a emissão — e que um documento seguinte (até 400 dias) confirma
                # (projeção com a emissão a menos de 2%) deixa de ser âncora na principal (SOMA: ITR 3T21 com o capital anterior; DFP 2021 com a emissão). Usa documento
                # posterior: não vale na contemporânea nem na sensibilidade sem regras inferidas.
                if not CONTEMP and not SO_DOC and not contido and xa_ is not None and xa_["q"]:
                    vmin_ = min(vig_(f_[0]) for f_ in ident)

                    def pc_(r_):
                        st_c, inf_c = MQ.projetar(empresa(en_), en_esp, xa_["q"], xa_["ref"], r_, date(2100, 1, 1), "emit", None)
                        return None if inf_c["indeterminado"] else sum(st_c.values())
                    for x_ in [x for x in dn_ if vmin_ <= x["ref"] <= prim_n + timedelta(days=200) and not x["descartado"]]:
                        p_x = pc_(x_["ref"])
                        if p_x is None or p_x <= 0 or abs(math.log(x_["q"] / xa_["q"])) >= 0.01 or abs(math.log(x_["q"] / p_x)) <= 0.02:
                            continue
                        conf_ = [y for y in dn_ if x_["ref"] < y["ref"] <= x_["ref"] + timedelta(days=400) and (lambda p_y: p_y is not None and p_y > 0 and abs(math.log(y["q"] / p_y)) < 0.02)(pc_(y["ref"]))]
                        if conf_:
                            x_["descartado"], x_["evid_excl"] = True, "documental_posterior"
                            sem_reg.append({"company_id": en_, "especie": en_esp, "doc_id": str(x_["doc_id"]), "data_ref": x_["ref_doc"], "data_pub": x_["pub_versao"], "emitidas": x_["q"],
                                            "capital_anterior_doc": str(xa_["doc_id"]), "capital_anterior": xa_["q"], "projecao_com_emissao": p_x,
                                            "doc_confirmacao": str(conf_[0]["doc_id"]), "data_ref_confirmacao": conf_[0]["ref_doc"], "emitidas_confirmacao": conf_[0]["q"]})
                fl_inc.append({**base_, **rec_, "delta": None if contido else d_id,
                               "comprovado_em": None if contido else (min(vig_(f_[0]) for f_ in ident) if not CONTEMP else prim_n), "situacao": modo,
                               "fluxos_absorvidos": "; ".join(f"{f_[0]} Δ={f_[2]:.0f} pub={f_[3]}" for f_ in ident),
                               "residuo_reconciliacao": dif_todos, "_vig_troca": any(vig_(f_[0]) > f_[0] for f_ in ident)})
                continue
            if lim_ is None:
                fl_inc.append({**base_, **rec_, "delta": None, "comprovado_em": None,
                               "situacao": "pendente_relacao_diferente_por_classe" if g_.get("pend_k") else "sem_documento_da_incorporada", "fluxos_absorvidos": None,
                               "residuo_reconciliacao": dif_todos})
                continue
            # não identificado: os candidatos ficam (outra operação); fluxo da incorporação pela D8, conciliado com o documento seguinte LÍQUIDO dos demais fluxos
            delta_, pub_, sit_ = lim_, prim_n, "fluxo_k_vezes_circulacao_sem_documento_seguinte"
            if xa_ and xs_:
                if dif_todos is None:
                    sit_ = "fluxo_k_vezes_circulacao_projecao_indeterminada"
                elif abs(dif_todos) <= max(1000.0, 0.001 * xs_["q"]):
                    delta_, pub_, sit_ = None, xs_["pub"], "sem_aumento_no_documento_seguinte"
                elif 0 < dif_todos <= 1.01 * lim_:
                    delta_, pub_, sit_ = dif_todos, max(prim_n, xs_["pub"]), "fluxo_conciliado_com_documento_seguinte"
                else:
                    sit_ = "fluxo_k_vezes_circulacao_documento_seguinte_nao_concilia"
            if SO_DOC:
                if delta_ is not None and delta_ > 0:
                    sit_ += "_nao_aplicado_so_documentadas"       # v2.16 (D19): fluxo conciliado ou limite é inferido
            elif CONTEMP and sit_ in ("fluxo_conciliado_com_documento_seguinte", "sem_aumento_no_documento_seguinte"):
                fluxos.setdefault(en_, []).append((prim_n, en_esp, lim_, prim_n))
                fluxos.setdefault(en_, []).append((prim_n, en_esp, (delta_ or 0.0) - lim_, pub_))
                emps.pop(en_, None)
            elif delta_ is not None and delta_ > 0:
                # principal: vigência econômica no primeiro pregão da sucessora (troca das ações); a publicação real (documento seguinte) fica registrada
                fluxos.setdefault(en_, []).append((prim_n, en_esp, delta_, prim_n))
                if pub_ is None or pub_ > prim_n:
                    inc_tardio.append((en_, en_esp, prim_n, pub_))
                emps.pop(en_, None)
            fl_inc.append({**base_, **rec_, "delta": delta_, "comprovado_em": pub_, "situacao": sit_,
                           "fluxos_absorvidos": None, "residuo_reconciliacao": dif_todos})
        # v2.17 (DECLARACOES_V2_17.md, D30): evidência separada da QUANTIDADE, do VÍNCULO com a operação e da VIGÊNCIA de cada fluxo de incorporação
        vig_d8 = "primeiro_pregao_da_sucessora_e_publicacao" if CONTEMP else "primeiro_pregao_da_sucessora"
        for x in fl_inc:
            s_, vt_ = x.get("situacao") or "", x.pop("_vig_troca", False)
            doc_v = (x["entidade_nova"], x["data"]) in evid25
            if s_.startswith("identificado"):
                cont_ = "ja_contido" in s_
                x["evidencia_quantidade"] = "ja_contido_no_capital_anterior" if cont_ else "fluxo_documentado"
                x["evidencia_vinculo"] = "documento_da_operacao" if doc_v else ("inferido_por_quantidade" if s_.startswith("identificado_por_quantidade") else "inferido_por_reconciliacao")
                x["evidencia_vigencia"] = None if cont_ else ("primeiro_pregao_da_sucessora_e_publicacao" if CONTEMP else ("ultimo_pregao_da_incorporada" if vt_ else "data_do_fluxo"))
            elif s_.startswith("fluxo_conciliado"):
                x["evidencia_quantidade"], x["evidencia_vinculo"], x["evidencia_vigencia"] = "reconciliacao_com_documento_seguinte", "documento_da_operacao" if doc_v else "regra_d8", vig_d8
            elif s_.startswith("fluxo_k_vezes"):
                x["evidencia_quantidade"], x["evidencia_vinculo"], x["evidencia_vigencia"] = "limite_k_circulacao", "documento_da_operacao" if doc_v else "regra_d8", vig_d8
            elif s_.startswith("sem_aumento"):
                x["evidencia_quantidade"], x["evidencia_vinculo"], x["evidencia_vigencia"] = "sem_aumento", "regra_d8", None
            else:
                x["evidencia_quantidade"] = x["evidencia_vinculo"] = x["evidencia_vigencia"] = None
        if gravar:
            E.gravar(pl.DataFrame(tipos_reorg, infer_schema_length=None).sort("entidade_nova", "ultimo_pregao_antigo", "instr_origem", "instr_destino"), "reorganizacoes_tipos")
            E.gravar(pl.DataFrame(fl_inc, schema={"entidade_nova": pl.String, "entidade_antiga": pl.String, "data": pl.Date, "especie": pl.String, "limite_k_circulacao": pl.Float64,
                                                 "fonte_da_troca": pl.String, "delta": pl.Float64, "comprovado_em": pl.Date, "situacao": pl.String, "fluxos_absorvidos": pl.String,
                                                 "capital_anterior_doc": pl.String, "capital_anterior": pl.Float64, "capital_posterior_doc": pl.String,
                                                 "capital_posterior": pl.Float64, "fluxos_candidatos": pl.Int64, "residuo_reconciliacao": pl.Float64,
                                                 "evidencia_quantidade": pl.String, "evidencia_vinculo": pl.String, "evidencia_vigencia": pl.String}),
                     "reorganizacoes_fluxos_incorporacao")
            E.gravar(pl.DataFrame(sem_reg, schema={"company_id": pl.String, "especie": pl.String, "doc_id": pl.String, "data_ref": pl.Date, "data_pub": pl.Date, "emitidas": pl.Float64,
                                                  "capital_anterior_doc": pl.String, "capital_anterior": pl.Float64, "projecao_com_emissao": pl.Float64, "doc_confirmacao": pl.String,
                                                  "data_ref_confirmacao": pl.Date, "emitidas_confirmacao": pl.Float64}).sort("company_id", "especie", "data_ref", "doc_id"),
                     "documentos_sem_registro_da_incorporacao")
            E.gravar(pl.DataFrame(dec_d25, schema={"caso": pl.String, "fonte": pl.String, "ticker_origem": pl.String, "ticker_destino": pl.String, "k": pl.Float64,
                                                  "ultimo_pregao_antigo": pl.Date, "primeiro_pregao_novo": pl.Date, "instr_origem": pl.String, "instr_destino": pl.String,
                                                  "tipo_reorganizacao": pl.String, "decisao": pl.String}).sort("caso", "ticker_destino"), "trocas_por_ativos_listados_decisao")
        print("v2.17 D25: trocas por ações listadas", {k_: sum(1 for x in dec_d25 if x["decisao"] == k_) for k_ in sorted({x["decisao"] for x in dec_d25})})
        print("v2.15 D8: reorganizações por tipo", {t_: sum(1 for x in tipos_reorg if x["tipo_reorganizacao"] == t_) for t_ in sorted({x["tipo_reorganizacao"] for x in tipos_reorg})},
              "| fluxos de incorporação:", sum(1 for x in fl_inc if x["delta"] is not None))
        # --- requisições ---
        reqs = []
        for r in emp_m.iter_rows(named=True):
            d = r["d"]
            reqs.append((r["company_id"], r["entidade_acoes"], r["ano_mes"], d, fim_do_mes(d), "mensal"))
            if d.month == 12 and date(d.year + 1, 6, 30) <= date(2026, 11, 30):      # v2.24: corte em 30/11/2026
                reqs.append((r["company_id"], r["entidade_acoes"], r["ano_mes"], d, date(d.year + 1, 6, 30), "dezembro_formacao"))
        if so_a is not None:
            reqs = [r_ for r_ in reqs if r_[4] == so_a]
        linhas = []
        for (cid, ent, am, d, a, fin) in reqs:
            em = empresa(ent)
            row = {"company_id": cid, "E": ent, "ano_mes": am, "d": d, "a": a, "finalidade": fin}
            if CONTEMP and _cm0.FRE_DESMENTIDO_PELO_SEGUINTE:
                row["fre_desmentido_data_prova"], row["fre_desmentido_prova_posterior"] = None, False
                row["fre_data_confirmacao"], row["fre_confirmacao_posterior"] = None, False
                row["fre_data_informacao_posterior"], row["fre_mantido_por_informacao_posterior"] = None, False
            if CONTEMP and _cm0.DISTRIBUICAO_NO_RAD:
                row["fre_rad_distribuicao_data_prova"], row["fre_rad_distribuicao_prova_posterior"] = None, False
            DIST_HIT, DESC_HIT = set(), set()
            if CONTEMP and _cm0.DESCARTES_CURADOS is not None:
                row["leitura_descartada_data_prova"], row["leitura_descartada_prova_posterior"] = None, False
            if _cm0.TESOURARIA_POSICAO_MAIS_RECENTE:
                row["tesouraria_para_leitura_ON"] = row["tesouraria_para_leitura_PN"] = None
                row["tesouraria_do_itr_da_mesma_data_ON"] = row["tesouraria_do_itr_da_mesma_data_PN"] = False
                row["tesouraria_data_prova_ON"] = row["tesouraria_data_prova_PN"] = None
                row["tesouraria_prova_posterior_ON"] = row["tesouraria_prova_posterior_PN"] = False
            if _cm0.TESOURARIA_DA_SERIE_DAS_EMITIDAS:
                row["tesouraria_da_serie_das_emitidas_ON"] = row["tesouraria_da_serie_das_emitidas_PN"] = False
                row["tesouraria_defasada_doc_ON"] = row["tesouraria_defasada_doc_PN"] = None
                row["tesouraria_defasada_q_ON"] = row["tesouraria_defasada_q_PN"] = None
            if _cm0.TESOURARIA_SEM_O_CANCELADO:
                row["tesouraria_sem_o_cancelado_ON"] = row["tesouraria_sem_o_cancelado_PN"] = False
                row["tesouraria_cancelamento_doc_ON"] = row["tesouraria_cancelamento_doc_PN"] = None
                row["tesouraria_antes_do_cancelamento_ON"] = row["tesouraria_antes_do_cancelamento_PN"] = None
                row["tesouraria_queda_sem_ato_ON"] = row["tesouraria_queda_sem_ato_PN"] = False
            Q, TES, INFO, ANC, QR, DESM, ISENTO = {}, {}, {}, {}, {}, {}, {}
            ANC_ALL = {}                                   # N4 (revisão do PR 121, B1): âncora que a seleção escolheria com os FRE que só a principal tira, por espécie
            SO_ATUAL = set()
            if CONTEMP and _cm0.FRE_DESMENTIDO_PELO_SEGUINTE and ent in SOP:
                k_ = bisect.bisect_right(SOP[ent][0], a) - 1
                SO_ATUAL = SOP[ent][1][k_] if k_ >= 0 else set()
            # espécies: PN primeiro (saídas de conversão/acréscimo alimentam a ON)
            transf_e, transf_t = {}, {}
            # v2.21 (DECLARACOES_V2_21.md, D55a): conversões entre espécies vigentes até d (vigência, espécie de origem, espécie de destino). A tesouraria da origem é escolhida
            # do MESMO lado da conversão que a do destino: se a do destino é anterior à conversão (a projeção a atravessa e precisa da transferência) e a da origem já é
            # posterior (não gera a transferência), a da origem é escolhida de novo entre os documentos anteriores à conversão (de preferência o mesmo documento do destino)
            cvx_ = [(v_, MQ.especie_da_classe(co_), MQ.especie_da_classe(cd_)) for (v_, co_, cd_, _k, _q, _p) in em.cv
                    if v_ <= d and MQ.especie_da_classe(co_) != MQ.especie_da_classe(cd_)]
            TA = {}
            # v2.14 (C1, OMGE3 -> MEGA3 2021): depois de uma reorganização documentada (sucessão entre empresas), documento da sucessora com referência ANTERIOR à
            # reorganização (holding ainda vazia) não é âncora sozinho; vale a quantidade documentada depois dela ou a âncora sintética da sucessão
            reorg = reorg_ent.get(ent)                     # v2.15 (D8): só nova holding e mudança de emissor
            par_doc = {}
            row["emitidas_do_mesmo_documento"] = False
            if _cm0.EMITIDAS_DO_MESMO_DOCUMENTO:
                docs_p = {e_: [x for x in emit_d.get((ent, e_), []) if reorg is None or d < reorg or x["ref_doc"] >= reorg] for e_ in ("ON", "PN")}

                def levar_(e_, x_):
                    st_p, inf_p = MQ.projetar(em, e_, x_["q"], x_["ref"], d, a, "emit", None, prova=a)
                    return None if inf_p["indeterminado"] else sum(st_p.values())
                par_doc = mesmo_documento_nas_especies({e_: escolher(docs_p[e_], a, d) for e_ in docs_p},
                                                       lambda i_, e_: leitura_do_documento(docs_p[e_], i_, a, d), levar_, d)
                row["emitidas_do_mesmo_documento"] = bool(par_doc)
            for _passada in (1, 2):   # 2 passadas: as saídas de conversão/acréscimo de uma espécie alimentam a outra (ON→PN e PN→ON)
                duv_h = False                              # aumento curado com a âncora no meio e quantidade que não bate com nenhum dos lados (vale a última passada)
                for esp in ("PN", "ON"):
                    docs = emit_d.get((ent, esp), [])
                    if reorg is not None and d >= reorg:
                        docs = [x for x in docs if x["ref_doc"] >= reorg]
                    anc = par_doc.get(esp) or escolher(docs, a, d)
                    if anc is None:
                        anc = ancora_sintetica(ent, esp, a, d)
                    if _cm0.FLUXOS_CURADOS is not None:
                        row[f"ancora_contradiz_aumento_curado_{esp}"] = False
                        row[f"aumento_curado_somado_a_ancora_{esp}"] = None
                        if anc is not None and ent in homol and anc["ref"] > d and (anc["q"] or 0) > 0:
                            # prova _r30 do PR 133 (012572, dezembro de 2018 na formação): a âncora é posterior à homologação, mas tirar dela o aumento provado não deixa ação
                            # nenhuma: ela não o inclui (ou está errada na espécie) e não serve para d; vale o documento com referência até d
                            em_h = MQ.Empresa(em.ev, fluxos_na_homologacao(em.fl, homol[ent], em.ev, esp, anc["ref"], na_base=homol_base.get(ent, ()))[0], em.cv, em.ac, em.cd)
                            st_h, inf_h = MQ.projetar(em_h, esp, anc["q"], anc["ref"], d, a, "emit", transf_e, prova=a)
                            alt_h = escolher([x for x in docs if x["ref"] <= d], a, d) if not inf_h["indeterminado"] and sum(st_h.values()) <= 0 else None
                            if alt_h is not None and any(e_ == esp and t_ <= d < h_ <= anc["ref"] for (e_, t_), h_ in homol[ent].items()):
                                anc, row[f"ancora_contradiz_aumento_curado_{esp}"] = alt_h, True
                    ANC[esp] = anc
                    # M1 (revisão do PR 128): a seleção com as versões do RAD tiradas por prova ainda não entregue escolheria uma delas
                    pv_ = prova_distribuicao_rad([x for x in DIST_P.get(ent, {}).get(esp, []) if reorg is None or d < reorg or x["ref_doc"] >= reorg], docs, a, d)
                    if pv_ is not None:
                        DIST_HIT.add(pv_)
                    if (ent, esp) in DESC_P and (pv_ := prova_distribuicao_rad(descartadas_com_prova(docs, DESC_P[(ent, esp)]), docs, a, d)) is not None:
                        DESC_HIT.add(pv_)
                    row[f"capa_liquida_de_tesouraria_{esp}"] = bool(anc is not None and anc.get("capa_liquida"))
                    row[f"especies_trocadas_no_documento_{esp}"] = bool(anc is not None and anc.get("especies_trocadas"))
                    anc_all = escolher(docs, a, d, incluir_descartados=True)
                    # prova _r21: devolve à seleção só os FRE que só a principal tira no corte (com todos os descartados, um FRE mais novo que o próprio corte
                    # também tira esconderia o FRE: 020362 08-10/2020, 95679 x 95572)
                    if SO_ATUAL:
                        anc_so = escolher([x for x in docs if not x["descartado"] or str(x["doc_id"]) in SO_ATUAL], a, d, incluir_descartados=True)
                        ANC_ALL[esp] = str(anc_so["doc_id"]) if anc_so is not None else None
                    row[f"recon_anterior_{esp}"] = recp.get((ent, esp, anc["doc_id"])) if anc is not None else None
                    row[f"recon_categoria_{esp}"] = recc.get((ent, esp, anc["doc_id"])) if anc is not None else None
                    row[f"recon_seguinte_{esp}"] = recn.get((ent, esp, anc["doc_id"])) if anc is not None else None
                    row[f"anchor_afetada_por_exclusao_{esp}"] = (anc_all is not None and anc is not None and anc_all["doc_id"] != anc["doc_id"] and anc_all["descartado"]) or (anc is None and anc_all is not None)
                    row[f"evidencia_exclusao_{esp}"] = anc_all["evid_excl"] if row[f"anchor_afetada_por_exclusao_{esp}"] and anc_all is not None else None
                    if anc is None:
                        Q[esp] = None
                        INFO[esp] = {}
                        continue
                    em_q, q_anc_ = em, anc["q"]
                    if ent in homol:
                        # a conversão curada com a quantidade escrita não depende da ordem em que as espécies são projetadas (015458, conversão de 07/2017)
                        transf_h = transferencias_conhecidas(em.cv, a) | transf_e
                        cv_meio = [x_ for x_ in em.cv if x_[4] is not None and (x_[5] is None or x_[5] <= a) and x_[0] <= anc["ref"]
                                   and any(e_ == esp and h_ < x_[0] for (e_, _t), h_ in homol[ent].items()) and esp in (MQ.especie_da_classe(x_[1]), MQ.especie_da_classe(x_[2]))]

                        def anteriores_(sem_, com_, antes_de, conv_=None):
                            # documentos conhecidos em a com referência antes do aumento, do mais recente para trás, levados até a âncora sem e com ele
                            while True:
                                x_ = escolher([x for x in docs if x["ref"] < antes_de], a, d)
                                if x_ is None or not x_["q"]:
                                    return
                                par_ = []
                                for fl_ in (sem_, com_):
                                    st_a, inf_a = MQ.projetar(MQ.Empresa(em.ev, fl_, em.cv if conv_ is None else conv_, em.ac, em.cd), esp, x_["q"], x_["ref"], anc["ref"], a, "emit", transf_h, prova=a)
                                    par_.append(None if inf_a["indeterminado"] else sum(st_a.values()))
                                if any(q_ is None or q_ <= 0 for q_ in par_):
                                    return
                                yield tuple(par_)
                                antes_de = x_["ref"]
                        fl_q, duv_ = fluxos_na_homologacao(em.fl, homol[ent], em.ev, esp, anc["ref"], anc["q"], anteriores_, homol_base.get(ent, ()))
                        duv_ = duv_ and any(e_ == esp and t_ <= anc["ref"] < h_ <= d for (e_, t_), h_ in homol[ent].items())

                        def q_meio_(h_):
                            # documentos já entregues, no estado conhecido em a, com referência entre a homologação e a âncora, levados até a âncora
                            out_ = []
                            for x_ in docs:
                                if h_ <= x_["ref"] < anc["ref"] and x_["q"] and escolher([x_], a, d) is not None:
                                    st_m, inf_m = MQ.projetar(em, esp, x_["q"], x_["ref"], anc["ref"], a, "emit", transf_h, prova=a)
                                    out_ += [] if inf_m["indeterminado"] else [sum(st_m.values())]
                            return out_
                        def total_(ch_):
                            q_ = homol_total.get((ent, *ch_))
                            if q_ is None:
                                return None
                            st_m, inf_m = MQ.projetar(em, esp, q_, homol[ent][ch_], anc["ref"], a, "emit", transf_h, prova=a)
                            return None if inf_m["indeterminado"] else sum(st_m.values())
                        fl_q, soma_h, duv2_ = conferir_aumento_na_ancora(em.fl, fl_q, homol[ent], em.ev, esp, anc["ref"], anc["q"], anteriores_, q_meio_, total_,
                                                                           (lambda s_, c_, t_: anteriores_(s_, c_, t_, [x_ for x_ in em.cv if x_ not in cv_meio])) if cv_meio else None, homol_base.get(ent, ()),
                                                                           anc.get("aut_17_1") if anc.get("tipo") == "FRE" else None, lambda ch_: homol_total.get((ent, *ch_)))
                        q_anc_ = (anc["q"] or 0) + soma_h if soma_h else anc["q"]
                        row[f"aumento_curado_somado_a_ancora_{esp}"] = soma_h or None
                        em_q = MQ.Empresa(em.ev, fl_q, em.cv, em.ac, em.cd)
                        duv_h = duv_h or duv_ or duv2_
                    st, info = MQ.projetar(em_q, esp, q_anc_, anc["ref"], d, a, "emit", transf_e, prova=a)
                    Q[esp], INFO[esp] = st, info
                    st_r, info_r = MQ.projetar(em_q, esp, q_anc_, anc["ref"], d, a, "emit", transf_e, prova=None)
                    QR[esp] = None if info_r["indeterminado"] else sum(st_r.values())
                    if CONTEMP and _cm0.QUANTIDADE_DESMENTIDA_DEPOIS:
                        def levar_ate_d_(x_, em_q=em_q, esp=esp):
                            st_x, inf_x = MQ.projetar(em_q, esp, x_["q"], x_["ref"], d, a, "emit", transf_e, prova=None)
                            return None if inf_x["indeterminado"] else sum(st_x.values())
                        ISENTO[esp] = []
                        DESM[esp] = quantidade_desmentida_depois(docs, anc, sum(st.values()), d, a, levar_ate_d_, ISENTO[esp])
                    if CONTEMP and _cm0.ANCORA_COM_QUADRO_ANTERIOR:
                        # o fluxo provado por ato da época ainda sem a data das ações (fluxos_v24) também não está no quadro antigo: até o FRE que o registra, não comprovado
                        # (revisão do PR 145, A2: 011312 04/2014, 021040 10/2019). A quantidade anterior também vem sem ele: com ele, a âncora que já o inclui pareceria
                        # repetir o quadro de antes (024783, 01 a 04/2020: 865 milhões mais a incorporação de 03/01/2020 dão os 1.187 milhões da âncora)
                        fl_fre = [(t_, e_, q_, PROVA_NO_FRE.get((ent, e_, t_, q_), p_)) for (t_, e_, q_, p_) in em_q.fl]
                        em_fre = MQ.Empresa(em_q.ev, fl_fre, em_q.cv, em_q.ac, em_q.cd)

                        def q_anterior_(antes_de):
                            x_ = escolher([x for x in docs if x["ref"] < antes_de], a, d)
                            if x_ is None or not x_["q"]:
                                return None
                            st_q, inf_q = MQ.projetar(em_fre, esp, x_["q"], x_["ref"], anc["ref"], a, "emit", transf_e, prova=a)
                            return None if inf_q["indeterminado"] else sum(st_q.values())
                        cur_ = {t_ for (e_, t0_), h_ in homol.get(ent, {}).items() if e_ == esp for t_ in (t0_, h_)} if _cm0.FLUXOS_CURADOS is not None else set()
                        atos_ = [e_[0] for e_ in em.ev if MQ.especie_da_classe(e_[1]) == esp] + [c_[0] for c_ in em.cv if esp in (MQ.especie_da_classe(c_[1]), MQ.especie_da_classe(c_[2]))]
                        fora_q = aumentos_fora_do_quadro_da_ancora(anc, fl_fre, esp, d, a, cur_, atos_, q_anterior_,
                                                                   [(x.get("aut_17_1") or x["ref"], x["q"]) for x in docs if not x["descartado"] and x["doc_id"] != anc["doc_id"]])
                        row[f"aumento_fora_do_quadro_da_ancora_{esp}"] = sum(f_[2] for f_ in fora_q) if fora_q else None
                        if fora_q:
                            info["nao_comprovados"] += [(f_[0], "fluxo", esp, f_[2], f_[3]) for f_ in fora_q]
                            st_r, info_r = MQ.projetar(em_q, esp, q_anc_ + sum(f_[2] for f_ in fora_q), anc["ref"], d, a, "emit", transf_e, prova=None)
                            QR[esp] = None if info_r["indeterminado"] else sum(st_r.values())
                    nc = list(info["nao_comprovados"])
                    row[f"n_mov_nao_comprovados_{esp}"] = len(nc)
                    row[f"mov_nao_comprovado_mais_antigo_{esp}"] = min((x[0] for x in nc), default=None)
                    row[f"tipos_mov_nao_comprovados_{esp}"] = ";".join(sorted({x[1] for x in nc})) or None
                    for (t, tipo, cdest, qty) in info["saidas"]:
                        if qty is not None:
                            transf_e[(t, tipo, cdest)] = qty
                    # tesouraria
                    tdocs = tes_d.get((ent, esp), [])
                    ta = escolher(tdocs, a, d, preferir_doc=anc["doc_id"])
                    row[f"tesouraria_origem_compatibilizada_{esp}"] = False
                    if ta is not None and anc["tipo"] != "SUCESSAO":
                        for (v_, eo_, ed_) in cvx_:
                            td_ = TA.get(ed_)
                            if eo_ == esp and td_ is not None and td_["ref"] < v_ <= d and ta["ref"] >= v_:
                                alt_ = escolher([x for x in tdocs if x["ref"] < v_], a, d, preferir_doc=td_["doc_id"])
                                if alt_ is not None:
                                    ta = alt_
                                    row[f"tesouraria_origem_compatibilizada_{esp}"] = True
                    if _cm0.TESOURARIA_POSICAO_MAIS_RECENTE:
                        # fase E, E5j/E5l: a posição escolhida está na lista de leitura desde antes da data de informação. Se o ITR/DFP da mesma data traz tesouraria que não está
                        # na lista, vale ele (salvo quando a causa é o mesmo saldo na outra espécie, porque aí é o ITR/DFP que está em dúvida); senão a espécie fica
                        # indeterminada (valor NA), com a causa; não cai para outra posição nem para tesouraria zero
                        def _lt(x_):
                            # a causa vale desde leitura_desde; o FRE contraditório vale em qualquer data (com a data da prova e a marca de prova posterior)
                            l_ = LEIT_T.get((ent, esp, str(x_["doc_id"]), x_.get("ref_doc")))
                            if l_ is None and IND_E5Z and (x_.get("estado") or "").startswith("indeterminada_"):
                                return x_["estado"]          # fase E, E5z: tesouraria do ITR/DFP que as vizinhas não confirmam (escala ou sinal), desde a entrega
                            return l_[1] if l_ is not None and (a >= l_[0] or l_[1] == CONTRA_) else None
                        def _sd(x_):
                            return (ent, esp, str(x_["doc_id"]), x_.get("ref_doc")) in SEM_DATA_T
                        if ta is not None and anc["tipo"] != "SUCESSAO" and _sd(ta):
                            # E5n: a posição sem data perde para a datada da mesma data já entregue em a (qualquer documento)
                            dat_ = escolher([x_ for x_ in tdocs if x_.get("ref_sel", x_["ref"]) == ta.get("ref_sel", ta["ref"]) and not _sd(x_)], a, d)
                            if dat_ is not None:
                                ta = dat_
                        c_ = _lt(ta) if ta is not None and anc["tipo"] != "SUCESSAO" else None
                        row[f"tesouraria_para_leitura_{esp}"] = c_
                        ld_ = LEIT_DOC.get((ent, str(ta["doc_id"]), ta.get("ref_doc"))) if ta is not None and anc["tipo"] != "SUCESSAO" else None
                        doc_em_leitura_ = ld_ is not None and (a >= ld_[0] or ld_[1])
                        if c_ is not None or doc_em_leitura_:
                            k_lt_ = (ent, esp, str(ta["doc_id"]), ta.get("ref_doc"))
                            dp_ = (LEIT_T[k_lt_][0] if k_lt_ in LEIT_T else ta["pub_versao"]) if c_ is not None else ld_[0]
                            row[f"tesouraria_data_prova_{esp}"] = dp_
                            row[f"tesouraria_prova_posterior_{esp}"] = a < dp_
                        if (c_ is not None and c_ != "mesmo_saldo_na_outra_especie") or (c_ is None and doc_em_leitura_):
                            mesma_ = escolher([x_ for x_ in tdocs if x_.get("tipo") in ("ITR", "DFP") and x_.get("ref_sel", x_["ref"]) == ta.get("ref_sel", ta["ref"]) and _lt(x_) is None],
                                              a, d)
                            if mesma_ is not None:
                                ta = mesma_
                                row[f"tesouraria_para_leitura_{esp}"] = c_ = None
                                row[f"tesouraria_do_itr_da_mesma_data_{esp}"] = True
                        if c_ is not None:
                            INFO[esp]["indeterminado"] = True
                    prova_t_ = a
                    if _cm0.TESOURARIA_DA_SERIE_DAS_EMITIDAS:
                        # a última passada decide: os campos voltam ao padrão antes de cada uma
                        row[f"tesouraria_da_serie_das_emitidas_{esp}"], row[f"tesouraria_defasada_doc_{esp}"], row[f"tesouraria_defasada_q_{esp}"] = False, None, None
                        if ta is not None and anc["tipo"] != "SUCESSAO" and row.get(f"tesouraria_para_leitura_{esp}") is None:
                            seg_ = tesouraria_da_serie_das_emitidas(em, esp, sum(Q[esp].values()), anc, ta, docs, [x_ for x_ in tdocs if not (x_.get("estado") or "").startswith("indeterminada_")
                                and (ent, esp, str(x_["doc_id"]), x_.get("ref_doc")) not in LEIT_T and (ent, esp, str(x_["doc_id"]), x_.get("ref_doc")) not in SEM_DATA_T], a, d)
                            if seg_ is not None:
                                row[f"tesouraria_da_serie_das_emitidas_{esp}"] = True
                                row[f"tesouraria_defasada_doc_{esp}"], row[f"tesouraria_defasada_q_{esp}"] = str(ta["doc_id"]), ta["q"]
                                dp_ = max(x_ for x_ in (seg_["pub"], seg_.get("pub_versao"), row.get(f"tesouraria_data_prova_{esp}")) if x_ is not None)
                                row[f"tesouraria_data_prova_{esp}"], row[f"tesouraria_prova_posterior_{esp}"] = dp_, a < dp_
                                ta, prova_t_ = seg_, None
                    if _cm0.TESOURARIA_SEM_O_CANCELADO:
                        row[f"tesouraria_sem_o_cancelado_{esp}"], row[f"tesouraria_queda_sem_ato_{esp}"] = False, False
                        row[f"tesouraria_cancelamento_doc_{esp}"], row[f"tesouraria_antes_do_cancelamento_{esp}"] = None, None
                        # a posição seguinte, quando prova, já é a tesouraria depois do cancelamento
                        if ta is not None and anc["tipo"] != "SUCESSAO" and row.get(f"tesouraria_para_leitura_{esp}") is None and not row.get(f"tesouraria_da_serie_das_emitidas_{esp}"):
                            q_tc_, cur_ = tesouraria_sem_o_cancelado(em, esp, sum(Q[esp].values()), anc, ta, docs, CANCELADOS.get((ent, esp), ()), a, d)
                            row[f"tesouraria_queda_sem_ato_{esp}"] = cur_ == "sem_ato"
                            if q_tc_ is not None:
                                row[f"tesouraria_sem_o_cancelado_{esp}"] = True
                                CANCELADOS_USO[(ent, esp, cur_["doc"], cur_["ref"])] = CANCELADOS_USO.get((ent, esp, cur_["doc"], cur_["ref"]), 0) + 1
                                row[f"tesouraria_cancelamento_doc_{esp}"], row[f"tesouraria_antes_do_cancelamento_{esp}"] = cur_["doc"], ta["q"]
                                dp_ = max(x_ for x_ in (cur_["entrega"], row.get(f"tesouraria_data_prova_{esp}")) if x_ is not None)
                                row[f"tesouraria_data_prova_{esp}"], row[f"tesouraria_prova_posterior_{esp}"] = dp_, a < dp_
                                ta = dict(ta, q=q_tc_)
                    if (ent, esp) in DESC_T and anc["tipo"] != "SUCESSAO" and (pv_ := prova_da_tesouraria_descartada(ta, docs, DESC_T[(ent, esp)], a, d, anc["doc_id"])) is not None:
                        DESC_HIT.add(pv_)
                    if anc["tipo"] == "SUCESSAO":
                        TES[esp] = {c: 0.0 for c in Q[esp]}
                        ta = None
                    elif ta is None:
                        TES[esp] = None
                    else:
                        if ta["doc_id"] == anc["doc_id"] or True:
                            sts, infot = MQ.projetar(em, esp, ta["q"], ta["ref"], d, a, "tes", transf_t, prova=prova_t_)
                            TES[esp] = sts
                            if _cm0.EVENTO_DE_CLASSE_UMA_VEZ:
                                row[f"n_eventos_repetidos_tes_{esp}"] = infot.get("n_eventos_repetidos", 0)
                            row[f"n_mov_nao_comprovados_{esp}"] = row.get(f"n_mov_nao_comprovados_{esp}", 0) + len(infot["nao_comprovados"])
                            for (t, tipo, cdest, qty) in infot["saidas"]:
                                if qty is not None:
                                    transf_t[(t, tipo, cdest)] = qty
                            INFO[esp]["tes_indet"] = infot["indeterminado"]
                    row[f"tes_doc_{esp}"] = ta["doc_id"] if ta else None
                    row[f"tes_ref_{esp}"] = ta["ref"] if ta else None
                    row[f"tes_ref_original_{esp}"] = ta.get("ref_doc") if ta else None      # v2.23 (D67): referência do documento (a de cima é a efetiva)
                    row[f"tes_pub_{esp}"] = ta["pub"] if ta else None
                    # v2.22 (DECLARACOES_V2_22.md, D60): publicação efetiva da versão da tesouraria, uso antes dela e fonte comprobatória (só quando usada antes da publicação)
                    row[f"tes_pub_versao_{esp}"] = ta.get("pub_versao") if ta else None
                    _tu = bool(ta is not None and ta.get("pub_versao") is not None and a < ta["pub_versao"])
                    row[f"tes_uso_de_versao_posterior_{esp}"] = _tu
                    row[f"tes_corroboracao_doc_{esp}"] = ta.get("corrob_doc") if _tu else None
                    row[f"tes_corroboracao_pub_{esp}"] = ta.get("corrob_pub") if _tu else None
                    TA[esp] = ta
            # ON depende de transferências da PN: recalcula ON se havia PN (as transferências foram registradas na ordem PN→ON)
            # tesouraria de classe extinta (VALE): reclassifica
            leg = {"ON": False, "PN": False}
            for (v, co, cdst, k, qc_, _pv) in em.cv:
                if v <= d and k is not None and qc_ is None and MQ.especie_da_classe(co) == "PN" and MQ.especie_da_classe(cdst) == "ON":
                    qe = sum(Q["PN"].values()) if Q.get("PN") else 0.0
                    qt = sum(TES["PN"].values()) if TES.get("PN") else 0.0
                    if qt > qe * (1 + TOL_REL) + 1:
                        TES["ON"] = {"ON": (sum(TES["ON"].values()) if TES.get("ON") else 0.0) + qt * k}
                        TES["PN"] = {c: 0.0 for c in TES["PN"]}
                        leg["ON"] = leg["PN"] = True
            row["tesouraria_classe_extinta_reclassificada"] = leg["PN"]
            for esp_ in ("ON", "PN"):
                row[f"ancora_sintetica_de_sucessao_{esp_}"] = bool(ANC.get(esp_) is not None and ANC[esp_]["tipo"] == "SUCESSAO")
                if _cm.FLUXOS_CURADOS is not None:     # quantidade que a conta da sucessão dava, quando vale o total da ata da sucessora
                    row[f"ancora_sintetica_conta_trocada_pela_ata_{esp_}"] = (ANC.get(esp_) or {}).get("suc_conta")
            # tesouraria maior que as ações emitidas: se a âncora de emitidas é mais NOVA que a de tesouraria (classe extinta/cancelamento depois da data da tesouraria), a tesouraria
            # está superada e é desconsiderada com marca (não é "corrigida" para zero: fica como tesouraria ausente); se vêm do mesmo documento, é inconsistência
            row["tesouraria_superada_desconsiderada_ON"] = row["tesouraria_superada_desconsiderada_PN"] = False
            for esp in ("ON", "PN"):
                if ANC.get(esp) is not None and Q.get(esp) is not None and TES.get(esp):
                    e_tot, t_tot = sum(Q[esp].values()), sum(TES[esp].values())
                    if t_tot > e_tot * (1 + TOL_REL) + 1 and row.get(f"tes_ref_{esp}") is not None and ANC[esp]["ref"] > row[f"tes_ref_{esp}"] + timedelta(days=90):
                        TES[esp] = None
                        row[f"tesouraria_superada_desconsiderada_{esp}"] = True
            # fase E, E5m: espécie sem ação emitida com tesouraria positiva, convertida em outra depois da data da posição por conversão sem razão (a reclassificação acima
            # não levou o saldo): o saldo foi para a outra espécie em quantidade desconhecida; a outra espécie fica indeterminada, com a causa (002429, 014826)
            CONV_SEM_RAZAO = set()
            if _cm0.TESOURARIA_POSICAO_MAIS_RECENTE:
                for esp in ("ON", "PN"):
                    if Q.get(esp) is not None and ANC.get(esp) is not None and sum(Q[esp].values()) == 0 and TES.get(esp) and sum(TES[esp].values()) > 0 and not leg[esp] \
                            and TA.get(esp) and any(TA[esp]["ref"] < v_ <= d and k_ is None and MQ.especie_da_classe(co_) == esp and MQ.especie_da_classe(cd_) != esp
                                                    for (v_, co_, cd_, k_, _q, _p) in em.cv):
                        CONV_SEM_RAZAO.add("ON" if esp == "PN" else "PN")
            # quantidades por espécie
            for esp in ("ON", "PN"):
                anc = ANC.get(esp)
                est = None
                circ = {}
                row[f"tesouraria_indeterminada_{esp}"] = False
                if anc is None:
                    # v2.14 (C4): espécie sem nenhum documento PUBLICADO ATÉ a E sem nenhum instrumento negociado da entidade = CLASSE INEXISTENTE (estado próprio; vale zero no valor de mercado);
                    # com documento ou instrumento, a falta de âncora é AUSENTE (desconhecido, nunca zero)
                    est = "classe_inexistente" if (esp not in especies_instr.get(ent, set()) and not any(x_["pub"] <= a for x_ in emit_d.get((ent, esp), []))) else "ausente"
                elif INFO[esp].get("indeterminado"):
                    est = "indeterminado"
                elif esp in CONV_SEM_RAZAO:
                    est = "indeterminado"
                    row[f"tesouraria_para_leitura_{esp}"] = "tesouraria_de_especie_convertida_sem_razao"
                else:
                    # v2.21 (D55b): emitidas determinadas e tesouraria indeterminada (conversão sem fonte compatível para a transferência): a quantidade emitida documentada
                    # fica; a tesouraria fica ausente (não zero), com motivo próprio de incerteza (N27) e fora do peso totalmente válido
                    if INFO[esp].get("tes_indet"):
                        TES[esp] = None
                        row[f"tesouraria_indeterminada_{esp}"] = True
                    e_tot = sum(Q[esp].values())
                    if _cm0.TESOURARIA_POSICAO_MAIS_RECENTE and e_tot == 0 and TES.get(esp):
                        TES[esp] = {c: 0.0 for c in TES[esp]}      # fase E, E5l: espécie sem ação emitida: a tesouraria dela não entra (nem torna a espécie inconsistente)
                    t_tot = sum(TES[esp].values()) if TES.get(esp) else 0.0
                    row[f"sem_tes_{esp}"] = TES.get(esp) is None and e_tot > 0          # classe com zero emitidas não precisa de tesouraria
                    c_tot = e_tot - t_tot
                    tol = TOL_REL * max(e_tot, 1.0) + 1.0
                    if c_tot < -tol:
                        est = "inconsistente"
                    else:
                        c_tot = max(c_tot, 0.0)
                        est = "zero_documentado" if (anc["q"] == 0 and e_tot == 0) else ("zero_documentado" if c_tot == 0 and e_tot == 0 else "positivo")
                        for c, qc in Q[esp].items():
                            part = (qc / e_tot) if e_tot > 0 else 0.0
                            circ[c] = max(qc - t_tot * part, 0.0)
                        row[f"emitidas_{esp}"] = e_tot
                        row[f"tes_{esp}"] = t_tot
                        row[f"circ_reconstruida_{esp}"] = max(QR[esp] - t_tot, 0.0) if QR.get(esp) is not None else None
                row[f"estado_{esp}"] = est
                row[f"circ_{esp}"] = sum(circ.values()) if circ else None
                row[f"circ_classes_{esp}"] = circ
                if anc is not None:
                    row.update({f"doc_{esp}": anc["doc_id"], f"versao_{esp}": anc["versao"], f"tipo_doc_{esp}": anc["tipo"], f"ref_{esp}": anc["ref_doc"], f"ref_efetiva_{esp}": anc["ref"], f"base_documento_{esp}": anc["base"], f"pub_{esp}": anc["pub_versao"], f"utilizavel_desde_{esp}": anc["pub"],
                                f"idade_{esp}": (d - anc["ref"]).days, f"escala_x1000_{esp}": anc["escala"], f"escala_evidencia_{esp}": anc["escala_ev"],
                                f"uso_de_versao_posterior_{esp}": bool(anc["uso_post"] and a < anc["pub_versao"]), f"versao_maior_que_1_{esp}": bool(anc["versao_gt1"]),
                                f"evento_classe_sem_divisao_{esp}": INFO[esp].get("evento_classe_sem_divisao", False), f"pn_aumento_rateado_{esp}": INFO[esp].get("pn_aumento_rateado", False),
                                f"n_eventos_{esp}": INFO[esp].get("n_eventos", 0), f"n_fluxos_{esp}": INFO[esp].get("n_fluxos", 0), f"n_conversoes_{esp}": INFO[esp].get("n_conversoes", 0)})
                    if _cm0.EVENTO_DE_CLASSE_UMA_VEZ:
                        row[f"n_eventos_repetidos_{esp}"] = INFO[esp].get("n_eventos_repetidos", 0)
                    if _cm0.CONVERSAO_PARCIAL_DESFEITA:
                        row[f"n_conversoes_desfeitas_{esp}"] = INFO[esp].get("n_conversoes_desfeitas", 0)
                    # v2.22 (D60): fonte comprobatória das emitidas (só quando o valor é usado antes da publicação da versão)
                    _eu = bool(anc["uso_post"] and a < anc["pub_versao"])
                    row[f"corroboracao_doc_{esp}"] = anc.get("corrob_doc") if _eu else None
                    row[f"corroboracao_pub_{esp}"] = anc.get("corrob_pub") if _eu else None
                    # v2.23 (D67): âncora sintética de sucessão — documentos-base (E:doc:espécie:versão; T:doc:espécie:referência), maior entrega e corroboração
                    _sc = anc["tipo"] == "SUCESSAO"
                    row[f"sucessao_docs_{esp}"] = anc.get("suc_docs") if _sc else None
                    row[f"sucessao_pub_docs_{esp}"] = anc.get("suc_pub") if _sc else None
                    row[f"sucessao_corroboracao_pub_{esp}"] = anc.get("suc_corrob") if _sc else None
            # classes
            qs = {}
            for c in CLASSES:
                qs[c] = None
            if row.get("circ_classes_ON"):
                qs["ON"] = row["circ_classes_ON"].get("ON", 0.0)
            elif row.get("estado_ON") in ("zero_documentado", "classe_inexistente"):
                qs["ON"] = 0.0
            if row.get("circ_classes_PN") is not None and row.get("estado_PN") in ("positivo", "zero_documentado"):
                cc = row["circ_classes_PN"]
                for c in ("PN", "PNA", "PNB", "PNC", "PND"):
                    qs[c] = cc.get(c, 0.0)
                outras = sum(v for k, v in cc.items() if k not in ("PN", "PNA", "PNB", "PNC", "PND"))
                if outras:
                    row["classe_pn_fora_do_conjunto"] = outras
            elif row.get("estado_PN") in ("zero_documentado", "classe_inexistente"):
                for c in ("PN", "PNA", "PNB", "PNC", "PND"):
                    qs[c] = 0.0
            for c in CLASSES:
                row[f"q_{c}"] = qs[c]
            row["q_PN_total"] = row.get("circ_PN")
            row["pn_sem_divisao_publicada"] = bool(row.get("estado_PN") == "positivo" and (row.get("circ_classes_PN") or {}).keys() == {"PN"})
            # preços e valor de mercado
            precos = {c: pxd.get((cid, am, c)) for c in CLASSES}
            validos = {c: (v[0], v[1]) for c, v in precos.items() if v is not None and v[1] is not None and v[1] <= DIAS_PRECO}
            mais_recente = min(precos.items(), key=lambda kv: (kv[1][1] if kv[1] else 10 ** 9, kv[0]))
            p_liq = mais_recente[1][0] if mais_recente[1] else None
            row["preco_mais_liquida"] = p_liq
            me_total, sem_preco, conhecido = 0.0, False, row.get("estado_ON") in ("positivo", "zero_documentado", "classe_inexistente") and row.get("estado_PN") in ("positivo", "zero_documentado", "classe_inexistente")
            alt_pn = next((validos[c][0] for c in ("PN", "PNA", "PNB", "PNC", "PND") if c in validos), None)
            for c in CLASSES:
                q = qs[c]
                p = validos[c][0] if c in validos else None
                if c == "PN" and row["pn_sem_divisao_publicada"] and p is None:
                    p = alt_pn
                # v2.15 (D11, CTSA4): classe preferencial com quantidade e sem preço numa entidade que negocia exatamente UMA preferencial com preço (rótulo de classe do FRE
                # diferente do da B3) usa o preço dessa preferencial, não o da classe mais líquida
                if p is None and c in ("PN", "PNA", "PNB", "PNC", "PND") and q and not SO_DOC:      # v2.16 (D19): D11 é inferida
                    neg_ = [k_ for k_ in ("PN", "PNA", "PNB", "PNC", "PND") if k_ in validos]
                    if len(neg_) == 1 and not qs.get(neg_[0]):
                        p = validos[neg_[0]][0]
                        row["preco_da_unica_preferencial_negociada"] = True
                row[f"p_{c}"] = p
                if q is None:
                    row[f"me_{c}"] = None
                    continue
                if q == 0:
                    row[f"me_{c}"] = 0.0
                    continue
                if p is None:
                    p = p_liq
                    row[f"estimada_{c}"] = True
                    sem_preco = True
                row[f"me_{c}"] = q * p if p is not None else None
                if p is not None:
                    me_total += q * p
                else:
                    conhecido = False
            row["me_documental"] = me_total if conhecido else None
            # série reconstruída (diagnóstico): mesma âncora, tesouraria e preços; movimentos publicados depois de a incluídos
            me_r = 0.0 if conhecido else None
            for esp_, cls_ in (("ON", ("ON",)), ("PN", ("PN", "PNA", "PNB", "PNC", "PND"))):
                if me_r is None:
                    break
                me_e = sum((row.get(f"me_{c}") or 0.0) for c in cls_)
                ci, cr = row.get(f"circ_{esp_}"), row.get(f"circ_reconstruida_{esp_}", row.get(f"circ_{esp_}"))
                if ci is None or cr is None:
                    me_r = None if (ci or 0) > 0 or (cr or 0) > 0 else me_r
                elif ci > 0:
                    me_r += me_e * cr / ci
                elif cr > 0:
                    me_r = None            # sem preço por ação comprovado para converter (espécie zerada na série comprovada)
            row["me_reconstruida"] = me_r
            row["quantidade_comprovada_completa"] = bool(conhecido and (row.get("n_mov_nao_comprovados_ON") or 0) + (row.get("n_mov_nao_comprovados_PN") or 0) == 0)
            if _cm0.FLUXOS_CURADOS is not None:
                row["aumento_curado_em_duvida_na_ancora"] = duv_h
                if duv_h:
                    row["quantidade_comprovada_completa"] = False
            # v2.16 (D18): fluxo de incorporação aplicado pela vigência e publicado depois da data de informação -> não comprovado na data
            tard_ = [t_ for t_ in inc_tardio if t_[0] == ent and ANC.get(t_[1]) is not None and ANC[t_[1]]["ref"] < t_[2] <= d and (t_[3] is None or t_[3] > a)]
            row["fluxo_incorporacao_pela_vigencia"] = bool(tard_)
            if tard_:
                row["quantidade_comprovada_completa"] = False
            if CONTEMP and _cm0.MOVIMENTO_SEM_DOCUMENTO_NA:
                # aumento ou redução com data até d que só um FRE entregue depois de a registra, sem documento da época: acima do limite a linha fica sem valor, com a causa
                # e a data da prova (a entrega do FRE); até o limite, fica o valor com a marca (quantidade_comprovada_completa falsa)
                nc_ = [x_ for e_ in ("ON", "PN") for x_ in (INFO.get(e_) or {}).get("nao_comprovados", [])]
                rz_ = razao_movimento_sem_documento([(sum((row.get(f"me_{c}") or 0.0) for c in cls_), row.get(f"circ_{e_}"), row.get(f"circ_reconstruida_{e_}", row.get(f"circ_{e_}")))
                                                     for e_, cls_ in (("ON", ("ON",)), ("PN", ("PN", "PNA", "PNB", "PNC", "PND")))]) if nc_ and conhecido else None
                fora_ = rz_ is not None and rz_ > 1 + LIMITE_MOVIMENTO_SEM_DOCUMENTO
                row["movimento_sem_documento_razao"] = rz_
                row["movimento_sem_documento_data_prova"] = max((x_[-1] for x_ in nc_ if x_[-1] is not None), default=None) if fora_ else None
                row["movimento_sem_documento_valor_retirado"] = row["me_documental"] if fora_ else None
                row["causa_sem_valor"] = "movimento_de_capital_registrado_so_em_fre_posterior" if fora_ else None
                if fora_:
                    row["me_documental"], conhecido = None, False
            if CONTEMP and _cm0.QUANTIDADES_CURADAS is not None:
                pq_, tq_, rq_ = prova_da_mudanca_sem_data(QUANT_D.get(ent, ()), d, a)
                row["mudanca_sem_data_data_prova"], row["mudanca_sem_data_prova_posterior"] = pq_, pq_ is not None
                if pq_ is not None:
                    row["quantidade_comprovada_completa"] = False
                    # mesmo limite do MOVIMENTO_SEM_DOCUMENTO_NA (cartão de 21/12/2026 23:18 UTC): total escrito mais de 20% diferente do da linha, sem data nem divisão provadas
                    rz_ = razao_da_mudanca_sem_data(tq_, {e_: row.get(f"emitidas_{e_}") for e_ in ("ON", "PN")}, eventos.get(ent, []), d, rq_)
                    if _cm0.MOVIMENTO_SEM_DOCUMENTO_NA and conhecido and rz_ is not None and rz_ > 1 + LIMITE_MOVIMENTO_SEM_DOCUMENTO:
                        row["movimento_sem_documento_razao"], row["movimento_sem_documento_data_prova"] = rz_, pq_
                        row["movimento_sem_documento_valor_retirado"], row["causa_sem_valor"] = row["me_documental"], "mudanca_de_capital_sem_data_ou_divisao_provada"
                        row["me_documental"], conhecido = None, False
            if CONTEMP and _cm0.QUANTIDADE_DESMENTIDA_DEPOIS:
                dm_ = {e_: v_ for e_, v_ in DESM.items() if v_ is not None}
                rz_ = razao_movimento_sem_documento([(sum((row.get(f"me_{c}") or 0.0) for c in cls_), row.get(f"circ_{e_}"),
                                                      (row.get(f"circ_{e_}") or 0.0) + dm_[e_][0] - (row.get(f"emitidas_{e_}") or 0.0) if e_ in dm_ else row.get(f"circ_{e_}"))
                                                     for e_, cls_ in (("ON", ("ON",)), ("PN", ("PN", "PNA", "PNB", "PNC", "PND")))]) if dm_ and conhecido else None
                row["quantidade_desmentida_razao"] = rz_
                row["quantidade_desmentida_confirmada"] = all(v_[2] for v_ in dm_.values()) if dm_ else None
                row["quantidade_desmentida_prova"] = ("so_fre" if any(v_[3] == "so_fre" for v_ in dm_.values()) else "posicao") if dm_ else None
                row["quantidade_desmentida_doc"] = ";".join(sorted({str(v_[1]["doc_id"]) for v_ in dm_.values()})) or None
                row["quantidade_desmentida_data_prova"] = max((v_[1]["pub"] for v_ in dm_.values()), default=None)
                for e_ in ("ON", "PN"):                    # só marca, para o ato ser lido: documento que desmentia, ITR/DFP que anulou e razão das quantidades
                    is_ = (ISENTO.get(e_) or [None])[0]
                    row[f"quantidade_desmentida_anulada_{e_}"] = f"{is_[0]['doc_id']}>{is_[1]['doc_id']}" if is_ else None
                    row[f"quantidade_desmentida_anulada_razao_{e_}"] = is_[2] if is_ else None
                if rz_ is not None:
                    row["quantidade_comprovada_completa"] = False
                    if rz_ > 1 + LIMITE_MOVIMENTO_SEM_DOCUMENTO and row["quantidade_desmentida_confirmada"]:
                        row["movimento_sem_documento_valor_retirado"], row["causa_sem_valor"] = row["me_documental"], (
                            "quantidade_desmentida_so_por_fre_posterior" if row["quantidade_desmentida_prova"] == "so_fre" else "quantidade_desmentida_por_documento_posterior")
                        row["me_documental"], conhecido = None, False
            if CONTEMP and _cm0.MOVIMENTO_SEM_DOCUMENTO_NA and row["me_documental"] is None and row.get("causa_sem_valor") is None:
                # linha sem valor porque a tesouraria de uma espécie não tem documento que a prove: a causa da espécie vira a causa da linha (só preenche a coluna)
                ct_ = [row[f"tesouraria_para_leitura_{e_}"] for e_ in ("ON", "PN") if row.get(f"estado_{e_}") == "indeterminado" and row.get(f"tesouraria_para_leitura_{e_}")]
                if ct_:
                    row["causa_sem_valor"] = ct_[0] if ct_[0].startswith("tesouraria_") else f"tesouraria_{ct_[0]}"
            row["classe_sem_preco_valida"] = sem_preco
            row["tem_documento"] = bool(conhecido and (row.get("q_ON") or 0) + (row.get("q_PN_total") or 0) > 0)
            row["mktcap_serie_v2"] = mcd.get((cid, am))
            if mcd_sem is not None:
                row["mktcap_serie_sem_curados"] = mcd_sem.get((cid, am))
            row["idade_doc_max_dias"] = max([row[k] for k in ("idade_ON", "idade_PN") if row.get(k) is not None], default=None)
            row["sem_tesouraria_publicada"] = bool(row.get("sem_tes_ON") or row.get("sem_tes_PN"))
            # v2.17 (DECLARACOES_V2_17.md, D27): tesouraria PUBLICADA x tesouraria SEM INCERTEZA CONHECIDA (registro v217, superada, classe extinta reclassificada, capa
            # líquida D14 não verificada). Espécie com zero ações emitidas não é penalizada; espécie com quantidade desconhecida não certifica a linha
            mot_t, ok_t = [], True
            for esp in ("ON", "PN"):
                et_, est_ = row.get(f"emitidas_{esp}"), row.get(f"estado_{esp}")
                if et_ is not None and et_ > 0:
                    pub_t = not row.get(f"sem_tes_{esp}", False) and not row.get(f"tesouraria_superada_desconsiderada_{esp}")
                    m_ = [c_ for (i0, i1, c_) in tes_inc.get((ent, esp), []) if i0 <= am <= i1]
                    if row.get(f"tesouraria_superada_desconsiderada_{esp}"):
                        m_.append("tesouraria_superada_desconsiderada")
                    if row.get(f"tesouraria_indeterminada_{esp}"):
                        m_.append("tesouraria_indeterminada_na_conversao")      # v2.21 (D55b)
                    if row.get("tesouraria_classe_extinta_reclassificada"):
                        m_.append("tesouraria_de_classe_extinta_reclassificada")
                    if row.get(f"capa_liquida_de_tesouraria_{esp}") and (ent, str(row.get(f"doc_{esp}")), "D14") not in VERIF:
                        m_.append("capa_liquida_D14_inferida")
                    row[f"tesouraria_publicada_{esp}"] = pub_t
                    row[f"tesouraria_sem_incerteza_conhecida_{esp}"] = bool(pub_t and not m_)
                    if m_:
                        mot_t.append(f"{esp}: " + ", ".join(m_))
                    ok_t = ok_t and pub_t and not m_
                else:
                    row[f"tesouraria_publicada_{esp}"] = row[f"tesouraria_sem_incerteza_conhecida_{esp}"] = None
                    if not (est_ in ("zero_documentado", "classe_inexistente") or et_ == 0):
                        ok_t = False
            row["tesouraria_sem_incerteza_conhecida"] = ok_t
            row["motivo_incerteza_tesouraria"] = "; ".join(mot_t) or None
            # v2.17 (D28): status da reconciliação da âncora por espécie — a ausência de reconciliação não certifica
            for esp in ("ON", "PN"):
                rc_ = row.get(f"recon_anterior_{esp}")
                row[f"recon_status_{esp}"] = ("reconciliada" if rc_ is True else "nao_reconciliada" if rc_ is False
                                              else "nao_aplicavel" if row.get(f"estado_{esp}") in ("zero_documentado", "classe_inexistente")
                                              # v2.18 (D32): sem documento anterior e reconciliada com o documento SEGUINTE (evidência posterior)
                                              else "reconciliada_com_seguinte" if row.get(f"recon_seguinte_{esp}") is True else "sem_reconciliacao_disponivel")
            row.pop("circ_classes_ON", None)
            row.pop("circ_classes_PN", None)
            if CONTEMP and _cm0.FRE_DESMENTIDO_PELO_SEGUINTE:
                # revisão do PR 117 (N4): a marca vale só na linha em que o FRE seria o documento usado, e não em toda a janela da companhia entre a entrega e a
                # prova. Prova posterior: o FRE desmentido é um dos que só o registro da principal tira no corte vigente (o registro do próprio corte não o
                # tiraria: a saída depende da prova posterior) e a seleção da âncora com os FRE que só a principal tira o escolhe em alguma espécie. Confirmação posterior: a
                # âncora de alguma espécie é o próprio FRE confirmado depois
                docs_ = {str(row.get(f"doc_{e_}")) for e_ in ("ON", "PN") if row.get(f"doc_{e_}") is not None}
                row.update(marcas_fre_posterior(DES_P.get(ent, []), CONF_P.get(ent, []), SOP.get(ent), a, set(ANC_ALL.values()) - {None}, docs_, SOC.get(ent)))
            if CONTEMP and _cm0.CONVERSAO_DESMENTIDA_PELO_BALANCO:
                cd_ = max((p_ for v_, p_ in CONV_DESM.get(ent, []) if p_ > a and any(x_ is not None and x_["ref"] < v_ <= d for x_ in ANC.values())), default=None)
                row["conversao_desmentida_data_prova"], row["conversao_desmentida_prova_posterior"] = cd_, cd_ is not None
            if CONTEMP and _cm0.LEITURAS_CURADAS is not None:
                pc_ = prova_da_leitura_corrigida(LEIT_P, ent, {e_: x_.get("doc_id") for e_, x_ in ANC.items() if x_ is not None}, a)
                row["leitura_corrigida_data_prova"], row["leitura_corrigida_prova_posterior"] = pc_, pc_ is not None
            if _cm0.REAPRESENTACAO_ANTIGA_NAO_CONDENA:                    # fase E (E5av): a âncora só sobreviveu à triagem porque o balanço antigo reapresentado não a condena
                for e_ in ("ON", "PN"):
                    x_ = ANC.get(e_) or {}
                    row[f"ancora_livrada_da_triagem_{e_}"], row[f"ancora_livrada_para_leitura_{e_}"] = x_.get("livrado"), x_.get("livrado_leitura")
            if DESC_HIT:
                row["leitura_descartada_data_prova"], row["leitura_descartada_prova_posterior"] = max(DESC_HIT), True
            if NAO_HOUVE:
                pn_ = prova_do_que_nao_houve(NAO_HOUVE.get(ent, ()), {e_: x_["ref"] for e_, x_ in ANC.items() if x_ is not None}, a, d)
                row["movimento_que_nao_houve_data_prova"], row["movimento_que_nao_houve_prova_posterior"] = pn_, pn_ is not None
            if DIST_HIT:
                row["fre_rad_distribuicao_data_prova"], row["fre_rad_distribuicao_prova_posterior"] = max(DIST_HIT), True
            linhas.append(row)
        out = pl.DataFrame(linhas, infer_schema_length=None).sort("company_id", "d", "finalidade")
        if gravar:
            E.gravar(out, "capitalizacao_documental")
            if _cm.TESOURARIA_SEM_O_CANCELADO:                # revisão do PR 152 (M3): o ato curado que não age em nenhuma linha (n_linhas = 0) fica à vista
                E.gravar(pl.DataFrame([{"company_id": k_[0], "especie": k_[1], "documento": c_["doc"], "ref_tesouraria": c_["ref"], "quantidade": c_["q"],
                                        "n_linhas": CANCELADOS_USO.get((*k_, c_["doc"], c_["ref"]), 0)} for k_, v_ in sorted(CANCELADOS.items()) for c_ in v_],
                                      schema={"company_id": pl.String, "especie": pl.String, "documento": pl.String, "ref_tesouraria": pl.Date, "quantidade": pl.Float64, "n_linhas": pl.Int64}),
                         "cancelamentos_curados_uso")
        if not gravar:
            return out
        print("requisições:", out.height, "| com documento:", int(out["tem_documento"].sum()), "| estados ON:", out["estado_ON"].value_counts().to_dicts(), "| estados PN:", out["estado_PN"].value_counts().to_dicts())
        return out


if __name__ == "__main__":
    main()
