"""Autoteste com dados SINTETICOS: companhias, exercicios (2098) e numeros inventados para teste; nada vem de companhia real.

Uso: python -I -X utf8 autoteste_sintetico.py
Escreve so em ./sintetico/. Nao abre a amostra real.
"""
import csv, importlib.util, io, sys
from contextlib import redirect_stdout
from decimal import Decimal
from pathlib import Path

AQUI = Path(__file__).resolve().parent
S = AQUI / 'sintetico'
S.mkdir(exist_ok=True)
sys.dont_write_bytecode = True
abertos, gravando = [], False
sys.addaudithook(lambda ev, args: abertos.append(str(args[0])) if gravando and ev == 'open' else None)


def carregar(nome):
    spec = importlib.util.spec_from_file_location(nome, AQUI / f'{nome}.py')
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


loc, med = carregar('localizar'), carregar('medir_erro')
feitos = 0


def ok(nome, condicao, detalhe=''):
    global feitos
    if not condicao:
        raise SystemExit(f'FALHOU: {nome} {detalhe}')
    feitos += 1
    print('ok  ', nome, detalhe)


def recusa(nome, f):
    try:
        x = f()
    except (ValueError, SystemExit) as e:
        return ok(nome, True, f'-> {e}')
    ok(nome, False, f'aceitou {x}')


# ---------- 1. numeros e unidades ----------
n = med.ler_numero
for txt, un, v, passo in [('1.234,5', 'mil', '1234500', '100'), ('(234,0)', 'mil', '-234000', '100'), ('1.234,5', 'milhoes', '1234500000', '100000'),
                          ('(50)', 'milhoes', '-50000000', '1000000'), ('-7', 'mil', '-7000', '1000'), ('−7', 'mil', '-7000', '1000'),
                          ('R$ 1.234', 'reais', '1234', '1'), ('(R$ 3)', 'mil', '-3000', '1000'), ('1,234', 'bilhoes', '1234000000', '1000000')]:
    ok(f'numero {txt!r} em {un}', n(txt, un) == (Decimal(v), Decimal(passo)), f'= {n(txt, un)[0]}')
for txt in ['1,234.5', '1234.5', '1,234', '12%', '1.23', '(-5)', '-', '']:
    recusa(f'numero recusado {txt!r}', lambda t=txt: n(t, 'milhoes'))
ok('traco e zero so nas parcelas', n('-', 'mil', True)[0] == 0)
for txt, un in [('R$ mil', 'mil'), ('R$ milhões', 'milhoes'), ('R$ milhoes', 'milhoes'), ('Em milhares de reais', 'mil'), ('R$', 'reais'), ('R$ M', None)]:
    ok(f'unidade {txt!r}', med.ler_unidade(txt) == un, f'= {un}')


# ---------- 2. PDF sintetico e localizador ----------
def criar_pdf(paginas, caminho):
    objs = [b'<</Type/Catalog/Pages 2 0 R>>', None, b'<</Type/Font/Subtype/Type1/BaseFont/Helvetica/Encoding/WinAnsiEncoding>>']
    filhos = []
    for itens in paginas:
        s = b''
        for x, y, t in itens:
            t = t.encode('cp1252')
            for c in (b'\\', b'(', b')'):
                t = t.replace(c, b'\\' + c)
            s += b'BT /F1 9 Tf %d %d Td (%s) Tj ET\n' % (x, y, t)
        objs.append(b'<</Length %d>>\nstream\n' % len(s) + s + b'\nendstream')
        objs.append(b'<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Resources<</Font<</F1 3 0 R>>>>/Contents %d 0 R>>' % len(objs))
        filhos.append(len(objs))
    objs[1] = b'<</Type/Pages/Count %d/Kids[%s]>>' % (len(filhos), b' '.join(b'%d 0 R' % k for k in filhos))
    o, pos = b'%PDF-1.4\n', []
    for i, b in enumerate(objs, 1):
        pos.append(len(o))
        o += b'%d 0 obj\n' % i + b + b'\nendobj\n'
    xref = len(o)
    o += b'xref\n0 %d\n0000000000 65535 f \n' % (len(objs) + 1) + b''.join(b'%010d 00000 n \n' % k for k in pos)
    o += b'trailer\n<</Size %d/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF\n' % (len(objs) + 1, xref)
    Path(caminho).write_bytes(o)


def tabela(titulos, linhas, y0=700):
    """Desenha coluna por coluna (todos os rotulos, depois cada coluna de numeros), o caso que enganou o -layout antigo."""
    itens = [(40, y, t) for y, t in titulos]
    for j, x in enumerate((40, 300, 420)):
        itens += [(x, y0 - 15 * i, l[j]) for i, l in enumerate(linhas) if l[j]]
    return itens


P1 = tabela([(800, 'DOCUMENTO SINTÉTICO - Consolidado'), (780, 'R$ mil')],
            [('', '4T98', '2098'), ('Lucro líquido', '200,0', '800,0'), ('(+) Imposto de renda e contribuição social', '50,0', '134,5'),
             ('(+) Resultado financeiro líquido', '(34,0)', '(100,0)'), ('(+) Depreciação e amortização', '100,0', '400,0'),
             ('EBITDA (Res. CVM 156)', '316,0', '1.234,5'), ('Itens não recorrentes', '(16,0)', '(234,0)'),
             ('EBITDA Ajustado', '300,0', '1.000,5'), ('Margem EBITDA', '10,0%', '12,0%')])
P3 = tabela([(800, 'DOCUMENTO SINTÉTICO - Controladora (individual)'), (780, 'Em R$ milhões')],
            [('', '4T98', '2098'), ('LAJIDA', '(10)', '(50)'), ('EBITDA', '1', '2'), ('Ajustado', '', '')])
P4 = [(40, 800, 'DOCUMENTO SINTÉTICO - página distante'), (40, 780, 'Lucro líquido'), (300, 780, '9')]
criar_pdf([P1, [], P3, [], P4], S / 'SINTETICO_release.pdf')

gravando = True
resumo, paginas, cand = loc.localizar(S / 'SINTETICO_release.pdf', S / 'saida_localizar')
gravando = False
print('      extrator:', resumo['versao_extrator'], '| avisos:', repr(resumo['avisos_do_extrator']))
proibidos = [x for x in abertos if 'amostra' in x.lower() or 'coleta' in x.lower() or x.lower().endswith('.parquet')]
ok('o localizador nao abriu amostra, coleta nem parquet', abertos and not proibidos, f'({len(abertos)} aberturas vistas)')
ok('paginas contadas, inclusive as vazias', resumo['paginas'] == 5 and resumo['paginas_confirmadas_pelo_pdfinfo'])
ok('paginas sem texto', resumo['paginas_sem_texto'] == [2, 4], str(resumo['paginas_sem_texto']))
ok('paginas com EBITDA/LAJIDA', resumo['paginas_com_ebitda'] == [1, 3])
ok('pagina com as quatro linhas da conciliacao', resumo['paginas_com_as_quatro_linhas'] == [1])
ok('extrator sem aviso de sintaxe', not resumo['avisos_do_extrator'])
por = {(c['pagina'], c['texto_literal']): c for c in cand}
for c in cand:
    print(f"      p{c['pagina']} [{c['categorias']}] ajuste={c['rotulo_com_ajuste']}/{c['ajuste_na_linha_vizinha']} {c['texto_literal']}")
l = por.get((1, 'Lucro líquido | 200,0 | 800,0'))
ok('rotulo e numeros na mesma linha (desenho por colunas)', l is not None)
e = por.get((1, 'EBITDA (Res. CVM 156) | 316,0 | 1.234,5'))
ok('EBITDA sem ajuste, com CVM no rotulo', e and e['rotulo_com_ajuste'] == 'nao' and e['rotulo_declara_cvm'] == 'sim')
j = por.get((1, 'EBITDA Ajustado | 300,0 | 1.000,5'))
ok('resultado financeiro liquido nao conta como lucro liquido', paginas[0]['lucro_liquido'] == 1 and paginas[0]['resultado_financeiro'] == 1)
ok('EBITDA Ajustado marcado', j and j['rotulo_com_ajuste'] == 'sim')
ok('linhas de ajuste listadas, inclusive o rotulo quebrado', {'Itens não recorrentes | (16,0) | (234,0)', 'Ajustado'} <=
   {c['texto_literal'] for c in cand if 'ajuste' in c['categorias'].split(';')})
ok('margem marcada', any(c['margem'] == 'sim' for c in cand))
f = [c for c in cand if c['texto_literal'].startswith('EBITDA | 1')]
ok('ajuste na linha seguinte aparece como vizinho', f and f[0]['rotulo_com_ajuste'] == 'nao' and f[0]['ajuste_na_linha_vizinha'] == 'sim')
ok('parenteses guardados como impressos', any('(50)' in c['numeros_na_ordem_impressa'] for c in cand))
ok('unidades, escopos e periodos listados', all(any(x in c['categorias'].split(';') and c['pagina'] == p for c in cand)
                                              for p in (1, 3) for x in ('unidade', 'escopo', 'periodo')))
ok('trimestre e ano na mesma linha', any(c['periodo_citado'] == 'trimestre_e_ano' for c in cand))
ok('pagina longe de EBITDA: contada, mas nao listada', paginas[4]['lucro_liquido'] == 1 and not any(c['pagina'] == 5 for c in cand))
ok('nenhuma coluna de valor escolhido', not any('reais' in k or 'escolh' in k for k in cand[0]))
(S / 'SINTETICO_nao_e_pdf.pdf').write_text('<html>SINTETICO</html>', encoding='utf-8')
recusa('HTML com nome de PDF', lambda: loc.localizar(S / 'SINTETICO_nao_e_pdf.pdf', S / 'saida_localizar'))


# ---------- 3. amostra e coleta sinteticas ----------
def am(i, estrato, papel, ordem, ebit, dva, dfc, niveis):
    r = {'company_id': f'SINTETICA_{i}', 'name': f'COMPANHIA SINTETICA {i}', 'reference_date': '2098-12-31',
         'estrato': estrato, 'papel': papel, 'ordem_no_estrato': ordem}
    for (rod, suf), nivel in zip(med.RODADAS.items(), niveis):
        soma = ebit + dva
        r |= {'ebit_ttm' + suf: ebit, 'dda_dva_ttm' + suf: dva, 'dda_dfc_candidate_ttm' + suf: '' if dfc is None else dfc,
              'ebitda_ttm' + suf: soma if nivel == 'validado' else '',
              'ebitda_estimated_ttm' + suf: soma if nivel in ('validado', 'estimado') else '', 'nivel_' + rod: nivel}
    return r


V, E, N = 'validado', 'estimado', 'vazio'
A, B = 'sintetico_a', 'sintetico_b'
amostra = [
    am('T1', A, 'titular', 1, 846845, 400000, 388500, (V, V)),         # divulgado 1.234.500: erro DVA = +1%
    am('T2', A, 'titular', 2, -334000, 100000, None, (E, V)),          # divulgado -234.000: perto de zero
    am('T3', A, 'titular', 3, -65000000, 20000000, 10000000, (V, V)),  # divulgado -50 mi, calculado -45 mi: +10%
    am('T4', A, 'titular', 4, 1, 1, 1, (V, V)),                        # falta; R1 tambem falta; R2 e lida
    am('T5', A, 'titular', 5, 90000000, 10000000, 10000000, (V, V)),   # so EBITDA ajustado
    am('T6', A, 'titular', 6, -10000000, 5000000, 5000000, (E, E)),    # divulgado 20 mi, calculado -5 mi: -125%
    am('R1', A, 'reserva', 7, 1, 1, 1, (V, V)),
    am('R2', A, 'reserva', 8, 80000000, 18000000, 20000000, (N, V)),   # divulgado 100 mi, calculado 98 mi: -2%
    am('R3', A, 'reserva', 9, 1, 1, 1, (V, V)),
    am('T7', B, 'titular', 1, 70000000, 30000000, 30000000, (N, E)),   # divulgado 100 mi sem prova da definicao
    am('T8', B, 'titular', 2, 1, 1, 1, (N, N)),                        # falta e nao ha reserva
]
gravar = med.gravar
gravar(S / 'SINTETICA_amostra.csv', amostra, list(amostra[0]))


def linha(i, estrato, papel='titular', **k):
    r = dict.fromkeys(med.COLUNAS, '') | {'company_id': f'SINTETICA_{i}', 'companhia': f'COMPANHIA SINTETICA {i}', 'exercicio': '2098',
                                          'estrato': estrato, 'papel': papel, 'lido_por': 'leitor sintetico', 'lido_em': '2098-01-01'}
    return r | k


def lido(i, estrato, valor, unidade='mil', papel='titular', rotulo='EBITDA', fundamento='rotulo_sem_qualificador', **k):
    reais = str(n(valor, unidade)[0]) if valor else ''
    base = dict(situacao='lido', tipo_documento='Press-release', protocolo=f'SINTETICO-{i}', sha256=resumo['sha256'], pagina='1',
                escopo='consolidado', periodo='exercicio', coluna_literal='2098', unidade_literal={'mil': 'R$ mil', 'milhoes': 'R$ milhões'}[unidade],
                unidade=unidade, cvm_rotulo_literal=rotulo if valor else '', cvm_valor_impresso=valor, cvm_valor_reais=reais,
                cvm_fundamento=fundamento if valor else '', ajustado_presenca='nao', conciliacao_fecha='nao_apresentada',
                conferido_por='conferente sintetico', conferencia='imagem_da_pagina')
    return linha(i, estrato, papel, **(base | k))


CONC = {'conciliacao_convencao': 'somada_como_impressa', 'conciliacao_pagina': '1', 'conciliacao_fecha': 'sim'}
for p, rot, imp, rea in [('lucro_liquido', 'Lucro líquido', '800,0', '800000'), ('tributos', 'Imposto de renda e contribuição social', '134,5', '134500'),
                         ('resultado_financeiro', 'Resultado financeiro líquido', '(100,0)', '-100000'), ('dda', 'Depreciação e amortização', '400,0', '400000')]:
    CONC |= {f'{p}_rotulo_literal': rot, f'{p}_impresso': imp, f'{p}_reais': rea}
AJ = dict(ajustado_presenca='sim', ajustado_pagina='1', ajustado_rotulo_literal='EBITDA Ajustado')
t1 = lido('T1', A, '1.234,5', fundamento='conciliacao', **CONC, **AJ, ajustado_valor_impresso='1.000,5', ajustado_valor_reais='1000500')
decl = dict(rotulo='EBITDA (Res. CVM 156)', fundamento='declarado')
coleta = [
    t1, lido('T2', A, '(234,0)', **decl), lido('T3', A, '(50)', 'milhoes', **decl),
    linha('T4', A, situacao='falta', motivo_falta='sem_ebitda'),
    lido('T5', A, '', 'milhoes', **AJ, ajustado_valor_impresso='110', ajustado_valor_reais='110000000'),
    lido('T6', A, '20,0', 'milhoes', **decl),
    linha('R1', A, 'reserva', situacao='falta', motivo_falta='so_trimestre', substitui_company_id='SINTETICA_T4', substitui_exercicio='2098'),
    lido('R2', A, '100,0', 'milhoes', 'reserva', **decl, substitui_company_id='SINTETICA_T4', substitui_exercicio='2098'),
    lido('T7', B, '100,0', 'milhoes'),
    linha('T8', B, situacao='falta', motivo_falta='sem_documento'),
]


def rodar(linhas, pasta, **k):
    gravar(S / f'SINTETICA_coleta_{pasta}.csv', linhas, med.COLUNAS)
    b = io.StringIO()
    with redirect_stdout(b):
        r = med.medir(S / f'SINTETICA_coleta_{pasta}.csv', S / 'SINTETICA_amostra.csv', S / f'saida_medir_{pasta}', **k)
    print('      ', b.getvalue().strip().replace('\n', '\n       '))
    return r


# ---------- 4. medicao com resultados feitos a mao ----------
cod, res, det, vagas, prob = rodar(coleta, 'completa')
ok('coleta completa aceita', cod == 0 and not prob, str(prob))
ok('situacao de cada vaga', [v['situacao'] for v in vagas] == ['titular_lido'] * 3 + ['reserva_lida'] + ['titular_lido'] * 3 + ['falta_sem_reserva'])
R = {(r['estrato'], r['rodada'], r['medida'], r['referencia']): r for r in res}


def confere(nome, chave, **esperado):
    obtido = {k: R[chave][k] for k in esperado}
    ok(nome, all(abs(obtido[k] - v) < 1e-9 if isinstance(v, float) and obtido[k] != '' else obtido[k] == v for k, v in esperado.items()), str(obtido))


# dfc2, validado ou estimado: T1 +1%, T3 +10%, T6 -125%, R2 -2%; T2 perto de zero; T5 sem referencia CVM
confere('dfc2 validado_ou_estimado/cvm', (A, 'dfc2', 'validado_ou_estimado', 'cvm'), vagas=6, sem_leitura=0, sem_referencia=1,
        sem_calculado=0, perto_de_zero=1, medidas=4, por_reserva_nas_medidas=1, divulgado_negativo_nas_medidas=1,
        sinais_opostos_nas_medidas=1, erro_mediano=-0.005, abs_mediano=0.06, erro_p90=0.073, abs_p90=0.905, ate_1pct=1, ate_5pct=2,
        parcela_ate_1pct=0.25, parcela_ate_5pct=0.5, perto_de_zero_dif_abs_mediana_reais=0)
confere('dfc2 validado/cvm: T6 e estimado, falta calculado', (A, 'dfc2', 'validado', 'cvm'), sem_calculado=1, perto_de_zero=1, medidas=3,
        com_referencia=5, com_calculado=4, cobertura_sobre_referencias=0.8)
confere('dfc2 estimado/cvm: so T6, -125%', (A, 'dfc2', 'estimado', 'cvm'), sem_calculado=4, medidas=1, erro_mediano=-1.25)
confere('bloco8_3 validado/cvm: R2 vazio, T2 e T6 estimados', (A, 'bloco8_3', 'validado', 'cvm'), sem_calculado=3, perto_de_zero=0, medidas=2,
        erro_mediano=0.055)
confere('bloco8_3 validado_ou_estimado/cvm', (A, 'bloco8_3', 'validado_ou_estimado', 'cvm'), sem_calculado=1, perto_de_zero=1, medidas=3)
# ajustado: T1 (1.246.845 contra 1.000.500) e T5 (100 mi contra 110 mi)
confere('ajustado separado', (A, 'dfc2', 'validado', 'ajustado'), sem_referencia=4, medidas=2, abs_mediano=(0.246221889055 + 0.090909090909) / 2)
confere('EBIT + DFC: T2 sem DFC', (A, 'dfc2', 'ebit_mais_dfc', 'cvm'), sem_calculado=1, perto_de_zero=0, medidas=4)
confere('EBIT + DVA sem pareamento', (A, 'dfc2', 'ebit_mais_dva', 'cvm'), sem_calculado=0, perto_de_zero=1, medidas=4)
# EBIT + DFC: T1 1.235.345 (+0,068%), T3 -55 mi (-10%), T6 -5 mi (-125%), R2 100 mi (0%)
for m, media in (('ebit_mais_dva_pareado', -0.005), ('ebit_mais_dfc_pareado', -0.05)):
    confere(f'{m}: mesmas vagas', (A, 'dfc2', m, 'cvm'), sem_calculado=1, perto_de_zero=0, medidas=4, erro_mediano=media)
confere('sem prova fica separado', (B, 'dfc2', 'estimado', 'cvm_sem_prova'), vagas=2, sem_leitura=1, medidas=1, erro_mediano=0.0)
confere('sem prova nao entra em cvm', (B, 'dfc2', 'estimado', 'cvm'), sem_leitura=1, sem_referencia=1, medidas=0, erro_mediano='')
confere('total nao ponderado', (med.GERAL, 'dfc2', 'validado_ou_estimado', 'cvm'), vagas=8, sem_leitura=1, sem_referencia=2, perto_de_zero=1, medidas=4)
ok('linhas do resumo: 3 estratos x 2 rodadas x 7 medidas x 3 referencias', len(res) == 126, str(len(res)))
ok('linhas do detalhe: 8 vagas x 2 x 7 x 3', len(det) == 336, str(len(det)))
with open(S / 'saida_medir_completa/contagens.csv', encoding='utf-8-sig') as h:
    cont = list(csv.DictReader(h))
for c in cont:
    print('      ', c)
soma = lambda conj: sum(int(c['n']) for c in cont if c['conjunto'] == conj)
ok('contagens: 8 vagas e 3 reservas, nenhuma perdida', (soma('vaga'), soma('reserva')) == (8, 3))
ok('reservas por situacao', sorted(c['situacao'] for c in cont if c['conjunto'] == 'reserva') == ['com_falta', 'lida_usada', 'nao_usada'])
ok('motivos das faltas guardados', {c['motivo_falta'] for c in cont} >= {'sem_ebitda', 'so_trimestre', 'sem_documento'})

# ---------- 5. travas ----------
cod, res2, *_ = rodar([r for r in coleta if r['company_id'] != 'SINTETICA_T1'], 'pendente')
ok('titular nao coletado bloqueia', cod == 3 and res2 is None and not (S / 'saida_medir_pendente/erro_por_estrato.csv').exists())
cod, res2, _, vg, _ = rodar([r for r in coleta if r['company_id'] != 'SINTETICA_T1'], 'parcial', parcial=True)
ok('--parcial mede e conta a vaga nao coletada', cod == 0 and vg[0]['situacao'] == 'nao_coletado')
cod, _, _, vg, _ = rodar([r for r in coleta if r['company_id'] != 'SINTETICA_R2'], 'sub_pendente')
ok('falta com reserva livre fica pendente', cod == 3 and vg[3]['situacao'] == 'substituicao_pendente')
cod, _, _, vg, pr = rodar([r for r in coleta if r['company_id'] != 'SINTETICA_R1'], 'fora_de_ordem')
ok('reserva fora da ordem reprova', cod == 3 and any('fora da ordem' in m for _, m in pr), str(pr))
cod, _, _, _, pr = rodar(coleta + [linha('X9', A, situacao='falta', motivo_falta='sem_ebitda')], 'fora_da_amostra')
ok('linha fora da amostra bloqueia e aparece', cod == 3 and not pr and 'SINTETICA_X9' in (S / 'saida_medir_fora_da_amostra/validacao.csv').read_text('utf-8-sig'))
recusa('chave repetida', lambda: rodar(coleta + [coleta[0]], 'repetida'))
a1 = {k: str(v) for k, v in amostra[0].items()}
for nome, muda, trecho in [
        ('escala errada', {'cvm_valor_reais': '1234500000'}, 'impresso vezes a unidade'),
        ('unidade diferente do texto', {'unidade_literal': 'R$ milhões'}, 'unidade diferente'),
        ('ajustado no campo cvm', {'cvm_rotulo_literal': 'EBITDA Ajustado'}, 'ajuste no campo cvm'),
        ('trimestre no lugar do ano', {'periodo': 'trimestre'}, 'periodo'),
        ('individual havendo consolidado', {'escopo': 'individual'}, 'escopo'),
        ('conciliacao que nao fecha', {'dda_impresso': '500,0', 'dda_reais': '500000'}, "refeita da 'nao'"),
        ('convencao mista nao prova', {'conciliacao_convencao': 'mista', 'conciliacao_fecha': 'nao_verificavel'}, 'sem conta que fecha'),
        ('sinal trocado so para fechar', {'resultado_financeiro_impresso': '100,0'}, 'resultado_financeiro_reais'),
        ('sem conferente', {'conferido_por': ''}, 'conferido_por'),
        ('operacoes continuadas, com qualquer fundamento', {'cvm_rotulo_literal': 'EBITDA das operações continuadas'}, 'arts. 3 a 5'),
        ('operacoes continuadas sem prova', {'cvm_rotulo_literal': 'EBITDA das operações continuadas', 'cvm_fundamento': 'rotulo_sem_qualificador'},
         'arts. 3 a 5')]:
    pr = med.validar(t1 | muda, a1)
    ok(f'reprovada: {nome}', any(trecho in m for m in pr), str(pr))
ok('declarado pela nota, mesmo que ela cite ajuste', not med.validar(t1 | {'cvm_fundamento': 'declarado', 'cvm_nota_literal': 'Nota sintética: EBITDA conforme CVM, não ajustado'}, a1))
ok('declarado sem CVM no rotulo nem na nota reprova', any('nem na nota' in m for m in med.validar(t1 | {'cvm_fundamento': 'declarado'}, a1)))
dre = t1 | {'conciliacao_convencao': 'sinal_da_dre', 'tributos_impresso': '(134,5)', 'resultado_financeiro_impresso': '100,0', 'dda_impresso': '(400,0)'}
ok('conciliacao com o sinal da DRE', not med.validar(dre, a1))
duas = t1 | {'tributos_impresso': '100,0 ; 34,5', 'tributos_rotulo_literal': 'Imposto de renda ; Contribuição social'}
ok('parcela impressa em duas linhas', not med.validar(duas, a1))
ok('duas linhas com um rotulo so reprovam', any('cada valor precisa de um rotulo' in m for m in med.validar(t1 | {'tributos_impresso': '100,0 ; 34,5'}, a1)))

# ---------- 5b. defeitos da revisao final de 29/11/2026 (secao 3), um bloco por defeito
rot, A0 = loc.rotulos, loc.normal


def lista(nome, f, sim, nao=()):
    for t in sim:
        ok(f'{nome}: {t!r} sim', bool(f(t)))
    for t in nao:
        ok(f'{nome}: {t!r} nao', not f(t))


def problemas(**muda):
    return med.validar(t1 | muda, a1)


# 1. nota colada ao rotulo
eh = lambda t: loc.PADROES['ebitda'].search(A0(t))
lista('d1 EBITDA', eh, ['EBITDA¹ 10', 'EBITDA1 10', 'EBITDA(1) 10', 'LAJIDA² 10', 'EBITDA* 10', 'EBITDA⁽¹⁾', 'EBITDAª', 'EBITDAaj 10', 'EBITDA_Ajustado 10',
                        'EBIT\u00adDA', 'E B I T D A 10', 'EBITDA R$ 10'], ['EBITDAR 10', 'EBITDAX 10', 'EBIT 10'])
# d9: o medidor (estrito) recusa o que o localizador (amplo) pode listar
for campo in ('cvm', 'ajustado'):
    muda = lambda r: problemas(**{f'{campo}_rotulo_literal': r + (' ajustado' if campo == 'ajustado' else '')})
    nega = lambda r: any(f'{campo}: o rotulo nao e EBITDA' in x for x in muda(r))
    for r in ['EBIT da Companhia', 'EBIT da operação', 'EBIT DA', 'E B I T D A X', 'EBITDA—R', 'EBITDA−R', 'EBITDA‑R', 'EBITDA[R]', 'EBITDA.R',
              'EBITDA AL', 'EBITDA-AL', 'EBITDA + Aluguéis', 'Mg. EBITDA', 'EBITDA margin', '% EBITDA', 'Dívida líquida/EBITDA']:
        ok(f'd9 {campo} recusa {r!r}', nega(r), str(muda(r))[:100])
    for r in ['EBITDA', 'E B I T D A', 'LAJIDA', 'EBITDA¹', 'EBITDA (R$ mil)', 'EBITDA R$ mil']:
        ok(f'd9 {campo} aceita a sigla em {r!r}', not nega(r), str(muda(r))[:100])
lista('d9 localizador continua amplo', eh, ['EBIT DA 10', 'EBIT da Companhia 10'], [])
criar_pdf([tabela([(800, 'DOCUMENTO SINTÉTICO - notas')],
                  [('EBITDA¹', '11', '22'), ('EBITDA1', '33', '44'), ('LAJIDA(2)', '55', '66'), ('EBITDA (5)', '77', '88'), ('EBITDAR', '1', '2'),
                   ('Adjusted EBITDA(3)', '3', '4')])], S / 'SINTETICO_notas.pdf')
rn, _, cn = loc.localizar(S / 'SINTETICO_notas.pdf', S / 'saida_localizar')
pn = {c['texto_literal'].split(' |')[0]: c for c in cn}
for t, numeros, marca in [('EBITDA¹', '11 ; 22', ''), ('EBITDA1', '33 ; 44', '1'), ('LAJIDA(2)', '55 ; 66', '(2)'), ('EBITDA (5)', '(5) ; 77 ; 88', ''),
                          ('Adjusted EBITDA(3)', '3 ; 4', '(3)')]:
    ok(f'd1 PDF: {t!r} listado e nota fora dos numeros', t in pn and 'ebitda' in pn[t]['categorias'].split(';')
       and (pn[t]['numeros_na_ordem_impressa'], pn[t]['marca_de_nota']) == (numeros, marca), str(pn.get(t)))
ok('d1 contagem de linhas com EBITDA no resumo', (rn['linhas_com_ebitda'], rn['linhas_com_ebitda_marcadas_com_ajuste']) == (5, 1), str(rn))
ok('d1 medidor aceita EBITDA¹ e EBITDA(1)', not problemas(cvm_rotulo_literal='EBITDA¹') and not problemas(cvm_rotulo_literal='EBITDA(1)'))

# 2. espaco dentro do numero
for txt in ['300 1234', '10 20', '1 234,5', '1.234 567', '1\u00a0234', '1\u202f234', '- 7', '– 1.234', '(- 5)', '1. 234', '- R$ 3', '7 -']:
    recusa(f'd2 numero recusado {txt!r}', lambda t=txt: n(t, 'mil'))
for txt, v in [(' 1.234,5 ', '1234500'), ('( 234,0 )', '-234000'), ('R$\u00a01.234', '1234000'), ('-R$ 3', '-3000'), ('R$ (3)', '-3000')]:
    ok(f'd2 espaco sem ambiguidade {txt!r}', n(txt, 'mil')[0] == Decimal(v))
ok('d2 medidor registra o problema', any('numero invalido' in m for m in problemas(cvm_valor_impresso='1 234,5')))

# 3. EBITDAR
for t in ['EBITDAR', 'EBITDA-R', 'E B I T D A R', 'LAJIDAR', 'EBITDAX', 'EBITDA / EBITDAR', 'EBITDAaL']:
    ok(f'd3 {t!r} recusado nos dois campos', any(m.startswith('cvm: o rotulo') for m in problemas(cvm_rotulo_literal=t))
       and any(m.startswith('ajustado: o rotulo') for m in problemas(ajustado_rotulo_literal=t + ' Ajustado')))
ok('d3 EBITDAR nao vira EBITDA, mas aparece na lista', pn['EBITDAR']['categorias'] == 'sigla_parecida' and rn['linhas_so_com_sigla_parecida'] == 1)
ok('d3 "EBITDA (R$ mil)" nao e EBITDAR', not problemas(cvm_rotulo_literal='EBITDA (R$ mil)'))

# 4. termos de ajuste, uma definicao so
ok('d4 os dois scripts usam a mesma definicao', loc.AJUSTE.pattern == med.AJUSTE.pattern == med.rotulos.AJUSTE.pattern)
aj = ['Adjusted EBITDA', 'EBITDA Aj.', 'EBITDA Aj', 'EBITDA Aj1', 'EBITDA aj.¹', 'EBITDAaj', 'EBITDA Adj.', 'EBITDA após ajustes', 'EBITDA pós-ajustes', 'EBITDA ex-itens',
      'EBITDA ex itens', 'EBITDA sem itens extraordinários', 'EBITDA sem PDD', 'EBITDA excl. one-offs', 'Recurring EBITDA', 'Normalized EBITDA',
      'EBITDA não operacional', 'EBITDA excluding IFRS 16', 'EBITDA das operações continuadas', 'EBITDA sem operações descontinuadas', 'EBITDA from continuing operations',
      'EBITDA Recorrente', 'EBITDA pro forma', 'EBITDA gerencial', 'EBITDA pré-IFRS 16', 'EBITDA não ajustado']
limpos = ['EBITDA', 'EBITDA¹', 'EBITDA do exercício', 'EBITDA (Res. CVM 156)', 'LAJIDA consolidado', 'EBITDA 4T98', 'EBITDA (R$ mil)',
          'LAJIDA (lucro antes dos juros, impostos, depreciação e amortização)', 'EBITDA - Instrução CVM 527', 'EBITDA total']
lista('d4 ajuste', lambda t: loc.AJUSTE.search(A0(t)), aj, limpos + ['Reajuste tarifário', 'Por exemplo', 'por ex. EBITDA'])
for t in aj:
    for fund in sorted(med.FUNDAMENTOS):
        ok(f'd4 {t!r} fora do campo cvm ({fund})', 'rotulo com ajuste no campo cvm' in problemas(cvm_rotulo_literal=t, cvm_fundamento=fund))
for t in limpos:
    pr = problemas(cvm_rotulo_literal=t, cvm_fundamento='conciliacao')  # A7: a recusa de P9 por causa do texto saiu
    ok(f'd4 {t!r} aceito no campo cvm', not pr, str(pr))

# 5. ajustes nao fecham a conta do art. 3
falso = dict(dda_impresso='300,0', dda_reais='300000', outros_rotulo_literal='Itens não recorrentes', outros_impresso='100,0', outros_reais='100000')
for t in ['Itens não recorrentes', 'Impairment', 'Equivalência patrimonial', 'Resultado de operações descontinuadas', 'Outros']:
    x = falso | {'outros_rotulo_literal': t}
    ok(f'd5 {t!r} em outros nao fecha a conta', any("refeita da 'nao'" in m for m in problemas(**x)) and
       'fundamento conciliacao sem conta que fecha' in problemas(**x, conciliacao_fecha='nao'))
x = t1 | falso | {'conciliacao_fecha': 'nao', 'cvm_fundamento': 'rotulo_sem_qualificador'}
ok('d5 a leitura continua, mas sem prova da definicao', not med.validar(x, a1) and med.referencia(x, 'cvm') is None and med.referencia(x, 'cvm_sem_prova'))
ok('d5 ajuste em outros tambem impede declarado', any('outros_*' in m for m in problemas(
    **falso, conciliacao_fecha='nao', cvm_fundamento='declarado', cvm_rotulo_literal='EBITDA (Res. CVM 156)')))
anula = dict(outros_rotulo_literal='Ajuste A ; Ajuste B', outros_impresso='100,0 ; (100,0)', outros_reais='0')
ok('d5 dois ajustes que se anulam nao fecham', any("refeita da 'nao'" in m for m in problemas(**anula)))
ok('d5 outros com traco (zero) nao muda a conta', not problemas(outros_rotulo_literal='Outros', outros_impresso='-', outros_reais='0'))
ok('d5 outros nao aumenta a tolerancia', any("refeita da 'nao'" in m for m in problemas(
    dda_impresso='399,0', dda_reais='399000', outros_rotulo_literal='Outros', outros_impresso='0', outros_reais='0')))
for p, t in [('dda', 'Itens não recorrentes'), ('dda', 'Depreciação, amortização e impairment'), ('dda', 'Depreciação e amortização ajustada'),
             ('dda', 'Provisões'), ('dda', 'Amortização de custos de empréstimos'), ('tributos', 'ICMS'), ('tributos', 'Ajustes de impostos'),
             ('resultado_financeiro', 'Resultado financeiro recorrente'), ('resultado_financeiro', 'Despesas financeiras'),
             ('resultado_financeiro', 'Equivalência patrimonial'), ('lucro_liquido', 'Lucro líquido ajustado'), ('lucro_liquido', 'Lucro antes dos impostos'),
             ('lucro_liquido', 'Lucro líquido das operações continuadas'), ('lucro_liquido', 'Lucro líquido atribuível aos controladores')]:
    m1, m2 = problemas(**{f'{p}_rotulo_literal': t}), problemas(**{f'{p}_rotulo_literal': t}, conciliacao_fecha='nao_verificavel')
    ok(f'd5 {t!r} em {p} nao prova', any("refeita da 'nao_verificavel'" in m for m in m1) and m2 == ['fundamento conciliacao sem conta que fecha'], str(m2))
for nome, muda in [
        ('D&A em duas partes', {'dda_rotulo_literal': 'Depreciação ; Amortização de direito de uso', 'dda_impresso': '300,0 ; 100,0'}),
        ('despesas e receitas financeiras', {'resultado_financeiro_rotulo_literal': 'Receitas financeiras ; Despesas financeiras',
                                             'resultado_financeiro_impresso': '50,0 ; (150,0)'}),
        ('IR corrente e CSLL com nome longo', {'tributos_rotulo_literal': 'IR corrente ; Contribuição social sobre o lucro líquido',
                                               'tributos_impresso': '100,0 ; 34,5'}),
        ('continuadas mais descontinuadas', {'lucro_liquido_rotulo_literal': 'Lucro das operações continuadas ; Resultado das operações descontinuadas',
                                             'lucro_liquido_impresso': '900,0 ; (100,0)'}),
        ('prejuizo/lucro com sinal no rotulo', {'lucro_liquido_rotulo_literal': '(=) Lucro (prejuízo) líquido do exercício'})]:
    ok(f'd5 parte detalhada aceita: {nome}', not problemas(**muda), str(problemas(**muda)))
ok('d5 lucro menos descontinuadas nao prova', any('nao_verificavel' in m for m in problemas(
    lucro_liquido_rotulo_literal='Lucro líquido do exercício ; Resultado das operações descontinuadas', lucro_liquido_impresso='900,0 ; (100,0)')))

# 6. unidades
for t, u in [('R$ 000', 'mil'), ('R$000', 'mil'), ("R$ '000", 'mil'), ('R$ ’000', 'mil'), ('(R$ x 1.000)', 'mil'), ('R$ x 1000', 'mil'), ('R$ milhão', 'milhoes'),
             ('R$ x 1.000.000', 'milhoes'), ('R$ million', 'milhoes'), ('R$ bilhão', 'bilhoes'), ('(em reais)', 'reais'),
             ('R$ m', None), ('R$ 000.000', None), ('R$ 000 000', None), ('R$ 1.000', None), ('mil ações e R$ milhões', None), ('US$ mil', None), ('valores', None), ('', None)]:
    ok(f'd6 unidade {t!r}', med.ler_unidade(t) == u, f'= {med.ler_unidade(t)}')
for t in ['R$ M', 'R$ 000.000', 'valores', 'US$ mil']:
    for u in med.FATOR:
        ok(f'd6 {t!r} nao aceita a unidade {u}', any('unidade_literal nao decide' in m for m in problemas(unidade_literal=t, unidade=u)))
ok('d6 "R$ 000" so aceita mil', not problemas(unidade_literal='R$ 000') and any('unidade diferente' in m for m in problemas(unidade_literal='R$ 000', unidade='milhoes')))
aj_mi = dict(ajustado_unidade='milhoes', ajustado_valor_impresso='1,0', ajustado_valor_reais='1000000')
ok('d6 unidade do ajustado tambem precisa do texto', any('ajustado_unidade_literal nao decide' in m for m in problemas(**aj_mi)) and
   any('ajustado_unidade: unidade diferente' in m for m in problemas(**aj_mi, ajustado_unidade_literal='R$ mil')) and
   not problemas(**aj_mi, ajustado_unidade_literal='R$ milhões'))
lista('d6 localizador lista a unidade', lambda t: loc.PADROES['unidade'].search(A0(t)), ['R$ 000', "R$ '000", '(R$ x 1.000)', 'R$ milhão', 'R$ M', 'R$ mil'], ['R$ 1.234'])

# 7. declaracao da norma
declara = lambda t: not problemas(cvm_fundamento='declarado', cvm_nota_literal=t)
lista('d7 nota declara', declara, ['EBITDA calculado conforme a Resolução CVM nº 156', 'EBITDA de acordo com a Instrução CVM 527/12', 'Calculado pela Resolução CVM n. 156',
                                  'Calculado nos termos do art. 3º da Res. CVM 156', 'EBITDA in accordance with CVM Resolution 156'],
      ['não segue a Resolução CVM 156', 'A Resolução CVM 156 não foi seguida', 'EBITDA conforme a Resolução CVM 156, o que não ocorreu',
       'Quanto à Resolução CVM 156, a companhia, neste caso, não a adota', 'EBITDA não ajustado à Resolução CVM 156', 'EBITDA conforme CVM, não ajustado à Resolução 156',
       'EBITDA calculado sem seguir a Resolução CVM 156', 'EBITDA em desacordo com a Resolução CVM 156', 'EBITDA difere da Resolução CVM 156', 'EBITDA ñ segue a CVM 156',
       'EBITDA conforme a Resolução CVM 156, exceto pelo impairment', 'EBITDA parcialmente conforme a Resolução CVM 156', 'EBITDA similar ao da Resolução CVM 156',
       'EBITDA ajustado conforme a Resolução CVM 156', 'EBITDA pode ser calculado conforme a Resolução CVM 156', 'EBITDA não é medida contábil. Calculado conforme a Resolução CVM 156',
       'Demonstrações elaboradas de acordo com as normas da CVM', 'EBITDA conforme arquivado na CVM', 'EBITDA conforme a Resolução CVM 80', 'EBITDA; ver CVM',
       'EBITDA is not calculated in accordance with CVM Resolution 156', "EBITDA doesn't follow CVM Resolution 156"])
lista('d7 rotulo declara', lambda t: not problemas(cvm_fundamento='declarado', cvm_rotulo_literal=t),
      ['EBITDA (Res. CVM 156)', 'EBITDA¹ - Instrução CVM nº 527/12', 'LAJIDA (EBITDA) conforme Resolução CVM 156', 'EBITDA ICVM 527'],
      ['EBITDA fora da CVM 156', 'EBITDA contra a CVM 156', 'EBITDA (CVM 156?)', 'EBITDA (Resolução CVM 80)', 'EBITDA'])
comum = ['EBITDA é medida não contábil, calculada conforme a Resolução CVM 156',
         'LAJIDA (Lucro Antes dos Juros, Impostos, Depreciação e Amortização) conforme a Resolução CVM 156']
lista('d7 frase comum com nao/antes fica recusada ate o pesquisador decidir', declara, [], comum)
for t in comum:
    ok('d7 a mesma frase derruba o rotulo que cita a norma', any('sem afirmacao clara' in m for m in problemas(
        cvm_fundamento='declarado', cvm_rotulo_literal='EBITDA (Res. CVM 156)', cvm_nota_literal=t)))
ok('d7 nota que nega derruba o rotulo', bool(problemas(cvm_fundamento='declarado', cvm_rotulo_literal='EBITDA (Res. CVM 156)', cvm_nota_literal='não segue a norma')))
ok('d7 rotulo que nega nao declara', bool(problemas(cvm_fundamento='declarado', cvm_rotulo_literal='EBITDA (não segue a CVM 156)')))

# 8. o contrato cita a norma, as datas e deixa as escolhas do projeto abertas
f8 = (AQUI / 'FORMATO_COLETA.md').read_text('utf-8')
ok('d8 artigos, datas e decisoes no contrato', all(x in f8 for x in ['art. 3º', 'arts. 4º e 5º', 'art. 8º', 'art. 10', 'art. 11', '01/01/2013', '01/08/2022',
   'data da divulgação', 'DECIDIDO PELO PESQUISADOR']) and 'A CONFIRMAR' not in f8 and 'A DECIDIR' not in f8)

# ---------- 5c. regras aprovadas depois do piloto (29/11/2026) ----------
# Q1: 'ex-X' nao prova a linha financeira, nem com X ao lado e a conta fechando
for t in ['Resultado financeiro líquido (ex-variação cambial) ; Variação cambial', 'Resultado financeiro líquido (ex variação cambial) ; Variação cambial',
          'Variação cambial ; Resultado financeiro líquido ex-variação cambial¹']:
    x = dict(resultado_financeiro_rotulo_literal=t, resultado_financeiro_impresso='(60,0) ; (40,0)')
    m1, m2 = problemas(**x), problemas(**x, conciliacao_fecha='nao_verificavel')
    ok(f'q1 {t!r} nao prova', any("refeita da 'nao_verificavel'" in m for m in m1) and m2 == ['fundamento conciliacao sem conta que fecha'], str(m2))
    ok('q1 o valor continua sem prova', not problemas(**x, conciliacao_fecha='nao_verificavel', cvm_fundamento='rotulo_sem_qualificador'))
ok('q1 controle: as mesmas duas partes sem "ex-" continuam aceitas', not problemas(
    resultado_financeiro_rotulo_literal='Resultado financeiro líquido ; Variação cambial', resultado_financeiro_impresso='(60,0) ; (40,0)'))

# Q2: mais-valia na D&A nao prova
for t in ['Depreciação, amortização, exaustão e mais valia²', 'Amortização de mais-valia', 'Depreciação e mais‑valia', 'Amortização de mais- valia',
          'Depreciação e amortização de MAIS-VALIAS', 'Amortização da maisvalia']:
    x = dict(dda_rotulo_literal=t)
    m1, m2 = problemas(**x), problemas(**x, conciliacao_fecha='nao_verificavel')
    ok(f'q2 {t!r} nao prova', any('tem mais-valia' in m for m in m1) and m2 == ['fundamento conciliacao sem conta que fecha'], str(m2))
    ok('q2 o valor continua sem prova', not problemas(**x, conciliacao_fecha='nao_verificavel', cvm_fundamento='rotulo_sem_qualificador'))
ok('q2 mais-valia so numa das partes tambem impede', any("refeita da 'nao_verificavel'" in m for m in problemas(
    dda_rotulo_literal='Depreciação ; Amortização de mais-valia', dda_impresso='300,0 ; 100,0')))
ok('q2 nao impede declarado', not problemas(dda_rotulo_literal='Depreciação e mais-valia', conciliacao_fecha='nao_verificavel',
                                            cvm_fundamento='declarado', cvm_rotulo_literal='EBITDA (Res. CVM 156)'))
ok('q2 controle: D&A sem mais-valia continua aceita', not problemas(dda_rotulo_literal='Depreciação, amortização e exaustão'))

# P6: sem uma das quatro linhas, todos os campos da conciliacao ficam vazios
vazia = dict.fromkeys(med.CAMPOS_CONCILIACAO, '') | {'conciliacao_fecha': 'nao_apresentada', 'cvm_fundamento': 'rotulo_sem_qualificador',
                                                     'observacao': 'Conciliação incompleta, p. 1: Depreciação e amortização 400,0'}
incompleta = lambda m: any(x.startswith('conciliacao incompleta') for x in m)
ok('p6 vazia, com as linhas em observacao, e aceita', not problemas(**vazia), str(problemas(**vazia)))
for p in med.PARCELAS[:4]:
    x = {f'{p}_{s}': '' for s in ('rotulo_literal', 'impresso', 'reais')}
    pr = problemas(**x, conciliacao_fecha='nao_apresentada', cvm_fundamento='rotulo_sem_qualificador')
    ok(f'p6 falta so {p}: recusada', incompleta(pr) and any(f'(sem {p})' in m for m in pr), str(pr)[:110])
for c in med.CAMPOS_CONCILIACAO:
    ok(f'p6 campo solto {c} recusado', bool(problemas(**(vazia | {c: '1'}))))
for nome, x in [('so a D&A', {c: t1[c] for c in ('dda_rotulo_literal', 'dda_impresso', 'dda_reais', 'conciliacao_pagina', 'conciliacao_convencao')}),
                ('so outros_*', {'outros_rotulo_literal': 'Lucro antes do IRPJ e da CSLL', 'outros_impresso': '9,0', 'outros_reais': '9000',
                                 'conciliacao_convencao': 'somada_como_impressa'}),
                ('so a pagina', {'conciliacao_pagina': '1'})]:
    pr = problemas(**(vazia | x))
    ok(f'p6 {nome}: unico problema e a conciliacao incompleta', incompleta(pr) and len(pr) == 1, str(pr)[:110])
ok('p6 traco impresso vale zero e nao e linha que falta', not incompleta(problemas(tributos_impresso='-', tributos_reais='0')))
ok('p6 controle: as quatro linhas sem o valor cvm nao sao conciliacao incompleta', not incompleta(problemas(cvm_valor_impresso='')))

# P9 e A7: a ordem (declarado antes de conciliacao) e do leitor. O programa aceita as duas provas quando as duas servem
for x in [dict(cvm_rotulo_literal='EBITDA (ICVM 527)'), dict(cvm_nota_literal='EBITDA calculado conforme a Resolução CVM 156')]:
    ok(f'p9 {x}: declarado e conciliacao aceitos (A7)', not problemas(**x) and not problemas(**x, cvm_fundamento='declarado'))
for x in [dict(), dict(cvm_nota_literal='EBITDA não é medida contábil. Calculado conforme a Resolução CVM 156')]:
    ok(f'p9 controle {x}: sem declaracao aceita, conciliacao continua valendo', not problemas(**x))
ok('p9 rotulo_sem_qualificador continua possivel (duvida so sobre a norma, P1)', not problemas(
    cvm_rotulo_literal='EBITDA (ICVM 527)', cvm_fundamento='rotulo_sem_qualificador', observacao='Dúvida só sobre a norma'))
sem_vaga = [r | ({'substitui_company_id': '', 'substitui_exercicio': ''} if r['company_id'] == 'SINTETICA_R2' else {}) for r in coleta]
cod, _, _, _, pr = rodar(sem_vaga, 'reserva_sem_vaga')
ok('p9 reserva lida sem titular substituido reprova e bloqueia', cod == 3 and any('nao e titular' in m for k, m in pr if k[0] == 'SINTETICA_R2'), str(pr))

# P5: o programa so le o texto da unidade, sem saber a pagina
p5 = ('P5, unidade: tabela do EBITDA na p. 1; unidade copiada da p. 9; duas linhas repetidas, na mesma coluna e no mesmo escopo: '
      '"Lucro líquido" e "Resultado financeiro líquido"; nada indica outra escala')
ok('p5 unidade de outra pagina aceita, com pagina igual a do valor', not problemas(unidade_literal='(em milhares de reais)', observacao=p5))
ok('p5 o programa nao exige a explicacao em observacao', not problemas(unidade_literal='(em milhares de reais)', observacao=''))
ok('p5 unidade de outra pagina que nao combina com o campo reprova', any('unidade diferente' in m for m in problemas(
    unidade_literal='(em milhões de reais)', observacao=p5)))
ok('p5 e b1: "Em Reais" e lido como reais; so o leitor ve onde esta impresso', med.ler_unidade('Em Reais') == 'reais')

# P10: nenhuma coluna nova; decisoes marcadas no contrato
ok('p10 continuam 54 colunas', len(med.COLUNAS) == 54)
marca = 'DECIDIDO PELO PESQUISADOR (29/11/2026, depois do piloto)'
sem_marca = [x for x in [f'P{i}' for i in range(1, 12)] + ['Q1', 'Q2', 'Q3'] if f'**{marca}, {x}:**' not in f8]
ok('contrato: P1 a P11 e Q1 a Q3 tem a marca', not sem_marca, str(sem_marca))
ok('contrato: a frase antiga que contradizia P1 saiu', 'Com dúvida sobre ajuste ou norma, o valor não entra' not in f8)

# ---------- 6. chaves cegas e contrato ----------
med.exportar_chaves(S / 'SINTETICA_amostra.csv', S / 'SINTETICA_chaves.csv')
with open(S / 'SINTETICA_chaves.csv', encoding='utf-8-sig') as h:
    cab = next(csv.reader(h))
ok('chaves sem nenhum valor calculado', cab == med.CHAVES, str(cab))
fmt = (AQUI / 'FORMATO_COLETA.md').read_text('utf-8')
ok('FORMATO_COLETA.md traz todas as colunas, motivos e fundamentos',
   not [c for c in [*med.COLUNAS, *med.MOTIVOS, *med.FUNDAMENTOS, *med.CONFERENCIAS] if f'`{c}`' not in fmt], f'({len(med.COLUNAS)} colunas)')

# ---------- 7. decisoes A, B e D e pacote do leitor (autoteste_abd.py) ----------
gerais = feitos
carregar('autoteste_abd').rodar(ok, recusa, med, problemas, t1, coleta, rodar, S, AQUI)
abd = feitos - gerais

# ---------- 8. resumo ponderado (autoteste_ponderar.py) ----------
carregar('autoteste_ponderar').rodar(ok, recusa, med, am, lido, linha, S, AQUI)
print(f'conferencias gerais: {gerais}; de A, B, D e do pacote: {abd}; da ponderacao: {feitos - gerais - abd}')
print(f'TODAS AS {feitos} CONFERENCIAS PASSARAM (dados sinteticos)')
