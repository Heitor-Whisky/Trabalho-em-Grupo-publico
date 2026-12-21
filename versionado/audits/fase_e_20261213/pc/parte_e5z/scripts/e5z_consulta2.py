"""E5z, segunda consulta. Uso: e5z_consulta2.py <pacote> <saída>
(a) linhas dos casos conhecidos (020028, 021180, 011312, 022365): tesouraria da linha, documento e data; posições de tesouraria (todas as fontes) da companhia no período;
    e, em todo o painel, linhas mensais/dezembro em que a tesouraria passa de 10% das emitidas (fonte do documento da tesouraria).
(b) FRE para leitura 'mesmo_saldo_na_outra_especie' e linhas que usam esses documentos; 024112 e 012653 nas linhas.
(c) composição dos ITR com tesouraria negativa (022349, 023507): emitidas e tesouraria ON/PN do documento e dos vizinhos."""
import sys; from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); c = pl.col
B, O = Path(sys.argv[1]) / 'dados', Path(sys.argv[2]); O.mkdir(parents=True, exist_ok=True)
pl.Config.set_tbl_formatting('ASCII_MARKDOWN'); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(400); pl.Config.set_tbl_rows(120); pl.Config.set_fmt_str_lengths(40)
def p(t, x): print('\n###', t); print(x)
CAP = pl.read_parquet(B / 'capitalizacao_documental.parquet'); T = pl.read_parquet(B / 'acoes_docs_tesouraria.parquet'); E = pl.read_parquet(B / 'acoes_docs_emitidas.parquet')
sel = ['finalidade', 'ano_mes', 'me_documental', 'emitidas_ON', 'tes_ON', 'q_ON', 'tes_doc_ON', 'tes_ref_ON', 'emitidas_PN', 'tes_PN', 'q_PN', 'tes_doc_PN', 'tes_ref_PN']
sel = [s for s in sel if s in CAP.columns]
for cid, a, b in (('BR_CVM_020028', '2010-09', '2011-06'), ('BR_CVM_021180', '2010-06', '2011-01'), ('BR_CVM_011312', '2016-03', '2016-09'), ('BR_CVM_022365', '2012-10', '2013-03')):
    p(f'(a) linhas {cid}', CAP.filter(c('company_id') == cid, c('ano_mes') >= a, c('ano_mes') <= b).select(sel).sort('ano_mes', 'finalidade'))
# todas as linhas com tesouraria > 10% das emitidas
lin = []
for e in ('ON', 'PN'):
    lin.append(CAP.filter(c(f'emitidas_{e}') > 0, c(f'tes_{e}') / c(f'emitidas_{e}') > 0.10).select('company_id', 'finalidade', 'ano_mes', 'me_documental', pl.lit(e).alias('especie'),
               c(f'emitidas_{e}').alias('emitidas'), c(f'tes_{e}').alias('tes'), (c(f'tes_{e}') / c(f'emitidas_{e}')).alias('fracao'), c(f'tes_doc_{e}').cast(pl.String).alias('tes_doc'), c(f'tes_ref_{e}').alias('tes_ref')))
A = pl.concat(lin)
src = T.select('company_id', 'especie', c('doc_id').cast(pl.String).alias('tes_doc'), c('data_ref').alias('tes_ref'), c('tipo_doc').alias('tes_tipo'), 'escala_corrigida_x1000').unique(['company_id', 'especie', 'tes_doc', 'tes_ref'])
A = A.join(src, on=['company_id', 'especie', 'tes_doc', 'tes_ref'], how='left'); A.write_csv(O / 'a2_linhas_tesouraria_acima_10pct.csv')
p(f'(a) linhas com tesouraria > 10% das emitidas: {A.height}, cias {A["company_id"].n_unique()}; por tipo de fonte', A.group_by('tes_tipo').agg(pl.len(), c('company_id').n_unique().alias('cias')))
p('(a) por companhia e documento', A.group_by('company_id', 'especie', 'tes_tipo', 'tes_doc', 'tes_ref').agg(pl.len().alias('linhas'), c('ano_mes').min().alias('de'), c('ano_mes').max().alias('ate'),
   c('fracao').max(), c('tes').max(), c('emitidas').max(), c('escala_corrigida_x1000').first()).sort('company_id', 'de'))
# (b)
FL = pl.read_parquet(B / 'acoes_docs_tesouraria_fre_para_leitura.parquet')
ms = FL.filter(c('causa_leitura') == 'mesmo_saldo_na_outra_especie')
p(f'(b) FRE para leitura mesmo_saldo_na_outra_especie: {ms.height}, cias {ms["company_id"].n_unique()}', ms.group_by('company_id', 'especie', 'data_ref').agg(pl.len(), c('tesouraria').first(), c('tesouraria_outra_especie_itr').first(),
   c('leitura_desde').min(), c('doc_id').min().alias('primeiro_doc')).sort('company_id', 'data_ref'))
for cid, a, b in (('BR_CVM_024112', '2020-12', '2024-06'), ('BR_CVM_012653', '2013-10', '2014-06')):
    p(f'(b) linhas {cid}', CAP.filter(c('company_id') == cid, c('ano_mes') >= a, c('ano_mes') <= b, c('finalidade') == 'mensal').select(sel).sort('ano_mes'))
    p(f'(b) tesouraria {cid}', T.filter(c('company_id') == cid, c('data_ref') >= pl.lit(a + '-01').str.to_date() - pl.duration(days=200), c('data_ref') <= pl.lit(b + '-28').str.to_date()).select(
        'especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref', 'data_pub', 'tesouraria', 'estado_tesouraria').sort('data_ref', 'especie', 'data_pub').unique(['especie', 'tipo_doc', 'data_ref', 'tesouraria'], keep='first', maintain_order=True))
# (c)
for cid, a, b in (('BR_CVM_022349', '2020-03-31', '2020-12-31'), ('BR_CVM_023507', '2023-03-31', '2024-03-31')):
    t = T.filter(c('company_id') == cid, c('tipo_doc').is_in(['ITR', 'DFP']), c('data_ref') >= pl.lit(a).str.to_date(), c('data_ref') <= pl.lit(b).str.to_date()).select('especie', 'tipo_doc', 'doc_id', 'data_ref', 'tesouraria', 'estado_tesouraria')
    e = E.filter(c('company_id') == cid, c('tipo_doc').is_in(['ITR', 'DFP']), c('data_ref') >= pl.lit(a).str.to_date(), c('data_ref') <= pl.lit(b).str.to_date()).select('especie', 'tipo_doc', 'doc_id', 'data_ref', 'emitidas_no_documento')
    p(f'(c) composição {cid}', e.join(t, on=['especie', 'tipo_doc', 'doc_id', 'data_ref'], how='full', coalesce=True).sort('data_ref', 'especie'))
    p(f'(c) FRE {cid}', FL.filter(c('company_id') == cid).select('especie', 'data_ref', 'ano_fre', 'tesouraria', 'doc_id', 'causa_leitura', 'emitidas_no_fre', 'tesouraria_outra_especie_itr').sort('data_ref').head(20))
