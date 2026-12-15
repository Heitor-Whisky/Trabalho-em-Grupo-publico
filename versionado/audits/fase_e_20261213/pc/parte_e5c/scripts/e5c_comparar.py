"""E5c (igual à E5b), comparação: o que o gerador propõe no modo sem_registro contra o que a T1 e a T2 registraram à mão no master (camadas
conferencia_t1_20261211 e conferencia_t2_20261211 do erro_provado.csv e a tesouraria_conferida do conferidos.json, no worktree dc27b42).
(a) certa proposta x tesouraria_conferida, por documento; (b) escala_trocada proposta x erro provado T1/T2, por mês, o depois a 0,01%;
(c) o que fica para leitura e o que o registro tem; (d) Metisa 7355 e Oi 82968; (e) os 4 da variante tes_ref da E5a. Linhas mensais das duas tabelas
pelas pendentes do modo (pendentes_<tabela>.csv). Uso: python e5b_comparar.py <pasta de trabalho>"""
import json, sys
from pathlib import Path
import polars as pl
c = pl.col
W = Path(sys.argv[1]); S = W / 'data' / 'sem_registro'; O = W / 'comparacao'; O.mkdir(exist_ok=True)
REG = Path('C:/motor_execucoes/wt_e5b_codigo/versionado/live/capitalizacao')
MAO = ['conferencia_t1_20261211', 'conferencia_t2_20261211']
CAUSA = {  # a causa de cada companhia das camadas T1/T2, lida do motivo (a mesma da E5a)
    'BR_CVM_016390': 'escala_trocada', 'BR_CVM_019615': 'escala_trocada', 'BR_CVM_022055': 'escala_trocada', 'BR_CVM_022454': 'escala_trocada',
    'BR_CVM_016616': 'escala_trocada', 'BR_CVM_011991': 'escala_trocada',
    'BR_CVM_019100': 'escala_trocada_contraria', 'BR_CVM_019909': 'escala_trocada_contraria', 'BR_CVM_020044': 'escala_trocada_contraria',
    'BR_CVM_025070': 'outra_causa:valor_em_reais_como_quantidade', 'BR_CVM_021393': 'outra_causa:tesouraria_igual_as_emitidas',
    'BR_CVM_008753': 'outra_causa:posicao_superada', 'BR_CVM_011312': 'outra_causa:posicao_superada'}
ep = pl.read_csv(REG / 'erro_provado.csv', infer_schema_length=0)
mao = ep.filter(c('camada').is_in(MAO)).with_columns(c('company_id').replace_strict(CAUSA).alias('causa_registro'))
conf = json.load(open(REG / 'conferidos.json', encoding='utf8'))['tesouraria_conferida']
conf = pl.DataFrame([{'company_id': x['company_id'], 'documento': str(x['documento'])} for x in conf])
V = pl.read_csv(S / 'vereditos.csv', infer_schema_length=0)
pend = pl.concat([pl.read_csv(S / f'pendentes_{n}.csv', infer_schema_length=0).with_columns(pl.lit(n).alias('tabela')) for n in ('v15_3', 'v2_24_bruta')])
lin = pend.group_by('company_id', 'documento', 'classe').agg((c('tabela') == 'v15_3').sum().alias('linhas_v15_3'),
                                                             (c('tabela') == 'v2_24_bruta').sum().alias('linhas_v2_24_bruta'))
V = V.join(lin, on=['company_id', 'documento', 'classe'], how='left')
out = {}


def soma(df, nome):
    return {'pares': df.height, 'documentos': df.select('company_id', 'documento').unique().height,
            'linhas_v15_3': int(df['linhas_v15_3'].sum() or 0), 'linhas_v2_24_bruta': int(df['linhas_v2_24_bruta'].sum() or 0)}


# (a) certa x tesouraria_conferida (o documento entra inteiro: todas as classes pendentes certa)
prop = json.load(open(S / 'tesouraria_conferida_proposta.json', encoding='utf8'))['tesouraria_conferida']
prop = pl.DataFrame([{'company_id': x['company_id'], 'documento': x['documento']} for x in prop])
Vd = V.join(prop.with_columns(pl.lit(True).alias('proposta')), on=['company_id', 'documento'], how='left') \
      .join(conf.with_columns(pl.lit(True).alias('conferida')), on=['company_id', 'documento'], how='left') \
      .with_columns(c('proposta').fill_null(False), c('conferida').fill_null(False))
a = {'proposta_e_conferida': soma(Vd.filter(c('proposta') & c('conferida')), ''),
     'so_proposta': soma(Vd.filter(c('proposta') & ~c('conferida')), ''),
     'so_conferida': soma(Vd.filter(~c('proposta') & c('conferida')), '')}
Vd.filter(c('proposta') != c('conferida')).select('company_id', 'documento', 'classe', 'tipo', 'veredito', 'causa', 'proposta', 'conferida',
                                                   'linhas_v15_3', 'linhas_v2_24_bruta').sort('company_id', 'documento').write_csv(O / 'a_certa_x_conferida_diferencas.csv')
out['a_certa_x_tesouraria_conferida'] = a

# (b) escala_trocada x erro provado T1/T2, mês a mês
pm = pl.read_csv(S / 'erro_provado_proposto.csv', infer_schema_length=0)
j = pm.select('company_id', 'ano_mes', c('antes').alias('antes_gerador'), c('depois').alias('depois_gerador')).join(
    mao.select('company_id', 'ano_mes', 'camada', 'causa_registro', c('antes').alias('antes_registro'), c('depois').alias('depois_registro'), 'motivo'),
    on=['company_id', 'ano_mes'], how='full', coalesce=True)
j = j.with_columns(((c('depois_gerador').cast(pl.Float64) / c('depois_registro').cast(pl.Float64) - 1).abs() * 100).alias('dif_pct'))
j = j.with_columns(pl.when(c('depois_gerador').is_null()).then(pl.lit('so_registro')).when(c('depois_registro').is_null() & c('camada').is_null())
                   .then(pl.lit('so_gerador')).when(c('dif_pct') <= 0.01).then(pl.lit('bate')).otherwise(pl.lit('nao_bate')).alias('situacao'))
j.sort('company_id', 'ano_mes').drop('motivo').write_csv(O / 'b_erro_provado_gerador_x_registro.csv')
out['b_escala_trocada_x_erro_provado'] = {s: {'linhas': n, 'por_causa_do_registro': dict(j.filter(c('situacao') == s).group_by('causa_registro').len()
                                                                                         .sort('causa_registro').iter_rows())}
                                          for s, n in j.group_by('situacao').len().iter_rows()}
out['b_dif_max_pct_nas_que_batem'] = j.filter(c('situacao') == 'bate')['dif_pct'].max()

# (c) para leitura: o que o registro tem
pl_ = pl.read_csv(S / 'para_leitura.csv', infer_schema_length=0)
docs = pl_.filter(c('tipo') == 'documento').join(lin, on=['company_id', 'documento', 'classe'], how='left')
meses_doc = pend.select('company_id', 'documento', 'classe', 'ano_mes').unique()
reg_mes = mao.select('company_id', 'ano_mes', 'causa_registro').unique()
cobre = meses_doc.join(reg_mes, on=['company_id', 'ano_mes'], how='inner').group_by('company_id', 'documento', 'classe') \
                 .agg(c('causa_registro').unique().sort().str.join('|').alias('erro_provado_registro'), pl.len().alias('meses_no_erro_provado'))
docs = docs.join(cobre, on=['company_id', 'documento', 'classe'], how='left').join(conf.with_columns(pl.lit(True).alias('conferida')),
                                                                                   on=['company_id', 'documento'], how='left')
docs = docs.with_columns(pl.when(c('conferida')).then(pl.lit('certa (tesouraria_conferida)')).when(c('erro_provado_registro').is_not_null())
                         .then(c('erro_provado_registro')).otherwise(pl.lit('nada')).alias('registro'))
docs.sort('company_id', 'documento').write_csv(O / 'c_para_leitura_x_registro.csv')
out['c_para_leitura'] = {'documentos_classe': {f'{v} | {r}': soma(g, '') for (v, r), g in docs.group_by('veredito', 'registro', maintain_order=True)},
                         'linhas_da_tabela_que_nao_reconciliam': pl_.filter(c('tipo') == 'linha').height}
pl_.filter(c('tipo') == 'linha').write_csv(O / 'c_linhas_para_leitura.csv')

# (d) e (e)
viz = pl.read_csv(S / 'vizinhos_tes_ref.csv', infer_schema_length=0)
casos = pl.concat([V.filter(c('documento').is_in(['7355', '82968'])).with_columns(pl.lit('suspeito').alias('papel')),
                   viz.with_columns(pl.lit('vizinho (fator 1000)').alias('papel'))], how='diagonal')
casos.select('papel', 'company_id', 'documento', 'classe', 'tipo', 'tes_ref', 'balanco', 'fre', 'fre_decisivas', 'veredito', 'causa') \
     .write_csv(O / 'd_e_metisa_oi_e_tes_ref.csv')
out['d_e'] = casos.select('papel', 'company_id', 'documento', 'classe', 'tes_ref', 'fre', 'veredito').rows()
out['modo_registro'] = json.load(open(W / 'data' / 'registro' / 'resumo.json', encoding='utf8'))
out['modo_sem_registro'] = json.load(open(S / 'resumo.json', encoding='utf8'))
json.dump(out, open(O / 'comparacao_e5c.json', 'w', encoding='utf8'), ensure_ascii=False, indent=1, default=str)
print(json.dumps(out, ensure_ascii=False, indent=1, default=str))
