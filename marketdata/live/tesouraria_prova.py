"""Tesouraria em escala trocada: prova automática pelo balanço e pelo FRE (fase E, E5; conferências T1 e T2 de 11 e 12/12/2026).

O mecanismo, em português simples: no formulário do ITR e da DFP a companhia digita, na mesma linha, as ações emitidas e as em tesouraria. Se digita
uma em milhares e a outra em unidades, a leitura deixa a tesouraria mil vezes maior (ou menor) do que é, e a quantidade em circulação errada. O
controle do pacote (``capitalizacao.tesouraria_escala_suspeita``) aponta o documento cuja tesouraria fica perto de mil vezes a do vizinho; mas uma
recompra de verdade tem a mesma cara, e o controle para a execução até que o documento seja lido (as 669 linhas da T1). Este módulo decide o
documento suspeito com duas provas que não dependem da linha digitada:

- **balanço**: a conta de ações em tesouraria do patrimônio líquido (2.03* com "tesouraria" no nome, as de nível mais alto, em R$), dividida pela
  quantidade em tesouraria de todas as classes do documento, dá o custo médio por ação. Calcula-se como está e com as classes suspeitas na
  alternativa (dividida ou multiplicada por mil); a prova sustenta o lado cujo custo, e só ele, cai na faixa de preço da ação (das séries aceitas
  das classes com tesouraria, nos ``anos_preco`` anos até a referência, do mínimo / ``folga_preco`` ao máximo × ``folga_preco``);
- **FRE**: o saldo de ações em tesouraria datado nas versões do FRE coletadas do RAD, dividido pelo capital da classe lido no mesmo trecho; só as
  versões entregues e as posições a até ``janela_dias`` da referência, fora o próprio documento; vale a observação decisiva de data mais próxima, e
  duas na mesma distância que discordam são conflito.

A composição do capital dos documentos vizinhos não decide: ela repete o erro do próprio formulário (a CEG 016616 e a Wetzel 011991 estavam com a
escala trocada em todos os documentos; a T2 achou no RAD o que a T1 dava como certo pela composição).

Veredito por documento e classe: ``outra_causa`` (tesouraria igual às emitidas, a até ``igual_emitidas``); ``certa`` (alguma prova sustenta como está
e nenhuma a alternativa); ``escala_trocada`` (o contrário); ``sem_prova`` (conflito, ou nenhuma prova). Sem prova, o documento continua parando a
execução até ser lido, como hoje. As constantes ficam em versionado/live/capitalizacao/tesouraria_prova.json.
"""
import json
from datetime import date, timedelta
from pathlib import Path
from typing import Callable, Optional

RULE = Path("versionado/live/capitalizacao/tesouraria_prova.json")
KEYS = {"version", "decisao", "faixa_grandeza", "janela_dias", "anos_preco", "folga_preco", "igual_emitidas", "janela_balanco_fre_dias",
        "limite_posicao_superada"}


def validate(rule: dict) -> dict:
    if not isinstance(rule, dict) or set(rule) != KEYS or not rule["version"]:
        raise ValueError(f"{RULE}: chaves esperadas {sorted(KEYS)}")
    lo, hi = rule["faixa_grandeza"]
    if not 0 < lo < 1 < hi:
        raise ValueError(f"{RULE}: faixa_grandeza [mínimo < 1 < máximo]")
    for k in ("janela_dias", "anos_preco", "janela_balanco_fre_dias"):
        if not isinstance(rule[k], int) or rule[k] <= 0:
            raise ValueError(f"{RULE}: {k} inteiro positivo")
    if not rule["folga_preco"] >= 1 or not 0 <= rule["igual_emitidas"] < 0.1 or not 0 <= rule["limite_posicao_superada"] < 0.1:
        raise ValueError(f"{RULE}: folga_preco >= 1; igual_emitidas e limite_posicao_superada entre 0 e 0,1")
    return rule


def settings(root) -> Optional[dict]:
    path = Path(root) / RULE
    return validate(json.loads(path.read_text("utf8"))) if path.exists() else None


def _d(s) -> date:
    return s if isinstance(s, date) else date.fromisoformat(str(s)[:10])


def mesma_grandeza(a, b, rule: dict) -> bool:
    lo, hi = rule["faixa_grandeza"]
    return a is not None and b is not None and b > 0 and lo <= a / b <= hi


def valor_tesouraria(linhas: list, versao=None) -> tuple:
    """(valor em R$, contas usadas, versão, demonstração) da tesouraria no PL de um balanço. ``linhas``: as contas 2.03* com "tesouraria" no nome
    do último exercício, {cons ('ind'/'con'), versao, cd, ds, vl, escala ('MIL'/'UNIDADE')}. Individual antes do consolidado; a versão do documento
    antes das outras; as contas de nível mais alto, somadas."""
    for cons in ("ind", "con"):
        x = [r for r in linhas if r["cons"] == cons]
        if not x:
            continue
        versoes = {str(r["versao"]) for r in x}
        v = str(versao) if versao is not None and str(versao) in versoes else max(versoes, key=int)
        x = [r for r in x if str(r["versao"]) == v]
        cds = [r["cd"] for r in x]
        topo = [r for r in x if not any(r["cd"] != o and r["cd"].startswith(o + ".") for o in cds)]
        val = abs(sum((r["vl"] or 0) * (1000 if str(r["escala"]).strip().upper() == "MIL" else 1) for r in topo))
        if val > 0:
            return val, topo, v, cons
    return None, [], None, None


def prova_balanco(valor: Optional[float], q_como_esta: float, q_alternativa: float, faixa: Optional[tuple], rule: dict) -> dict:
    """O custo médio como está e na alternativa contra a faixa de preço (mínimo, máximo) da ação. ``faixa``: None sem preço."""
    out = {"balanco_valor": valor, "q_como_esta": q_como_esta, "q_alternativa": q_alternativa}
    if not valor:
        return out | {"balanco": "sem_conta"}
    if not faixa:
        return out | {"balanco": "sem_preco"}
    if not q_como_esta or not q_alternativa:
        return out | {"balanco": "sem_quantidade"}
    lo, hi = faixa[0] / rule["folga_preco"], faixa[1] * rule["folga_preco"]
    a, b = lo <= valor / q_como_esta <= hi, lo <= valor / q_alternativa <= hi
    return out | {"balanco": "ambos" if a and b else "como_esta" if a else "alternativa" if b else "nenhum", "custo_como_esta": valor / q_como_esta,
                  "custo_alternativa": valor / q_alternativa, "faixa_lo": lo, "faixa_hi": hi}


def prova_fre(observacoes: list, documento: str, classe: str, referencia, fracao: float, fator: float, rule: dict) -> dict:
    """``observacoes``: as do FRE da companhia, {id, classe, data_posicao, entregue, fracao}. A observação decisiva de data mais próxima decide."""
    ref = _d(referencia)
    obs = []
    for o in observacoes:
        if o["classe"] != classe or str(o["id"]) == str(documento) or not o.get("data_posicao") or not o.get("entregue"):
            continue
        dp, de = _d(o["data_posicao"]), _d(o["entregue"])
        if abs((dp - ref).days) > rule["janela_dias"] or abs((de - ref).days) > rule["janela_dias"]:
            continue
        f = o.get("fracao")
        r = ("mesma" if mesma_grandeza(fracao, f, rule) else "alternativa" if mesma_grandeza(fracao * fator, f, rule) else "outra") if f else "sem_fracao"
        obs.append(o | {"distancia": abs((dp - ref).days), "resultado": r})
    dec = [o for o in obs if o["resultado"] in ("mesma", "alternativa")]
    if not dec:
        return {"fre": "sem_fre" if not obs else "sem_observacao_decisiva", "fre_observacoes": obs}
    m = min(o["distancia"] for o in dec)
    perto = [o for o in dec if o["distancia"] == m]
    rs = {o["resultado"] for o in perto}
    return {"fre": "conflito" if len(rs) > 1 else "como_esta" if rs == {"mesma"} else "alternativa", "fre_distancia": m, "fre_decisivas": perto,
            "fre_observacoes": obs}


def faixa_preco(precos: list, referencia, rule: dict) -> Optional[tuple]:
    """(mínimo, máximo) do preço por ação nos ``anos_preco`` anos até a referência. ``precos``: [(data, preço por ação)] das séries aceitas."""
    ref = _d(referencia)
    x = [p for dt, p in precos if ref - timedelta(days=365 * rule["anos_preco"] + 1) < _d(dt) <= ref and p and p > 0]
    return (min(x), max(x)) if x else None


def veredito(tesouraria: float, emitidas: float, fator: float, balanco: dict, fre: dict, rule: dict) -> dict:
    """O veredito de um documento e classe. ``fator``: 1/1000 no erro direto (tesouraria mil vezes maior), 1000 no contrário."""
    if fator < 1 and emitidas and abs(tesouraria / emitidas - 1) <= rule["igual_emitidas"]:
        return {"veredito": "outra_causa", "causa": "tesouraria_igual_as_emitidas"}
    provas = (("balanco", balanco.get("balanco")), ("fre", fre.get("fre")))
    como = [n for n, r in provas if r == "como_esta"]
    alt = [n for n, r in provas if r == "alternativa"]
    if como and not alt:
        return {"veredito": "certa", "causa": "sustentam: " + "+".join(como)}
    if alt and not como:
        # o FRE sozinho só prova a escala trocada na própria data: de outra data, a diferença pode ser recompra ou venda real (revisão do PR 110, A1)
        if alt == ["fre"] and fre.get("fre_distancia"):
            return {"veredito": "sem_prova", "causa": f"so_fre_de_outra_data: alternativa pelo FRE a {fre['fre_distancia']} dias, sem balanço"}
        return {"veredito": "escala_trocada", "causa": "sustentam: " + "+".join(alt)}
    if como and alt:
        return {"veredito": "sem_prova", "causa": f"conflito: como está por {'+'.join(como)}, alternativa por {'+'.join(alt)}"}
    return {"veredito": "sem_prova", "causa": "sem_evidencia: " + "; ".join(f"{n}: {r}" for n, r in provas)}


def decidir(alvo: dict, tes_doc: dict, suspeitas: set, balanco_linhas: Callable, precos: Callable, fre_obs: list, rule: dict) -> dict:
    """O veredito de um alvo {company_id, documento, classe, tesouraria, emitidas, fator, tipo, dt_refer, dt_receb, versao, tes_ref (documento FRE:
    a data da posição da tesouraria)}. ``tes_doc``: classe ->
    tesouraria do documento na tabela; ``suspeitas``: as classes suspeitas do documento; ``balanco_linhas(tipo, dt_refer)``: as linhas do balanço
    (FRE: o ITR/DFP de referência mais próxima de tes_ref, a até ``janela_balanco_fre_dias``; devolve (tipo, dt_refer, versao, linhas)); ``precos(classes)``:
    [(data, preço)] das séries aceitas das classes."""
    t, e, fator = alvo["tesouraria"], alvo["emitidas"], alvo["fator"]
    # documento FRE: a referência é a data da posição da tesouraria que a tabela leu (tes_ref), não a entrega; a entrega pode vir depois de uma
    # movimentação (Metisa 008753, FRE 7355: posição de 31/12/2009, entregue em 09/05/2011, depois do cancelamento de 2010; E5a). Sem tes_ref, o
    # FRE não decide (a posição sem data contra observações datadas é o defeito que a T1 corrigiu no passo 1b).
    ref = (alvo.get("tes_ref") or None) if alvo["tipo"] == "FRE" else alvo["dt_refer"]
    tipo, dtr, versao, linhas = balanco_linhas(alvo)
    val, topo, _, cons = valor_tesouraria(linhas, versao) if linhas else (None, [], None, None)
    sus = suspeitas if fator < 1 else {alvo["classe"]}
    q_como = sum(v or 0 for v in tes_doc.values())
    q_alt = sum((v or 0) * (fator if k in sus else 1) for k, v in tes_doc.items())
    classes = [k for k, v in tes_doc.items() if v]
    faixa = faixa_preco(precos(classes), dtr, rule) if classes and dtr else None
    b = prova_balanco(val, q_como, q_alt, faixa, rule) | {"balanco_documento": (tipo, dtr, versao, cons), "balanco_contas": topo, "faixa": faixa}
    f = ({"fre": "sem_emitidas"} if not e else {"fre": "sem_data_posicao"} if not ref else
         prova_fre(fre_obs, alvo["documento"], alvo["classe"], ref, t / e, fator, rule))
    return alvo | b | f | veredito(t, e, fator, b, f, rule)
