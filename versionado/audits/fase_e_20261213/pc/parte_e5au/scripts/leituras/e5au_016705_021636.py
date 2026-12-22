"""Leituras à parte (sem baixar nada): 016705 em 2023 (o que cria as PN) e 021636 (classes de PN em 2020).
Uso: e5au_016705_021636.py <pasta fre do corte da 2.25> <pasta ipe da ff3_v2_1> <trechos do RAD> <pacote _r47> <pacote _e5at>"""
import sys, io, zipfile, hashlib
from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_tbl_rows(200); pl.Config.set_tbl_cols(40); pl.Config.set_tbl_width_chars(400); pl.Config.set_fmt_str_lengths(160); pl.Config.set_fmt_float("full")
c = pl.col; FRE, IPE, TR, PA, PB = sys.argv[1:6]
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
def ler(z, n): return pl.read_csv(io.BytesIO(z.read(n)), separator=';', encoding='latin1', infer_schema_length=0, quote_char=None, truncate_ragged_lines=True)
def fre(cd, anos, membros):
    for ano in anos:
        p = f'{FRE}/fre_cia_aberta_{ano}.zip'
        with zipfile.ZipFile(p) as z:
            idx = ler(z, f'fre_cia_aberta_{ano}.csv').filter(c('CD_CVM').cast(pl.Int64, strict=False) == cd)
            ids = idx['ID_DOC'].to_list()
            print(f'\n==== fre_cia_aberta_{ano}.zip sha256 {sha(p)} | FRE da companhia: {idx.select("ID_DOC", "VERSAO", "DT_REFER", "DT_RECEB").rows()}')
            for m in membros:
                n = f'fre_cia_aberta_{m}_{ano}.csv'
                if n not in z.namelist(): print('  sem', n); continue
                d = ler(z, n); k = 'ID_Documento' if 'ID_Documento' in d.columns else 'ID_DOC'
                x = d.filter(c(k).is_in(ids))
                print(f'  -- {n}: {x.height} linhas'); 
                for r in x.iter_rows(named=True): print('    ', {a: b for a, b in r.items() if b not in (None, '')})

print('########## 1a. 016705: FRE de 2022 a 2025, quadros de capital')
fre(16705, (2022, 2023, 2024), ('capital_social', 'capital_social_aumento', 'capital_social_desdobramento', 'capital_social_reducao', 'capital_social_titulo_conversivel', 'capital_social_classe_acao', 'distribuicao_capital_classe_acao'))
print('\n########## FRE 128640 v3 (RAD, trechos)')
for f in sorted(Path(TR, '128640').glob('*')):
    print(f'-- {f.name} sha256 {sha(f)}'); print(f.read_text('utf-8', errors='replace')[:1500])

print('\n########## 1b. índice do IPE de 2023 (e 2022 a partir de 11/2022), 016705')
fr = []
for ano in (2022, 2023):
    with zipfile.ZipFile(f'{IPE}/ipe_cia_aberta_{ano}.zip') as z:
        for n in z.namelist(): fr.append(ler(z, n))
ipe = pl.concat(fr, how='diagonal_relaxed').unique().with_columns(c('Link_Download').str.extract(r'numProtocolo=(\d+)').alias('protocolo'))
x = ipe.filter(c('Codigo_CVM').cast(pl.Int64, strict=False) == 16705, c('Data_Entrega') >= '2022-11-01', c('Data_Entrega') <= '2024-01-31')
print(x.select('protocolo', 'Categoria', 'Tipo', 'Especie', 'Assunto', 'Data_Referencia', 'Data_Entrega', 'Tipo_Apresentacao').sort('Data_Entrega', 'protocolo'))

print('\n########## 1c. linhas mensais de 01/2023 a 01/2024')
cols = ['ano_mes', 'finalidade', 'emitidas_ON', 'doc_ON', 'tipo_doc_ON', 'pub_ON', 'emitidas_PN', 'doc_PN', 'tipo_doc_PN', 'pub_PN', 'tes_ON', 'tes_doc_ON', 'tes_PN', 'tes_doc_PN', 'q_ON', 'q_PN', 'p_ON', 'p_PN', 'me_documental', 'mktcap_serie_v2', 'causa_sem_valor', 'tesouraria_para_leitura_PN']
for nome, P in (('_r47', PA), ('_e5at', PB)):
    d = pl.read_parquet(P + '/dados/capitalizacao_documental.parquet').filter(c('company_id') == 'BR_CVM_016705', c('ano_mes') >= '2023-01', c('ano_mes') <= '2024-01')
    print(nome); print(d.select([k for k in cols if k in d.columns]).sort('finalidade', 'ano_mes'))

print('\n########## 1d. emitidas e tesouraria da 016705 nos documentos de 2022 a 2024 (_e5at)')
e = pl.read_parquet(PB + '/dados/acoes_docs_emitidas.parquet').filter(c('company_id') == 'BR_CVM_016705', c('data_pub') >= pl.date(2022, 6, 1), c('data_pub') <= pl.date(2024, 8, 31))
print(e.select('especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref', 'data_pub', 'emitidas', 'tipo_capital', 'estado_emitidas', 'descartado_por_inconsistencia', 'evidencia_exclusao', 'ln_razao_anterior', 'ln_razao_proximo', 'data_autorizacao_17_1').sort('data_pub', 'doc_id', 'especie'))
for t in ('acoes_docs_descartados', 'acoes_docs_quantidade_impossivel', 'reconciliacao_quantidades'):
    d = pl.read_parquet(f'{PB}/dados/{t}.parquet')
    if 'company_id' in d.columns:
        d = d.filter(c('company_id') == 'BR_CVM_016705')
        print(f'\n-- {t}: {d.height} linhas | colunas {d.columns}')
        print(d.filter(pl.any_horizontal(c(k).cast(pl.Utf8).str.contains('2023') for k in d.columns if 'data' in k or 'ref' in k or 'pub' in k) if any(('data' in k or 'ref' in k or 'pub' in k) for k in d.columns) else pl.lit(True)).head(40))

print('\n########## 1e. B3: 016705 de 01/03/2023 a 30/06/2023')
bd = pl.read_parquet(PB + '/camada_dados/dados/base_diaria.parquet').filter(c('company_id') == 'BR_CVM_016705', c('data') >= pl.date(2023, 3, 1), c('data') <= pl.date(2023, 6, 30))
print(bd.select('data', 'ticker', 'isin', 'fechamento', 'negocios', 'quantidade', 'razao_evento_dia', 'evento_dia', 'fator_ajuste').sort('ticker', 'data'))
for t in ('eventos_ledger', 'eventos_composicao'):
    d = pl.read_parquet(f'{PB}/dados/{t}.parquet').filter(c('company_id') == 'BR_CVM_016705'); print(f'-- {t}'); print(d)
bd2 = pl.read_parquet(PB + '/camada_dados/dados/base_diaria.parquet').filter(c('company_id') == 'BR_CVM_016705')
print(bd2.group_by('ticker', 'isin').agg(c('data').min().alias('primeiro'), c('data').max().alias('ultimo'), pl.len()).sort('primeiro'))

print('\n########## 2. 021636: classes de PN no FRE de 2019 e 2020')
fre(21636, (2019, 2020), ('capital_social', 'capital_social_classe_acao', 'distribuicao_capital_classe_acao', 'direito_acao'))
