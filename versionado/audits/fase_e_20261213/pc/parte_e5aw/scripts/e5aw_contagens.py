"""E5aw: contagens por script para o LEIA_ME (revisão). Só leitura.
a) nomes das tabelas de dados/ só num dos pacotes; b) estado final, na _e5aw e na _r52, dos documentos livrados só na primeira passada;
c) estados (temporal) e linhas finais descartados pela triagem (contemporanea/posterior) na _e5aw e não descartados na _r52; d) diferenças da reconciliacao_quantidades
por companhia; e) documentos livrados distintos (com e sem a espécie) e a sobreposição entre as passadas.
Uso: e5aw_contagens.py <pacote_r52> <pacote_e5aw> <livrados_triagem.csv> <dif_reconciliacao_quantidades.csv>"""
import sys
from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(60); pl.Config.set_tbl_cols(14); pl.Config.set_tbl_width_chars(260); pl.Config.set_fmt_str_lengths(45)
pl.Config.set_tbl_hide_dataframe_shape(True); pl.Config.set_tbl_formatting('ASCII_MARKDOWN'); pl.Config.set_tbl_hide_column_data_types(True)
c = pl.col
PA, PB, LIV, REC = Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], sys.argv[4]
CH = ['company_id', 'especie', 'tipo_doc', 'doc_id', 'versao']
na, nb = {f.name for f in (PA / 'dados').glob('*.parquet')}, {f.name for f in (PB / 'dados').glob('*.parquet')}
print('a) só na _r52:', sorted(na - nb), '| só na _e5aw:', sorted(nb - na))
L = pl.read_csv(LIV, infer_schema_length=0)
docs = lambda df, k: df.select(k).unique().height
fin, pri = L.filter(c('passada') == 'final'), L.filter(c('passada') == 'primeira')
k4 = ['company_id', 'tipo_doc', 'doc_id', 'versao']
print('e) livrados: pares documento-espécie', docs(L, CH), '| documentos', docs(L, k4), '| final', docs(fin, k4), '| primeira', docs(pri, k4),
      '| nas duas', fin.select(k4).unique().join(pri.select(k4).unique(), on=k4).height, '| só na final', fin.select(k4).unique().join(pri.select(k4).unique(), on=k4, how='anti').rows(),
      '| para leitura', docs(L.filter(c('livrado_para_leitura').is_not_null() & (c('livrado_para_leitura') != '')), k4))
so_pri = pri.select(CH).unique().join(fin.select(CH).unique(), on=CH, how='anti').with_columns(c('versao').cast(pl.Int64))
for nome, P in (('_r52', PA), ('_e5aw', PB)):
    e = pl.read_parquet(P / 'dados/acoes_docs_emitidas.parquet').with_columns(c('doc_id').cast(pl.String))
    print(f'\nb) estado final {nome} dos livrados só na primeira passada'); print(so_pri.join(e, on=CH, how='left').select(*CH, 'data_ref_efetiva', 'emitidas', 'descartado_por_inconsistencia', 'evidencia_exclusao').sort(CH))
TRI = ['contemporanea', 'posterior']
for t, kk in (('acoes_docs_emitidas_temporal', CH + ['estado_desde']), ('acoes_docs_emitidas', CH)):
    a = pl.read_parquet(PA / f'dados/{t}.parquet').select(*kk, c('descartado_por_inconsistencia').alias('d_a'), c('evidencia_exclusao').alias('e_a'))
    b = pl.read_parquet(PB / f'dados/{t}.parquet').select(*kk, c('descartado_por_inconsistencia').alias('d_b'), c('evidencia_exclusao').alias('e_b'))
    j = b.join(a, on=kk, how='left')
    novo = j.filter(c('d_b'), c('e_b').is_in(TRI), ~c('d_a').fill_null(False))
    print(f'\nc) {t}: descartados pela triagem na _e5aw e não descartados na _r52: {novo.height}')
    if novo.height: print(novo)
    sai = j.filter(c('d_a').fill_null(False), c('e_a').is_in(TRI), ~c('d_b'))
    print(f'   e o contrário (descartados pela triagem na _r52 e não na _e5aw): {sai.height}', sai.select(CH).unique().sort(CH).rows())
r = pl.read_csv(REC, infer_schema_length=0)
print('\nd) reconciliacao_quantidades, diferenças por companhia e lado:', r.group_by('company_id', '_lado').len().sort('company_id', '_lado').rows())
