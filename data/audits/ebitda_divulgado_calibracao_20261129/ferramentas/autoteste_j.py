"""Testes SINTETICOS de J01 a J16 no programa e das falhas achadas em conferencia_h2 (30/11/2026). Roda sozinho. Grava so em uma
pasta temporaria, que apaga no fim:

  python -I -X utf8 autoteste_j.py

Nenhum valor ou rotulo vem de uma companhia. Nao abre amostra, coleta nem valor calculado. Le so programas, colunas.txt e, para o teste
do conferidor, uma chave e um sha256 do pacote do leitor (nenhum numero de EBITDA)."""
import contextlib, csv, importlib.util, io, runpy, sys, tempfile
from pathlib import Path

sys.dont_write_bytecode = True
AQUI = Path(__file__).resolve().parent


def carregar(p, nome):
    spec = importlib.util.spec_from_file_location(nome, p)
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    return m


med = carregar(AQUI/'medir_erro.py', 'medir_erro')
rot = med.rotulos
n = falhas = 0


def ok(nome, passou):
    global n, falhas
    n += 1; falhas += not passou
    print('ok   ' if passou else 'FALHA', nome)


def linha(m=med, **k):
    r = {c: '' for c in m.COLUNAS}
    r.update(estrato='x', papel='titular', situacao='lido', lido_por='a', lido_em='2098-01-01', sha256='0'*64, tipo_documento='t', protocolo='p',
             coluna_literal='2098', unidade_literal='R$ mil', unidade='mil', conferido_por='b', conferencia='imagem_da_pagina', escopo='consolidado',
             periodo='exercicio', pagina='1', cvm_rotulo_literal='EBITDA', cvm_valor_impresso='1.234', cvm_valor_reais='1234000',
             cvm_fundamento='rotulo_sem_qualificador', ajustado_presenca='nao', conciliacao_fecha='nao_apresentada')
    r.update(k)
    return r


def erros(m=med, **k):
    return m.validar(linha(m, **k), {'estrato': 'x', 'papel': 'titular'})


AJUSTE = 'rotulo com ajuste no campo cvm'
NAO_EBITDA = 'cvm: o rotulo nao e EBITDA/LAJIDA em valor'
NOTA = 'O EBITDA é calculado conforme a Instrução CVM 527.'
CVM, AJ = (med.NEGATIVO_EM_PALAVRAS.format(x) for x in ('cvm', 'ajustado'))
SO_AJ = dict(cvm_rotulo_literal='', cvm_valor_impresso='', cvm_valor_reais='', cvm_fundamento='', pagina='', ajustado_presenca='sim',
             ajustado_pagina='2', ajustado_rotulo_literal='EBITDA Ajustado', ajustado_valor_impresso='5', ajustado_valor_reais='5000')

ok('linha de base aceita', erros() == [])

# R2: aviso de campo vazio e sinais
for tipo, aviso in (('cvm', CVM), ('ajustado', AJ)):
    e = erros(situacao='falta', motivo_falta='outro', observacao=f'teste. {aviso}', cvm_valor_impresso='')
    ok(f'falta com aviso de {tipo} e recusada por isso', e == [f'{tipo}: aviso de H17 sem valor'])
ok('falta sem aviso continua aceita', erros(situacao='falta', motivo_falta='outro', observacao='teste', cvm_valor_impresso='') == [])
for imp in ('-1.234', '−1.234', '(1.234)'):
    ok(f'aviso com numero que ja tem sinal e recusado: {imp}', any('ja e negativo ou zero' in x for x in erros(cvm_valor_impresso=imp, cvm_valor_reais='-1234000', observacao=CVM)))
ok('ajustado com sinal e aviso e recusado', any('ajustado: aviso de H17 com numero' in x
   for x in erros(**{**SO_AJ, 'ajustado_valor_impresso': '(5)', 'ajustado_valor_reais': '-5000', 'observacao': AJ})))
dois = dict(ajustado_presenca='sim', ajustado_pagina='2', ajustado_rotulo_literal='EBITDA Ajustado', ajustado_valor_impresso='5',
            ajustado_valor_reais='-5000', cvm_valor_reais='-1234000', observacao=f'{CVM} ; {AJ}')
ok('os dois avisos juntos, um por campo', erros(**dois) == [] and med.referencia(linha(**dois), 'cvm_sem_prova')[0] == -1234000
   and med.referencia(linha(**dois), 'ajustado')[0] == -5000)
ok('com um so aviso, o outro valor negativo e recusado', erros(**{**dois, 'observacao': CVM}) == ['ajustado_valor_reais nao e o impresso vezes a unidade'])

# o sinal muda mesmo o resultado da conta, nas duas convencoes
conta = dict(cvm_valor_impresso='40', conciliacao_pagina='1', conciliacao_convencao='somada_como_impressa',
             lucro_liquido_rotulo_literal='Prejuízo líquido do exercício', lucro_liquido_impresso='(100)', lucro_liquido_reais='-100000',
             tributos_rotulo_literal='IR e CSLL', tributos_impresso='10', tributos_reais='10000',
             resultado_financeiro_rotulo_literal='Resultado financeiro líquido', resultado_financeiro_impresso='20', resultado_financeiro_reais='20000',
             dda_rotulo_literal='Depreciação e amortização', dda_impresso='30', dda_reais='30000')
dre = {**conta, 'conciliacao_convencao': 'sinal_da_dre', 'tributos_impresso': '(10)', 'resultado_financeiro_impresso': '(20)', 'dda_impresso': '(30)'}
for nome, c in (('somada_como_impressa', conta), ('sinal_da_dre', dre)):
    ok(f'conta com total negativo em palavras, {nome}: com aviso fecha, sem aviso nao fecha',
       erros(**c, cvm_valor_reais='-40000', cvm_fundamento='conciliacao', conciliacao_fecha='sim', observacao=CVM) == []
       and erros(**c, cvm_valor_reais='40000', conciliacao_fecha='nao') == [])

# conferir_leitura.py, o conferidor dos leitores
colunas = (AQUI.parent/'leitura'/'colunas.txt').read_text('utf-8').split()
with open(AQUI.parent/'pacote_leitor'/'lotes.csv', encoding='utf-8-sig', newline='') as h:
    chave = next(x for x in csv.DictReader(h) if x['lote'] == '1' and x['ordem_no_lote'] == '1')
with open(AQUI.parent/'pacote_leitor'/'documentos_por_exercicio.csv', encoding='utf-8-sig', newline='') as h:
    sha = next(x['sha256'] for x in csv.DictReader(h) if (x['company_id'], x['exercicio']) == (chave['company_id'], chave['exercicio']))


def conferir(**k):
    r = {c: '' for c in colunas}
    r.update({c: v for c, v in linha().items() if c in r})
    r.update(company_id=chave['company_id'], exercicio=chave['exercicio'], sha256=sha, estrato='', conferido_por='', conferencia='', **k)
    with tempfile.TemporaryDirectory() as pasta:
        p = Path(pasta)/'SINTETICO_leitura.csv'
        with open(p, 'w', encoding='utf-8', newline='') as h:
            w = csv.DictWriter(h, colunas); w.writeheader(); w.writerow(r)
        antes, saida = sys.argv, io.StringIO()
        sys.argv = ['conferir_leitura.py', str(p), '1', '1', '1']
        try:
            with contextlib.redirect_stdout(saida):
                runpy.run_path(str(AQUI.parent/'leitura'/'conferir_leitura.py'), run_name='__main__')
        except SystemExit:
            pass
        finally:
            sys.argv = antes
    return saida.getvalue()


ok('conferir_leitura: linha de base sem problema', 'sem problema mecanico' in conferir())
ok('conferir_leitura: negativo em palavras aceito', 'sem problema mecanico' in conferir(cvm_valor_reais='-1234000', observacao=CVM))
ok('conferir_leitura: negativo sem aviso recusado', 'cvm_valor_reais nao e o impresso' in conferir(cvm_valor_reais='-1234000'))
ok('conferir_leitura: aviso com numero negativo recusado', 'ja e negativo ou zero' in conferir(cvm_valor_impresso='-1.234', cvm_valor_reais='-1234000', observacao=CVM))
for tipo, aviso in (('cvm', CVM), ('ajustado', AJ)):
    k = dict(situacao='falta', motivo_falta='outro', cvm_valor_impresso='', cvm_valor_reais='', cvm_rotulo_literal='', pagina='', observacao=aviso)
    ok(f'conferir_leitura: aviso de {tipo} em campo vazio recusado', f'{tipo}: aviso de H17 sem valor' in conferir(**k))
ok('conferir_leitura: ajustado negativo em palavras aceito',
   'sem problema mecanico' in conferir(**{**SO_AJ, 'ajustado_valor_reais': '-5000', 'observacao': AJ}))

# R3, J07 (1) e J14 (3): o que entra e o que nao entra no cvm, com o erro certo
for t in ('EBITDA antes da ICVM 527 consolidado', 'EBITDA consolidado após a ICVM 527', 'EBITDA total antes da ICVM 527',
          'EBITDA após a ICVM 527 (R$ mil)', 'EBITDA após a Instrução CVM 527', 'EBITDA antes da Inst. CVM nº 527/12', 'EBITDA após a Instr. CVM 527',
          'EBITDA pós-IFRS 16', 'EBITDA pós IFRS 16', 'EBITDA (pós-IFRS16)', 'EBITDA consolidado pós-IFRS 16 - R$ milhões'):
    e = erros(cvm_rotulo_literal=t)
    ok(f'aceita no cvm: {t}', e == [])
ok('EBITDA e margem EBITDA (R$) recusado: nao e o rotulo inteiro aprovado', erros(cvm_rotulo_literal='EBITDA e margem EBITDA (R$)') == [NAO_EBITDA])
ok('EBITDA e margem EBITDA (%) recusado', NAO_EBITDA in erros(cvm_rotulo_literal='EBITDA e margem EBITDA (%)'))
ok('EBITDA e margem EBITDA aceito no ajustado', erros(**{**SO_AJ, 'ajustado_rotulo_literal': 'EBITDA e margem EBITDA'}) == [])
for t in ('EBITDA antes da ICVM 527 e provisões', 'EBITDA antes da ICVM 527 e do IFRS 16', 'EBITDA após a Instrução CVM 371', 'EBITDA após a Instrução 527',
          'EBITDA pós-IFRS 15', 'EBITDA pós-IFRS 16 e itens especiais', 'EBITDA pós-IFRS 16 e provisões', 'EBITDA pré-IFRS 16', 'EBITDA ex-IFRS 16', 'EBITDA sem IFRS 16',
          'EBITDA após IFRS 16', 'EBITDA ajustado pós-IFRS 16', 'EBIDTA pré-IFRS 16', 'EBITDA recorrente após a ICVM 527'):
    ok(f'recusa no cvm por ajuste: {t}', AJUSTE in erros(cvm_rotulo_literal=t))

# H20, R3 e J14 (4): declaracao so pelo rotulo
for t in ('EBITDA CVM 527/12', 'LAJIDA (EBITDA) - CVM 527/12', 'EBITDA (Inst. CVM 527/12)', 'EBITDA - Instrução CVM nº 527/2012', 'EBITDA Instr. CVM 527',
          'EBITDA Resol. CVM 156', 'EBITDA Res. CVM 156', 'EBITDA ICVM 527', 'EBITDA CVM 527 (R$ mil)', 'EBITDA CVM 527 - R$ milhões', 'EBITDA CVM 527¹',
          'EBITDA CVM 527 (em milhares de reais)', "EBITDA CVM 527 (R$ '000)", 'EBITDA conforme a Instrução CVM 527', 'EBITDA consolidado conforme CVM 527'):
    ok(f'declara pelo rotulo: {t}', rot.declara_norma(t, ''))
for t in ('EBITDA CVM', 'EBITDA consolidado CVM 527', 'EBITDA metodologia CVM 527', 'EBITDA CVM 527 e 371', 'EBITDA CVM 527 e CVM 156', 'EBITDA CVM 371',
          'EBITDA conforme CVM 527 e 371', 'EBITDA (Instrução 527)', 'EBIDTA CVM 527', 'EBITDA ajustado CVM 527', 'EBITDA fora da CVM 527', 'EBITDA CVM 527 (R$ mil) ajustado',
          'EBITDA pós-IFRS 16', 'EBITDA pós-IFRS 16 CVM 527'):
    ok(f'nao declara pelo rotulo: {t}', not rot.declara_norma(t, ''))
ok('EBIDTA com nota que declara: aceito', rot.declara_norma('EBIDTA', NOTA))

# J12: com antes/apos a 527 no rotulo, nem a nota declara, com ou sem outra palavra
for t in ('EBITDA após a ICVM 527', 'EBITDA consolidado após a ICVM 527', 'EBITDA após a ICVM 527 consolidado', 'EBITDA total antes da ICVM 527',
          'EBITDA antes da ICVM 527 total', 'EBITDA consolidado após a Instrução CVM 527', 'EBITDA após as regras da CVM 527'):
    ok(f'J12 nao declara nem com nota: {t}', not rot.declara_norma(t, NOTA))
ok('J12: validar recusa declarado, mas aceita sem prova',
   any('fundamento declarado' in x for x in erros(cvm_rotulo_literal='EBITDA consolidado após a ICVM 527', cvm_nota_literal=NOTA, cvm_fundamento='declarado'))
   and erros(cvm_rotulo_literal='EBITDA consolidado após a ICVM 527', cvm_nota_literal=NOTA) == [])
ok('sem antes/apos, a mesma nota declara', rot.declara_norma('EBITDA', NOTA) and rot.declara_norma('EBITDA consolidado', NOTA))
ok('J07 (1): pos-IFRS 16 com nota que declara', rot.declara_norma('EBITDA pós-IFRS 16', NOTA) and not rot.declara_norma('EBITDA pré-IFRS 16', NOTA))

# H18 e J14 (2)
for t in ('Provisão p/ IRPJ/CSLL', 'Provisão para IR / CS', 'Provisão para I.R. e C.S.', 'Provisão para IRPJ e CSLL', 'Provisão para o I.R.P.J. e a C.S.L.L.',
          '(-) Provisão para imposto de renda e contribuição social'):
    ok(f'H18 aceita: {t}', rot.duvidas_da_linha('tributos', t) == [])
for t in ('Provisão para IR e CS ; Outras provisões', 'Provisão para IR e CS ; Provisão para contingências', 'Provisão para IR', 'Provisão de IR e CS e multas',
          'Provisões para IR, CS e PIS', 'Provisão IR/CS ajustada'):
    d = rot.duvidas_da_linha('tributos', t)
    ok(f'H18 recusa: {t}', any('nao e so essa linha' in x or 'termo de ajuste' in x for x in d))

# ---------- conferencia_j (30/11/2026): R1 a R15
for fim in ('(R$ MM)', '(R$ mi)', '(R$ bi)', '(R$ milhão)', '(R$ 000)', "(R$ '000)", '(R$ x 1.000)', '12M18', 'no exercício', '(a)', '(a) - (b)', 'acumulado', 'da Companhia'):
    for ini in ('EBITDA após a ICVM 527', 'EBITDA pós-IFRS 16'):
        ok(f'R2 aceita no cvm: {ini} {fim}', erros(cvm_rotulo_literal=f'{ini} {fim}') == [])
for t in ('EBITDA após a ICVM n° 527/12', 'EBITDA após a ICVM nº 527/12', 'EBITDA após IN CVM 527', 'EBITDA após a Instruç. CVM 527', 'EBITDA após a ICVM-527',
          'EBITDA pós – IFRS 16', 'EBITDA pós\u2011IFRS 16'):
    ok(f'R1, R3 e R4 aceitam no cvm: {t}', erros(cvm_rotulo_literal=t) == [])
for t in ('EBITDA consolidado pré–IFRS 16', 'EBITDA consolidado ex – IFRS 16', 'EBITDA pós-IFRS 16 sem itens', 'EBITDA após a ICVM 527 e outros', 'EBITDA pós-IFRS 9'):
    ok(f'R5 e limites recusam no cvm: {t}', AJUSTE in erros(cvm_rotulo_literal=t))
for t in ('EBITDA CVM n° 527/12', 'EBITDA RCVM 156', 'EBITDA conforme RCVM 156', 'EBITDA conforme Instr. CVM 527', 'EBITDA Instrução CVM 527 de 2012', 'EBITDA Instruç. CVM 527',
          *(f'EBITDA CVM 527 {u}' for u in ('(mil)', '(milhões)', '(R$)', '(em milhares de R$)', '(milhões de reais)', '(milhares de reais)', '(valores em R$ mil)', '(R$ thousand)'))):
    ok(f'R1 e R9 a R15 declaram pelo rotulo: {t}', rot.declara_norma(t, ''))
for t in ('O EBITDA é calculado conforme a Instrução CVM n° 527/12.', 'EBITDA de acordo com a RCVM 156.', 'O EBITDA segue a Instr. CVM 527.'):
    ok(f'R1 e R9 a R13 declaram pela nota: {t}', rot.declara_norma('EBITDA', t))
for t in ('O EBITDA não segue a Instrução CVM n° 527/12.', 'EBITDA de acordo com a RCVM 157.', 'As demonstrações seguem a CVM.'):
    ok(f'a nota nao declara: {t}', not rot.declara_norma('EBITDA', t))
for t in ('EBITDA consolidado após a Instrução 527', 'EBITDA total após a 527', 'EBITDA consolidado antes da RCVM 156'):
    ok(f'R6: nem com nota declara: {t}', not rot.declara_norma(t, NOTA))
for t in ('Provisão para Imp. de Renda e Contrib. Social', 'Provisão para imposto de renda e contrib. social', 'Provisão para IR e C. Social', 'Provisão para I. Renda e C. Social',
          'Provisão para imposto de renda pessoa jurídica e CSLL', 'Provisão para o imposto de renda e para a contribuição social', 'Provisão para o IR/a CS', 'Provisão para IR e CS (1)'):
    ok(f'R7 e R8 aceitam: {t}', rot.duvidas_da_linha('tributos', t) == [])
for t in ('Provisão para IR e CS e contingências', 'Provisão para imposto de renda e contribuições sindicais', 'Provisão para IR e CS (1) e PIS', 'Provisão para o imposto de renda e para perdas'):
    ok(f'R7 e R8 recusam: {t}', any('nao e so essa linha' in x for x in rot.duvidas_da_linha('tributos', t)))

# F11 e M1: titulo da coluna do ajustado, so quando ha os dois valores
DOIS = dict(ajustado_presenca='sim', ajustado_pagina='2', ajustado_rotulo_literal='EBITDA Ajustado', ajustado_valor_impresso='5', ajustado_valor_reais='5000')
FALTA = 'Coluna do ajustado'
for obs, certo in (('Coluna do ajustado: <<2098>>', True), ('nota. Coluna do ajustado: <<texto corrido>>. G7: x', True), ('Coluna do ajustado: <<2098 12M98 (R$ mil)>>', True),
                   ('', False), ('Coluna do ajustado: 2098', False), ('Coluna do ajustado: <<>>', False), ('Coluna do ajustado: <<a>> Coluna do ajustado: <<b>>', False)):
    s = conferir(**DOIS, observacao=obs)
    ok(f'F11, com os dois valores: {obs!r}', ('sem problema mecanico' in s) if certo else FALTA in s)
ok('F11: so com um valor, o texto nao e exigido', 'sem problema mecanico' in conferir() and 'sem problema mecanico' in conferir(**SO_AJ))

# o que nao usa as formas novas continua igual a versao anterior (versoes/antes_H)
velha = AQUI.parent/'versoes'/'antes_H'
if (velha/'medir_erro.py').exists() and (velha/'rotulos.py').exists():
    vm = carregar(velha/'medir_erro.py', 'medir_erro_velho')
    ROTULOS = ['EBITDA', 'LAJIDA', 'EBITDA consolidado', 'EBITDA Ajustado', 'EBITDA recorrente', 'EBITDAR', 'Margem EBITDA', 'EBITDA/receita %', 'EBITDA pré-IFRS 16',
               'EBITDA ex-IFRS 16', 'EBITDA LTM', 'EBITDA das operações continuadas', 'EBITDA1', 'E B I T D A', 'EBIT da Companhia', 'Dívida líquida/EBITDA',
               'EBITDA antes de itens', 'EBITDA após itens', 'EBITDA não ajustado', 'EBITDA conforme CVM 527', 'EBITDA CVM 527/12']
    LINHAS = [('tributos', 'IR e CSLL'), ('tributos', 'Provisão para contingências'), ('tributos', 'PIS e Cofins'), ('lucro_liquido', 'Lucro (Prejuízo)'),
              ('lucro_liquido', 'Lucro líquido do exercício'), ('resultado_financeiro', 'Resultado financeiro'), ('dda', 'Depreciação e amortização'), ('dda', 'Amortização da mais-valia')]
    casos = [dict(cvm_rotulo_literal=t) for t in ROTULOS] + [dict(cvm_valor_impresso=v, cvm_valor_reais=x) for v, x in
             (('(1.234)', '-1234000'), ('-1.234', '-1234000'), ('0', '0'), ('1.234,5', '1234500'), ('1234.5', '1'))]
    casos += [dict(SO_AJ), {**conta, 'cvm_valor_reais': '40000', 'conciliacao_fecha': 'nao'},
              dict(cvm_rotulo_literal='EBITDA', cvm_nota_literal=NOTA, cvm_fundamento='declarado')]
    ok('regressao: validar igual a versao anterior', all(erros(**k) == erros(vm, **k) for k in casos))
    ok('regressao: referencia igual a versao anterior', all(med.referencia(linha(**k), q) == vm.referencia(linha(vm, **k), q)
       for k in casos[:21] + [dict(SO_AJ)] for q in med.REFERENCIAS))
    ok('regressao: linhas da conta e declaracao iguais', all(rot.duvidas_da_linha(a, b) == vm.rotulos.duvidas_da_linha(a, b) for a, b in LINHAS)
       and all(rot.declara_norma(t, x) == vm.rotulos.declara_norma(t, x) for t in ROTULOS for x in ('', NOTA)))
else:
    ok('regressao: falta versoes/antes_H', False)

print(f'{n - falhas}/{n} conferencias')
sys.exit(bool(falhas))
