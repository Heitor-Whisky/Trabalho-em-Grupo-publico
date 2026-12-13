import sys, polars as pl
pl.Config.set_tbl_cols(40); pl.Config.set_tbl_width_chars(400); pl.Config.set_tbl_rows(200)
t = pl.read_parquet(f'C:/motor_execucoes/conferencia_t2_20261211/saida/linhas_{sys.argv[1]}.parquet')
t = t.filter(pl.col('company_id') == sys.argv[2])
cols = [c for c in t.columns if any(c.endswith(s) for s in sys.argv[3].split(','))] if len(sys.argv) > 3 else t.columns
print(t.select(['ano_mes', 'a', 'me_documental'] + [c for c in cols if c not in ('ano_mes', 'a', 'me_documental')]))
