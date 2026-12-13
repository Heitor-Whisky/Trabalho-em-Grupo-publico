"""Testes SINTETICOS de H11, H17, H18 e H20 no programa (30/11/2026). Roda sozinho, em poucos segundos, e nao grava nada:

  python -I -X utf8 autoteste_h.py

Nenhum valor ou rotulo vem de uma companhia. Nao abre amostra, coleta nem valor calculado."""
import importlib.util, sys
from pathlib import Path

sys.dont_write_bytecode = True
AQUI = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location('medir_erro', AQUI/'medir_erro.py')
med = importlib.util.module_from_spec(spec); spec.loader.exec_module(med)
rot = med.rotulos
n = falhas = 0


def ok(nome, passou):
    global n, falhas
    n += 1; falhas += not passou
    print('ok   ' if passou else 'FALHA', nome)


def linha(**k):
    r = {c: '' for c in med.COLUNAS}
    r.update(estrato='x', papel='titular', situacao='lido', lido_por='a', lido_em='2098-01-01', sha256='0'*64, tipo_documento='t', protocolo='p',
             coluna_literal='2098', unidade_literal='R$ mil', unidade='mil', conferido_por='b', conferencia='imagem_da_pagina', escopo='consolidado',
             periodo='exercicio', pagina='1', cvm_rotulo_literal='EBITDA', cvm_valor_impresso='1.234', cvm_valor_reais='1234000',
             cvm_fundamento='rotulo_sem_qualificador', ajustado_presenca='nao', conciliacao_fecha='nao_apresentada')
    r.update(k)
    return r


def erros(**k):
    return med.validar(linha(**k), {'estrato': 'x', 'papel': 'titular'})


ok('linha de base aceita', erros() == [])

# H17: negativo em palavras
NEG = 'H17: negativo em palavras (cvm)'
ok('negativo em palavras: aviso e valor negativo aceitos', erros(cvm_valor_reais='-1234000', observacao=NEG) == [])
ok('negativo em palavras: sem aviso, valor negativo recusado', erros(cvm_valor_reais='-1234000') != [])
ok('negativo em palavras: com aviso, valor positivo recusado', erros(observacao=NEG) != [])
ok('negativo em palavras: aviso do outro campo nao serve', erros(cvm_valor_reais='-1234000', observacao='H17: negativo em palavras (ajustado)') != [])
ok('negativo em palavras: aviso de campo vazio recusado', any('aviso de H17 sem valor' in e for e in erros(observacao='H17: negativo em palavras (ajustado)')))
ok('negativo em palavras: numero que ja tem sinal recusado', erros(cvm_valor_impresso='(1.234)', cvm_valor_reais='-1234000', observacao=NEG) != [])
ok('negativo em palavras: zero recusado', erros(cvm_valor_impresso='0', cvm_valor_reais='0', observacao=NEG) != [])
ok('negativo em palavras: a REFERENCIA do erro tambem e negativa',
   med.referencia(linha(observacao=NEG), 'cvm_sem_prova') == (-1234000, 1000) and med.referencia(linha(), 'cvm_sem_prova') == (1234000, 1000))
aj = dict(cvm_rotulo_literal='', cvm_valor_impresso='', cvm_valor_reais='', cvm_fundamento='', pagina='', ajustado_presenca='sim', ajustado_pagina='2',
          ajustado_rotulo_literal='EBITDA Ajustado', ajustado_valor_impresso='5,6', ajustado_valor_reais='-5600000',
          ajustado_unidade_literal='R$ milhões', ajustado_unidade='milhoes', observacao='A3, cvm: teste. H17: negativo em palavras (ajustado)')
ok('negativo em palavras: ajustado usa a propria unidade', erros(**aj) == [] and med.referencia(linha(**aj), 'ajustado') == (-5600000, 100000))
conta = dict(observacao=NEG, cvm_valor_impresso='40', cvm_valor_reais='-40000', cvm_fundamento='conciliacao', conciliacao_fecha='sim', conciliacao_pagina='1',
             conciliacao_convencao='somada_como_impressa', lucro_liquido_rotulo_literal='Prejuízo líquido do exercício', lucro_liquido_impresso='(100)',
             lucro_liquido_reais='-100000', tributos_rotulo_literal='Provisão para IR e CS', tributos_impresso='10', tributos_reais='10000',
             resultado_financeiro_rotulo_literal='Resultado financeiro líquido', resultado_financeiro_impresso='20', resultado_financeiro_reais='20000',
             dda_rotulo_literal='Depreciação e amortização', dda_impresso='30', dda_reais='30000')
ok('negativo em palavras e H18: a conta usa o total negativo e fecha', erros(**conta) == [])

# H17: siglas e titulos
for t in ('EBIDTA', 'LAJIDA', 'EBITDA e Margem EBITDA', 'Conciliação do LAJIDA (EBITDA)'):
    ok(f'H17 aceita no cvm: {t}', erros(cvm_rotulo_literal=t) == [])
for t in ('EBIDTA Ajustado', 'EBIDTAaj', 'EBIDTA antes de itens', 'EBIDTAR', 'EBIDTA AL', 'Margem EBITDA', 'Margem EBIDTA', 'EBITDA e margem EBITDA ajustada',
          'EBITDA ajustado e margem EBITDA', 'Dívida e margem EBITDA', 'Total', 'EBITDA excluindo X'):
    ok(f'H17 recusa no cvm: {t}', erros(cvm_rotulo_literal=t) != [])

# H11: antes/apos a 527 entra no cvm, mas nao declara
for t in ('EBITDA antes da ICVM 527', 'EBITDA após ICVM 527', 'EBITDA - após a ICVM 527/12', 'EBITDA (antes da ICVM nº 527/2012)'):
    ok(f'H11 aceita no cvm: {t}', erros(cvm_rotulo_literal=t) == [])
    ok(f'H11 nao declara: {t}', not rot.declara_norma(t, ''))
for t in ('EBITDA antes de itens não recorrentes', 'EBITDA após IFRS 16', 'EBITDA antes da ICVM 527 e de itens extraordinários',
          'EBITDA antes dos ajustes da ICVM 527', 'EBITDA após ICVM 5270', 'EBITDA após ICVM 371'):
    ok(f'H11 recusa no cvm: {t}', erros(cvm_rotulo_literal=t) != [])

# H20: citar o ato no rotulo e declaracao
for t in ('EBITDA CVM 527/12', 'LAJIDA (EBITDA) - CVM 527/12', 'EBITDA (Inst. CVM 527/12)', 'EBITDA - Instrução CVM 527', 'EBITDA Resolução CVM 156'):
    ok(f'H20 declara: {t}', rot.declara_norma(t, ''))
for t in ('EBITDA (Instrução 527)', 'EBITDA CVM 527 Ajustado', 'EBITDA fora da CVM 527', 'EBITDA CVM 371'):
    ok(f'H20 nao declara: {t}', not rot.declara_norma(t, ''))

# H18: so a provisao de IR e CS
for t in ('Provisão para IR e CS', 'Provisão para IR e CS/CSLL', 'Provisão para IR/CSLL', '(+) Provisão para IR e CSLL', 'Provisão p/ IRPJ e CSLL',
          'Provisão para imposto de renda e contribuição social', 'Provisão para o imposto de renda e a contribuição social sobre o lucro líquido'):
    ok(f'H18 aceita: {t}', rot.duvidas_da_linha('tributos', t) == [])
for t in ('Provisão para contingências', 'Provisão para IR', 'Provisão para contingências, IR e CS', 'Provisão para IR e CS e outras provisões',
          'Provisão para IR, CS e PIS', 'Provisão para IR e CS sobre ganhos não recorrentes', 'Outras provisões ; IR e CSLL', 'Reversão de provisão para IR e CS'):
    ok(f'H18 recusa: {t}', rot.duvidas_da_linha('tributos', t) != [])
ok('H18 so vale na linha dos tributos', all(rot.duvidas_da_linha(x, 'Provisão para IR e CS') for x in ('lucro_liquido', 'resultado_financeiro', 'dda')))
ok('H18 nao inclui "Lucro (Prejuízo)"', rot.duvidas_da_linha('lucro_liquido', 'Lucro (Prejuízo)') != [])

print(f'{n - falhas}/{n} conferencias')
sys.exit(bool(falhas))
