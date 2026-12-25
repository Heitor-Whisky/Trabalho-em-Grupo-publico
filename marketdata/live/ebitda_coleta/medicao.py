"""A coleta do EBITDA divulgado no pacote: o contrato de uma linha (validar) e a medição do erro contra o calculado (medir).

Veio de versionado/audits/ebitda_divulgado_calibracao_20261129/ferramentas/medir_erro.py (a 6a), sem mudar nenhuma regra: só a forma de carregar
rotulos e ponderacao mudou, e validar aceita uma linha sem amostra (o catálogo do juiz não tem sorteio). O contrato das colunas está em
FORMATO_COLETA.md, na mesma pasta da 6a. A cópia de pesquisa fica como registro da 6a; este módulo é o que o programa usa.

  python -I -X utf8 -m marketdata.live.ebitda_coleta chaves amostra.csv chaves.csv
      exporta SO as chaves, sem nenhum valor calculado; e o arquivo que o leitor usa
  python -I -X utf8 -m marketdata.live.ebitda_coleta medir coleta.csv amostra.csv --saida pasta [--parcial] [--limite-reais 1000000]
      sem --parcial, recusa medir enquanto houver leitura pendente ou reprovada (protege a leitura cega)
      com --ponderar <pasta dos pesos> --insumos <pasta de insumos_ponderacao.json>, grava tambem os arquivos ponderado_* (ponderacao.py).
      As saidas sem pesos nao mudam. Com qualquer pendencia nao ha resultado ponderado, nem com --parcial

Erro = (calculado - divulgado) / |divulgado|. Positivo: o calculado esta ACIMA do divulgado, inclusive com EBITDA negativo.
Perto de zero: |divulgado| < max(limite, 50 passos de arredondamento da unidade impressa). Sai dos percentis, mas e contado,
com a diferenca em R$. O fator 50 faz o arredondamento sozinho nao passar de 1%. Sinais opostos ficam nos percentis e sao
contados. Os percentis sao lineares. Nenhuma vaga some: vagas = sem leitura + sem referencia + sem calculado + perto de zero + medidas.
"""
import argparse
import csv
import re
import statistics
import sys
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path

from marketdata.live.ebitda_coleta import rotulos

normal, ler_unidade, AJUSTE = rotulos.normal, rotulos.ler_unidade, rotulos.AJUSTE


def modulo_ponderar():  # PESOS: so carrega (com o numpy) quando pedido
    from marketdata.live.ebitda_coleta import ponderacao
    return ponderacao


PARCELAS = ['lucro_liquido', 'tributos', 'resultado_financeiro', 'dda', 'outros']
COLUNAS = (['company_id', 'companhia', 'exercicio', 'estrato', 'papel', 'situacao', 'motivo_falta', 'substitui_company_id',
            'substitui_exercicio', 'tipo_documento', 'protocolo', 'sha256', 'pagina', 'escopo', 'periodo', 'coluna_literal',
            'unidade_literal', 'unidade', 'cvm_rotulo_literal', 'cvm_nota_literal', 'cvm_valor_impresso', 'cvm_valor_reais', 'cvm_fundamento',
            'ajustado_presenca', 'ajustado_pagina', 'ajustado_rotulo_literal', 'ajustado_valor_impresso', 'ajustado_unidade_literal', 'ajustado_unidade',
            'ajustado_valor_reais', 'ajustes_literal', 'conciliacao_pagina', 'conciliacao_convencao']
           + [f'{p}_{s}' for p in PARCELAS for s in ('rotulo_literal', 'impresso', 'reais')]
           + ['conciliacao_fecha', 'lido_por', 'lido_em', 'conferido_por', 'conferencia', 'observacao'])
CAMPOS_CONCILIACAO = ['conciliacao_pagina', 'conciliacao_convencao'] + [f'{p}_{s}' for p in PARCELAS for s in ('rotulo_literal', 'impresso', 'reais')]
CHAVES = ['company_id', 'companhia', 'exercicio', 'estrato', 'papel', 'ordem_no_estrato']
MOTIVOS = {'sem_documento', 'arquivo_nao_e_pdf', 'pdf_sem_texto', 'sem_ebitda', 'so_margem', 'so_trimestre', 'sem_consolidado',
           'escopo_nao_identificado', 'periodo_nao_identificado', 'unidade_nao_identificada', 'valores_conflitantes',
           'valor_ilegivel', 'outro'}
FATOR = {'reais': 1, 'mil': 10**3, 'milhoes': 10**6, 'bilhoes': 10**9}
# A3 (29/11/2026): um campo com problema nao anula o outro. No ajustado, o estado diz o problema e o resto fica vazio.
# No cvm nao ha estado: os campos cvm_* ficam vazios e o motivo vai em observacao
PRESENCAS = ('sim', 'nao', 'conflito', 'sem_prova')
AJUSTADO_COM_PROBLEMA = ('conflito', 'sem_prova')
TEXTO_CORRIDO = 'D06: texto corrido'  # D06 (29/11/2026): so este texto exato em observacao permite coluna_literal vazia
# H17 (30/11/2026): so este texto exato em observacao, com o campo, torna negativo um numero impresso sem sinal
NEGATIVO_EM_PALAVRAS = 'H17: negativo em palavras ({})'  # (cvm) ou (ajustado)
# V15-01 (06/12/2026, DECISAO_V15_01.md): a frase dos controladores vale pelo que o documento mostra, mesmo sem a
# palavra no rotulo da conta. O programa so ve o rotulo; com esta frase citada em observacao, aceita nao_verificavel
# onde a conta refeita da 'sim'. Nao vale para nenhum outro resultado da conta.
FRASE_CONTROLADORES = 'a conta não serve de prova quando parte do lucro atribuído aos controladores'
CAMPOS_AJUSTADO = [c for c in COLUNAS if c.startswith('ajustado_') and c != 'ajustado_presenca'] + ['ajustes_literal']
FUNDAMENTOS = {'declarado', 'conciliacao', 'rotulo_sem_qualificador'}
CONFERENCIAS = {'segunda_leitura_na_pagina', 'imagem_da_pagina'}
MEDIDAS = ['validado', 'estimado', 'validado_ou_estimado', 'ebit_mais_dva', 'ebit_mais_dfc',
           'ebit_mais_dva_pareado', 'ebit_mais_dfc_pareado']
REFERENCIAS = ['cvm', 'cvm_sem_prova', 'ajustado']
RODADAS = {'bloco8_3': '', 'dfc2': '_dfc2'}
GERAL = 'TODOS_NAO_PONDERADO'


def ler_numero(texto, unidade, traco_zero=False):
    """Numero no formato brasileiro -> (valor em R$, passo de arredondamento em R$). Formato ambiguo e erro, nunca palpite."""
    if unidade not in FATOR:
        raise ValueError(f'unidade invalida: {unidade!r}')
    t = (texto or '').strip().replace('−', '-').replace('–', '-').replace('—', '-')
    # so saem espacos que nao mudam o numero: nas bordas, depois de R$ e junto aos parenteses. "300 1234" e "- 7" sao
    # recusados: podem ser duas colunas (o traco sozinho e uma coluna vazia)
    t = re.sub(r'^(-?|\(\s*)R\$\s*', r'\1', t)
    if traco_zero and re.fullmatch(r'-|\(\s*-\s*\)', t):
        return Decimal(0), Decimal(0)
    dentro = re.fullmatch(r'\(\s*(.*?)\s*\)', t)
    par = bool(dentro)
    t = dentro[1] if dentro else t
    menos = t.startswith('-')
    t = t[1:] if menos else t
    if par and menos or not re.fullmatch(r'(\d{1,3}(\.\d{3})+|\d+)(,\d+)?', t):
        raise ValueError(f'numero fora do formato brasileiro: {texto!r}')
    casas = len(t.partition(',')[2])
    if casas == 3 and '.' not in t and unidade != 'bilhoes':
        raise ValueError(f'ambiguo (virgula decimal ou de milhar?): {texto!r}')
    fator = Decimal(FATOR[unidade])
    v = Decimal(t.replace('.', '').replace(',', '.')) * fator
    return (-v if par or menos else v), fator * Decimal(10) ** -casas


def ler_campo(r, tipo):
    """(valor em R$, passo) do valor impresso do campo. validar, conciliar e referencia usam esta leitura, para o sinal nao mudar
    entre elas. Com o aviso de H17, o numero impresso sem sinal vira negativo; com sinal ou zero, o aviso e erro."""
    v, passo = ler_numero(r[f'{tipo}_valor_impresso'], r['ajustado_unidade'] or r['unidade'] if tipo == 'ajustado' else r['unidade'])
    if NEGATIVO_EM_PALAVRAS.format(tipo) not in r['observacao']:
        return v, passo
    if v <= 0:
        raise ValueError(f'{tipo}: aviso de H17 com numero impresso que ja e negativo ou zero')
    return -v, passo


def ler_tabela(caminho, exigidas):
    with open(caminho, encoding='utf-8-sig', newline='') as f:
        r = csv.DictReader(f)
        falta = [c for c in exigidas if c not in (r.fieldnames or [])]
        if falta:
            raise SystemExit(f'ERRO: {Path(caminho).name} sem as colunas {falta}')
        return [{k: (v or '').strip() for k, v in linha.items() if k} for linha in r]


def por_chave(linhas, nome):
    saida = {}
    for r in linhas:
        k = (r['company_id'], r['exercicio'])
        if k in saida:
            raise SystemExit(f'ERRO: chave repetida em {nome}: {k}')
        saida[k] = r
    return saida


def gravar(caminho, regs, campos):
    with open(caminho, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, campos)
        w.writeheader()
        w.writerows(regs)


def somar(texto, unidade):
    """Varias linhas da mesma parcela vem separadas por ' ; '. Devolve soma, passo e quantidade."""
    v = [ler_numero(p, unidade, traco_zero=True) for p in texto.split(';')]
    return sum(a for a, _ in v), max(b for _, b in v), len(v)


def tem_outros(r):
    """Alguma linha de outros_* diferente de zero? Olha uma por uma: duas que se anulam continuam sendo ajustes."""
    return bool(r['outros_impresso']) and any(ler_numero(p, r['unidade'], traco_zero=True)[0] for p in r['outros_impresso'].split(';'))


def duvidas_da_norma(r):
    return [d for p in PARCELAS[:4] if r[f'{p}_impresso'] for d in rotulos.duvidas_da_linha(p, r[f'{p}_rotulo_literal'])]


def conciliar(r, erros):
    """Refaz a conta do art. 3, I: so as quatro linhas. outros_* e conferido na forma, mas nunca ajuda a conta a fechar.
    Os sinais vem da convencao impressa, nunca da conta que faria a soma fechar."""
    partes, passos, n = {}, [], 0
    for p in PARCELAS:
        imp = r[f'{p}_impresso']
        if not imp:
            if r[f'{p}_reais']:
                erros.append(f'{p}_reais sem o valor impresso')
            continue
        if not r[f'{p}_rotulo_literal']:
            erros.append(f'{p} sem o rotulo literal')
        v, passo, q = somar(imp, r['unidade'])
        nomes = r[f'{p}_rotulo_literal'].split(';')
        if len(nomes) != q or not all(x.strip() for x in nomes):
            erros.append(f'{p}: cada valor precisa de um rotulo, na mesma ordem')
        if r['conciliacao_convencao'] == 'sinal_da_dre' and p != 'lucro_liquido':
            v = -v
        if r['conciliacao_convencao'] == 'mista':
            v = Decimal(r[f'{p}_reais'])
        elif not r[f'{p}_reais'] or Decimal(r[f'{p}_reais']) != v:
            erros.append(f'{p}_reais nao e o impresso vezes a unidade, com o sinal da convencao')
        if p != 'outros':
            partes[p] = v
            passos.append(passo)
            n += q
    faltam = [p for p in PARCELAS[:4] if p not in partes]
    sobra = [c for c in CAMPOS_CONCILIACAO if r[c]]
    if faltam and sobra:  # P6 (29/11/2026): conciliacao incompleta fica vazia, e as linhas vao em observacao
        erros.append(f'conciliacao incompleta (sem {", ".join(faltam)}): estes campos tem de ficar vazios: {", ".join(sobra)}')
    if faltam or not r['cvm_valor_impresso']:
        return 'nao_apresentada'
    if r['conciliacao_convencao'] not in ('somada_como_impressa', 'sinal_da_dre'):
        return 'nao_verificavel'
    total, passo = ler_campo(r, 'cvm')
    tolerancia = max(passos + [passo]) * (n + 1) / 2
    if tem_outros(r) or abs(sum(partes.values()) - total) > tolerancia:
        return 'nao'
    return 'nao_verificavel' if duvidas_da_norma(r) else 'sim'


def validar(r, a=None):
    """Problemas de uma linha da coleta diante do contrato. Lista vazia = aceita. Sem a linha da amostra (a = None), o estrato e o
    papel nao sao conferidos contra o sorteio: e o uso do catalogo do juiz (ebitda_divulgado.montar), que nao le a amostra."""
    e = []
    for c in ('estrato', 'papel') if a is not None else ():
        if r[c] != a[c]:
            e.append(f'{c} diferente do sorteio: {r[c]!r}')
    if not r['lido_por'] or not r['lido_em']:
        e.append('sem lido_por ou lido_em')
    if r['situacao'] == 'falta':
        if r['motivo_falta'] not in MOTIVOS:
            e.append(f"motivo_falta invalido: {r['motivo_falta']!r}")
        if r['motivo_falta'] == 'outro' and not r['observacao']:
            e.append('motivo outro sem observacao')
        if r['cvm_valor_impresso'] or r['ajustado_valor_impresso']:
            e.append('falta com valor preenchido')
        e += [f'{tipo}: aviso de H17 sem valor' for tipo in ('cvm', 'ajustado')
              if NEGATIVO_EM_PALAVRAS.format(tipo) in r['observacao']]
        return e
    if r['situacao'] != 'lido':
        return e + [f"situacao invalida: {r['situacao']!r}"]
    if r['motivo_falta']:
        e.append('lido com motivo_falta')
    if not re.fullmatch(r'[0-9a-f]{64}', r['sha256']):
        e.append('sha256 invalido')
    for c in ('tipo_documento', 'protocolo', 'coluna_literal', 'unidade_literal', 'conferido_por'):
        if not r[c] and not (c == 'coluna_literal' and TEXTO_CORRIDO in r['observacao']):
            e.append(f'{c} vazio')
    if r['conferencia'] not in CONFERENCIAS:
        e.append('conferencia invalida')
    if r['escopo'] not in ('consolidado', 'individual_unico'):
        e.append('escopo tem de ser consolidado ou individual_unico')
    if r['periodo'] != 'exercicio':
        e.append('periodo tem de ser exercicio (doze meses)')
    for campo in ('unidade', 'ajustado_unidade'):
        literal = r[f'{campo}_literal']
        if campo == 'ajustado_unidade' and not (literal or r[campo]):
            continue
        lida = ler_unidade(literal)
        if lida is None:
            e.append(f'{campo}_literal nao decide a unidade: {literal!r}')
        elif lida != r[campo]:
            e.append(f'{campo}: unidade diferente do texto impresso')
    if not (r['cvm_valor_impresso'] or r['ajustado_valor_impresso']):
        e.append('lido sem nenhum valor')
    if (r['ajustado_presenca'] == 'sim') != bool(r['ajustado_valor_impresso']) or r['ajustado_presenca'] not in PRESENCAS:
        e.append('ajustado_presenca nao combina com o valor ajustado')
    if r['ajustado_presenca'] in AJUSTADO_COM_PROBLEMA:  # A3
        sobra = [c for c in CAMPOS_AJUSTADO if r[c]]
        if sobra:
            e.append(f'ajustado com problema (A3): estes campos tem de ficar vazios: {", ".join(sobra)}')
        if not r['observacao']:
            e.append('ajustado com problema (A3) sem observacao')
    try:
        for tipo, pag in (('cvm', r['pagina']), ('ajustado', r['ajustado_pagina'])):
            imp, rea = r[f'{tipo}_valor_impresso'], r[f'{tipo}_valor_reais']
            if not imp:
                if NEGATIVO_EM_PALAVRAS.format(tipo) in r['observacao']:
                    e.append(f'{tipo}: aviso de H17 sem valor')
                if rea or r[f'{tipo}_rotulo_literal']:
                    e.append(f'{tipo}: rotulo ou valor em reais sem o valor impresso')
                continue
            if not rea or ler_campo(r, tipo)[0] != Decimal(rea):
                e.append(f'{tipo}_valor_reais nao e o impresso vezes a unidade')
            rot = rotulos.rotulo_sem_forma_aprovada(normal(r[f'{tipo}_rotulo_literal']))
            if not rotulos.EBITDA_ESTRITO.search(rot) or rotulos.SIGLA_PARECIDA.search(rot) or rotulos.PROPORCAO.search(rot):
                e.append(f'{tipo}: o rotulo nao e EBITDA/LAJIDA em valor')
            if not re.fullmatch(r'[1-9]\d*', pag):
                e.append(f'{tipo}: pagina do PDF invalida')
        fecha = conciliar(r, e)
        if r['conciliacao_fecha'] == 'nao_verificavel' and fecha == 'sim' and FRASE_CONTROLADORES in r['observacao']:
            pass  # V15-01
        elif r['conciliacao_fecha'] != fecha:
            e.append(f'conciliacao_fecha={r["conciliacao_fecha"]!r}, mas a conta refeita da {fecha!r}'
                     + ''.join(f' | {d}' for d in duvidas_da_norma(r)))
        outros = tem_outros(r)
    except (ValueError, ArithmeticError) as x:
        return e + [f'numero invalido: {x}']
    if r['cvm_valor_impresso']:
        rot = normal(r['cvm_rotulo_literal'])
        if AJUSTE.search(rotulos.rotulo_sem_forma_aprovada(rot)):
            e.append('rotulo com ajuste no campo cvm')
        if rotulos.OPERACOES.search(rot):
            e.append('rotulo de operacoes continuadas/descontinuadas no campo cvm (arts. 3 a 5)')
        if r['cvm_fundamento'] not in FUNDAMENTOS:
            e.append('cvm_fundamento invalido')
        if r['cvm_fundamento'] == 'conciliacao' and fecha != 'sim':
            e.append('fundamento conciliacao sem conta que fecha')
        if r['cvm_fundamento'] == 'declarado':
            if 'cvm' not in rot + ' ' + normal(r['cvm_nota_literal']):
                e.append('fundamento declarado sem CVM no rotulo nem na nota')
            elif not rotulos.declara_norma(r['cvm_rotulo_literal'], r['cvm_nota_literal']):
                e.append('fundamento declarado sem afirmacao clara da norma (negacao, duvida, ajuste ou outro ato)')
            if outros:
                e.append('fundamento declarado com linha de outros_* diferente de zero')
    elif r['cvm_fundamento']:
        e.append('cvm_fundamento sem valor')
    return e


def montar_vagas(coleta, amostra):
    """Uma vaga por titular. Devolve vagas, situacao de cada reserva, problemas e chaves fora da amostra."""
    problemas = [(k, m) for k, r in coleta.items() if k in amostra for m in validar(r, amostra[k])]
    fora = [k for k in coleta if k not in amostra]
    ruins = {k for k, _ in problemas}

    def reprovar(k, motivo):
        problemas.append((k, motivo))
        ruins.add(k)

    reservas = defaultdict(list)
    for k, a in amostra.items():
        if a['papel'] == 'reserva':
            reservas[a['estrato']].append(k)
        elif a['papel'] != 'titular':
            raise SystemExit(f'ERRO: papel desconhecido na amostra: {k}')
        elif k in coleta and (coleta[k]['substitui_company_id'] or coleta[k]['substitui_exercicio']):
            reprovar(k, 'titular nao substitui ninguem')
    usadas = defaultdict(list)
    for ks in reservas.values():
        ks.sort(key=lambda k: int(amostra[k]['ordem_no_estrato']))
        pulou = False
        for k in ks:
            if k not in coleta:
                pulou = True
                continue
            if pulou:
                reprovar(k, 'reserva fora da ordem do sorteio')
            t = (coleta[k]['substitui_company_id'], coleta[k]['substitui_exercicio'])
            if t not in amostra or amostra[t]['papel'] != 'titular' or amostra[t]['estrato'] != amostra[k]['estrato']:
                reprovar(k, 'substitui uma chave que nao e titular do mesmo estrato')
            elif t not in coleta or coleta[t]['situacao'] != 'falta':
                reprovar(k, 'substitui um titular que nao esta em falta')
            elif any(coleta[q]['situacao'] == 'lido' for q in usadas[t]):
                reprovar(k, 'o titular ja tem uma reserva lida')
            usadas[t].append(k)
    sit_reserva = {k: ('nao_usada' if k not in coleta else 'reprovada' if k in ruins else
                       'lida_usada' if coleta[k]['situacao'] == 'lido' else 'com_falta') for ks in reservas.values() for k in ks}
    vagas = []
    for k, a in amostra.items():
        if a['papel'] != 'titular':
            continue
        obs, motivo = None, ''
        if k not in coleta:
            sit = 'nao_coletado'
        elif k in ruins:
            sit = 'reprovada'
        elif coleta[k]['situacao'] == 'lido':
            sit, obs = 'titular_lido', k
        else:
            motivo = coleta[k]['motivo_falta']
            lida = [q for q in usadas[k] if sit_reserva[q] == 'lida_usada']
            livres = [q for q in reservas[a['estrato']] if sit_reserva[q] == 'nao_usada']
            if lida:
                sit, obs = 'reserva_lida', lida[0]
            elif any(q in ruins for q in usadas[k]):
                sit = 'reserva_reprovada'
            else:
                sit = 'substituicao_pendente' if livres else 'falta_sem_reserva'
        vagas.append({'titular': k, 'estrato': a['estrato'], 'situacao': sit, 'motivo': motivo, 'obs': obs})
    return vagas, sit_reserva, problemas, fora


def num(a, c):
    return Decimal(a[c]) if a[c] and a[c].lower() != 'nan' else None


def calculados(a, rodada):
    s = RODADAS[rodada]
    ebit, val, est = num(a, 'ebit_ttm' + s), num(a, 'ebitda_ttm' + s), num(a, 'ebitda_estimated_ttm' + s)
    dva, dfc = num(a, 'dda_dva_ttm' + s), num(a, 'dda_dfc_candidate_ttm' + s)
    nivel = 'validado' if val is not None else 'estimado' if est is not None else 'vazio'
    if a['nivel_' + rodada] != nivel:
        raise SystemExit(f"ERRO: nivel_{rodada} de {a['company_id']} nao combina com as colunas de valor")
    c = {'validado': val, 'estimado': est if nivel == 'estimado' else None,
         'validado_ou_estimado': val if val is not None else est,
         'ebit_mais_dva': None if ebit is None or dva is None else ebit + dva,
         'ebit_mais_dfc': None if ebit is None or dfc is None else ebit + dfc}
    par = c['ebit_mais_dva'] is not None and c['ebit_mais_dfc'] is not None
    c['ebit_mais_dva_pareado'] = c['ebit_mais_dva'] if par else None
    c['ebit_mais_dfc_pareado'] = c['ebit_mais_dfc'] if par else None
    return c


def referencia(r, qual):
    """(valor em R$, passo) da referencia pedida, ou None. Os tres tipos de referencia nunca se misturam."""
    if qual == 'ajustado':
        tipo = 'ajustado'
    else:
        tipo = 'cvm'
        if (r['cvm_fundamento'] == 'rotulo_sem_qualificador') != (qual == 'cvm_sem_prova'):
            return None
    return ler_campo(r, tipo) if r[f'{tipo}_valor_impresso'] else None


def campo_sem_valor(r, qual):
    """Por que um caso lido nao tem valor na referencia (A3). Vazio quando ha valor ou quando o ajustado nao existe no documento.
    'cvm_vazio' junta quem nao divulga o valor sem ajuste e quem tem problema nele: so a observacao separa os dois."""
    if qual == 'ajustado':
        return 'ajustado_' + r['ajustado_presenca'] if r['ajustado_presenca'] in AJUSTADO_COM_PROBLEMA else ''
    return '' if r['cvm_valor_impresso'] else 'cvm_vazio'


def percentil(v, p):
    v = sorted(v)
    if not v:
        return ''
    i = (len(v) - 1) * p
    b = int(i)
    return round(v[b] + (v[min(b + 1, len(v) - 1)] - v[b]) * (i - b), 12)


def resumir(itens):
    c = Counter(d['estado'] for d in itens)
    med = [d for d in itens if d['estado'] == 'medida']
    e = [d['erro_pct'] for d in med]
    ab = [abs(x) for x in e]
    zero = [abs(d['diferenca_reais']) for d in itens if d['estado'] == 'perto_de_zero']
    com_ref = c['sem_calculado'] + c['perto_de_zero'] + c['medida']
    r = {'vagas': len(itens), 'sem_leitura': c['sem_leitura'], 'sem_referencia': c['sem_referencia'],
         'sem_calculado': c['sem_calculado'], 'perto_de_zero': c['perto_de_zero'], 'medidas': len(med),
         'com_referencia': com_ref, 'com_calculado': com_ref - c['sem_calculado'],
         'cobertura_sobre_referencias': round((com_ref - c['sem_calculado']) / com_ref, 6) if com_ref else '',
         'por_reserva_nas_medidas': sum(d['por_reserva'] == 'sim' for d in med),
         'individual_nas_medidas': sum(d['escopo'] == 'individual_unico' for d in med),
         'divulgado_negativo_nas_medidas': sum(d['divulgado_reais'] < 0 for d in med),
         'sinais_opostos_nas_medidas': sum(d['sinais_opostos'] == 'sim' for d in med),
         'erro_mediano': percentil(e, .5), 'erro_p10': percentil(e, .1), 'erro_p90': percentil(e, .9),
         'abs_mediano': percentil(ab, .5), 'abs_p90': percentil(ab, .9),
         'ate_1pct': sum(x <= .01 for x in ab), 'ate_5pct': sum(x <= .05 for x in ab),
         'parcela_ate_1pct': round(sum(x <= .01 for x in ab) / len(ab), 6) if ab else '',
         'parcela_ate_5pct': round(sum(x <= .05 for x in ab) / len(ab), 6) if ab else '',
         'perto_de_zero_dif_abs_mediana_reais': statistics.median(zero) if zero else ''}
    if r['vagas'] != sum(r[k] for k in ('sem_leitura', 'sem_referencia', 'sem_calculado', 'perto_de_zero', 'medidas')):
        raise SystemExit('ERRO: a conta das vagas nao fecha')
    return r


def medir(coleta_csv, amostra_csv, saida, parcial=False, limite=1_000_000, ponderacao=None):
    """ponderacao: argumentos de ponderar.preparar (pasta e insumos), ou None."""
    saida = Path(saida)
    for velho in saida.glob('ponderado_*'):  # PESOS: nunca deixa resultado ponderado de outra rodada
        velho.unlink()
    exigidas = ['company_id', 'reference_date', 'estrato', 'papel', 'ordem_no_estrato'] + [
        c + s for s in RODADAS.values() for c in ('ebit_ttm', 'ebitda_ttm', 'ebitda_estimated_ttm', 'dda_dva_ttm', 'dda_dfc_candidate_ttm')
    ] + ['nivel_' + r for r in RODADAS]
    linhas = ler_tabela(amostra_csv, exigidas)
    for a in linhas:
        a['exercicio'] = a['reference_date'][:4]
    amostra = por_chave(linhas, 'amostra')
    pond = modulo_ponderar() if ponderacao else None  # PESOS: confere tudo antes de medir
    prep = pond.preparar(amostra, **ponderacao) if pond else None
    coleta = por_chave(ler_tabela(coleta_csv, COLUNAS), 'coleta')
    vagas, sit_reserva, problemas, fora = montar_vagas(coleta, amostra)
    saida.mkdir(parents=True, exist_ok=True)
    gravar(saida / 'validacao.csv', [{'company_id': k[0], 'exercicio': k[1], 'problema': m} for k, m in problemas]
           + [{'company_id': k[0], 'exercicio': k[1], 'problema': 'fora da amostra'} for k in fora], ['company_id', 'exercicio', 'problema'])
    cont = Counter()
    for v in vagas:
        cont['vaga', v['estrato'], v['situacao'], v['motivo']] += 1
    for v in vagas:  # A3: quem ocupa a vaga, mas ficou sem valor num dos campos, aparece contado
        r = coleta[v['obs']] if v['obs'] else None
        v['campo_sem_valor'] = {q: campo_sem_valor(r, q) for q in REFERENCIAS} if r else {}
        for s in {x for x in v['campo_sem_valor'].values() if x}:
            cont['campo_sem_valor', v['estrato'], s, ''] += 1
    for k, s in sit_reserva.items():
        cont['reserva', amostra[k]['estrato'], s, coleta[k]['motivo_falta'] if s == 'com_falta' else ''] += 1
    for k in fora:
        cont['linha_da_coleta', coleta[k]['estrato'], 'fora_da_amostra', ''] += 1
    mesma = sum(r['situacao'] == 'lido' and normal(r['lido_por']) == normal(r['conferido_por']) for r in coleta.values())
    cont['linha_da_coleta', GERAL, 'lido_e_conferido_pela_mesma_pessoa', ''] += mesma
    gravar(saida / 'contagens.csv', [{'conjunto': a, 'estrato': b, 'situacao': c, 'motivo_falta': d, 'n': n}
                                     for (a, b, c, d), n in sorted(cont.items())],
           ['conjunto', 'estrato', 'situacao', 'motivo_falta', 'n'])
    n = Counter(v['situacao'] for v in vagas)
    pend = {k: n[k] for k in ('nao_coletado', 'reprovada', 'reserva_reprovada', 'substituicao_pendente') if n[k]}
    if fora:
        pend['fora_da_amostra'] = len(fora)
    soltas = sum(s == 'reprovada' for s in sit_reserva.values())
    if soltas:
        pend['reservas_reprovadas'] = soltas
    if pend and not parcial:
        for velho in ('erro_por_estrato.csv', 'detalhe_por_vaga.csv'):
            (saida / velho).unlink(missing_ok=True)
        print('BLOQUEADO, coleta nao encerrada:', pend, '| veja validacao.csv e contagens.csv')
        return 3, None, None, vagas, problemas
    detalhe = []
    for v in vagas:
        k = v['obs']
        r, a = (coleta[k], amostra[k]) if k else (None, None)
        for rodada in RODADAS:
            calc = calculados(a, rodada) if k else {}
            for medida in MEDIDAS:
                for qual in REFERENCIAS:
                    ref = referencia(r, qual) if k else None
                    c = calc.get(medida)
                    d = {'titular': v['titular'][0], 'exercicio_titular': v['titular'][1], 'estrato': v['estrato'],
                         'situacao_vaga': v['situacao'], 'company_id': k[0] if k else '', 'exercicio': k[1] if k else '',
                         'por_reserva': 'sim' if v['situacao'] == 'reserva_lida' else 'nao', 'escopo': r['escopo'] if k else '',
                         'rodada': rodada, 'medida': medida, 'referencia': qual,
                         'divulgado_reais': ref[0] if ref else '', 'calculado_reais': '' if c is None else c,
                         'diferenca_reais': '', 'erro_pct': '', 'sinais_opostos': ''}
                    if not k:
                        d['estado'] = 'sem_leitura'
                    elif ref is None:
                        d['estado'] = 'sem_referencia'
                    elif c is None:
                        d['estado'] = 'sem_calculado'
                    else:
                        d['diferenca_reais'] = c - ref[0]
                        d['sinais_opostos'] = 'sim' if c * ref[0] < 0 else 'nao'
                        if ref[0] == 0 or abs(ref[0]) < max(Decimal(str(limite)), 50 * ref[1]):
                            d['estado'] = 'perto_de_zero'
                        else:
                            d['estado'] = 'medida'
                            d['erro_pct'] = round(float((c - ref[0]) / abs(ref[0])), 12)
                    detalhe.append(d)
    grupos = defaultdict(list)
    for d in detalhe:
        for e in (d['estrato'], GERAL):
            grupos[e, d['rodada'], d['medida'], d['referencia']].append(d)
    resumo = [dict(zip(('estrato', 'rodada', 'medida', 'referencia'), k)) | resumir(g) for k, g in sorted(grupos.items())]
    gravar(saida / 'detalhe_por_vaga.csv', detalhe, list(detalhe[0]))
    gravar(saida / 'erro_por_estrato.csv', resumo, list(resumo[0]))
    if pond and not pend:  # PESOS: so com todas as vagas resolvidas
        pond.ponderar(detalhe, vagas, amostra, prep, saida)
    print('PONDERADO:', 'gravado em ponderado_*.csv (principal: W1_principal)' if pond and not pend else
          'nao gerado, ha pendencias' if pond else 'nao pedido; o resumo sem pesos nao representa a base')
    print('PARCIAL, com pendencias:' if pend else 'Coleta encerrada.', pend or '')
    print('vagas:', dict(n), '| reservas:', dict(Counter(sit_reserva.values())), '| problemas:', len(problemas))
    return 0, resumo, detalhe, vagas, problemas


def exportar_chaves(amostra_csv, saida):
    linhas = ler_tabela(amostra_csv, ['company_id', 'name', 'reference_date', 'estrato', 'papel', 'ordem_no_estrato'])
    gravar(saida, [{'company_id': a['company_id'], 'companhia': a['name'], 'exercicio': a['reference_date'][:4],
                    'estrato': a['estrato'], 'papel': a['papel'], 'ordem_no_estrato': a['ordem_no_estrato']} for a in linhas], CHAVES)
    return len(linhas)


def main(argv=None):
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest='acao', required=True)
    q = sub.add_parser('chaves')
    q.add_argument('amostra')
    q.add_argument('saida')
    q = sub.add_parser('medir')
    q.add_argument('coleta')
    q.add_argument('amostra')
    q.add_argument('--saida', required=True)
    q.add_argument('--parcial', action='store_true')
    q.add_argument('--limite-reais', type=int, default=1_000_000)
    q.add_argument('--ponderar', metavar='PASTA', help='pasta com insumos_sorteio.json e os pesos')  # PESOS
    q.add_argument('--insumos', metavar='PASTA', help='com --ponderar: pasta com insumos_ponderacao.json e as populacoes (na 6a, ferramentas/)')
    q = sub.add_parser('montar', help='a coleta final a partir das duas leituras (montagem.py)')
    q.add_argument('--chaves', required=True)
    q.add_argument('--titulares', required=True, metavar='PASTA', help='pasta com lote_<N>/')
    q.add_argument('--reservas', metavar='PASTA')
    q.add_argument('--escolhidas', nargs='*', default=[], metavar='CSV', help='reservas escolhidas, um arquivo por rodada')
    q.add_argument('--remocoes', metavar='CSV')
    q.add_argument('--exame', metavar='PASTA', help='exame das duvidas: parte_*/proposta.csv e conferencia/conferencia.csv')
    q.add_argument('--saida', required=True, metavar='PASTA')
    a = p.parse_args(argv)
    if a.acao == 'montar':
        from marketdata.live.ebitda_coleta import montagem
        sys.exit(montagem.executar(a.saida, a.chaves, a.titulares, a.reservas, a.escolhidas, a.remocoes, a.exame))
    elif a.acao == 'chaves':
        print('chaves exportadas:', exportar_chaves(a.amostra, a.saida))
    else:
        if bool(a.ponderar) != bool(a.insumos):
            p.error('--ponderar e --insumos vao juntos')
        sys.exit(medir(a.coleta, a.amostra, a.saida, a.parcial, a.limite_reais,
                       {'pasta': a.ponderar, 'insumos': a.insumos} if a.ponderar else None)[0])


if __name__ == '__main__':
    main()
