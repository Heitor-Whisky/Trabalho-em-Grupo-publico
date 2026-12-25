"""Monta a coleta final do EBITDA divulgado a partir das duas leituras de cada exercicio. So o coordenador da coleta roda.

  python -I -X utf8 -m marketdata.live.ebitda_coleta montar --chaves chaves.csv --titulares <pasta dos lotes> --saida <pasta nova>
      [--reservas <pasta dos lotes> --escolhidas rodada1.csv rodada2.csv ...] [--remocoes remocoes.csv --exame <pasta do exame das duvidas>]

Veio de coleta_final/montar_coleta.py da 6a (versionado/audits/ebitda_divulgado_calibracao_20261129) sem mudar regra; os caminhos da 6a
viraram argumentos. Cada lote_<N> tem {A1,B1[,A2,B2]}/leitura.csv e comparacao/comparacao.csv.

Regras aplicadas (ferramentas/FORMATO_COLETA.md da 6a, regra das divergencias com J16a-d; DECISOES_N.md; DECISOES_S.md):
- a linha final parte da leitura A e so perde campos: nenhum valor e escolhido, trocado ou posto;
- o que diverge vem de campos_que_divergem do comparador. O programa compara tambem valor, unidade efetiva, escopo, periodo, documento,
  situacao e presenca, e PARA com a lista se a diferenca mecanica nao estiver nos codigos;
- remocoes.csv traz as remocoes do exame das duvidas: cada linha e conferida contra proposta.csv (acao tira_*) e conferencia.csv (veredito
  confirma). As marcadas ja_fora tem de estar fora depois da regra;
- sem valor que sobre, a linha e falta `outro` e vai para a regra de reserva.
Nao le a amostra nem nenhum valor calculado: estrato, papel e ordem vem do arquivo de chaves. Grava so quando nada reprova.
"""
import csv
import re
from collections import Counter
from pathlib import Path

from marketdata.live.ebitda_coleta import medicao as me

COLUNAS = me.COLUNAS
CVM = ['cvm_rotulo_literal', 'cvm_nota_literal', 'cvm_valor_impresso', 'cvm_valor_reais', 'cvm_fundamento']
CONTA = me.CAMPOS_CONCILIACAO
DOC = ['tipo_documento', 'protocolo', 'sha256']
COMUNS = ['pagina', 'escopo', 'periodo', 'coluna_literal', 'unidade_literal', 'unidade']
CODIGOS = ('linha', 'registro', 'conta', 'prova', 'cvm', 'ajustado')
COLUNA_AJ = re.compile(r'Coluna do ajustado: <<(.*?)>>', re.S)
CONFERENCIA = 'segunda_leitura_na_pagina'



def lotes(pasta):
    """[(numero, pasta)] de cada lote_<N>. Um lote sem comparacao para a montagem: a coleta final nao sai pela metade."""
    out = sorted((int(p.name[5:]), p) for p in Path(pasta).glob('lote_*') if p.is_dir())
    if not out:
        raise SystemExit(f'nenhum lote_<N> em {pasta}')
    sem = [p.name for _, p in out if not (p / 'comparacao' / 'comparacao.csv').exists()]
    if sem:
        raise SystemExit(f'lotes sem comparacao/comparacao.csv em {pasta}: {sem}')
    return out


def escolhidas_todas(arquivos):
    """Reservas escolhidas em todas as rodadas de reserva, um arquivo por rodada."""
    out = {}
    for p in arquivos:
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


def conferir_remocoes(rems, exame):
    props = []
    for p in sorted(Path(exame).glob('parte_*')):
        props += ler(p / 'proposta.csv')
    conf = ler(Path(exame) / 'conferencia' / 'conferencia.csv')
    for rem in rems:
        lo, od = rem['lote'], rem['ordem']
        prim = rem['item'].split(';')[0].strip()
        if not any(x['lote'] == lo and x['ordem'] == od and x['acao'].startswith('tira_') and prim in x['item'] for x in props):
            raise SystemExit(f'remocao sem proposta tira_* no exame: {rem}')
        if not any(x['lote'] == lo and x['ordem'] == od and x['veredito'] == 'confirma' and prim in x['item'] for x in conf):
            raise SystemExit(f'remocao sem veredito confirma na conferencia: {rem}')


def montar(chaves_csv, lotes_titulares, lotes_reservas=(), escolhidas_csv=(), remocoes_csv=None, exame=None):
    chaves = {(x['company_id'], x['exercicio']): x for x in ler(chaves_csv)}
    escolhidas = escolhidas_todas(escolhidas_csv)
    rems = ler(remocoes_csv) if remocoes_csv else []
    if rems:
        if exame is None:
            raise SystemExit('remocoes.csv pede a pasta do exame das duvidas, que prova cada remocao')
        conferir_remocoes(rems, exame)
    rem_por = {}
    for x in rems:
        rem_por.setdefault((x['company_id'], x['exercicio']), []).append(x)
    linhas, decisoes, erros = [], [], []
    vistos = set()
    for papel, lotes in (('titular', lotes_titulares), ('reserva', lotes_reservas)):
        for n, pasta in lotes:
            comp = {(x['company_id'], x['exercicio']): x for x in ler(pasta / 'comparacao' / 'comparacao.csv')}
            pares = leituras_do_lote(pasta)
            if set(pares) != set(comp):
                erros.append(f'{pasta.name}: leituras e comparacao com exercicios diferentes: {sorted(set(pares) ^ set(comp))}')
                continue
            for k, (a, b) in sorted(pares.items(), key=lambda kv: int(comp[kv[0]]['ordem_no_lote'])):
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
                    e = escolhidas.get(k)
                    if e is None:
                        erros.append(f'{k}: reserva lida que nenhuma rodada escolheu')
                        continue
                    r['substitui_company_id'], r['substitui_exercicio'] = e['substitui_company_id'], e['substitui_exercicio']
                if k in vistos:
                    erros.append(f'{k}: lido em mais de um lote')
                    continue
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


def executar(saida, chaves_csv, titulares, reservas=None, escolhidas_csv=(), remocoes_csv=None, exame=None):
    """Monta e confere; grava coleta.csv e decisoes.csv em ``saida`` (pasta nova) so quando nada reprova. Devolve 0, ou 2 com a lista."""
    saida = Path(saida)
    if saida.exists():
        raise SystemExit(f'--saida ja existe: {saida}')
    lt, lr = lotes(titulares), lotes(reservas) if reservas else []
    linhas, decisoes, erros, chaves = montar(chaves_csv, lt, lr, escolhidas_csv, remocoes_csv, exame)
    ab = {}
    for _, pasta in [*lt, *lr]:
        ab.update(leituras_do_lote(pasta))
    for r in linhas:
        a, b = ab[(r['company_id'], r['exercicio'])]
        erros += [f"{r['company_id']} {r['exercicio']}: {x}" for x in invariantes(r, a, b)]
    if not erros:
        amostra = {k: {'estrato': x['estrato'], 'papel': x['papel'], 'ordem_no_estrato': x['ordem_no_estrato']} for k, x in chaves.items()}
        vagas, sit_res, problemas, fora = me.montar_vagas({(r['company_id'], r['exercicio']): r for r in linhas}, amostra)
        erros += [f'{k}: {m}' for k, m in problemas] + [f'{k}: fora da amostra' for k in fora]
    if erros:
        print('PAROU:', len(erros), 'problema(s)')
        for x in erros:
            print(' -', x)
        return 2
    saida.mkdir(parents=True)
    me.gravar(saida / 'coleta.csv', linhas, COLUNAS)
    me.gravar(saida / 'decisoes.csv', decisoes, list(decisoes[0]))
    print('linhas:', len(linhas), dict(Counter((r['papel'], r['situacao']) for r in linhas)))
    print('vagas:', dict(Counter(v['situacao'] for v in vagas)), '| reservas:', dict(Counter(sit_res.values())))
    for v in vagas:
        if v['situacao'] == 'substituicao_pendente':
            print(' pendente:', v['titular'], v['estrato'], v['motivo'])
    return 0
