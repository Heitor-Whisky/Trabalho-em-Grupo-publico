"""E5at: detalhes. 1) FRE 124153 da 016705 no zip fixado da 2.25 (capital social e distribuição) e nas tabelas do pacote; 2) linhas de acoes_docs_fre_desmentido e
acoes_docs_tesouraria_temporal que diferem entre a _r47 e a _e5at; 3) classes da 021636 em precos_classe e nas emitidas em 2019-2020.
Uso: e5at_detalhes.py <pasta fre do corte da 2.25> <pacote_r47> <pacote_e5at>"""
import sys, io, zipfile
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(60); pl.Config.set_tbl_cols(20); pl.Config.set_tbl_width_chars(300); pl.Config.set_fmt_str_lengths(50)
c = pl.col; FRE, PA, PB = sys.argv[1:4]
IDS = {}
for ano in (2022, 2023, 2024, 2025):
    with zipfile.ZipFile(f'{FRE}/fre_cia_aberta_{ano}.zip') as z:
        m = [n for n in z.namelist() if n == f'fre_cia_aberta_{ano}.csv'][0]
        dd = pl.read_csv(io.BytesIO(z.read(m)), separator=';', encoding='latin1', infer_schema_length=0, quote_char=None, truncate_ragged_lines=True)
        IDS[ano] = dd.filter(c('CD_CVM').cast(pl.Int64, strict=False) == 16705)['ID_DOC'].to_list(); print(ano, 'FRE da 016705:', dd.filter(c('CD_CVM').cast(pl.Int64, strict=False) == 16705).select('ID_DOC', 'VERSAO', 'DT_RECEB').rows())
for ano in (2022, 2023, 2024, 2025):
    with zipfile.ZipFile(f'{FRE}/fre_cia_aberta_{ano}.zip') as z:
        for n in z.namelist():
            if n == f'fre_cia_aberta_capital_social_{ano}.csv':
                d = pl.read_csv(io.BytesIO(z.read(n)), separator=';', encoding='latin1', infer_schema_length=0, truncate_ragged_lines=True, quote_char=None)
                x = d.filter(c('ID_Documento').is_in([str(i) for i in IDS[ano]]))
                if x.height: print(n); print(x.select([k for k in x.columns if k in ('ID_Documento', 'Versao', 'Data_Referencia', 'Data_Referencia', 'Tipo_Capital', 'Data_Autorizacao_Aprovacao', 'Quantidade_Acoes_Ordinarias', 'Quantidade_Acoes_Preferenciais', 'Quantidade_Total_Acoes')]).sort('ID_Documento', 'Tipo_Capital', 'Data_Autorizacao_Aprovacao'))
e = pl.read_parquet(PB + '/dados/acoes_docs_emitidas.parquet').filter(c('company_id') == 'BR_CVM_016705', c('doc_id').cast(pl.Utf8).is_in(['124153', '130588', '130585', '133131']))
print(e.select('especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref', 'data_pub', 'emitidas', 'tipo_capital', 'escala_corrigida_x1000', 'estado_emitidas', 'descartado_por_inconsistencia').sort('doc_id', 'especie'))
for t, k in (('acoes_docs_fre_desmentido', None), ('acoes_docs_tesouraria_temporal', None)):
    a, b = pl.read_parquet(f'{PA}/dados/{t}.parquet'), pl.read_parquet(f'{PB}/dados/{t}.parquet')
    so_a, so_b = a.join(b, on=a.columns, how='anti', nulls_equal=True), b.join(a, on=a.columns, how='anti', nulls_equal=True)
    cols = [x for x in ('company_id', 'especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref', 'data_pub', 'tesouraria', 'estado_desde', 'estado_ate') if x in a.columns]
    print(f'\n{t}: só na _r47 {so_a.height}, só na _e5at {so_b.height}'); print(so_a.select(cols)); print(so_b.select(cols))
px = pl.read_parquet(PB + '/dados/precos_classe.parquet').filter(c('company_id') == 'BR_CVM_021636', c('ano_mes').is_in(['2019-12', '2020-03', '2020-04']))
print(px.select('ano_mes', 'classe', 'ticker', 'fechamento', 'data_negocio'))
em = pl.read_parquet(PB + '/dados/acoes_docs_classes.parquet') if True else None
print(em.columns); print(em.filter(c('company_id') == 'BR_CVM_021636').head(12))
