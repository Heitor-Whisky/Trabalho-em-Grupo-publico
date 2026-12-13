"""Compara, célula a célula, o efeito do módulo na primeira conferência (8a91971f) e na segunda (3e2ced2f)."""
import sys
import polars as pl
a = pl.read_csv(sys.argv[1], infer_schema_length=0)
b = pl.read_csv(sys.argv[2], infer_schema_length=0)
k = ['company_id', 'reference_date', 'variable']
j = a.join(b, on=k, how='full', coalesce=True, suffix='_2')
j = j.with_columns(mudanca=pl.when(pl.col('tipo').is_null()).then(pl.lit('so_na_segunda'))
                   .when(pl.col('tipo_2').is_null()).then(pl.lit('so_na_primeira'))
                   .when((pl.col('tipo') != pl.col('tipo_2')) | (pl.col('depois').fill_null('') != pl.col('depois_2').fill_null(''))).then(pl.lit('muda_entre_as_duas'))
                   .otherwise(pl.lit('igual')))
d = j.filter(pl.col('mudanca') != 'igual').select(k + ['antes', 'depois', 'tipo', 'depois_2', 'tipo_2', 'causa', 'causa_2', 'mudanca']).sort(k)
d.write_csv(sys.argv[3])
pl.Config.set_tbl_rows(100); pl.Config.set_tbl_width_chars(220)
print(d.group_by('mudanca', 'tipo', 'tipo_2').len().sort('mudanca', 'len', descending=[False, True]))
print(d.select('company_id', 'reference_date').unique().sort('company_id', 'reference_date'))
