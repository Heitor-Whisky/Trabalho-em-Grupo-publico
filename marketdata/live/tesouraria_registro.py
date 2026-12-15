"""Gerador do registro da tesouraria (fase E, E5; revisão do PR 110, M1): do veredito automático (``tesouraria_prova.decidir``) às entradas do
registro, com a trava da posição superada junto do veredito.

O mecanismo, em português simples: o veredito diz só se a escala da tesouraria do documento está certa. Uma posição de tesouraria pode estar na
escala certa e mesmo assim velha: outro documento, entregue antes da data da linha, já trazia uma posição mais recente e diferente (Metisa 008753,
FRE 7355: 235.517 PN de 31/12/2009, cancelada em 2010; Oi 011312, FRE 82968: 148 milhões de ON de 31/12/2017, vendidas em 2018). Liberar esse
documento calaria o controle numa linha que precisa de correção. Por isso a trava: se uma posição da mesma classe, com data posterior à do
documento e entregue até a data ``a`` da linha, difere da tesouraria que ficaria na linha por mais de ``limite_posicao_superada`` (relativo), a
proposta não entra e o documento vai para leitura (``posicao_superada_possivel``). A regra da T2 (vale a posição mais recente entregue até a data
da linha) é aplicada depois, por leitura, como na E5d.

Propostas:
- ``certa`` em todas as classes pendentes do documento e nenhum mês travado: entrada em ``tesouraria_conferida`` (por documento);
- ``escala_trocada``: uma linha do erro provado por mês, tesouraria verdadeira = tesouraria / 1000 nas classes suspeitas, depois = antes + soma
  (preço × (tesouraria da tabela − verdadeira)), com o preço que a tabela usou (me_classe / q_classe; sem quantidade, p_classe; sem ele e sem outra
  classe no valor, preco_mais_liquida); só onde a linha reconcilia (q = emitidas − tesouraria e me_documental = soma dos me_classe);
- o resto (``sem_prova``, ``outra_causa``, linha que não reconcilia, mês com outra classe pendente sem escala trocada) vai para leitura.
Nunca sobrescreve o registro: documento já conferido e mês já com linha de tesouraria não recebem proposta. Os leitores (índice, balanço, preços,
FRE do RAD) ficam no script de quem roda (``versionado/audits/fase_e_20261213/pc/parte_e5c/scripts``).
"""
from typing import Optional

CLASSES_ME = ("ON", "PN", "PNA", "PNB", "PNC", "PND")


def _difere(q: float, verdadeira: float, limite: float) -> bool:
    return abs(q - verdadeira) > limite * max(abs(verdadeira), 1.0)


def posicao_superada(posicoes: list, referencia: str, verdadeira: float, a: str, rule: dict) -> Optional[dict]:
    """``posicoes``: [{documento, data, entregue, quantidade}] da companhia e da classe (composição dos ITR/DFP com a entrega do índice e
    movimentação da tesouraria do RAD). ``referencia``: a data da posição do documento (tes_ref no FRE, dt_refer no ITR/DFP). Devolve a posição
    mais recente que supera a do documento até a data ``a`` da linha (data posterior à referência, entregue até ``a``, diferente da verdadeira por
    mais de ``limite_posicao_superada``), ou None."""
    ref, a = str(referencia)[:10], str(a)[:10]
    lim = rule["limite_posicao_superada"]
    cands = [p for p in posicoes if p.get("quantidade") is not None and str(p["data"])[:10] > ref and str(p["entregue"])[:10] <= a
             and _difere(p["quantidade"], verdadeira, lim)]
    return max(cands, key=lambda p: (str(p["data"])[:10], str(p["entregue"])[:10])) if cands else None


def referencia(v: dict) -> Optional[str]:
    """A data da posição de um veredito de ``decidir``: tes_ref no documento FRE, dt_refer no ITR/DFP."""
    return v.get("tes_ref") if v.get("tipo") == "FRE" else v.get("dt_refer")


def documento(vs: dict, meses: list, posicoes, rule: dict) -> dict:
    """A proposta de um documento. ``vs``: classe -> veredito de ``decidir`` das classes pendentes; ``meses``: [(ano_mes, classe, a)] das linhas
    pendentes que usam o documento; ``posicoes(classe)``: as posições datadas da classe. Devolve {proposta: conferida | leitura | linhas, travas,
    causa}; ``linhas`` quer dizer que a decisão é por mês (``linha``)."""
    vered = {v["veredito"] for v in vs.values()}
    if vered == {"certa"}:
        travas = []
        for mes, k, a in meses:
            ref = referencia(vs[k])
            if not ref:  # sem a data da posição a trava não pode ser conferida: falha fechada (revisão do PR 111, A1)
                return {"proposta": "leitura", "causa": "sem_data_da_posicao", "travas": travas}
            g = posicao_superada(posicoes(k), ref, vs[k]["tesouraria"], a, rule)
            travas.append((mes, k, g))
        if any(g for *_, g in travas):
            return {"proposta": "leitura", "causa": "posicao_superada_possivel", "travas": travas}
        return {"proposta": "conferida", "causa": "certa", "travas": travas}
    if "escala_trocada" in vered:
        return {"proposta": "linhas", "causa": "escala_trocada", "travas": []}
    return {"proposta": "leitura", "causa": "; ".join(sorted(f"{k}: {v['veredito']} ({v.get('causa')})" for k, v in vs.items())), "travas": []}


def _br(x: float, casas: int = 0) -> str:
    """Número no padrão brasileiro (27.151.000 e 27,151), como o resto do registro."""
    return f"{x:,.{casas}f}".replace(",", "#").replace(".", ",").replace("#", ".")


def _f(x) -> Optional[float]:
    try:
        x = float(x)
    except (TypeError, ValueError):
        return None
    return None if x != x else x


def linha(lin: dict, vs: dict, posicoes, rule: dict) -> dict:
    """O cálculo de um mês com classe em escala trocada. ``lin``: a linha mensal da tabela (me_documental, a, q_/emitidas_/tes_/me_/p_<classe>,
    preco_mais_liquida); ``vs``: classe -> veredito das classes pendentes do mês; ``posicoes(classe)``. Devolve {ok, delta, notas, fora,
    fora_do_valor, travas}: ok só se todas as classes pendentes são escala_trocada, a linha reconcilia e nenhuma posição supera a verdadeira."""
    me = _f(lin.get("me_documental"))
    out = {"ok": True, "delta": 0.0, "notas": [], "fora": [], "fora_do_valor": [], "travas": []}
    outras = sorted(k for k, v in vs.items() if v["veredito"] != "escala_trocada")
    if outras:  # a linha do erro provado resolve o mês inteiro no controle: não pode mascarar outra classe pendente
        out["fora"].append("outra classe pendente sem escala_trocada: " + ", ".join(f"{k} {vs[k]['veredito']}" for k in outras))
    soma = sum(_f(lin.get(f"me_{k}")) or 0.0 for k in CLASSES_ME)
    if me is None:
        out["fora"].append("me_documental NA")
    elif abs(soma - me) > 1e-6 * abs(me) + 0.01:
        out["fora"].append(f"me_documental {me} diferente da soma dos me_classe {soma}")
    for k, v in sorted(vs.items()):
        if v["veredito"] != "escala_trocada":
            continue
        q, e, tes, mek = (_f(lin.get(f"{x}_{k}")) for x in ("q", "emitidas", "tes", "me"))
        if tes is None:
            out["fora"].append(f"{k}: sem tesouraria na linha")
            continue
        verdadeira = tes / 1000
        ref = referencia(v)
        if not ref:
            out["fora"].append(f"{k}: sem a data da posição (a trava da posição superada não pode ser conferida)")
            continue
        g = posicao_superada(posicoes(k), ref, verdadeira, lin["a"], rule)
        if g:
            out["travas"].append(g | {"classe": k})
        nota = f"{k}: tesouraria {_br(tes)} para {_br(verdadeira, 3)}"
        if q == 0 and e is not None and e - tes > 0.5 and not mek:
            out["notas"].append(f"{nota}; a classe {k} tem q = 0 na linha (fora do valor de mercado): a correção não muda o valor")
            out["fora_do_valor"].append(k)
            continue
        if q is None or e is None or abs(q - (e - tes)) > 0.5:
            out["fora"].append(f"{k}: q {q} diferente de emitidas {e} - tesouraria {tes}")
            continue
        if q > 0:
            if mek is None:
                out["fora"].append(f"{k}: sem me_{k}")
                continue
            preco, origem = mek / q, f"me_{k}/q_{k}"
        else:
            pk, pml = _f(lin.get(f"p_{k}")), _f(lin.get("preco_mais_liquida"))
            outras_q = sum(_f(lin.get(f"q_{j}")) or 0.0 for j in CLASSES_ME if j != k)
            if pk is not None:
                preco, origem = pk, f"p_{k}"
            elif pml is not None and outras_q == 0:
                preco, origem = pml, "preco_mais_liquida"
            else:
                out["fora"].append(f"{k}: q = 0 e sem preço")
                continue
        out["delta"] += preco * (tes - verdadeira)
        out["notas"].append(f"{nota}; preço R$ {f'{preco:.6g}'.replace('.', ',')} ({origem})")
    out["ok"] = not out["fora"] and not out["travas"]
    return out
