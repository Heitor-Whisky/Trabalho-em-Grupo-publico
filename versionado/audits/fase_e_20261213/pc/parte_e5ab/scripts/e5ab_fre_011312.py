"""E5ab passo 3: FRE 2021 da 011312. Zip no PC? Tamanho (trechos.csv). Dos trechos extraídos (já no PC): 17.1 capital (CapitalSocial),
17.2 aumentos (AumentoCapitalEmissor), movimentação de tesouraria (MovimentacaoValoresMobiliariosMantidosTesouraria) e 15.1 dos dados abertos.
Biblioteca padrão; rodar com python -I (dados baixados). Uso: <pasta RAD> <p_15_1_dados_abertos.csv> <saída>"""
import csv, json, sys, re, xml.etree.ElementTree as ET
from pathlib import Path
csv.field_size_limit(10**9); RAD = Path(sys.argv[1]); O = Path(sys.argv[3])
IDS = ['105574', '106186', '106730', '107404', '108541', '109512', '110722', '111674', '113689', '114704']
lista = {r['id_rad']: r for r in csv.DictReader(open(RAD / 'trechos.csv', encoding='utf-8', newline='')) if r['id_rad'] in IDS}
def txt(e, n):
    x = e.find(n); return (x.text or '').strip() if x is not None and x.text else ''
lin = []; cap = []; aum = []; mov = []
for i in IDS:
    r = lista.get(i); pasta = RAD / 'trechos' / i
    lin.append({'id_rad': i, 'na_coleta': r is not None, 'versao': r['versao_lista'] if r else '', 'entregue': r['data_entrega_lista'] if r else '', 'zip_mb': round(int(r['zip_bytes']) / 1e6, 1) if r else '',
                'zip_apagado': r['zip_apagado'] if r else '', 'zip_no_pc': (RAD / f'{i}.zip').exists(), 'trechos_no_pc': pasta.exists()})
    if not pasta.exists(): continue
    for f in pasta.glob('*CapitalSocial.xml'):
        for e in ET.parse(f).getroot():
            cap.append({'id_rad': i, 'tipo_capital': txt(e, 'CodigoTipoCapital'), 'data_autorizacao': txt(e, 'DataAutorizacaoCapital')[:10], 'valor': txt(e, 'ValorCapitalSocial'),
                        'ON': txt(e, 'QuantidadeAcoesOrdinarias'), 'PN': txt(e, 'QuantidadeAcoesPreferenciais'), 'total': txt(e, 'QuantidadeTotalAcoes')})
    for f in pasta.glob('*AumentoCapitalEmissor.xml'):
        for e in ET.parse(f).getroot():
            dd = txt(e, 'DataDeliberacao')[:10]
            if dd >= '2020-07-01':
                aum.append({'id_rad': i, 'data_deliberacao': dd, 'data_emissao': txt(e, 'DataEmissao')[:10], 'orgao': txt(e, 'NomeOrgaoDeliberacaoAcrescimo'), 'valor_total': txt(e, 'ValorTotalEmissao'),
                            'ON': txt(e, 'QuantidadeAcaoOrdinaria'), 'PN': txt(e, 'QuantidadeAcaoPreferencial'), 'preco': txt(e, 'ValorPrecoEmissao'), 'pct_capital_anterior': txt(e, 'PercentualSubscricaoRelacaoCapitalAnterior'),
                            'criterio_preco': re.sub(r'\s+', ' ', txt(e, 'DescricaoCriterioDefinicaoPrecoEmissao'))[:400], 'forma_integralizacao': re.sub(r'\s+', ' ', txt(e, 'FormaIntegralizacao'))[:400]})
    for f in pasta.glob('*MovimentacaoValoresMobiliariosMantidosTesouraria.xml'):
        for e in ET.parse(f).getroot():
            ex = e.find('ExercicioSocial')
            mov.append({'id_rad': i, 'exercicio_inicio': txt(ex, 'DataInicioExercicioSocial')[:10] if ex is not None else '', 'exercicio_fim': txt(ex, 'DataFimExercicioSocial')[:10] if ex is not None else '',
                        'especie': {'1': 'ON', '2': 'PN'}.get(txt(e, 'CodigoEspecieAcao'), txt(e, 'CodigoEspecieAcao')), 'classe': txt(e, 'CodigoClasseAcaoPreferencial'),
                        'saldo_inicial': txt(e, 'QuantidadeFisicaSaldoInicial'), 'aquisicao': txt(e, 'QuantidadeFisicaAquisicao'), 'alienacao': txt(e, 'QuantidadeFisicaAlienacao'),
                        'cancelamento': txt(e, 'QuantidadeFisicaCancelamento'), 'saldo_final': txt(e, 'QuantidadeFisicaSaldoFinal'), 'escala': txt(e, 'CodigoEscalaAcao'), 'percentual': txt(e, 'PercentualRelacao')})
def grava(nome, rows):
    if not rows: print(nome, 'vazio'); return
    w = csv.DictWriter(open(O / nome, 'w', encoding='utf-8', newline=''), fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
    print(f'\n### {nome}'); [print(' | '.join(str(v)[:120] for v in r.values())) for r in rows]
grava('p3_fre_011312_lista.csv', lin); grava('p3_capital_17_1.csv', [r for r in cap if r['data_autorizacao'] >= '2020-01-01']); grava('p3_aumentos_17_2.csv', aum); grava('p3_movimentacao_tesouraria.csv', mov)
da = [r for r in csv.DictReader(open(sys.argv[2], encoding='utf-8')) if r['company_id'] == 'BR_CVM_011312' and r['dt_refer'][:4] in ('2020', '2021', '2022') and r['situacao'] == 'lido']
print('\n### 15.1 da 011312 nos dados abertos (última versão de cada ano)'); [print(r['id_doc'], r['versao'], r['dt_refer'], r['entregue'], r['especie'], r['quantidade'], r['percentual'], r['total_classe']) for r in da]
