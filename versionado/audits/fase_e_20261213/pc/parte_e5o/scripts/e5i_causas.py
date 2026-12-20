"""E5i: causa de cada linha que muda entre a r3 (A) e a rodada com a chave (N). Lê comparacao/linhas_que_mudam.csv e e5g_r3/data/classes_e5g.csv.
Uso: e5i_causas.py <pacote A> <pacote N> <staging>. Cada linha recebe a primeira causa que vale, nesta ordem:
  travada_E5g            a linha estava entre as travadas da E5g na r3
  sem_tesouraria_antes   alguma classe não tinha documento de tesouraria na r3 e passou a ter
  referencia_mais_recente / referencia_mais_antiga / mesma_referencia_outra_quantidade / so_documento_ou_data
"""
import json, sys
from pathlib import Path
import polars as pl

A, N, E = Path(sys.argv[1]), Path(sys.argv[2]), Path(sys.argv[3])
S = E / 'causas'; S.mkdir(exist_ok=True)
c = pl.col
K2 = ['company_id', 'ano_mes']
L = pl.read_csv(E / 'comparacao/linhas_que_mudam.csv', infer_schema_length=None)
G = pl.read_csv(E / 'e5g_r3/data/classes_e5g.csv', infer_schema_length=None).filter((c('tabela') == 'v2_25') & c('trava_ajustada'))
tr = G.group_by(K2).agg(c('efeito_t2').sum().alias('efeito_e5g_rs'), pl.lit(True).alias('travada'))
L = L.join(tr, on=K2, how='left').with_columns(travada=c('travada').fill_null(False) & (c('finalidade') == 'mensal'))


def ou(f):
    return pl.any_horizontal([f(k).fill_null(False) for k in ('ON', 'PN')])


def doc(k): return c(f'tes_doc_{k}').is_null() & c(f'tes_doc_{k}__n').is_not_null()
def qtd(k): return (c(f'tes_{k}') - c(f'tes_{k}__n')).abs() > 0.5
def nova(k): return (c(f'tes_ref_original_{k}__n') > c(f'tes_ref_original_{k}')) & qtd(k)
def velha(k): return (c(f'tes_ref_original_{k}__n') < c(f'tes_ref_original_{k}')) & qtd(k)


L = L.with_columns(causa=pl.when(c('travada')).then(pl.lit('travada_E5g')).when(ou(doc)).then(pl.lit('sem_tesouraria_antes'))
                   .when(ou(nova)).then(pl.lit('referencia_mais_recente')).when(ou(velha)).then(pl.lit('referencia_mais_antiga'))
                   .when(ou(qtd)).then(pl.lit('mesma_referencia_outra_quantidade')).otherwise(pl.lit('so_documento_ou_data')))
ef = c('efeito_pct').abs()


def tab(x, by):
    return x.group_by(by).agg(
        linhas=pl.len(), companhias=c('company_id').n_unique(), efeito_rs_bi=(c('efeito_rs').sum() / 1e9).round(3), zero=(ef == 0).sum(),
        ate_01=((ef > 0) & (ef < .1)).sum(), de_01_a_1=((ef >= .1) & (ef < 1)).sum(), de_1_a_5=((ef >= 1) & (ef < 5)).sum(),
        acima_5=(ef >= 5).sum(), sem_valor=ef.is_null().sum()).sort(by)


tab(L.with_columns(ano=c('ano_mes').str.slice(0, 4)), ['finalidade', 'causa', 'ano']).write_csv(S / 'causa_por_ano.csv')
t = tab(L, ['finalidade', 'causa']); t.write_csv(S / 'causa_resumo.csv')
L.group_by('finalidade', 'causa', 'company_id').agg(
    linhas=pl.len(), de=c('ano_mes').min(), ate=c('ano_mes').max(), efeito_rs_bi=(c('efeito_rs').sum() / 1e9).round(4),
    efeito_min=c('efeito_pct').min(), efeito_max=c('efeito_pct').max()).sort(c('efeito_rs_bi').abs(), 'company_id', descending=[True, False]).write_csv(S / 'causa_por_companhia.csv')
L.select('company_id', 'finalidade', 'ano_mes', 'causa', 'efeito_pct', 'efeito_rs', 'efeito_e5g_rs',
         *[f'{x}_{k}{s}' for k in ('ON', 'PN') for x in ('tes', 'tes_doc', 'tes_ref_original') for s in ('', '__n')],
         'me_documental', 'me_documental__n', 'muda_fora_da_tesouraria').sort('company_id', 'finalidade', 'ano_mes').write_csv(S / 'linhas_com_causa.csv')

J = pl.read_parquet(N / 'dados/capitalizacao_documental.parquet').join(
    pl.read_parquet(A / 'dados/capitalizacao_documental.parquet'), on=['company_id', 'finalidade', 'ano_mes'], suffix='_0')
T = pl.read_parquet(N / 'dados/acoes_docs_tesouraria.parquet').with_columns(c('doc_id').cast(pl.String), c('data_ref').cast(pl.String))
m = J
for k in ('ON', 'PN'):
    b = T.filter(c('especie') == k).select('company_id', c('doc_id').alias(f'tes_doc_{k}'), c('data_ref').alias(f'r_{k}'), c('tesouraria').alias(f'saldo_{k}')) \
        .unique(['company_id', f'tes_doc_{k}', f'r_{k}'])
    m = m.with_columns(c(f'tes_doc_{k}').cast(pl.String), c(f'tes_ref_original_{k}').cast(pl.String).alias(f'r_{k}')) \
        .join(b, on=['company_id', f'tes_doc_{k}', f'r_{k}'], how='left')
# o mesmo saldo descontado na ON e na PN, cada um de um documento
du = m.filter((c('tes_doc_ON') != c('tes_doc_PN')) & (c('saldo_ON') > 0) & (c('saldo_ON') == c('saldo_PN'))).select(
    'company_id', 'finalidade', 'ano_mes', 'saldo_ON', 'tes_doc_ON', 'tes_doc_PN', 'r_ON', 'r_PN', 'tes_ON', 'tes_PN', 'tes_ON_0', 'tes_PN_0',
    'me_documental_0', 'me_documental', 'mktcap_serie_v2').sort('company_id', 'finalidade', 'ano_mes')
du.write_csv(S / 'mesmo_saldo_nas_duas_classes.csv')
z = J.filter((c('tes_ON') >= 0.3 * c('emitidas_ON')) & (c('emitidas_ON') > 0) & ~(c('tes_ON_0') >= 0.3 * c('emitidas_ON_0')).fill_null(False)).select(
    'company_id', 'finalidade', 'ano_mes', 'tes_doc_ON', 'tes_ON', 'emitidas_ON', 'me_documental_0', 'me_documental', 'mktcap_serie_v2').sort('company_id', 'finalidade', 'ano_mes')
z.write_csv(S / 'tesouraria_acima_de_30pct_nova.csv')
# linhas que passam de valor para nulo ou zero, ou o contrário
gp = J.filter((c('me_documental').is_null() != c('me_documental_0').is_null()) | ((c('me_documental') == 0) != (c('me_documental_0') == 0))).select(
    'company_id', 'finalidade', 'ano_mes', 'me_documental_0', 'me_documental', 'mktcap_serie_v2', 'estado_ON_0', 'estado_ON', 'estado_PN_0', 'estado_PN',
    'emitidas_ON', 'tes_ON', 'tes_doc_ON', 'doc_PN', 'tes_doc_PN_0', 'tes_doc_PN').sort('company_id', 'finalidade', 'ano_mes')
gp.write_csv(S / 'linhas_que_ganham_ou_perdem_valor.csv')
v = J.filter((c('finalidade') == 'mensal') & (c('me_documental') != c('me_documental_0')) & (c('mktcap_serie_v2') > 0)).with_columns(
    d=(c('me_documental') / c('mktcap_serie_v2') - 1).abs(), a=(c('me_documental_0') / c('mktcap_serie_v2') - 1).abs())
M = L.filter(c('finalidade') == 'mensal'); tv = M.filter(c('travada'))
periodo = [pl.len(), c('ano_mes').min().alias('de'), c('ano_mes').max().alias('ate')]
res = {
    'linhas_por_causa': t.to_dicts(), 'mensal_total_rs_bi': M['efeito_rs'].sum() / 1e9,
    'travadas_na_r3': tr.height, 'travadas_com_linha_mudada': tv.height, 'travadas_efeito_cadeia_rs_bi': tv['efeito_rs'].sum() / 1e9,
    'travadas_efeito_previsto_e5g_rs_bi': tr['efeito_e5g_rs'].sum() / 1e9,
    'travadas_diferenca_por_companhia_rs_bi': tv.group_by('company_id').agg(((c('efeito_rs') - c('efeito_e5g_rs').fill_null(0)).sum() / 1e9).alias('dif'))
    .sort(c('dif').abs(), descending=True).head(8).to_dicts(),
    'travadas_classes_sem_preco_na_e5g': G.filter(c('efeito_t2').is_null()).height,
    'fora_da_tesouraria': L.filter(c('muda_fora_da_tesouraria')).group_by('finalidade', 'company_id').len().sort('company_id', 'finalidade').to_dicts(),
    'mesmo_saldo_nas_duas_classes': du.group_by('company_id', 'finalidade').agg(periodo).sort('company_id', 'finalidade').to_dicts(),
    'tes_acima_30pct_nova': z.group_by('company_id', 'finalidade').agg(periodo).sort('company_id', 'finalidade').to_dicts(),
    'serie_v2': {'linhas': v.height, 'aproxima': v.filter(c('d') < c('a') - 1e-9).height, 'afasta': v.filter(c('d') > c('a') + 1e-9).height}}
(S / 'resumo_causas.json').write_text(json.dumps(res, ensure_ascii=False, indent=1, default=str), encoding='utf8', newline='\n')
print(json.dumps(res, ensure_ascii=False, indent=1, default=str))
for r in du.to_dicts():
    print('saldo duplo', r)
