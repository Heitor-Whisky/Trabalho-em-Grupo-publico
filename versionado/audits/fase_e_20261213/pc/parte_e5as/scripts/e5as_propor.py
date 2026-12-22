"""E5as: proposta de linhas curadas (021636 conversão; descartes da tesouraria de 004537 e 016705; leituras de 022799; quantidade da ata de 016101)
e linhas do e04 antes e depois. Os "depois" são CALCULADOS aqui pelo mecanismo descrito em cada bloco, não saem de uma rodada do motor. Só leitura.
Uso: e5as_propor.py <pacote_e5aq> <trechos FRE do RAD> <pasta IPE e5as> <PDF 748234> <master: pasta com os CSV do insumo> <saida> <pasta dos zips do ITR da 2.25 (insumos_corte_20261130/cvm/itr)> <zip do FRE 2014 da 2.25 (insumos_corte_20261130/fre)>"""
import sys, csv, hashlib, io, re
from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); pl.Config.set_fmt_float("full"); pl.Config.set_tbl_rows(100); pl.Config.set_tbl_cols(20); pl.Config.set_tbl_width_chars(250); pl.Config.set_fmt_str_lengths(70)
c = pl.col
P, TR, IPE, PDF748, MASTER, OUT, ZITR, ZFRE14 = map(Path, sys.argv[1:9])
import zipfile
cd = pl.read_parquet(P / 'dados/capitalizacao_documental.parquet')
em = pl.read_parquet(P / 'dados/acoes_docs_emitidas.parquet')
tt = pl.read_parquet(P / 'dados/acoes_docs_tesouraria_temporal.parquet')
er = pl.read_parquet(P / 'dados/acoes_docs_errata_reapresentacao.parquet')
sha = lambda p: hashlib.sha256(Path(p).read_bytes()).hexdigest()
def cab(nome):
    return next(csv.reader(io.StringIO((MASTER / nome).read_text('utf-8').splitlines()[0])))
def grava(nome, linhas):
    h = cab(nome)
    with open(OUT / ('proposta_' + nome), 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=h, lineterminator='\n'); w.writeheader()
        for l in linhas:
            assert set(l) == set(h), (nome, set(h) ^ set(l)); w.writerow(l)
    print(f'{nome}: {len(linhas)} linhas propostas')
ad = []   # antes e depois
def preco(r, esp):
    if r.get(f'p_{esp}') is not None: return r[f'p_{esp}']
    if r.get(f'me_{esp}') and r.get(f'q_{esp}'): return r[f'me_{esp}'] / r[f'q_{esp}']
    return None
def emit_doc(cid, doc, esp):
    x = em.filter(c('company_id') == cid, c('doc_id') == doc, c('especie') == esp)['emitidas']
    return x[0] if x.len() else None

print('### b) varredura: linhas com tesouraria "indeterminada" (tesouraria_para_leitura_*)')
for esp in ('ON', 'PN'):
    x = cd.filter(c(f'tesouraria_para_leitura_{esp}').cast(pl.Utf8).str.starts_with('indeterminada'))
    x = x.join(er.filter(c('errata_tesouraria'), c('especie') == esp).select('company_id', c('doc_id').alias(f'tes_doc_{esp}'), c('doc_id_reapresentado')), on=['company_id', f'tes_doc_{esp}'], how='left')
    print(esp, 'linhas:', x.height, '| NA:', x.filter(c('me_documental').is_null()).height, '| com reapresentação do mesmo documento que corrige:', x.filter(c('doc_id_reapresentado').is_not_null()).height)
    print(x.select('company_id', 'ano_mes', 'finalidade', f'tes_doc_{esp}', 'doc_id_reapresentado', 'me_documental').sort('company_id', 'ano_mes'))

print('\n### b) todas as linhas cuja tesouraria vem de documento corrigido por reapresentação; depois = mecanismo do descarte curado (cadeia_tesouraria tira o documento;')
print('    vale a tesouraria do documento anterior entregue até a, na tabela acoes_docs_tesouraria_temporal sem os documentos corrigidos)')
errd = er.filter(c('errata_tesouraria'))
corr = set(zip(errd['company_id'], errd['doc_id'], errd['especie']))
linhas_b = []
for esp in ('ON', 'PN'):
    k = errd.filter(c('especie') == esp).select('company_id', c('doc_id').alias(f'tes_doc_{esp}'))
    linhas_b.append(cd.join(k, on=['company_id', f'tes_doc_{esp}']).select('company_id', 'ano_mes', 'finalidade'))
alvo = cd.join(pl.concat(linhas_b).unique(), on=['company_id', 'ano_mes', 'finalidade']).sort('company_id', 'ano_mes', 'finalidade')
res = []
for r in alvo.iter_rows(named=True):
    tot, falta, det = 0.0, False, []
    for esp in ('ON', 'PN'):
        doc = r[f'doc_{esp}']; p = preco(r, esp)
        if doc is None and r.get(f'q_{esp}') is None: continue
        e = r[f'emitidas_{esp}'] if r[f'emitidas_{esp}'] is not None else emit_doc(r['company_id'], doc, esp)
        if (r['company_id'], r[f'tes_doc_{esp}'], esp) in corr:
            h = tt.filter(c('company_id') == r['company_id'], c('especie') == esp, c('data_pub') <= r['a']).filter(
                ~pl.struct('company_id', 'doc_id').map_elements(lambda s, esp=esp: (s['company_id'], s['doc_id'], esp) in corr, return_dtype=pl.Boolean)).sort('data_ref', 'data_pub')
            t, td = (h['tesouraria'][-1], h['doc_id'][-1]) if h.height else (0.0, None)
        else:
            t, td = (r[f'tes_{esp}'] or 0.0), r[f'tes_doc_{esp}']
        if p is None and not e: continue                      # espécie sem ação emitida e sem preço: não entra
        if r.get(f'recon_categoria_{esp}') == 'divergencia':
            det.append(f'{esp}: emitidas em divergência no e04 (documento {doc} traz {e:.0f}): não calculável aqui, a rodada decide'); falta = True; continue
        if e is None or p is None: falta = True; continue
        tot += (e - t) * p; det.append(f'{esp}: ({e:.0f} - {t:.0f} [doc {td}]) x {p:.4f}')
    res.append({'company_id': r['company_id'], 'ano_mes': r['ano_mes'], 'finalidade': r['finalidade'], 'a': str(r['a']), 'antes': r['me_documental'],
                'depois_calculado': None if falta else round(tot, 2), 'mktcap_serie_v2': r['mktcap_serie_v2'], 'conta': ' | '.join(det)})
rb = pl.DataFrame(res).with_columns((c('depois_calculado') / c('antes') - 1).alias('efeito'), (c('depois_calculado') / c('mktcap_serie_v2') - 1).alias('dif_serie'))
print(rb)
for r in rb.iter_rows(named=True):
    ad.append({'bloco': 'b_descarte_tesouraria', **{k: r[k] for k in ('company_id', 'ano_mes', 'finalidade', 'antes', 'depois_calculado', 'mktcap_serie_v2')}, 'conta': r['conta']})
print('\n### b) documentos que o descarte precisa achar na leitura (descartes_sem_documento):')
for cid, doc in (('BR_CVM_004537', '94518'), ('BR_CVM_016705', '130588'), ('BR_CVM_016705', '133130'), ('BR_CVM_016705', '133131')):
    print(cid, doc, sorted(em.filter(c('company_id') == cid, c('doc_id') == doc)['especie'].unique().to_list()), '| tesouraria:', tt.filter(c('company_id') == cid, c('doc_id') == doc).select('especie', 'tesouraria').rows())

print('\n### a) 021636: conversão de 1.627.706 ON em PN registrada em 24/03/2020')
pdfsha = sha(PDF748); print('sha256 do PDF 748234:', pdfsha)
for r in cd.filter(c('company_id') == 'BR_CVM_021636', c('ano_mes').is_in(['2019-12', '2020-03', '2020-04', '2020-05'])).sort('ano_mes', 'finalidade').iter_rows(named=True):
    q = {e: (r[f'emitidas_{e}'] or 0) - (r[f'tes_{e}'] or 0) for e in ('ON', 'PN')}
    if r['finalidade'] == 'mensal' and r['ano_mes'] == '2019-12':
        continue                    # a mensal de 12/2019 usa o FRE de 2018 (antes da conversão): fica
    if r['ano_mes'] == '2019-12':   # a formação usa a divisão de depois (ITR de 03/2020); antes da conversão = desfazer
        mec = (q['ON'] + 1627706) * r['p_ON'] + (q['PN'] - 1627706) * r['p_PN']; com = None
    else:
        mec = (q['ON'] - 1627706) * r['p_ON'] + (q['PN'] + 1627706) * r['p_PN']
        com = (31352518 - (r['tes_ON'] or 0)) * r['p_ON'] + (10367206 - (r['tes_PN'] or 0)) * r['p_PN']
    print(r['ano_mes'], r['finalidade'], 'doc', r['doc_ON'], 'q', q, 'antes', r['me_documental'], '| mecanismo', round(mec, 2), '| contagem do comunicado', com and round(com, 2), '| série', r['mktcap_serie_v2'])
    ad.append({'bloco': 'a_conversao', 'company_id': 'BR_CVM_021636', 'ano_mes': r['ano_mes'], 'finalidade': r['finalidade'], 'antes': r['me_documental'], 'depois_calculado': round(mec, 2),
               'mktcap_serie_v2': r['mktcap_serie_v2'], 'conta': f"ON {q['ON']:.0f}, PN {q['PN']:.0f}, 1.627.706 {'devolvidas à ON' if r['ano_mes'] == '2019-12' else 'da ON para a PN'}" + (f"; com a contagem do comunicado: {com:.2f}" if com else '')})
grava('conversoes_curadas.csv', [{'company_id': 'BR_CVM_021636', 'classe_origem': 'ON', 'classe_destino': 'PN', 'data_vigencia': '2020-03-24', 'k': '1.0',
    'fonte': f'IPE protocolo 748234, sha256 {pdfsha}',
    'nota': 'conversão VOLUNTÁRIA a pedido de acionistas, depois da liquidação do fundo do bloco de controle; 1.627.706 ON convertidas em PN (soma das duas linhas do item (d)); registrada pelo escriturador em 24/03/2020; capital passa a 31.352.518 ON e 10.367.206 PN, total 41.719.724 Trecho: A instituição escrituradora, Corretora de Valores S.A. (“Itaucor”), informou no dia 24 de março de 2020 que procedeu com o registro das movimentações acima relatadas. | Ações Ordinárias 31.352.518 Ações Preferências 10.367.206 Total 41.719.724',
    'q_convertida': '1627706', 'comprovado_em': '2020-03-25'}])

print('\n### b) linhas propostas para descartes_curados_2_25.csv')
def itr_composicao(cid, doc):
    ano = int(str(em.filter(c('company_id') == cid, c('doc_id') == doc)['data_ref'][0])[:4])
    z = ZITR / f'itr_cia_aberta_{ano}.zip'
    with zipfile.ZipFile(z) as zz:
        cab_ = pl.read_csv(io.BytesIO(zz.read(f'itr_cia_aberta_{ano}.csv')), separator=';', encoding='latin1', infer_schema_length=0)
        comp = pl.read_csv(io.BytesIO(zz.read(f'itr_cia_aberta_composicao_capital_{ano}.csv')), separator=';', encoding='latin1', infer_schema_length=0)
    k = cab_.filter(c('ID_DOC') == doc).row(0, named=True)
    r = comp.filter(c('CNPJ_CIA') == k['CNPJ_CIA'], c('DT_REFER') == k['DT_REFER'], c('VERSAO') == k['VERSAO']).row(0, named=True)
    campos = ['CNPJ_CIA', 'DT_REFER', 'VERSAO', 'QT_ACAO_ORDIN_CAP_INTEGR', 'QT_ACAO_PREF_CAP_INTEGR', 'QT_ACAO_TOTAL_CAP_INTEGR', 'QT_ACAO_ORDIN_TESOURO', 'QT_ACAO_PREF_TESOURO']
    return (f'ITR {doc} (itr_cia_aberta_{ano}.zip::itr_cia_aberta_composicao_capital_{ano}.csv)', sha(z),
            f'itr_cia_aberta_composicao_capital_{ano}.csv: ' + '; '.join(f'{x} {r[x]}' for x in campos))
def itr_trecho(cid, doc):
    x = tt.filter(c('company_id') == cid, c('doc_id') == doc).sort('especie')
    return '; '.join(f"{e} tesouraria {t:.0f}" for e, t in x.select('especie', 'tesouraria').rows())
desc = []
for esp, t1, t2 in (('ON', 582361, 23100), ('PN', 7350361, 297600)):
    desc.append({'caso': f'E5as_004537_94518_{esp}', 'company_id': 'BR_CVM_004537', 'especie': esp, 'doc_id': '94518', 'campos': 'tesouraria',
        'motivo': f'1ª versão do ITR 1T20 (entregue 30/06/2020) com tesouraria de {t1:,} {esp}'.replace(',', '.') + (' (61,63% das PN emitidas)' if esp == 'PN' else '') + f'; a reapresentação do mesmo ITR (94671, 09/07/2020) traz {t2:,}'.replace(',', '.') + ', o mesmo saldo da DFP 2019 (91592) e dos ITR seguintes',
        'evidencia_disponivel_desde': '2020-07-09', **dict(zip(('evidencia_doc', 'sha256', 'trecho_literal'), itr_composicao('BR_CVM_004537', '94671'))), 'nota': 'reapresentação do mesmo ITR; vale como a 011975 (F2_011975_114075)'})
for doc, pub, rep, prep in (('130588', '2023-08-21', '139530', '2024-07-09'), ('133130', '2023-12-15', '139530', '2024-07-09'), ('133131', '2023-12-15', '139577', '2024-07-11')):
    desc.append({'caso': f'E5as_016705_{doc}_PN', 'company_id': 'BR_CVM_016705', 'especie': 'PN', 'doc_id': doc, 'campos': 'tesouraria',
        'motivo': f'ITR entregue em {pub} com tesouraria de 34.968.050 PN (30% das PN), única vez; a reapresentação do mesmo ITR ({rep}, {prep}) traz 0, como os ITR e DFP antes e depois',
        'evidencia_disponivel_desde': prep, **dict(zip(('evidencia_doc', 'sha256', 'trecho_literal'), itr_composicao('BR_CVM_016705', rep))), 'nota': 'reapresentação do mesmo ITR; a DFP 2023 (139532) e o ITR 1T24 (138084) também trazem 0'})
grava('descartes_curados_2_25.csv', desc)
for d_ in desc: print(d_['caso'], d_['evidencia_doc'], d_['sha256'][:12], d_['trecho_literal'])

print('\n### c) 022799: quadro 17.1 dos FRE usados nas linhas com 11.655.683 ON')
TIPO = {'1': 'emitido', '2': 'subscrito', '3': 'integralizado', '4': 'autorizado'}
leit = []
for doc in ('38413', '39241', '45818'):
    pasta = TR / doc
    xs = sorted(pasta.glob('*fre__CapitalSocial.xml')) if pasta.exists() else []
    if not xs:
        print(doc, ': sem o trecho do FRE no disco (não há linha proposta)'); continue
    t = xs[0].read_text('utf-8'); h = sha(xs[0])
    blocos = re.findall(r'<CapitalSocial>(.*?)</CapitalSocial>', t, re.S)
    q = {TIPO[re.search(r'<CodigoTipoCapital>(\d)', b).group(1)]: (re.search(r'<DataAutorizacaoCapital>([\d-]+)', b).group(1), re.search(r'<PrazoIntegralizado>([^<]*)<', b).group(1) if '<PrazoIntegralizado>' in b else '', re.search(r'<QuantidadeAcoesOrdinarias>(\d+)', b).group(1)) for b in blocos}
    print(doc, xs[0].name, h, q)
    pub = em.filter(c('company_id') == 'BR_CVM_022799', c('doc_id') == doc)['data_pub'][0]
    tre = ' | '.join(re.sub(r'\s+', ' ', b.strip()) for b in blocos if TIPO[re.search(r'<CodigoTipoCapital>(\d)', b).group(1)] != 'autorizado')
    leit.append({'caso': f'L_022799_{doc}_ON', 'company_id': 'BR_CVM_022799', 'especie': 'ON', 'doc_id': doc, 'quantidade_lida': '11655683', 'quantidade_certa': '11787203',
        'motivo': 'o integralizado (11.655.683) deixa de fora 131.520 ações do aumento homologado em 30/08/2013, subscritas e com prazo de integralização até 30/06/2014; o emitido e o subscrito trazem 11.787.203; a ação conta desde a homologação, paga ou não (decisão de 11/12/2026)',
        'evidencia_disponivel_desde': str(pub), 'evidencia_doc': f'FRE {doc}, quadro 17.1 ({xs[0].name})', 'sha256': h, 'trecho_literal': tre,
        'nota': 'mesma classe de L_022284 (bloco do 17.1); RCA de homologação de 30/08/2013 no índice do IPE (não lida)'})
with zipfile.ZipFile(ZFRE14) as zz:
    fr = pl.read_csv(io.BytesIO(zz.read('fre_cia_aberta_capital_social_2014.csv')), separator=';', encoding='latin1', infer_schema_length=0)
fr = fr.filter(c('ID_Documento') == '46479', c('Tipo_Capital') != 'Capital Autorizado').sort('ID_Capital_Social')
print('46479 nos dados abertos do FRE 2014:', fr.select('Versao', 'Tipo_Capital', 'Data_Autorizacao_Aprovacao', 'Prazo_Integralizacao', 'Quantidade_Acoes_Ordinarias').rows())
leit.append({'caso': 'L_022799_46479_ON', 'company_id': 'BR_CVM_022799', 'especie': 'ON', 'doc_id': '46479', 'quantidade_lida': '11655683', 'quantidade_certa': '11787203',
    'motivo': 'o integralizado (11.655.683) deixa de fora 131.520 ações do aumento homologado em 30/08/2013; o emitido e o subscrito trazem 11.787.203; a ação conta desde a homologação, paga ou não (decisão de 11/12/2026)',
    'evidencia_disponivel_desde': str(em.filter(c('company_id') == 'BR_CVM_022799', c('doc_id') == '46479')['data_pub'][0]),
    'evidencia_doc': 'FRE 46479, quadro 17.1 (fre_cia_aberta_2014.zip::fre_cia_aberta_capital_social_2014.csv)', 'sha256': sha(ZFRE14),
    'trecho_literal': 'fre_cia_aberta_capital_social_2014.csv: ' + ' | '.join(f"ID_Documento 46479; Versao {r['Versao']}; Tipo_Capital {r['Tipo_Capital']}; Data_Autorizacao_Aprovacao {r['Data_Autorizacao_Aprovacao']}; Prazo_Integralizacao {r['Prazo_Integralizacao']}; Quantidade_Acoes_Ordinarias {r['Quantidade_Acoes_Ordinarias']}" for r in fr.iter_rows(named=True)),
    'nota': 'nenhuma linha do e04 usa este FRE hoje; entra para o documento posterior não contradizer a correção de 45818'})
grava('leituras_curadas_2_25.csv', leit)
for r in cd.filter(c('company_id') == 'BR_CVM_022799', c('emitidas_ON') == 11655683, c('ano_mes') >= '2013-09').sort('ano_mes', 'finalidade').iter_rows(named=True):
    dep = (11787203 - (r['tes_ON'] or 0)) * r['p_ON']
    ad.append({'bloco': 'c_leitura' if r['doc_ON'] in [l['doc_id'] for l in leit] else 'c_sem_linha_proposta', 'company_id': 'BR_CVM_022799', 'ano_mes': r['ano_mes'], 'finalidade': r['finalidade'], 'antes': r['me_documental'],
               'depois_calculado': round(dep, 2), 'mktcap_serie_v2': r['mktcap_serie_v2'], 'conta': f"(11787203 - {r['tes_ON'] or 0:.0f}) x {r['p_ON']} [FRE {r['doc_ON']}]; marca queda_sem_ato: {r.get('tesouraria_queda_sem_ato_ON')}"})
print('FRE com 11.655.683 ON depois de 30/08/2013:', em.filter(c('company_id') == 'BR_CVM_022799', c('especie') == 'ON', c('emitidas') == 11655683, c('data_pub') > pl.date(2013, 8, 30)).select('doc_id', 'versao', 'data_pub').sort('data_pub').rows())

print('\n### 016101: ata 1283905 (RCA de 19/09/2024, homologação)')
h = sha(IPE / '1283905.pdf'); print('sha256:', h)
qc = [{'caso': 'Q_016101_1283905_ON', 'company_id': 'BR_CVM_016101', 'especie': 'ON', 'tipo_doc': 'ATA', 'doc_id': '1283905', 'data_ref': '2024-09-19', 'data_pub': '2024-09-19', 'emitidas': '115936297', 'tesouraria': '', 'mudanca_possivel_desde': '',
       'url': 'https://www.rad.cvm.gov.br/ENET/frmDownloadDocumento.aspx?Tela=ext&descTipo=IPE&CodigoInstituicao=1&numProtocolo=1283905&numSequencia=808631&numVersao=1', 'sha256': h,
       'trecho_literal': 'fica aprovada a homologação do Aumento de Capital, no valor de R$ 84.777.619,20 (oitenta e quatro milhões, setecentos e setenta e sete mil, seiscentos e dezenove reais e vinte centavos), mediante a emissão de 26.493.006 (vinte e seis milhões, quatrocentos e noventa e três mil e seis) ações | dividido em 115.936.297 (cento e quinze milhões, novecentos e trinta e seis mil, duzentas e noventa e sete) ações ordinárias, nominativas, escriturais e sem valor nominal.',
       'observacao': 'PROVISÓRIA: aumento por subscrição privada: 89.443.291 + 26.493.006 = 115.936.297; a ata não escreve o crédito nem o primeiro pregão e diz que o crédito será informado em Aviso aos Acionistas (1283907, 19/09/2024, e 1284554, 23/09/2024, não lidos); pelo critério da FF3 o crédito vem antes da homologação; o FRE 142424 (30/10/2024) e o ITR 3T24 dão a mesma quantidade; a companhia só tem ON'}]
grava('quantidades_curadas_2_25.csv', qc)
for r in cd.filter(c('company_id') == 'BR_CVM_016101', c('ano_mes') == '2024-09').iter_rows(named=True):
    ad.append({'bloco': 'd_quantidade_ata', 'company_id': 'BR_CVM_016101', 'ano_mes': r['ano_mes'], 'finalidade': r['finalidade'], 'antes': r['me_documental'], 'depois_calculado': round((115936297 - (r['tes_ON'] or 0)) * r['p_ON'], 2),
               'mktcap_serie_v2': r['mktcap_serie_v2'], 'conta': f"(115936297 - {r['tes_ON'] or 0:.0f}) x {r['p_ON']}"})
print('\nsha256 dos documentos baixados:', {p.stem: sha(p) for p in sorted(IPE.glob('*.pdf'))})
x = pl.DataFrame(ad, infer_schema_length=None).with_columns((c('depois_calculado') / c('antes') - 1).alias('efeito'))
x.write_csv(OUT / 'e5as_antes_depois.csv'); print('\n### antes e depois (calculado)'); print(x.drop('conta'))
