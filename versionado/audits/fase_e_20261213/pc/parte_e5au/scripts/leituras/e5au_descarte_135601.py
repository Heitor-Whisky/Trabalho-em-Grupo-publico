"""Linha de descarte E5as_016705_133131_PN com a prova trocada para o ITR 135601 (versão 2 do ITR 09/2023, entregue em 09/04/2024): trecho literal da composição do capital no XML do zip."""
import sys, re, csv, zipfile, hashlib
from pathlib import Path
sys.stdout.reconfigure(encoding='utf-8')
Z = Path(sys.argv[1]); OUT = Path(sys.argv[2])
b = Z.read_bytes(); sz = hashlib.sha256(b).hexdigest()
with zipfile.ZipFile(Z) as z:
    xn = [n for n in z.namelist() if n.endswith('.xml') and 'ITR' in n][0]; x = z.read(xn).decode('utf-8')
    cab = re.search(r'<DataEntrega>[^<]*</DataEntrega>|<DataEnvio>[^<]*</DataEnvio>|<DataReferencia>[^<]*</DataReferencia>', x)
m = re.search(r'<ComposicaoCapital>.*?</ComposicaoCapital>', x, re.S)
trecho = re.sub(r'\s+', ' ', m.group(0)).replace('> <', '><')
print('membro:', xn, '| sha256 do membro:', hashlib.sha256(x.encode('utf-8')).hexdigest(), '| cabeçalho:', cab.group(0) if cab else None)
print('trecho:', trecho)
row = ['E5as_016705_133131_PN', 'BR_CVM_016705', 'PN', '133131', 'tesouraria',
       'ITR entregue em 2023-12-15 com tesouraria de 34.968.050 PN (30% das PN), única vez; a reapresentação do mesmo ITR (135601, 2024-04-09) traz 0, como os ITR e DFP antes e depois',
       '2024-04-09', f'ITR 135601 (itr_dfp_versao1_rad_20261208/135601.zip::{xn})', sz, trecho,
       'reapresentação do mesmo ITR (versão 2, entregue em 09/04/2024, a primeira com 0); a versão 5 (139577, 2024-07-11) e a DFP 2023 v4 (139532) também trazem 0; o patrimônio da 135601 é igual ao da 133131 (capital 4.665.090.000, PL 4.672.058.886, ações em tesouraria R$ 0)']
with open(OUT, 'w', encoding='utf-8', newline='') as f:
    w = csv.writer(f, lineterminator='\n'); w.writerow(['caso', 'company_id', 'especie', 'doc_id', 'campos', 'motivo', 'evidencia_disponivel_desde', 'evidencia_doc', 'sha256', 'trecho_literal', 'nota']); w.writerow(row)
print(OUT.read_text(encoding='utf-8'))
