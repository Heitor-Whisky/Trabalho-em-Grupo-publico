"""E5aa: linha AcoesTesouraria do item 15.1 pelos dados abertos do FRE da CVM que já estão no PC (fre_capital_20261207/fre_cia_aberta_<ano>.zip,
baixados em 07/12/2026, sha256 em fre_baixados.json). Os dados abertos guardam só a última versão de cada FRE (ano de referência).
Lê só as linhas de topo (ID_Acionista_Relacionado vazio); grava só a tesouraria e o total da classe (soma das linhas de topo), sem nomes nem documentos de acionistas.
Biblioteca padrão; rodar com python -I. Uso: <csv com company_id> <pasta fre_capital> <saida.csv>"""
import csv, hashlib, io, re, sys, zipfile
from pathlib import Path
alvo = {int(r['company_id'][-6:]) for r in csv.DictReader(open(sys.argv[1], encoding='utf-8'))}
pasta = Path(sys.argv[2]); out = []
for zp in sorted(pasta.glob('fre_cia_aberta_20??.zip')):
    ano = zp.stem[-4:]; sha = hashlib.sha256(zp.read_bytes()).hexdigest(); z = zipfile.ZipFile(zp)
    def ler(nome):
        b = z.read(nome)
        try: s = b.decode('utf-8')
        except UnicodeDecodeError: s = b.decode('latin-1')
        return list(csv.DictReader(io.StringIO(s), delimiter=';'))
    docs = {r['ID_DOC']: r for r in ler(f'fre_cia_aberta_{ano}.csv') if r['CD_CVM'].isdigit() and int(r['CD_CVM']) in alvo}
    tot = {}; tes = {}
    for r in ler(f'fre_cia_aberta_posicao_acionaria_{ano}.csv'):
        if r['ID_Documento'] not in docs or r['ID_Acionista_Relacionado'].strip(): continue
        t = tot.setdefault(r['ID_Documento'], [0.0, 0.0, 0])
        t[0] += float(r['Quantidade_Acao_Ordinaria_Circulacao'] or 0); t[1] += float(r['Quantidade_Acao_Preferencial_Circulacao'] or 0); t[2] += 1
        if re.search('tesouraria', r['Acionista'], re.I): tes.setdefault(r['ID_Documento'], []).append(r)
    for idd, d in docs.items():
        ts = tes.get(idd, [])
        for esp, q, p, k in (('ON', 'Quantidade_Acao_Ordinaria_Circulacao', 'Percentual_Acao_Ordinaria_Circulacao', 0), ('PN', 'Quantidade_Acao_Preferencial_Circulacao', 'Percentual_Acao_Preferencial_Circulacao', 1)):
            total = tot.get(idd, [0, 0, 0])[k]
            if not ts:
                out.append({'company_id': f"BR_CVM_{int(d['CD_CVM']):06d}", 'especie': esp, 'id_doc': idd, 'versao': d['VERSAO'], 'dt_refer': d['DT_REFER'], 'entregue': d['DT_RECEB'],
                            'quantidade': '', 'percentual': '', 'total_classe': total, 'fracao_pct': '', 'confere_0001': '', 'situacao': 'sem_linha_tesouraria' if idd in tot else 'sem_15_1_nos_dados_abertos', 'data_ultima_alteracao': '', 'data_composicao_capital': '',
                            'arquivo': zp.name, 'sha256': sha}); continue
            for r in ts:
                qq = float(r[q] or 0); pp = float(r[p] or 0); fr = qq / total * 100 if total else None
                out.append({'company_id': f"BR_CVM_{int(d['CD_CVM']):06d}", 'especie': esp, 'id_doc': idd, 'versao': d['VERSAO'], 'dt_refer': d['DT_REFER'], 'entregue': d['DT_RECEB'],
                            'quantidade': qq, 'percentual': pp, 'total_classe': total, 'fracao_pct': fr, 'confere_0001': fr is not None and abs(fr - pp) <= 0.001,
                            'situacao': 'lido', 'data_ultima_alteracao': r['Data_Ultima_Alteracao'], 'data_composicao_capital': r['Data_Composicao_Capital_Social'], 'arquivo': zp.name, 'sha256': sha})
    print(ano, len(docs), 'docs das companhias', sum(1 for i in docs if i in tes), 'com linha de tesouraria')
w = csv.DictWriter(open(sys.argv[3], 'w', encoding='utf-8', newline=''), fieldnames=list(out[0])); w.writeheader(); w.writerows(out); print(len(out), 'linhas')
