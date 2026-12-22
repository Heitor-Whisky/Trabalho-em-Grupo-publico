"""Leituras à parte, 2: 016705 (linhas com PN de 2022 a 2024; coleta do RAD dos FRE 128211, 128558 e 128640), 021636 (quadro de classes do FRE 104233, com sha256 do zip)
e as classes de PN dos documentos mais próximos de cada conversão curada (acoes_docs_classes, a tabela do clsd no e04).
Uso: e5au_leituras_2.py <pacote _e5at> <conversoes_curadas.csv> <pasta fre do corte da 2.25> <trechos do RAD>"""
import sys, io, zipfile, hashlib
from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(200); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(300); pl.Config.set_fmt_str_lengths(120)
c = pl.col; PB, CONV, FRE, TR = sys.argv[1:5]
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
d = pl.read_parquet(PB + '/dados/capitalizacao_documental.parquet').filter(c('company_id') == 'BR_CVM_016705')
print('016705: linhas no pacote:', d.height, '| meses:', d['ano_mes'].min(), 'a', d['ano_mes'].max())
print('linhas com emitidas_PN = 200.000:', d.filter(c('emitidas_PN') == 200000).select('ano_mes', 'finalidade', 'doc_PN', 'me_documental').rows())
print('linhas de 2022 a 2024:', d.filter(c('ano_mes') >= '2022-01', c('ano_mes') <= '2024-06').select('ano_mes', 'finalidade', 'emitidas_PN', 'doc_PN', 'me_documental').sort('finalidade', 'ano_mes').rows())
for doc in ('128211', '128558', '128640'):
    p = Path(TR, doc); fs = sorted(p.glob('*')) if p.exists() else []
    print(f'coleta do RAD, FRE {doc}:', [f.name for f in fs] or 'não coletado')
print('\n021636: quadro de classes')
for ano in (2020, 2021):
    zp = f'{FRE}/fre_cia_aberta_{ano}.zip'
    with zipfile.ZipFile(zp) as z:
        for n in (f'fre_cia_aberta_capital_social_classe_acao_{ano}.csv', f'fre_cia_aberta_distribuicao_capital_classe_acao_{ano}.csv'):
            x = pl.read_csv(io.BytesIO(z.read(n)), separator=';', encoding='latin1', infer_schema_length=0, quote_char=None, truncate_ragged_lines=True)
            x = x.filter(c('CNPJ_Companhia') == '08.534.605/0001-74')
            print(f'{Path(zp).name} (sha256 {sha(zp)}) :: {n}: {x.height} linha(s)')
            for r in x.iter_rows(named=True): print('   ', {k: v for k, v in r.items() if v not in (None, '')})
print('\nclasses de PN por conversão curada (acoes_docs_classes)')
cl = pl.read_parquet(PB + '/dados/acoes_docs_classes.parquet')
cv = pl.read_csv(CONV, infer_schema_length=0)
print(cv.columns)
for r in cv.iter_rows(named=True):
    v = r['data_vigencia']; x = cl.filter(c('company_id') == r['company_id']).with_columns(c('data_pub').cast(pl.Utf8))
    antes = x.filter(c('data_pub') <= v).sort('data_pub').tail(1)['doc_id'].to_list()
    depois = x.filter(c('data_pub') > v).sort('data_pub').head(1)['doc_id'].to_list()
    perto = x.filter(c('doc_id').is_in(antes + depois)).select('doc_id', 'versao', 'data_pub', 'classe', 'q').sort('data_pub', 'classe').rows()
    todas = sorted(set(x['classe'].to_list()))
    letras = [k for k in (r['classe_origem'], r['classe_destino']) if k not in ('ON', 'PN', 'UNT')]
    falta_dest = r['classe_destino'] not in ('ON',) and (r['classe_destino'] != 'PN' or todas) and r['classe_destino'] not in [p[3] for p in perto] and not (r['classe_destino'] == 'PN' and not todas)
    print(f"{r['company_id']} {r['classe_origem']}->{r['classe_destino']} {v} q {r.get('q_convertida')}: classes nos documentos mais próximos {perto} | classes em toda a tabela {todas}"
          f" | destino {'NÃO existe' if falta_dest else 'existe ou companhia sem classes'} | origens/destinos com letra: {letras}")
