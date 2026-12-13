"""Monta a coleta final do EBITDA divulgado a partir das duas leituras de cada exercicio. So o coordenador roda.

  python -I -X utf8 montar_coleta.py            monta coleta.csv e decisoes.csv e confere com validar() e montar_vagas()
  python -I -X utf8 montar_coleta.py --teste    roda so os testes sinteticos das regras

Regras aplicadas (FORMATO_COLETA.md, regra das divergencias com J16a-d; DECISOES_N.md; DECISOES_S.md):
- a linha final parte da leitura A (A1 ou A2) e so perde campos: nenhum valor e escolhido, trocado ou posto;
- o que diverge vem de campos_que_divergem do comparador. O programa compara tambem valor, unidade efetiva, escopo,
  periodo, documento, situacao e presenca, e PARA com a lista se a diferenca mecanica nao estiver nos codigos;
- remocoes.csv traz as remocoes do exame das duvidas (conferido): cada linha e conferida contra proposta.csv
  (acao tira_*) e conferencia.csv (veredito confirma). As marcadas ja_fora tem de estar fora depois da regra;
- sem valor que sobre, a linha e falta `outro` e vai para a regra de reserva.
Nao le amostra.csv nem nenhum valor calculado: estrato, papel e ordem vem de ferramentas/chaves.csv.
"""
import csv, importlib.util, re, sys
from collections import Counter
from pathlib import Path

sys.dont_write_bytecode = True
AQUI = Path(__file__).resolve().parent
D = AQUI.parent
_spec = importlib.util.spec_from_file_location('medir_erro', D / 'ferramentas' / 'medir_erro.py')
me = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(me)

COLUNAS = me.COLUNAS
CVM = ['cvm_rotulo_literal', 'cvm_nota_literal', 'cvm_valor_impresso', 'cvm_valor_reais', 'cvm_fundamento']
CONTA = me.CAMPOS_CONCILIACAO
DOC = ['tipo_documento', 'protocolo', 'sha256']
COMUNS = ['pagina', 'escopo', 'periodo', 'coluna_literal', 'unidade_literal', 'unidade']
CODIGOS = ('linha', 'registro', 'conta', 'prova', 'cvm', 'ajustado')
COLUNA_AJ = re.compile(r'Coluna do ajustado: <<(.*?)>>', re.S)
CONFERENCIA = 'segunda_leitura_na_pagina'

TITULARES = [(n, D / 'leitura' / 'reaplicacao' / f'lote_{n:02d}') for n in range(1, 11)]
RESERVAS = sorted((int(p.name[5:]), p) for p in (D / 'leitura' / 'reservas').glob('lote_*')
                  if (p / 'comparacao' / 'comparacao.csv').exists())  # lote sem comparacao ainda nao entra


def escolhidas_todas():
    """Reservas escolhidas em todas as rodadas: reservas_escolhidas.csv (rodada 1) e reservas_rodada<N>.csv."""
    out = {}
    for p in [D / 'reservas_escolhidas.csv'] + sorted(D.glob('reservas_rodada*.csv')):
        for x in ler(p):
            k = (x['company_id'], x['exercicio'])
            if k in out:
                raise SystemExit(f'reserva escolhida duas vezes: {k}')
            out[k] = x
    return out


def ler(p):
    with open(p, encoding='utf-8-sig', newline='') as f:
        return list(csv.DictReader(f))


def norm(s):
    return ' '.join((s or '').split()).casefold()


def tem(r, tipo):
    return bool(r[f'{tipo}_valor_impresso'].strip())


def unidade_aj(r):
    return r['ajustado_unidade'] or r['unidade']


# ---------------------------------------------------------------- diferenca mecanica (so para conferir o comparador)
def codigos_mecanicos(a, b):
    """Codigos que a diferenca mecanica EXIGE. Rotulos nao entram (J16c e julgamento do comparador)."""
    if a['situacao'] != b['situacao']:
        return {'linha'}
    if a['situacao'] == 'falta':
        return set()
    if a['sha256'] != b['sha256']:
        return {'linha'}
    c = set()
    comum = any(a[k] != b[k] for k in ('escopo', 'periodo'))
    if tem(a, 'cvm') != tem(b, 'cvm') or (tem(a, 'cvm') and (a['cvm_valor_reais'] != b['cvm_valor_reais'] or comum)):
        c.add('cvm')
    if tem(a, 'ajustado') != tem(b, 'ajustado') or (tem(a, 'ajustado') and (
            a['ajustado_valor_reais'] != b['ajustado_valor_reais'] or unidade_aj(a) != unidade_aj(b) or comum)):
        c.add('ajustado')
    if tem(a, 'cvm') and tem(b, 'cvm') and 'cvm' not in c and a['cvm_fundamento'] != b['cvm_fundamento']:
        c.add('prova')
    return c


# ---------------------------------------------------------------- operacoes que so tiram
def tirar_conta(r):
    for k in CONTA:
        r[k] = ''
    r['conciliacao_fecha'] = 'nao_apresentada'
    if r['cvm_fundamento'] == 'conciliacao':
        r['cvm_fundamento'] = 'rotulo_sem_qualificador'


def tirar_ajustado(r):
    for k in me.CAMPOS_AJUSTADO:
        r[k] = ''
    r['ajustado_presenca'] = 'sem_prova'


def tirar_cvm(r, obs_a):
    """Regra das divergencias: o cvm sai; se o ajustado fica, a linha passa a usar os dados dele (leitura A)."""
    so_aj_antes = not tem(r, 'cvm')
    for k in CVM:
        r[k] = ''
    if not tem(r, 'ajustado'):
        return
    if not so_aj_antes:
        m = COLUNA_AJ.findall(obs_a)
        if len(m) != 1:
            raise ValueError('cvm sai e o ajustado fica, mas a leitura A nao tem um so "Coluna do ajustado: <<...>>"')
        titulo = m[0].strip()
        if titulo == 'texto corrido':
            r['coluna_literal'] = ''
            r['_d06'] = True
        else:
            r['coluna_literal'] = titulo
        if r['ajustado_unidade_literal'] or r['ajustado_unidade']:
            r['unidade_literal'], r['unidade'] = r['ajustado_unidade_literal'], r['ajustado_unidade']
    r['ajustado_unidade_literal'] = r['ajustado_unidade'] = ''
    r['pagina'] = ''
    for k in CONTA:
        r[k] = ''
    r['conciliacao_fecha'] = 'nao_apresentada'


def virar_falta(r, motivo):
    for k in COLUNAS:
        if k not in ('company_id', 'companhia', 'exercicio', 'estrato', 'papel', 'substitui_company_id', 'substitui_exercicio',
                     'lido_por', 'lido_em', 'conferido_por', 'conferencia', 'observacao', *DOC):
            r[k] = ''
    r['situacao'], r['motivo_falta'] = 'falta', motivo


# ---------------------------------------------------------------- observacao (J16d, ultimo item)
def limpar_avisos(texto, manter):
    """Tira os avisos exatos que nao podem ficar; diz, sem repetir o texto, que foram tirados."""
    tirados = []
    for aviso in (me.NEGATIVO_EM_PALAVRAS.format('cvm'), me.NEGATIVO_EM_PALAVRAS.format('ajustado'), me.TEXTO_CORRIDO):
        if aviso in texto and aviso not in manter:
            texto = texto.replace(aviso, '[aviso exato tirado na coleta final]')
            tirados.append(aviso)
    texto = COLUNA_AJ.sub(lambda m: m.group(0) if 'coluna' in manter else '[coluna do ajustado tirada na coleta final]', texto)
    return texto, tirados


def juntar_obs(r, a, b, motivos):
    manter = set()
    if r['situacao'] == 'lido':
        for tipo in ('cvm', 'ajustado'):
            aviso = me.NEGATIVO_EM_PALAVRAS.format(tipo)
            if tem(r, tipo) and aviso in a['observacao']:
                manter.add(aviso)
        if not r['coluna_literal'] and (me.TEXTO_CORRIDO in a['observacao'] or r.get('_d06')):
            manter.add(me.TEXTO_CORRIDO)
        if tem(r, 'cvm') and tem(r, 'ajustado'):
            manter.add('coluna')
    oa, _ = limpar_avisos(a['observacao'], manter)
    ob, _ = limpar_avisos(b['observacao'], manter - {'coluna'} - {me.NEGATIVO_EM_PALAVRAS.format(t) for t in ('cvm', 'ajustado')})
    partes = [f'Leitura A: {oa.strip()}' if oa.strip() else '', f'Leitura B: {ob.strip()}' if ob.strip() else '']
    if r.get('_d06') and me.TEXTO_CORRIDO not in oa:
        partes.append(me.TEXTO_CORRIDO)
    if motivos:
        partes.append('Coleta final: ' + '; '.join(motivos))
    return ' || '.join(p for p in partes if p)


# ---------------------------------------------------------------- regra das divergencias
def combinar(a, b, codigos, remocoes=()):
    """Linha final de um exercicio. a, b: linhas das leituras A e B; codigos: campos_que_divergem do comparador."""
    r = dict(a)
    motivos = []
    if a['situacao'] == 'falta' and b['situacao'] == 'falta':
        if a['motivo_falta'] != b['motivo_falta']:
            r['motivo_falta'] = 'outro'
            motivos.append(f"motivos de falta diferentes nas duas leituras ({a['motivo_falta']} e {b['motivo_falta']}): outro (J16d)")
        if any(a[k] != b[k] for k in DOC):
            for k in DOC:
                r[k] = ''
            motivos.append('documentos diferentes nas duas faltas: documento vazio')
    elif 'linha' in codigos:
        virar_falta(r, 'outro')
        if any(a[k] != b[k] for k in DOC):
            for k in DOC:
                r[k] = ''
        motivos.append('regra das divergências: as leituras divergem na linha (uma lida e outra falta, ou documentos '
                       'diferentes); nenhum valor sobra')
    else:
        cvm_sai = 'cvm' in codigos
        fa, fb = a['cvm_fundamento'], b['cvm_fundamento']
        if not cvm_sai and 'prova' in codigos:
            if {fa, fb} == {'declarado', 'conciliacao'}:
                cvm_sai = True
                motivos.append('uma leitura usa declarado e a outra conciliacao: o cvm fica fora')
            elif 'rotulo_sem_qualificador' in (fa, fb):
                r['cvm_fundamento'] = 'rotulo_sem_qualificador'
                motivos.append(f'as leituras só divergem na prova ({fa} e {fb}): rotulo_sem_qualificador (J16a)')
            else:
                raise ValueError(f'prova diverge sem caso previsto: {fa!r} x {fb!r}')
        if 'conta' in codigos:
            antes = r['cvm_fundamento']
            tirar_conta(r)
            motivos.append('dados copiados da conta diferentes: a conta fica fora'
                           + (' e o valor perde a prova conciliacao (J16b)' if antes == 'conciliacao' else ''))
        if 'registro' in codigos:
            motivos += registro(r, a, b, codigos)
        if 'ajustado' in codigos and tem(r, 'ajustado'):
            tirar_ajustado(r)
            motivos.append('regra das divergências: o ajustado diverge e fica fora (sem_prova)')
        elif 'ajustado' in codigos and r['ajustado_presenca'] != b['ajustado_presenca']:
            r['ajustado_presenca'] = 'sem_prova'
            motivos.append('presença do ajustado diferente: sem_prova (J16d)')
        if cvm_sai and tem(r, 'cvm'):
            tirar_cvm(r, a['observacao'])
            motivos.append('regra das divergências: o cvm diverge e fica fora')
        elif cvm_sai:
            motivos.append('regra das divergências: o cvm diverge; a leitura A já não o tinha')
    for rem in remocoes:
        motivos += aplicar_remocao(r, rem)
    if r['situacao'] == 'lido' and not (tem(r, 'cvm') or tem(r, 'ajustado')):
        virar_falta(r, 'outro')
        motivos.append('nenhum valor sobrou: falta outro, para a regra de reserva')
    r['conferido_por'] = b['lido_por']
    r['conferencia'] = CONFERENCIA
    r['observacao'] = juntar_obs(r, a, b, motivos)
    r.pop('_d06', None)
    return r, motivos


def registro(r, a, b, codigos=()):
    """J16d: dado obrigatorio fica o da leitura A; dado que pode ficar vazio, vazio; declaracao com textos diferentes cai."""
    m = []
    if (a['cvm_fundamento'] == b['cvm_fundamento'] == 'declarado'
            and (norm(a['cvm_rotulo_literal']) != norm(b['cvm_rotulo_literal'])
                 or norm(a['cvm_nota_literal']) != norm(b['cvm_nota_literal']))):
        r['cvm_fundamento'] = 'rotulo_sem_qualificador'
        m.append('rótulo ou nota da declaração com textos diferentes: a declaração não fica (J16d)')
    opcionais = ['cvm_nota_literal', 'ajustes_literal']
    for k in opcionais:
        if norm(a[k]) != norm(b[k]) and r[k]:
            r[k] = ''
            m.append(f'{k} diferente nas duas leituras: fica vazio (J16d)')
    if a['ajustado_presenca'] != b['ajustado_presenca'] and not tem(a, 'ajustado') and not tem(b, 'ajustado'):
        r['ajustado_presenca'] = 'sem_prova'
        m.append('estados do ajustado sem valor diferentes: sem_prova (J16d)')
    obrig = ['tipo_documento', 'protocolo', 'pagina', 'coluna_literal', 'unidade_literal', 'cvm_rotulo_literal', 'ajustado_pagina', 'ajustado_rotulo_literal',
             'ajustado_unidade_literal', 'conciliacao_pagina', 'conciliacao_fecha']
    dif = [k for k in obrig if norm(a[k]) != norm(b[k]) and r[k]
           and not ('conta' in codigos and k in ('conciliacao_pagina', 'conciliacao_fecha'))]
    if dif:
        m.append('registro diferente, fica o da leitura A (J16d): ' + ', '.join(dif))
    return m


def aplicar_remocao(r, rem):
    acao, item = rem['acao'], rem['item']
    antes = {k: r[k] for k in COLUNAS}
    if acao == 'linha_falta_outro':
        if r['situacao'] == 'lido':
            virar_falta(r, 'outro')
    elif acao == 'tira_cvm':
        if tem(r, 'cvm'):
            tirar_cvm(r, r['_obs_a'] if '_obs_a' in r else r['observacao'])
    elif acao == 'tira_ajustado':
        if tem(r, 'ajustado'):
            tirar_ajustado(r)
    elif acao == 'tira_prova':
        if r['cvm_fundamento'] in ('declarado', 'conciliacao'):
            r['cvm_fundamento'] = 'rotulo_sem_qualificador'
    elif acao == 'tira_ajustes_literal':
        r['ajustes_literal'] = ''
    else:
        raise ValueError(f'acao desconhecida em remocoes.csv: {acao}')
    mudou = any(r[k] != antes[k] for k in COLUNAS)
    if rem['efeito_esperado'] == 'ja_fora' and mudou:
        raise ValueError(f"{rem['company_id']} {rem['exercicio']} {acao}: marcada ja_fora, mas a regra das divergencias nao tirou")
    if rem['efeito_esperado'] == 'aplica' and not mudou:
        raise ValueError(f"{rem['company_id']} {rem['exercicio']} {acao}: marcada aplica, mas nao havia o que tirar")
    if not mudou:
        return []
    return [f"{rem['motivo']} [{item}]"]


# ---------------------------------------------------------------- entradas
def leituras_do_lote(pasta):
    """{ordem: (A, B)} com A = A1 ou A2 e B = B1 ou B2, pela pasta que tem a ordem."""
    por = {}
    for par in (('A1', 'B1'), ('A2', 'B2')):
        if par == ('A2', 'B2') and not (pasta / 'A2').exists() and not (pasta / 'B2').exists():
            continue  # lote pequeno, so com o primeiro par
        la, lb = ler(pasta / par[0] / 'leitura.csv'), ler(pasta / par[1] / 'leitura.csv')
        ka = {(x['company_id'], x['exercicio']): x for x in la}
        for x in lb:
            k = (x['company_id'], x['exercicio'])
            if k not in ka:
                raise SystemExit(f'{pasta.name} {par}: {k} so em B')
            por[k] = (ka.pop(k), x)
        if ka:
            raise SystemExit(f'{pasta.name} {par}: so em A: {list(ka)}')
    return por


def conferir_remocoes(rems):
    props = []
    for p in ('parte_1', 'parte_2'):
        props += ler(D / 'leitura' / 'exame_duvidas' / p / 'proposta.csv')
    conf = ler(D / 'leitura' / 'exame_duvidas' / 'conferencia' / 'conferencia.csv')
    for rem in rems:
        lo, od = rem['lote'], rem['ordem']
        prim = rem['item'].split(';')[0].strip()
        if not any(x['lote'] == lo and x['ordem'] == od and x['acao'].startswith('tira_') and prim in x['item'] for x in props):
            raise SystemExit(f'remocao sem proposta tira_* no exame: {rem}')
        if not any(x['lote'] == lo and x['ordem'] == od and x['veredito'] == 'confirma' and prim in x['item'] for x in conf):
            raise SystemExit(f'remocao sem veredito confirma na conferencia: {rem}')


def montar(lotes_titulares=TITULARES, lotes_reservas=RESERVAS):
    chaves = {(x['company_id'], x['exercicio']): x for x in ler(D / 'ferramentas' / 'chaves.csv')}
    escolhidas = escolhidas_todas()
    rems = ler(AQUI / 'remocoes.csv')
    conferir_remocoes(rems)
    rem_por = {}
    for x in rems:
        rem_por.setdefault((x['company_id'], x['exercicio']), []).append(x)
    linhas, decisoes, erros = [], [], []
    vistos = set()
    for papel, lotes in (('titular', lotes_titulares), ('reserva', lotes_reservas)):
        for n, pasta in lotes:
            comp = {(x['company_id'], x['exercicio']): x for x in ler(pasta / 'comparacao' / 'comparacao.csv')}
            for k, (a, b) in sorted(leituras_do_lote(pasta).items(), key=lambda kv: int(comp[kv[0]]['ordem_no_lote'])):
                c = comp[k]
                cods = set() if c['campos_que_divergem'] == 'nenhum' else set(c['campos_que_divergem'].split('+'))
                if not cods <= set(CODIGOS):
                    erros.append(f'{k}: codigo desconhecido {cods}')
                if c['os_dois_errados'] != 'nao':
                    erros.append(f'{k}: os_dois_errados={c["os_dois_errados"]} pede J16e/K1, fora deste programa')
                mec = codigos_mecanicos(a, b)
                if not (mec <= cods or ('linha' in cods)):
                    erros.append(f'{k}: diferenca mecanica {sorted(mec)} fora dos codigos do comparador {sorted(cods)}')
                for x in (rem_por.get(k, [])):
                    if (x['lote'], x['ordem']) != (str(n), c['ordem_no_lote']):
                        erros.append(f'{k}: remocao com lote/ordem errados')
                try:
                    r, mot = combinar(a, b, cods, rem_por.get(k, []))
                except ValueError as e:
                    erros.append(f'{k}: {e}')
                    continue
                ch = chaves.get(k)
                if ch is None or ch['papel'] != papel:
                    erros.append(f'{k}: fora de chaves.csv ou papel diferente')
                    continue
                r['estrato'], r['papel'] = ch['estrato'], ch['papel']
                if papel == 'reserva':
                    e = escolhidas[k]
                    r['substitui_company_id'], r['substitui_exercicio'] = e['substitui_company_id'], e['substitui_exercicio']
                linhas.append(r)
                vistos.add(k)
                decisoes.append({'lote': n, 'ordem_no_lote': c['ordem_no_lote'], 'company_id': k[0], 'exercicio': k[1],
                                 'papel': papel, 'estrato': r['estrato'], 'codigos_comparador': c['campos_que_divergem'],
                                 'situacao_A': a['situacao'], 'situacao_B': b['situacao'], 'situacao_final': r['situacao'],
                                 'motivo_falta_final': r['motivo_falta'],
                                 'campos_A': campos(a), 'campos_B': campos(b), 'campos_final': campos(r),
                                 'fundamento_final': r['cvm_fundamento'], 'ajustado_presenca_final': r['ajustado_presenca'],
                                 'decisoes': ' | '.join(mot)})
    falt = [k for k, x in chaves.items() if x['papel'] == 'titular' and k not in vistos]
    if falt:
        erros.append(f'titulares sem linha: {falt}')
    sobra = [k for k in rem_por if k not in vistos]
    if sobra:
        erros.append(f'remocoes de exercicios sem linha: {sobra}')
    return linhas, decisoes, erros, chaves


def campos(r):
    if r['situacao'] != 'lido':
        return 'nenhum'
    return '+'.join(t for t in ('cvm', 'ajustado') if tem(r, t)) or 'nenhum'


# ---------------------------------------------------------------- invariantes
FORCA = {'declarado': 2, 'conciliacao': 2, 'rotulo_sem_qualificador': 1, '': 0}


def invariantes(r, a, b):
    e = []
    for t in ('cvm', 'ajustado'):
        if tem(r, t):
            for x in (a, b):
                if x[f'{t}_valor_reais'] != r[f'{t}_valor_reais'] or not tem(x, t):
                    e.append(f'{t} final diferente de uma leitura')
    if tem(r, 'cvm') and FORCA[r['cvm_fundamento']] > min(FORCA[a['cvm_fundamento']], FORCA[b['cvm_fundamento']]):
        e.append('prova final mais forte que a mais fraca das leituras')
    if tem(r, 'cvm') and r['cvm_fundamento'] in ('declarado', 'conciliacao') and r['cvm_fundamento'] != a['cvm_fundamento']:
        e.append('prova final nao e a da leitura A')
    if r['situacao'] == 'lido' and (a['situacao'] != 'lido' or b['situacao'] != 'lido'):
        e.append('lido com uma leitura em falta')
    return e


def main(reservas=RESERVAS):
    linhas, decisoes, erros, chaves = montar(TITULARES, reservas)
    ab = {}
    for papel, lotes in (('titular', TITULARES), ('reserva', reservas)):
        for _, pasta in lotes:
            ab.update(leituras_do_lote(pasta))
    for r in linhas:
        a, b = ab[(r['company_id'], r['exercicio'])]
        erros += [f"{r['company_id']} {r['exercicio']}: {x}" for x in invariantes(r, a, b)]
    if erros:
        print('PAROU:', len(erros), 'problema(s)')
        for x in erros:
            print(' -', x)
        return 2
    sufixo = '' if reservas else '_so_titulares'
    me.gravar(AQUI / f'coleta{sufixo}.csv', linhas, COLUNAS)
    me.gravar(AQUI / f'decisoes{sufixo}.csv', decisoes, list(decisoes[0]))
    amostra = {k: {'estrato': x['estrato'], 'papel': x['papel'], 'ordem_no_estrato': x['ordem_no_estrato']} for k, x in chaves.items()}
    coleta = {(r['company_id'], r['exercicio']): r for r in linhas}
    vagas, sit_res, problemas, fora = me.montar_vagas(coleta, amostra)
    print('linhas:', len(linhas), dict(Counter((r['papel'], r['situacao']) for r in linhas)))
    print('vagas:', dict(Counter(v['situacao'] for v in vagas)))
    print('reservas:', dict(Counter(sit_res.values())))
    print('validar/montar_vagas:', len(problemas), 'problema(s)', '| fora da amostra:', len(fora))
    for k, m in problemas:
        print(' -', k, m)
    pend = [v for v in vagas if v['situacao'] == 'substituicao_pendente']
    for v in pend:
        print(' pendente:', v['titular'], v['estrato'], v['motivo'])
    return 0


# ---------------------------------------------------------------- testes sinteticos
def _linha(**kw):
    r = {k: '' for k in COLUNAS}
    r.update(company_id='X', exercicio='2020', situacao='lido', tipo_documento='press-release', protocolo='p', sha256='a' * 64,
             pagina='3', escopo='consolidado', periodo='exercicio', coluna_literal='2020', unidade_literal='R$ mil', unidade='mil',
             cvm_rotulo_literal='EBITDA', cvm_valor_impresso='100', cvm_valor_reais='100000', cvm_fundamento='rotulo_sem_qualificador',
             ajustado_presenca='nao', conciliacao_fecha='nao_apresentada', lido_por='A', lido_em='2026-12-05')
    r.update(kw)
    return r


def testes():
    aj = dict(ajustado_presenca='sim', ajustado_pagina='4', ajustado_rotulo_literal='EBITDA Ajustado', ajustado_valor_impresso='120',
              ajustado_valor_reais='120000', observacao='Coluna do ajustado: <<Ajustado 2020>>')
    ok = 0
    # prova: declarado x rotulo -> rotulo
    r, _ = combinar(_linha(cvm_fundamento='declarado'), _linha(lido_por='B'), {'prova'})
    assert r['cvm_fundamento'] == 'rotulo_sem_qualificador' and tem(r, 'cvm'); ok += 1
    # prova: declarado x conciliacao -> cvm fora -> falta outro
    r, _ = combinar(_linha(cvm_fundamento='declarado'), _linha(cvm_fundamento='conciliacao', lido_por='B'), {'prova'})
    assert r['situacao'] == 'falta' and r['motivo_falta'] == 'outro'; ok += 1
    # prova declarado x conciliacao com ajustado igual -> cvm sai, ajustado fica e vai para as colunas
    r, _ = combinar(_linha(cvm_fundamento='declarado', **aj), _linha(cvm_fundamento='conciliacao', lido_por='B', **aj), {'prova'})
    assert not tem(r, 'cvm') and tem(r, 'ajustado') and r['coluna_literal'] == 'Ajustado 2020' and r['pagina'] == ''; ok += 1
    assert 'Coluna do ajustado: <<' not in r['observacao']; ok += 1
    # J16b: as duas conciliacao com contas diferentes -> rotulo, conta fora
    r, _ = combinar(_linha(cvm_fundamento='conciliacao', conciliacao_pagina='5', lucro_liquido_impresso='1'),
                    _linha(cvm_fundamento='conciliacao', conciliacao_pagina='5', lucro_liquido_impresso='2', lido_por='B'), {'conta'})
    assert r['cvm_fundamento'] == 'rotulo_sem_qualificador' and r['lucro_liquido_impresso'] == '' \
        and r['conciliacao_fecha'] == 'nao_apresentada'; ok += 1
    # J16a: cvm so na prova e ajustado diverge -> cvm rotulo, ajustado sai
    r, _ = combinar(_linha(cvm_fundamento='declarado', **aj), _linha(lido_por='B', **{**aj, 'ajustado_valor_reais': '1'}),
                    {'prova', 'ajustado'})
    assert r['cvm_fundamento'] == 'rotulo_sem_qualificador' and not tem(r, 'ajustado') and r['ajustado_presenca'] == 'sem_prova'; ok += 1
    # cvm sai com texto corrido do ajustado
    aj2 = {**aj, 'observacao': 'Coluna do ajustado: <<texto corrido>>'}
    r, _ = combinar(_linha(**aj2), _linha(lido_por='B', cvm_valor_reais='9', **aj2), {'cvm'})
    assert r['coluna_literal'] == '' and me.TEXTO_CORRIDO in r['observacao']; ok += 1
    # J16d: declarado com notas diferentes -> rotulo
    r, _ = combinar(_linha(cvm_fundamento='declarado', cvm_nota_literal='(1) conforme CVM 156'),
                    _linha(cvm_fundamento='declarado', cvm_nota_literal='(1) Res. CVM 156', lido_por='B'), {'registro'})
    assert r['cvm_fundamento'] == 'rotulo_sem_qualificador' and r['cvm_nota_literal'] == ''; ok += 1
    # J16d: dois motivos de falta -> outro
    f = dict(situacao='falta', cvm_valor_impresso='', cvm_valor_reais='', cvm_rotulo_literal='', cvm_fundamento='')
    r, _ = combinar(_linha(motivo_falta='sem_ebitda', **f), _linha(motivo_falta='escopo_nao_identificado', lido_por='B', **f), {'registro'})
    assert r['motivo_falta'] == 'outro'; ok += 1
    # linha: lido x falta -> falta outro
    r, _ = combinar(_linha(), _linha(motivo_falta='sem_ebitda', lido_por='B', **f), {'linha'})
    assert r['situacao'] == 'falta' and r['motivo_falta'] == 'outro' and r['cvm_valor_impresso'] == ''; ok += 1
    # H17: aviso so de B nunca fica; aviso de A fica se o campo continua
    av = me.NEGATIVO_EM_PALAVRAS.format('cvm')
    r, _ = combinar(_linha(observacao=av), _linha(observacao=av, lido_por='B'), set())
    assert r['observacao'].count(av) == 1; ok += 1
    # mecanico: valor diferente exige cvm
    assert codigos_mecanicos(_linha(), _linha(cvm_valor_reais='1')) == {'cvm'}; ok += 1
    # remocao ja_fora que muda -> erro
    try:
        combinar(_linha(), _linha(lido_por='B'), set(), [{'acao': 'tira_cvm', 'item': 'x', 'efeito_esperado': 'ja_fora',
                                                          'company_id': 'X', 'exercicio': '2020', 'motivo': 'm'}])
        raise AssertionError('devia parar')
    except ValueError:
        ok += 1
    # remocao tira_prova
    r, _ = combinar(_linha(cvm_fundamento='conciliacao'), _linha(cvm_fundamento='conciliacao', lido_por='B'), set(),
                    [{'acao': 'tira_prova', 'item': 'x', 'efeito_esperado': 'aplica', 'company_id': 'X', 'exercicio': '2020', 'motivo': 'm'}])
    assert r['cvm_fundamento'] == 'rotulo_sem_qualificador'; ok += 1
    print('testes:', ok, 'ok')


if __name__ == '__main__':
    if '--teste' in sys.argv:
        testes()
    else:
        sys.exit(main([] if '--so-titulares' in sys.argv else RESERVAS))
