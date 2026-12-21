"""E5aa: resumo final. Conferência do percentual (0,001 ponto e meia casa do arredondamento de 2 casas), posições com linhas NA e o que o 15.1 diz,
e, para as posições sem 15.1 lido, os FRE listados nos dados abertos (todas as versões, fre_cia_aberta_<ano>.csv) a até 400 dias. Uso: <pasta de saídas> <pasta fre_capital>"""
import sys, io, csv, zipfile; from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); c = pl.col; O = Path(sys.argv[1]); F = Path(sys.argv[2])
pl.Config.set_tbl_formatting('ASCII_MARKDOWN'); pl.Config.set_tbl_rows(200); pl.Config.set_tbl_width_chars(300); pl.Config.set_tbl_cols(30)
da = pl.read_csv(O / 'p_15_1_dados_abertos.csv', infer_schema_length=0).filter(c('situacao') == 'lido').with_columns(
    [c(x).cast(pl.Float64, strict=False) for x in ('quantidade', 'percentual', 'total_classe', 'fracao_pct')])
da = da.with_columns(dif=(c('fracao_pct') - c('percentual')).abs()).with_columns(
    conferencia=pl.when(c('total_classe') == 0).then(pl.lit('classe_sem_acoes')).when(c('dif') <= 0.001).then(pl.lit('confere_0001'))
    .when(c('dif') <= 0.005).then(pl.lit('so_arredondamento_2_casas')).otherwise(pl.lit('nao_confere')))
print('### conferência do percentual (linhas lidas nos dados abertos)'); print(da.group_by('conferencia').len().sort('conferencia'))
nc = da.filter(c('conferencia').is_in(['nao_confere', 'so_arredondamento_2_casas'])); print(nc.filter(c('conferencia') == 'nao_confere').select('company_id', 'especie', 'id_doc', 'dt_refer', 'quantidade', 'percentual', 'total_classe', 'fracao_pct')); nc.write_csv(O / 'p4_percentual_nao_confere.csv')
da.write_csv(O / 'p_15_1_dados_abertos_conferido.csv')
lei = pl.read_csv(O / 'p4_15_1_por_posicao.csv', infer_schema_length=0)
res = pl.read_csv(O / 'p_resumo_por_posicao.csv', infer_schema_length=0)
com = res.filter((c('linhas_mensais_na').cast(pl.Int64) + c('linhas_dezembro_na').cast(pl.Int64)) > 0)
print(f'\n### posições que deixam linhas NA: {com.height}')
print(lei.join(com.select('company_id', 'especie', 'doc_id'), on=['company_id', 'especie', 'doc_id']).select('company_id', 'especie', 'doc_id', 'data_ref', 'entrega', 'valor', 'emitidas_mesmo_doc', 'id_doc', 'versao', 'entregue', 'dias', 'quantidade', 'percentual', 'bate', 'entregue_ate_a_posicao').sort('company_id', 'data_ref', 'especie', 'entregue'))
nl = res.filter(c('causa') == '15.1 não lido').select('company_id', 'especie', 'doc_id', 'data_ref')
docs = []
for zp in sorted(F.glob('fre_cia_aberta_20??.zip')):
    z = zipfile.ZipFile(zp); s = z.read(f'fre_cia_aberta_{zp.stem[-4:]}.csv').decode('latin-1')
    for r in csv.DictReader(io.StringIO(s), delimiter=';'):
        docs.append({'company_id': f"BR_CVM_{int(r['CD_CVM']):06d}" if r['CD_CVM'].isdigit() else '', 'id_doc': r['ID_DOC'], 'versao': r['VERSAO'], 'dt_refer': r['DT_REFER'], 'entregue': r['DT_RECEB']})
docs = pl.DataFrame(docs).with_columns(c('entregue').str.to_date())
cand = nl.with_columns(c('data_ref').str.to_date()).join(docs, on='company_id').with_columns(dias=(c('entregue') - c('data_ref')).dt.total_days()).filter(c('dias').abs() <= 400)
print(f'\n### passo 5: {nl.height} posições sem 15.1 lido; FRE listados nos dados abertos a até 400 dias: {cand["id_doc"].n_unique()}')
print(cand.group_by('company_id', 'id_doc', 'versao', 'dt_refer', 'entregue').agg(pl.len().alias('posicoes')).sort('company_id', 'entregue'))
mais = cand.with_columns(ad=c('dias').abs()).sort('ad').group_by('company_id', 'especie', 'doc_id').first()
print('um FRE por posição (o mais próximo): documentos distintos', mais['id_doc'].n_unique()); print(mais.sort('company_id', 'data_ref'))
cand.write_csv(O / 'p5_fre_listados_sem_leitura.csv'); mais.write_csv(O / 'p5_a_baixar.csv')
