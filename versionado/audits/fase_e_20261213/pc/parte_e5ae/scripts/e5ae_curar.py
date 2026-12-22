"""E5ae: monta cancelamentos_curados_proposta.csv e atos_cancelamento.csv a partir da leitura dos atos (decisões por grupo abaixo, lidas trecho a trecho).
Uso: e5ae_curar.py <saidas_e5ae> <textos.jsonl> <indice_downloads.csv> <saidas_e5ad>"""
import sys, json, re, csv
sys.stdout.reconfigure(encoding='utf-8')
D, TX, IDX, E5AD = sys.argv[1:5]
T = {}
for l in open(TX, encoding='utf-8'):
    r = json.loads(l); T[r['num_protocolo']] = re.sub(r'\s+', ' ', r['texto'])
DL = {r['num_protocolo']: r for r in csv.DictReader(open(IDX, encoding='utf-8'))}
PR = {}
for r in csv.DictReader(open(D + '/protocolos.csv', encoding='utf-8')):
    PR.setdefault(r['num_protocolo'], r)
G = list(csv.DictReader(open(D + '/grupos.csv', encoding='utf-8')))
CAND = list(csv.DictReader(open(D + '/candidatos.csv', encoding='utf-8')))
U = list(csv.DictReader(open(E5AD + '/e5ad_universo.csv', encoding='utf-8'))) + list(csv.DictReader(open(E5AD + '/e5ad_mais_de_400_dias.csv', encoding='utf-8')))
import polars as _pl
_ev = _pl.read_parquet(sys.argv[5] + '/dados/eventos_ledger.parquet') if len(sys.argv) > 5 else None
RAZAO_020745 = float(_ev.filter((_pl.col('company_id') == 'BR_CVM_020745') & (_pl.col('label') == 'BONIFICACAO') & (_pl.col('data_ex').dt.year() == 2023))['razao'][0]) if _ev is not None else 1.099906
fmt = lambda v: f'{int(round(v)):,}'.replace(',', '.')
# decisões da leitura: chave (cvm, especie, ref_tes, queda) -> protocolos, quantidade no ato, confere, efeito, observação
M = {
 ('004537', 'ON', '2016-12-31', 300000): (['552039'], 300000, 'sim', 'cancelamento_aprovado', 'Ata do Conselho de 09/03/2017 (PDF sem camada de texto, lido na imagem da página): 1.200.000 ações, sendo 300.000 ON e 900.000 PN; a AGO/E de 06/04/2017 (556382) referendou.', '8.459.925'),
 ('004537', 'PN', '2016-12-31', 900000): (['552039'], 900000, 'sim', 'cancelamento_aprovado', 'Ata do Conselho de 09/03/2017 (PDF sem camada de texto, lido na imagem da página): 300.000 ON e 900.000 PN; a AGO/E de 06/04/2017 (556382) referendou.', '12.378.949'),
 ('004537', 'PN', '2016-12-31', 823544): (['552039'], 900000, 'nao', 'cancelamento_aprovado', 'A ata de 09/03/2017 (lida na imagem) cancela 900.000 PN; as emitidas caem exatamente 900.000 (13.278.949 para 12.378.949, documento de 20/04/2017) e sobem 76.456 PN no aumento de 28/04/2017 (FRE 65904): 900.000 − 76.456 = 823.544, a queda das linhas de 2017-05 a 09. Emissão no meio, não cancelamento parcial (E5af).', '12.378.949'),
 ('004537', 'PN', '2026-03-31', 270107): (['1509830'], 343317, 'nao', 'cancelamento_aprovado', 'AGO/E de 2026 aprovou o cancelamento de 343.317 PN, toda a tesouraria PN de 31/03/2026, que é 0 no ITR de 30/06/2026. As emitidas PN caem 270.107 num passo só (13.949.369 para 13.679.262 em 28/05/2026). Os 73.210 de diferença não têm documento no PC: nem fluxo no FRE, nem aumento ou total de PN na ata (que só ratifica aumentos de 2025, já nas emitidas de 31/03/2026). Emissão no meio sem documento (E5af).', ''),
 ('008133', 'ON', '2022-09-30', 11836007): (['1050799'], 13000000, 'nao', 'cancelamento_aprovado', 'RCA de 19/01/2023 aprovou 13.000.000; as emitidas caem exatamente 13.000.000 (991.226.993 para 978.226.993, 27/01/2023) depois do aumento de 1.163.694 de 23/11/2022 (FRE 126261): 13.000.000 − 1.163.694 = 11.836.306, a queda de 11.836.007 contra o ITR de 30/09/2022 em milhares (990.063.000 contra 990.063.299). Emissão no meio; a tesouraria de 20.842.000 vai a 7.842.000 (E5af).', ''),
 ('011592', 'PN', '2020-06-30', 1442498): (['775126'], 1442900, 'sim', 'cancelamento_aprovado', 'Ata da Diretoria (775126): 2.201.300 no total; o fato relevante do mesmo dia (775121) dá as espécies: 758.400 ON, 78.500 PNA e 1.364.400 PNB; PN = 1.442.900. O fato relevante 775121 fica só aqui e no trecho, porque ";" em numProtocolo é soma de atos.', ''),
 ('014460', 'ON', '2024-09-30', 15743000): (['1309819', '1317651'], 15742799, 'soma', 'cancelamento_aprovado', 'Soma de dois atos do Conselho: 6.742.799 (01/12/2024) + 9.000.000 (19/12/2024).', ''),
 ('016101', 'ON', '2014-09-30', 27492838): (['446623', '448126'], 27493039, 'soma', 'cancelamento_aprovado', 'Soma de dois atos do Conselho: 11.993.039 (18/11/2014) + 15.500.000 (03/12/2014).', ''),
 ('019917', 'ON', '2014-09-30', 10985579): (['456708'], 12684458, 'nao', 'cancelamento_aprovado', 'RCA de 25/02/2015 aprovou 12.684.458; as emitidas caem exatamente 12.684.458 (160.576.164 para 147.891.706, 06/03/2015), depois dos aumentos de 558.879 (10/12/2014) e 1.140.000 (19/12/2014): 12.684.458 − 1.698.879 = 10.985.579, a queda de 2015-03. Emissão no meio (E5af).', ''),
 ('019917', 'ON', '2014-09-30', 10322903): (['456708'], 12684458, 'nao', 'cancelamento_aprovado', 'Segunda queda da mesma tesouraria (2015-04): além dos aumentos de dezembro de 2014, mais 662.676 em 02/04/2015: 12.684.458 − 2.361.555 = 10.322.903. Emissão no meio (E5af).', ''),
 ('020915', 'ON', '2013-09-30', 5880657): (['408655'], 6000000, 'nao', 'cancelamento_aprovado', 'RCA de 27/01/2014 aprovou o cancelamento de 6.000.000 e, no mesmo ato, a emissão de 119.121 ações por exercício de opções: 6.000.000 − 119.121 = 5.880.879, a queda líquida (5.880.657, diferença de 222). A tesouraria caiu 6.000.000; as emitidas caíram 5.880.879.', '477.221.343'),
 ('020931', 'ON', '2013-06-30', 2601154): (['394119'], 5230532, 'nao', 'cancelamento_aprovado', 'O ato aprovou 5.230.532 e as emitidas caem exatamente isso em 23/09/2013 (2013-09 confere); em 2013-10 o aumento de 2.629.378 de 03/10/2013 (FRE 38081) reduz a queda a 2.601.154. Emissão no meio (E5af).', ''),
 ('022187', 'ON', '2025-09-30', 23850910): (['1458846'], 26890385, 'nao', 'cancelamento_aprovado', 'RCA de 17/12/2025 aprovou 26.890.385; as emitidas caem exatamente isso (896.346.173 para 869.455.788, 26/12/2025) e sobem 3.039.475 em 19/01/2026 (872.495.263), sem fluxo no FRE do PC: 26.890.385 − 3.039.475 = 23.850.910. Emissão no meio; a tesouraria do ITR de 31/12/2025 (59.533.057) confirma o cancelamento inteiro (E5af).', ''),
 ('019992', 'ON', '2024-09-30', 17781600): (['1299191'], 17781600, 'sim', 'cancelamento_aprovado', '', ''),
 ('019992', 'ON', '2026-06-30', 20000000): (['1551977'], 20000000, 'sim', 'cancelamento_aprovado', '', ''),
 ('008133', 'ON', '2025-09-30', 52991905): (['1453746'], 52991847, 'sim', 'cancelamento_aprovado', '', ''),
 ('019836', 'ON', '2019-09-30', 4694353): (['717412'], 4694353, 'sim', 'cancelamento_aprovado', '', ''),
 ('020036', 'ON', '2016-03-31', 1337684): (['531837'], 1337684, 'sim', 'cancelamento_aprovado', 'RCA 531834 do mesmo dia tem o cancelamento na ordem do dia.', ''),
 ('020575', 'ON', '2011-12-31', 97519895): (['319998'], 97519895, 'sim', 'cancelamento_aprovado', 'Ata do Conselho entregue em 09/02/2012; o extrato 326446 diz que a reunião que aprovou foi em 31/01/2012.', ''),
 ('025500', 'ON', '2023-06-30', 3905400): (['1132288'], 3905400, 'sim', 'cancelamento_aprovado', '', ''),
 ('024228', 'ON', '2022-02-28', 10000000): (['967139'], 10000000, 'sim', 'cancelamento_aprovado', 'A RCA 962311 (31/03/2022) aprovou cancelar o saldo quando chegasse a 10.000.000; o comunicado de 13/04/2022 diz que o cancelamento foi feito.', ''),
}
FRE = {  # sem ato que sirva: prova do FRE achada na E5ad
 ('020125', 'ON', '2022-12-31', 15970140): ('item_15_1_fre', 'tes15', 'A AGO/E 1067323 (01/03/2023) só traz a proposta de cancelar 15.970.140; o 15.1 do FRE da âncora dá tesouraria 0.'),
 ('020974', 'ON', '2009-12-31', 2442000): ('movimentacao_fre', 't1', 'O ato 305587 é só programa de recompra; a movimentação de tesouraria do FRE de 2011 dá o cancelamento.'),
 ('021130', 'ON', '2014-12-31', 3040231): ('reducao_fre', 't2', 'Seguinte a mais de 400 dias; a redução de capital do FRE (17.x) dá a quantidade e a data.'),
}
MES = 'janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro'.split()
def deliberacao(t, entrega):
    m = re.search(r'(?i)(?:realizada|reunião ocorrida|reunido|realizad[oa]s?|aprovou,?)\s+(?:no dia|em|nos dias)\s*(\d{1,2})(?:º)? de (\w+) de (\d{4})', t[:3000])
    if not m and re.search(r'(?i)(nesta data|na presente data|data de hoje)', t[:3000]):
        return entrega
    if m and m.group(2).lower() in MES:
        return f'{m.group(3)}-{MES.index(m.group(2).lower()) + 1:02d}-{int(m.group(1)):02d}'
    m = re.search(r'(?i)\b(\d{1,2}) de (\w+) de (\d{4})', t[:1500])
    if m and m.group(2).lower() in MES:
        return f'{m.group(3)}-{MES.index(m.group(2).lower()) + 1:02d}-{int(m.group(1)):02d}'
    return ''
VERBO = re.compile(r'(?i)(aprov\w*|autoriz\w*|deliberou|realizou|cancelar|foram canceladas)')
def trecho(t, qtd):
    alvo = [fmt(qtd)] + ([fmt(qtd).replace('.', ',')] if qtd else [])
    achados = []
    for m in re.finditer(r'(?i)cancel', t):
        w = t[m.start():m.start() + 260]
        for a in alvo:
            if a in w:
                i = w.find(a); pre = t[max(0, m.start() - 80):m.start() + 6]
                vs = list(VERBO.finditer(pre))
                ini = max(0, m.start() - 80) + vs[-1].start() if vs else m.start()
                achados.append((0 if vs else 1, t[ini:m.start() + i + len(a) + 40].strip()))
                break
    if achados:
        return sorted(achados, key=lambda x: x[0])[0][1]
    for a in alvo:
        i = t.find(a)
        if i >= 0:
            return t[max(0, i - 160):i + len(a) + 40].strip()
    for a in alvo:
        i = t.find(a)
        if i >= 0:
            return t[max(0, i - 160):i + len(a) + 40].strip()
    m = re.search(r'(?i)aprova\w* [^.]{0,40}cancelamento[^.]{0,200}', t)
    return m.group(0)[:260] if m else ''
def total_depois(t, esp):
    m = re.search(r'(?i)(?:passa(?:rá)? a ser dividido|passa(?:rá)? a estar dividido|será dividido|dividido) em ([\d\.]+)[^.]{0,80}?ações (ordinárias|preferenciais)(?:[^.]{0,120}?e ([\d\.]+)[^.]{0,80}?ações (ordinárias|preferenciais))?', t)
    if not m:
        return ''
    d = {m.group(2)[:4].lower(): m.group(1)}
    if m.group(3):
        d[m.group(4)[:4].lower()] = m.group(3)
    return d.get('ordi' if esp == 'ON' else 'pref', '')
auto = {}
for r in sorted(CAND, key=lambda r: (r['efeito'] != 'cancelamento_aprovado', r['entrega'])):
    k = (r['company_id'][7:], r['especie'], r['ref_tes'], round(float(r['q'])))
    auto.setdefault(k, r)
saida, fora = [], []
ugr = {}
for u in U:
    if u['classe'] == 'contradita':
        continue
    ugr.setdefault((u['company_id'][7:], u['especie'], u['ref_tes'], round(abs(float(u['delta'])))), u)
for k, u in sorted(ugr.items()):
    q = abs(float(u['delta']))
    base_obs = ''
    qref = q
    if k[0] == '020745':  # bonificação de 9,9906% com data ex 09/05/2023, entre a ref_tesouraria e o cancelamento
        f = RAZAO_020745; qref = q / f
        base_obs = f'Bonificação (fator do ledger {RAZAO_020745}, ex 09/05/2023) entre a ref_tesouraria e o cancelamento: queda de {fmt(q)} na base da linha = {fmt(qref)} na base da ref_tesouraria; o ato cancela 7.000.000 depois da bonificação = {fmt(7000000 / f)} na base da ref_tesouraria.'
    linha = dict(company_id=u['company_id'], especie=k[1], ref_tesouraria=k[2], quantidade_cancelada=fmt(qref))
    if k in FRE:
        ef, fonte, obs = FRE[k]
        if fonte == 'tes15':
            linha.update(quantidade_no_ato=fmt(float(u['tes_levada']) - float(u['tes15'])), documento_tipo='FRE (dados abertos, 15.1)', documento_titulo='Formulário de Referência: posição acionária, ações em tesouraria',
                         documento_data_entrega=u['t4_entrega_15'], numProtocolo='FRE:' + u['doc_anc'], trecho_literal=f"15.1: ações em tesouraria ON = {fmt(float(u['tes15']))} (antes {fmt(float(u['tes_levada']))})")
        elif fonte == 't1':
            linha.update(quantidade_no_ato=fmt(q), documento_tipo='FRE (movimentação de tesouraria)', documento_titulo=f"Formulário de Referência: movimentação de tesouraria, exercício {u['t1_exercicio']}",
                         documento_data_entrega=u['t1_data'], numProtocolo='FRE:' + u['t1_doc'], trecho_literal='saldo inicial + aquisição − alienação − cancelamento = saldo final: ' + u['t1_conta'])
        else:
            linha.update(quantidade_no_ato=fmt(float(u['t2_quantidade'])), documento_tipo='FRE (redução de capital, RAD)', documento_titulo=f"Formulário de Referência: redução de capital de {u['t2_data_reducao']}",
                         documento_data_entrega=u['t2_entrega'], numProtocolo='FRE:' + u['t2_doc'], trecho_literal=f"redução de capital em {u['t2_data_reducao']}: {fmt(float(u['t2_quantidade']))} ações ordinárias")
        qa = float(linha['quantidade_no_ato'].replace('.', ''))
        linha.update(confere='sim' if abs(qa - qref) <= 0.005 * qref else 'nao', efeito=ef, url='', sha256='', total_depois_especie='', data_deliberacao=u.get('t2_data_reducao') if fonte == 't2' else '', observacao=obs)
        saida.append(linha); continue
    if k in M:
        ps, qa, conf, ef, obs, tdep = M[k]
    elif k in auto:
        r = auto[k]; ps, qa, conf, ef, obs, tdep = [r['num_protocolo']], float(r['quantidade']), None, 'cancelamento_aprovado', '', None
    else:
        fora.append(dict(company_id=u['company_id'], especie=k[1], ref_tesouraria=k[2], quantidade_cancelada=fmt(q), motivo='nenhum ato baixado traz cancelamento com quantidade, e a E5ad não achou prova no FRE'))
        continue
    if k[0] == '020745':
        qa = qa / RAZAO_020745
    if conf is None:
        conf = 'sim' if abs(qa - qref) <= 0.005 * qref else 'nao'
    p0 = ps[-1]; t0 = T.get(ps[0], '')
    tre = ' | '.join(trecho(T.get(p, ''), M[k][1] if False else (float(re.sub(r'\D', '', x)) if False else None) or 0) for p, x in [] ) if False else ''
    partes = []
    for p in ps:
        t = T.get(p, '')
        alvo = {'1309819': 6742799, '1317651': 9000000, '446623': 11993039, '448126': 15500000, '775126': 2201300, '775121': 1364400, '556382': None, '1509830': 70284}.get(p, qa if k[0] != '020745' else 7000000)
        if p == '552039':
            partes.append('[transcrito da imagem] o cancelamento da totalidade das ações mantidas em tesouraria, ou seja, 1.200.000 (hum milhão e duzentas mil) ações, sem redução do valor do capital social, sendo 300.000 (trezentas mil) ações ordinárias e 900.000 (novecentas mil) ações preferenciais'); continue
        partes.append(trecho(t, alvo) if alvo else re.search(r'(?i)aprovaram o cancelamento[^.]{0,120}', t).group(0) + ' ... ' + re.search(r'(?i)sendo [\d\.]+ \([^)]*\) ações ordinárias e [\d\.]+', t).group(0))
    linha.update(quantidade_no_ato=fmt(qa), confere=conf, efeito=ef,
                 documento_tipo=' ; '.join(f"{PR[p]['Categoria']}/{PR[p]['Tipo'] or ''}".rstrip('/') for p in ps),
                 documento_titulo=' ; '.join((PR[p]['Assunto'] or '')[:150] for p in ps),
                 documento_data_entrega=max(PR[p]['entrega'] for p in ps), numProtocolo=';'.join(ps), url=';'.join(DL[p]['url'] for p in ps), sha256=';'.join(DL[p]['sha256'] for p in ps),
                 trecho_literal=' || '.join(partes), total_depois_especie=tdep if tdep is not None else total_depois(t0, k[1]),
                 data_deliberacao=';'.join(deliberacao(T.get(p, ''), PR[p]['entrega']) for p in ps), observacao='; '.join(x for x in (obs, base_obs) if x))
    saida.append(linha)
# correções lidas no texto: data da reunião e trecho sem nome de pessoa
DATAS = {'552039': '2017-03-09', '775126': '2020-07-09', '1186691': '2024-01-26', '531837': '2016-09-20', '823981': '2021-01-20'}
TRECHO = {'1067875': 'aprovou, por unanimidade, o cancelamento de 239.881.683', '556382': None}
for r in saida:
    ps = r['numProtocolo'].split(';')
    if not r['numProtocolo'].startswith('FRE:'):
        r['data_deliberacao'] = ';'.join(DATAS.get(p, d) for p, d in zip(ps, r['data_deliberacao'].split(';')))
    if ps[0] == '1067875':
        tx = T['1067875']; i = tx.find(TRECHO['1067875']); r['trecho_literal'] = tx[i:i + 140].strip()
    if False:
        tx = T['556382']; i = tx.find('aprovaram o cancelamento das ações existentes em tesouraria'); j = tx.find('dividido em 20.838.874')
        r['trecho_literal'] = tx[i:i + 59] + ' ... ' + re.sub(r'\s*\([^)]*\)', '', tx[j:j + 420])[:150].strip()
    if ps[0] == '775126' and r['especie'] == 'PN':
        tx = T['775121']; i = tx.find('(ii) 78.500'); r['trecho_literal'] = r['trecho_literal'] + ' | 775121: ' + re.sub(r'\s*\([^)]*\)', '', tx[i:i + 400])[:120].strip()
# formato para a regra: quantidades em inteiros sem separador; o id do FRE fica com o prefixo FRE:, como no CSV do PR 136
for r in saida:
    for k in ('quantidade_cancelada', 'quantidade_no_ato'):
        r[k] = r[k].replace('.', '')
COLS = ['company_id', 'especie', 'ref_tesouraria', 'quantidade_cancelada', 'quantidade_no_ato', 'confere', 'efeito', 'documento_tipo', 'documento_titulo', 'documento_data_entrega',
        'numProtocolo', 'url', 'sha256', 'trecho_literal', 'observacao']
with open(D + '/cancelamentos_curados_proposta.csv', 'w', encoding='utf-8', newline='') as f:
    w = csv.DictWriter(f, fieldnames=COLS, extrasaction='ignore', lineterminator='\n'); w.writeheader(); w.writerows(saida)
COLS2 = ['company_id', 'especie', 'ref_tesouraria', 'quantidade_cancelada', 'quantidade_no_ato', 'confere', 'efeito', 'data_deliberacao', 'documento_data_entrega', 'numProtocolo', 'url', 'sha256',
         'trecho_literal', 'total_depois_especie', 'observacao']
with open(D + '/atos_cancelamento.csv', 'w', encoding='utf-8', newline='') as f:
    w = csv.DictWriter(f, fieldnames=COLS2, extrasaction='ignore', lineterminator='\n'); w.writeheader(); w.writerows(saida)
with open(D + '/grupos_fora.csv', 'w', encoding='utf-8', newline='') as f:
    w = csv.DictWriter(f, fieldnames=['company_id', 'especie', 'ref_tesouraria', 'quantidade_cancelada', 'motivo'], lineterminator='\n'); w.writeheader(); w.writerows(fora)
from collections import Counter
print('linhas do CSV:', len(saida), '| fora:', len(fora))
print('confere:', Counter(r['confere'] for r in saida)); print('efeito:', Counter(r['efeito'] for r in saida))
for r in saida:
    print(r['company_id'][7:], r['especie'], r['ref_tesouraria'], r['quantidade_cancelada'], r['quantidade_no_ato'], r['confere'], r['efeito'][:12], r['documento_data_entrega'], r['numProtocolo'], r['total_depois_especie'], '|', r['data_deliberacao'] if 'data_deliberacao' in r else '', '\n      ', r['trecho_literal'][:230])
