"""E5ah (escopo de 22/12 03:46): monta saidas/descartes_proposta.csv (formato de descartes_curados_2_25.csv do PR 135) e as listagens dos itens 3 a 5.
Lê só: trechos do RAD (FRE que os dados abertos não guardam; o sha256 de cada XML é conferido contra trechos.csv), zips dos dados abertos (sha256 do zip),
saídas de e5ah_brutos.py e do pacote. Uso: python -I e5ah_descartes.py <rad_dir> <safra_itr_dfp> <fre_dir> <pacote_dados> <saidas>"""
import sys, csv, json, hashlib, io, zipfile
import xml.etree.ElementTree as ET
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
RAD, SAF, FRE, PAC, OUT = (Path(x) for x in sys.argv[1:6])
tre = {r['id_rad']: r for r in csv.DictReader(open(RAD / 'trechos.csv', encoding='utf-8'))}
def sha_b(b): return hashlib.sha256(b).hexdigest()
def sha_f(p):
    h = hashlib.sha256()
    with open(p, 'rb') as f:
        for b in iter(lambda: f.read(1 << 20), b''): h.update(b)
    return h.hexdigest()
def rad(doc, sufixo):
    """linhas (um dict por registro) do quadro do FRE baixado do RAD; confere o sha256 do XML com trechos.csv"""
    pasta = RAD / 'trechos' / doc
    arq = [f for f in pasta.iterdir() if f.name.endswith(sufixo)]
    assert len(arq) == 1, (doc, sufixo, arq)
    f = arq[0]; b = f.read_bytes(); s = sha_b(b)
    esperado = json.loads(tre[doc]['trechos_sha256']).get(f.name)
    assert esperado == s, ('sha diverge de trechos.csv', doc, f.name)
    raiz = ET.fromstring(b)
    regs = []
    for el in raiz.iter():
        filhos = {c.tag: (c.text or '').strip() for c in el if len(c) == 0}
        if any(k.startswith(('Quantidade', 'Qtd')) for k in filhos) and ('CodigoTipoCapital' in filhos or 'TipoCapital' in filhos or 'DataAprovacao' in filhos or 'DataEmissao' in filhos):
            regs.append(filhos)
    return f, s, regs, tre[doc]
CHAVES = ('CodigoTipoCapital', 'TipoCapital', 'DataAutorizacaoCapital', 'DataAutorizacao', 'ValorCapitalSocial', 'ValorCapital', 'QuantidadeAcoesOrdinarias',
          'QtdAcoesOrdinarias', 'QuantidadeAcoesPreferenciais', 'QtdAcoesPreferenciais', 'QuantidadeTotalAcoes', 'QtdTotalAcoes')
def lit(regs): return ' | '.join('; '.join(f'{k}={r[k]}' for k in CHAVES if k in r) for r in regs)
def aberto(zipp, membro, filtro):
    z = zipfile.ZipFile(zipp)
    rows = [r for r in csv.DictReader(io.TextIOWrapper(z.open(membro), encoding='latin-1'), delimiter=';') if filtro(r)]
    return sha_f(zipp), rows
def lin(r, ks): return '; '.join(f'{k} {r[k]}' for k in ks)
P = []
def add(**k): P.append(k)
log = open(OUT / 'descartes_evidencias.txt', 'w', encoding='utf-8')
def mostra(*a): print(*a); print(*a, file=log)

# --- 021636: FRE 100847 e 102792 (linha "Subscrito" de 01/03/2021 com 207.000.636 ON e 68.448.034 PN) ---
COMP = ('CNPJ_CIA', 'DT_REFER', 'VERSAO', 'QT_ACAO_ORDIN_CAP_INTEGR', 'QT_ACAO_PREF_CAP_INTEGR', 'QT_ACAO_TOTAL_CAP_INTEGR')
s_dfp20, dfp = aberto(SAF / 'dfp' / 'dfp_cia_aberta_2020.zip', 'dfp_cia_aberta_composicao_capital_2020.csv', lambda r: r['CNPJ_CIA'] == '08.534.605/0001-74')
_, idx = aberto(SAF / 'dfp' / 'dfp_cia_aberta_2020.zip', 'dfp_cia_aberta_2020.csv', lambda r: r['CNPJ_CIA'] == '08.534.605/0001-74')
assert len(dfp) == 1 and dfp[0]['QT_ACAO_ORDIN_CAP_INTEGR'] == '31352518' and dfp[0]['QT_ACAO_PREF_CAP_INTEGR'] == '10367206' and idx[0]['ID_DOC'] == '102453'
mostra('DFP 102453', idx[0]['DT_RECEB'], lin(dfp[0], COMP))
for doc in ('100847', '102792'):
    f, s, regs, t = rad(doc, 'fre__CapitalSocial.xml')
    sub = [r for r in regs if r.get('CodigoTipoCapital') == '2']
    emi = [r for r in regs if r.get('CodigoTipoCapital') == '1']
    assert sub[0]['QuantidadeAcoesOrdinarias'] == '207000636' and sub[0]['QuantidadeAcoesPreferenciais'] == '68448034' and emi[0]['QuantidadeAcoesOrdinarias'] == '31352518'
    mostra('FRE', doc, t['data_entrega_lista'], f.name, s, lit(regs))
    for esp, q in (('ON', '207.000.636'), ('PN', '68.448.034')):
        add(caso=f'E5ah_021636_{doc}_{esp}', company_id='BR_CVM_021636', especie=esp, doc_id=doc, campos='emitidas',
            motivo=f'FRE entregue em {t["data_entrega_lista"][8:10]}/{t["data_entrega_lista"][5:7]}/{t["data_entrega_lista"][:4]}: o quadro 17.1 tem uma linha "Subscrito" de 01/03/2021 com 207.000.636 ON e 68.448.034 PN (6,6 vezes o capital), '
                   f'que é o aumento aprovado e ainda não emitido; a camada lê essa linha ({q} {esp}). O próprio FRE traz o Emitido de 23/12/2016 com 31.352.518 ON e 10.367.206 PN, e a DFP 2020 e o ITR 1T21 confirmam; '
                   'o aumento só se emite em 06/05/2021, com 19.502.468 ON e 38.920.274 PN (17.2 do FRE 104233 e do 115485)',
            evidencia_disponivel_desde=idx[0]['DT_RECEB'], evidencia_doc='DFP 102453 (dfp_cia_aberta_2020.zip::dfp_cia_aberta_composicao_capital_2020.csv)', sha256=s_dfp20,
            trecho_literal='dfp_cia_aberta_composicao_capital_2020.csv: ' + lin(dfp[0], COMP),
            nota=f'trecho do próprio FRE {doc} ({f.name}, sha256 {s}, igual ao de trechos.csv; zip do RAD não guardado, sha do zip {t["zip_sha256"]}): ' + lit(sub[:1] + emi[:1])
                 + '. Segunda prova: ITR 104329 (1T21, entregue 14/05/2021) com 31.352.518 ON e 10.367.206 PN. PR 135: sem descarte; só o fluxo de 2016-12-23 "substitui" da 021636')
# --- 020028: FRE 1812, 3836 e 4519 (1.500.000 ON) ---
s_fre10, f8410 = aberto(FRE / 'fre_cia_aberta_2010.zip', 'fre_cia_aberta_capital_social_2010.csv', lambda r: r['CNPJ_Companhia'] == '33.113.309/0001-47' and r['Tipo_Capital'] == 'Capital Emitido')
_, a8410 = aberto(FRE / 'fre_cia_aberta_2010.zip', 'fre_cia_aberta_capital_social_aumento_2010.csv', lambda r: r['CNPJ_Companhia'] == '33.113.309/0001-47')
assert f8410[0]['ID_Documento'] == '8410' and f8410[0]['Quantidade_Acoes_Ordinarias'] == '56650000' and a8410[0]['Quantidade_Acoes_Ordinarias'] == '5150000'
FREK = ('CNPJ_Companhia', 'ID_Documento', 'Versao', 'Tipo_Capital', 'Data_Autorizacao_Aprovacao', 'Quantidade_Acoes_Ordinarias', 'Quantidade_Total_Acoes')
mostra('FRE 8410 17.1', lin(f8410[0], FREK), '| 17.2', a8410[0]['Data_Deliberacao'], a8410[0]['Quantidade_Acoes_Ordinarias'], a8410[0]['Subscricao_Capital_Anterior'])
for doc in ('1812', '3836', '4519'):
    f, s, regs, t = rad(doc, 'fre__CapitalSocial.xml')
    q = sorted((r['DataAutorizacaoCapital'][:10], r['QuantidadeAcoesOrdinarias']) for r in regs if r.get('CodigoTipoCapital') == '1')
    assert q == [('2006-04-04', '50000000'), ('2008-04-11', '1500000')], q
    au = rad(doc, 'fre__AumentoCapitalEmissor.xml')[2]
    mostra('FRE', doc, t['data_entrega_lista'], s, lit(regs), '| registros no 17.2:', len(au))
    add(caso=f'E5ah_020028_{doc}_ON', company_id='BR_CVM_020028', especie='ON', doc_id=doc, campos='emitidas',
        motivo=f'FRE entregue em {t["data_entrega_lista"][8:10]}/{t["data_entrega_lista"][5:7]}/{t["data_entrega_lista"][:4]}: o quadro 17.1 tem duas linhas "Emitido", 50.000.000 ON (04/04/2006) e 1.500.000 ON (11/04/2008, R$ 28.200), '
               'e o 17.2 está vazio; a camada lê só a linha mais recente (1.500.000), que é a emissão de 2008 e não o total. O total é 51.500.000 ON: a bonificação de 1 para 10 de 06/05/2011 '
               'distribui 5.150.000 ações e leva o capital a 56.650.000 ON (FRE 8410)',
        evidencia_disponivel_desde='2011-05-20', evidencia_doc='FRE 8410 (fre_cia_aberta_2010.zip::fre_cia_aberta_capital_social_2010.csv e _aumento_2010.csv)', sha256=s_fre10,
        trecho_literal='fre_cia_aberta_capital_social_2010.csv: ' + lin(f8410[0], FREK) + ' || fre_cia_aberta_capital_social_aumento_2010.csv: Data_Deliberacao ' + a8410[0]['Data_Deliberacao']
                       + '; Quantidade_Acoes_Ordinarias ' + a8410[0]['Quantidade_Acoes_Ordinarias'],
        nota=f'51.500.000 não está escrito em nenhum documento no PC: é a soma das duas linhas do próprio FRE {doc} ({f.name}, sha256 {s}) e é 56.650.000/1,1. '
             'O Fato Relevante de 06/05/2011 (protocolo 289676, já no PR 135 em eventos_data_ex_2_25.csv) dá 5.150.000 ações, 1 para cada 10, e é anterior (06/05/2011). '
             'Não é dígito faltando: é a quantidade da emissão de 11/04/2008 numa linha própria do 17.1. PR 135: trata o 5,15 mi como evento BONIFICACAO 1,1 (ex 09/05/2011); '
             'o pacote também o tem como fluxo de aumento de 11/05/2011 (doc 8410)')
# --- 016101: FRE 148981 (115.936.297 ON depois do ITR 1T25 com 134.576 mil) ---
s_itr25, itr = aberto(SAF / 'itr' / 'itr_cia_aberta_2025.zip', 'itr_cia_aberta_composicao_capital_2025.csv', lambda r: r['CNPJ_CIA'] == '01.545.826/0001-07' and r['DT_REFER'] == '2025-03-31')
_, ix = aberto(SAF / 'itr' / 'itr_cia_aberta_2025.zip', 'itr_cia_aberta_2025.csv', lambda r: r['CNPJ_CIA'] == '01.545.826/0001-07' and r['DT_REFER'] == '2025-03-31')
assert itr[0]['QT_ACAO_ORDIN_CAP_INTEGR'] == '134576' and ix[0]['ID_DOC'] == '147900'
mostra('ITR 147900', ix[0]['DT_RECEB'], lin(itr[0], COMP))
f, s, regs, t = rad('148981', 'InformacoesCapitalSocial_1')
assert all(r['QtdAcoesOrdinarias'] == '115936297' for r in regs if r.get('TipoCapital') != 'Capital Autorizado')
f2, s2, regs2, t2 = rad('149426', 'InformacoesCapitalSocial_1')
mostra('FRE 148981', t['data_entrega_lista'], s, lit(regs)); mostra('FRE 149426', t2['data_entrega_lista'], s2, lit(regs2))
f3, s3, regs3, t3 = rad('146498', 'InformacoesCapitalSocial_1'); mostra('FRE 146498 (antes do ITR)', t3['data_entrega_lista'], lit(regs3))
add(caso='E5ah_016101_148981_ON', company_id='BR_CVM_016101', especie='ON', doc_id='148981', campos='emitidas',
    motivo='FRE entregue em 30/05/2025 com o quadro 17.1 de 19/09/2024 (115.936.297 ON), sem o aumento que o ITR 1T25 (entregue 15/05/2025) já mostra: 134.576 mil ON em 31/03/2025. '
           'O FRE seguinte (149426, 11/06/2025) traz 6.728.781 ON depois do grupamento de 20 para 1 aprovado em 02/06/2025, ou 134.575.620 antes dele',
    evidencia_disponivel_desde=ix[0]['DT_RECEB'], evidencia_doc='ITR 147900 (itr_cia_aberta_2025.zip::itr_cia_aberta_composicao_capital_2025.csv; ID_DOC pelo itr_cia_aberta_2025.csv)', sha256=s_itr25,
    trecho_literal='itr_cia_aberta_composicao_capital_2025.csv: ' + lin(itr[0], COMP) + ' (milhares)',
    nota=f'trecho do FRE 148981 ({f.name}, sha256 {s}): ' + lit(regs[:1]) + f'. Segunda prova: FRE 149426 ({f2.name}, sha256 {s2}): ' + lit(regs2[:1])
         + '. Os FRE 146498 (24/04/2025) e 147220 (09/05/2025) têm o mesmo quadro antigo, mas foram entregues antes do ITR 147900; ficam fora. PR 135: só o cancelamento de 2014 e fluxos de 2017-2020 da 016101')
with open(OUT / 'descartes_proposta.csv', 'w', newline='', encoding='utf-8') as fo:
    w = csv.DictWriter(fo, ['caso', 'company_id', 'especie', 'doc_id', 'campos', 'motivo', 'evidencia_disponivel_desde', 'evidencia_doc', 'sha256', 'trecho_literal', 'nota'])
    w.writeheader(); w.writerows(P)
mostra('\npropostas:', len(P))
# --- lidos e passados para a FF3 (regra geral do 17.1 com só a emissão nova): ficam à parte ---
with open(OUT / 'lidos_a_parte_ff3.csv', 'w', newline='', encoding='utf-8') as fo:
    w = csv.writer(fo); w.writerow(['company_id', 'doc_id', 'entrega', 'arquivo', 'sha256_xml', 'trecho_literal'])
    for doc in ('4787', '5763', '6620', '1424'):
        f, s, regs, t = rad(doc, 'fre__CapitalSocial.xml')
        w.writerow([t['company_id'] if 'company_id' in t else ('BR_CVM_007870' if doc == '1424' else 'BR_CVM_021636'), doc, t['data_entrega_lista'], f.name, s, lit(regs)])
# --- itens 3 a 5: índice do IPE ---
ipe = list(csv.DictReader(open(OUT / 'ipe_linhas.csv', encoding='utf-8')))
sel = [r for r in ipe if (r['cd'] == '021636' and '2018-09-27' <= r['Data_Entrega'] <= '2020-06-29' and any(x in (r['Assunto'] + r['Tipo']).lower() for x in ('convers', 'grupam', 'ações', 'capital')))
       or (r['cd'] == '013765' and '2010-01-01' <= r['Data_Referencia'] <= '2011-10-31' and any(x in (r['Assunto'] + r['Tipo']).lower() for x in ('desdob', 'capital', 'aç', 'emiss', 'art. 5')))
       or (r['cd'] == '022365' and '2011-01-17' <= r['Data_Referencia'] <= '2011-03-11' and any(x in (r['Assunto'] + r['Tipo'] + r['Categoria']).lower() for x in ('capital', 'distribui', 'prospecto', 'desdob')))]
with open(OUT / 'ipe_itens_3a5.csv', 'w', newline='', encoding='utf-8') as fo:
    ks = ['cd', 'zip', 'Data_Referencia', 'Data_Entrega', 'Categoria', 'Tipo', 'Especie', 'Assunto', 'Protocolo_Entrega', 'Versao', 'Link_Download']
    w = csv.DictWriter(fo, ks, extrasaction='ignore'); w.writeheader(); w.writerows(sel)
for r in sel: mostra('IPE', r['cd'], r['Data_Referencia'], r['Data_Entrega'], r['Categoria'][:22], '|', r['Assunto'][:90], '|', r['Protocolo_Entrega'])
import polars as pl
cv = pl.read_parquet(PAC / 'conversoes_classe.parquet')
mostra('\nconversoes_classe 021636:', cv.filter(pl.col('company_id') == 'BR_CVM_021636').height, 'linhas'); mostra(cv.filter(pl.col('company_id') == 'BR_CVM_021636'))
# 013765: cadeia 17.3 (FRE 2243) + 17.2 (FRE 3485 e 16977, dados abertos)
f, s, regs, t = rad('2243', 'fre__DesdobramentoGrupamentoBonificacao.xml')
mostra('\n013765 FRE 2243 17.3', s, ' | '.join(f"{r.get('DataAprovacao','')[:10]} {r.get('QuantidadeAcaoOrdinariaAntesAprovacao')}->{r.get('QuantidadeAcaoOrdinariaDepoisAprovacao')}" for r in regs))
fl = [r for r in csv.DictReader(open(OUT / 'fre_linhas.csv', encoding='utf-8')) if r['cd'] in ('013765', '022365') and 'aumento_20' in r['arquivo']]
for r in fl: mostra(r['cd'], r['zip'], r['ID_Documento'], r['Data_Deliberacao'], r['Data_Emissao'], r['Quantidade_Acoes_Ordinarias'], 'Subscricao_Capital_Anterior', r['Subscricao_Capital_Anterior'])
assert 289800000 + 115920000 + 101430000 == 507150000
mostra('cadeia 013765: 289.800.000 (17.3, 05/04/2010) + 115.920.000 (17.2, 40% de 289,8 mi) = 405.720.000; + 101.430.000 (17.2, 25% de 405,72 mi) = 507.150.000 (17.1 do FRE 16977)')
for doc in ('9340', '22684'):
    f, s, regs, t = rad(doc, 'fre__CapitalSocial.xml')
    mostra('022365 FRE', doc, t['data_entrega_lista'], s, ' | '.join(f"{r['CodigoTipoCapital']} {r['DataAutorizacaoCapital'][:10]} {r['QuantidadeAcoesOrdinarias']}" for r in regs))
log.close()
