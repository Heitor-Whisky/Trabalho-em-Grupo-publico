"""E5ar: índice completo do IPE (zips anuais da CVM no disco) para as janelas dos casos, com o protocolo numérico do link e se o PDF já está em alguma pasta de documentos baixados.
Só leitura. Uso: e5ar_ipe.py <pasta dos zips ipe_cia_aberta_AAAA.zip> <C:/motor_execucoes> <saida>"""
import sys, os, re, io, zipfile, glob
from datetime import date
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_fmt_str_lengths(200)
c = pl.col
Z, MOT, OUT = sys.argv[1:4]
JAN = {21636: [(date(2018, 11, 1), date(2020, 6, 30))], 4537: [(date(2020, 5, 1), date(2020, 8, 31))], 16101: [(date(2024, 8, 1), date(2024, 11, 30))],
       20710: [(date(2018, 1, 1), date(2019, 3, 31))], 22799: [(date(2014, 1, 1), date(2015, 4, 30))],
       80152: [(date(2020, 1, 1), date(2020, 12, 31)), (date(2021, 10, 1), date(2022, 6, 30))], 11312: [(date(2024, 6, 1), date(2025, 1, 31))]}
anos = sorted({d.year for v in JAN.values() for a, b in v for d in (a, b)} | {y for v in JAN.values() for a, b in v for y in range(a.year, b.year + 1)})
fr = []
for y in anos:
    with zipfile.ZipFile(f'{Z}/ipe_cia_aberta_{y}.zip') as z:
        for n in z.namelist():
            fr.append(pl.read_csv(io.BytesIO(z.read(n)), separator=';', encoding='latin1', infer_schema_length=0, quote_char=None, truncate_ragged_lines=True))
ipe = pl.concat(fr, how='diagonal_relaxed').unique()
ipe = ipe.with_columns(c('Codigo_CVM').cast(pl.Int64, strict=False).alias('cvm'), c('Data_Entrega').str.to_date(strict=False).alias('entrega'),
                       c('Link_Download').str.extract(r'numProtocolo=(\d+)').alias('protocolo'))
lojas = [p for p in glob.glob(MOT + '/*') if re.search(r'ipe_|atos_|ff3_leituras_|ff3_documentos', os.path.basename(p))]
tem = {}
for p in lojas:
    for f in glob.glob(p + '/**/*', recursive=True):
        m = re.fullmatch(r'(\d+)\.(pdf|PDF|zip|txt|html)', os.path.basename(f))
        if m:
            tem.setdefault(m.group(1), []).append(os.path.relpath(f, MOT).replace('\\', '/'))
for cvm, js in JAN.items():
    f = pl.lit(False)
    for a, b in js:
        f = f | c('entrega').is_between(a, b)
    x = ipe.filter(c('cvm') == cvm, f).sort('entrega', 'protocolo').select('entrega', 'Data_Referencia', 'Categoria', 'Tipo', 'Especie', 'Assunto', 'Versao', 'protocolo')
    x = x.with_columns(c('protocolo').map_elements(lambda p: ' '.join(tem.get(p, [])), return_dtype=pl.Utf8).alias('no_disco'))
    x.write_csv(f'{OUT}/e5ar_ipe_{cvm:06d}.csv')
    print(f'\n########## {cvm:06d}: {x.height} divulgações em {js}')
    print(x.write_csv())
