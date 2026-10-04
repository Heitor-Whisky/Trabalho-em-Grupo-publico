"""E11 - universo: cadastro CVM datado, quase-aprovadas, Habitasul e linhagens.

Rode da raiz do projeto, depois de baixar.py ter gravado as fontes em fontes/:
    python data/audits/revisao_v11_20261004/evidencias/E11_universo_cadastro_hbts/analisar.py

Somente leitura fora desta pasta. Grava só aqui: tabelas CSV e _calculos.json.
Leituras pesadas: COTAHIST com pl.scan_parquet e filtro de ticker; arquivos ITR/DFP
lidos um a um, só as colunas de chave do DRE (mesmo método de
data/audits/revisao_exclusoes_v9_20261004/universo_inicial/auditar_historico_inicial.py).
"""
from pathlib import Path
from datetime import date, timedelta
import calendar as cal
import hashlib, json, zipfile
import pandas as pd
import polars as pl

PASTA = Path(__file__).resolve().parent
ROOT = PASTA.parents[4]
FONTES = PASTA / 'fontes'
CORTE = '2026-10-01'
JANELA = (2011, 2025)          # regra escrita do universo: anos de referência 2011-2025
COTAHIST = ROOT / 'data/research/cotahist_vista_v11_20261004/anos'
SITUACAO_486 = ROOT / 'data/audits/revisao_exclusoes_v9_20261004/situacao_486_empresas.csv'
CAD_ANTIGO = ROOT / 'data/raw/cvm/cad/cad_cia_aberta.csv'
MANIFEST_R3 = ROOT / 'data/research/round3/manifest.json'
saida = {}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def grava(df, nome):
    df.to_csv(PASTA / nome, index=False, encoding='utf-8-sig')
    saida.setdefault('tabelas', {})[nome] = {'linhas': int(len(df)), 'sha256': sha(PASTA / nome)}


def ler_cad(path):
    c = pd.read_csv(path, sep=';', encoding='latin1', dtype=str)
    c['codigo_cvm'] = c.CD_CVM.str.zfill(6)
    return c


# ---------------------------------------------------------------- (a) cadastro
def cadastro():
    arq = FONTES / 'cad_cia_aberta_20261004.csv'
    c = ler_cad(arq)
    linhas_brutas = len(c)
    exatas = c.duplicated(keep='first')
    c = c.loc[~exatas].copy()
    # Linhas múltiplas por código: no arquivo de 04/10/2026 elas diferem só em TP_MERC
    # (conferido abaixo). TP_MERC é agregado ("BOLSA | BALCÃO ..."); as demais colunas
    # têm de ser idênticas, senão o script para.
    multiplas = c.loc[c.codigo_cvm.duplicated(keep=False)].copy()
    chave = [k for k in c.columns if k not in ('TP_MERC', 'codigo_cvm')]
    conflito = multiplas.groupby('codigo_cvm')[chave].nunique(dropna=False).gt(1).any(axis=1)
    assert not conflito.any(), f'códigos com linhas divergentes além de TP_MERC: {conflito[conflito].index.tolist()}'
    tp = c.groupby('codigo_cvm').TP_MERC.agg(lambda x: ' | '.join(sorted(set(v for v in x if isinstance(v, str)))))
    c = c.drop_duplicates('codigo_cvm', keep='first').drop(columns='TP_MERC').merge(tp.rename('TP_MERC'), on='codigo_cvm')
    c['cadastro_origem'] = 'cad_cia_aberta'
    # Emissores estrangeiros (BDR) ficam no cadastro de companhias estrangeiras
    arq_e = FONTES / 'cad_cia_estrang_20261004.csv'
    e = pd.read_csv(arq_e, sep=';', encoding='latin1', dtype=str).rename(columns={'CNPJ': 'CNPJ_CIA'})
    e['codigo_cvm'] = e.CD_CVM.str.zfill(6)
    e['cadastro_origem'] = 'cad_cia_estrang'
    e = e.loc[~e.codigo_cvm.isin(c.codigo_cvm)]
    c = pd.concat([c, e], ignore_index=True)
    s = pd.read_csv(SITUACAO_486, dtype=str, encoding='utf-8-sig')
    s['codigo_cvm'] = s.codigo_cvm.str.zfill(6)
    cols = ['codigo_cvm', 'cadastro_origem', 'CNPJ_CIA', 'DENOM_SOCIAL', 'DENOM_COMERC', 'SIT', 'DT_INI_SIT', 'DT_REG', 'DT_CONST',
            'DT_CANCEL', 'MOTIVO_CANCEL', 'CATEG_REG', 'DT_INI_CATEG', 'SIT_EMISSOR', 'DT_INI_SIT_EMISSOR',
            'TP_MERC', 'SETOR_ATIV', 'CONTROLE_ACIONARIO']
    m = s[['company_id', 'codigo_cvm', 'selecionada_referencia', 'motivo_exclusao_referencia', 'situacao_atual',
           'observacoes_principal', 'tickers_observados']].merge(c[cols], on='codigo_cvm', how='left', indicator=True)
    m['no_cadastro'] = m._merge.eq('both')
    m = m.drop(columns='_merge')
    datas = ['DT_INI_SIT', 'DT_CANCEL', 'DT_INI_CATEG', 'DT_INI_SIT_EMISSOR']
    m['data_apos_corte'] = m[datas].apply(lambda r: ';'.join(f'{k}={v}' for k, v in r.items() if isinstance(v, str) and v > CORTE), axis=1)
    m['situacao_em_corte'] = m.apply(lambda r: ('CANCELADA' if isinstance(r.DT_CANCEL, str) and r.DT_CANCEL <= CORTE
                                               else ('ATIVO (cancelamento depois do corte)' if isinstance(r.DT_CANCEL, str) else r.SIT)), axis=1)
    reg = json.loads((PASTA / 'fontes.json').read_text(encoding='utf8'))
    m['fonte'] = m.cadastro_origem.map({'cad_cia_aberta': 'fontes/cad_cia_aberta_20261004.csv', 'cad_cia_estrang': 'fontes/cad_cia_estrang_20261004.csv'})
    m['fonte_sha256'] = m.fonte.map({'fontes/cad_cia_aberta_20261004.csv': sha(arq), 'fontes/cad_cia_estrang_20261004.csv': sha(arq_e)})
    m['consultado_em'] = m.fonte.map({x['arquivo']: x['consultado_em'] for x in reg})
    m['data_disponibilidade_fonte'] = m.fonte.map({x['arquivo']: x.get('http_last_modified') for x in reg})
    grava(m, 'cadastro_486_datado.csv')
    # Diferenças contra o retrato de 12/09/2026 (somente leitura)
    a = ler_cad(CAD_ANTIGO).drop_duplicates().sort_values(['codigo_cvm', 'DT_INI_SIT'], na_position='first').drop_duplicates('codigo_cvm', keep='last')
    comp = ['SIT', 'DT_INI_SIT', 'DT_CANCEL', 'MOTIVO_CANCEL', 'CATEG_REG', 'DT_INI_CATEG', 'SIT_EMISSOR', 'DT_INI_SIT_EMISSOR', 'DENOM_SOCIAL']
    d = m.loc[m.cadastro_origem.eq('cad_cia_aberta'), ['codigo_cvm'] + comp].merge(a[['codigo_cvm'] + comp], on='codigo_cvm', how='left', suffixes=('_20261004', '_20260912'))
    dif = []
    for _, r in d.iterrows():
        for k in comp:
            x, y = r[f'{k}_20261004'], r[f'{k}_20260912']
            if not (pd.isna(x) and pd.isna(y)) and x != y:
                dif.append({'codigo_cvm': r.codigo_cvm, 'campo': k, 'valor_20260912': y, 'valor_20261004': x})
    dif = pd.DataFrame(dif, columns=['codigo_cvm', 'campo', 'valor_20260912', 'valor_20261004'])
    grava(dif, 'cadastro_486_diferencas_20260912.csv')
    grava(multiplas[[k for k in cols if k in multiplas]], 'cadastro_codigos_com_linhas_multiplas.csv')
    saida['a_cadastro'] = {
        'arquivo': 'fontes/cad_cia_aberta_20261004.csv', 'sha256': sha(arq), 'linhas_brutas': linhas_brutas,
        'duplicatas_exatas_removidas': int(exatas.sum()),
        'codigos_unicos_cad_cia_aberta': int(c.loc[c.cadastro_origem.eq('cad_cia_aberta'), 'codigo_cvm'].nunique()),
        'codigos_com_duas_linhas_diferindo_so_em_TP_MERC': int(multiplas.codigo_cvm.nunique()),
        'das_486_com_duas_linhas_TP_MERC': int(m.codigo_cvm.isin(multiplas.codigo_cvm).sum()),
        'arquivo_estrangeiras': 'fontes/cad_cia_estrang_20261004.csv', 'sha256_estrangeiras': sha(arq_e),
        'origem_cadastro': m.cadastro_origem.value_counts(dropna=False).to_dict(),
        'empresas_486': int(len(m)), 'encontradas_no_cadastro': int(m.no_cadastro.sum()),
        'nao_encontradas': m.loc[~m.no_cadastro, 'codigo_cvm'].tolist(),
        'SIT': m.SIT.value_counts(dropna=False).to_dict(),
        'MOTIVO_CANCEL': m.MOTIVO_CANCEL.value_counts(dropna=False).to_dict(),
        'CATEG_REG': m.CATEG_REG.value_counts(dropna=False).to_dict(),
        'canceladas_ate_o_corte': int((m.DT_CANCEL.notna() & (m.DT_CANCEL <= CORTE)).sum()),
        'canceladas_depois_do_corte': m.loc[m.DT_CANCEL.notna() & (m.DT_CANCEL > CORTE), 'codigo_cvm'].tolist(),
        'linhas_com_data_apos_corte': m.loc[m.data_apos_corte.ne(''), ['codigo_cvm', 'data_apos_corte']].to_dict('records'),
        'diferencas_contra_20260912': int(len(dif)), 'empresas_com_diferenca': int(dif.codigo_cvm.nunique()) if len(dif) else 0,
        'cadastro_20260912_sha256': sha(CAD_ANTIGO),
    }
    return m


# ------------------------------------------------------ (b) quase-aprovadas
CODIGOS_B = {'026085': 'Brisanet Participações', '027693': 'Brisanet Serviços de Telecomunicações',
             '024384': 'Notre Dame Intermédica', '024392': 'Hapvida', '027057': 'Vitru Educação'}


def historico():
    man = json.loads(MANIFEST_R3.read_text(encoding='utf8'))
    cad = ler_cad(FONTES / 'cad_cia_aberta_20261004.csv').drop_duplicates('codigo_cvm')
    cnpj = {k: cad.loc[cad.codigo_cvm == k, 'CNPJ_CIA'].iloc[0].replace('.', '').replace('/', '').replace('-', '') for k in CODIGOS_B}
    docs, dre, fontes = [], [], []
    for kind in ['itr', 'dfp']:
        for ano in range(JANELA[0], JANELA[1] + 1):
            e = man['files'][f'{kind}_{ano}']
            p = Path(e['path'])
            dig = sha(p)
            assert dig == e['sha256'], (kind, ano)
            fontes.append({'arquivo': f'{kind}_{ano}', 'url': e['url'], 'sha256': dig})
            with zipfile.ZipFile(p) as z:
                d = pd.read_csv(z.open(f'{kind}_cia_aberta_{ano}.csv'), sep=';', encoding='latin1', dtype=str)
                d['codigo_cvm'] = d.CD_CVM.str.zfill(6)
                d = d.loc[d.codigo_cvm.isin(CODIGOS_B)].copy()
                d['kind'] = kind
                docs.append(d)
                for n in z.namelist():
                    if '_DRE_' not in n:
                        continue
                    a = pd.read_csv(z.open(n), sep=';', encoding='latin1', dtype=str,
                                    usecols=['CNPJ_CIA', 'CD_CVM', 'DT_REFER', 'ORDEM_EXERC', 'CD_CONTA', 'DS_CONTA', 'VL_CONTA', 'DT_INI_EXERC', 'DT_FIM_EXERC'])
                    a['codigo_cvm'] = a.CD_CVM.str.zfill(6)
                    a = a.loc[a.codigo_cvm.isin(CODIGOS_B)].copy()
                    a['kind'] = kind
                    a['arquivo'] = n
                    dre.append(a)
    docs = pd.concat(docs, ignore_index=True)
    dre = pd.concat(dre, ignore_index=True)
    dre['cnpj_ok'] = dre.CNPJ_CIA.str.replace(r'\D', '', regex=True).eq(dre.codigo_cvm.map(cnpj))
    dre['ano_ref'] = dre.DT_REFER.str[:4].astype(int)
    orig = dre.loc[dre.ORDEM_EXERC.eq('ÚLTIMO') & dre.cnpj_ok & dre.ano_ref.between(*JANELA)]
    anos = orig.groupby(['codigo_cvm', 'kind']).ano_ref.agg(lambda x: sorted(set(x))).unstack()
    docs_t = docs[['codigo_cvm', 'kind', 'DENOM_CIA', 'CNPJ_CIA', 'DT_REFER', 'VERSAO', 'ID_DOC', 'DT_RECEB']].sort_values(['codigo_cvm', 'kind', 'DT_REFER', 'VERSAO'])
    grava(docs_t, 'quase_aprovadas_documentos_cvm.csv')

    def a(cod, kind):
        v = anos.loc[cod, kind] if cod in anos.index and isinstance(anos.loc[cod, kind], list) else []
        return [y for y in v if JANELA[0] <= y <= JANELA[1]]

    linhas = []
    casos = {
        'Brisanet': {'proprio': '026085', 'sucessao': ['027693'],
                     'sucessao_documentada': True,
                     'tipo': 'incorporação reversa da holding pela subsidiária integral (1:1), troca de registro e de ticker BRIT3 -> BRST3'},
        'Notre Dame Intermédica': {'proprio': '024384', 'sucessao': [], 'sucessao_documentada': False,
                                   'tipo': 'incorporação de ações pela Hapvida (emissora distinta, já na base com histórico próprio); registro cancelado em 2022-03-18'},
        'Vitru': {'proprio': '027057', 'sucessao': [], 'sucessao_documentada': False,
                  'tipo': 'incorporação reversa da Vitru Limited (Nasdaq, sem registro na CVM): não há ITR/DFP de antecessora na CVM'},
    }
    for nome, k in casos.items():
        itr = set(a(k['proprio'], 'itr'))
        dfp = set(a(k['proprio'], 'dfp'))
        itr_s, dfp_s = set(itr), set(dfp)
        for s in k['sucessao']:
            itr_s |= set(a(s, 'itr'))
            dfp_s |= set(a(s, 'dfp'))
        linhas.append({'empresa': nome, 'codigo_cvm': k['proprio'], 'codigos_sucessao': ','.join(k['sucessao']),
                       'itr_anos_proprio': sorted(itr), 'dfp_anos_proprio': sorted(dfp),
                       'itr_anos_com_sucessao': sorted(itr_s), 'dfp_anos_com_sucessao': sorted(dfp_s),
                       'n_itr': len(itr_s), 'n_dfp': len(dfp_s),
                       'passa_regra_5_5_2011_2025': len(itr_s) >= 5 and len(dfp_s) >= 5,
                       'sucessao_documentada': k['sucessao_documentada'], 'tipo_evento': k['tipo'],
                       'itr_2026_ou_dfp_2010_usados': False})
    hist = pd.DataFrame(linhas)
    hist['hapvida_itr_anos'] = [a('024392', 'itr')] * len(hist)
    hist['hapvida_dfp_anos'] = [a('024392', 'dfp')] * len(hist)
    grava(hist, 'quase_aprovadas_historico.csv')

    # Evidência mecânica de mesmo negócio (Brisanet): consolidado dos dois códigos nos períodos em comum
    br = dre.loc[dre.codigo_cvm.isin(['026085', '027693']) & dre.ORDEM_EXERC.eq('ÚLTIMO') & dre.CD_CONTA.isin(['3.01', '3.05', '3.09', '3.11'])
                 & dre.arquivo.str.contains('_con_')].copy()
    br['periodo'] = br.DT_INI_EXERC + '..' + br.DT_FIM_EXERC
    br['VL'] = br.VL_CONTA.astype(float)
    pv = br.pivot_table(index=['kind', 'DT_REFER', 'periodo', 'CD_CONTA'], columns='codigo_cvm', values='VL', aggfunc='last').reset_index()
    pv = pv.dropna(subset=['026085', '027693'])
    pv['dif_abs'] = pv['027693'] - pv['026085']
    pv['dif_rel'] = pv.dif_abs / pv['026085'].abs()
    pv['conta'] = pv.CD_CONTA.map({'3.01': 'Receita líquida', '3.05': 'EBIT', '3.09': 'Lucro das operações continuadas', '3.11': 'Lucro líquido consolidado'})
    grava(pv, 'brisanet_comparacao_dre_consolidado.csv')
    saida['b_quase_aprovadas'] = {'historico': hist.to_dict('records'), 'fontes_cvm': fontes,
                                  'brisanet_receita_max_dif_rel': float(pv.loc[pv.CD_CONTA == '3.01', 'dif_rel'].abs().max()),
                                  'brisanet_lucro_max_dif_rel': float(pv.loc[pv.CD_CONTA == '3.11', 'dif_rel'].abs().max())}
    return hist


# --------------------------------------------------------- COTAHIST (c, d)
def cotahist(tickers):
    return (pl.scan_parquet(str(COTAHIST / 'COTAHIST_VISTA_*.parquet'))
            .filter(pl.col('ticker').is_in(tickers))
            .select('date', 'bdi_code', 'ticker', 'isin', 'short_name', 'share_spec', 'open', 'close_raw', 'close_per_unit',
                    'quote_factor', 'quantity', 'trades_count', 'volume', 'dist_number', 'source_file')
            .collect())


def calendario():
    lf = pl.scan_parquet(str(COTAHIST / 'COTAHIST_VISTA_*.parquet'))
    d = (lf.filter(pl.col('quantity') > 0).group_by('date').agg(pl.col('ticker').n_unique().alias('papeis'))
         .collect().with_columns(pl.col('date').str.to_date()).sort('date'))
    todas = lf.select(pl.col('date').unique()).collect().height
    return d, todas


def habitasul(cal_df):
    todos = (pl.scan_parquet(str(COTAHIST / 'COTAHIST_VISTA_*.parquet'))
             .filter(pl.col('ticker').str.starts_with('HBTS') | pl.col('isin').str.starts_with('BRHBTS'))
             .group_by('ticker', 'isin', 'bdi_code', 'share_spec').agg(pl.len().alias('linhas'), pl.col('date').min().alias('primeira'), pl.col('date').max().alias('ultima'))
             .collect().sort('ticker', 'primeira'))
    grava(todos.to_pandas(), 'habitasul_classes_cotahist.csv')
    q = cotahist(todos['ticker'].unique().to_list()).with_columns(pl.col('date').str.to_date())
    neg = q.filter(pl.col('quantity') > 0).group_by('ticker', 'date').agg(pl.col('quantity').sum(), pl.col('trades_count').sum())
    sess = cal_df.filter(pl.col('papeis') >= 20).select('date')
    linhas = []
    for t in sorted(neg['ticker'].unique().to_list()):
        for ano in range(2011, 2026):
            den = sess.filter(pl.col('date').dt.year() == ano).height
            num = neg.filter((pl.col('ticker') == t) & (pl.col('date').dt.year() == ano)).height
            linhas.append({'ticker': t, 'ano': ano, 'pregoes_com_negocio': num, 'pregoes_do_ano': den,
                           'presenca': round(num / den, 4) if den else None, 'passa_95': bool(den and num / den >= 0.95)})
    anual = pd.DataFrame(linhas)
    grava(anual, 'habitasul_presenca_anual.csv')
    # Janela do filtro real (formation_panel.yahoo_liquidity): de year_before(d) a d-1, por data de
    # formação da configuração v9 (formation_start 2011-06-30 a formation_end 2026-06-30)
    datas = []
    d = date(2011, 6, 30)
    while d <= date(2026, 6, 30):
        datas.append(d)
        m = d.month + 3
        y = d.year + (m - 1) // 12
        m = (m - 1) % 12 + 1
        d = date(y, m, cal.monthrange(y, m)[1])
    jan = []
    for t in sorted(neg['ticker'].unique().to_list()):
        nt = neg.filter(pl.col('ticker') == t).select('date')
        for f in datas:
            ini = f.replace(year=f.year - 1, day=min(f.day, cal.monthrange(f.year - 1, f.month)[1]))
            fim = f - timedelta(days=1)
            den = sess.filter(pl.col('date').is_between(ini, fim)).height
            num = nt.filter(pl.col('date').is_between(ini, fim)).height
            jan.append({'ticker': t, 'data_formacao': f.isoformat(), 'janela_inicio': ini.isoformat(), 'janela_fim': fim.isoformat(),
                        'pregoes_esperados': den, 'pregoes_com_negocio': num, 'presenca': round(num / den, 4) if den else None,
                        'passa_95': bool(den and num / den >= 0.95), 'janela_usa_2026': fim.year >= 2026})
    jan = pd.DataFrame(jan)
    grava(jan, 'habitasul_presenca_janela_formacao.csv')
    h5 = anual[anual.ticker == 'HBTS5']
    saida['c_habitasul'] = {
        'classes_na_cotahist_vista': todos.to_dicts(),
        'presenca_anual_HBTS5': h5[['ano', 'pregoes_com_negocio', 'pregoes_do_ano', 'presenca']].to_dict('records'),
        'media_2011_2025': round(float(h5.presenca.mean()), 4),
        'media_2012_2022': round(float(h5[h5.ano.between(2012, 2022)].presenca.mean()), 4),
        'max_anual': h5.loc[h5.presenca.idxmax(), ['ano', 'presenca']].to_dict(),
        'anos_que_passam_95': h5.loc[h5.passa_95, 'ano'].tolist(),
        'janela_formacao_max': jan.loc[jan.presenca.idxmax(), ['data_formacao', 'presenca']].to_dict(),
        'janelas_que_passam_95': int(jan.passa_95.sum()), 'janelas': int(len(jan)),
    }


LINHAGENS = [
    {'linhagem': 'Livetech/WDC Networks', 'codigo_cvm': '025895', 'antigo': 'LVTC3', 'novo': 'WDCN3', 'evento': 'troca de código', 'doc': 'fontes/livetech_fr_20250918_ticker_wdcn3.pdf', 'data_doc': '2025-09-18'},
    {'linhagem': 'Omega Energia/Serena Energia', 'codigo_cvm': '026441', 'antigo': 'MEGA3', 'novo': 'SRNA3', 'evento': 'troca de código (mudança de denominação)', 'doc': 'fontes/serena_ata_age_20231201_denominacao.pdf', 'data_doc': '2023-12-01'},
    {'linhagem': 'TC S.A./Economatica S.A.', 'codigo_cvm': '026077', 'antigo': 'TRAD3', 'novo': 'ECOM3', 'evento': 'troca de código (mudança de denominação)', 'doc': 'fontes/tc_fr_20260629_ticker_ecom3.pdf', 'data_doc': '2026-06-29'},
    {'linhagem': 'Brisanet Participações/Brisanet Serviços', 'codigo_cvm': '026085->027693', 'antigo': 'BRIT3', 'novo': 'BRST3', 'evento': 'incorporação reversa 1:1 (emissor novo)', 'doc': 'fontes/brisanet_fr_20241119_reorganizacao_026085.pdf', 'data_doc': '2024-11-19'},
]


def linhagens(cal_df):
    tks = sorted({x['antigo'] for x in LINHAGENS} | {x['novo'] for x in LINHAGENS} | {'GNDI3', 'VTRU3'})
    q = cotahist(tks)
    resumo = (q.group_by('ticker', 'isin', 'bdi_code', 'short_name').agg(pl.col('date').min().alias('primeiro_pregao'), pl.col('date').max().alias('ultimo_pregao'),
                                                                      pl.len().alias('linhas'), (pl.col('quantity') > 0).sum().alias('dias_com_negocio'))
              .sort('ticker', 'primeiro_pregao'))
    grava(resumo.to_pandas(), 'linhagens_tickers_cotahist.csv')
    dias = cal_df.filter(pl.col('papeis') >= 20)['date'].to_list()
    idx = {d.isoformat(): i for i, d in enumerate(dias)}
    out = []
    for L in LINHAGENS:
        a = q.filter((pl.col('ticker') == L['antigo']) & (pl.col('quantity') > 0) & pl.col('bdi_code').eq('02')).sort('date')
        b = q.filter((pl.col('ticker') == L['novo']) & (pl.col('quantity') > 0) & pl.col('bdi_code').eq('02')).sort('date')
        ua, pb = a.row(-1, named=True), b.row(0, named=True)
        # existe sobreposição de datas entre os dois códigos?
        sobre = a.join(b.select('date'), on='date', how='inner').height
        out.append({**{k: L[k] for k in ['linhagem', 'codigo_cvm', 'antigo', 'novo', 'evento', 'doc', 'data_doc']},
                    'isin_antigo': ua['isin'], 'isin_novo': pb['isin'], 'mesmo_isin': ua['isin'] == pb['isin'],
                    'raiz_emissor_isin_antigo': ua['isin'][2:6], 'raiz_emissor_isin_novo': pb['isin'][2:6],
                    'nome_pregao_antigo_ultimo': ua['short_name'], 'nome_pregao_novo_primeiro': pb['short_name'],
                    'ultimo_pregao_antigo': ua['date'], 'primeiro_pregao_novo': pb['date'],
                    'pregoes_entre': idx[pb['date']] - idx[ua['date']] - 1, 'pregao_seguinte': idx[pb['date']] - idx[ua['date']] == 1,
                    'datas_sobrepostas': sobre,
                    'fechamento_ultimo_antigo': ua['close_raw'], 'abertura_primeiro_novo': pb['open'], 'fechamento_primeiro_novo': pb['close_raw'],
                    'var_abertura_vs_ultimo_fech': round(pb['open'] / ua['close_raw'] - 1, 4),
                    'var_fech_vs_ultimo_fech': round(pb['close_raw'] / ua['close_raw'] - 1, 4),
                    'quote_factor_antigo': ua['quote_factor'], 'quote_factor_novo': pb['quote_factor'],
                    'quantidade_ultimo_antigo': ua['quantity'], 'quantidade_primeiro_novo': pb['quantity'],
                    'fonte_antigo': ua['source_file'], 'fonte_novo': pb['source_file']})
    lin = pd.DataFrame(out)
    grava(lin, 'linhagens_troca_codigo.csv')
    # Fins de série sem herdeiro no mesmo emissor (SRNA3, GNDI3) e a vizinhança das trocas
    viz = []
    for L in LINHAGENS:
        for t in [L['antigo'], L['novo']]:
            x = q.filter(pl.col('ticker') == t).sort('date')
            ref = lin.loc[lin.antigo.eq(L['antigo'])].iloc[0]
            alvo = ref.ultimo_pregao_antigo if t == L['antigo'] else ref.primeiro_pregao_novo
            pos = x['date'].to_list().index(alvo)
            viz.append(x.slice(max(pos - 3, 0), 7).with_columns(pl.lit(L['linhagem']).alias('linhagem')).to_pandas())
    grava(pd.concat(viz, ignore_index=True), 'linhagens_vizinhanca_precos.csv')
    fim = []
    for t, cod, doc in [('SRNA3', '026441', 'fontes/serena_fr_20251113_conversao_registro.pdf'), ('GNDI3', '024384', 'fontes/ndi_fr_20220211_consumacao_hapvida.pdf'),
                        ('ECOM3', '026077', 'fontes/tc_fr_20260629_ticker_ecom3.pdf'), ('WDCN3', '025895', 'fontes/livetech_fr_20250918_ticker_wdcn3.pdf')]:
        x = q.filter((pl.col('ticker') == t) & (pl.col('quantity') > 0)).sort('date')
        u = x.row(-1, named=True)
        herdeiro = (pl.scan_parquet(str(COTAHIST / 'COTAHIST_VISTA_*.parquet')).filter((pl.col('isin') == u['isin']) & (pl.col('ticker') != t))
                    .select('ticker').unique().collect()['ticker'].to_list())
        fim.append({'ticker': t, 'codigo_cvm': cod, 'isin': u['isin'], 'ultimo_pregao': u['date'], 'fechamento': u['close_raw'],
                    'ultimo_pregao_e_fim_da_cotahist': u['date'] >= CORTE, 'outro_ticker_com_mesmo_isin': ';'.join(herdeiro), 'documento': doc})
    grava(pd.DataFrame(fim), 'linhagens_fim_de_serie.csv')
    saida['d_linhagens'] = lin.to_dict('records')


PROTOCOLOS_IPE = {
    '026085IPE290720240104550211-86': 'brisanet_fr_20240729_protocolo_incorporacao.pdf',
    '026085IPE130920240104554813-51': 'brisanet_cm_20240913_aprovacao_age.pdf',
    '026085IPE130920240104554812-12': 'brisanet_ata_age_20240913.pdf',
    '026085IPE191120240104561512-22': 'brisanet_fr_20241119_reorganizacao_026085.pdf',
    '027693IPE191120240104561511-97': 'brisanet_fr_20241119_reorganizacao_027693.pdf',
    '024384IPE110220220104460312-08': 'ndi_fr_20220211_consumacao_hapvida.pdf',
    '024384IPE180320220104463811-74': 'ndi_fr_20220318_cancelamento_registro.pdf',
    '027057IPE050920230104517410-91': 'vitru_fr_20230905_reorganizacao.pdf',
    '027057IPE070620240104545011-51': 'vitru_fr_20240607_conclusao_incorporacao.pdf',
    '025895IPE180920250188206589-32': 'livetech_fr_20250918_ticker_wdcn3.pdf',
    '026441IPE011220230104526110-99': 'serena_cm_20231201_ticker_srna3_FALHA.html',
    '026441IPE011220230104526107-61': 'serena_ata_age_20231201_denominacao.pdf',
    '026441IPE041120250165367657-90': 'serena_fr_20251105_resultado_leilao_opa.pdf',
    '026441IPE131120250125394021-50': 'serena_fr_20251113_conversao_registro.pdf',
    '026441IPE041220250183822712-08': 'serena_fr_20251204_resgate_compulsorio.pdf',
    '026077IPE250620260175590665-33': 'tc_cm_20260625_denominacao.pdf',
    '026077IPE290620260186989701-92': 'tc_fr_20260629_ticker_ecom3.pdf',
}


def ipe():
    fr = []
    for f in sorted(FONTES.glob('ipe_cia_aberta_*.zip')):
        with zipfile.ZipFile(f) as z:
            n = z.namelist()[0]
            d = pd.read_csv(z.open(n), sep=';', encoding='latin1', dtype=str)
            d['arquivo_ipe'] = f'fontes/{f.name}'
            fr.append(d)
    d = pd.concat(fr, ignore_index=True)
    sel = d.loc[d.Protocolo_Entrega.isin(PROTOCOLOS_IPE) | d.Link_Download.str.contains('numProtocolo=1168141&', regex=False, na=False)].copy()
    sel['arquivo_baixado'] = sel.Protocolo_Entrega.map(PROTOCOLOS_IPE)
    sel.loc[sel.Link_Download.str.contains('numProtocolo=1168141&', regex=False, na=False), 'arquivo_baixado'] = 'serena_ata_age_20231201_denominacao.pdf'
    sel = sel.loc[~(sel.Categoria.str.startswith('Política', na=False))]
    reg = {x['arquivo']: x for x in json.loads((PASTA / 'fontes.json').read_text(encoding='utf8'))}
    sel['sha256_arquivo'] = sel.arquivo_baixado.map(lambda a: reg.get(f'fontes/{a}', {}).get('sha256'))
    sel['status_download'] = sel.arquivo_baixado.map(lambda a: reg.get(f'fontes/{a}', {}).get('status', 'ok'))
    grava(sel.sort_values(['Codigo_CVM', 'Data_Entrega']), 'ipe_eventos_relevantes.csv')
    saida['ipe'] = {'linhas_ipe_2021_2026': int(len(d)), 'eventos_selecionados': int(len(sel))}


def main():
    ipe()
    cal_df, todas = calendario()
    saida['calendario'] = {'datas_cotahist_2010_2026': todas, 'datas_com_20_ou_mais_papeis': int(cal_df.filter(pl.col('papeis') >= 20).height),
                           'min_papeis_por_dia': int(cal_df['papeis'].min())}
    cadastro()
    historico()
    habitasul(cal_df)
    linhagens(cal_df)
    (PASTA / '_calculos.json').write_text(json.dumps(saida, ensure_ascii=False, indent=2, default=str), encoding='utf8')
    print(json.dumps({k: v for k, v in saida.items() if k != 'tabelas'}, ensure_ascii=False, indent=1, default=str)[:12000])


if __name__ == '__main__':
    main()
