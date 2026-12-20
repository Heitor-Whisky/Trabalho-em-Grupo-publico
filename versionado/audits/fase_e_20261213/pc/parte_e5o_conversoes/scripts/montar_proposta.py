"""Monta a proposta: o conversoes_curadas.csv de hoje com 2 linhas novas e a data que falta no 017892. Não altera o original. Uso: python -I montar_proposta.py <original> <saida>"""
import csv, hashlib, sys
orig, out = sys.argv[1:3]; b = open(orig, 'rb').read(); nl = '\r\n' if b'\r\n' in b else '\n'
L = list(csv.DictReader(b.decode('utf-8-sig').splitlines())); cols = list(L[0])
for r in L:
    if r['company_id'] == 'BR_CVM_017892': assert not r['comprovado_em']; r['comprovado_em'] = '2016-08-16'
L.append(dict(company_id='BR_CVM_014826', classe_origem='PN', classe_destino='ON', data_vigencia='2020-02-29', k='1.0', fonte='fontes/recuperacoes_v25/saidas/saidas_v25_evidencias.csv caso PCAR4_2020 (Fato Relevante 21/02/2020, protocolo 740566)',
  nota='conversão obrigatória PN em ON 1:1 (AGE/AGESP 30/12/2019); último pregão da PN 28/02/2020; FRE 91253 (28/02/2020): 99.679.851 ON + 168.355.350 PN = 268.035.201 ON no FRE 91338 (04/03/2020)', q_convertida='', comprovado_em='2020-02-21'))
L.append(dict(company_id='BR_CVM_002429', classe_origem='PN', classe_destino='ON', data_vigencia='2020-12-12', k='1.0', fonte='fontes/recuperacoes_v29/saidas/saidas_coletadas_v29.csv caso RANI4_2020 (Fato Relevante 08/12/2020, protocolo 814071)',
  nota='conversão obrigatória PN em ON 1:1 (AGE/AGESP 08/10/2020); último pregão da PN 11/12/2020; FRE 97548 (08/10/2020): 243.909.975 ON + 12.810.260 PN = 256.720.235 ON no FRE 99320 (22/12/2020)', q_convertida='', comprovado_em='2020-12-08'))
with open(out, 'w', encoding='utf-8', newline='') as f:
    w = csv.DictWriter(f, cols, lineterminator=nl); w.writeheader(); w.writerows(L)
n = open(out, 'rb').read(); a0, a1 = b.decode('utf-8-sig').splitlines(), n.decode().splitlines()
print('linhas iguais ao original:', sum(x in a1 for x in a0), 'de', len(a0)); print('original', hashlib.sha256(b).hexdigest(), len(b)); print('proposta', hashlib.sha256(n).hexdigest(), len(n))
