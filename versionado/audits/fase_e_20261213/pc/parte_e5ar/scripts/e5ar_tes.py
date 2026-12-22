"""E5ar: composição do capital (ITR/DFP da CVM, camada) e tesouraria do FRE em volta das formações de 020710 (12/2018) e 022799 (12/2014) e dos meses de 004537 (2020).
Só leitura. Uso: e5ar_tes.py <pacote_e5aq>"""
import sys
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_fmt_float("full"); pl.Config.set_tbl_rows(100); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(300)
c = pl.col
P = sys.argv[1]
cc = pl.read_parquet(P + '/camada_dados/dados/cvm_composicao.parquet')
print('colunas cvm_composicao:', cc.columns)
ft = pl.read_parquet(P + '/camada_dados/dados/fre_tesouraria.parquet')
print('colunas fre_tesouraria:', ft.columns)
for cvm, a, b in (('020710', '2018-06-30', '2019-06-30'), ('022799', '2013-12-31', '2015-06-30'), ('004537', '2019-12-31', '2020-09-30')):
    cid = 'BR_CVM_' + cvm
    col_c = 'company_id' if 'company_id' in cc.columns else cc.columns[0]
    x = cc.filter(c(col_c) == cid)
    dcol = [k for k in x.columns if 'ref' in k.lower() or 'data' in k.lower()]
    print(f'\n########## {cvm}: cvm_composicao de {a} a {b}')
    print(x.filter(c(dcol[0]).cast(pl.Utf8).is_between(pl.lit(a), pl.lit(b))).sort(dcol))
    y = ft.filter(c('company_id') == cid) if 'company_id' in ft.columns else ft.head(0)
    print(f'--- {cvm}: fre_tesouraria'); print(y.sort(y.columns[:3]).tail(12))
