"""E5av (4): para cada documento cuja triagem muda com a regra nova, os documentos da mesma companhia e espécie com referência até 9 meses antes e depois (FRE, ITR e
DFP de todas as versões, da acoes_docs_emitidas da _e5au), com quantidade, versão, entrega e estado; e a tabela reconciliacao_quantidades que muda. Só leitura.
Uso: e5av_periodo.py <pacote> <final_mudancas.csv> <q2_mudancas_pular.csv> <pacote_controle> <pacote_regra_nova>"""
import sys
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(200); pl.Config.set_tbl_cols(20); pl.Config.set_tbl_width_chars(300); pl.Config.set_fmt_str_lengths(50); pl.Config.set_fmt_float("full")
c = pl.col
P, FM, Q2, PC, PN = sys.argv[1:6]
e = pl.read_parquet(P + '/dados/acoes_docs_emitidas.parquet')
alvo = pl.concat([pl.read_csv(FM).select('company_id', 'especie', c('doc_id').cast(pl.String), 'versao'), pl.read_csv(Q2).select('company_id', 'especie', c('doc_id').cast(pl.String), 'versao')]).unique()
e = e.with_columns(c('doc_id').cast(pl.String))
cols = ['tipo_doc', 'doc_id', 'versao', 'data_ref', 'data_ref_efetiva', 'data_pub', 'emitidas', 'escala_corrigida_x1000', 'q_normalizada', 'descartado_por_inconsistencia', 'evidencia_exclusao']
for (cid, esp), g in alvo.sort('company_id', 'especie').group_by('company_id', 'especie', maintain_order=True):
    x = e.filter(c('company_id') == cid, c('especie') == esp)
    refs = x.join(g.select('doc_id', 'versao'), on=['doc_id', 'versao'], how='semi')['data_ref_efetiva']
    lo, hi = refs.min(), refs.max()
    z = x.filter(c('data_ref_efetiva') >= pl.lit(lo).dt.offset_by('-9mo'), c('data_ref_efetiva') <= pl.lit(hi).dt.offset_by('9mo')).sort('data_ref_efetiva', 'data_pub')
    z = z.with_columns(pl.when(pl.struct('doc_id', 'versao').is_in(g.select('doc_id', 'versao').to_struct().implode())).then(pl.lit('<<')).otherwise(pl.lit('')).alias('muda'))
    print(f'\n### {cid} {esp}: documentos que mudam {g.select("doc_id", "versao").rows()}')
    print(z.select('muda', *[k for k in cols if k in z.columns]))
print('\n### reconciliacao_quantidades: linhas que mudam (controle -> regra nova)')
a = pl.read_parquet(PC + '/dados/reconciliacao_quantidades.parquet'); b = pl.read_parquet(PN + '/dados/reconciliacao_quantidades.parquet')
so_a, so_b = a.join(b, on=a.columns, how='anti', nulls_equal=True), b.join(a, on=a.columns, how='anti', nulls_equal=True)
print('só no controle:', so_a.height); print(so_a); print('só na regra nova:', so_b.height); print(so_b)
