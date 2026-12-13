"""Q1 passo 2 (c), units: monta a proposta no formato de composicao_units.json, conferindo que a frase citada está no texto extraído do documento
(saida/textos para FRE do RAD, saida/textos_ipe para IPE). Só leitura de texto; o controle pelos preços (conferir_units) é o q1_2b."""
import csv, json, re
from pathlib import Path
B = Path('C:/motor_execucoes/pendencias_quantidade_20261211')
fre = {r['id_rad']: r for r in csv.DictReader(open(B / 'baixados/indice.csv', encoding='utf-8'))}
ipe = {r['protocolo']: r for r in csv.DictReader(open(B / 'baixados_ipe/indice.csv', encoding='utf-8'))}
norm = lambda s: re.sub(r'\s+', ' ', s)
U = [  # company, unit, composicao, fonte, id, versao/descr, entrega, frase, fim
 ('BR_CVM_006505', 'VVAR11', {'ON': 1, 'PN': 2}, 'ipe', '397082', 'Estatuto Social de 14/10/2013 (IPE, protocolo 397082)', '2013-10-15',
  'Cada Unit representará 1 (uma) ação ordinária e 2 (duas) ações preferenciais de emissão da Companhia', 'VVAR11 negociou de 16/12/2013 a 23/11/2018; o Aviso aos Acionistas de 05/12/2013 (IPE 403126) repete a composição'),
 ('BR_CVM_014311', 'CPLE11', {'ON': 1, 'PNB': 4}, 'fre', '103665', 'FRE ref 2021 v1', '2021-05-10',
  'A CPLE11 é composta por 1 ação Ordinária e 4 ações Preferenciais B', 'CPLE11 negociou de 26/04/2021 a 22/12/2023; o FRE ref 2023 v11 (RAD 133255) repete; as linhas de 26/04 a 09/05/2021 ficam como estão'),
 ('BR_CVM_020257', 'TAEE11', {'ON': 1, 'PN': 2}, 'fre', '18266', 'FRE ref 2012 v1', '2012-05-28',
  'sendo cada Unit constituída por uma ação ordinária e duas ações preferenciais', 'TAEE11 negocia desde 29/05/2012; o FRE ref 2026 v9 (RAD 162923) repete (Units compostas por uma ação ordinária e duas ações preferenciais, TAEE11)'),
 ('BR_CVM_017973', 'KROT11', {'ON': 1, 'PN': 6}, 'fre', '2013', 'FRE ref 2010 v1', '2010-08-23',
  'cada Unit representa 1 ação ordinária e 6 preferenciais', 'KROT11 negociou até 04/12/2012; o FRE ref 2012 v10 (RAD 21839, 2012-10-23) repete (uma ação ordinária e seis ações preferenciais)'),
 ('BR_CVM_022551', 'ABRE11', {'ON': 1, 'PN': 2}, 'fre', '10293', 'FRE ref 2011 v1', '2011-07-25',
  'representativos, cada um, de uma ação ordinária e duas ações preferenciais', 'ABRE11 negociou de 26/07/2011 a 25/09/2014; o FRE ref 2014 v10 (RAD 41316, 2014-09-17) traz a conversão das PN em ON 1:1 e a extinção das Units, então correspondentes a 1 ON e 2 PN'),
 ('BR_CVM_017892', 'STBP11', {'ON': 1, 'PN': 4}, 'fre', '1786', 'FRE ref 2010 v1', '2010-08-05',
  'sendo cada Unit composta por 1 ação ordinária e 4 ações preferenciais', 'STBP11 negociou até 19/08/2016; o FRE ref 2016 v1 (RAD 56844, 2016-05-25) repete (Units que representam 1 ação ordinárias e 4 ações preferenciais); o documento do fim (unificação) não foi baixado'),
 ('BR_CVM_019100', 'CTAX11', {'ON': 1, 'PN': 4}, 'fre', '28811', 'FRE ref 2013 v1', '2013-05-29',
  'Cada Unit representa 1 (uma) ação ordinária e 4 (quatro) ações preferenciais de emissão da Companhia', 'CTAX11 negociou de 13/05/2013 a 20/04/2016; os FRE ref 2015 v10 e v17 (RAD 52443, 54043) repetem; ver o desvio de preço de 2015-2016 no LEIA_ME'),
]
# o documento que encerra cada unit (fim = entrega dele, como pede validar_units), com a frase conferida no texto; TAEE11 segue negociando
FIM = {
 'VVAR11': ('ipe', '649597', 'Comunicado ao Mercado de 07/11/2018', '2018-11-07', 'as ações preferenciais de emissão da Companhia e as Units deixarão de ser negociadas'),
 'CPLE11': ('ipe', '1174883', 'Comunicado ao Mercado 30/23, de 18/12/2023', '2023-12-18', 'Último dia de negociação dos Units'),
 'KROT11': ('ipe', '358960', 'Ata da AGE de 30/11/2012', '2012-11-30', 'a extinção das Units'),
 'ABRE11': ('fre', '41316', 'FRE ref 2014 v10', '2014-09-17', 'Consignar a extinção de todas as Units negociadas sob o código ABRE11'),
 'STBP11': ('ipe', '528372', 'Comunicado ao Mercado de 16/08/2016', '2016-08-16', 'O pregão do dia 19 de agosto de 2016 será o último no qual as Units'),
 'CTAX11': ('ipe', '511603', 'Ata da AGE de 20/04/2016', '2016-04-20', 'a consequente extinção dos certificados de'),
}
out, quadro = [], []
for cid, u, comp, fonte, i, desc, ent, frase, fim in U:
    t = norm((B / ('saida/textos' if fonte == 'fre' else 'saida/textos_ipe') / f'{i}.txt').read_text('utf-8'))
    ok = norm(frase).lower() in t.lower()
    sha = fre[i]['sha256'] if fonte == 'fre' else ipe[i]['sha256']
    doc = (f"{desc} (RAD {i}, entregue {ent}), baixado do RAD em 11/12/2026 (C:/motor_execucoes/pendencias_quantidade_20261211/baixados/{i}.zip)" if fonte == 'fre'
           else f"{desc}, entregue {ent}, baixado do RAD em 11/12/2026 (C:/motor_execucoes/pendencias_quantidade_20261211/baixados_ipe/{i}.pdf)")
    e = {'company_id': cid, 'unit': u, 'composicao': comp, 'entrega': ent, 'documento': doc, 'sha256': sha,
         'motivo': f'"{frase}". {fim}. Os meses antes da entrega do documento ficam como estão.'}
    if u in FIM:
        ff, fi, fd, fe, fr = FIM[u]
        tf = norm((B / ('saida/textos' if ff == 'fre' else 'saida/textos_ipe') / f'{fi}.txt').read_text('utf-8'))
        assert norm(fr).lower() in tf.lower(), (u, fr)
        fsha = fre[fi]['sha256'] if ff == 'fre' else ipe[fi]['sha256']
        e['fim'] = fe
        e['documento'] += f" | fim: {fd} ({'RAD ' if ff == 'fre' else 'IPE '}{fi}, entregue {fe}), baixado do RAD em 11/12/2026"
        e['sha256'] += ' | ' + fsha
        e['motivo'] += f' Fim: "{fr}" ({fd}, IPE/RAD {fi}); fim é a entrega desse documento.'
    out.append(e)
    quadro.append({'company_id': cid, 'unit': u, 'composicao': json.dumps(comp), 'fonte': fonte, 'id': i, 'entrega': ent, 'fim': FIM.get(u, ('', '', '', ''))[3], 'frase_no_texto': ok, 'sha256': sha})
    assert ok, (u, frase)
S = B / 'saida/q1_2'; S.mkdir(exist_ok=True)
json.dump({'units': out}, open(S / 'proposta_composicao_units_q1_2.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
w = csv.DictWriter(open(S / 'units_q1_2.csv', 'w', encoding='utf-8', newline=''), list(quadro[0])); w.writeheader(); w.writerows(quadro)
print(len(out), 'units, frases conferidas')
