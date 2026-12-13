"""Resumo ponderado do erro (REGRA_PONDERACAO.md da 6a, versionado/audits/ebitda_divulgado_calibracao_20261129). Chamado por medicao.py; nao muda
nenhuma saida sem pesos. Veio de ferramentas/ponderar.py da 6a sem mudar regra; a pasta dos insumos passou a ser obrigatoria.

Estimadores, sempre juntos; nenhum e escolhido pelo resultado:
  W1_principal          peso_cal / soma do peso_cal dos casos medidos. A reserva herda o peso do titular; o nivel e o dela.
  W2                    cada estrato entra com o tamanho na base. Se o nivel divide o estrato, com a populacao da base naquele
                        estrato e nivel. Dentro da celula, peso_cal. Celula sem caso fica fora e e listada como sem cobertura.
  reserva_peso_proprio  W1, mas a reserva usa peso_proprio x fator de calibracao do estrato.
  so_titulares_lidos    W1 sem as reservas.
  sem_pesos_NAO_representa_a_base
Os pesos nunca sao recalibrados depois das faltas.

RECORTES com e sem companhias de administracao de participacoes (D1 e D2, 29/11/2026): a unica fonte do setor e o FCA na
data (setor_fca_na_data). No W2 sem elas, o tamanho de cada estrato ou celula tambem as exclui (populacao_holdings.py).
Se alguma linha da base nao tem esse setor, ela e contada a parte e o W2 sem elas nao e calculado. O resto sai.

PERCENTIL PONDERADO: ordena os erros e usa o MENOR erro cuja soma acumulada dos pesos chega a p x (soma total), com folga
relativa de 1e-12 para arredondamento. Nao interpola. Empates somam os pesos e nao dependem da ordem. O resumo sem pesos
antigo (erro_por_estrato.csv) interpola; por isso os dois podem diferir mesmo com pesos iguais.

INTERVALO (aproximado): bootstrap das vagas dentro do estrato do sorteio. Cada replica sorteia, com reposicao, o mesmo numero
de vagas do estrato, inclusive as sem valor. Cada vaga leva o seu peso, sem recalibrar. No W2, as celulas voltam ao tamanho
da base em cada replica; se uma celula coberta ficar vazia, a replica usa as outras e e contada. Percentis 2,5 e 97,5 (mesma
regra, sem interpolar) entre as replicas com algum caso. Com menos de 2 casos medidos nao ha intervalo. A regra de uma
companhia por amostra liga os estratos, e o bootstrap ignora isso.
"""
import csv, hashlib, json, math
from collections import defaultdict
from pathlib import Path
import numpy as np

SEMENTE, REPLICAS = 20261130, 2000
HOLDING = 'Emp. Adm. Part.'
FONTE_SETOR = 'setor_fca_na_data'  # D1: nao ha outra opcao
NIVEIS = ('validado', 'estimado', 'vazio')
SO_EXEMPLOS = 'vazio_outras_causas'
AVISO_EXEMPLOS = 'vazio_outras_causas: so exemplos (5 titulares)'
SEM_PESOS = 'sem_pesos_NAO_representa_a_base'
ESTIMADORES = ('W1_principal', 'W2', 'reserva_peso_proprio', 'so_titulares_lidos', SEM_PESOS)
RECORTES = ('com_todas', 'sem_emp_adm_part')
NOME_DOS_RECORTES = 'com e sem companhias de administração de participações'
W2_SEM_SETOR = 'nao_calculado: linhas da base sem setor do FCA na data (D2): '
DO_SORTEIO = ('pesos_calibrados.csv', 'pesos_reservas.csv', 'inclusao_por_estrato.csv')
PROPRIOS = ('populacao_estrato_nivel.csv', 'setores_da_amostra.csv', 'populacao_sem_setor.csv')
POP_HOLDING = 'populacao_estrato_nivel_holding.csv'  # so existe quando toda a base tem setor; ai e obrigatorio
ARQUIVOS = ('ponderado_resumo.csv', 'ponderado_celulas.csv', 'ponderado_faltas.csv', 'ponderado_parametros.json')


def parar(m):
    raise SystemExit('ERRO na ponderacao: ' + m)


def sha(p):
    if not Path(p).is_file():
        parar(f'arquivo ausente: {p}')
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def ler(p, colunas):
    with open(p, encoding='utf-8-sig', newline='') as f:
        r = csv.DictReader(f)
        falta = [c for c in colunas if c not in (r.fieldnames or [])]
        if falta:
            parar(f'{Path(p).name} sem as colunas {falta}')
        return [{k: (v or '').strip() for k, v in x.items() if k} for x in r]


def unicas(linhas, chave, nome):
    saida = {}
    for r in linhas:
        k = chave(r)
        if k in saida:
            parar(f'chave repetida em {nome}: {k}')
        saida[k] = r
    return saida


def positivo(texto, onde):
    try:
        v = float(texto)
    except ValueError:
        v = math.nan
    if not math.isfinite(v) or v <= 0:
        parar(f'peso ausente ou invalido em {onde}: {texto!r}')
    return v


def inteiro(texto, onde):
    if not (texto.isascii() and texto.isdigit()):
        parar(f'contagem invalida em {onde}: {texto!r}')
    return int(texto)


def populacao_sem_holdings(insumos, registrado, celula, amostra, holding):
    """D2. Devolve ({celula: linhas da base sem holdings}, {}) ou, se houver linha sem setor, (None, {celula: linhas sem setor})."""
    grupo = lambda r: (r['rodada'], r['estrato'], r['nivel'])
    tab = unicas(ler(insumos / 'populacao_sem_setor.csv', ['rodada', 'estrato', 'nivel', 'linhas_sem_setor']), grupo, 'populacao_sem_setor.csv')
    sem = {k: inteiro(r['linhas_sem_setor'], f'populacao_sem_setor.csv {k}') for k, r in tab.items()}

    def por_estrato(contas):  # uma linha da base esta nas duas rodadas, sempre com o mesmo estrato e o mesmo setor
        t = {ro: defaultdict(int) for ro in ('bloco8_3', 'dfc2')}
        for (ro, e, _), q in contas.items():
            t[ro][e] += q
        return t['bloco8_3'] == t['dfc2']

    if any(k not in celula or not 0 < q <= celula[k] for k, q in sem.items()) or not por_estrato(sem):
        parar('populacao_sem_setor.csv nao bate com a populacao da base')
    if sem:
        if registrado:
            parar(f'ha linhas sem setor, mas {POP_HOLDING} esta registrado')
        return None, sem
    if not registrado:
        parar(f'sem hash registrado: {POP_HOLDING}')
    tab = unicas(ler(insumos / POP_HOLDING, ['rodada', 'estrato', 'nivel', 'emp_adm_part', 'populacao_base']),
                 lambda r: (*grupo(r), r['emp_adm_part']), POP_HOLDING)
    pop = {k: inteiro(r['populacao_base'], f'{POP_HOLDING} {k}') for k, r in tab.items()}
    if set(pop) != {(*k, s) for k in celula for s in ('nao', 'sim')} or any(pop[*k, 'nao'] + pop[*k, 'sim'] != q for k, q in celula.items()):
        parar(f'{POP_HOLDING} nao bate com populacao_estrato_nivel.csv')
    if not por_estrato({k: pop[*k, 'sim'] for k in celula}):
        parar(f'{POP_HOLDING}: o numero de holdings do estrato muda entre as rodadas')
    na_amostra = defaultdict(int)
    for k, a in amostra.items():
        for ro in ('bloco8_3', 'dfc2'):
            na_amostra[ro, a['estrato'], a['nivel_' + ro], 'sim' if k in holding else 'nao'] += 1
    for k, q in na_amostra.items():
        if q > pop[k]:
            parar(f'{POP_HOLDING}: a amostra tem mais casos que a base em {k}')
    return {k: pop[*k, 'nao'] for k in celula}, {}


def preparar(amostra, pasta, insumos):
    """Confere hashes, chaves, pesos, populacoes e setor antes de qualquer medida. Qualquer problema para o programa."""
    pasta, insumos = Path(pasta), Path(insumos)
    hashes = {}
    sha(pasta / 'insumos_sorteio.json'), sha(insumos / 'insumos_ponderacao.json')  # param se faltar algum registro
    registros = [(pasta, DO_SORTEIO, json.loads((pasta / 'insumos_sorteio.json').read_text('utf-8')).get('pesos_do_medidor', {})),
                 (insumos, PROPRIOS, json.loads((insumos / 'insumos_ponderacao.json').read_text('utf-8')).get('arquivos', {}))]
    for onde, exigidos, registro in registros:
        for nome in sorted(set(exigidos) | set(registro)):
            if nome not in registro:
                parar(f'sem hash registrado: {nome}')
            hashes[nome] = sha(onde / nome)
            if hashes[nome] != registro[nome]:
                parar(f'hash diferente do registrado: {nome}')

    chave = lambda r: (r['company_id'], r['reference_date'][:4])
    papeis = {p: {k for k, a in amostra.items() if a['papel'] == p} for p in ('titular', 'reserva')}
    cal = unicas(ler(pasta / 'pesos_calibrados.csv', ['company_id', 'reference_date', 'estrato', 'fator_calibracao', 'peso_cal']), chave, 'pesos_calibrados.csv')
    res = unicas(ler(pasta / 'pesos_reservas.csv', ['company_id', 'reference_date', 'estrato', 'peso_proprio']), chave, 'pesos_reservas.csv')
    for nome, tab, papel in (('pesos_calibrados.csv', cal, 'titular'), ('pesos_reservas.csv', res, 'reserva')):
        if set(tab) != papeis[papel]:
            parar(f'{nome}: peso ausente para {sorted(papeis[papel] - set(tab))}; a mais, {sorted(set(tab) - papeis[papel])}')
        for k, r in tab.items():
            if r['estrato'] != amostra[k]['estrato'] or r['reference_date'] != amostra[k]['reference_date'][:10]:
                parar(f'{nome}: estrato ou data diferente da amostra em {k}')
    peso = {k: positivo(r['peso_cal'], f'pesos_calibrados.csv {k}') for k, r in cal.items()}
    fator = {}
    for k, r in cal.items():
        f = positivo(r['fator_calibracao'], f'fator_calibracao {k}')
        if not math.isclose(fator.setdefault(r['estrato'], f), f, rel_tol=1e-12):
            parar(f"fator_calibracao muda dentro do estrato {r['estrato']}")
    proprio = {}
    for k, r in res.items():
        if r['estrato'] not in fator:
            parar(f"a reserva {k} esta num estrato sem titular: {r['estrato']}")
        proprio[k] = positivo(r['peso_proprio'], f'pesos_reservas.csv {k}') * fator[r['estrato']]

    inc = unicas(ler(pasta / 'inclusao_por_estrato.csv', ['estrato', 'populacao_base']), lambda r: r['estrato'], 'inclusao_por_estrato.csv')
    nh = {e: int(r['populacao_base']) for e, r in inc.items()}
    soma = defaultdict(float)
    for k, w in peso.items():
        soma[cal[k]['estrato']] += w
    if set(soma) != set(nh) or any(abs(soma[e] - nh[e]) > 1e-6 for e in nh):
        parar(f'a soma do peso_cal nao da a populacao da base: {dict(soma)} x {nh}')

    tab = unicas(ler(insumos / 'populacao_estrato_nivel.csv', ['rodada', 'estrato', 'nivel', 'populacao_base']),
                 lambda r: (r['rodada'], r['estrato'], r['nivel']), 'populacao_estrato_nivel.csv')
    celula = {k: int(r['populacao_base']) for k, r in tab.items()}
    if {k[0] for k in celula} != {'bloco8_3', 'dfc2'} or any(k[2] not in NIVEIS for k in celula) or min(celula.values()) <= 0:
        parar('populacao_estrato_nivel.csv com rodada, nivel ou contagem invalida')
    for rodada in ('bloco8_3', 'dfc2'):
        por_e = defaultdict(int)
        for (ro, e, _), q in celula.items():
            if ro == rodada:
                por_e[e] += q
        if dict(por_e) != nh:
            parar(f'populacao_estrato_nivel.csv nao bate com inclusao_por_estrato.csv em {rodada}')
        for k, a in amostra.items():
            if (rodada, a['estrato'], a['nivel_' + rodada]) not in celula:
                parar(f"celula sem populacao na base para {k}: {rodada}, {a['estrato']}, {a['nivel_' + rodada]}")

    st = unicas(ler(insumos / 'setores_da_amostra.csv', ['company_id', 'exercicio', FONTE_SETOR]),
                lambda r: (r['company_id'], r['exercicio']), 'setores_da_amostra.csv')
    if set(st) != set(amostra):
        parar('setores_da_amostra.csv e a amostra tem chaves diferentes')
    if any(not r[FONTE_SETOR] for r in st.values()):
        parar(f'setor vazio em {FONTE_SETOR}')
    holding = {k for k, r in st.items() if r[FONTE_SETOR].startswith(HOLDING)}
    celula_sem, sem_setor = populacao_sem_holdings(insumos, POP_HOLDING in hashes, celula, amostra, holding)
    return {'peso': peso, 'proprio': proprio, 'nh': nh, 'celula': celula, 'hashes': hashes, 'holding': holding,
            'celula_sem': celula_sem, 'sem_setor': sem_setor}


def percentil(e, W, p):
    """Regra do cabecalho. e ordenado; W com uma linha por replica (total > 0)."""
    ac = np.cumsum(W, axis=1)
    return e[np.argmax(ac >= (p - 1e-12) * ac[:, -1:], axis=1)]


def estatisticas(e, W):
    """e: erros dos casos medidos. W: replicas x casos, toda linha com soma > 0. Uma estatistica por replica."""
    e, W = np.asarray(e, float), np.asarray(W, float)
    total = W.sum(axis=1)
    o, ab = np.argsort(e, kind='stable'), np.abs(e)
    oa = np.argsort(ab, kind='stable')
    s = {'erro_medio': W @ e / total, 'abs_medio': W @ ab / total}
    for nome, p in (('erro_mediano', .5), ('erro_p10', .1), ('erro_p90', .9)):
        s[nome] = percentil(e[o], W[:, o], p)
    for nome, p in (('abs_mediano', .5), ('abs_p90', .9)):
        s[nome] = percentil(ab[oa], W[:, oa], p)
    for nome, lim in (('parcela_ate_1pct', .01), ('parcela_ate_5pct', .05)):
        s[nome] = W[:, ab <= lim].sum(axis=1) / total
    return s


ESTAT = ('erro_mediano', 'erro_p10', 'erro_p90', 'abs_mediano', 'abs_p90', 'parcela_ate_1pct', 'parcela_ate_5pct', 'erro_medio', 'abs_medio')


def replicas(estratos, semente, n):
    """Linha 0 = amostra original. As outras: quantas vezes cada vaga saiu, com reposicao dentro do estrato."""
    estratos = np.array(estratos)
    rng, C = np.random.default_rng(semente), np.ones((n + 1, len(estratos)))
    for e in sorted(set(estratos.tolist())):
        pos = np.flatnonzero(estratos == e)
        C[1:, pos] = rng.multinomial(len(pos), np.full(len(pos), 1 / len(pos)), size=n)
    return C


def gravar(caminho, regs):
    with open(caminho, 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.DictWriter(f, list(regs[0]))
        w.writeheader()
        w.writerows(regs)


def ponderar(detalhe, vagas, amostra, prep, saida, semente=SEMENTE, n_replicas=REPLICAS):
    """detalhe e vagas vem de medir_erro.medir, com todas as vagas resolvidas. Grava os arquivos de ARQUIVOS em saida."""
    peso, proprio, nh, pop = prep['peso'], prep['proprio'], prep['nh'], prep['celula']
    pop_sem, n_sem_setor = prep['celula_sem'], sum(q for k, q in prep['sem_setor'].items() if k[0] == 'bloco8_3')
    pop_do = {'com_todas': pop, 'sem_emp_adm_part': pop_sem}  # D2: None quando ha linha da base sem setor
    pos, usados = {}, set()
    for i, v in enumerate(vagas):
        t, k = v['titular'], v['obs']
        if t not in peso:
            parar(f'peso ausente para o titular {t}')
        if k is not None and (k in usados or (k != t and (k not in proprio or v['situacao'] != 'reserva_lida'))):
            parar(f'reserva sem titular, ou titular e reserva juntos: {k} na vaga de {t}')
        if k is not None and amostra[k]['estrato'] != v['estrato']:
            parar(f'caso de outro estrato na vaga de {t}')
        if v['situacao'] not in ('titular_lido', 'reserva_lida', 'falta_sem_reserva'):
            parar(f"vaga nao resolvida: {t}, {v['situacao']}")
        usados.add(k if k is not None else t)
        pos[t] = i
    if len(pos) != len(vagas) or set(pos) != set(peso):
        parar('as vagas nao sao exatamente os titulares com peso')
    herdado = np.array([peso[v['titular']] for v in vagas])
    reserva = np.array([v['situacao'] == 'reserva_lida' for v in vagas])
    estrato = np.array([v['estrato'] for v in vagas])
    base = {'W1_principal': herdado, 'W2': herdado,
            'reserva_peso_proprio': np.array([proprio[v['obs']] if r else w for v, r, w in zip(vagas, reserva, herdado)]),
            'so_titulares_lidos': np.where(reserva, 0., herdado), SEM_PESOS: np.ones(len(vagas))}
    # recorte sem holdings: vale a companhia lida (a reserva, se ela ocupou a vaga); na vaga sem leitura, o titular
    holding = np.array([(v['obs'] or v['titular']) in prep['holding'] for v in vagas])
    C = replicas(estrato, semente, n_replicas)

    grupos, faltas = defaultdict(list), defaultdict(list)
    for d in detalhe:
        i = pos[d['titular'], d['exercicio_titular']]
        faltas[d['rodada'], d['medida'], d['referencia']].append((i, d['estado']))
        if d['company_id']:
            nivel = amostra[d['company_id'], d['exercicio']]['nivel_' + d['rodada']]
            grupos[d['rodada'], nivel, d['medida'], d['referencia']].append((i, d))
    combinacoes = sorted(faltas)

    resumo, celulas = [], []
    for recorte in RECORTES:
        fora = holding if recorte == 'sem_emp_adm_part' else np.zeros(len(vagas), bool)
        for rodada, medida, ref in combinacoes:
            for nivel in NIVEIS:
                casos = [(i, d) for i, d in grupos.get((rodada, nivel, medida, ref), []) if not fora[i]]
                com = {e: q for (ro, e, ni), q in sorted(pop.items()) if (ro, ni) == (rodada, nivel)}
                w2_vale = pop_do[recorte] is not None
                cels = {e: pop_do[recorte][rodada, e, nivel] for e in com} if w2_vale else {}
                nh_do = {e: sum(q for (ro, x, _), q in pop_do[recorte].items() if (ro, x) == (rodada, e)) for e in com} if w2_vale else {}
                med = [(i, d['erro_pct']) for i, d in casos if d['estado'] == 'medida']
                for e, q in com.items():
                    im = [i for i, _ in med if estrato[i] == e]
                    celulas.append({'recorte': recorte, 'rodada': rodada, 'nivel': nivel, 'medida': medida, 'referencia': ref, 'estrato': e,
                                    'populacao_base_com_holdings': q, 'populacao_base_do_recorte': cels.get(e, ''),
                                    'celula_e_estrato_inteiro': ('sim' if cels[e] == nh_do[e] else 'nao') if w2_vale else '',
                                    'lidos': sum(estrato[i] == e for i, _ in casos), 'medidos': len(im),
                                    'peso_cal_medido': round(float(herdado[im].sum()), 6),
                                    'cobertura_w2': 'nao_calculado' if not w2_vale else 'coberta' if im else 'sem_cobertura' if cels[e] else 'sem_populacao_no_recorte',
                                    'peso_da_celula_no_w2': (cels[e] if im else 0) if w2_vale else '',
                                    'aviso': AVISO_EXEMPLOS if e == SO_EXEMPLOS else ''})
                cobertas = {e for e in com if any(estrato[i] == e for i, _ in med)}
                for est in ESTIMADORES:
                    b = base[est]
                    mi = [(i, x) for i, x in med if b[i] > 0]
                    idx = np.array([i for i, _ in mi], int)
                    lidos = [(i, d['estado']) for i, d in casos if b[i] > 0]
                    cont = lambda *s: sum(x in s for _, x in lidos)
                    pes = lambda *s: float(sum(b[i] for i, x in lidos if x in s))
                    com_ref, com_calc = pes('sem_calculado', 'perto_de_zero', 'medida'), pes('perto_de_zero', 'medida')
                    r = {'recorte': recorte, 'estimador': est, 'rodada': rodada, 'nivel': nivel, 'medida': medida, 'referencia': ref,
                         'situacao': 'calculado' if mi else 'sem_caso_medido',
                         'lidos_no_nivel': len(lidos), **{s: cont(s) for s in ('sem_referencia', 'sem_calculado', 'perto_de_zero')},
                         'medidas': len(mi), 'por_reserva_nas_medidas': int(reserva[idx].sum()),
                         **{f'peso_{s}': round(pes(s), 6) for s in ('sem_referencia', 'sem_calculado', 'perto_de_zero')},
                         'peso_medido': round(float(b[idx].sum()), 6),
                         'cobertura_calculo_sobre_referencias_n': round(cont('perto_de_zero', 'medida') / cont('sem_calculado', 'perto_de_zero', 'medida'), 6)
                         if com_ref else '',
                         'cobertura_calculo_sobre_referencias_peso': round(com_calc / com_ref, 6) if com_ref else '',
                         'n_efetivo_kish': '', 'populacao_base_do_nivel': sum(cels.values()) if w2_vale else '', 'populacao_coberta_w2': '', 'celulas_sem_cobertura_w2': '',
                         **{s: '' for x in ESTAT for s in (x, f'{x}_ic_inf', f'{x}_ic_sup')},
                         'replicas_validas': '', 'replicas_sem_caso': '', 'replicas_com_celula_coberta_vazia': '', 'intervalo': '',
                         'aviso': '; '.join(x for x in (AVISO_EXEMPLOS if SO_EXEMPLOS in cobertas else '',
                                                        'nao representa a base' if est == SEM_PESOS else '') if x)}
                    if est == 'W2' and not w2_vale:
                        r['situacao'] = f'{W2_SEM_SETOR}{n_sem_setor}'
                        resumo.append(r)
                        continue
                    if est == 'W2':
                        r['populacao_coberta_w2'] = sum(cels[e] for e in cobertas)
                        r['celulas_sem_cobertura_w2'] = '; '.join(f'{e} ({q})' for e, q in cels.items() if q and e not in cobertas)
                    if mi:
                        W, vazia = C[:, idx] * b[idx], np.zeros(len(C), bool)
                        if est == 'W2':
                            for e in cobertas:
                                m = estrato[idx] == e
                                s = W[:, m].sum(axis=1)
                                vazia |= s == 0
                                W[:, m] *= (cels[e] / np.where(s > 0, s, 1))[:, None]
                        r['n_efetivo_kish'] = round(float(W[0].sum() ** 2 / (W[0] ** 2).sum()), 6)
                        valida = W.sum(axis=1) > 0
                        s = estatisticas([x for _, x in mi], W[valida])
                        tem_ic = len(mi) >= 2 and valida[1:].any()
                        for x in ESTAT:
                            r[x] = round(float(s[x][0]), 12)
                            if tem_ic:
                                inf, sup = np.quantile(s[x][1:], [.025, .975], method='inverted_cdf')
                                r[f'{x}_ic_inf'], r[f'{x}_ic_sup'] = round(float(inf), 12), round(float(sup), 12)
                        r['replicas_validas'], r['replicas_sem_caso'] = int(valida[1:].sum()), int((~valida[1:]).sum())
                        r['replicas_com_celula_coberta_vazia'] = int((vazia & valida)[1:].sum()) if est == 'W2' else ''
                        r['intervalo'] = f'aproximado: bootstrap por estrato, {n_replicas} replicas, semente {semente}' if tem_ic else 'nao calculado'
                    resumo.append(r)

    linhas = []
    for recorte in RECORTES:
        fica = [i for i in range(len(vagas)) if recorte == 'com_todas' or not holding[i]]
        conta = defaultdict(list)
        for i in fica:
            conta['vaga', '', '', '', estrato[i], vagas[i]['situacao'], vagas[i]['motivo'], ''].append(i)
        dentro = set(fica)
        for (rodada, medida, ref), itens in faltas.items():
            for i, estado in itens:
                if i in dentro:
                    motivo = vagas[i]['motivo'] if estado == 'sem_leitura' else ''
                    campo = vagas[i].get('campo_sem_valor', {}).get(ref, '') if estado == 'sem_referencia' else ''  # A3
                    conta['medida', rodada, medida, ref, estrato[i], estado, motivo, campo].append(i)
        for k, ii in sorted(conta.items()):
            p = float(herdado[ii].sum())
            linhas.append(dict(zip(('conjunto', 'rodada', 'medida', 'referencia', 'estrato', 'situacao', 'motivo_falta', 'campo_sem_valor'), map(str, k)))
                          | {'recorte': recorte, 'n': len(ii), 'peso_cal': round(p, 6),
                             'parcela_da_base_do_estrato_com_holdings': round(p / nh[k[4]], 6), 'aviso': AVISO_EXEMPLOS if k[4] == SO_EXEMPLOS else ''})
    saida = Path(saida)
    gravar(saida / 'ponderado_resumo.csv', resumo)
    gravar(saida / 'ponderado_celulas.csv', celulas)
    gravar(saida / 'ponderado_faltas.csv', linhas)
    (saida / 'ponderado_parametros.json').write_text(json.dumps(
        {'semente': semente, 'replicas': n_replicas, 'intervalo': 'aproximado, percentis 2,5 e 97,5', 'principal': 'W1_principal',
         'percentil': 'menor erro com peso acumulado >= p x total, sem interpolar', 'fonte_do_setor': FONTE_SETOR, 'nome_dos_recortes_no_relatorio': NOME_DOS_RECORTES,
         'prefixo_excluido': HOLDING, 'holdings_entre_os_casos_ou_titulares': int(holding.sum()),
         'w2_sem_holdings': 'calculado' if pop_sem is not None else f'{W2_SEM_SETOR}{n_sem_setor}',
         'linhas_da_base_sem_setor': [dict(zip(('rodada', 'estrato', 'nivel'), k)) | {'n': q} for k, q in sorted(prep['sem_setor'].items())],
         'aviso': AVISO_EXEMPLOS, 'numpy': np.__version__, 'hashes': prep['hashes']}, ensure_ascii=False, indent=1), 'utf-8')
    return resumo, celulas, linhas
