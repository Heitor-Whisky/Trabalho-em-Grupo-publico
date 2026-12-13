"""A coleta do EBITDA divulgado no pacote (marketdata/live/ebitda_coleta): o contrato e a medição são os da 6a.

- a medição do pacote refaz, a partir dos arquivos versionados da 6a, a pasta medicao/ de 06/12/2026;
- o contrato recusa linhas erradas, e o catálogo do juiz para quando uma linha reprova;
- os testes sintéticos de H11, H17, H18 e H20 (ferramentas/autoteste_h.py da 6a) passam no módulo do pacote.
"""
import csv
import json
from pathlib import Path

import pytest

from marketdata.live import ebitda_divulgado
from marketdata.live.ebitda_coleta import medicao as med

ROOT = Path(__file__).resolve().parents[1]
D = ROOT / "versionado/audits/ebitda_divulgado_calibracao_20261129"
IGUAIS = ("contagens.csv", "detalhe_por_vaga.csv", "erro_por_estrato.csv", "validacao.csv", "ponderado_celulas.csv", "ponderado_faltas.csv")


def _csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.reader(f))


def test_package_measurement_reproduces_the_6a(tmp_path):
    code, *_ = med.medir(D / "coleta_final/coleta.csv", D / "amostra.csv", tmp_path, ponderacao={"pasta": D, "insumos": D / "ferramentas"})
    assert code == 0
    for nome in IGUAIS:
        assert _csv(tmp_path / nome) == _csv(D / "medicao" / nome), nome
    # o resumo ponderado tem bootstrap e médias em ponto flutuante: o último dígito muda entre numpy e MKL (Windows) e o Linux do CI
    novo, velho = _csv(tmp_path / "ponderado_resumo.csv"), _csv(D / "medicao/ponderado_resumo.csv")
    assert len(novo) == len(velho) and novo[0] == velho[0]
    for a, b in zip(novo[1:], velho[1:]):
        for x, y in zip(a, b, strict=True):
            if x != y:
                assert float(x) == pytest.approx(float(y), rel=1e-9, abs=1e-11)
    p_novo = json.loads((tmp_path / "ponderado_parametros.json").read_text("utf-8"))
    p_velho = json.loads((D / "medicao/ponderado_parametros.json").read_text("utf-8"))
    assert {k: v for k, v in p_novo.items() if k != "numpy"} == {k: v for k, v in p_velho.items() if k != "numpy"}


def test_measurement_needs_the_inputs_folder(tmp_path):
    with pytest.raises(TypeError):
        med.medir(D / "coleta_final/coleta.csv", D / "amostra.csv", tmp_path / "saida", ponderacao={"pasta": D})
    assert not (tmp_path / "saida").exists()


def _coleta_com(tmp_path, muda):
    linhas = _csv(D / "coleta_final/coleta.csv")
    cab, corpo = linhas[0], [dict(zip(linhas[0], r)) for r in linhas[1:]]
    corpo = muda(corpo)
    alvo = tmp_path / "coleta.csv"
    with alvo.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, cab)
        w.writeheader()
        w.writerows(corpo)
    return alvo


def _primeira_lida(corpo):
    return next(r for r in corpo if r["situacao"] == "lido" and r["cvm_valor_impresso"])


@pytest.mark.parametrize("nome, muda, esperado", [
    ("escala errada", lambda r: r.update(cvm_valor_reais=r["cvm_valor_reais"] + "000"), "cvm_valor_reais nao e o impresso vezes a unidade"),
    ("ajustado no campo cvm", lambda r: r.update(cvm_rotulo_literal="EBITDA Ajustado"), "rotulo com ajuste no campo cvm"),
    ("prova inventada", lambda r: r.update(cvm_fundamento="declarado"), "fundamento declarado"),
    ("sem conferência", lambda r: r.update(conferido_por=""), "conferido_por vazio"),
])
def test_catalog_stops_on_a_line_the_contract_refuses(tmp_path, nome, muda, esperado):
    def mudar(corpo):
        muda(_primeira_lida(corpo))
        return corpo
    coleta = _coleta_com(tmp_path, mudar)
    with pytest.raises(ValueError, match="não passa no contrato") as erro:
        ebitda_divulgado.montar(coleta, D / "documentos_candidatos.csv", None, "2026-12-06", verificar=False)
    assert esperado in str(erro.value)


def test_catalog_stops_on_a_repeated_key(tmp_path):
    coleta = _coleta_com(tmp_path, lambda corpo: corpo + [dict(_primeira_lida(corpo))])
    with pytest.raises(ValueError, match="chave repetida"):
        ebitda_divulgado.montar(coleta, D / "documentos_candidatos.csv", None, "2026-12-06", verificar=False)


def test_the_6a_collection_passes_the_contract_without_the_sample():
    linhas = ebitda_divulgado.contrato(D / "coleta_final/coleta.csv")
    assert len(linhas) == 133 and not [m for r in linhas for m in med.validar(r)]


def test_command_line_measures_like_the_function(tmp_path):
    with pytest.raises(SystemExit) as fim:
        med.main(["medir", str(D / "coleta_final/coleta.csv"), str(D / "amostra.csv"), "--saida", str(tmp_path)])
    assert fim.value.code == 0
    assert _csv(tmp_path / "erro_por_estrato.csv") == _csv(D / "medicao/erro_por_estrato.csv")
    assert not list(tmp_path.glob("ponderado_*"))
    with pytest.raises(SystemExit):
        med.main(["medir", "a", "b", "--saida", str(tmp_path / "x"), "--ponderar", str(D)])


def test_keys_export_has_no_computed_value(tmp_path):
    assert med.exportar_chaves(D / "amostra.csv", tmp_path / "chaves.csv") == 133
    assert _csv(tmp_path / "chaves.csv") == _csv(D / "ferramentas/chaves.csv")


def test_synthetic_checks_of_h11_h17_h18_h20():
    """ferramentas/autoteste_h.py da 6a, no módulo do pacote."""
    rot = med.rotulos
    falhas, conferidas = [], [0]

    def ok(nome, passou):
        conferidas[0] += 1
        if not passou:
            falhas.append(nome)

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
    assert not falhas, falhas
    assert conferidas[0] == 67  # as 67 conferências do autoteste_h.py
