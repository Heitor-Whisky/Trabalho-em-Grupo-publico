"""E5a passo 2: o veredito automático (provas_e5a.csv) contra o registro do master 145c3c9 (versionado/live/capitalizacao), por documento e classe.

Registro: conferidos.json tesouraria_conferida -> certa (todas as entradas dizem "certa como está"; a entrada é por documento e vale para as
classes dele); erro_provado.csv, camadas conferencia_t1_20261211 e conferencia_t2_20261211 (as que tratam da tesouraria das T1/T2). Essas linhas
não são todas escala trocada: a causa de cada companhia está no mapa CAUSA abaixo, lida do motivo (e conferida pelo script: toda companhia das duas
camadas precisa estar no mapa). Documento = o número depois do tipo ("ITR 17420 v1 ..."); classe = a do motivo ("...): ON: ...").
Uso: python e5a_2_comparar.py <pasta e5a> (lê registro/ e saida/, escreve comparacao/)"""
import json, re, sys
from pathlib import Path
import polars as pl
c = pl.col
E = Path(sys.argv[1]); S = E / 'saida'; O = E / 'comparacao'; O.mkdir(exist_ok=True)
T1 = Path('C:/motor_execucoes/conferencia_t1_20261211/saida')
CAUSA = {  # companhia -> causa da linha do erro provado (camadas T1 e T2), lida do motivo
    'BR_CVM_016390': 'escala_trocada', 'BR_CVM_019615': 'escala_trocada', 'BR_CVM_022055': 'escala_trocada', 'BR_CVM_022454': 'escala_trocada',
    'BR_CVM_016616': 'escala_trocada', 'BR_CVM_011991': 'escala_trocada',
    'BR_CVM_019100': 'escala_trocada_contraria', 'BR_CVM_019909': 'escala_trocada_contraria', 'BR_CVM_020044': 'escala_trocada_contraria',
    'BR_CVM_025070': 'outra_causa:valor_em_reais_como_quantidade', 'BR_CVM_021393': 'outra_causa:tesouraria_igual_as_emitidas',
    'BR_CVM_008753': 'outra_causa:posicao_superada', 'BR_CVM_011312': 'outra_causa:posicao_superada'}
ep = pl.read_csv(E / 'registro/erro_provado.csv', infer_schema_length=0)
t = ep.filter(c('camada').is_in(['conferencia_t1_20261211', 'conferencia_t2_20261211']))
assert set(t['company_id']) == set(CAUSA), set(t['company_id']) ^ set(CAUSA)
t = t.with_columns(c('documento').str.split(' ').list.get(1).alias('doc'),
                   c('motivo').str.extract(r'\):\s*(ON|PN)[A-Z]?:', 1).alias('classe'),
                   c('company_id').replace_strict(CAUSA).alias('registro'))
assert t['classe'].null_count() == 0 and t['doc'].str.contains(r'^\d+$').all()
reg_ep = t.group_by('company_id', 'doc', 'classe').agg(c('registro').unique(), c('camada').unique(), pl.len().alias('linhas_erro_provado'),
                                                         c('ano_mes').min().alias('de'), c('ano_mes').max().alias('ate'))
assert (reg_ep['registro'].list.len() == 1).all()
reg_ep = reg_ep.with_columns(c('registro').list.first(), c('camada').list.join('|'))
conf = json.load(open(E / 'registro/conferidos.json', encoding='utf8'))['tesouraria_conferida']
assert all('certa' in x['motivo'][:200] for x in conf)
reg_cf = pl.DataFrame([{'company_id': x['company_id'], 'doc': str(x['documento']), 'registro_cf': 'certa',
                        'camada_cf': 'conferidos T2' if 'T2' in x['motivo'][:60] else 'conferidos T1'} for x in conf])

pv = pl.read_csv(S / 'provas_e5a.csv', infer_schema_length=0)
pend = pl.read_csv(T1 / 'docs_pendentes.csv', infer_schema_length=0).select('company_id', c('documento').alias('doc'), 'classe',
                                                                           c('linhas_v15_3').cast(pl.Int64), c('linhas_v2_24_bruta').cast(pl.Int64))
# controle: as linhas mensais de docs_pendentes somam as pendentes da lista de cada tabela (669 e 676; as outras 13 o master já resolvia)
tot = {n: pl.read_csv(T1 / f'lista_{n}.csv', infer_schema_length=0).filter(c('pendente') == 'true').height for n in ('v15_3', 'v2_24_bruta')}
assert pend['linhas_v15_3'].sum() == tot['v15_3'] and pend['linhas_v2_24_bruta'].sum() == tot['v2_24_bruta'], (pend.sum(), tot)
x = (pv.rename({'documento': 'doc'}).join(reg_ep, on=['company_id', 'doc', 'classe'], how='left').join(reg_cf, on=['company_id', 'doc'], how='left'))
x = x.with_columns(pl.when(c('registro').is_not_null() & c('registro_cf').is_not_null()).then(pl.lit('conflito_no_registro'))
                   .when(c('registro').is_not_null()).then(c('registro')).when(c('registro_cf').is_not_null()).then(c('registro_cf'))
                   .otherwise(pl.lit('fora_do_registro')).alias('registro_master'))
t1 = pl.read_csv(T1 / 'provas_documentos.csv', infer_schema_length=0).select('papel', 'company_id', c('documento').alias('doc'), 'classe',
                                                                             c('p2').alias('balanco_t1'), c('p3').alias('fre_t1'), c('veredito').alias('veredito_t1'),
                                                                             c('causa').alias('causa_t1'))
x = x.join(t1, on=['papel', 'company_id', 'doc', 'classe'], how='left')
x.write_csv(O / 'veredito_e_registro.csv')

sus = x.filter(c('papel') == 'suspeito').join(pend, on=['company_id', 'doc', 'classe'], how='left')
assert sus.height == pend.height and sus['linhas_v15_3'].null_count() == 0
tab = (sus.group_by('veredito', 'registro_master').agg(c('linhas_v15_3').sum(), c('linhas_v2_24_bruta').sum(), c('doc').n_unique().alias('documentos'),
                                                      pl.len().alias('pares_doc_classe')).sort('veredito', 'registro_master'))
tab.write_csv(O / 'tabela_veredito_x_registro.csv')
print(tab)
print('total', sus['linhas_v15_3'].sum(), sus['linhas_v2_24_bruta'].sum())
cols = ['papel', 'company_id', 'doc', 'classe', 'tipo', 'dt_refer', 'tesouraria', 'emitidas', 'veredito', 'causa', 'registro_master', 'veredito_t1',
        'balanco', 'balanco_t1', 'fre', 'fre_t1', 'custo_como_esta', 'custo_alternativa', 'faixa_lo', 'faixa_hi', 'fre_decisivas',
        'veredito_com_15_1', 'veredito_tes_ref']
def opostos(a, b):
    return ((a == 'certa') & b.str.starts_with('escala_trocada')) | (a.str.starts_with('escala_trocada') & (b == 'certa'))
disc = sus.filter(opostos(c('veredito'), c('registro_master')))
disc.select(cols + ['linhas_v15_3', 'linhas_v2_24_bruta']).write_csv(O / 'discordancias_certa_x_trocada.csv')
semp = sus.filter(c('veredito') == 'sem_prova')
semp.select(cols + ['linhas_v15_3', 'linhas_v2_24_bruta']).write_csv(O / 'sem_prova.csv')
outros = sus.filter((c('veredito') != c('registro_master').str.replace(r':.*', '')) & ~opostos(c('veredito'), c('registro_master')) & (c('veredito') != 'sem_prova'))
outros.select(cols + ['linhas_v15_3', 'linhas_v2_24_bruta']).write_csv(O / 'outras_diferencas.csv')
# vizinhos do erro contrário: decidir chama de escala_trocada o lado da alternativa (x1000), que aqui é o erro contrário
viz = x.filter(c('papel') == 'vizinho').with_columns(c('veredito').replace({'escala_trocada': 'escala_trocada_contraria'}).alias('veredito_vizinho'))
viz.select(cols[:9] + ['veredito_vizinho'] + cols[9:]).write_csv(O / 'vizinhos.csv')
print(viz.group_by('veredito_vizinho', 'registro_master').len().sort('veredito_vizinho'))
# regressão contra a T1: mesma regra e mesmos insumos no balanço; o FRE difere pelo que o passo 1b fazia e decidir não faz
reg = x.with_columns(c('balanco_t1').replace({'sem_balanco': 'sem_conta'}).alias('balanco_t1_n'))
dif_b = reg.filter(c('balanco_t1_n').is_not_null() & (c('balanco') != c('balanco_t1_n')))
dif_b.select(cols).write_csv(O / 'regressao_balanco_diferente_da_t1.csv')
dif_f = reg.filter(c('fre_t1').is_not_null() & (c('fre') != c('fre_t1')))
dif_f.select(cols).write_csv(O / 'regressao_fre_diferente_da_t1.csv')
dif_v = reg.filter(c('veredito_t1').is_not_null() & (c('veredito').str.replace('escala_trocada', 'X') != c('veredito_t1').str.replace(r'escala_trocada(_contraria)?', 'X')))
dif_v.select(cols + ['causa_t1']).write_csv(O / 'regressao_veredito_diferente_da_t1.csv')
print('balanço diferente da T1', dif_b.height, '| FRE diferente', dif_f.height, '| veredito diferente', dif_v.height)
print(dif_f.group_by('fre_t1', 'fre').len().sort('len', descending=True))
print(dif_v.group_by('papel', 'veredito_t1', 'veredito').len())
# variantes
for v in ('veredito_com_15_1', 'veredito_tes_ref'):
    d = x.filter(c(v).is_not_null() & (c(v) != c('veredito')))
    d.select(cols + ['fre_com_15_1', 'fre_decisivas_com_15_1', 'tes_ref', 'fre_tes_ref', 'fre_decisivas_tes_ref', 'causa_com_15_1', 'causa_tes_ref'])\
        .write_csv(O / f'variante_{v.replace("veredito_", "")}.csv')
    print(v, 'muda', d.height, d.select('company_id', 'doc', 'classe', 'veredito', v).rows())
# casos pedidos
casos = x.filter(c('doc').is_in(['88803', '90940', '17420', '67652', '146030']) | c('company_id').is_in(['BR_CVM_016616', 'BR_CVM_011991']))
casos.select(cols + ['causa_com_15_1', 'fre_decisivas_com_15_1', 'balanco_contas', 'tesouraria_outra_classe_imputada']).sort('company_id', 'dt_refer')\
    .write_csv(O / 'casos_pedidos.csv')
print(casos.group_by('company_id', 'papel', 'veredito', 'veredito_com_15_1', 'registro_master').len().sort('company_id'))
json.dump({'tabela': tab.to_dicts(), 'linhas': {'v15_3': int(sus['linhas_v15_3'].sum()), 'v2_24_bruta': int(sus['linhas_v2_24_bruta'].sum())},
           'discordancias_certa_x_trocada': disc.height, 'sem_prova': semp.height, 'outras_diferencas': outros.height,
           'regressao': {'balanco': dif_b.height, 'fre': dif_f.height, 'veredito': dif_v.height}},
          open(O / 'comparacao_e5a.json', 'w', encoding='utf8'), ensure_ascii=False, indent=1)
