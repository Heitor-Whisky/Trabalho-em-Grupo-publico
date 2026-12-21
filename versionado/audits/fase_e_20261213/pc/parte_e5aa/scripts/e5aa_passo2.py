"""E5aa passos 2, 3 e 5: posições de tesouraria indeterminadas (escala_sem_vizinha e acima_de_10pct_sem_documento_que_confirme) na _e5aa2, com emitidas do mesmo documento,
intervalo do estado na temporal e linhas sem valor que as usam; os FRE do RAD a até 400 dias da referência e se o zip está no PC; o que faltaria baixar.
Uso: e5aa_passo2.py <pacote _e5aa2> <pasta do RAD> <saída>"""
import sys, json, re; from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); c = pl.col
D = Path(sys.argv[1]) / 'dados'; RAD = Path(sys.argv[2]); O = Path(sys.argv[3]); O.mkdir(parents=True, exist_ok=True)
pl.Config.set_tbl_formatting('ASCII_MARKDOWN'); pl.Config.set_tbl_rows(200); pl.Config.set_tbl_width_chars(320); pl.Config.set_tbl_cols(30); pl.Config.set_fmt_str_lengths(60)
EST = ['indeterminada_escala_sem_vizinha', 'indeterminada_acima_de_10pct_sem_documento_que_confirme']
K = ['company_id', 'especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref']
t = pl.read_parquet(D / 'acoes_docs_tesouraria.parquet').with_columns(c('doc_id').cast(pl.String))
tq = pl.read_parquet(D / 'acoes_docs_tesouraria_temporal.parquet').with_columns(c('doc_id').cast(pl.String))
em = pl.read_parquet(D / 'acoes_docs_emitidas.parquet').with_columns(c('doc_id').cast(pl.String))
print('colunas emitidas:', em.columns)
ke = [k for k in K if k in em.columns]
pos = t.filter(c('estado_tesouraria').is_in(EST) & c('tipo_doc').is_in(['ITR', 'DFP']))
tqs = tq.filter(c('estado_tesouraria').is_in(EST)).group_by(K).agg(c('estado_desde').min().alias('estado_desde'), c('estado_ate').max().alias('estado_ate'), pl.len().alias('linhas_temporal'))
tq_only = tq.filter(c('estado_tesouraria').is_in(EST) & c('tipo_doc').is_in(['ITR', 'DFP'])).select(K).unique().join(pos.select(K), on=K, how='anti')
L = pl.read_parquet(D / 'capitalizacao_documental.parquet')
uso = []
for e in ('ON', 'PN'):
    x = L.filter(c(f'tesouraria_para_leitura_{e}').is_in(EST), c('me_documental').is_null()).select('company_id', 'finalidade', 'ano_mes', c(f'tes_doc_{e}').cast(pl.String).alias('doc_id'),
              c(f'tes_ref_{e}').cast(pl.String).alias('ref'), pl.lit(e).alias('especie'))
    uso.append(x)
uso = pl.concat(uso)
cont = uso.group_by('company_id', 'especie', 'doc_id').agg((c('finalidade') == 'mensal').sum().alias('linhas_mensais_na'), (c('finalidade') != 'mensal').sum().alias('linhas_dezembro_na'))
out = (pos.join(em.select(*ke, c('emitidas').alias('emitidas_mesmo_doc')), on=ke, how='left')
          .join(tqs, on=K, how='left').join(cont, on=['company_id', 'especie', 'doc_id'], how='left')
          .with_columns(c('linhas_mensais_na').fill_null(0), c('linhas_dezembro_na').fill_null(0))
          .select('company_id', 'especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref', c('data_pub').alias('entrega'), c('tesouraria').alias('valor'), 'emitidas_mesmo_doc', 'estado_tesouraria',
                  'estado_desde', 'estado_ate', 'linhas_temporal', 'linhas_mensais_na', 'linhas_dezembro_na').sort('company_id', 'data_ref', 'especie'))
print(f'### passo 2: {out.height} posições, {out["company_id"].n_unique()} companhias (só na temporal, sem estar na principal: {tq_only.height})'); print(out); out.write_csv(O / 'p2_posicoes.csv')
print(out.group_by('estado_tesouraria').agg(pl.len(), c('company_id').n_unique().alias('cias')))
print('linhas sem valor que usam as posições: mensais', out['linhas_mensais_na'].sum(), 'dezembro', out['linhas_dezembro_na'].sum())
print('linhas NA por essas causas no painel:', uso.select('company_id', 'finalidade', 'ano_mes').n_unique())
if tq_only.height: print(tq_only)
out.select('company_id').unique().sort('company_id').write_csv(O / 'p2_companhias.csv')
# passo 3
cv = {int(x[-6:]): x for x in out['company_id'].unique()}
rows = []
import csv; csv.field_size_limit(10**9)
for r in csv.DictReader(open(RAD / 'trechos.csv', encoding='utf-8', newline='')):
    if r['tipo_doc'] != 'FRE': continue
    nomes = json.loads(r['trechos_sha256'] or '{}')
    cds = {int(k[:6]) for k in nomes if re.match(r'^\d{18}\.', k)}
    if len(cds) != 1 or not (cds & set(cv)): continue
    (cd,) = cds
    ano = next((k[6:10] for k in nomes if re.match(r'^\d{18}\.', k)), None)
    rows.append({'company_id': cv[cd], 'id_rad': r['id_rad'], 'versao': r['versao_lista'], 'ano_fre': ano, 'entrega': r['data_entrega_lista'], 'zip_bytes': int(r['zip_bytes'] or 0),
                 'zip_apagado': r['zip_apagado'], 'zip_no_disco': (RAD / f"{r['id_rad']}.zip").exists()})
fre = pl.DataFrame(rows).with_columns(c('entrega').str.to_date())
pf = out.select('company_id', 'especie', 'tipo_doc', 'doc_id', 'data_ref').join(fre, on='company_id').with_columns(dias=(c('entrega') - c('data_ref')).dt.total_days()).filter(c('dias').abs() <= 400)
print(f'\n### passo 3: FRE a até 400 dias das posições: {pf.select("company_id", "id_rad").n_unique()} FRE distintos'); 
f3 = pf.group_by('company_id', 'id_rad', 'versao', 'ano_fre', 'entrega', 'zip_bytes', 'zip_apagado', 'zip_no_disco').agg(pl.len().alias('posicoes_a_400_dias')).sort('company_id', 'entrega')
print(f3); f3.write_csv(O / 'p3_fre_400_dias.csv')
print('zip_apagado=nao e no disco:', f3.filter(c('zip_apagado') == 'nao').height, f3.filter(c('zip_no_disco')).height)
# passo 5: por posição, há FRE com zip no PC? senão, o mais próximo a baixar
cob = pf.group_by('company_id', 'especie', 'tipo_doc', 'doc_id', 'data_ref').agg(c('zip_no_disco').any().alias('tem_zip_no_pc'))
sem = out.select('company_id', 'especie', 'tipo_doc', 'doc_id', 'data_ref').join(cob, on=['company_id', 'especie', 'tipo_doc', 'doc_id', 'data_ref'], how='left').with_columns(c('tem_zip_no_pc').fill_null(False))
falta = sem.filter(~c('tem_zip_no_pc'))
mais = pf.filter(~c('zip_no_disco')).join(falta.select('company_id', 'especie', 'doc_id'), on=['company_id', 'especie', 'doc_id']).with_columns(ad=c('dias').abs()).sort('ad').group_by('company_id', 'especie', 'doc_id').first()
print(f'\n### passo 5: posições sem FRE no PC a até 400 dias: {falta.height} de {sem.height}; sem nenhum FRE na lista a 400 dias: {falta.join(mais.select("company_id","especie","doc_id"), on=["company_id","especie","doc_id"], how="anti").height}')
precisa = mais.select('id_rad', 'zip_bytes').unique()
print('documentos a baixar (um FRE por posição, o mais próximo; os mesmos FRE contam uma vez):', precisa.height, '| MB:', round(precisa['zip_bytes'].sum() / 1e6, 1))
mais.sort('company_id', 'data_ref').write_csv(O / 'p5_a_baixar.csv'); sem.write_csv(O / 'p5_cobertura.csv')
print(mais.select('company_id', 'especie', 'doc_id', 'data_ref', 'id_rad', 'entrega', 'dias', 'zip_bytes').sort('company_id', 'data_ref'))
