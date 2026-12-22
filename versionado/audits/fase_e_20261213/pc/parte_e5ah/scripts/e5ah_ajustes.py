"""E5ah, ajustes da revisão: (1) 021636 com a prova do ITR 104329 (posição de 31/03/2021, depois da linha de 01/03/2021); (2) conferência caso a caso das linhas
com a razão ao quadrado; (3) 020028: quais documentos dão 1,5 mi; (4) 016101: trecho só literal. Só lê.
Uso: python -I e5ah_ajustes.py <safra_itr_dfp> <pacote_dados> <saidas>"""
import sys, csv, io, zipfile, hashlib
from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8')
SAF, PAC, OUT = (Path(x) for x in sys.argv[1:4])
c = pl.col
pl.Config.set_tbl_rows(60); pl.Config.set_tbl_width_chars(250); pl.Config.set_tbl_cols(20)
def sha_f(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()
COMP = ('CNPJ_CIA', 'DT_REFER', 'VERSAO', 'QT_ACAO_ORDIN_CAP_INTEGR', 'QT_ACAO_PREF_CAP_INTEGR', 'QT_ACAO_TOTAL_CAP_INTEGR')
zp = SAF / 'itr' / 'itr_cia_aberta_2021.zip'
z = zipfile.ZipFile(zp)
rr = [r for r in csv.DictReader(io.TextIOWrapper(z.open('itr_cia_aberta_composicao_capital_2021.csv'), encoding='latin-1'), delimiter=';') if r['CNPJ_CIA'] == '08.534.605/0001-74' and r['DT_REFER'] == '2021-03-31']
ix = [r for r in csv.DictReader(io.TextIOWrapper(z.open('itr_cia_aberta_2021.csv'), encoding='latin-1'), delimiter=';') if r['CNPJ_CIA'] == '08.534.605/0001-74' and r['DT_REFER'] == '2021-03-31']
assert len(rr) == 1 and rr[0]['QT_ACAO_ORDIN_CAP_INTEGR'] == '31352518' and rr[0]['QT_ACAO_PREF_CAP_INTEGR'] == '10367206' and ix[0]['ID_DOC'] == '104329'
s21 = sha_f(zp)
em = pl.read_parquet(PAC / 'acoes_docs_emitidas.parquet')
desc = em.filter((c('company_id') == 'BR_CVM_021636') & c('doc_id').cast(pl.Utf8).is_in(['100847', '102792'])).select('doc_id', 'especie', 'emitidas', 'descartado_por_inconsistencia', 'evidencia_exclusao')
print(desc)
dd = {(str(r['doc_id']), r['especie']): r['descartado_por_inconsistencia'] for r in desc.iter_rows(named=True)}
rows = list(csv.DictReader(open(OUT / 'descartes_proposta.csv', encoding='utf-8')))
for r in rows:
    if r['company_id'] == 'BR_CVM_021636' and not r['evidencia_doc'].startswith('ITR 104329'):
        r['evidencia_disponivel_desde'] = ix[0]['DT_RECEB']
        r['evidencia_doc'] = 'ITR 104329 (itr_cia_aberta_2021.zip::itr_cia_aberta_composicao_capital_2021.csv; ID_DOC pelo itr_cia_aberta_2021.csv)'
        r['sha256'] = s21
        r['trecho_literal'] = 'itr_cia_aberta_composicao_capital_2021.csv: ' + '; '.join(f'{k} {rr[0][k]}' for k in COMP)
        r['nota'] = r['nota'].split('. Segunda prova:')[0] + ('. Sinais anteriores, que não cobrem a data da linha: a linha Emitido do próprio FRE (entrega do FRE) e a DFP 102453 (30/03/2021, posição de 31/12/2020, '
                    'descartada no pacote). No pacote, o documento ' + r['doc_id'] + (' JÁ está descartado por inconsistência' if dd.get((r['doc_id'], r['especie'])) else ' não está descartado')
                    + '. PR 135: sem descarte; só o fluxo de 2016-12-23 "substitui" da 021636')
    if r['company_id'] == 'BR_CVM_016101' and ' (milhares)' in r['trecho_literal']:
        r['trecho_literal'] = r['trecho_literal'].replace(' (milhares)', '')
        r['nota'] = 'quantidades do ITR em milhares (134576 = 134.576.000). ' + r['nota']
with open(OUT / 'descartes_proposta.csv', 'w', newline='', encoding='utf-8') as fo:
    w = csv.DictWriter(fo, list(rows[0].keys())); w.writeheader(); w.writerows(rows)
print('propostas reescritas:', len(rows))
# (3) 020028: documentos das linhas com 1,5 mi
cd = pl.read_parquet(PAC / 'capitalizacao_documental.parquet')
print(cd.filter((c('company_id') == 'BR_CVM_020028') & (c('emitidas_ON') == 1.5e6)).group_by('doc_ON').agg(pl.len(), c('ano_mes').min().alias('de'), c('ano_mes').max().alias('ate')).sort('doc_ON'))
# (2) linhas com a razão ao quadrado: quantidade do documento, estado e documento seguinte
q2 = pl.read_csv(OUT / 'pares_linhas_que_aplicam.csv', infer_schema_length=0).filter(c('aplicacao') == 'razao_ao_quadrado')
emn = em.filter(c('especie') == 'PN').select('company_id', c('doc_id').cast(pl.Utf8).alias('doc_PN'), 'emitidas_no_documento', 'data_pub').unique(['company_id', 'doc_PN'])
x = cd.filter(c('company_id').is_in(q2['company_id'].unique().to_list())).select('company_id', 'ano_mes', 'emitidas_PN', c('doc_PN').cast(pl.Utf8), 'ref_efetiva_PN', 'estado_PN', 'me_PN')
x = x.join(q2.select('company_id', 'ano_mes', 'razao', 'data_ex'), on=['company_id', 'ano_mes'], how='inner').join(emn, on=['company_id', 'doc_PN'], how='left')
nxt = cd.select('company_id', 'ano_mes', 'emitidas_PN', c('doc_PN').cast(pl.Utf8).alias('doc_seg')).sort('company_id', 'ano_mes')
for cia in q2['company_id'].unique().sort().to_list():
    print('\n###', cia)
    print(x.filter(c('company_id') == cia).sort('ano_mes').select('ano_mes', 'data_ex', 'razao', 'doc_PN', 'ref_efetiva_PN', 'emitidas_no_documento', 'emitidas_PN', 'estado_PN', 'me_PN'))
    am = x.filter(c('company_id') == cia)['ano_mes'].max()
    print('linhas seguintes:', nxt.filter((c('company_id') == cia) & (c('ano_mes') > am)).head(3).to_dicts())
