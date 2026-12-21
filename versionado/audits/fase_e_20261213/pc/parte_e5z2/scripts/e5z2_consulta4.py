"""E5z2, quarta consulta (pedidos da revisão): as 26 posições da cláusula 3 da E5z contra a E5z2; temporal da chave nova por posição;
024112 PN, 011312 2021, 002429 2020, 027910 PN; linhas do controle de 003549 e 016705.
Uso: e5z2_consulta4.py <controle _r27> <e5z2> <saída> <a_regras_simuladas.csv da E5z>"""
import sys; from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); c = pl.col
A, N, O = Path(sys.argv[1]) / 'dados', Path(sys.argv[2]) / 'dados', Path(sys.argv[3])
pl.Config.set_tbl_formatting('ASCII_MARKDOWN'); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(260); pl.Config.set_tbl_rows(200); pl.Config.set_fmt_str_lengths(56)
def p(t, x): print('\n###', t); print(x)
K = ['company_id', 'especie', 'tipo_doc', 'doc_id']
DN = pl.read_parquet(N / 'acoes_docs_tesouraria.parquet').with_columns(c('doc_id').cast(pl.String))
DA = pl.read_parquet(A / 'acoes_docs_tesouraria.parquet').with_columns(c('doc_id').cast(pl.String))
TN = pl.read_parquet(N / 'acoes_docs_tesouraria_temporal.parquet').with_columns(c('doc_id').cast(pl.String))
EM = pl.read_parquet(A / 'acoes_docs_emitidas.parquet').with_columns(c('doc_id').cast(pl.String))
emk = [x for x in ['company_id', 'especie', 'tipo_doc', 'doc_id', 'versao'] if x in EM.columns]
emv = 'emitidas' if 'emitidas' in EM.columns else [x for x in EM.columns if 'emitid' in x][0]
EL = pl.read_parquet(A / 'eventos_ledger.parquet')
# 1. cláusula 3 da E5z
R = pl.read_csv(sys.argv[4], infer_schema_length=0).filter(c('c3_na') == 'true').select(*K, 'data_ref', 'tes', 'frac')
fin = DN.select(*K, c('data_ref').cast(pl.String), 'versao', c('estado_tesouraria').alias('final'), c('conferencia_tesouraria_vizinhos').alias('regra'), c('tesouraria').alias('tes_final'))
tmp = TN.filter(c('estado_tesouraria').str.starts_with('indeterminada_')).group_by(*K, c('data_ref').cast(pl.String)).agg(
    c('estado_tesouraria').unique().sort().str.join(' + ').alias('temporal_indet'), c('estado_desde').min().alias('na_desde'), c('estado_ate').max().alias('na_ate'), c('estado_ate').is_null().any().alias('ate_aberto'))
X = R.join(fin, on=[*K, 'data_ref'], how='left').join(tmp, on=[*K, 'data_ref'], how='left').sort('company_id', 'data_ref')
X.write_csv(O / 'clausula3_e5z_contra_e5z2.csv')
p(f'as {R.height} posições da cláusula 3 da E5z ({R["company_id"].n_unique()} cias) no estado final e na temporal da E5z2', X.drop('frac'))
# 2. chave nova na temporal, por posição
NOVA = 'indeterminada_acima_de_10pct_sem_documento_que_confirme'
tn = TN.filter(c('estado_tesouraria') == NOVA).join(DN.select(*K, 'versao', c('data_ref'), c('estado_tesouraria').alias('final')), on=[*K, 'versao', 'data_ref'], how='left')
p(f'chave nova na temporal: {tn.height} linhas', tn.select(*K, 'versao', 'data_ref', 'data_pub', 'estado_desde', 'estado_ate', 'tesouraria', 'final').sort('company_id', 'data_ref', 'estado_desde'))
p('016705: temporal inteira de 2023 a 2026', TN.filter(c('company_id') == 'BR_CVM_016705', c('data_ref').dt.year() >= 2023, c('tesouraria') != 0).select(*K, 'versao', 'data_ref', 'data_pub', 'estado_desde', 'estado_ate', 'tesouraria', 'estado_tesouraria').sort('especie', 'data_ref', 'estado_desde'))
# 3. companhias
def ctx(cid, d0, d1, esp=None):
    x = DA.filter(c('company_id') == cid, c('data_ref').cast(pl.String).is_between(pl.lit(d0), pl.lit(d1)))
    if esp: x = x.filter(c('especie') == esp)
    x = x.join(EM.select(*emk, c(emv).alias('emitidas')), on=emk, how='left').join(DN.select(*K, 'versao', 'data_ref', c('tesouraria').alias('tes_e5z2'), c('estado_tesouraria').alias('estado_e5z2')), on=[*K, 'versao', 'data_ref'], how='left')
    x = x.filter(~((c('tipo_doc') == 'FRE_tesouraria') & pl.struct('data_ref', 'tesouraria').is_duplicated()))
    p(f'{cid} {esp or ""} {d0}..{d1}', x.select('especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref', 'data_pub', 'tesouraria', 'escala_corrigida_x1000', 'emitidas', 'tes_e5z2', 'estado_e5z2').sort('especie', 'data_ref', 'data_pub'))
    p(f'{cid}: eventos do ledger {d0}..{d1}', EL.filter(c('company_id') == cid, c('data_ex').cast(pl.String).is_between(pl.lit(d0), pl.lit(d1))).select('evento_id', 'classe', 'especie', 'data_ex', 'label', 'razao', 'fontes'))
ctx('BR_CVM_024112', '2025-06-30', '2026-12-31')
ctx('BR_CVM_011312', '2021-01-01', '2021-12-31', 'ON')
ctx('BR_CVM_002429', '2017-12-31', '2021-06-30')
ctx('BR_CVM_027910', '2025-03-31', '2026-12-31', 'PN')
for cid in ('BR_CVM_014826', 'BR_CVM_019909'):
    p(f'{cid}: posições com escala_corrigida_x1000 e o que a E5z2 fez', DN.filter(c('company_id') == cid, c('escala_corrigida_x1000')).select(*K, 'data_ref', 'tesouraria', 'estado_tesouraria', 'conferencia_tesouraria_vizinhos').sort('data_ref').head(40))
# 4. linhas do controle
CA = pl.read_parquet(A / 'capitalizacao_documental.parquet')
p('003549: linhas do controle 2022-2026 (com e sem valor)', CA.filter(c('company_id') == 'BR_CVM_003549', c('ano_mes') >= '2022').group_by(c('me_documental').is_not_null().alias('tem_valor')).agg(pl.len()))
p('003549: qualquer linha no controle', CA.filter(c('company_id') == 'BR_CVM_003549').select(c('ano_mes').min().alias('de'), c('ano_mes').max().alias('ate'), pl.len()))
p('016705: linhas do controle 2023-10 e 2023-11 e 2026', CA.filter(c('company_id') == 'BR_CVM_016705', c('ano_mes').is_in(['2023-10', '2023-11']) | (c('ano_mes') >= '2026-04')).select('finalidade', 'ano_mes', 'me_documental', 'tes_ON', 'tes_PN', 'tesouraria_para_leitura_ON', 'tesouraria_para_leitura_PN'))
