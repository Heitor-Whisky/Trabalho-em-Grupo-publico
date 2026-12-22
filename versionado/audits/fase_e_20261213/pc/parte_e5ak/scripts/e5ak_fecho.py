"""E5ak, revisão: colunas que mudam na 016101 por mês; se as linhas de fator_ajuste das 6 companhias com ruído estão em conferencia/linhas (contra a 2.24) da E5ai e não da E5ak;
âncoras da tesouraria nos meses com marca e tesouraria zero (021490 2023-04 e 2024-04, 012696 2020-08). Uso: e5ak_fecho.py <pacote_e5ai> <pacote_e5ak> <saidas_e5ak>"""
import sys
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(60); pl.Config.set_tbl_cols(20); pl.Config.set_tbl_width_chars(240); pl.Config.set_fmt_float("full"); pl.Config.set_fmt_str_lengths(60)
c = pl.col
PA, PB, S = sys.argv[1:4]
cel = pl.read_csv(S + '/e5ak_celulas_que_mudam.csv', infer_schema_length=0).filter(c('company_id') == 'BR_CVM_016101')
print('016101, colunas que mudam por mês:'); print(cel.group_by('ano_mes', 'finalidade').agg(c('coluna').sort().str.join(', ')).sort('ano_mes'))
print(cel.filter(c('coluna').str.starts_with('leitura_descartada') | c('coluna').str.starts_with('evidencia') | c('coluna').str.starts_with('anchor')))
CIAS = ['BR_CVM_010456', 'BR_CVM_011975', 'BR_CVM_012572', 'BR_CVM_016101', 'BR_CVM_017973', 'BR_CVM_022470']
for rel in ('conferencia/linhas/camada__base_diaria.parquet', 'conferencia/linhas/dados__base_mestre_diaria.parquet'):
    n = [pl.read_parquet(f'{p}/{rel}', columns=['company_id', 'lado']).filter(c('company_id').is_in(CIAS)).height for p in (PA, PB)]
    t = [pl.read_parquet(f'{p}/{rel}', columns=['company_id']).height for p in (PA, PB)]
    print(f'{rel}: entradas das 6 companhias E5ai {n[0]} | E5ak {n[1]} || total E5ai {t[0]} | E5ak {t[1]}')
# a camada da E5ak contra a 2.24 nas 6 companhias: fator_ajuste exato igual?
ref = 'C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho Fama 3 Fatores/ff3_v2_24/camada_dados/dados/base_diaria.parquet'
k = ['data', 'company_id', 'ticker']
r = pl.read_parquet(ref, columns=k + ['fator_ajuste']).filter(c('company_id').is_in(CIAS))
for nome, p in (('E5ai', PA), ('E5ak', PB)):
    x = pl.read_parquet(f'{p}/camada_dados/dados/base_diaria.parquet', columns=k + ['fator_ajuste']).filter(c('company_id').is_in(CIAS)).join(r, on=k, suffix='_224')
    print(f'{nome} contra a 2.24, 6 companhias: linhas {x.height}, fator_ajuste diferente (exato) {x.filter(~c("fator_ajuste").eq_missing(c("fator_ajuste_224"))).height}')
cd = pl.read_parquet(PB + '/dados/capitalizacao_documental.parquet')
cols = [x for x in ('ref_efetiva_tes_PN', 'tes_PN', 'tesouraria_data_prova_PN', 'n_eventos_repetidos_tes_PN', 'n_eventos_PN', 'n_eventos_repetidos_PN') if x in cd.columns]
print(cd.filter(((c('company_id') == 'BR_CVM_021490') & c('ano_mes').is_in(['2023-04', '2024-04'])) | ((c('company_id') == 'BR_CVM_012696') & (c('ano_mes') == '2020-08'))).select('company_id', 'ano_mes', 'finalidade', *cols))
print('colunas de tesouraria com data:', [x for x in cd.columns if 'tes' in x and ('ref' in x or 'data' in x) and x.endswith('_PN')])
