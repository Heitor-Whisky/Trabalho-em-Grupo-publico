import csv
import io
import zipfile

import polars as pl

pl.Config.set_tbl_cols(20); pl.Config.set_tbl_width_chars(300); pl.Config.set_fmt_str_lengths(90); pl.Config.set_tbl_rows(60)


def ler(ano):
    z = zipfile.ZipFile(f'data/audits/revisao_v11_20261004/evidencias/E10_subscricoes_direitos/fontes/ipe_cia_aberta_{ano}.zip')
    txt = z.read(z.namelist()[0]).decode('latin1')
    lines = txt.splitlines()
    header = lines[0].split(';')
    rows = []
    for ln in lines[1:]:
        parts = ln.split(';')
        if len(parts) > len(header):  # ';' inside Assunto: join the middle
            k = len(parts) - len(header)
            i = header.index('Assunto')
            parts = parts[:i] + [';'.join(parts[i:i + k + 1])] + parts[i + k + 1:]
        if len(parts) == len(header):
            rows.append(parts)
    return pl.DataFrame(rows, schema=header, orient='row')


df = ler(2014)
print(df.columns, df.height)
print(df.filter(pl.col('Codigo_CVM').cast(pl.Int64) == 20060).select(['Data_Entrega', 'Categoria', 'Tipo', 'Especie', 'Assunto', 'Link_Download']).sort('Data_Entrega'))
print(df['Categoria'].value_counts().sort('count', descending=True).head(30))
