"""E5au: prova do head 3754cf8b contra uma base (a _r47 ou a _e5at); nas mensagens, _base é a base e _e5au a prova. Só leitura. Adaptado do e5at_comparar.py: argumentos 6 (rótulo da comparação, prefixo das saídas) e 7 ('estreito' = só 021636 e 016705 são esperadas, para a comparação contra a _e5au); seção 7 também com a 021636 e a PNA.
1) todas as tabelas de dados/ e camada_dados/dados/: iguais ou não (ordenadas);
2) capitalizacao_documental: cada linha que muda, colunas e me_documental antes e depois, com a variação; marca 'esperada' para as companhias da E5ar/E5as;
3) NA novas e NA que somem, com causa_sem_valor;
4) alertas (me_documental contra mktcap_serie_v2, limite 2,0): somem e novos;
5) leitura_descartada_data_prova nova ou mudada: a linha tem de ficar entre a entrega do documento descartado (pub_primeira na tesouraria ou nas emitidas, da _base e da _e5au) e a prova;
   e, para cada descarte só da tesouraria, as linhas da _base que usavam o documento (tes_doc_<espécie>) contra as linhas marcadas com a prova dele;
6) linhas com n_conversoes_desfeitas_ON/PN > 0 (coluna nova), com antes e depois e as conversões curadas da companhia;
7) 016705 10 a 12/2023 e 022055 08/2024: emitidas, documento e tesouraria, antes e depois.
Uso: e5au_comparar.py <pacote_base> <pacote_e5au> <descartes_curados_2_25.csv do head> <saida> <conversoes_curadas.csv do head> <rótulo> [estreito]"""
import sys, os, hashlib
from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(400); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(320); pl.Config.set_fmt_str_lengths(80); pl.Config.set_fmt_float("full")
c = pl.col
PA, PB, DESC, OUT = sys.argv[1:5]; os.makedirs(OUT, exist_ok=True)
K = ['company_id', 'ano_mes', 'finalidade']; LIM = 2.0
# janelas esperadas (nota do coordenador, 22/12/2026 13:28 UTC): (companhia, finalidade, primeiro mês, último mês); None = qualquer mês
JANELAS = [('BR_CVM_021636', 'mensal', '2020-03', '2020-05'), ('BR_CVM_021636', 'dezembro_formacao', '2019-12', '2019-12'), ('BR_CVM_004537', 'mensal', '2020-06', '2020-06'),
           ('BR_CVM_016705', 'mensal', '2023-10', '2023-12'), ('BR_CVM_016705', 'dezembro_formacao', '2023-12', '2023-12'),
           ('BR_CVM_022799', 'mensal', '2013-08', '2013-08'), ('BR_CVM_022799', 'mensal', '2014-05', '2015-04'), ('BR_CVM_022799', 'dezembro_formacao', '2014-12', '2014-12'), ('BR_CVM_016101', 'mensal', '2024-09', '2024-09')] + \
          [(x, None, None, None) for x in ('BR_CVM_005380', 'BR_CVM_021180', 'BR_CVM_022055', 'BR_CVM_025100', 'BR_CVM_025232')]
ROT = sys.argv[6]
if len(sys.argv) > 7 and sys.argv[7] == 'estreito': JANELAS = [x for x in JANELAS if x[0] in ('BR_CVM_021636', 'BR_CVM_016705')]
ESPERADAS = {x[0] for x in JANELAS}
print('comparação', ROT, '| janelas esperadas:', JANELAS)
def na_janela(cid, am, fin):
    am = str(am)[:7]
    return any(cid == j0 and (f0 is None or f0 == fin) and (a0 is None or a0 <= am <= b0) for j0, f0, a0, b0 in JANELAS)
VALOR = ['me_documental', 'q_ON', 'q_PN', 'q_PNA', 'p_PNA', 'me_PNA', 'estimada_PNA', 'q_PNB', 'q_PNC', 'q_PND', 'emitidas_ON', 'emitidas_PN', 'tes_ON', 'tes_PN', 'p_ON', 'p_PN', 'causa_sem_valor']

print('### 1. tabelas')
for sub in ('dados', 'camada_dados/dados'):
    for f in sorted(Path(PA, sub).glob('*.parquet')):
        g = Path(PB, sub, f.name)
        if not g.exists():
            print(f'  {sub}/{f.name}: falta na _e5au'); continue
        if hashlib.sha256(f.read_bytes()).digest() == hashlib.sha256(g.read_bytes()).digest():
            continue
        a, b = pl.read_parquet(f), pl.read_parquet(g)
        if a.columns != b.columns or a.height != b.height:
            print(f'  {sub}/{f.name}: DIFERE (linhas {a.height} -> {b.height}, colunas iguais {a.columns == b.columns})'); continue
        try:
            eq = a.sort(pl.all(), nulls_last=True).equals(b.sort(pl.all(), nulls_last=True))
        except Exception as e:
            eq = a.equals(b)
        if not eq:
            print(f'  {sub}/{f.name}: DIFERE ({a.height} linhas)')
    for g in sorted(Path(PB, sub).glob('*.parquet')):
        if not Path(PA, sub, g.name).exists(): print(f'  {sub}/{g.name}: só na _e5au')

A = pl.read_parquet(PA + '/dados/capitalizacao_documental.parquet'); B = pl.read_parquet(PB + '/dados/capitalizacao_documental.parquet')
print('\n### 2. capitalizacao_documental: linhas', A.height, B.height, '| colunas iguais:', A.columns == B.columns)
j = A.join(B, on=K, how='full', coalesce=True, suffix='_t', validate='1:1')
dif = {col: n for col in A.columns if col not in K and (n := j.select((~c(col).eq_missing(c(col + '_t'))).sum()).item())}
print('colunas com célula diferente:', dif)
ch = j.filter(pl.any_horizontal(~c(col).eq_missing(c(col + '_t')) for col in dif)).sort(K)
vcols = [x for x in VALOR if x in dif]
ch = ch.with_columns(pl.Series('esperada', [na_janela(*r) for r in ch.select('company_id', 'ano_mes', 'finalidade').iter_rows()], dtype=pl.Boolean),
                     pl.any_horizontal([~c(x).eq_missing(c(x + '_t')) for x in vcols] or [pl.lit(False)]).alias('muda_valor'),
                     ((c('me_documental_t') / c('me_documental') - 1) * 100).alias('var_pct'))
print('linhas que mudam:', ch.height, '| mudam valor (', ', '.join(vcols), '):', ch['muda_valor'].sum(), '| só marcas ou colunas de apoio:', (~ch['muda_valor']).sum())
print('mudam valor dentro da janela esperada:', (ch['muda_valor'] & ch['esperada']).sum(), '| FORA da janela:', (ch['muda_valor'] & ~ch['esperada']).sum())
print('só marca, por companhia:', ch.filter(~c('muda_valor')).group_by('company_id').len().sort('company_id').rows())
print('colunas que mudam nas linhas só de marca:', {col: n for col in dif if (n := ch.filter(~c('muda_valor')).select((~c(col).eq_missing(c(col + '_t'))).sum()).item())})
for r in ch.filter(c('muda_valor')).iter_rows(named=True):
    cols = [f'{col}: {r[col]} -> {r[col + "_t"]}' for col in dif if not (r[col] == r[col + '_t'] or (r[col] is None and r[col + '_t'] is None)) and col not in ('me_documental',)]
    print(f"\n-- {r['company_id']} {r['ano_mes']} {r['finalidade']} {'(esperada)' if r['esperada'] else '(FORA DA JANELA)'}: me_documental {r['me_documental']} -> {r['me_documental_t']}"
          + (f" ({r['var_pct']:+.4f}%)" if r['var_pct'] is not None else '') + f" | série {r['mktcap_serie_v2_t']}")
    for x in cols: print('   ', x)
ch.select(*K, 'esperada', 'muda_valor', 'var_pct', *[x for col in dif for x in (col, col + '_t')]).write_csv(OUT + f'/{ROT}_linhas_que_mudam.csv')

print('\n### 3. NA')
na_novas = ch.filter(c('me_documental').is_not_null(), c('me_documental_t').is_null())
na_somem = ch.filter(c('me_documental').is_null(), c('me_documental_t').is_not_null())
print('NA novas:', na_novas.height); print(na_novas.select(*K, 'me_documental', 'causa_sem_valor', 'causa_sem_valor_t'))
print('NA que somem:', na_somem.height); print(na_somem.select(*K, 'causa_sem_valor', 'me_documental_t'))

print('\n### 4. alertas, limite', LIM)
def al(df, me, s): return df.filter((c(me) > 0) & (c(s) > 0) & ((c(me) / c(s) > LIM) | (c(s) / c(me) > LIM))).select(K)
for nome, f in (('mensal', c('finalidade') == 'mensal'), ('formação', c('finalidade') != 'mensal')):
    z = j.filter(f); a0, b0 = al(z, 'me_documental', 'mktcap_serie_v2'), al(z, 'me_documental_t', 'mktcap_serie_v2_t')
    so, no = a0.join(b0, on=K, how='anti'), b0.join(a0, on=K, how='anti')
    print(f'{nome}: _base {a0.height} | _e5au {b0.height} | somem {so.sort(K).rows()} | novos {no.sort(K).rows()}')

print('\n### 5. leitura_descartada_data_prova nova ou mudada')
m = j.filter(~c('leitura_descartada_data_prova').eq_missing(c('leitura_descartada_data_prova_t')))
desc = pl.read_csv(DESC, infer_schema_length=0).select('caso', 'company_id', 'especie', 'doc_id', 'campos', c('evidencia_disponivel_desde').str.to_date().alias('prova'))
pubs = pl.concat([pl.read_parquet(P_ + f'/dados/{t}.parquet', columns=['company_id', 'especie', 'doc_id', 'pub_primeira']) for P_ in (PA, PB) for t in ('acoes_docs_tesouraria', 'acoes_docs_emitidas')], how='vertical_relaxed')
pubs = pubs.with_columns(c('doc_id').cast(pl.Utf8)).group_by('company_id', 'especie', 'doc_id').agg(c('pub_primeira').min().alias('entrega'))
desc = desc.join(pubs, on=['company_id', 'especie', 'doc_id'], how='left')
print('linhas:', m.height, '| antes com marca:', A['leitura_descartada_data_prova'].is_not_null().sum(), '| depois:', B['leitura_descartada_data_prova'].is_not_null().sum())
fora = 0
for r in m.sort(K).iter_rows(named=True):
    cand = desc.filter(c('company_id') == r['company_id'], c('prova') == r['leitura_descartada_data_prova_t']) if r['leitura_descartada_data_prova_t'] else desc.head(0)
    dentro = [x for x in cand.iter_rows(named=True) if x['entrega'] is not None and x['entrega'] <= r['a'] < x['prova']]
    if r['leitura_descartada_data_prova_t'] is not None and not dentro: fora += 1
    print(f"  {r['company_id']} {r['ano_mes']} {r['finalidade']} a={r['a']}: {r['leitura_descartada_data_prova']} -> {r['leitura_descartada_data_prova_t']}"
          f" | posterior {r['leitura_descartada_prova_posterior']} -> {r['leitura_descartada_prova_posterior_t']}"
          f" | descartes com essa prova: {[(x['caso'], str(x['entrega']), str(x['prova'])) for x in cand.iter_rows(named=True)]} | entre a entrega e a prova: {'sim' if dentro else 'NÃO'}")
print('marcas fora do intervalo:', fora)
m.select(*K, 'a', 'leitura_descartada_data_prova', 'leitura_descartada_data_prova_t', 'leitura_descartada_prova_posterior', 'leitura_descartada_prova_posterior_t').write_csv(OUT + f'/{ROT}_marcas_descarte.csv')

print('\npor descarte só da tesouraria: linhas da _base que usavam o documento (tes_doc_<espécie>) e linhas marcadas com a prova dele na _e5au')
for d_ in desc.filter(~c('campos').str.contains('emitidas')).sort('company_id', 'doc_id').iter_rows(named=True):
    usa = j.filter(c('company_id') == d_['company_id'], c(f"tes_doc_{d_['especie']}").cast(pl.Utf8) == d_['doc_id']).select(*K, 'a')
    marc = j.filter(c('company_id') == d_['company_id'], c('leitura_descartada_data_prova_t') == d_['prova']).select(*K, 'a')
    usa_dentro = usa.filter(c('a') < d_['prova'])
    print(f"  {d_['caso']} (entrega {d_['entrega']}, prova {d_['prova']}): usavam {usa.height} linha(s) ({usa_dentro.height} com a antes da prova) {sorted((str(x[1])[:7], x[2][:3]) for x in usa.rows())}"
          f" | marcadas {marc.height} {sorted((str(x[1])[:7], x[2][:3]) for x in marc.rows())}"
          f" | usavam antes da prova e não marcadas: {sorted(str(x[1])[:7] + ' ' + x[2][:3] for x in usa_dentro.join(marc, on=K, how='anti').rows())}"
          f" | marcadas sem usar: {sorted(str(x[1])[:7] + ' ' + x[2][:3] for x in marc.join(usa, on=K, how='anti').rows())}")

print('\n### 6. conversões desfeitas')
cc = [x for x in ('n_conversoes_desfeitas_ON', 'n_conversoes_desfeitas_PN') if x in B.columns]
print('colunas na _e5au:', cc, '| na _base:', [x for x in cc if x in A.columns])
if cc:
    cv = B.filter(pl.any_horizontal(c(x) > 0 for x in cc)).select(K).join(j, on=K, how='left').sort(K)
    conv = pl.read_csv(sys.argv[5], infer_schema_length=0) if len(sys.argv) > 5 else None
    print('linhas com conversão desfeita:', cv.height, '| por companhia:', cv.group_by('company_id').len().sort('company_id').rows())
    for r in cv.iter_rows(named=True):
        cvs = conv.filter(c('company_id') == r['company_id']).select('classe_origem', 'classe_destino', 'data_vigencia', 'k', 'q_convertida').rows() if conv is not None else []
        print(f"  {r['company_id']} {r['ano_mes']} {r['finalidade']}: me {r['me_documental']} -> {r['me_documental_t']} | emitidas ON {r['emitidas_ON']} -> {r['emitidas_ON_t']}, PN {r['emitidas_PN']} -> {r['emitidas_PN_t']}"
              f" | q ON {r['q_ON']} -> {r['q_ON_t']}, PN {r['q_PN']} -> {r['q_PN_t']} | desfeitas {[r[x + '_t'] if x + '_t' in r else r[x] for x in cc]} | causa {r['causa_sem_valor']} -> {r['causa_sem_valor_t']} | conversões curadas {cvs}")

print('\n### 7. 016705 10 a 12/2023, 021636 12/2019 a 05/2020, 022055 08/2024')
for cid, a0, b0 in (('BR_CVM_016705', '2023-09', '2024-01'), ('BR_CVM_021636', '2019-12', '2020-06'), ('BR_CVM_022055', '2024-07', '2024-09'), ('BR_CVM_022799', '2013-08', '2014-05')):
    z = j.filter(c('company_id') == cid, c('ano_mes').cast(pl.Utf8).str.slice(0, 7).is_between(pl.lit(a0), pl.lit(b0))).sort(K)
    for r in z.iter_rows(named=True):
        print(f"  {cid} {r['ano_mes']} {r['finalidade']}: me {r['me_documental']} -> {r['me_documental_t']} | série {r['mktcap_serie_v2_t']} | causa {r['causa_sem_valor']} -> {r['causa_sem_valor_t']}")
        if cid == 'BR_CVM_021636': print(f"     PNA: q {r['q_PNA']} -> {r['q_PNA_t']} | p {r['p_PNA']} -> {r['p_PNA_t']} | estimada {r['estimada_PNA']} -> {r['estimada_PNA_t']} | q_PN {r['q_PN']} -> {r['q_PN_t']}")
        for e in ('ON', 'PN', 'PNA'):
            if f'doc_{e}' in r and (r[f'emitidas_{e}'] is not None or r[f'emitidas_{e}_t'] is not None):
                print(f"     {e}: emitidas {r[f'emitidas_{e}']} ({r[f'tipo_doc_{e}']} {r[f'doc_{e}']} v{r[f'versao_{e}']}, entrega {r[f'pub_{e}']}) -> {r[f'emitidas_{e}_t']} ({r[f'tipo_doc_{e}_t']} {r[f'doc_{e}_t']} v{r[f'versao_{e}_t']}, entrega {r[f'pub_{e}_t']})"
                      f" | tes {r[f'tes_{e}']} (doc {r[f'tes_doc_{e}']}) -> {r[f'tes_{e}_t']} (doc {r[f'tes_doc_{e}_t']}) | q {r[f'q_{e}']} -> {r[f'q_{e}_t']}")
