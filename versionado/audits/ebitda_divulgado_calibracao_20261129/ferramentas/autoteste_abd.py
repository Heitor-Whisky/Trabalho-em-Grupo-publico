"""Testes SINTETICOS das decisoes A, B e D (29/11/2026, antes dos titulares) e do pacote do leitor. Chamado por
autoteste_sintetico.py; nao roda sozinho. Nada vem de companhia real, salvo as conferencias de forma do fim.
Os casos do W2 sem holdings ficam em autoteste_ponderar.py."""
import csv, hashlib, importlib.util, io, json, shutil
from collections import Counter
from contextlib import redirect_stdout
from pathlib import Path

MARCA = 'DECIDIDO PELO PESQUISADOR (29/11/2026, antes dos titulares)'
MARCA_F = 'DECIDIDO PELO PESQUISADOR (29/11/2026, F1 a F8)'
MARCA_D = 'DECIDIDO PELO PESQUISADOR (29/11/2026, D01 a D14)'


def carregar(caminho):
    spec = importlib.util.spec_from_file_location(caminho.stem, caminho)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def rodar(ok, recusa, med, problemas, t1, coleta, medir, S, AQUI):
    def para(nome, trecho, f):
        try:
            with redirect_stdout(io.StringIO()):
                f()
        except SystemExit as e:
            return ok(nome, trecho in str(e), f'-> {str(e)[:110]}')
        except Exception as e:  # erro do Python nao vale como recusa
            return ok(nome, False, f'-> {type(e).__name__}')
        ok(nome, False, 'aceitou')

    # ---------- A3: cada campo e independente ----------
    sem_aj = dict.fromkeys(med.CAMPOS_AJUSTADO, '')
    ok('a3 campos do ajustado que ficam vazios', set(med.CAMPOS_AJUSTADO) == {
        'ajustado_pagina', 'ajustado_rotulo_literal', 'ajustado_valor_impresso', 'ajustado_unidade_literal', 'ajustado_unidade',
        'ajustado_valor_reais', 'ajustes_literal'}, str(med.CAMPOS_AJUSTADO))
    cvm_vazio = {c: '' for c in med.COLUNAS if c.startswith('cvm_')} | dict.fromkeys(med.CAMPOS_CONCILIACAO, '') | {
        'conciliacao_fecha': 'nao_apresentada', 'observacao': 'A3, cvm: conflito; p. 1 e p. 9 (sintético)'}
    for s in ('conflito', 'sem_prova'):
        x = sem_aj | {'ajustado_presenca': s, 'observacao': f'A3, ajustado: {s}; p. 1 (sintético)'}
        r = t1 | x
        ok(f'a3 ajustado {s}: a linha e aceita e o cvm continua', not problemas(**x) and med.referencia(r, 'cvm') is not None
           and med.referencia(r, 'ajustado') is None, str(problemas(**x)))
        ok(f'a3 {s} sem observacao: unico problema', problemas(**(x | {'observacao': ''})) == ['ajustado com problema (A3) sem observacao'],
           str(problemas(**(x | {'observacao': ''}))))
        for c in med.CAMPOS_AJUSTADO:
            pr = problemas(**(x | {c: '1'}))
            ok(f'a3 {s} com {c} preenchido e recusado', any('tem de ficar vazios' in m and c in m for m in pr), str(pr)[:110])
        ok(f'a3 {s} sem valor em nenhum campo nao pode ser lido', problemas(**(x | cvm_vazio)) == ['lido sem nenhum valor'],
           str(problemas(**(x | cvm_vazio))))
    for s in ('', 'talvez', 'Conflito'):
        ok(f'a3 estado {s!r} recusado', any('ajustado_presenca' in m for m in problemas(**(sem_aj | {'ajustado_presenca': s, 'observacao': 'x'}))))
    ok('a3 controle: "nao" continua sem exigir observacao', not problemas(**(sem_aj | {'ajustado_presenca': 'nao', 'observacao': ''})))
    ok('a3 controle: "sim" sem valor continua recusado', any('ajustado_presenca' in m for m in problemas(**(sem_aj | {'ajustado_presenca': 'sim'}))))
    # F3: outra duvida num so campo. O programa aceita o mesmo preenchimento de A3, sem ver o motivo
    for d in ('número ilegível', 'período não identificado'):
        x = sem_aj | {'ajustado_presenca': 'sem_prova', 'observacao': f'A3, ajustado: {d}; p. 1 (sintético)'}
        ok(f'f3 ajustado com {d}: sem_prova, e o cvm continua', not problemas(**x) and med.referencia(t1 | x, 'cvm') is not None
           and med.referencia(t1 | x, 'ajustado') is None and med.campo_sem_valor(t1 | x, 'ajustado') == 'ajustado_sem_prova', str(problemas(**x)))
        x = cvm_vazio | {'observacao': f'A3, cvm: {d}; p. 1 (sintético)'}
        ok(f'f3 cvm com {d}: cvm vazio, e o ajustado continua', not problemas(**x) and med.referencia(t1 | x, 'cvm') is None
           and med.referencia(t1 | x, 'ajustado') is not None, str(problemas(**x)))
    for m in ('valor_ilegivel', 'periodo_nao_identificado'):
        falta = dict.fromkeys(med.COLUNAS, '') | {c: t1[c] for c in ('company_id', 'exercicio', 'estrato', 'papel', 'lido_por', 'lido_em')}
        ok(f'f3 sem nenhum valor e falta {m}', not med.validar(falta | {'situacao': 'falta', 'motivo_falta': m}, t1))
    r = t1 | cvm_vazio
    ok('a3 problema so no cvm: cvm vazio, motivo em observacao, ajustado continua', not problemas(**cvm_vazio) and
       [bool(med.referencia(r, q)) for q in med.REFERENCIAS] == [False, False, True], str(problemas(**cvm_vazio)))
    for c, v in (('cvm_rotulo_literal', 'EBITDA'), ('cvm_valor_reais', '1'), ('cvm_fundamento', 'rotulo_sem_qualificador')):
        ok(f'a3 cvm vazio com {c} preenchido continua recusado', bool(problemas(**(cvm_vazio | {c: v}))))
    for m in ('valores_conflitantes', 'escopo_nao_identificado', 'unidade_nao_identificada'):
        falta = dict.fromkeys(med.COLUNAS, '') | {c: t1[c] for c in ('company_id', 'exercicio', 'estrato', 'papel', 'lido_por', 'lido_em')}
        ok(f'a3 sem nenhum valor e falta {m}', not med.validar(falta | {'situacao': 'falta', 'motivo_falta': m}, t1))

    # contagem: T1 com conflito no ajustado, T3 com ajustado sem prova, T5 com problema so no cvm (era "so ajustado")
    por = {r['company_id'][-2:]: r for r in coleta}
    novos = {'T1': por['T1'] | sem_aj | {'ajustado_presenca': 'conflito', 'observacao': 'sintético'},
             'T3': por['T3'] | {'ajustado_presenca': 'sem_prova', 'observacao': 'sintético'},
             'T5': por['T5'] | {'observacao': 'A3, cvm: conflito (sintético)'}}
    cod, res, det, vagas, prob = medir([novos.get(r['company_id'][-2:], r) for r in coleta], 'a3')
    R = {(r['estrato'], r['rodada'], r['medida'], r['referencia']): r for r in res or []}
    chave = lambda q: ('sintetico_a', 'dfc2', 'validado_ou_estimado', q)
    ok('a3 medicao aceita, sem vaga perdida', cod == 0 and not prob and len(vagas) == 8 and len(det) == 336, str(prob))
    ok('a3 ajustado: so T5 e medido; conflito e sem_prova ficam em sem_referencia', cod == 0 and
       (R[chave('ajustado')]['medidas'], R[chave('ajustado')]['sem_referencia'], R[chave('ajustado')]['vagas']) == (1, 5, 6))
    ok('a3 cvm: as contas nao mudam por causa do ajustado', cod == 0 and (R[chave('cvm')]['medidas'], R[chave('cvm')]['sem_referencia'],
                                                                        R[chave('cvm')]['erro_mediano']) == (4, 1, -0.005))
    with open(S / 'saida_medir_a3/contagens.csv', encoding='utf-8-sig', newline='') as h:
        tudo = list(csv.DictReader(h))
    c = {(x['estrato'], x['situacao']): int(x['n']) for x in tudo if x['conjunto'] == 'campo_sem_valor'}
    ok('a3 contagens.csv: as 8 vagas e as 3 reservas continuam contadas', [sum(int(x['n']) for x in tudo if x['conjunto'] == q)
                                                                        for q in ('vaga', 'reserva')] == [8, 3])
    ok('a3 contagens.csv mostra cada caso uma vez', c == {('sintetico_a', s): 1 for s in ('ajustado_conflito', 'ajustado_sem_prova', 'cvm_vazio')}, str(c))

    # ---------- A5, A7 e A8: prova da norma ----------
    nota = 'O EBITDA parte das demonstrações elaboradas de acordo com as normas da CVM'
    for x in [dict(cvm_nota_literal=nota), dict(cvm_rotulo_literal='EBITDA CVM'), dict(cvm_rotulo_literal='EBITDA (ICVM 527)'),
              dict(cvm_nota_literal='EBITDA calculado conforme a Resolução CVM 156')]:
        ok(f'a7 {x}: conciliacao que fecha e aceita', not problemas(**x), str(problemas(**x)))
    ok('a7 nao afrouxa: conciliacao que nao fecha continua recusada', 'fundamento conciliacao sem conta que fecha' in problemas(
        cvm_nota_literal=nota, dda_impresso='500,0', dda_reais='500000', conciliacao_fecha='nao'))
    ok('a7 nao afrouxa: declarado sem declaracao continua recusado', any('sem CVM' in m for m in problemas(cvm_fundamento='declarado')))
    nao_contabil = 'EBITDA não é medida contábil. Calculado conforme a Resolução CVM 156'
    ok('a5 "medida nao contabil" nao impede conciliacao', not problemas(cvm_nota_literal=nao_contabil))
    ok('a5 a mesma frase continua impedindo declarado', bool(problemas(cvm_nota_literal=nao_contabil, cvm_fundamento='declarado')))
    ex = dict(resultado_financeiro_rotulo_literal='Resultado financeiro líquido (ex-variação cambial) ; Variação cambial',
              resultado_financeiro_impresso='(60,0) ; (40,0)', conciliacao_fecha='nao_verificavel')
    ok('a8 ex-X impede conciliacao, mas nao declarado', problemas(**ex) == ['fundamento conciliacao sem conta que fecha']
       and not problemas(**ex, cvm_rotulo_literal='EBITDA (Res. CVM 156)', cvm_fundamento='declarado'))
    incompleta = dict.fromkeys(med.CAMPOS_CONCILIACAO, '') | {'conciliacao_fecha': 'nao_apresentada', 'observacao': 'Outros ajustes 40,0',
                                                              'cvm_rotulo_literal': 'EBITDA (Res. CVM 156)'}
    ok('a6 limite: o programa nao ve o ajuste copiado em observacao, so o leitor', not problemas(**incompleta, cvm_fundamento='declarado')
       and not problemas(**incompleta, cvm_fundamento='rotulo_sem_qualificador'))
    reais = dict(unidade='reais', **dict.fromkeys(med.CAMPOS_CONCILIACAO, ''), conciliacao_fecha='nao_apresentada',
                 cvm_fundamento='rotulo_sem_qualificador', cvm_valor_impresso='1.234', cvm_valor_reais='1234', **sem_aj, ajustado_presenca='nao')
    ok('b1 "Em reais" vale como reais; o programa nao ve se o texto esta na tabela', not problemas(**reais, unidade_literal='Em reais'),
       str(problemas(**reais, unidade_literal='Em reais')))

    # ---------- D06: coluna vazia so com o texto exato (D01 a D14, 29/11/2026) ----------
    so_coluna = ['coluna_literal vazio']
    d06 = {'coluna_literal': '', 'observacao': 'D06: texto corrido'}
    ok('d06 coluna vazia com o texto exato e aceita, e o valor continua na referencia', not problemas(**d06)
       and med.referencia(t1 | d06, 'cvm') == med.referencia(t1, 'cvm'), str(problemas(**d06)))
    ok('d06 o texto exato pode vir no meio de outras notas', not problemas(**(d06 | {'observacao': 'versão 2; D06: texto corrido; p. 1 (sintético)'})))
    for o in ('', 'texto corrido', 'D06', 'D06:texto corrido', 'D06 : texto corrido', 'D06: Texto corrido', 'd06: texto corrido', 'D06: texto  corrido',
              'D06: texto\ncorrido', 'D06: valor em texto corrido', 'D6: texto corrido'):
        ok(f'd06 coluna vazia com {o!r}: unico problema', problemas(**(d06 | {'observacao': o})) == so_coluna, str(problemas(**(d06 | {'observacao': o}))))
    for c in med.COLUNAS:
        if c not in ('observacao', 'coluna_literal', 'situacao'):  # outra situacao nao e linha lida
            ok(f'd06 o texto em outro campo nao vale: {c}', 'coluna_literal vazio' in problemas(coluna_literal='', observacao='', **{c: 'D06: texto corrido'}))
    for c in ('tipo_documento', 'protocolo', 'unidade_literal', 'conferido_por'):
        ok(f'd06 o texto nao libera {c} vazio', f'{c} vazio' in problemas(**d06, **{c: ''}), str(problemas(**d06, **{c: ''})))
    for nome, muda in [
            ('sha256', {'sha256': ''}), ('conferencia', {'conferencia': ''}), ('escopo', {'escopo': ''}), ('periodo', {'periodo': ''}),
            ('pagina', {'pagina': ''}), ('lido_por', {'lido_por': ''}), ('valor em reais', {'cvm_valor_reais': '1'}),
            ('rotulo ajustado no cvm', {'cvm_rotulo_literal': 'EBITDA Ajustado'}), ('unidade', {'unidade_literal': 'R$ milhões'}),
            ('conta que nao fecha', {'dda_impresso': '500,0', 'dda_reais': '500000'}), ('motivo em linha lida', {'motivo_falta': 'outro'})]:
        sem = problemas(**(muda | {'observacao': 'x'}))
        ok(f'd06 as outras recusas nao mudam: {nome}', sem and problemas(**(d06 | muda)) == sem, str(problemas(**(d06 | muda)))[:110])
    so_aj = cvm_vazio | {'coluna_literal': '', 'observacao': 'A3, cvm: conflito (sintético); D06: texto corrido'}
    ok('d06 so o ajustado, em texto corrido, e aceito', not problemas(**so_aj), str(problemas(**so_aj)))
    ok('d06 so o ajustado, sem o texto exato: unico problema', problemas(**(so_aj | {'observacao': 'A3, cvm: conflito (sintético)'})) == so_coluna)
    ok('d06 controle: coluna preenchida continua aceita, com ou sem o texto', not problemas(observacao='') and not problemas(observacao='D06: texto corrido'))
    cod, _, _, _, prob = medir([r | d06 if r['company_id'][-2:] == 'T1' else r for r in coleta], 'd06')
    ok('d06 coleta gravada e lida do CSV: aceita', cod == 0 and not prob, str(prob))
    cod, res, _, _, prob = medir([r | d06 | {'observacao': ''} if r['company_id'][-2:] == 'T1' else r for r in coleta], 'd06_sem_texto')
    ok('d06 a mesma coleta sem o texto bloqueia a medicao', cod == 3 and res is None and [m for _, m in prob] == so_coluna, str(prob))

    # ---------- D09 a D13: o programa nao muda; estes casos mostram o que ele aceita ou recusa hoje ----------
    rt = med.rotulos
    for t in ('EBITDA consolidado', 'EBITDA total', 'EBITDA do período', 'EBITDA do exercício', 'EBITDA anual', 'EBITDA 2098', 'EBITDA (12M98)',
              '(=) EBITDA', 'EBITDA*', 'LAJIDA - R$ mil', '(=) EBITDA consolidado (R$ milhões)*'):
        ok(f'd09 e d10 rotulo completo {t!r}: listado e aceito', bool(rt.EBITDA.search(rt.normal(t))) and not problemas(cvm_rotulo_literal=t),
           str(problemas(cvm_rotulo_literal=t)))
    ok('d11 EBITDAR nao e EBITDA para o localizador nem para o medidor', not rt.EBITDA.search(rt.normal('EBITDAR'))
       and any('o rotulo nao e EBITDA' in m for m in problemas(cvm_rotulo_literal='EBITDAR')))
    x = {'cvm_fundamento': 'rotulo_sem_qualificador', 'observacao': 'D13: p. 9, outra descrição do total (sintético)'}
    ok('d13 conta impressa que fecha, sem servir de prova: aceita e fora da referencia cvm', not problemas(**x) and t1['conciliacao_fecha'] == 'sim'
       and med.referencia(t1 | x, 'cvm') is None and med.referencia(t1 | x, 'cvm_sem_prova') is not None, str(problemas(**x)))
    ok('d13 limite: o programa nao ve a outra pagina e ainda aceita conciliacao', not problemas(observacao=x['observacao']))
    for a, b in (('R$ 1.234,5', '1.234,5'), ('-R$ 3', '-3'), ('(R$ 3)', '(3)'), ('R$ (3)', '(3)')):
        ok(f'preenchimento: {a!r} sem "R$" e o mesmo numero', med.ler_numero(a, 'mil') == med.ler_numero(b, 'mil'))
    for a, u in (('R$ mil', 'mil'), ('R$ x 1.000', 'mil'), ('Em milhões de reais', 'milhoes'), ('em reais', 'reais'), ('R$', 'reais')):
        ok(f'preenchimento: unidade {a!r} igual sem os parenteses', rt.ler_unidade(a) == rt.ler_unidade(f'({a})') == u)

    # ---------- D1 e D2: contagem da base por situacao ----------
    ph = carregar(AQUI / 'populacao_holdings.py')
    ok('d2 as duas pontas usam o mesmo prefixo, a mesma fonte e os mesmos arquivos', ph.HOLDING == med.modulo_ponderar().HOLDING and
       ph.POPULACAO == med.modulo_ponderar().POP_HOLDING and ph.SEM_SETOR in med.modulo_ponderar().PROPRIOS)
    for setor, esperado in [('Emp. Adm. Part. - Comércio', 'sim'), (' Emp. Adm. Part.', 'sim'), ('Comércio', 'nao'),
                            ('Comércio - Emp. Adm. Part.', 'nao'), (None, 'sem_setor'), ('', 'sem_setor'), ('  ', 'sem_setor'),
                            (float('nan'), 'sem_setor'), ('nan', 'sem_setor')]:
        ok(f'd1 setor {setor!r}', ph.situacao([setor]) == esperado)
    ok('d2 chave sem nenhum setor na base', ph.situacao([]) == 'sem_setor')
    para('d2 mesma chave com setores diferentes para', 'setores diferentes', lambda: ph.situacao(['Comércio', None]))
    # 4 linhas: A e B no estrato p; C e D no q. Na bloco8_3, C esta em estimado e D em vazio; na dfc2, os dois em validado
    linhas = [((i, 'x'), e, {'bloco8_3': n1, 'dfc2': n2}) for i, e, n1, n2 in [
        ('A', 'p', 'validado', 'validado'), ('B', 'p', 'validado', 'validado'), ('C', 'q', 'estimado', 'validado'), ('D', 'q', 'vazio', 'validado')]]
    setores = {('A', 'x'): {'Emp. Adm. Part. - X'}, ('B', 'x'): {'X'}, ('C', 'x'): {'X'}, ('D', 'x'): {'Emp. Adm. Part.'}}
    cont, sem = ph.contar(linhas, setores)
    ok('d2 contagem feita a mao', not sem and cont == Counter({
        ('bloco8_3', 'p', 'validado', 'sim'): 1, ('bloco8_3', 'p', 'validado', 'nao'): 1, ('bloco8_3', 'q', 'estimado', 'nao'): 1,
        ('bloco8_3', 'q', 'vazio', 'sim'): 1, ('dfc2', 'p', 'validado', 'sim'): 1, ('dfc2', 'p', 'validado', 'nao'): 1,
        ('dfc2', 'q', 'validado', 'nao'): 1, ('dfc2', 'q', 'validado', 'sim'): 1}), str(cont))
    para('d2 chave repetida na populacao para', 'chave repetida', lambda: ph.contar(linhas + linhas[:1], setores))
    D = S / 'populacao_sintetica'
    shutil.rmtree(D, ignore_errors=True)
    D.mkdir()
    le = lambda n: [tuple(x.values()) for x in csv.DictReader(io.StringIO((D / n).read_text('utf-8-sig')))]
    registro = lambda: json.loads((D / 'insumos_ponderacao.json').read_text('utf-8'))['arquivos']
    (D / 'insumos_ponderacao.json').write_text('{"arquivos": {"outro.csv": "1"}}', 'utf-8')
    ph.salvar(cont, sem, {'origem': 'sintetica'}, D)
    ok('d2 base completa: grava a populacao, com zeros, e os hashes', le(ph.POPULACAO) == [
        ('bloco8_3', 'p', 'validado', 'nao', '1'), ('bloco8_3', 'p', 'validado', 'sim', '1'), ('bloco8_3', 'q', 'estimado', 'nao', '1'),
        ('bloco8_3', 'q', 'estimado', 'sim', '0'), ('bloco8_3', 'q', 'vazio', 'nao', '0'), ('bloco8_3', 'q', 'vazio', 'sim', '1'),
        ('dfc2', 'p', 'validado', 'nao', '1'), ('dfc2', 'p', 'validado', 'sim', '1'), ('dfc2', 'q', 'validado', 'nao', '1'),
        ('dfc2', 'q', 'validado', 'sim', '1')] and le(ph.SEM_SETOR) == [] and
       registro() == {'outro.csv': '1'} | {n: hashlib.sha256((D / n).read_bytes()).hexdigest() for n in (ph.SEM_SETOR, ph.CHAVES, ph.POPULACAO)})
    cont, sem = ph.contar(linhas, setores | {('D', 'x'): {None}})
    para('d2 linha sem setor: o script para', '1 linha(s) da base sem setor', lambda: ph.salvar(cont, sem, {}, D))
    ok('d2 linha sem setor: contada a parte, e a populacao antiga sai com o registro', le(ph.SEM_SETOR) ==
       [('bloco8_3', 'q', 'vazio', '1'), ('dfc2', 'q', 'validado', '1')] and le(ph.CHAVES) == [('D', 'x')] and not (D / ph.POPULACAO).exists()
       and set(registro()) == {'outro.csv', ph.SEM_SETOR, ph.CHAVES})
    ok('d2 os arquivos so tem chaves e contagens', [(D / n).read_text('utf-8-sig').splitlines()[0] for n in (ph.SEM_SETOR, ph.CHAVES)] ==
       ['rodada,estrato,nivel,linhas_sem_setor', 'company_id,exercicio'])
    (D / 'populacao_estrato_nivel.csv').write_text('rodada,estrato,nivel,populacao_base\nbloco8_3,p,validado,3\n', 'utf-8')
    para('d2 contagem que nao bate com a populacao por nivel para', 'nao batem', lambda: ph.conferir_populacao(cont, D))

    # ---------- pacote do leitor ----------
    gp = carregar(AQUI.parent / 'pacote_leitor/gerar_pacote.py')
    tit = [{'company_id': f'C{i:03d}', 'companhia': f'SINTETICA {i}', 'exercicio': '2098', 'papel': 'titular',
            'estrato': 'a' if i < 7 else 'b' if i < 12 else 'c'} for i in range(20)]  # 7, 5 e 8
    lot = gp.sortear(tit, 1, 4, 5)
    est = {t['company_id']: t['estrato'] for t in tit}
    conta = lambda l, e: [sum(r['lote'] == i and est[r['company_id']] == e for r in l) for i in range(1, 5)]
    ok('pacote: 4 lotes de 5, cada chave uma vez', sorted(Counter(r['lote'] for r in lot).values()) == [5] * 4
       and {r['company_id'] for r in lot} == set(est) and len(lot) == 20)
    ok('pacote: estratos espalhados (7 = 2,2,2,1; 5 = 2,1,1,1; 8 = 2,2,2,2)', [sorted(conta(lot, e)) for e in 'abc'] ==
       [[1, 2, 2, 2], [1, 1, 1, 2], [2, 2, 2, 2]])
    ok('pacote: a ordem das linhas de entrada nao muda o sorteio', lot == gp.sortear(tit[::-1], 1, 4, 5))
    ok('pacote: outra semente muda o sorteio', lot != gp.sortear(tit, 2, 4, 5))
    ok('pacote: o estrato nao e gravado', all('estrato' not in r for r in lot) and 'estrato' not in gp.DO_LOTE + gp.DOCUMENTOS)
    para('pacote: titular a menos para', 'esperava', lambda: gp.sortear(tit[1:], 1, 4, 5))
    para('pacote: titular repetido para', 'esperava', lambda: gp.sortear(tit[1:] + tit[1:2], 1, 4, 5))
    F = S / 'pdfs_sinteticos'
    F.mkdir(exist_ok=True)
    (F / 'a1.pdf').write_bytes(b'bytes sinteticos')
    cand = [dict(company_id='C1', exercicio='2098', tipo='Press-release', referencia_ipe=ref, entrega='2099-02-01', versao='1', assunto='',
                 protocolo=pr, link=lk, estrato='a', papel='titular') for ref, pr, lk in (('2098-12-31', 'a1', 'L1'), ('2099-03-31', 'a2', 'L2'))]
    reg = dict(protocolo='a1', arquivo='a1.pdf', bytes='16', sha256=hashlib.sha256(b'bytes sinteticos').hexdigest(), assinatura='pdf', status='ok', link='L1')
    um = [dict(lote=1, ordem_no_lote=1, company_id='C1', companhia='X', exercicio='2098', papel='titular')]
    velha = reg | dict(arquivo='', status='sem_arquivo', sha256='0', bytes='1')
    for nome, regs in (('', [reg]), (' depois de uma tentativa sem arquivo', [velha, reg])):
        d = gp.montar(um, cand, regs, F)
        ok(f'pacote: documentos na ordem da lista, com arquivo conferido{nome}', [(x['ordem_na_lista'], x['situacao_arquivo'], x['arquivo']) for x in d] ==
           [(1, 'ok', 'a1.pdf'), (2, gp.NAO_BAIXADO, '')] and list(d[0]) == gp.DOCUMENTOS, str(d)[:150])
    com, sem = gp.separar(d)
    ok('f1 pacote: o que existe e o que nao foi baixado ficam separados, sem perder nenhum nem mudar a ordem',
       [(x['ordem_na_lista'], x['arquivo']) for x in com] == [(1, 'a1.pdf')] and [(x['ordem_na_lista'], x['arquivo']) for x in sem] == [(2, '')])
    trocados = gp.separar([d[1], d[0]])
    ok('f1 pacote: a separacao olha o arquivo, e nao a posicao', [x['arquivo'] for x in trocados[0]] == ['a1.pdf'] and [x['arquivo'] for x in trocados[1]] == [''])
    ok('f1 pacote: a lista sem arquivo nao tem caminho, e a situacao fala so da data', not {'arquivo', 'sha256', 'caminho'} & set(gp.SEM_ARQUIVO)
       and set(gp.DOCUMENTOS) - set(gp.SEM_ARQUIVO) == {'arquivo', 'sha256', 'caminho'} and 'trimestre' not in gp.NAO_BAIXADO)
    L = F / 'lotes_sinteticos.csv'
    L.unlink(missing_ok=True)
    gp.manter_lotes(L, lot)
    antes = L.read_bytes()
    gp.manter_lotes(L, lot)
    ok('lotes fixos: o arquivo igual e aceito e nao muda', L.read_bytes() == antes and len(gp.ler(L, gp.DO_LOTE)) == 20)
    para('lotes fixos: outro sorteio para', 'os lotes nao mudam', lambda: gp.manter_lotes(L, gp.sortear(tit, 2, 4, 5)))
    ok('lotes fixos: depois da parada, o arquivo continua igual', L.read_bytes() == antes)
    sem_ano = [cand[0], cand[1] | {'referencia_ipe': '2098-12-31'}]
    for nome, trecho, args in [
            ('sha256 diferente', 'sha256 diferente', (um, cand, [reg | {'sha256': '0' * 64}])),
            ('tamanho diferente', 'tamanho ou', (um, cand, [reg | {'bytes': '15'}])),
            ('arquivo ausente', 'arquivo ausente', (um, cand, [reg | {'arquivo': 'b1.pdf'}])),
            ('nome com pasta', 'nome simples', (um, cand, [reg | {'arquivo': '../a1.pdf'}])),
            ('registro que nao e PDF', 'nao e de um PDF', (um, cand, [reg | {'assinatura': 'html'}])),
            ('chave sem arquivo', 'nenhum arquivo', (um, cand, [velha])),
            ('documento do exercicio sem registro', 'sem registro de download', (um, sem_ano, [reg])),
            ('protocolo trocado', 'protocolo diferente', (um, cand, [reg | {'protocolo': 'zz'}])),
            ('dois arquivos para um link', 'mais de um arquivo', (um, cand, [reg, reg])),
            ('registro sem candidato', 'sem candidato', (um, cand, [reg, reg | {'link': 'L9'}]))]:
        para(f'pacote recusa: {nome}', trecho, lambda a=args: gp.montar(*a, F))

    # ---------- arquivos reais, so a forma ----------
    f = (AQUI / 'FORMATO_COLETA.md').read_text('utf-8')
    sem_marca = [x for x in [f'A{i}' for i in range(1, 9)] + [f'B{i}' for i in range(1, 11)] if f'**{MARCA}, {x}:**' not in f]
    ok('contrato: A1 a A8 e B1 a B10 tem a marca', not sem_marca, str(sem_marca))
    ok('contrato: nenhuma pergunta aberta e nenhuma remissao a NOTA', not [x for x in ('onto aberto', 'ontos abertos', 'Pergunta', 'pergunta ', 'Até a resposta',
       'até a resposta', 'da `NOTA.md`') if x in f])
    sem_marca = [x for x in [f'F{i}' for i in range(1, 8)] if f'**{MARCA_F}, {x}:**' not in f]
    ok('contrato: F1 a F7 tem a marca', not sem_marca, str(sem_marca))
    velhas = ['Um release com EBITDA sem prova ainda tem EBITDA', 'conta a linha que iria em `outros_*`', 'Outra dúvida segue o passo 8',
              'com a mesma referência', 'São as mais novas e valem quando uma regra anterior', 'sem a comparação de P5, o escopo']
    ok('contrato: as frases que F1, F2, F3, F5 e F6 contradizem sairam', not [x for x in velhas if x in f], str([x for x in velhas if x in f]))
    restauradas = ['Só "ex-X" na linha financeira (A8) e "mais-valia" na D&A (Q2) permitem `declarado`',
                   'não use `nao` para um ajustado ilegível ou com outra dúvida', 'quando há outro valor que sirva, o rótulo que nega o ajuste (passo 5)',
                   'nesta escolha entre ajustados, "ao lado" quer dizer', '"R$" (reais) e "em reais" (reais, só onde B1 permite)']
    ok('contrato: as quatro restauracoes continuam', all(x in f for x in restauradas), str([x for x in restauradas if x not in f]))
    nomes = [f'D{i:02d}' for i in range(1, 15)] + ['ajustes de preenchimento']
    errada = [x for x in nomes if f.count(f'**{MARCA_D}, {x}:**') != 1]
    ok('contrato: D01 a D14 e os ajustes de preenchimento tem a marca uma vez', not errada, str(errada))
    velhas = ['G7**: são as mais novas', 'só margem ou múltiplo', 'sem EBITDA nem LAJIDA. Só quando', 'mesmo que só haja margem. Use',
              'Se as respostas derem rótulos diferentes', '(sem contar maiúsculas e marca de nota) e o mesmo valor em R$', 'contexto que conta (P2 e B3, abaixo)',
              'Se um deles criar dúvida, siga P1 e A5', 'sem a comparação de P5 e sem F6, o escopo']
    ok('contrato: as frases que D01 a D14 contradizem sairam', not [x for x in velhas if x in f], str([x for x in velhas if x in f]))
    leia = (AQUI.parent / 'pacote_leitor/LEIA_ME_LEITOR.md').read_text('utf-8')
    ok('d06 o texto exato e o mesmo no programa, no contrato e nas instrucoes', all(f'`{med.TEXTO_CORRIDO}`' in x for x in (f, leia)))
    ok('instrucoes: a tarefa diz quantos exercicios e quais; nao ha mais 10 fixos', '10 no total' not in leia and 'os 10 exercícios' not in leia
       and 'A tarefa diz quantos exercícios você lê e quais são, pela `ordem_no_lote`' in leia and 'uma linha para cada um desses exercícios' in leia)
    ok('contrato: os estados novos do ajustado', all(f'`{x}`' in f for x in med.PRESENCAS))
    with open(AQUI / 'chaves.csv', encoding='utf-8-sig', newline='') as h:
        tit = {(r['company_id'], r['exercicio']): r['estrato'] for r in csv.DictReader(h) if r['papel'] == 'titular'}
    P = AQUI.parent / 'pacote_leitor'
    with open(P / 'lotes.csv', encoding='utf-8-sig', newline='') as h:
        lot = list(csv.DictReader(h))
    with open(P / 'documentos_por_exercicio.csv', encoding='utf-8-sig', newline='') as h:
        docs = list(csv.DictReader(h))
    with open(P / 'candidatos_sem_arquivo.csv', encoding='utf-8-sig', newline='') as h:
        fora = list(csv.DictReader(h))
    with open(AQUI.parent / 'documentos_candidatos.csv', encoding='utf-8-sig', newline='') as h:
        cand = [c for c in csv.DictReader(h) if gp.chave(c) in tit]
    ok('f1 pacote real: uma lista so com arquivo, a outra so sem, e as duas juntas sao os candidatos', all(d['arquivo'] and d['situacao_arquivo'] == 'ok' for d in docs)
       and all(list(x) == gp.SEM_ARQUIVO and x['situacao_arquivo'] == gp.NAO_BAIXADO for x in fora)
       and sorted((gp.chave(x), x['link']) for x in docs + fora) == sorted((gp.chave(c), c['link']) for c in cand))
    ok('pacote real: 10 lotes de 10 com os 100 titulares', set(map(gp.chave, lot)) == set(tit) and len(lot) == 100
       and Counter(r['lote'] for r in lot) == {str(i): 10 for i in range(1, 11)})
    ok('pacote real: todo titular tem arquivo, e todo arquivo tem sha256', {gp.chave(d) for d in docs if d['arquivo']} == set(tit)
       and all(len(d['sha256']) == 64 and d['caminho'].endswith('/' + d['arquivo']) for d in docs if d['arquivo']))
    textos = [(P / n).read_text('utf-8-sig') for n in ('lotes.csv', 'documentos_por_exercicio.csv', 'candidatos_sem_arquivo.csv', 'LEIA_ME_LEITOR.md')]
    ok('pacote real: nenhum nome de estrato nos arquivos do leitor', not [e for e in set(tit.values()) for t in textos if e in t]
       and list(lot[0]) == gp.DO_LOTE and list(docs[0]) == gp.DOCUMENTOS)
