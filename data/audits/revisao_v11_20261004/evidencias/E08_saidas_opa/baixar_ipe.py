"""E08 - passo 2: baixa os conjuntos IPE da CVM (documentos eventuais: fatos relevantes, comunicados, editais de OPA)
de 2010 a 2026 e extrai os documentos das companhias das janelas de saída. Rodar da raiz do projeto."""
import sys
import io
import zipfile
from pathlib import Path
import polars as pl

sys.path.insert(0, str(Path(__file__).parent))
from fontes_util import baixar, OUT

URL = 'https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/IPE/DADOS/ipe_cia_aberta_{}.zip'
jan = pl.read_csv(OUT / 'janelas_saida.csv', schema_overrides={'cvm_code': pl.Utf8})
codes = sorted({str(int(c)) for c in jan['cvm_code'].drop_nulls()})
frames = []
for y in range(2010, 2027):
    p = baixar(URL.format(y), f'ipe_cia_aberta_{y}.zip',
               f'CVM Dados Abertos - IPE (documentos eventuais) {y}', None)
    with zipfile.ZipFile(p) as z:
        name = [n for n in z.namelist() if n.endswith('.csv')][0]
        raw = z.read(name).decode('latin-1')
    df = pl.read_csv(io.StringIO(raw), separator=';', infer_schema_length=0, quote_char=None, truncate_ragged_lines=True)
    df = df.with_columns(pl.col('Codigo_CVM').str.strip_chars().cast(pl.Int64).cast(pl.Utf8).alias('cvm'))
    frames.append(df.filter(pl.col('cvm').is_in(codes)).with_columns(pl.lit(y).alias('ano_arquivo')))
ipe = pl.concat(frames, how='diagonal_relaxed')
ipe.write_csv(OUT / 'ipe_companhias_saida.csv')
print(ipe.shape)
print(ipe.group_by('Categoria').len().sort('len', descending=True))
