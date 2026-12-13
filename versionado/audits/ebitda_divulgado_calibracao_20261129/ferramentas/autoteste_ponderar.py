"""Testes SINTETICOS de ponderar.py. Chamado por autoteste_sintetico.py; nao roda sozinho. Numeros inventados, contas a mao.

Amostra: todos divulgam EBITDA de R$ 100 milhoes, entao o erro de cada caso e o numero escolhido.
  estrato   base  caso  peso_cal  erro    nivel bloco8_3 / dfc2
  sint_p      60  T1       20      0%     validado / validado   (holding no FCA)
                  T2       40     +4%     validado / validado   (sem DFC; holding so no cadastro)
  sint_q      40  T3       10    +10%     estimado / validado   (a base de sint_q no bloco8_3: 25 estimado, 15 vazio)
                  T4       30     -2%     vazio    / validado
                  R1  proprio 20  +1%     vazio    / validado   (reserva; 10 x fator 2; holding no FCA)
  vazio_outras_causas
              10  T5        4      0%     vazio    / vazio
                  T6        6    +20%     vazio    / vazio
Holdings na base (FCA): 15 em sint_p; 8 em sint_q (no bloco8_3, 5 em estimado e 3 em vazio); 5 em vazio_outras_causas.
"""
import csv, hashlib, io, json, sys
from contextlib import redirect_stdout
from pathlib import Path

P_, Q_, X_ = 'sint_p', 'sint_q', 'vazio_outras_causas'
PESOS = {'T1': (P_, 20, 1), 'T2': (P_, 40, 1), 'T3': (Q_, 10, 2), 'T4': (Q_, 30, 2), 'T5': (X_, 4, 1), 'T6': (X_, 6, 1)}
POP = {('bloco8_3', P_, 'validado'): 60, ('bloco8_3', Q_, 'estimado'): 25, ('bloco8_3', Q_, 'vazio'): 15, ('bloco8_3', X_, 'vazio'): 10,
       ('dfc2', P_, 'validado'): 60, ('dfc2', Q_, 'validado'): 40, ('dfc2', X_, 'vazio'): 10}
HOLD = {('bloco8_3', P_, 'validado'): 15, ('bloco8_3', Q_, 'estimado'): 5, ('bloco8_3', Q_, 'vazio'): 3, ('bloco8_3', X_, 'vazio'): 5,
        ('dfc2', P_, 'validado'): 15, ('dfc2', Q_, 'validado'): 8, ('dfc2', X_, 'vazio'): 5}


def rodar(ok, recusa, med, am, lido, linha, S, AQUI):
    pond = med.modulo_ponderar()
    D = S / 'pesos_sinteticos'
    D.mkdir(exist_ok=True)
    cid = lambda i: f'SINTETICA_{i}'
    V, E, N = 'validado', 'estimado', 'vazio'
    amostra = [am(i, e, 'titular', o, 90_000_000 + x, 10_000_000, dfc, niv) for i, e, o, x, dfc, niv in [
        ('T1', P_, 1, 0, 10_000_000, (V, V)), ('T2', P_, 2, 4_000_000, None, (V, V)),
        ('T3', Q_, 1, 10_000_000, 10_000_000, (E, V)), ('T4', Q_, 2, -2_000_000, 10_000_000, (N, V)),
        ('T5', X_, 1, 0, 10_000_000, (N, N)), ('T6', X_, 2, 20_000_000, 10_000_000, (N, N))]]
    amostra.append(am('R1', Q_, 'reserva', 3, 91_000_000, 10_000_000, 10_000_000, (N, V)))
    am_csv = S / 'SINTETICA_ponderar_amostra.csv'
    med.gravar(am_csv, amostra, list(amostra[0]))
    dec = dict(rotulo='EBITDA (Res. CVM 156)', fundamento='declarado')
    caso = lambda i, **k: lido(i, PESOS[i][0] if i in PESOS else Q_, '100,0', 'milhoes', **(dec | k))
    completa = {i: caso(i) for i in PESOS}
    falta = lambda i: linha(i, PESOS[i][0], situacao='falta', motivo_falta='sem_ebitda')
    r1 = caso('R1', papel='reserva', substitui_company_id=cid('T3'), substitui_exercicio='2098')

    def montar(muda=None, hashes=True, registro=None):
        """Grava pesos, populacao, setor e os dois registros de hash. 'muda' altera as tabelas antes de gravar."""
        t = {'pesos_calibrados.csv': [{'company_id': cid(i), 'reference_date': '2098-12-31', 'estrato': e, 'fator_calibracao': f, 'peso_cal': w}
                                      for i, (e, w, f) in PESOS.items()],
             'pesos_reservas.csv': [{'company_id': cid('R1'), 'reference_date': '2098-12-31', 'estrato': Q_, 'peso_proprio': 10}],
             'inclusao_por_estrato.csv': [{'estrato': e, 'populacao_base': q} for e, q in ((P_, 60), (Q_, 40), (X_, 10))],
             'populacao_estrato_nivel.csv': [{'rodada': a, 'estrato': b, 'nivel': c, 'populacao_base': q} for (a, b, c), q in POP.items()],
             'setores_da_amostra.csv': [{'company_id': cid(i), 'exercicio': '2098',
                                         'setor_fca_na_data': 'Emp. Adm. Part. - Comércio' if i in ('T1', 'R1') else 'Comércio',
                                         'setor_cadastro': 'Emp. Adm. Part. - Comércio' if i == 'T2' else 'Comércio'} for i in [*PESOS, 'R1']],
             'populacao_sem_setor.csv': [],
             pond.POP_HOLDING: [{'rodada': a, 'estrato': b, 'nivel': c, 'emp_adm_part': s, 'populacao_base': h if s == 'sim' else POP[a, b, c] - h}
                                for (a, b, c), h in HOLD.items() for s in ('nao', 'sim')]}
        if muda:
            muda(t)
        (D / pond.POP_HOLDING).unlink(missing_ok=True)
        for nome, linhas in t.items():
            med.gravar(D / nome, linhas, list(linhas[0]) if linhas else ['rodada', 'estrato', 'nivel', 'linhas_sem_setor'])
        if hashes:
            h = lambda ns: {n: hashlib.sha256((D / n).read_bytes()).hexdigest() for n in ns}
            a, b = h(pond.DO_SORTEIO), h([*pond.PROPRIOS, *([pond.POP_HOLDING] if pond.POP_HOLDING in t else [])])
            if registro:
                registro(a, b)
            (D / 'insumos_sorteio.json').write_text(json.dumps({'pesos_do_medidor': a}), 'utf-8')
            (D / 'insumos_ponderacao.json').write_text(json.dumps({'arquivos': b}), 'utf-8')

    def medir(linhas, pasta, pesos=True, **k):
        c = S / f'SINTETICA_ponderar_coleta_{pasta}.csv'
        med.gravar(c, list(linhas), med.COLUNAS)
        saida = S / f'saida_ponderar_{pasta}'
        with redirect_stdout(io.StringIO()):
            r = med.medir(c, am_csv, saida, ponderacao={'pasta': D, 'insumos': D} if pesos else None, **k)
        return r[0], saida

    def tabela(saida, nome):
        with open(saida / nome, encoding='utf-8-sig', newline='') as f:
            return list(csv.DictReader(f))

    def resumo(saida):
        return {(r['recorte'], r['estimador'], r['rodada'], r['nivel'], r['medida'], r['referencia']): r for r in tabela(saida, 'ponderado_resumo.csv')}

    def confere(nome, r, **esperado):
        obtido = {k: r[k] for k in esperado}
        certo = all(abs(float(obtido[k] or 'nan') - v) < 1e-6 if isinstance(v, (int, float)) else obtido[k] == v for k, v in esperado.items())
        ok('pond ' + nome, certo, str(obtido))

    TODAS, SEM = pond.RECORTES
    VE = 'validado_ou_estimado'

    # 1. percentil: empates, limite exato e arredondamento
    import numpy as np
    um = lambda e, w: {k: float(v[0]) for k, v in pond.estatisticas(e, [w]).items()}
    # 0(1), 2%(2+3), 5%(4): total 10; mediana = 2%; p10 chega a 1 exatamente em 0; p90 = 5%; media = (0,10 + 0,20)/10 = 3%
    for e, w in (([.02, .02, 0, .05], [2, 3, 1, 4]), ([.05, .02, .02, 0], [4, 3, 2, 1])):
        s = um(e, w)
        ok('pond empates nao dependem da ordem', abs(s['erro_medio'] - .03) < 1e-12 and (s['erro_mediano'], s['erro_p10'], s['erro_p90']) == (.02, 0, .05), str(s))
    ok('pond no limite exato vale o menor erro, sem interpolar', um([.01, .03], [5, 5])['erro_mediano'] == .01)
    ok('pond um peso acima da metade decide a mediana', um([.01, .03], [4.9, 5.1])['erro_mediano'] == .03)
    # 0,1 + 0,7 = 0,8 e metade de 1,6, mas o computador soma 0,7999999999999999: sem a folga, a mediana seria 3%
    ok('pond a folga absorve o arredondamento da soma', um([.01, .02, .03], [.1, .7, .8])['erro_mediano'] == .02)
    ok('pond erros de +-1% e +-5% entram nas parcelas', (um([.01, -.01, .05, -.05], [1] * 4)['parcela_ate_1pct'],
                                                        um([.01, -.01, .05, -.05], [1] * 4)['parcela_ate_5pct']) == (.5, 1))

    # 2. sem faltas: nivel feito de estratos inteiros, W1 = W2
    montar()
    cod, sd = medir(completa.values(), 'sem_faltas')
    R = resumo(sd)
    ok('pond coleta sem faltas aceita', cod == 0)
    # -2%(30) 0%(20) 4%(40) 10%(10): acumulados 30, 50, 90, 100. Kish = 100^2/(900+400+1600+100) = 10/3
    esperado = dict(medidas=4, erro_mediano=0, erro_p10=-.02, erro_p90=.04, erro_medio=.02, abs_mediano=.02, abs_p90=.04, abs_medio=.032,
                    parcela_ate_1pct=.2, parcela_ate_5pct=.9, n_efetivo_kish=10 / 3, populacao_base_do_nivel=100)
    for est in ('W1_principal', 'W2'):
        confere(f'sem faltas, dfc2 validado, {est}', R[TODAS, est, 'dfc2', V, VE, 'cvm'], **esperado)
    ok('pond sem faltas, todas as estatisticas do W1 e do W2 sao iguais', all(
        abs(float(R[TODAS, 'W1_principal', 'dfc2', V, VE, 'cvm'][x]) - float(R[TODAS, 'W2', 'dfc2', V, VE, 'cvm'][x])) < 1e-12 for x in pond.ESTAT))
    confere('sem pesos: media simples (0+4+10-2)/4', R[TODAS, pond.SEM_PESOS, 'dfc2', V, VE, 'cvm'], erro_medio=.03, n_efetivo_kish=4,
            aviso='nao representa a base')
    # intervalo da media: 9 combinacoes (3 por estrato), a menor e a maior com chance de 1/16, acima de 2,5%
    # W1: menor = 2xT1 e 2xT4 = -1,2/100; maior = 2xT2 e 2xT3 = 5,2/100. W2: 0,6 x 0 + 0,4 x (-2%) e 0,6 x 4% + 0,4 x 10%
    confere('intervalo do W1 feito a mao', R[TODAS, 'W1_principal', 'dfc2', V, VE, 'cvm'], erro_medio_ic_inf=-.012, erro_medio_ic_sup=.052,
            replicas_validas=2000, replicas_sem_caso=0)
    confere('intervalo do W2 feito a mao', R[TODAS, 'W2', 'dfc2', V, VE, 'cvm'], erro_medio_ic_inf=-.008, erro_medio_ic_sup=.064,
            intervalo='aproximado: bootstrap por estrato, 2000 replicas, semente 20261130')
    C = pond.replicas(['b', 'a', 'a', 'a', 'b', 'c'], 1, 200)
    ok('pond bootstrap: linha 0 e a amostra e cada estrato mantem o numero de vagas', (C[0] == 1).all() and (C[:, 1:4].sum(1) == 3).all()
       and (C[:, [0, 4]].sum(1) == 2).all() and (C[:, 5] == 1).all())
    ok('pond bootstrap: mesma semente repete, outra muda', (C == pond.replicas(['b', 'a', 'a', 'a', 'b', 'c'], 1, 200)).all()
       and (C != pond.replicas(['b', 'a', 'a', 'a', 'b', 'c'], 2, 200)).any())
    antes = {n: (sd / n).read_bytes() for n in pond.ARQUIVOS}
    medir(completa.values(), 'sem_faltas')
    ok('pond rodar de novo da os mesmos arquivos', antes == {n: (sd / n).read_bytes() for n in pond.ARQUIVOS})
    # cobertura: so T2 (40) nao tem DFC -> 60/100 do peso e 3 de 4 casos
    confere('cobertura com peso e sem peso', R[TODAS, 'W1_principal', 'dfc2', V, 'ebit_mais_dfc', 'cvm'], medidas=3, sem_calculado=1, peso_sem_calculado=40,
            cobertura_calculo_sobre_referencias_peso=.6, cobertura_calculo_sobre_referencias_n=.75)

    # 3. nivel que divide o estrato, sem faltas: bloco8_3 vazio = T4 (sint_q, 15 na base) e T5, T6 (10)
    # W1: (-0,6 + 1,2)/40 = 1,5%. W2: T4 pesa 15, T5 4, T6 6: (-0,3 + 1,2)/25 = 3,6%
    confere('nivel que divide estrato, W1', R[TODAS, 'W1_principal', 'bloco8_3', N, 'ebit_mais_dva', 'cvm'], medidas=3, erro_medio=.015,
            aviso=pond.AVISO_EXEMPLOS)
    confere('nivel que divide estrato, W2', R[TODAS, 'W2', 'bloco8_3', N, 'ebit_mais_dva', 'cvm'], erro_medio=.036, populacao_coberta_w2=25,
            populacao_base_do_nivel=25, celulas_sem_cobertura_w2='')
    confere('nivel vazio nao tem a medida validado_ou_estimado', R[TODAS, 'W1_principal', 'bloco8_3', N, VE, 'cvm'],
            situacao='sem_caso_medido', sem_calculado=3, cobertura_calculo_sobre_referencias_peso=0, erro_medio='')

    # 4. com e sem Emp. Adm. Part.: T1 sai pelo FCA. W1: (1,6 + 1,0 - 0,6)/80 = 2,5%. Pelo cadastro, sairia T2 (D1)
    confere('sem holdings (FCA na data), W1', R[SEM, 'W1_principal', 'dfc2', V, VE, 'cvm'], medidas=3, erro_medio=.025, peso_medido=80)
    # D2. Base sem holdings: sint_p 60-15 = 45; sint_q 40-8 = 32. T2 pesa 45, T3 8 e T4 24: total 77 (com a base toda, seria 100 e 2,8%)
    # media (180 + 80 - 48)/77; |erro| medio 308/77 = 4%; -2%(24) 4%(45) 10%(8): p10 -2%, mediana 4% (69 >= 38,5), p90 10% (69 < 69,3)
    w2 = R[SEM, 'W2', 'dfc2', V, VE, 'cvm']
    confere('D2, estratos inteiros', w2, situacao='calculado', medidas=3, erro_medio=2.12 / 77, abs_medio=.04, erro_p10=-.02, erro_mediano=.04,
            erro_p90=.1, parcela_ate_5pct=69 / 77, n_efetivo_kish=5929 / 2665, populacao_base_do_nivel=77, populacao_coberta_w2=77,
            celulas_sem_cobertura_w2='')
    # intervalo: sem T1, sint_p some em 1/4 das replicas, e so sint_q vale: -2% (1/16) e 10% (1/16) sao os extremos, acima de 2,5%
    confere('D2, intervalo feito a mao', w2, erro_medio_ic_inf=-.02, erro_medio_ic_sup=.1)
    ok('pond D2, replicas com sint_p vazio (perto de 1/4 de 2000)', 400 < int(w2['replicas_com_celula_coberta_vazia']) < 600)
    # nivel vazio do bloco8_3: T4 15-3 = 12; T5 e T6 dividem 10-5 = 5 em 2 e 3: (-24 + 60)/17. Com a base toda, 3,6%
    g = ('bloco8_3', N, 'ebit_mais_dva', 'cvm')
    confere('D2, nivel que divide o estrato', R[SEM, 'W2', *g], erro_medio=.36 / 17, populacao_coberta_w2=17, populacao_base_do_nivel=17)
    confere('D2 nao muda o W2 com todas', R[TODAS, 'W2', *g], erro_medio=.036, populacao_coberta_w2=25)
    cel = tabela(sd, 'ponderado_celulas.csv')
    umacel = lambda t, **k: [r for r in t if all(r[c] == v for c, v in k.items())]
    confere('D2, tamanho da celula com e sem holdings', umacel(cel, recorte=SEM, rodada='bloco8_3', nivel=N, medida='ebit_mais_dva', referencia='cvm',
            estrato=Q_)[0], populacao_base_com_holdings=15, populacao_base_do_recorte=12, peso_da_celula_no_w2=12, celula_e_estrato_inteiro='nao')
    par = json.loads((sd / 'ponderado_parametros.json').read_text('utf-8'))
    ok('pond D1: fonte e nome dos recortes gravados', (par['fonte_do_setor'], par['nome_dos_recortes_no_relatorio'], par['w2_sem_holdings']) ==
       ('setor_fca_na_data', 'com e sem companhias de administração de participações', 'calculado'))
    # celula so com holdings: T5 e T6 sao holdings e todo o estrato X (10) tambem. Sobra T4: -2%, na celula de 12
    def so_holdings(t):
        for r in t['setores_da_amostra.csv']:
            if r['company_id'] in (cid('T5'), cid('T6')):
                r['setor_fca_na_data'] = 'Emp. Adm. Part.'
        for r in t[pond.POP_HOLDING]:
            if r['estrato'] == X_:
                r['populacao_base'] = 10 if r['emp_adm_part'] == 'sim' else 0
    montar(so_holdings)
    _, sh = medir(completa.values(), 'so_holdings')
    confere('D2, celula so com holdings sai da conta e nao e falta de cobertura', resumo(sh)[SEM, 'W2', *g], erro_medio=-.02,
            populacao_base_do_nivel=12, populacao_coberta_w2=12, celulas_sem_cobertura_w2='')
    confere('D2, essa celula continua na tabela', umacel(tabela(sh, 'ponderado_celulas.csv'), recorte=SEM, rodada='bloco8_3', nivel=N,
            medida='ebit_mais_dva', referencia='cvm', estrato=X_)[0], populacao_base_do_recorte=0, cobertura_w2='sem_populacao_no_recorte', peso_da_celula_no_w2=0)
    # duas linhas da base sem setor: contadas a parte; so o W2 sem holdings deixa de ser calculado
    SEM2 = [{'rodada': ro, 'estrato': P_, 'nivel': V, 'linhas_sem_setor': 2} for ro in ('bloco8_3', 'dfc2')]
    def sem_setor(t):
        t['populacao_sem_setor.csv'] = list(SEM2)
        del t[pond.POP_HOLDING]
    montar(sem_setor)
    _, ss = medir(completa.values(), 'sem_setor')
    RS = resumo(ss)
    confere('D2, base com linha sem setor: W2 sem holdings nao e calculado', RS[SEM, 'W2', 'dfc2', V, VE, 'cvm'], situacao=pond.W2_SEM_SETOR + '2',
            erro_medio='', populacao_base_do_nivel='')
    ok('pond D2, com linha sem setor, nenhum W2 sem holdings sai', all(r['situacao'] == pond.W2_SEM_SETOR + '2' and not r['erro_medio']
       for k, r in RS.items() if k[:2] == (SEM, 'W2')))
    ok('pond D2, com linha sem setor, todo o resto do resumo fica igual', all(all(r[c] == R[k][c] for c in r if c != 'populacao_base_do_nivel')
       for k, r in RS.items() if k[:2] != (SEM, 'W2')) and all(r == R[k] for k, r in RS.items() if k[0] == TODAS))
    ok('pond D2, as linhas sem setor aparecem nos parametros', json.loads((ss / 'ponderado_parametros.json').read_text('utf-8'))
       ['linhas_da_base_sem_setor'] == [{'rodada': ro, 'estrato': P_, 'nivel': V, 'n': 2} for ro in ('bloco8_3', 'dfc2')])
    montar()

    # 5. falta: T2 (40) sem reserva. W1: -2%(30) 0%(20) 10%(10), media 0,4/60. W2: T1 passa a pesar 60, media 0,4/100
    _, sd = medir((completa | {'T2': falta('T2')}).values(), 'falta')
    R = resumo(sd)
    confere('falta, W1 nao recalibra', R[TODAS, 'W1_principal', 'dfc2', V, VE, 'cvm'], medidas=3, peso_medido=60, erro_medio=.4 / 60, erro_mediano=-.02,
            parcela_ate_1pct=20 / 60)
    confere('falta, W2 volta ao tamanho do estrato', R[TODAS, 'W2', 'dfc2', V, VE, 'cvm'], erro_medio=.004, erro_mediano=0, parcela_ate_1pct=.6,
            n_efetivo_kish=10000 / 4600, populacao_coberta_w2=100)
    vazias = int(R[TODAS, 'W2', 'dfc2', V, VE, 'cvm']['replicas_com_celula_coberta_vazia'])
    ok('pond falta: replicas com a celula vazia sao contadas (esperado perto de 1/4 de 2000)', 400 < vazias < 600, str(vazias))
    f = [r for r in tabela(sd, 'ponderado_faltas.csv') if r['recorte'] == TODAS]
    acha = lambda t, **k: [r for r in t if all(r[c] == v for c, v in k.items())]
    confere('peso da falta por estrato, na vaga', acha(f, conjunto='vaga', estrato=P_, situacao='falta_sem_reserva')[0], n=1, peso_cal=40,
            parcela_da_base_do_estrato_com_holdings=2 / 3, motivo_falta='sem_ebitda')
    confere('peso da falta por estrato, na medida', acha(f, conjunto='medida', rodada='dfc2', medida=VE, referencia='cvm', estrato=P_,
                                                         situacao='sem_leitura')[0], n=1, peso_cal=40, motivo_falta='sem_ebitda')
    ok('pond o peso das vagas de cada estrato da a base', all(abs(sum(float(r['peso_cal']) for r in acha(f, conjunto='vaga', estrato=e)) - q) < 1e-6
                                                              for e, q in ((P_, 60), (Q_, 40), (X_, 10))))
    ok('pond vazio_outras_causas tem o aviso so nas suas linhas', {r['estrato'] for r in f if r['aviso']} == {X_}
       and all(r['aviso'] == pond.AVISO_EXEMPLOS for r in acha(f, estrato=X_)))

    # 6. reserva com outro nivel: T3 (estimado no bloco8_3) falta e entra R1 (vazio, +1%), com o peso 10 do T3
    com_reserva = list((completa | {'T3': falta('T3')}).values()) + [r1]
    _, sd = medir(com_reserva, 'reserva')
    R = resumo(sd)
    g = ('bloco8_3', N, 'ebit_mais_dva', 'cvm')
    # W1: (0,1 - 0,6 + 1,2)/50. W2: sint_q vale 15 (R1 3,75 e T4 11,25): (0,0375 - 0,225 + 1,2)/25
    # peso proprio: R1 vale 10 x 2 = 20: (0,2 - 0,6 + 1,2)/60. So titulares: 0,6/40
    confere('reserva herda o peso e entra no proprio nivel', R[TODAS, 'W1_principal', *g], medidas=4, por_reserva_nas_medidas=1, peso_medido=50, erro_medio=.014)
    confere('reserva no W2', R[TODAS, 'W2', *g], erro_medio=.0405)
    confere('reserva com o peso proprio', R[TODAS, 'reserva_peso_proprio', *g], peso_medido=60, erro_medio=.8 / 60)
    confere('so titulares lidos', R[TODAS, 'so_titulares_lidos', *g], medidas=3, por_reserva_nas_medidas=0, peso_medido=40, erro_medio=.015)
    confere('o nivel do titular substituido fica sem caso e sem cobertura', R[TODAS, 'W2', 'bloco8_3', E, VE, 'cvm'], situacao='sem_caso_medido',
            medidas=0, populacao_coberta_w2=0, celulas_sem_cobertura_w2=f'{Q_} (25)')
    cel = tabela(sd, 'ponderado_celulas.csv')
    confere('celula sem caso aparece na tabela', acha(cel, recorte=TODAS, rodada='bloco8_3', nivel=E, medida=VE, referencia='cvm', estrato=Q_)[0],
            cobertura_w2='sem_cobertura', populacao_base_com_holdings=25, celula_e_estrato_inteiro='nao', peso_da_celula_no_w2=0)
    confere('dfc2: T3 nunca entra junto com R1', R[TODAS, 'W1_principal', 'dfc2', V, VE, 'cvm'], medidas=4, peso_medido=100, erro_medio=(1.6 + .1 - .6) / 100)
    confere('sem holdings, vale o setor da companhia lida (R1)', R[SEM, 'W1_principal', *g], medidas=3, por_reserva_nas_medidas=0, erro_medio=.015)
    # D2: na dfc2 sobram T2 (45) e T4 (32): (180 - 64)/77. A celula de T3 no bloco8_3 (25-5 = 20) fica sem caso
    confere('D2 com reserva holding', R[SEM, 'W2', 'dfc2', V, VE, 'cvm'], medidas=2, erro_medio=1.16 / 77)
    confere('D2, celula sem cobertura com o tamanho sem holdings', R[SEM, 'W2', 'bloco8_3', E, VE, 'cvm'], situacao='sem_caso_medido',
            celulas_sem_cobertura_w2=f'{Q_} (20)')
    confere('a falta do titular substituido continua contada', acha(tabela(sd, 'ponderado_faltas.csv'), recorte=TODAS, conjunto='vaga', estrato=Q_,
                                                                     situacao='reserva_lida')[0], n=1, peso_cal=10, motivo_falta='sem_ebitda')

    # 7. celula sem nenhum caso num nivel com outra celula coberta: T5 e T6 faltam; so T4 (celula de 15) sobra
    _, sd = medir((completa | {i: falta(i) for i in ('T5', 'T6')}).values(), 'celula')
    confere('celula sem cobertura nao recebe peso', resumo(sd)[TODAS, 'W2', *g], erro_medio=-.02, populacao_coberta_w2=15, populacao_base_do_nivel=25,
            celulas_sem_cobertura_w2=f'{X_} (10)', intervalo='nao calculado', erro_medio_ic_inf='', aviso='')

    # 8. tipos de caso sem medida e referencias separadas: T1 so ajustado, T2 perto de zero, T3 sem prova, T4 em cvm
    tipos = completa | {
        'T1': lido('T1', P_, '', 'milhoes', ajustado_presenca='sim', ajustado_pagina='1', ajustado_rotulo_literal='EBITDA Ajustado',
                   ajustado_valor_impresso='100,0', ajustado_valor_reais='100000000'),
        'T2': lido('T2', P_, '0,5', 'milhoes', **dec), 'T3': lido('T3', Q_, '100,0', 'milhoes')}
    _, sd = medir(tipos.values(), 'tipos')
    R = resumo(sd)
    confere('tipos, cvm', R[TODAS, 'W1_principal', 'dfc2', V, VE, 'cvm'], medidas=1, peso_medido=30, peso_sem_referencia=30, peso_perto_de_zero=40,
            erro_medio=-.02, intervalo='nao calculado')
    confere('tipos, cvm_sem_prova so com T3', R[TODAS, 'W1_principal', 'dfc2', V, VE, 'cvm_sem_prova'], medidas=1, peso_medido=10, erro_medio=.1)
    confere('tipos, ajustado so com T1', R[TODAS, 'W1_principal', 'dfc2', V, VE, 'ajustado'], medidas=1, peso_medido=20, erro_medio=0)
    f = [r for r in tabela(sd, 'ponderado_faltas.csv') if r['recorte'] == TODAS and r['conjunto'] == 'medida']
    f = acha(f, rodada='dfc2', medida=VE, referencia='cvm')
    ok('pond tipos: peso de cada tipo por estrato', [(r['estrato'], r['situacao'], float(r['peso_cal'])) for r in f] ==
       [(P_, 'perto_de_zero', 40), (P_, 'sem_referencia', 20), (Q_, 'medida', 30), (Q_, 'sem_referencia', 10), (X_, 'sem_calculado', 10)], str(f))

    # A3: T1 com problema no cvm (so ajustado), T2 com conflito no ajustado, T3 com ajustado sem prova
    a3 = tipos | {'T2': completa['T2'] | {'ajustado_presenca': 'conflito', 'observacao': 'x'},
                  'T3': tipos['T3'] | {'ajustado_presenca': 'sem_prova', 'observacao': 'x'}}
    _, sd = medir(a3.values(), 'a3')
    R = resumo(sd)
    confere('A3, o conflito no ajustado de T2 nao tira o cvm', R[TODAS, 'W1_principal', 'dfc2', V, VE, 'cvm'], medidas=2, peso_medido=70,
            peso_sem_referencia=30, erro_medio=(40 * .04 - 30 * .02) / 70)
    confere('A3, ajustado so com T1; os outros 80 ficam sem referencia', R[TODAS, 'W1_principal', 'dfc2', V, VE, 'ajustado'], medidas=1,
            peso_medido=20, peso_sem_referencia=80)
    f = [r for r in tabela(sd, 'ponderado_faltas.csv') if r['recorte'] == TODAS and r['conjunto'] == 'medida']
    quadro = lambda q: [(r['estrato'], r['situacao'], r['campo_sem_valor'], float(r['peso_cal'])) for r in acha(f, rodada='dfc2', medida=VE, referencia=q)]
    ok('pond A3, peso de cada problema do ajustado', quadro('ajustado') == [(P_, 'medida', '', 20), (P_, 'sem_referencia', 'ajustado_conflito', 40),
       (Q_, 'sem_referencia', '', 30), (Q_, 'sem_referencia', 'ajustado_sem_prova', 10), (X_, 'sem_referencia', '', 10)], str(quadro('ajustado')))
    ok('pond A3, peso do cvm vazio', quadro('cvm') == [(P_, 'medida', '', 40), (P_, 'sem_referencia', 'cvm_vazio', 20), (Q_, 'medida', '', 30),
       (Q_, 'sem_referencia', '', 10), (X_, 'sem_calculado', '', 10)], str(quadro('cvm')))
    ok('pond A3, nenhum peso some em nenhuma medida e referencia', all(abs(sum(float(r['peso_cal']) for r in acha(f, rodada=ro, medida=m, referencia=q))
       - 110) < 1e-6 for ro in ('bloco8_3', 'dfc2') for m in med.MEDIDAS for q in med.REFERENCIAS))

    # 9. as saidas sem pesos nao mudam, e a trava das vagas continua valendo
    _, s0 = medir(com_reserva, 'sem_pesos', pesos=False)
    _, s1 = medir(com_reserva, 'reserva')
    nomes = ('erro_por_estrato.csv', 'detalhe_por_vaga.csv', 'contagens.csv', 'validacao.csv')
    ok('pond as quatro saidas antigas sao identicas com e sem pesos', all((s0 / n).read_bytes() == (s1 / n).read_bytes() for n in nomes)
       and not list(s0.glob('ponderado_*')) and {p.name for p in s1.glob('ponderado_*')} == set(pond.ARQUIVOS))
    pendente = [r for r in com_reserva if r is not r1]
    cod, sd = medir(pendente, 'reserva')
    ok('pond vaga pendente bloqueia e apaga o ponderado antigo', cod == 3 and not list(sd.glob('ponderado_*')))
    cod, sd = medir(pendente, 'parcial', parcial=True)
    ok('pond --parcial com pendencia mede sem pesos, mas nao pondera', cod == 0 and (sd / 'erro_por_estrato.csv').exists() and not list(sd.glob('ponderado_*')))
    cod, sd = medir([r for r in com_reserva if r is not r1] + [r1 | {'substitui_company_id': '', 'substitui_exercicio': ''}], 'reserva_solta')
    ok('pond reserva sem titular na coleta bloqueia', cod == 3 and not list(sd.glob('ponderado_*')))

    # 10. recusas: cada defeito com os hashes certos, para testar a conferencia do conteudo, e depois os hashes
    tenta = lambda: medir(completa.values(), 'recusa')
    tira = lambda n, c, v: lambda t: t[n][0].update({c: v})

    def recusa_com(nome, trecho, muda=None, **k):
        montar(muda, **k)
        try:
            tenta()
        except SystemExit as e:
            return ok(f'pond recusa: {nome}', trecho in str(e), f'-> {str(e)[:110]}')
        except Exception as e:  # erro do Python nao vale como recusa
            return ok(f'pond recusa: {nome}', False, f'-> {type(e).__name__}')
        ok(f'pond recusa: {nome}', False, 'aceitou')

    for v in ('', 'nan', '0', '-1', 'x'):
        recusa_com(f'peso_cal {v!r}', 'peso ausente ou invalido', tira('pesos_calibrados.csv', 'peso_cal', v))
    recusa_com('peso proprio vazio', 'peso ausente ou invalido', tira('pesos_reservas.csv', 'peso_proprio', ''))
    recusa_com('titular sem linha de peso', 'peso ausente para', lambda t: t['pesos_calibrados.csv'].pop())
    recusa_com('reserva sem linha de peso', 'peso ausente para', tira('pesos_reservas.csv', 'company_id', 'SINTETICA_OUTRA'))
    for nome in (*pond.DO_SORTEIO, *pond.PROPRIOS[:2], pond.POP_HOLDING):
        recusa_com(f'chave repetida em {nome}', 'chave repetida', lambda t, n=nome: t[n].append(dict(t[n][0])))
    recusa_com('estrato do peso diferente da amostra', 'estrato ou data diferente', tira('pesos_calibrados.csv', 'estrato', Q_))
    recusa_com('fator que muda dentro do estrato', 'fator_calibracao muda', tira('pesos_calibrados.csv', 'fator_calibracao', 3))
    recusa_com('soma do peso_cal diferente da base', 'nao da a populacao', tira('pesos_calibrados.csv', 'peso_cal', 21))
    recusa_com('populacao por nivel diferente da inclusao', 'nao bate com inclusao', tira('populacao_estrato_nivel.csv', 'populacao_base', 59))
    def troca_nivel(t):
        for r in t['populacao_estrato_nivel.csv']:
            if (r['rodada'], r['nivel']) == ('bloco8_3', 'estimado'):
                r['nivel'] = 'validado'
    recusa_com('nivel de um caso sem populacao na base', 'celula sem populacao', troca_nivel)
    recusa_com('setor vazio', 'setor vazio', tira('setores_da_amostra.csv', 'setor_fca_na_data', ''))
    def muda_pop(q_nao, q_sim, rodada='bloco8_3', estrato=P_):  # troca as contagens da celula (nivel validado)
        def f(t):
            for r in t[pond.POP_HOLDING]:
                if (r['rodada'], r['estrato'], r['nivel']) == (rodada, estrato, V):
                    r['populacao_base'] = q_sim if r['emp_adm_part'] == 'sim' else q_nao
        return f
    def duas(*fs):
        return lambda t: [f(t) for f in fs]
    recusa_com('D2: nao + sim diferente da celula', 'nao bate com populacao_estrato_nivel', muda_pop(45, 16))
    recusa_com('D2: holdings do estrato mudam entre as rodadas', 'muda entre as rodadas', muda_pop(44, 16))
    recusa_com('D2: mais holdings na amostra que na base', 'mais casos que a base', duas(muda_pop(60, 0), muda_pop(60, 0, 'dfc2')))
    recusa_com('D2: situacao desconhecida', 'nao bate com populacao_estrato_nivel', tira(pond.POP_HOLDING, 'emp_adm_part', 'talvez'))
    recusa_com('D2: contagem negativa', 'contagem invalida', tira(pond.POP_HOLDING, 'populacao_base', '-1'))
    recusa_com('D2: celula a menos', 'nao bate com populacao_estrato_nivel', lambda t: t[pond.POP_HOLDING].pop())
    recusa_com('D2: base com setor, mas sem a populacao por situacao', f'sem hash registrado: {pond.POP_HOLDING}', lambda t: t.pop(pond.POP_HOLDING) and None)
    recusa_com('D2: linha sem setor e populacao por situacao juntas', 'esta registrado', lambda t: t.update({'populacao_sem_setor.csv': list(SEM2)}))
    for nome, regs in [('so numa rodada', SEM2[:1]), ('mais que a celula', [r | {'linhas_sem_setor': 61} for r in SEM2]),
                       ('zero', [r | {'linhas_sem_setor': 0} for r in SEM2]), ('celula desconhecida', [r | {'nivel': N} for r in SEM2])]:
        recusa_com(f'D2: linhas sem setor, {nome}', 'populacao_sem_setor.csv nao bate',
                   lambda t, regs=regs: (t.update({'populacao_sem_setor.csv': regs}), t.pop(pond.POP_HOLDING)))
    recusa_com('D2: chave repetida nas linhas sem setor', 'chave repetida em populacao_sem_setor.csv',
               lambda t: t.update({'populacao_sem_setor.csv': SEM2 + SEM2[:1]}))
    for nome in (*pond.DO_SORTEIO, *pond.PROPRIOS, pond.POP_HOLDING):
        recusa_com(f'hash diferente: {nome}', f'hash diferente do registrado: {nome}',
                   registro=lambda a, b, n=nome: (a if n in a else b).update({n: '0' * 64}))
        recusa_com(f'sem hash registrado: {nome}', f'sem hash registrado: {nome}', registro=lambda a, b, n=nome: (a if n in a else b).pop(n))
    recusa_com('hash de outro arquivo registrado que falta', 'arquivo ausente', registro=lambda a, b: a.update({'4_calibrar_pesos.py': '0' * 64}))
    montar()
    import inspect
    ok('pond D1: nao ha opcao de fonte do setor', list(inspect.signature(pond.preparar).parameters) == ['amostra', 'pasta', 'insumos']
       and "'--setor'" not in (AQUI / 'medir_erro.py').read_text('utf-8') and pond.FONTE_SETOR == 'setor_fca_na_data')
    recusa_com('arquivo com a chave do setor, mas sem a coluna do FCA', 'sem as colunas', lambda t: [r.pop('setor_fca_na_data') for r in t['setores_da_amostra.csv']])
    montar()
    ok('pond recusa nao deixa arquivo ponderado', not list((S / 'saida_ponderar_recusa').glob('ponderado_*')))

    # 11. ponderar() confere as vagas por conta propria, mesmo se medir_erro.py errar
    linhas = med.ler_tabela(am_csv, ['company_id'])
    am_ = med.por_chave([a | {'exercicio': a['reference_date'][:4]} for a in linhas], 'amostra')
    prep = pond.preparar(am_, D, D)
    vagas = [{'titular': (cid(i), '2098'), 'estrato': e, 'situacao': 'titular_lido', 'motivo': '', 'obs': (cid(i), '2098')} for i, (e, _, _) in PESOS.items()]
    troca = lambda j, **k: [v | k if i == j else v for i, v in enumerate(vagas)]
    rk = (cid('R1'), '2098')
    for nome, vs in [('reserva sem titular', troca(2, titular=rk, obs=rk)), ('reserva marcada como titular', troca(2, obs=rk)),
                     ('titular e reserva juntos', vagas + [vagas[2] | {'obs': rk, 'situacao': 'reserva_lida'}]),
                     ('mesmo caso em duas vagas', troca(3, obs=(cid('T3'), '2098'), situacao='reserva_lida')),
                     ('vaga pendente', troca(2, obs=None, situacao='substituicao_pendente')), ('vaga a menos', vagas[:-1]),
                     ('reserva de outro estrato', troca(0, obs=rk, situacao='reserva_lida'))]:
        recusa(f'pond vagas: {nome}', lambda vs=vs: pond.ponderar([], vs, am_, prep, S / 'saida_ponderar_recusa', n_replicas=2))

    # 12. arquivos reais de populacao e setor: so contagens, sem medir nada
    with open(AQUI / 'populacao_estrato_nivel.csv', encoding='utf-8-sig', newline='') as h:
        pop = list(csv.DictReader(h))
    with open(AQUI.parent / 'inclusao_por_estrato.csv', encoding='utf-8-sig', newline='') as h:
        inc = {r['estrato']: int(r['populacao_base']) for r in csv.DictReader(h)}
    for ro in ('bloco8_3', 'dfc2'):
        ok(f'pond populacao real bate com inclusao_por_estrato.csv ({ro})', {e: sum(int(r['populacao_base']) for r in pop if (r['rodada'], r['estrato']) == (ro, e))
           for e in {r['estrato'] for r in pop}} == inc and list(pop[0]) == ['rodada', 'estrato', 'nivel', 'populacao_base'])
    with open(AQUI / 'setores_da_amostra.csv', encoding='utf-8-sig', newline='') as h:
        st = list(csv.DictReader(h))
    with open(AQUI / 'chaves.csv', encoding='utf-8-sig', newline='') as h:
        ch = {(r['company_id'], r['exercicio']) for r in csv.DictReader(h)}
    ok('pond setores reais: as 133 chaves, so com chave e setor', len(st) == 133 and {(r['company_id'], r['exercicio']) for r in st} == ch
       and list(st[0]) == ['company_id', 'exercicio', 'setor_cadastro', pond.FONTE_SETOR] and all(r[pond.FONTE_SETOR] for r in st))
    # D2 com os arquivos reais: confere os hashes e a estrutura, e mostra se o W2 sem holdings pode ser calculado
    reg = json.loads((AQUI / 'insumos_ponderacao.json').read_text('utf-8'))['arquivos']
    ok('pond hashes reais de insumos_ponderacao.json', all(hashlib.sha256((AQUI / n).read_bytes()).hexdigest() == x for n, x in reg.items())
       and set(pond.PROPRIOS) <= set(reg), str(len(reg)))
    cel_real = {(r['rodada'], r['estrato'], r['nivel']): int(r['populacao_base']) for r in pop}
    sem_h, sem_s = pond.populacao_sem_holdings(AQUI, pond.POP_HOLDING in reg, cel_real, {}, set())
    n = sum(q for k, q in sem_s.items() if k[0] == 'dfc2')
    with open(AQUI / 'linhas_sem_setor_fca.csv', encoding='utf-8-sig', newline='') as h:
        chaves_sem = [(r['company_id'], r['exercicio']) for r in csv.DictReader(h)]
    ok('pond D2 real: linhas sem setor contadas a parte, fora da amostra, e W2 sem holdings so sem elas', (sem_h is None) == (n > 0)
       and len(chaves_sem) == len(set(chaves_sem)) == n and not set(chaves_sem) & ch, f'{n} linhas sem setor')
