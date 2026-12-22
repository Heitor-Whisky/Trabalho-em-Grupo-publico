"""E5ag: leitura da saída ff3_pacote_v2_25_e5af (itens A a F), sem rodada.
Uso: e5ag_ler.py <pacote> <saida>"""
import sys, os
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(120); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(300); pl.Config.set_fmt_str_lengths(40)
c = pl.col
PB, OUT = sys.argv[1:3]
os.makedirs(OUT, exist_ok=True)
r = lambda n: pl.read_parquet(f'{PB}/dados/{n}.parquet')
CD, EM, TE, FL, EV = r('capitalizacao_documental'), r('acoes_docs_emitidas'), r('acoes_docs_tesouraria'), r('acoes_docs_fluxos'), r('eventos_ledger')
print('tipos de data:', EM.schema['data_ref'], EM.schema['data_ref_efetiva'], EM.schema['data_pub'], CD.schema['d'], CD.schema['ref_ON'] if 'ref_ON' in CD.columns else '-')
EM = EM.with_columns(c('doc_id').cast(pl.Utf8), c('data_ref_efetiva').fill_null(c('data_ref')).cast(pl.Date).alias('base'), c('data_pub').cast(pl.Date), c('data_ref').cast(pl.Date))
# um registro por documento e espécie: a última versão
EMd = EM.sort('versao').group_by('company_id', 'especie', 'doc_id').agg(pl.all().last())
EV = EV.select('company_id', c('especie').alias('esp_ev'), c('data_ex').cast(pl.Date), 'razao', 'label').filter(c('razao').is_not_null())
ESP = ('ON', 'PN')

def fator(df, lo, hi, nome):
    """produto das razões dos eventos da espécie com data_ex em (lo, hi] (hi > lo) ou o inverso (hi < lo)."""
    k = df.select('company_id', 'especie', lo, hi).unique().with_row_index('_i')
    e = k.join(EV, on='company_id').filter(c('esp_ev').is_null() | (c('esp_ev') == c('especie')))
    a = e.filter((c('data_ex') > c(lo)) & (c('data_ex') <= c(hi))).group_by('_i').agg(c('razao').product().alias('_f1'), c('label').str.join(';').alias(nome + '_eventos'))
    b = e.filter((c('data_ex') > c(hi)) & (c('data_ex') <= c(lo))).group_by('_i').agg((1 / c('razao')).product().alias('_f2'))
    k = k.join(a, on='_i', how='left').join(b, on='_i', how='left').with_columns((c('_f1').fill_null(1.0) * c('_f2').fill_null(1.0)).alias(nome)).drop('_i', '_f1', '_f2')
    return df.join(k, on=['company_id', 'especie', lo, hi], how='left', nulls_equal=True)

# ---------- linhas × espécie da e5af
L = []
for e in ESP:
    cols = {f'doc_{e}': 'doc', f'tipo_doc_{e}': 'tipo_doc', f'versao_{e}': 'versao', f'ref_{e}': 'ref', f'ref_efetiva_{e}': 'ref_efetiva', f'pub_{e}': 'pub',
            f'emitidas_{e}': 'emitidas', f'tes_{e}': 'tes', f'circ_{e}': 'circ', f'me_{e}': 'me', f'estado_{e}': 'estado', f'tes_doc_{e}': 'tes_doc', f'tes_pub_{e}': 'tes_pub'}
    cols = {k: v for k, v in cols.items() if k in CD.columns}
    L.append(CD.select('company_id', 'ano_mes', 'finalidade', c('d').cast(pl.Date), c('a').cast(pl.Date), pl.lit(e).alias('especie'), *[c(k).alias(v) for k, v in cols.items()]))
X = pl.concat(L, how='diagonal_relaxed').filter(c('emitidas').is_not_null()).with_columns(c('doc').cast(pl.Utf8), c('tes_doc').cast(pl.Utf8))
print('linhas×espécie com emitidas:', X.height)
# vizinhos ITR/DFP e FRE antes e depois de d (sem o documento usado, não descartados), levados à base de d
V = EMd.filter(~c('descartado_por_inconsistencia').fill_null(False)).select('company_id', 'especie', c('doc_id').alias('v_doc'), c('tipo_doc').alias('v_tipo'), c('base').alias('v_base'),
                                                                             c('data_pub').alias('v_pub'), c('emitidas').alias('v_em'))
X = X.with_row_index('li')
V = V.with_columns(grupo=pl.when(c('v_tipo').str.contains('FRE')).then(pl.lit('fre')).otherwise(pl.lit('itr'))).sort('company_id', 'especie', 'grupo', 'v_base', 'v_pub')
VC = ['v_doc', 'v_tipo', 'v_base', 'v_pub', 'v_em']
V = V.with_columns(*[c(k).shift(1).over('company_id', 'especie', 'grupo').alias('p_' + k) for k in VC], *[c(k).shift(-1).over('company_id', 'especie', 'grupo').alias('n_' + k) for k in VC])
partes = []
for g in ('itr', 'fre'):
    vg = V.filter(c('grupo') == g).sort('v_base')
    base = X.select('li', 'company_id', 'especie', 'd', 'doc').sort('d')
    a_ = base.join_asof(vg, left_on='d', right_on='v_base', by=['company_id', 'especie'], strategy='backward')
    a_ = a_.with_columns(*[pl.when(c('v_doc') == c('doc')).then(c('p_' + k)).otherwise(c(k)).alias(k) for k in VC])
    s_ = base.with_columns((c('d') + pl.duration(days=1)).alias('d1')).sort('d1').join_asof(vg, left_on='d1', right_on='v_base', by=['company_id', 'especie'], strategy='forward')
    s_ = s_.with_columns(*[pl.when(c('v_doc') == c('doc')).then(c('n_' + k)).otherwise(c(k)).alias(k) for k in VC])
    for lado, df in (('ant', a_), ('seg', s_)):
        df = df.select('li', 'company_id', 'especie', 'd', *VC).filter(c('v_doc').is_not_null())
        df = fator(df.with_columns(c('v_base').alias('lo'), c('d').alias('hi')), 'lo', 'hi', 'f')
        partes.append(df.select('li', c('v_doc').alias(f'v_doc_{g}_{lado}'), c('v_base').alias(f'v_base_{g}_{lado}'), c('v_pub').alias(f'v_pub_{g}_{lado}'),
                                (c('v_em') * c('f')).alias(f'v_em_d_{g}_{lado}')))
W = partes[0]
for p in partes[1:]:
    W = W.join(p, on='li', how='full', coalesce=True)
X = X.join(W, on='li', how='left')
for k in ('itr_ant', 'itr_seg', 'fre_ant', 'fre_seg'):
    if f'v_em_d_{k}' not in X.columns:
        X = X.with_columns(pl.lit(None, pl.Float64).alias(f'v_em_d_{k}'), pl.lit(None, pl.Utf8).alias(f'v_doc_{k}'))
X = X.with_columns(r_itr_ant=c('emitidas') / c('v_em_d_itr_ant'), r_itr_seg=c('emitidas') / c('v_em_d_itr_seg'),
                   viz_concordam=((c('v_em_d_itr_ant') / c('v_em_d_itr_seg') - 1).abs() <= 0.02))
X = X.with_columns(fora_dos_vizinhos=c('viz_concordam') & ((c('r_itr_ant') - 1).abs() > 0.02) & ((c('r_itr_seg') - 1).abs() > 0.02))
# salto de mais de 20% que volta, na sequência de linhas da mesma finalidade
X = X.sort('company_id', 'especie', 'finalidade', 'ano_mes').with_columns(
    em_ant=c('emitidas').shift(1).over('company_id', 'especie', 'finalidade'), em_seg=c('emitidas').shift(-1).over('company_id', 'especie', 'finalidade'))
X = X.with_columns(salto_que_volta=((c('emitidas') / c('em_ant') - 1).abs() > 0.2) & ((c('em_seg') / c('em_ant') - 1).abs() <= 0.02))
# documento já entregue em a, de base até d, que confere com os vizinhos (o valor certo)
alvo = X.filter(c('fora_dos_vizinhos') | c('salto_que_volta')).select('li', 'company_id', 'especie', 'd', 'a', 'doc', c('v_em_d_itr_ant').alias('certo'))
pr = alvo.join(V, on=['company_id', 'especie']).filter((c('v_doc') != c('doc')) & (c('v_pub') <= c('a')) & (c('v_base') <= c('d')))
pr = fator(pr.with_columns(c('v_base').alias('lo'), c('d').alias('hi')), 'lo', 'hi', 'f').with_columns(v_em_d=c('v_em') * c('f'))
pr = pr.filter(((c('v_em_d') / c('certo')) - 1).abs() <= 0.02).sort('v_base', 'v_pub').group_by('li').agg(
    c('v_doc').last().alias('prova_doc'), c('v_tipo').last().alias('prova_tipo'), c('v_base').last().alias('prova_base'), c('v_pub').last().alias('prova_entrega'), c('v_em_d').last().alias('prova_q'))
X = X.join(pr, on='li', how='left')
COLA = ['company_id', 'especie', 'finalidade', 'ano_mes', 'd', 'a', 'doc', 'tipo_doc', 'versao', 'ref', 'pub', 'emitidas', 'me', 'v_doc_itr_ant', 'v_em_d_itr_ant', 'v_doc_itr_seg', 'v_em_d_itr_seg',
        'v_doc_fre_ant', 'v_em_d_fre_ant', 'v_doc_fre_seg', 'v_em_d_fre_seg', 'r_itr_ant', 'r_itr_seg', 'em_ant', 'em_seg', 'fora_dos_vizinhos', 'salto_que_volta',
        'prova_doc', 'prova_tipo', 'prova_base', 'prova_entrega', 'prova_q']
X.select([k for k in COLA if k in X.columns]).write_parquet(OUT + '/e5ag_linhas.parquet')

# ---------- A
print('\n######## A. versões do RAD sem balanço que decida')
CA = ['BR_CVM_020060', 'BR_CVM_013854', 'BR_CVM_021636', 'BR_CVM_020028', 'BR_CVM_011320', 'BR_CVM_025399', 'BR_CVM_013765']
A = X.filter(c('company_id').is_in(CA) & (c('fora_dos_vizinhos') | c('salto_que_volta')))
A = A.filter((c('company_id') != 'BR_CVM_013765') | c('ano_mes').is_between(pl.lit('2010-08'), pl.lit('2010-10')))
A.select([k for k in COLA if k in A.columns]).write_csv(OUT + '/A_linhas_erradas.csv')
print('linhas×espécie:', A.height, '| por companhia:', A.group_by('company_id').len().sort('company_id').rows())
print(A.select('company_id', 'especie', 'finalidade', 'ano_mes', 'a', 'doc', 'tipo_doc', 'emitidas', 'v_em_d_itr_ant', 'v_em_d_itr_seg', 'r_itr_ant', 'salto_que_volta', 'prova_doc', 'prova_tipo', 'prova_entrega'))
TODAS = X.filter(c('company_id').is_in(CA)).group_by('company_id').agg(pl.len().alias('linhas_esp'), c('fora_dos_vizinhos').sum(), c('salto_que_volta').sum())
print(TODAS.sort('company_id'))

# ---------- B
print('\n######## B. emitidas do FRE erradas')
DOCS_B = {'BR_CVM_020028': ['1812', '3836', '4519'], 'BR_CVM_021180': ['2259', '3264', '3623'], 'BR_CVM_022365': None}
d365 = EMd.filter((c('company_id') == 'BR_CVM_022365') & ((c('emitidas') - 10401002).abs() < 1))['doc_id'].unique().to_list()
DOCS_B['BR_CVM_022365'] = d365
print('022365 docs com 10.401.002:', sorted(d365))
bl = []
for co, ds in DOCS_B.items():
    bl.append(X.filter((c('company_id') == co) & c('doc').is_in(ds)).with_columns(caso=pl.lit('emitidas_do_fre')))
bl.append(X.filter((c('company_id') == 'BR_CVM_004537') & (c('tes_doc') == '94518')).with_columns(caso=pl.lit('tesouraria_itr_94518_v1')) if 'tes_doc' in X.columns else X.head(0))
B = pl.concat(bl, how='diagonal_relaxed')
B.select([k for k in ['caso'] + COLA + ['tes', 'tes_doc', 'circ', 'estado'] if k in B.columns]).write_csv(OUT + '/B_linhas_dos_documentos.csv')
print(B.select('caso', 'company_id', 'especie', 'finalidade', 'ano_mes', 'doc', 'emitidas', 'v_em_d_itr_ant', 'v_em_d_itr_seg', 'r_itr_ant', 'me', 'tes', 'tes_doc', 'estado'))
# varredura: total do FRE igual (0,1%) ao último aumento do próprio 17.2, anterior e seguinte concordando em outro número
F = EMd.filter(c('tipo_doc').str.contains('FRE'))
fl = FL.with_columns(c('doc_id').cast(pl.Utf8), c('data').cast(pl.Date)).filter(c('delta') > 0)
u = F.select('company_id', 'especie', 'doc_id', 'base', 'data_ref', 'data_pub', 'emitidas').join(fl.select('company_id', 'especie', 'doc_id', c('data').alias('dfl'), c('delta')), on=['company_id', 'especie', 'doc_id'])
u = u.filter(c('dfl') <= c('data_ref')).sort('dfl').group_by('company_id', 'especie', 'doc_id').agg(pl.all().last())
u = u.filter(((c('emitidas') / c('delta')) - 1).abs() <= 0.001)
# anterior e seguinte da série (todos os tipos, outros documentos com outro valor)
S = EMd.filter(~c('descartado_por_inconsistencia').fill_null(False)).select('company_id', 'especie', c('doc_id').alias('o_doc'), c('base').alias('o_base'), c('data_pub').alias('o_pub'), c('emitidas').alias('o_em'))
def vizinhos(df):
    j = df.with_row_index('k').join(S, on=['company_id', 'especie']).filter((c('o_doc') != c('doc_id')) & (((c('o_em') / c('emitidas')) - 1).abs() > 0.02))
    a = j.filter(c('o_base') <= c('base')).sort('o_base', 'o_pub').group_by('k').agg(c('o_doc').last().alias('doc_ant'), c('o_base').last().alias('base_ant'), c('o_em').last().alias('em_ant'))
    s = j.filter(c('o_base') > c('base')).sort('o_base', 'o_pub').group_by('k').agg(c('o_doc').first().alias('doc_seg'), c('o_base').first().alias('base_seg'), c('o_em').first().alias('em_seg'))
    df = df.with_row_index('k').join(a, on='k', how='left').join(s, on='k', how='left')
    df = fator(df.with_columns(c('base_ant').alias('lo'), c('base_seg').alias('hi')), 'lo', 'hi', 'f_ant_seg')
    return df.with_columns(ant_seg_concordam=((c('em_ant') * c('f_ant_seg') / c('em_seg')) - 1).abs() <= 0.02).drop('k')
u = vizinhos(u)
usado = X.group_by('company_id', 'especie', c('doc').alias('doc_id')).agg(pl.len().alias('linhas'), c('ano_mes').min().alias('ini'), c('ano_mes').max().alias('fim'))
u = u.join(usado, on=['company_id', 'especie', 'doc_id'], how='left').with_columns(c('linhas').fill_null(0))
u.write_csv(OUT + '/B_varredura_total_igual_ao_ultimo_aumento.csv')
uc = u.filter(c('ant_seg_concordam'))
print('FRE com total = último aumento do 17.2 (0,1%):', u.height, '| com anterior e seguinte concordando em outro número:', uc.height,
      '| companhias:', uc['company_id'].n_unique(), '| usados por linhas:', uc.filter(c('linhas') > 0).height, '| linhas:', uc['linhas'].sum(),
      '| companhias com linhas:', uc.filter(c('linhas') > 0)['company_id'].n_unique())
print(uc.select('company_id', 'especie', 'doc_id', 'data_ref', 'data_pub', 'emitidas', 'dfl', 'delta', 'doc_ant', 'em_ant', 'doc_seg', 'em_seg', 'linhas', 'ini', 'fim'))

# ---------- C
print('\n######## C. um dígito a mais ou a menos')
T = EMd.filter(~c('descartado_por_inconsistencia').fill_null(False)).sort('company_id', 'especie', 'base', 'data_pub')
T = T.select('company_id', 'especie', 'doc_id', 'tipo_doc', 'versao', 'base', 'data_ref', 'data_pub', 'emitidas').with_columns(
    doc_ant=c('doc_id').shift(1).over('company_id', 'especie'), base_ant=c('base').shift(1).over('company_id', 'especie'), em_ant=c('emitidas').shift(1).over('company_id', 'especie'),
    doc_seg=c('doc_id').shift(-1).over('company_id', 'especie'), base_seg=c('base').shift(-1).over('company_id', 'especie'), em_seg=c('emitidas').shift(-1).over('company_id', 'especie'))
T = T.filter(c('em_ant').is_not_null() & c('em_seg').is_not_null())
T = T.with_columns(ra=c('emitidas') / c('em_ant'), rs=c('emitidas') / c('em_seg'))
faixa = lambda x: x.is_between(0.08, 0.12) | x.is_between(8, 12)
T = T.filter(faixa(c('ra')) & faixa(c('rs')))
T = fator(T.with_columns(c('base_ant').alias('lo'), c('base_seg').alias('hi')), 'lo', 'hi', 'f_ant_seg')
T = T.with_columns(sem_evento=c('f_ant_seg_eventos').is_null(), concordam=((c('em_ant') / c('em_seg')) - 1).abs() <= 0.02)
T = T.join(usado, on=['company_id', 'especie', 'doc_id'], how='left').with_columns(c('linhas').fill_null(0))
T.write_csv(OUT + '/C_um_digito_todos.csv')
Tc = T.filter(c('sem_evento') & c('concordam') & (c('linhas') > 0))
Tc.write_csv(OUT + '/C_um_digito_usados.csv')
print('candidatos na faixa:', T.height, '| sem evento e vizinhos a 2%:', T.filter(c('sem_evento') & c('concordam')).height, '| usados por linhas:', Tc.height,
      '| companhias:', Tc['company_id'].n_unique(), '| linhas:', Tc['linhas'].sum())
print(Tc.select('company_id', 'especie', 'doc_id', 'tipo_doc', 'data_ref', 'data_pub', 'emitidas', 'doc_ant', 'em_ant', 'doc_seg', 'em_seg', 'ra', 'linhas', 'ini', 'fim'))

# ---------- D
print('\n######## D. 020931 ITR 32740')
D = TE.filter((c('company_id') == 'BR_CVM_020931') & (c('doc_id').cast(pl.Utf8) == '32740')).select('company_id', 'especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref', 'data_pub', 'pub_primeira', 'tesouraria', 'utilizavel_desde')
D2 = EM.filter((c('company_id') == 'BR_CVM_020931') & (c('doc_id') == '32740')).select('especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref', 'data_pub', 'pub_primeira', 'emitidas', 'utilizavel_desde')
print(D); print(D2)
D.write_csv(OUT + '/D_020931_itr_32740.csv')
print(X.filter((c('company_id') == 'BR_CVM_020931') & c('ano_mes').is_between(pl.lit('2013-09'), pl.lit('2013-12'))).select('especie', 'finalidade', 'ano_mes', 'a', 'doc', 'emitidas', 'tes', 'tes_doc', 'tes_pub'))

# ---------- E
print('\n######## E. 021180 DFP 131109 v2')
E_ = EM.filter((c('company_id') == 'BR_CVM_021180') & c('doc_id').is_in(['124791', '131109'])).select('especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref', 'data_ref_efetiva', 'data_pub', 'pub_primeira', 'emitidas', 'base_do_documento', 'utilizavel_desde')
print(E_)
El = X.filter((c('company_id') == 'BR_CVM_021180') & c('ano_mes').is_between(pl.lit('2023-01'), pl.lit('2024-03'))).select('especie', 'finalidade', 'ano_mes', 'a', 'doc', 'versao', 'ref', 'pub', 'emitidas', 'me', 'v_em_d_itr_ant', 'v_em_d_itr_seg')
print(El); El.write_csv(OUT + '/E_021180_linhas_2023.csv')

# ---------- F
print('\n######## F. 016101 FRE 148981')
F_ = EM.filter((c('company_id') == 'BR_CVM_016101') & (c('doc_id') == '148981')).select('especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref', 'data_ref_efetiva', 'data_pub', 'emitidas', 'emitidas_no_documento', 'base_do_documento',
                                                                                    'evento_pos_aprovado_em', 'evento_pos_razao', 'fator_para_base_anterior', 'estado_emitidas')
print(F_)
print(EV.filter(c('company_id') == 'BR_CVM_016101'))
print(EMd.filter((c('company_id') == 'BR_CVM_016101') & c('base').is_between(pl.date(2024, 6, 1), pl.date(2026, 3, 31))).sort('base', 'data_pub').select('especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref', 'base', 'data_pub', 'emitidas', 'base_do_documento'))
Fl = X.filter((c('company_id') == 'BR_CVM_016101') & c('ano_mes').is_between(pl.lit('2024-06'), pl.lit('2026-03'))).select('especie', 'finalidade', 'ano_mes', 'a', 'doc', 'tipo_doc', 'ref', 'pub', 'emitidas', 'me', 'v_doc_itr_ant', 'v_em_d_itr_ant', 'v_doc_itr_seg', 'v_em_d_itr_seg', 'fora_dos_vizinhos')
print(Fl); Fl.write_csv(OUT + '/F_016101_linhas.csv')
