"""E5z (consulta, sem mudar código) sobre um pacote da 2.25. Uso: e5z_consulta.py <pacote> <saída>
(a) posições de tesouraria ITR/DFP novas (sem posição anterior da mesma espécie, ou que sobem) acima de 10% das emitidas do mesmo documento; série vizinha e linhas.
(b) tesouraria de uma espécie igual à da outra espécie no ITR/DFP anterior (e diferente da própria espécie no anterior), > 0; linhas.
(c) tesouraria negativa vinda do ITR/DFP (tabela de documentos e linhas).
(d) FRE (dados abertos): posição do exercício do próprio ano do FRE (data_ref no ano do FRE) que repete a quantidade de uma posição de referência anterior
    e difere da posição imediatamente anterior; se outra entrega posterior (outra versão/documento) da mesma referência traz outra quantidade.
(e) 021180 DFP 131109 v1/v2: emitidas e tesouraria, base, referência efetiva."""
import sys; from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); c = pl.col
B, O = Path(sys.argv[1]) / 'dados', Path(sys.argv[2]); O.mkdir(parents=True, exist_ok=True)
pl.Config.set_tbl_formatting('ASCII_MARKDOWN'); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(450); pl.Config.set_tbl_rows(150); pl.Config.set_fmt_str_lengths(40)
def p(t, x): print('\n###', t); print(x)
T = pl.read_parquet(B / 'acoes_docs_tesouraria.parquet'); E = pl.read_parquet(B / 'acoes_docs_emitidas.parquet')
CAP = pl.read_parquet(B / 'capitalizacao_documental.parquet')
k = ['company_id', 'especie', 'tipo_doc', 'doc_id', 'versao']
TI = T.filter(c('tipo_doc').is_in(['ITR', 'DFP'])).with_columns(c('doc_id').cast(pl.String))
EI = E.filter(c('tipo_doc').is_in(['ITR', 'DFP'])).select(*k, c('emitidas_no_documento').fill_null(c('emitidas')).alias('emit_doc')).with_columns(c('doc_id').cast(pl.String))
TI = TI.join(EI, on=k, how='left').sort('company_id', 'especie', 'data_ref', 'data_pub')
TI = TI.with_columns(c('tesouraria').shift(1).over('company_id', 'especie').alias('tes_ant'), c('doc_id').shift(1).over('company_id', 'especie').alias('doc_ant'),
                     c('data_ref').shift(1).over('company_id', 'especie').alias('ref_ant'), c('tesouraria').shift(-1).over('company_id', 'especie').alias('tes_seg'),
                     c('data_ref').shift(-1).over('company_id', 'especie').alias('ref_seg'))
def linhas(df, col_doc='doc_id', esp='especie'):
    out = []
    for e in ('ON', 'PN'):
        d = df.filter(c(esp) == e).select('company_id', c(col_doc).alias(f'tes_doc_{e}')).unique()
        if d.height:
            out.append(CAP.with_columns(c(f'tes_doc_{e}').cast(pl.String)).join(d, on=['company_id', f'tes_doc_{e}']).select('company_id', 'finalidade', 'ano_mes', 'me_documental', pl.lit(e).alias('especie'),
                       c(f'tes_doc_{e}').alias('doc_id'), c(f'tes_{e}').alias('tes_linha'), c(f'q_{e}').alias('q_linha'), c(f'emitidas_{e}').alias('emit_linha')))
    return pl.concat(out, how='diagonal') if out else pl.DataFrame()
# (a)
A = TI.filter(c('tesouraria') > 0, c('emit_doc') > 0, c('tesouraria') / c('emit_doc') > 0.10, c('tes_ant').is_null() | (c('tesouraria') > c('tes_ant'))).with_columns(
    (c('tesouraria') / c('emit_doc')).alias('fracao'), (c('tesouraria') / 1000).alias('tes_div_1000'))
A.write_csv(O / 'a_tesouraria_acima_10pct.csv'); LA = linhas(A); LA.write_csv(O / 'a_linhas.csv')
p(f'(a) posições ITR/DFP novas ou que sobem, > 10% das emitidas: {A.height}, cias {A["company_id"].n_unique()}; linhas que as usam: {LA.height}',
  A.select('company_id', 'especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref', 'data_pub', 'emit_doc', 'tesouraria', 'fracao', 'escala_corrigida_x1000', 'tes_ant', 'ref_ant', 'tes_seg', 'ref_seg', 'base_tesouraria').sort('company_id', 'data_ref'))
p('(a) linhas por posição', LA.group_by('company_id', 'especie', 'doc_id', 'finalidade').agg(pl.len(), c('ano_mes').min().alias('de'), c('ano_mes').max().alias('ate'), c('tes_linha').max()).sort('company_id', 'de'))
for cid, a, b in (('BR_CVM_020028', '2010-01-01', '2011-12-31'), ('BR_CVM_021180', '2009-06-30', '2011-06-30'), ('BR_CVM_011312', '2015-06-30', '2017-06-30'), ('BR_CVM_022365', '2012-01-01', '2013-12-31')):
    p(f'(a) série {cid}', T.filter(c('company_id') == cid, c('data_ref') >= pl.lit(a).str.to_date(), c('data_ref') <= pl.lit(b).str.to_date()).join(
        E.select(*k, c('emitidas_no_documento').alias('emit_doc')), on=k, how='left').select('especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref', 'data_pub', 'tesouraria', 'emit_doc', 'escala_corrigida_x1000', 'base_tesouraria').sort('especie', 'data_ref', 'data_pub'))
# (b)
W = TI.select('company_id', 'especie', 'doc_id', 'versao', 'tipo_doc', 'data_ref', 'data_pub', 'tesouraria')
on_ = W.filter(c('especie') == 'ON').drop('especie').rename({'tesouraria': 'tes_ON'}); pn_ = W.filter(c('especie') == 'PN').drop('especie').rename({'tesouraria': 'tes_PN'})
P = on_.join(pn_, on=['company_id', 'doc_id', 'versao', 'tipo_doc', 'data_ref', 'data_pub'], how='full', coalesce=True).sort('company_id', 'data_ref', 'data_pub')
P = P.with_columns(c('tes_ON').shift(1).over('company_id').alias('ON_ant'), c('tes_PN').shift(1).over('company_id').alias('PN_ant'), c('doc_id').shift(1).over('company_id').alias('doc_ant'))
Bq = pl.concat([P.filter(c('tes_PN') > 0, c('tes_PN') == c('ON_ant'), c('tes_PN') != c('PN_ant').fill_null(-1)).with_columns(pl.lit('PN').alias('especie'), pl.lit('PN = ON do anterior').alias('caso')),
                P.filter(c('tes_ON') > 0, c('tes_ON') == c('PN_ant'), c('tes_ON') != c('ON_ant').fill_null(-1)).with_columns(pl.lit('ON').alias('especie'), pl.lit('ON = PN do anterior').alias('caso'))])
Bq.write_csv(O / 'b_mesmo_saldo_outra_especie.csv'); LB = linhas(Bq); LB.write_csv(O / 'b_linhas.csv')
p(f'(b) posições com a tesouraria igual à da outra espécie no ITR/DFP anterior: {Bq.height}, cias {Bq["company_id"].n_unique()}; linhas: {LB.height}', Bq.sort('company_id', 'data_ref'))
p('(b) linhas por posição', LB.group_by('company_id', 'especie', 'doc_id', 'finalidade').agg(pl.len(), c('ano_mes').min().alias('de'), c('ano_mes').max().alias('ate'), c('tes_linha').max()).sort('company_id', 'de'))
# (c)
C_ = T.filter(c('tesouraria') < 0); C_.write_csv(O / 'c_tesouraria_negativa.csv')
p(f'(c) tesouraria negativa na tabela de documentos: {C_.height}', C_.select('company_id', 'especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref', 'data_pub', 'tesouraria', 'estado_tesouraria', 'base_tesouraria').sort('company_id', 'data_ref'))
for e in ('ON', 'PN'):
    n = CAP.filter(c(f'tes_{e}') < 0); p(f'(c) linhas com tes_{e} < 0: {n.height}', n.select('company_id', 'finalidade', 'ano_mes', 'me_documental', f'tes_{e}', f'tes_doc_{e}', f'q_{e}'))
FL = pl.read_parquet(B / 'acoes_docs_tesouraria_fre_para_leitura.parquet')
p('(b)(c) FRE para leitura por causa', FL.group_by('causa_leitura').agg(pl.len(), c('company_id').n_unique().alias('cias')))
for cid in ('BR_CVM_022349', 'BR_CVM_023507', 'BR_CVM_024112', 'BR_CVM_012653'):
    p(f'série ITR/DFP {cid} (tesouraria ON/PN)', P.filter(c('company_id') == cid, (c('tes_ON') < 0) | (c('tes_PN') < 0) | (c('tes_ON') == c('PN_ant')) | (c('tes_PN') == c('ON_ant'))))
# (d)
F = pl.read_parquet(B / 'cadeia_entradas_tesouraria_fre.parquet').with_columns(c('doc_id').cast(pl.String))
F = F.with_columns(c('data_ref').dt.year().alias('ano_ref'))
proprio = F.filter(c('ano_ref') == c('ano_fre'))
older = F.select('company_id', 'especie', c('data_ref').alias('ref_old'), c('tesouraria').alias('q_old'))
rep = proprio.join(older, on=['company_id', 'especie'], how='inner').filter(c('ref_old') < c('data_ref'), c('q_old') == c('tesouraria'), c('tesouraria') > 0)
rep = rep.group_by('company_id', 'especie', 'doc_id', 'versao', 'data_ref', 'ano_fre', 'data_pub', 'tesouraria').agg(c('ref_old').max().alias('ref_antiga_igual'))
# posição imediatamente anterior (maior ref < data_ref, entregue até este documento)
ant = F.select('company_id', 'especie', c('data_ref').alias('r'), c('tesouraria').alias('q'), c('data_pub').alias('pp'))
rep = rep.join(ant, on=['company_id', 'especie'], how='left').filter(c('r') < c('data_ref'), c('pp') <= c('data_pub')).sort('r').group_by(
    'company_id', 'especie', 'doc_id', 'versao', 'data_ref', 'ano_fre', 'data_pub', 'tesouraria', 'ref_antiga_igual').agg(c('r').last().alias('ref_imediata'), c('q').last().alias('q_imediata'))
rep = rep.filter(c('q_imediata') != c('tesouraria'))
pos = F.select('company_id', 'especie', 'data_ref', c('doc_id').alias('doc_pos'), c('versao').alias('versao_pos'), c('data_pub').alias('pub_pos'), c('tesouraria').alias('q_pos'))
corr = rep.join(pos, on=['company_id', 'especie', 'data_ref'], how='left').filter(c('pub_pos') > c('data_pub')).sort('pub_pos').group_by('company_id', 'especie', 'doc_id', 'versao', 'data_ref').agg(
    c('q_pos').last().alias('q_entrega_mais_recente'), c('doc_pos').last().alias('doc_mais_recente'), c('pub_pos').last().alias('pub_mais_recente'))
rep = rep.join(corr, on=['company_id', 'especie', 'doc_id', 'versao', 'data_ref'], how='left').with_columns(
    pl.when(c('q_entrega_mais_recente').is_null()).then(pl.lit('sem entrega posterior')).when(c('q_entrega_mais_recente') == c('tesouraria')).then(pl.lit('mais recente repete'))
    .otherwise(pl.lit('mais recente corrige')).alias('situacao'))
rep.write_csv(O / 'd_fre_exercicio_repete_saldo_antigo.csv')
p(f'(d) posições do exercício do próprio ano que repetem saldo antigo (e diferem da imediatamente anterior): {rep.height}, cias {rep["company_id"].n_unique()}', rep.group_by('situacao').agg(pl.len(), c('company_id').n_unique().alias('cias')))
p('(d) por companhia', rep.group_by('company_id', 'situacao').len().sort('company_id'))
LD = linhas(rep.with_columns(c('doc_id').cast(pl.String))); LD.write_csv(O / 'd_linhas.csv'); print('(d) linhas que usam esses documentos de FRE:', LD.height)
p('(d) lista', rep.sort('company_id', 'data_ref'))
# (e)
for cid, a, b in (('BR_CVM_021180', '2022-06-30', '2023-12-31'),):
    p('(e) 021180 emitidas', E.filter(c('company_id') == cid, c('data_ref') >= pl.lit(a).str.to_date(), c('data_ref') <= pl.lit(b).str.to_date()).select(
        'especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref', 'data_pub', 'pub_primeira', 'emitidas_no_documento', 'emitidas', 'base_do_documento', 'data_ref_efetiva', 'ln_base_pre', 'ln_base_pos').sort('especie', 'data_ref', 'data_pub'))
    p('(e) 021180 tesouraria', T.filter(c('company_id') == cid, c('data_ref') >= pl.lit(a).str.to_date(), c('data_ref') <= pl.lit(b).str.to_date(), c('tipo_doc') != 'FRE_tesouraria').select(
        'especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref', 'data_pub', 'pub_primeira', 'tesouraria', 'base_tesouraria', 'origem_base_tesouraria', 'data_ref_efetiva').sort('especie', 'data_ref', 'data_pub'))
    led = pl.read_parquet(B / 'eventos_ledger.parquet'); p('(e) 021180 eventos', led.filter(c('company_id') == cid, c('data_ex') >= pl.date(2022, 1, 1), c('data_ex') <= pl.date(2024, 6, 30)).select('classe', 'data_ex', 'label', 'razao', 'fontes', 'data_aprovacao'))
    p('(e) 021180 linhas', CAP.filter(c('company_id') == cid, c('ano_mes') >= '2022-12', c('ano_mes') <= '2023-11').select('finalidade', 'ano_mes', 'me_documental', 'q_ON', 'tes_ON', 'doc_ON', 'tes_doc_ON', 'tes_ref_ON'))
