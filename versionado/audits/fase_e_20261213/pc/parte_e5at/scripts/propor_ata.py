"""E5at: linha proposta de quantidades_curadas para a ata 392202 (022799, 30/08/2013), com o trecho conferido no texto do PDF (pdftotext -raw, espaços normalizados).
Uso: propor_ata.py <PDF> <texto raw> <saida CSV> <hashes de nomes>"""
import sys, csv, hashlib, re
sys.stdout.reconfigure(encoding='utf-8')
PDF, TXT, OUT, NH = sys.argv[1:5]
norm = lambda s: re.sub(r'\s+', ' ', s).strip()
txt = norm(open(TXT, encoding='utf-8').read())
h = hashlib.sha256(open(PDF, 'rb').read()).hexdigest()
tre = ("Nesse contexto, foram emitidas 131.520 ações ordinárias ao preço de exercício de R$ 3,11801 por opção, passando o capital social a ser representado por 11.787.203 "
       "ações ordinárias nominativas, escriturais e sem valor nominal")
tre2 = "aprovação da forma de integralização das ações, que deverá ser feita à vista, até 30/12/2013, em moeda corrente nacional"
assert tre in txt and tre2 in txt, 'trecho não achado'
row = {'caso': 'Q_022799_392202_ON', 'company_id': 'BR_CVM_022799', 'especie': 'ON', 'tipo_doc': 'ATA', 'doc_id': '392202', 'data_ref': '2013-08-30', 'data_pub': '2013-08-30',
       'emitidas': '11787203', 'tesouraria': '', 'mudanca_possivel_desde': '',
       'url': 'https://www.rad.cvm.gov.br/ENET/frmDownloadDocumento.aspx?Tela=ext&descTipo=IPE&CodigoInstituicao=1&numProtocolo=392202&numSequencia=0&numVersao=0',
       'sha256': h, 'trecho_literal': tre,
       'observacao': ('ata do conselho de 30/08/2013 (entregue em 30/08/2013; o índice do IPE não traz a hora): aumento de 131.520 ON por exercício de opções, dentro do capital '
                      'autorizado, com a subscrição integral verificada na data; integralização à vista até 30/12/2013 (Trecho: ' + tre2 + '); a ata não escreve data de crédito '
                      'nem de início de negociação; pelo critério da FF3, sem essas datas vale a da homologação')}
nomes = {l.strip() for l in open(NH, encoding='utf-8') if l.strip()}
assert not any(hashlib.sha256(w.lower().encode()).hexdigest()[:16] in nomes for v in row.values() for w in re.findall(r'\w+', v)), 'nome na linha'
cab = 'caso,company_id,especie,tipo_doc,doc_id,data_ref,data_pub,emitidas,tesouraria,mudanca_possivel_desde,url,sha256,trecho_literal,observacao'.split(',')
with open(OUT, 'w', encoding='utf-8', newline='') as f:
    w = csv.DictWriter(f, fieldnames=cab, lineterminator='\n'); w.writeheader(); w.writerow(row)
print('sha256', h); print('trechos achados; sem nomes'); print(open(OUT, encoding='utf-8').read())
