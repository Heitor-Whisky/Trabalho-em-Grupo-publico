"""E5ap, casos 2: 017450 (quem registra cada documento de 2015 a 2017 em fre_capital da camada; tickers_v2 e continuidade de RUMO3 e RAIL3; cadastro;
eventos e aumentos de 2015 e 2016) e 012319 (a conta (1.356.559 + 45.218) / 30). Uso: e5ap_casos2.py <pacote_e5ap>"""
import sys
from datetime import date
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(200); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(320); pl.Config.set_fmt_float("full"); pl.Config.set_fmt_str_lengths(60)
c = pl.col
PP = sys.argv[1]
L = PP + '/camada_dados/dados/'


def tem(df, txt):
    return df.filter(pl.any_horizontal(c(k).cast(pl.Utf8).str.contains(txt) for k in df.columns if df.schema[k] in (pl.Utf8, pl.String)))


for nome in ('cadastro', 'empresas_v2', 'continuidade', 'tickers_v2'):
    df = pl.read_parquet(L + nome + '.parquet')
    print(f'\n## {nome}: {df.columns}')
    print(tem(df, '017450|RUMO3|RAIL3|ALLL3|RUMO').write_csv())
fc = pl.read_parquet(L + 'fre_capital.parquet')
print('\n## fre_capital:', fc.columns)
cnpjs = tem(pl.read_parquet(L + 'cadastro.parquet'), '017450')
print(tem(fc, 'RUMO|ALL ').filter(pl.any_horizontal(c(k).cast(pl.Utf8).str.contains('201[4-8]') for k in fc.columns if fc.schema[k] in (pl.Utf8, pl.String, pl.Date))).write_csv())
fa = pl.read_parquet(L + 'fre_aumento.parquet')
print('\n## fre_aumento RUMO/ALL:'); print(tem(fa, 'RUMO|ALL ').select(fa.columns[:18]).write_csv())
fd = pl.read_parquet(L + 'fre_desdobramento.parquet')
print('\n## fre_desdobramento RUMO/ALL:'); print(tem(fd, 'RUMO|ALL ').write_csv())
print('\n## 012319: (1356559 + 45218) / 30 =', (1356559 + 45218) / 30, '| 1356559 / 30 =', 1356559 / 30, '| (1356559 + 45218) / 30 + 1627848 =', (1356559 + 45218) / 30 + 1627848,
      '| 1356559 / 30 + 1627848 =', 1356559 / 30 + 1627848)
