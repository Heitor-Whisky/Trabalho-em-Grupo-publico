"""E5v: documentos ITR/DFP em que tesouraria e emitidas do MESMO documento ficaram com referências efetivas diferentes
(evento societário entre data_ref e entrega), e as linhas da capitalização que usam essas tesourarias.
Uso: e5v_medir.py <pacote> <rotulo> <saida>"""
import sys; from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); c = pl.col
B, ROT, O = Path(sys.argv[1]), sys.argv[2], Path(sys.argv[3]); O.mkdir(parents=True, exist_ok=True)
def p(t, x): print('\n###', ROT, t); [print('  ', r) for r in (x.rows(named=True) if isinstance(x, pl.DataFrame) else x)]
D = B / 'dados'
k = ['company_id', 'especie', 'tipo_doc', 'doc_id', 'versao']
T = pl.read_parquet(D / 'acoes_docs_tesouraria.parquet').filter(c('tipo_doc').is_in(['ITR', 'DFP']))
E = pl.read_parquet(D / 'acoes_docs_emitidas.parquet').filter(c('tipo_doc').is_in(['ITR', 'DFP'])).select(
    *k, c('data_ref').alias('data_ref_emit'), 'emitidas', 'base_do_documento', c('data_ref_efetiva').alias('ref_ef_emit'), 'ln_base_pre', 'ln_base_pos').unique(k)
J = T.join(E, on=k, how='inner')
# com evento entre balanço e entrega: a base da tesouraria foi decidida (não 'sem_evento_no_intervalo')
ev = J.filter(c('base_tesouraria') != 'sem_evento_no_intervalo')
p('documentos ITR/DFP com evento no intervalo, por base da tesouraria x base das emitidas', ev.group_by('base_tesouraria', 'base_do_documento').agg(pl.len(), c('company_id').n_unique().alias('cias')).sort('len', descending=True))
dif = ev.filter(c('tesouraria') > 0, c('data_ref_efetiva') != c('ref_ef_emit')).with_columns(
    min_abs_ln_tes=pl.min_horizontal(c('ln_tes_base_pre').abs(), c('ln_tes_base_pos').abs()),
    tes_fora_de_1pct=pl.min_horizontal(c('ln_tes_base_pre').abs(), c('ln_tes_base_pos').abs()) > 0.01)
dif = dif.select(*k, 'data_ref', 'data_pub', 'tesouraria', 'base_tesouraria', 'origem_base_tesouraria', 'data_ref_efetiva', 'ln_tes_base_pre', 'ln_tes_base_pos', 'min_abs_ln_tes', 'tes_fora_de_1pct',
                 'emitidas', 'base_do_documento', 'ref_ef_emit', 'ln_base_pre', 'ln_base_pos').sort(k)
dif.write_csv(O / f'docs_bases_diferentes_{ROT}.csv')
p('tesouraria > 0 com referência efetiva diferente da das emitidas do mesmo documento', [{'posicoes': dif.height, 'documentos': dif.select('company_id', 'doc_id', 'versao').n_unique(), 'cias': dif['company_id'].n_unique(),
   'tes_decidida_fora_de_1pct': dif['tes_fora_de_1pct'].sum()}])
p('por combinação', dif.group_by('base_tesouraria', 'base_do_documento', 'tes_fora_de_1pct').agg(pl.len(), c('company_id').n_unique().alias('cias')).sort('len', descending=True))
# todas as tesourarias decididas sem caber em 1% em nenhuma base (mesmo com emitidas na mesma referência)
fora = ev.filter(c('tesouraria') > 0, c('base_tesouraria').is_in(['pre_evento', 'pos_evento', 'intermediaria']),
                 pl.min_horizontal(c('ln_tes_base_pre').abs(), c('ln_tes_base_pos').abs()) > 0.01)
p('tesouraria > 0 com base escolhida por menor distância sem caber em 1% (pre e pos)', [{'posicoes': fora.height, 'cias': fora['company_id'].n_unique()}])
# linhas da capitalização
cap = pl.read_parquet(D / 'capitalizacao_documental.parquet')
docs = dif.select('company_id', 'especie', 'doc_id').unique()
res = []
for esp in ('ON', 'PN'):
    if f'tes_doc_{esp}' not in cap.columns: continue
    d = docs.filter(c('especie') == esp).select('company_id', c('doc_id').alias(f'tes_doc_{esp}'))
    u = cap.join(d, on=['company_id', f'tes_doc_{esp}'], how='inner')
    u = u.with_columns(mesmo_doc=c(f'doc_{esp}') == c(f'tes_doc_{esp}'), especie=pl.lit(esp))
    res.append(u.select('company_id', 'finalidade', 'ano_mes', 'especie', c(f'doc_{esp}').alias('doc'), c(f'tes_doc_{esp}').alias('tes_doc'), 'mesmo_doc', 'me_documental'))
L = pl.concat(res) if res else pl.DataFrame()
L.write_csv(O / f'linhas_com_tes_desses_docs_{ROT}.csv')
p('linhas da capitalização cuja tesouraria vem desses documentos', L.group_by('especie', 'finalidade', 'mesmo_doc').agg(pl.len(), c('me_documental').is_not_null().sum().alias('com_valor'), c('company_id').n_unique().alias('cias')).sort(pl.all()))
p('por companhia', L.group_by('company_id').agg(pl.len(), c('tes_doc').unique().sort().str.join(' ').alias('docs'), c('ano_mes').min().alias('de'), c('ano_mes').max().alias('ate')).sort('len', descending=True))
