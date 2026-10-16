import polars as pl

pl.Config.set_tbl_cols(40); pl.Config.set_tbl_width_chars(330); pl.Config.set_fmt_str_lengths(110); pl.Config.set_tbl_rows(400)
c = pl.read_csv('data/audits/revisao_v11_20261004/evidencias/E10_subscricoes_direitos/tabelas/ipe_candidatos.csv', infer_schema_length=0)
p = c.filter(pl.col('excluida_so_por_retorno') == 'true')
for (cid, tk, de), g in p.group_by(['company_id', 'ticker', 'data_ex'], maintain_order=True):
    print('==', cid, tk, de)
    for r in g.head(8).iter_rows(named=True):
        print('   ', r['Data_Entrega'], '|', r['Categoria'][:22], '|', (r['Tipo'] or '')[:25], '|', (r['Especie'] or '')[:20], '|', (r['Assunto'] or '')[:110], '|', r['Link_Download'].split('numProtocolo=')[-1][:40])
ev = pl.read_parquet('data/audits/revisao_v11_20261004/evidencias/E10_subscricoes_direitos/tabelas/eventos_janelas.parquet')
pe = ev.filter(pl.col('excluida_so_por_retorno')).select(['company_id', 'ticker', 'data_ex'])
print(pe.join(p.select(['company_id', pl.col('data_ex').str.to_date()]).unique(), on=['company_id', 'data_ex'], how='anti'))
