"""E5as, complemento (local até o branch ser limpo): descartes da tesouraria das outras reapresentações com linha no e04 (regra igual para todas) e a linha do FRE 38413
da 022799 com a evidência do FRE 39241. Só leitura. Uso: e5as_completar.py <pacote_e5aq> <insumos_corte_20261130/cvm> <trechos FRE do RAD> <master> <proposta anterior> <saida>"""
import sys, csv, io, hashlib, zipfile
from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_fmt_float("full"); pl.Config.set_tbl_rows(60); pl.Config.set_tbl_width_chars(250); pl.Config.set_fmt_str_lengths(80)
c = pl.col
P, CVM, TR, M, ANT, OUT = map(Path, sys.argv[1:7])
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
em = pl.read_parquet(P / 'dados/acoes_docs_emitidas.parquet'); tt = pl.read_parquet(P / 'dados/acoes_docs_tesouraria_temporal.parquet')
er = pl.read_parquet(P / 'dados/acoes_docs_errata_reapresentacao.parquet').filter(c('errata_tesouraria'))
cd = pl.read_parquet(P / 'dados/capitalizacao_documental.parquet')
pub = em.select('doc_id', 'data_pub').unique('doc_id')
er = er.join(pub.rename({'doc_id': 'doc_id_reapresentado', 'data_pub': 'pub_reap'}), on='doc_id_reapresentado', how='left').join(pub.rename({'data_pub': 'pub_orig'}), on='doc_id', how='left')
usados = set()
for esp in ('ON', 'PN'):
    usados |= {(x, d, esp) for x, d in cd.select('company_id', f'tes_doc_{esp}').drop_nulls().unique().rows()}   # por espécie
def composicao(tipo, doc):
    ano = int(str(er.filter(c('doc_id_reapresentado') == doc)['data_ref'][0])[:4]); t = tipo.lower()
    z = CVM / t / f'{t}_cia_aberta_{ano}.zip'
    with zipfile.ZipFile(z) as zz:
        cab = pl.read_csv(io.BytesIO(zz.read(f'{t}_cia_aberta_{ano}.csv')), separator=';', encoding='latin1', infer_schema_length=0)
        comp = pl.read_csv(io.BytesIO(zz.read(f'{t}_cia_aberta_composicao_capital_{ano}.csv')), separator=';', encoding='latin1', infer_schema_length=0)
    k = cab.filter(c('ID_DOC') == doc)
    if not k.height:
        return None
    k = k.row(0, named=True)
    r = comp.filter(c('CNPJ_CIA') == k['CNPJ_CIA'], c('DT_REFER') == k['DT_REFER'], c('VERSAO') == k['VERSAO']).row(0, named=True)
    campos = ['CNPJ_CIA', 'DT_REFER', 'VERSAO', 'QT_ACAO_ORDIN_CAP_INTEGR', 'QT_ACAO_PREF_CAP_INTEGR', 'QT_ACAO_TOTAL_CAP_INTEGR', 'QT_ACAO_ORDIN_TESOURO', 'QT_ACAO_PREF_TESOURO']
    return (f'{tipo} {doc} ({t}_cia_aberta_{ano}.zip::{t}_cia_aberta_composicao_capital_{ano}.csv)', sha(z), f'{t}_cia_aberta_composicao_capital_{ano}.csv: ' + '; '.join(f'{x} {r[x]}' for x in campos))
ja = {(r['company_id'], r['doc_id'], r['especie']) for r in csv.DictReader(open(ANT / 'proposta_descartes_curados_2_25.csv', encoding='utf-8'))}
novas, so_lista = [], []
for r in er.sort('company_id', 'doc_id', 'especie').iter_rows(named=True):
    if (r['company_id'], r['doc_id'], r['especie']) in ja: continue
    if (r['company_id'], r['doc_id'], r['especie']) not in usados:
        so_lista.append(r); continue
    ev = composicao(r['tipo_doc'], r['doc_id_reapresentado'])
    assert ev is not None, r
    cv = r['company_id'][-6:]; nomed = 'ITR' if r['tipo_doc'] == 'ITR' else 'DFP'
    novas.append({'caso': f"E5as_{cv}_{r['doc_id']}_{r['especie']}", 'company_id': r['company_id'], 'especie': r['especie'], 'doc_id': r['doc_id'], 'campos': 'tesouraria',
        'motivo': f"{nomed} de {r['data_ref']} entregue em {r['pub_orig']} com tesouraria de {r['tesouraria']:,.0f} {r['especie']}; a reapresentação do mesmo documento ({r['doc_id_reapresentado']}, {r['pub_reap']}) traz {r['tesouraria_versao_final']:,.0f}".replace(',', '.'),
        'evidencia_disponivel_desde': str(r['pub_reap']), 'evidencia_doc': ev[0], 'sha256': ev[1], 'trecho_literal': ev[2], 'nota': 'reapresentação do mesmo documento; regra igual para todas (E5as)'})
h = next(csv.reader(io.StringIO((M / 'descartes_curados_2_25.csv').read_text('utf-8').splitlines()[0])))
with open(OUT / 'proposta_descartes_curados_2_25_complemento.csv', 'w', encoding='utf-8', newline='') as f:
    w = csv.DictWriter(f, fieldnames=h, lineterminator='\n'); w.writeheader(); [w.writerow(x) for x in novas]
print('descartes novos:', len(novas)); [print(x['caso'], x['evidencia_disponivel_desde'], x['evidencia_doc'], x['trecho_literal'][-110:]) for x in novas]
print('\nreapresentações sem linha no e04 (só listadas):')
pl.DataFrame(so_lista).select('company_id', 'tipo_doc', 'data_ref', 'especie', 'doc_id', 'pub_orig', 'tesouraria', 'tesouraria_versao_final', 'doc_id_reapresentado', 'pub_reap').write_csv(OUT / 'reapresentacoes_sem_linha_no_e04.csv')
print(pl.read_csv(OUT / 'reapresentacoes_sem_linha_no_e04.csv'))
# 022799, FRE 38413 com a evidência do 39241
x = sorted((TR / '39241').glob('*fre__CapitalSocial.xml'))[0]
ant = {r['doc_id']: r for r in csv.DictReader(open(ANT / 'proposta_leituras_curadas_2_25.csv', encoding='utf-8'))}
b = dict(ant['39241']); p39 = str(em.filter(c('company_id') == 'BR_CVM_022799', c('doc_id') == '39241')['data_pub'][0]); p38 = str(em.filter(c('company_id') == 'BR_CVM_022799', c('doc_id') == '38413')['data_pub'][0])
assert b['sha256'] == sha(x)
b.update(caso='L_022799_38413_ON', doc_id='38413', evidencia_disponivel_desde=p39, evidencia_doc=f'FRE 39241, quadro 17.1 ({x.name}): o mesmo quadro do FRE 38413, cujo trecho não está no disco',
         nota=f'FRE 38413 entregue em {p38}; prova pelo FRE seguinte (39241, {p39}): a linha leva a marca de prova posterior; RCA de homologação de 30/08/2013 no índice do IPE (não lida)')
h = next(csv.reader(io.StringIO((M / 'leituras_curadas_2_25.csv').read_text('utf-8').splitlines()[0])))
with open(OUT / 'proposta_leituras_curadas_2_25_complemento.csv', 'w', encoding='utf-8', newline='') as f:
    w = csv.DictWriter(f, fieldnames=h, lineterminator='\n'); w.writeheader(); w.writerow(b)
print('\n38413:', {k: b[k] for k in ('caso', 'evidencia_disponivel_desde', 'evidencia_doc', 'sha256')})
r = cd.filter(c('company_id') == 'BR_CVM_022799', c('ano_mes') == '2014-05', c('finalidade') == 'mensal').row(0, named=True)
print('05/2014: antes', r['me_documental'], '| depois (calculado)', round((11787203 - (r['tes_ON'] or 0)) * r['p_ON'], 2), '| série', r['mktcap_serie_v2'], '| a', r['a'])
