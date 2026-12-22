"""E5aj A (complemento): o grupamento de 01/2015 da 011398 nas fontes da camada. FRE 17.3 nos zips da CVM (fre_cia_aberta_2014 a 2016, todas as versões) e
coletas de eventos da B3 (pastas EVENTOS_B da configuração). Uso: e5aj_a2_fontes.py <dir_fre_zips> <saida> <pasta_b3> [<pasta_b3> ...]"""
import sys, io, zipfile, pathlib
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(80); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(260); pl.Config.set_fmt_str_lengths(60)
FRE, OUT, *B3 = sys.argv[1:]
CNPJ = '15.115.504/0001-24'
print('### FRE 17.3 (desdobramento, grupamento, bonificação), zips da CVM, CNPJ', CNPJ)
for a in (2014, 2015, 2016):
    z = zipfile.ZipFile(f'{FRE}/fre_cia_aberta_{a}.zip')
    for n in z.namelist():
        if 'desdobramento' in n.lower() or 'grupamento' in n.lower():
            x = pl.read_csv(io.BytesIO(z.read(n)), separator=';', encoding='latin1', infer_schema_length=0)
            col = next(k for k in x.columns if k.startswith('CNPJ'))
            y = x.filter(pl.col(col) == CNPJ)
            print(a, n, 'linhas da companhia:', y.height, '| linhas no arquivo:', x.height); print(y) if y.height else None
print('\n### coletas de eventos da B3 (EVENTOS_B): linhas com 011398, 15115504, TIBR ou CRPG')
chaves = ('011398', '11398', '15115504', 'TIBR', 'CRPG')
for d in B3:
    for f in sorted(pathlib.Path(d).rglob('*')):
        if not f.is_file() or f.suffix.lower() not in ('.csv', '.json', '.parquet', '.txt'):
            continue
        if f.suffix.lower() == '.parquet':
            x = pl.read_parquet(f).cast(pl.Utf8, strict=False)
            if x.width == 0 or x.height == 0:
                print(f, 'vazio'); continue
            hit = x.filter(pl.any_horizontal([pl.col(k).cast(pl.Utf8).str.contains('|'.join(chaves)) for k in x.columns]))
            print(f, 'linhas:', x.height, '| com a companhia:', hit.height); print(hit) if hit.height and 'dinheiro' not in f.name else None
        else:
            t = f.read_text(encoding='utf-8', errors='replace').splitlines()
            hit = [l for l in t if any(k in l for k in chaves)]
            print(f, 'linhas:', len(t), '| com a companhia:', len(hit))
            for l in hit[:20]:
                print('   ', l[:300])
