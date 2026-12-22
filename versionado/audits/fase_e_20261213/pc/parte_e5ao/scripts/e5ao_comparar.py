"""E5ao: prova do PR 141 (ef6d5309, SERIE_DE_REFERENCIA_PELO_RAZAO) contra a _e5am (PR 140). Só leitura.
a) arquivos e igualdade fora da série; b) os 102 curados da E5aj; c) mudanças em mktcap_serie_v2; d) alertas serie_diverge e capitalizacao_referencia;
e) tabelas de camada_dados/referencia; 080152 de 12/2019 a 12/2020.
Uso: e5ao_comparar.py <pacote_e5am> <pacote_e5ao> <parte_e5aj/saidas> <saida>"""
import sys, os, hashlib, pathlib, math
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(200); pl.Config.set_tbl_cols(40); pl.Config.set_tbl_width_chars(300); pl.Config.set_fmt_str_lengths(50); pl.Config.set_fmt_float("full")
c = pl.col
PA, PB, AJ, OUT = sys.argv[1:5]
os.makedirs(OUT, exist_ok=True)
K = ['company_id', 'ano_mes', 'finalidade']
LIM = 2.0          # DETECTOR_RAZAO_SERIE (versionado/live/capitalizacao/regras.json) e REFERENCE_CAP_RATIO (marketdata/validation/research_gate.py)


def sha(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


# a0. arquivos
print('### a0. arquivos do pacote (fora logs e aberturas)')
ent = {}
for raiz, nome in ((PA, 'e5am'), (PB, 'e5ao')):
    for p in pathlib.Path(raiz).rglob('*'):
        rel = p.relative_to(raiz).as_posix()
        if p.is_file() and not rel.startswith(('logs/', 'aberturas/')):
            ent[(nome, rel)] = p
lin = []
for r in sorted({r for _n, r in ent}):
    a, b = ent.get(('e5am', r)), ent.get(('e5ao', r))
    st = 'so_e5am' if b is None else 'so_e5ao' if a is None else ('igual' if a.stat().st_size == b.stat().st_size and sha(a) == sha(b) else 'diferente')
    if st == 'diferente' and r.endswith('.parquet'):
        try:
            fa, fb = pl.read_parquet(a), pl.read_parquet(b)
            if fa.columns == fb.columns and fa.height == fb.height and fa.sort(pl.all()).equals(fb.sort(pl.all())):
                st = 'mesmo_conteudo'
        except Exception as e:      # noqa: BLE001
            print('  não li', r, e)
    lin.append({'arquivo': r, 'situacao': st, 'bytes_e5ao': b.stat().st_size if b is not None else None})
ARQ = pl.DataFrame(lin)
ARQ.write_csv(OUT + '/e5ao_arquivos.csv')
print(ARQ['situacao'].value_counts().sort('situacao'))
print(ARQ.filter(c('situacao') != 'igual'))
cam = ARQ.filter(c('arquivo').str.starts_with('camada_dados/dados/'))
print('camada_dados/dados:', cam['situacao'].value_counts().sort('situacao').to_dicts())
print('dados/ (e02 a e04) fora da capitalizacao_documental, que não são iguais byte a byte:',
      ARQ.filter(c('arquivo').str.starts_with('dados/'), c('arquivo') != 'dados/capitalizacao_documental.parquet', c('situacao') != 'igual').rows())

# a1. capitalizacao_documental
A = pl.read_parquet(PA + '/dados/capitalizacao_documental.parquet'); B = pl.read_parquet(PB + '/dados/capitalizacao_documental.parquet')
print('\n### a1. capitalizacao_documental: e5am', A.shape, '| e5ao', B.shape)
print('colunas novas:', sorted(set(B.columns) - set(A.columns)), '| sumidas:', sorted(set(A.columns) - set(B.columns)))
J = A.join(B, on=K, how='full', suffix='_b', coalesce=True)
print('linhas só numa das rodadas:', J.filter(c('d').is_null() | c('d_b').is_null()).height)
dif = {}
for col in A.columns:
    if col in K or col not in B.columns:
        continue
    n = J.filter(~c(col).eq_missing(c(col + '_b'))).height
    if n:
        dif[col] = n
print('colunas com alguma célula diferente (igualdade exata):', dif)
s0 = J.filter(~c('mktcap_serie_sem_curados').eq_missing(c('mktcap_serie_v2')))
print('mktcap_serie_sem_curados (e5ao) igual à mktcap_serie_v2 (e5am), exata, em todas as linhas:', s0.height == 0, '| diferentes:', s0.height)

# c. mudanças em mktcap_serie_v2
print('\n### c. mktcap_serie_v2: e5am -> e5ao')
M = J
ch = M.filter(~c('mktcap_serie_v2').eq_missing(c('mktcap_serie_v2_b'))).with_columns(
    (c('mktcap_serie_v2_b') / c('mktcap_serie_v2')).log().abs().alias('abs_ln_nova_antiga'),
    (c('mktcap_serie_v2') / c('me_documental')).log().abs().alias('abs_ln_antiga_me'),
    (c('mktcap_serie_v2_b') / c('me_documental')).log().abs().alias('abs_ln_nova_me'))
print('linhas que mudam:', ch.height, '| por finalidade:', ch['finalidade'].value_counts().sort('finalidade').to_dicts(), '| companhias:', ch['company_id'].n_unique())
print('nula -> valor:', ch.filter(c('mktcap_serie_v2').is_null()).height, '| valor -> nula:', ch.filter(c('mktcap_serie_v2_b').is_null()).height)
cortes = [1e-9, 0.001, 0.01, 0.05, 0.10, math.log(1.5), math.log(2), math.log(10), math.log(100)]
rot = ['<=1e-9', '1e-9..0,001', '0,001..0,01', '0,01..0,05', '0,05..0,10', '0,10..ln1,5', 'ln1,5..ln2', 'ln2..ln10', 'ln10..ln100', '>ln100']
dist = ch.filter(c('abs_ln_nova_antiga').is_not_null()).with_columns(c('abs_ln_nova_antiga').cut(cortes, labels=rot).alias('faixa'))['faixa'].value_counts().sort('faixa')
print('distribuição de |ln(nova/antiga)|:'); print(dist)
print('quantis de |ln(nova/antiga)|:', {q: ch['abs_ln_nova_antiga'].quantile(q) for q in (0.5, 0.9, 0.99, 1.0)})
comp_me = ch.filter(c('abs_ln_antiga_me').is_not_null() & c('abs_ln_nova_me').is_not_null())
melhora = comp_me.filter(c('abs_ln_nova_me') < c('abs_ln_antiga_me') - 1e-9); piora = comp_me.filter(c('abs_ln_nova_me') > c('abs_ln_antiga_me') + 1e-9)
print('com me_documental e as duas séries positivas:', comp_me.height, '| ficam mais perto do me_documental:', melhora.height, '| ficam mais longe:', piora.height,
      '| iguais em |ln|:', comp_me.height - melhora.height - piora.height)
# eventos do razão sem igual na camada (até 10 dias, razão a 1%): os candidatos a causa
ev = pl.read_parquet(PB + '/dados/eventos_especie.parquet')
print('eventos_especie (e5ao):', ev.shape, ev.columns)
camev = pl.read_parquet(PB + '/camada_dados/dados/eventos.parquet').filter(c('status').is_in(['ok', 'ex_por_salto_de_preco']), c('classe') != 'UNT', c('classe').is_not_null()) \
    .with_columns(pl.when(c('classe') == 'ON').then(pl.lit('ON')).otherwise(pl.lit('PN')).alias('especie')).select('company_id', 'especie', c('data_ex').alias('_d'), c('razao').alias('_r'))
par = ev.join(camev, on=['company_id', 'especie']).filter((c('data_ex') - c('_d')).dt.total_days().abs() <= 10, (c('razao') / c('_r') - 1).abs() <= 0.01).select('company_id', 'especie', 'data_ex').unique()
so_razao = ev.join(par, on=['company_id', 'especie', 'data_ex'], how='anti').sort('company_id', 'data_ex')
print('eventos do razão sem igual na camada (10 dias, 1%):', so_razao.height, '| companhias:', so_razao['company_id'].n_unique())
so_razao.write_csv(OUT + '/e5ao_eventos_so_do_razao.csv')


def causa(df):
    """o último evento do razão sem igual na camada com data ex até o fim do mês da linha (qualquer espécie), e quantos há até lá"""
    x = df.with_columns(pl.concat_str(c('ano_mes'), pl.lit('-28')).str.to_date().dt.month_end().alias('_fim')).sort('_fim')
    y = so_razao.select('company_id', c('especie').alias('ev_especie'), c('data_ex').alias('ev_data_ex'), c('razao').alias('ev_razao')).sort('ev_data_ex')
    return x.join_asof(y, left_on='_fim', right_on='ev_data_ex', by='company_id', strategy='backward').drop('_fim')


COLS_C = ['company_id', 'ano_mes', 'finalidade', 'me_documental', 'mktcap_serie_v2', 'mktcap_serie_v2_b', 'abs_ln_nova_antiga', 'abs_ln_antiga_me', 'abs_ln_nova_me']
P = causa(piora.select(COLS_C)).sort('company_id', 'ano_mes', 'finalidade')
P.write_csv(OUT + '/e5ao_serie_piora.csv')
print('linhas que ficam mais longe do me_documental (todas em e5ao_serie_piora.csv); até 60:'); print(P.head(60))
print('por evento causador:'); print(P.group_by('company_id', 'ev_especie', 'ev_data_ex', 'ev_razao').agg(pl.len().alias('linhas'), c('ano_mes').min().alias('de'), c('ano_mes').max().alias('ate')).sort('company_id', 'ev_data_ex'))
causa(ch.select(COLS_C)).write_csv(OUT + '/e5ao_serie_mudancas.csv')

# d. alertas
print('\n### d. alertas, limite', LIM, 'vezes')


def alerta(df, serie):
    me, s = c('me_documental'), c(serie)
    return df.filter((me > 0) & (s > 0) & ((me / s > LIM) | (s / me > LIM)))


for nome, filtro in (('serie_diverge (linhas mensais)', c('finalidade') == 'mensal'), ('capitalizacao_referencia (linhas de formação)', c('finalidade') != 'mensal')):
    jj = J.filter(filtro)
    a0, b0 = alerta(jj, 'mktcap_serie_v2').select(K), alerta(jj, 'mktcap_serie_v2_b').select(K)
    somem, novos = a0.join(b0, on=K, how='anti'), b0.join(a0, on=K, how='anti')
    print(f'{nome}: antes {a0.height} | depois {b0.height} | somem {somem.height} | novos {novos.height}')
    tag = 'mensal' if 'mensal' in nome else 'formacao'
    for lado, df in (('somem', somem), ('novos', novos)):
        x = causa(jj.join(df, on=K).with_columns((c('mktcap_serie_v2') / c('me_documental')).alias('antiga_sobre_me'), (c('mktcap_serie_v2_b') / c('me_documental')).alias('nova_sobre_me'))
                  .select(*K, 'me_documental', 'mktcap_serie_v2', 'mktcap_serie_v2_b', 'antiga_sobre_me', 'nova_sobre_me')).sort(K)
        x.write_csv(OUT + f'/e5ao_alerta_{tag}_{lado}.csv')
        if lado == 'novos':
            print('  novos:'); print(x)
        else:
            print('  somem, por companhia:', x.group_by('company_id').agg(pl.len().alias('n')).sort('n', descending=True).head(40).rows())

# b. os 102 curados da E5aj
print('\n### b. os 102 eventos curados da E5aj (categorias do e5aj_b2_resumo, no mês do evento; e nos 4 meses)')
cu = pl.read_csv(AJ + '/B_resumo_por_evento.csv', infer_schema_length=0).with_columns(c('data_ex').str.to_date(), c('razao').cast(pl.Float64)).with_row_index('i')
print('eventos:', cu.height, '| categoria da E5aj:', cu['categoria'].value_counts().sort('categoria').to_dicts())
cdA = A.filter(c('finalidade') == 'mensal').select('company_id', 'ano_mes', 'me_documental', 'mktcap_serie_v2')
cdB = B.filter(c('finalidade') == 'mensal').select('company_id', 'ano_mes', c('me_documental').alias('me_b'), c('mktcap_serie_v2').alias('serie_b'))
rows = []
for r in cu.iter_rows(named=True):
    a0 = r['data_ex'].strftime('%Y-%m')
    s = cdA.filter(c('company_id') == r['company_id'], c('ano_mes') >= a0).sort('ano_mes').head(4).join(cdB, on=['company_id', 'ano_mes'], how='left')
    for k, x in enumerate(s.iter_rows(named=True)):
        rows.append({'i': r['i'], 'company_id': r['company_id'], 'classe': r['classe'], 'data_ex': r['data_ex'], 'razao': r['razao'], 'categoria_e5aj': r['categoria'], 'k': k, 'ano_mes': x['ano_mes'],
                     'me_e5am': x['me_documental'], 'serie_e5am': x['mktcap_serie_v2'], 'me_e5ao': x['me_b'], 'serie_e5ao': x['serie_b'],
                     'r_e5am': x['mktcap_serie_v2'] / x['me_documental'] if x['mktcap_serie_v2'] and x['me_documental'] else None,
                     'r_e5ao': x['serie_b'] / x['me_b'] if x['serie_b'] and x['me_b'] else None})
L = pl.DataFrame(rows, infer_schema_length=None)
L.write_csv(OUT + '/e5ao_curados_meses.csv')


def categ(r, rz):
    return pl.when(r.is_null()).then(pl.lit('sem_mes')).when((r - 1).abs() < 0.01).then(pl.lit('igual_1pct')).when((r * rz - 1).abs() < 0.02).then(pl.lit('fator_inteiro')).otherwise(pl.lit('outro'))


m0 = L.filter(c('k') == 0).select('i', 'r_e5am', 'r_e5ao')
G = cu.join(m0, on='i', how='left').with_columns(categ(c('r_e5am'), c('razao')).alias('cat_e5am'), categ(c('r_e5ao'), c('razao')).alias('cat_e5ao'))
q4 = L.group_by('i').agg(((c('r_e5ao') - 1).abs() < 0.01).all().alias('e5ao_4_meses_a_1pct'), ((c('r_e5am') - 1).abs() < 0.01).all().alias('e5am_4_meses_a_1pct'), pl.len().alias('meses'))
G = G.join(q4, on='i', how='left')
G.drop('i').write_csv(OUT + '/e5ao_curados_categorias.csv')
print('categoria da E5aj x categoria na e5am (mesma regra, pacote e5am):'); print(G.group_by('categoria', 'cat_e5am').agg(pl.len()).sort('categoria', 'cat_e5am'))
print('categoria da E5aj x categoria na e5ao:'); print(G.group_by('categoria', 'cat_e5ao').agg(pl.len()).sort('categoria', 'cat_e5ao'))
print('nos 4 meses medidos, todos a 1% (e5am, e5ao), por categoria da E5aj:')
print(G.group_by('categoria').agg(pl.len().alias('eventos'), c('e5am_4_meses_a_1pct').fill_null(False).sum().alias('e5am_4m'), c('e5ao_4_meses_a_1pct').fill_null(False).sum().alias('e5ao_4m')).sort('categoria'))
print('fator_inteiro na E5aj que não ficam a 1% no mês do evento na e5ao:')
print(G.filter(c('categoria') == 'fator_inteiro', c('cat_e5ao') != 'igual_1pct').select('company_id', 'classe', 'data_ex', 'label', 'razao', 'r_e5am', 'r_e5ao', 'cat_e5ao', 'e5ao_4_meses_a_1pct'))
print('outro e igual_1pct na E5aj que mudam de categoria na e5ao:')
print(G.filter(c('categoria').is_in(['outro', 'igual_1pct']), c('cat_e5ao') != c('categoria')).select('company_id', 'classe', 'data_ex', 'label', 'razao', 'categoria', 'r_e5am', 'r_e5ao', 'cat_e5ao'))
for cid in ('BR_CVM_011398', 'BR_CVM_020702', 'BR_CVM_016632'):
    print(f'\n{cid}: os meses medidos'); print(L.filter(c('company_id') == cid).drop('i'))

# e. camada_dados/referencia
print('\n### e. camada_dados/referencia')
REF = PB + '/camada_dados/referencia'
print('arquivos:', sorted(os.listdir(REF)))
esc = pl.read_parquet(REF + '/escala_itr_diferente.parquet'); print('escala_itr_diferente:', esc.shape); print(esc)
des = pl.read_parquet(REF + '/eventos_desmentidos.parquet'); print('eventos_desmentidos:', des.shape, '| suspeitos:', des['suspeito'].sum(), '| fora da camada:', (~des['na_camada']).sum())
print(des.filter(c('suspeito'))); print('não suspeitos, por companhia:', des.filter(~c('suspeito')).group_by('company_id').agg(pl.len()).sort('company_id').rows())
des.write_csv(OUT + '/e5ao_eventos_desmentidos.csv')
su = pl.read_parquet(REF + '/eventos_so_da_unit.parquet'); print('eventos_so_da_unit:', su.shape); print(su)
ia, ib = pl.read_parquet(PB + '/camada_dados/dados/eventos_inferidos.parquet'), pl.read_parquet(REF + '/eventos_inferidos.parquet')
print('eventos_inferidos: camada', ia.shape, ia.columns, '| referência', ib.shape, ib.columns)
chave = [x for x in ('company_id', 'especie', 'classe', 'ticker') if x in ia.columns and x in ib.columns]
dcol = next((x for x in ('data_ex', 'data') if x in ia.columns and x in ib.columns), None)
print('chave:', chave, '| data:', dcol)
novos = ib.join(ia, on=chave + [dcol], how='anti'); sumidos = ia.join(ib, on=chave + [dcol], how='anti')
mud = novos.join(sumidos.select(*chave, c(dcol).alias('data_camada')), on=chave, how='inner').with_columns((c(dcol) - c('data_camada')).dt.total_days().alias('dias')).filter(c('dias').abs() <= 60)
print('novos (sem igual na camada na mesma data):', novos.height, '| sumidos:', sumidos.height, '| dos novos, com data mudada (mesma chave na camada a até 60 dias):', mud.height)
print('novos:'); print(novos); print('sumidos:'); print(sumidos); print('com data mudada:'); print(mud)
novos.write_csv(OUT + '/e5ao_inferidos_novos.csv'); sumidos.write_csv(OUT + '/e5ao_inferidos_sumidos.csv')

# acréscimo: 080152 de 12/2019 a 12/2020
print('\n### 080152, de 2019-12 a 2020-12 (e5ao; as colunas mudam só em mktcap_serie_v2)')
X = B.filter(c('company_id') == 'BR_CVM_080152', c('ano_mes').is_between(pl.lit('2019-12'), pl.lit('2020-12'))).sort('ano_mes', 'finalidade')
print('linhas:', X.height, '| na capitalizacao_documental, a companhia tem', B.filter(c('company_id') == 'BR_CVM_080152').height, 'linhas')
import re
pat = re.compile(r'^(emitidas|circ|tes|q|doc|tipo_doc|ref_efetiva|p|preco|ticker|instrumento|classe|me|evidencia|leitura|recon_status|estado|unit|base|na_|tem_|fora|universo|flag|marca|alerta)')
cols = [x for x in X.columns if pat.match(x) and X[x].null_count() < X.height]
print('colunas mostradas (as não nulas que casam com o padrão):', cols)
pl.Config.set_tbl_cols(80)
for grupo in [cols[i:i + 14] for i in range(0, len(cols), 14)]:
    print(X.select('ano_mes', 'finalidade', *grupo))
print(X.select('ano_mes', 'finalidade', 'me_documental', 'mktcap_serie_v2', 'mktcap_serie_sem_curados'))
X.write_csv(OUT + '/e5ao_080152.csv')
pd_ = pl.read_parquet(PB + '/dados/precos_classe.parquet')
print('precos_classe:', pd_.columns)
try:
    print(pd_.filter(c('company_id') == 'BR_CVM_080152', c('ano_mes').is_between(pl.lit('2019-12'), pl.lit('2020-12'))).sort(pl.all()))
except Exception as e:      # noqa: BLE001
    print('  precos_classe sem ano_mes:', e); print(pd_.filter(c('company_id') == 'BR_CVM_080152').head(40))
ipe = pl.read_parquet(PB + '/dados/ipe_divulgacoes_capital.parquet').filter(c('company_id') == 'BR_CVM_080152', c('data_entrega_ipe').is_between(pl.date(2019, 12, 1), pl.date(2020, 6, 30))) \
    .with_columns(c('link').str.extract(r'numProtocolo=(\d+)').alias('numProtocolo'), c('link').str.extract(r'numSequencia=(\d+)').alias('numSequencia'))
print('IPE (índice no pacote), 080152 de 12/2019 a 06/2020:'); print(ipe.select('data_entrega_ipe', 'categoria', 'tipo', 'assunto', 'numProtocolo', 'numSequencia', 'protocolo'))
ipe.write_csv(OUT + '/e5ao_080152_ipe.csv')
