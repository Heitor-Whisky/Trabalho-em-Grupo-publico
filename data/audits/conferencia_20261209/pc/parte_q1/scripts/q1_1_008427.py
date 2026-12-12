"""Q1 passo 1 (d): 008427 (Estrela), 9 linhas da trava que dependiam do item 18.2. Lê o texto do 18.2 (anexo do quadro 930, grupo 927) e o 18.1/17.1
de cada FRE vigente baixado do RAD (saida/textos, feito por q1_0c_textos.py), confere que o texto é o mesmo nas 4 versões e monta a proposta de
liquidez_conferida no formato do registro. Só leitura de texto; a validação pelos leitores do master é o q1_1b."""
import csv, hashlib, json, re
from pathlib import Path
B = Path('C:/motor_execucoes/pendencias_quantidade_20261211'); T = B / 'saida' / 'textos'; S = B / 'saida' / 'q1_1'; S.mkdir(parents=True, exist_ok=True)
idx = {r['id_rad']: r for r in csv.DictReader(open(B / 'baixados' / 'indice.csv', encoding='utf-8', newline=''))}
VIG = {'2014-01': ('31714', '2013 v4', '2013-10-07'), '2014-02': ('31714', '2013 v4', '2013-10-07'), '2014-03': ('31714', '2013 v4', '2013-10-07'),
       '2014-10': ('38621', '2014 v2', '2014-05-30'), '2014-11': ('38621', '2014 v2', '2014-05-30'), '2014-12': ('38621', '2014 v2', '2014-05-30'),
       '2015-10': ('48136', '2015 v1', '2015-05-29'), '2015-11': ('51990', '2015 v5', '2015-11-16'), '2015-12': ('51990', '2015 v5', '2015-11-16')}
def sec(t, head):
    i = t.find(head); j = t.find('\n===== ', i + 5); return t[i:j if j > 0 else None] if i >= 0 else ''
doc = {}
for idr in sorted({v[0] for v in VIG.values()}):
    t = (T / f'{idr}.txt').read_text('utf-8')
    q = re.sub(r'\s+', ' ', sec(t, 'quadro=930 ').split('\n', 1)[1]).strip()
    cap = sec(t, 'CapitalSocial.xml'); di = sec(t, 'DireitoClasseEspecieAcao.xml'); ev = sec(t, 'DesdobramentoGrupamentoBonificacao.xml')
    doc[idr] = dict(id_rad=idr, zip_sha256=idx[idr]['sha256'], q930_sha256=hashlib.sha256(q.encode()).hexdigest(), q930_chars=len(q),
                    on=re.findall(r'QuantidadeAcoesOrdinarias=(\d+)', cap)[0], pn=re.findall(r'QuantidadeAcoesPreferenciais=(\d+)', cap)[0],
                    autorizacao=re.findall(r'DataAutorizacaoCapital=(\S+)', cap)[0][:10], eventos_17_3=len(re.findall(r'=', ev)),
                    remissao_18_1=sorted(set(re.findall(r'TextoDireitoDividendo=([^\n]+)', di))),
                    art7=re.search(r'Art\. 7º.{0,260}', q).group(0), prioridade=re.search(r'prioridade no recebimento.{0,170}', q).group(0))
assert len({d['q930_sha256'] for d in doc.values()}) == 1, 'texto do 18.2 mudou entre versões'
json.dump(doc, open(S / 'documentos_008427.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
CL = [r for r in csv.DictReader(open('C:/motor_execucoes/pendencias_quantidade_20261211/repo/data/audits/conferencia_20261209/pc/parte_p10/classes_p10.csv', encoding='utf-8', newline='')) if r['company_id'] == 'BR_CVM_008427']
conf = []
for am, (idr, ver, ent) in VIG.items():
    d = doc[idr]
    for r in [r for r in CL if r['ano_mes'] == am]:          # as duas tabelas (v15_3 e v2_24_bruta), ON e PNA
        assert abs(float(r['q_linha']) - int(d['on' if r['classe'] == 'ON' else 'pn'])) < 1, (am, r, d)
    conf.append({'company_id': 'BR_CVM_008427', 'ano_mes': am,
        'documento': f"FRE RAD {idr} ({ver}, entregue {ent}), baixado do RAD em 11/12/2026 (C:/motor_execucoes/pendencias_quantidade_20261211/baixados/{idr}.zip, zip {d['zip_sha256']}): "
                     f"item 18.2 no anexo do quadro 930 (texto com sha256 {d['q930_sha256']}, igual nas versões 31714, 38621, 48136 e 51990), 18.1 (DireitoClasseEspecieAcao.xml, que remete ao 18.2), 17.1 (CapitalSocial.xml) e 17.3 (DesdobramentoGrupamentoBonificacao.xml, vazio) | COTAHIST_A2014.ZIP e COTAHIST_A2015.ZIP (C:/motor_execucoes/cotahist_20261208; ESTR3 e ESTR4, FATCOT 1, ESPECI ON e PN sem marcador)",
        'sha256': d['zip_sha256'],
        'motivo': "Mesma base por ação, provada pelo FRE vigente no mês (regra do acrescimo_20261210, pesquisador, 10/12/2026, cartão \"Liberar as 59\"): o 18.1 remete ao 18.2, e o 18.2 (estatuto transcrito) diz no art. 7º que "
                  "\"as ações preferenciais participarão proporcionalmente dos lucros sociais em igualdade de condições com as ações ordinárias\", com prioridade de dividendo de 6% ao ano, não cumulativo, sobre o capital dessa espécie, e participação igual no restante, em bonificações e na liquidação depois do reembolso: "
                  "sem múltiplo entre as classes (a PN tem prioridade em dividendo mínimo sobre o capital, como na 000094). Texto do 18.2 idêntico nas quatro versões entregues de 10/2013 a 11/2015 (nenhuma reforma do estatuto na janela). "
                  f"Quantidades da linha iguais às do 17.1 do mesmo FRE ({d['on']} ON e {d['pn']} PN, uma só classe, a A; capital autorizado em {d['autorizacao']}, sem aumento), 17.3 vazio, fator de cotação 1 e nenhum marcador EG/EB/EX/EC nas séries ESTR3/ESTR4; a PN (ESTR4) é a mais líquida e negociou no mês. "
                  "A ON quase não negocia (2 negócios no lote padrão em 2014, 1 em 2015), e a diferença de preço (ON 5,00 contra PN 0,24 em 01/2014) é de mercado, não de base por ação."})
json.dump({'conferidas': conf}, open(S / 'proposta_liquidez_conferida_q1_1.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(len(conf), 'entradas'); print(json.dumps(doc['31714'], ensure_ascii=False, indent=1)[:1500])
