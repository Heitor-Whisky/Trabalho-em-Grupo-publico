"""E5ap: prova do PR 141 (385e4f75, preço na base do mês na v2_08) contra a _e5ao (ef6d5309) e a _e5am (PR 140). Só leitura.
1) capitalizacao_documental igual fora de mktcap_serie_v2; 2) linhas com preco_ajustado_por_evento em referencia/mktcap_mensal e efeito no e04;
3) alertas (limite 2,0) contra a _e5am e a _e5ao; 4) 017450, 012572 e 012319: âncoras em volta do evento (referencia/conferencia_ancoras) e eventos do razão.
Uso: e5ap_comparar.py <pacote_e5am> <pacote_e5ao> <pacote_e5ap> <saida>"""
import sys, os, math
from datetime import date
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(300); pl.Config.set_tbl_cols(40); pl.Config.set_tbl_width_chars(320); pl.Config.set_fmt_str_lengths(50); pl.Config.set_fmt_float("full")
c = pl.col
PM, PO, PP, OUT = sys.argv[1:5]
os.makedirs(OUT, exist_ok=True)
K = ['company_id', 'ano_mes', 'finalidade']
LIM = 2.0          # DETECTOR_RAZAO_SERIE (versionado/live/capitalizacao/regras.json) e REFERENCE_CAP_RATIO (marketdata/validation/research_gate.py)
CD = '/dados/capitalizacao_documental.parquet'
M, O, P = (pl.read_parquet(p + CD) for p in (PM, PO, PP))


def iguais_fora(a, b, nome, fora):
    print(f'\n### 1. capitalizacao_documental: _e5ap contra {nome}')
    print('linhas:', a.height, b.height, '| colunas só em', nome, sorted(set(a.columns) - set(b.columns)), '| só na _e5ap:', sorted(set(b.columns) - set(a.columns)))
    j = a.join(b, on=K, how='full', coalesce=True, suffix='_p', validate='1:1')
    print('chaves só de um lado:', j.filter(pl.any_horizontal(c(k).is_null() for k in K)).height)
    dif = {}
    for col in [x for x in a.columns if x in b.columns and x not in K]:
        n = j.select((~c(col).eq_missing(c(col + '_p'))).sum()).item()
        if n:
            dif[col] = n
    print('colunas com célula diferente:', dif)
    print('fora de', fora, ':', {k: v for k, v in dif.items() if k not in fora} or 'nenhuma')
    return j


jo = iguais_fora(O, P, '_e5ao', ['mktcap_serie_v2'])
jm = iguais_fora(M.with_columns(c('mktcap_serie_v2').alias('mktcap_serie_sem_curados')), P, '_e5am (com mktcap_serie_sem_curados = a série da _e5am)', ['mktcap_serie_v2'])

# 2. linhas ajustadas
print('\n### 2. referencia/mktcap_mensal: linhas com preco_ajustado_por_evento')
RP = pl.read_parquet(PP + '/camada_dados/referencia/mktcap_mensal.parquet'); RO = pl.read_parquet(PO + '/camada_dados/referencia/mktcap_mensal.parquet')
print('colunas novas:', sorted(set(RP.columns) - set(RO.columns)), '| linhas:', RO.height, RP.height)
aj = RP.filter(c('preco_ajustado_por_evento'))
print('linhas ajustadas:', aj.height, '| companhias:', aj['company_id'].n_unique())
kk = ['company_id', 'ano_mes']
rr = RO.select(*kk, c('mktcap_total').alias('ref_total_e5ao')).join(RP.select(*kk, c('mktcap_total').alias('ref_total_e5ap'), 'preco_ajustado_por_evento'), on=kk, how='full', coalesce=True)
outras = rr.filter(~c('preco_ajustado_por_evento').fill_null(False), ~c('ref_total_e5ao').eq_missing(c('ref_total_e5ap')))
print('mktcap_serie_sem_curados da _e5ap igual, exata, à da _e5ao em todas as linhas:', jo.select(c('mktcap_serie_sem_curados').eq_missing(c('mktcap_serie_sem_curados_p')).all()).item())
print('linhas não ajustadas cujo mktcap_total muda:', outras.height); print(outras.head(20))
e04 = jo.select(*K, 'me_documental', c('mktcap_serie_v2').alias('serie_e5ao'), c('mktcap_serie_v2_p').alias('serie_e5ap'))
x = aj.select(*kk, 'ticker_mais_liquido', 'preco_mais_liquida', 'ticker_ON', 'fechamento_ON', 'dias_desde_ultimo_negocio_ON', 'ticker_PN', 'fechamento_PN', 'dias_desde_ultimo_negocio_PN').join(
    rr.select(*kk, 'ref_total_e5ao', 'ref_total_e5ap'), on=kk, how='left').join(e04, on=kk, how='left').with_columns(
    (c('serie_e5ao') / c('me_documental')).log().abs().alias('absln_antes'), (c('serie_e5ap') / c('me_documental')).log().abs().alias('absln_depois')).with_columns(
    pl.when(c('absln_depois') < c('absln_antes') - 1e-12).then(pl.lit('aproxima')).when(c('absln_depois') > c('absln_antes') + 1e-12).then(pl.lit('afasta'))
    .when(c('absln_depois').is_null() | c('absln_antes').is_null()).then(pl.lit('sem_e04')).otherwise(pl.lit('igual')).alias('efeito'),
    ((c('serie_e5ap') / c('me_documental') - 1).abs() < 0.01).alias('depois_a_1pct'), (c('serie_e5ao') / c('me_documental')).alias('serie_sobre_me_antes'),
    (c('serie_e5ap') / c('me_documental')).alias('serie_sobre_me_depois'), (c('absln_depois') - c('absln_antes') > math.log(1.01)).alias('piora_mais_1pct')).sort(*kk, 'finalidade')
x.write_csv(OUT + '/e5ap_linhas_ajustadas.csv')
print(x.select(*kk, 'finalidade', 'ticker_mais_liquido', 'ref_total_e5ao', 'ref_total_e5ap', 'me_documental', 'serie_e5ao', 'serie_e5ap', 'serie_sobre_me_antes', 'serie_sobre_me_depois', 'efeito', 'depois_a_1pct', 'piora_mais_1pct'))
print('pioram mais de 1%:'); print(x.filter(c('piora_mais_1pct')).select(*kk, 'finalidade', 'ticker_mais_liquido', 'preco_mais_liquida', 'ticker_ON', 'fechamento_ON', 'dias_desde_ultimo_negocio_ON', 'ticker_PN', 'fechamento_PN', 'dias_desde_ultimo_negocio_PN', 'me_documental', 'serie_e5ao', 'serie_e5ap', 'serie_sobre_me_antes', 'serie_sobre_me_depois'))
print('efeito:', x['efeito'].value_counts().sort('efeito').rows())
print('depois a 1% do e04:', x['depois_a_1pct'].value_counts().sort('depois_a_1pct').rows(), '| antes a 1%:', ((x['serie_sobre_me_antes'] - 1).abs() < 0.01).value_counts().sort('serie_sobre_me_antes').rows())
ch = jo.filter(~c('mktcap_serie_v2').eq_missing(c('mktcap_serie_v2_p')))
print('linhas do e04 em que mktcap_serie_v2 muda contra a _e5ao:', ch.height, '| fora das linhas ajustadas:', ch.join(aj.select(*kk), on=kk, how='anti').height)

# 3. alertas


def alerta(df, s):
    me, v = c('me_documental'), c(s)
    return df.filter((me > 0) & (v > 0) & ((me / v > LIM) | (v / me > LIM)))


print('\n### 3. alertas, limite', LIM, 'vezes')
for base, j in (('_e5am', jm), ('_e5ao', jo)):
    for nome, filtro in (('serie_diverge (mensal)', c('finalidade') == 'mensal'), ('capitalizacao_referencia (formação)', c('finalidade') != 'mensal')):
        jj = j.filter(filtro)
        a0, b0 = alerta(jj, 'mktcap_serie_v2').select(K), alerta(jj, 'mktcap_serie_v2_p').select(K)
        so, no = a0.join(b0, on=K, how='anti'), b0.join(a0, on=K, how='anti')
        print(f'{nome}, contra {base}: antes {a0.height} | _e5ap {b0.height} | somem {so.height} | novos {no.height}')
        if base == '_e5am':
            tag = 'mensal' if 'mensal' in nome else 'formacao'
            for lado, df in (('somem', so), ('novos', no)):
                y = jj.join(df, on=K).select(*K, 'me_documental', 'mktcap_serie_v2', 'mktcap_serie_v2_p', (c('mktcap_serie_v2_p') / c('me_documental')).alias('e5ap_sobre_me')).sort(K)
                y.write_csv(OUT + f'/e5ap_alerta_{tag}_{lado}_contra_e5am.csv')
                if lado == 'novos':
                    print('  novos:'); print(y)
                else:
                    print('  somem por companhia:', y.group_by('company_id').agg(pl.len()).sort('len', descending=True).head(15).rows())
        else:
            if so.height or no.height:
                print('  somem:', so.sort(K).rows()); print('  novos:', no.sort(K).rows())

# 4. três casos
print('\n### 4. âncoras em volta do evento')
CA = pl.read_parquet(PP + '/camada_dados/referencia/conferencia_ancoras.parquet')
print('conferencia_ancoras:', CA.height, CA.columns)
EV = pl.read_parquet(PP + '/dados/eventos_especie.parquet'); CAM = pl.read_parquet(PP + '/camada_dados/dados/eventos.parquet')
DES = pl.read_parquet(PP + '/camada_dados/referencia/eventos_desmentidos.parquet')
datas = [k for k, t in CA.schema.items() if t == pl.Date]
print('colunas de data:', datas)
for cid, d0, d1, m0, m1 in (('BR_CVM_017450', date(2014, 6, 1), date(2018, 6, 30), '2015-07', '2017-05'), ('BR_CVM_012572', date(2022, 6, 1), date(2024, 6, 30), '2023-06', '2024-01'),
                            ('BR_CVM_012319', date(2018, 1, 1), date(2019, 12, 31), '2018-08', '2019-04')):
    print(f'\n##### {cid}')
    print('eventos do razão:'); print(EV.filter(c('company_id') == cid, c('data_ex').is_between(d0, d1)).sort('data_ex'))
    print('eventos da camada:'); print(CAM.filter(c('company_id') == cid).select('classe', 'data_ex', 'razao', 'label', 'fonte', 'status').sort('data_ex', nulls_last=True))
    print('desmentidos:'); print(DES.filter(c('company_id') == cid))
    print('conferencia_ancoras:'); print(CA.filter(c('company_id') == cid, pl.any_horizontal(c(k).is_between(d0, d1) for k in datas)).sort(datas[0]))
    print('mktcap_mensal da referência (_e5ap):'); print(RP.filter(c('company_id') == cid, c('ano_mes').is_between(pl.lit(m0), pl.lit(m1))).select('ano_mes', 'company_id', 'entidade_acoes', 'mktcap_total',
        'ticker_mais_liquido', 'ticker_ON', 'fechamento_ON', 'acoes_ON', 'ticker_PN', 'fechamento_PN', 'acoes_PN', 'marcas').sort('ano_mes'))
    print('e04 (documento e quantidades):'); print(P.filter(c('company_id') == cid, c('finalidade') == 'mensal', c('ano_mes').is_between(pl.lit(m0), pl.lit(m1))).select(
        'ano_mes', 'doc_ON', 'tipo_doc_ON', 'ref_efetiva_ON', 'emitidas_ON', 'p_ON', 'doc_PN', 'tipo_doc_PN', 'emitidas_PN', 'p_PN').sort('ano_mes'))
    print('e04 e séries:'); print(jm.filter(c('company_id') == cid, c('finalidade') == 'mensal', c('ano_mes').is_between(pl.lit(m0), pl.lit(m1))).select(
        'ano_mes', 'me_documental', c('mktcap_serie_v2').alias('serie_e5am'), c('mktcap_serie_v2_p').alias('serie_e5ap'), (c('mktcap_serie_v2_p') / c('me_documental')).alias('e5ap_sobre_me')).sort('ano_mes'))
