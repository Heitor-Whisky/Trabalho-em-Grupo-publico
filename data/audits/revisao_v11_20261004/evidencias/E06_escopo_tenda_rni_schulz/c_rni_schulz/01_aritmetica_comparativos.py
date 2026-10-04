"""E06 (c): RNI (DFP 81209, formação 2019-03-31) e Schulz (DFP 91218, formação 2020-03-31).

DT_INI_EXERC da coluna comparativa (PENÚLTIMO) está errado na fonte (RNI 2017-12-01; Schulz 2018-01-31).
Evidência aritmética, só com dados abertos da CVM (cópias locais, somente leitura), de que a coluna é anual:
 T1  os ITR do mesmo exercício (da própria companhia) têm janelas acumuladas que começam em 01/01;
 T2  DFC da coluna comparativa: saldo inicial de caixa (6.05.01) = caixa do balanço em 31/12 do ano anterior
     e saldo final (6.05.02) = caixa em 31/12 do ano; variação (6.05) = 6.05.02 - 6.05.01;
 T3  DFC: lucro líquido da primeira linha (6.01.01.01) = lucro da DRE (3.11) na mesma janela;
 T4  DMPL da coluna comparativa: saldo inicial (5.01) = PL do balanço em 31/12 do ano anterior e
     saldo final (5.07) = PL em 31/12 do ano;
 T5  ordem de grandeza: receita anual - receita de 9 meses (ITR 3T, início 01/01) = 4º trimestre
     comparável aos trimestres do ano (3 meses), não a 1 ou 11 meses.
Também confere a coluna ÚLTIMO da DFP do ano anterior (72315 e 81565), que repete o erro.
Rodar da raiz do projeto.
"""
import io
import json
import zipfile
from decimal import Decimal
from pathlib import Path

import polars as pl

ROOT = Path.cwd()
OUT = Path(__file__).resolve().parent
RAW = ROOT / 'data/research/round3/raw'

CASOS = [
    {'empresa': 'RNI NEGÓCIOS IMOBILIÁRIOS S.A.', 'company_id': 'BR_CVM_020451', 'cd': '020451', 'ano': 2017,
     'dfp_atual': ('dfp', 2018, '81209'), 'dfp_anterior': ('dfp', 2017, '72315'),
     'itr_ano': ('itr', 2017), 'formacao': '2019-03-31', 'inicio_errado': '2017-12-01'},
    {'empresa': 'SCHULZ S.A.', 'company_id': 'BR_CVM_014664', 'cd': '014664', 'ano': 2018,
     'dfp_atual': ('dfp', 2019, '91218'), 'dfp_anterior': ('dfp', 2018, '81565'),
     'itr_ano': ('itr', 2018), 'formacao': '2020-03-31', 'inicio_errado': '2018-01-31'},
]
STATEMENTS = ['BPA', 'BPP', 'DRE', 'DFC_MI', 'DFC_MD', 'DMPL', 'DVA']


def zfile(kind, year):
    return RAW / f'{kind}_cia_aberta_{year}.zip'


_CACHE = {}


def read(zf, name, cd=None):
    key = (zf.filename, name, cd)
    if key not in _CACHE:
        with zf.open(name) as f:
            df = pl.read_csv(io.BytesIO(f.read()), separator=';', encoding='latin1', infer_schema_length=0, quote_char=None)
        _CACHE[key] = df.filter(pl.col('CD_CVM') == cd) if cd else df
    return _CACHE[key]


def index(kind, year, cd):
    zf = zipfile.ZipFile(zfile(kind, year))
    return read(zf, f'{kind}_cia_aberta_{year}.csv').filter(pl.col('CD_CVM') == cd)


def rows(kind, year, cd, refer, versao, scope='con'):
    zf = zipfile.ZipFile(zfile(kind, year))
    out = []
    for st in STATEMENTS:
        name = f'{kind}_cia_aberta_{st}_{scope}_{year}.csv'
        if name not in zf.namelist():
            continue
        df = read(zf, name, cd).filter((pl.col('DT_REFER') == refer) & (pl.col('VERSAO') == versao))
        if df.height == 0:
            continue
        for c in ['COLUNA_DF', 'DT_INI_EXERC']:
            if c not in df.columns:
                df = df.with_columns(pl.lit(None, pl.String).alias(c))
        out.append(df.select(pl.lit(st).alias('quadro'), 'ORDEM_EXERC', 'DT_INI_EXERC', 'DT_FIM_EXERC', 'CD_CONTA', 'DS_CONTA',
                             'COLUNA_DF', 'VL_CONTA'))
    return pl.concat(out) if out else None


def v(df, quadro, conta, ordem=None, fim=None, coluna=None):
    x = df.filter((pl.col('quadro') == quadro) & (pl.col('CD_CONTA') == conta))
    if ordem:
        x = x.filter(pl.col('ORDEM_EXERC').str.contains('PEN') if ordem == 'PEN' else ~pl.col('ORDEM_EXERC').str.contains('PEN'))
    if fim:
        x = x.filter(pl.col('DT_FIM_EXERC') == fim)
    if coluna is not None:
        x = x.filter(pl.col('COLUNA_DF').str.contains(coluna))
    vals = sorted(set(x['VL_CONTA'].to_list()))
    return (Decimal(vals[0]) if len(vals) == 1 else None), x


def caso(c):
    cd, ano = c['cd'], c['ano']
    k, y, doc = c['dfp_atual']
    idx = index(k, y, cd)
    me = idx.filter(pl.col('ID_DOC') == doc).to_dicts()[0]
    cur = rows(k, y, cd, me['DT_REFER'], me['VERSAO'])
    k2, y2, doc2 = c['dfp_anterior']
    idx2 = index(k2, y2, cd)
    me2 = idx2.filter(pl.col('ID_DOC') == doc2).to_dicts()[0]
    prev = rows(k2, y2, cd, me2['DT_REFER'], me2['VERSAO'])
    fim = f'{ano}-12-31'
    fim_ant = f'{ano - 1}-12-31'
    res = {'empresa': c['empresa'], 'company_id': c['company_id'], 'formacao': c['formacao'],
           'documento': f"{doc} (DFP {me['DT_REFER']} v{me['VERSAO']}, recebido {me['DT_RECEB']})",
           'documento_anterior': f"{doc2} (DFP {me2['DT_REFER']} v{me2['VERSAO']}, recebido {me2['DT_RECEB']})"}
    pen = cur.filter(pl.col('ORDEM_EXERC').str.contains('PEN'))
    res['janelas_penultimo'] = pen.group_by('quadro', 'DT_INI_EXERC', 'DT_FIM_EXERC').agg(pl.len().alias('linhas')).sort('quadro').to_dicts()
    ult_prev = prev.filter(~pl.col('ORDEM_EXERC').str.contains('PEN'))
    res['janelas_ultimo_dfp_anterior'] = ult_prev.group_by('quadro', 'DT_INI_EXERC', 'DT_FIM_EXERC').agg(pl.len().alias('linhas')).sort('quadro').to_dicts()

    # T1: ITR do mesmo exercício
    ik, iy = c['itr_ano']
    iidx = index(ik, iy, cd).sort('DT_REFER')
    itr_rows = []
    trimestres = {}
    for r in iidx.to_dicts():
        d = rows(ik, iy, cd, r['DT_REFER'], r['VERSAO'])
        if d is None:
            continue
        dre = d.filter((pl.col('quadro') == 'DRE') & (pl.col('CD_CONTA').is_in(['3.01', '3.11'])) & ~pl.col('ORDEM_EXERC').str.contains('PEN'))
        for x in dre.to_dicts():
            itr_rows.append({'id_doc': r['ID_DOC'], 'dt_refer': r['DT_REFER'], 'versao': r['VERSAO'], 'recebido': r['DT_RECEB'],
                             'conta': x['CD_CONTA'], 'inicio': x['DT_INI_EXERC'], 'fim': x['DT_FIM_EXERC'], 'valor_mil': x['VL_CONTA']})
            if x['CD_CONTA'] == '3.01':
                trimestres[(x['DT_INI_EXERC'], x['DT_FIM_EXERC'])] = Decimal(x['VL_CONTA'])
    res['T1_itr_janelas'] = itr_rows
    res['T1_inicios_acumulados'] = sorted({r['inicio'] for r in itr_rows if r['inicio'] and r['inicio'].endswith('-01-01')})

    def bloco(df, label, ordem):
        o = {}
        o['receita_3.01'], _ = v(df, 'DRE', '3.01', ordem)
        o['lucro_3.11'], _ = v(df, 'DRE', '3.11', ordem)
        o['dfc_lucro_6.01.01.01'], _ = v(df, 'DFC_MI', '6.01.01.01', ordem)
        o['dfc_variacao_6.05'], _ = v(df, 'DFC_MI', '6.05', ordem)
        o['dfc_saldo_inicial_6.05.01'], _ = v(df, 'DFC_MI', '6.05.01', ordem)
        o['dfc_saldo_final_6.05.02'], _ = v(df, 'DFC_MI', '6.05.02', ordem)
        o['dmpl_saldo_inicial_5.01'], _ = v(df, 'DMPL', '5.01', ordem, coluna='Consolidado')
        o['dmpl_saldo_final_5.07'], _ = v(df, 'DMPL', '5.07', ordem, coluna='Consolidado')
        o['dre_inicio_declarado'] = sorted(set(df.filter((pl.col('quadro') == 'DRE') & (pl.col('ORDEM_EXERC').str.contains('PEN') if ordem == 'PEN' else ~pl.col('ORDEM_EXERC').str.contains('PEN')))['DT_INI_EXERC'].to_list()))
        return o
    a = bloco(cur, 'comparativo', 'PEN')
    b = bloco(prev, 'dfp_anterior', 'ULT')
    # Balanços: caixa e PL em 31/12 do ano anterior e do ano
    caixa_fim, _ = v(cur, 'BPA', '1.01.01', 'PEN', fim)
    aplic_fim, _ = v(cur, 'BPA', '1.01.02', 'PEN', fim)
    pl_fim, _ = v(cur, 'BPP', '2.03', 'PEN', fim)
    caixa_ini, _ = v(prev, 'BPA', '1.01.01', 'PEN', fim_ant)
    aplic_ini, _ = v(prev, 'BPA', '1.01.02', 'PEN', fim_ant)
    pl_ini, _ = v(prev, 'BPP', '2.03', 'PEN', fim_ant)
    res['balancos'] = {'caixa_1.01.01_' + fim_ant: caixa_ini, 'aplicacoes_1.01.02_' + fim_ant: aplic_ini,
                       'caixa_1.01.01_' + fim: caixa_fim, 'aplicacoes_1.01.02_' + fim: aplic_fim,
                       'PL_2.03_' + fim_ant: pl_ini, 'PL_2.03_' + fim: pl_fim}
    # A companhia pode definir o caixa da DFC como 1.01.01 ou 1.01.01 + 1.01.02 (aplicações de liquidez imediata)
    def caixa_dfc(dfc, caixa, aplic):
        if dfc is None:
            return None, None
        if dfc == caixa:
            return True, '1.01.01'
        if aplic is not None and dfc == caixa + aplic:
            return True, '1.01.01 + 1.01.02'
        return False, None
    res['comparativo_no_documento'] = a
    res['ultimo_no_documento_anterior'] = b
    testes = []
    def t(nome, ok, detalhe):
        testes.append({'teste': nome, 'resultado': bool(ok), 'detalhe': detalhe})
    t('T1 ITR do exercício começam em 01/01', res['T1_inicios_acumulados'] == [f'{ano}-01-01'],
      f"inícios acumulados nos ITR de {ano}: {res['T1_inicios_acumulados']}")
    ok_i, base_i = caixa_dfc(a['dfc_saldo_inicial_6.05.01'], caixa_ini, aplic_ini)
    ok_f, base_f = caixa_dfc(a['dfc_saldo_final_6.05.02'], caixa_fim, aplic_fim)
    t('T2a DFC saldo inicial = caixa do balanço em ' + fim_ant, ok_i,
      f"6.05.01 = {a['dfc_saldo_inicial_6.05.01']}; 1.01.01 em {fim_ant} = {caixa_ini}; 1.01.02 = {aplic_ini}; confere com {base_i}")
    t('T2b DFC saldo final = caixa do balanço em ' + fim, ok_f,
      f"6.05.02 = {a['dfc_saldo_final_6.05.02']}; 1.01.01 em {fim} = {caixa_fim}; 1.01.02 = {aplic_fim}; confere com {base_f}")
    t('T2c variação = final - inicial', a['dfc_variacao_6.05'] is not None and a['dfc_variacao_6.05'] == (a['dfc_saldo_final_6.05.02'] or 0) - (a['dfc_saldo_inicial_6.05.01'] or 0),
      f"6.05 = {a['dfc_variacao_6.05']}")
    t('T3 DFC lucro (6.01.01.01) = DRE 3.11 na mesma janela', a['dfc_lucro_6.01.01.01'] is not None and a['dfc_lucro_6.01.01.01'] == a['lucro_3.11'],
      f"6.01.01.01 = {a['dfc_lucro_6.01.01.01']}; 3.11 = {a['lucro_3.11']}")
    t('T4a DMPL saldo inicial = PL do balanço em ' + fim_ant, a['dmpl_saldo_inicial_5.01'] is not None and a['dmpl_saldo_inicial_5.01'] == pl_ini,
      f"5.01 = {a['dmpl_saldo_inicial_5.01']}; 2.03 em {fim_ant} = {pl_ini}")
    t('T4b DMPL saldo final = PL do balanço em ' + fim, a['dmpl_saldo_final_5.07'] is not None and a['dmpl_saldo_final_5.07'] == pl_fim,
      f"5.07 = {a['dmpl_saldo_final_5.07']}; 2.03 em {fim} = {pl_fim}")
    nove = trimestres.get((f'{ano}-01-01', f'{ano}-09-30'))
    q = {k: v_ for k, v_ in trimestres.items() if (int(k[1][5:7]) - int(k[0][5:7])) == 2}
    q4 = a['receita_3.01'] - nove if (a['receita_3.01'] is not None and nove is not None) else None
    res['T5'] = {'receita_comparativa': a['receita_3.01'], 'receita_9m_itr': nove, 'q4_implicito': q4,
                 'trimestres_itr_3_meses': {f'{k[0]}..{k[1]}': x for k, x in sorted(q.items())}}
    if q and q4 is not None:
        media = sum(q.values()) / len(q)
        t('T5 receita anual - 9M = trimestre de ordem de grandeza comparável', q4 > 0 and Decimal('0.4') < q4 / media < Decimal('2.5'),
          f"4º tri implícito = {q4}; média dos trimestres dos ITR = {media:.0f}; razão = {q4 / media:.3f}")
    t('T6 coluna ÚLTIMO da DFP anterior repete o mesmo valor (o erro de DT_INI está nas duas)',
      a['receita_3.01'] == b['receita_3.01'] and a['lucro_3.11'] == b['lucro_3.11'],
      f"comparativo: receita {a['receita_3.01']}, lucro {a['lucro_3.11']}, início declarado {a['dre_inicio_declarado']}; DFP anterior: receita {b['receita_3.01']}, lucro {b['lucro_3.11']}, início declarado {b['dre_inicio_declarado']}")
    res['testes'] = testes
    return res


def main():
    out = [caso(c) for c in CASOS]
    (OUT / 'aritmetica_comparativos.json').write_text(json.dumps(out, ensure_ascii=False, indent=1, default=str), encoding='utf8')
    linhas = []
    for r in out:
        for x in r['testes']:
            linhas.append({'empresa': r['empresa'], 'company_id': r['company_id'], 'documento': r['documento'], **x})
    pl.DataFrame(linhas).write_csv(OUT / 'testes_aritmeticos.csv')
    for r in out:
        print(r['empresa'], r['documento'])
        for x in r['testes']:
            print('  ', 'OK ' if x['resultado'] else 'FALHA', x['teste'], '|', x['detalhe'])


if __name__ == '__main__':
    main()
