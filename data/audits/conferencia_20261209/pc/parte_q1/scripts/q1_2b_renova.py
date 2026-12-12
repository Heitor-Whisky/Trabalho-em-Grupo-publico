"""Q1 passo 2 (c), Renova (BR_CVM_021636): as 10 linhas sem prova. Para cada mês, a quantidade certa no fim do mês,
lida só em documentos entregues até ele (FRE 17.1 e comunicados/atas do IPE baixados do RAD), e a classificação
prova / desmente / sem prova. Regra A do pesquisador (11/12/2026, cartão "Conta, desde a homologação"): ação emitida
conta desde a homologação do aumento. Só leitura de texto e das duas tabelas; antes/depois do erro provado saem do
q1_2c (motor, depois da rodada)."""
import csv, json, re, sys
from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
B = Path('C:/motor_execucoes/pendencias_quantidade_20261211'); S = B / 'saida' / 'q1_2'; S.mkdir(parents=True, exist_ok=True)
TAB = {'v15_3': 'C:/motor_execucoes/trava_provas_20261210/privado_p4/data/research/ff3_capitalizacao_v15_3_20261027/capitalizacao_documental_contemporanea.parquet',
       'v2_24_bruta': 'C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho Fama 3 Fatores/ff3_v2_24/variantes/contemporanea/dados/capitalizacao_documental.parquet'}
fre = {r['id_rad']: r for r in csv.DictReader(open(B / 'baixados' / 'indice.csv', encoding='utf-8', newline=''))}
ipe = {r['protocolo']: r for r in csv.DictReader(open(B / 'baixados_ipe' / 'indice.csv', encoding='utf-8', newline=''))}
def txt_ipe(p): return re.sub(r'\s+', ' ', (B / 'saida' / 'textos_ipe' / f'{p}.txt').read_text('utf-8'))
def txt_fre(i): return (B / 'saida' / 'textos' / f'{i}.txt').read_text('utf-8')
def tem(t, frase, onde): assert frase in t, (onde, frase)

# Frases conferidas nos documentos (falha se o texto extraído não as contém).
tem(txt_fre('31048'), 'QuantidadeAcoesOrdinarias=156834312', 'FRE 31048'); tem(txt_fre('31048'), 'QuantidadeAcoesPreferenciais=74268100', 'FRE 31048')
tem(txt_ipe('390724'), 'foram convertidas 30.552 ações ordinárias em 30.552 ações preferenciais', 'IPE 390724')
tem(txt_ipe('391974'), 'São Paulo, 28 de agosto de 2013', 'IPE 391974')
tem(txt_ipe('469746'), 'dividido em 236.883.455 (duzentos e trinta e seis milhões, oitocentas e oitenta e três mil quatrocentas e cinquenta e cinco) ações ordinárias e 81.889.474', 'IPE 469746')
tem(txt_ipe('469746'), 'As ações são totalmente subscritas pelos beneficiários', 'IPE 469746')
tem(txt_ipe('495791'), 'foram convertidas 9.424 ações ordinárias em 9.424 ações preferenciais', 'IPE 495791')
tem(txt_fre('52971'), 'QuantidadeAcoesOrdinarias=236874031', 'FRE 52971'); tem(txt_fre('52971'), 'QuantidadeAcoesPreferenciais=81898898', 'FRE 52971')
m = re.search(r'convertidas ([\d.]+) ações ordinárias', txt_ipe('391974')); n391974 = int(m.group(1).replace('.', ''))
assert n391974 == 10, n391974

def d_ipe(p, rot): r = ipe[p]; return f"IPE {p} ({rot}), baixado do RAD em 11/12/2026 (C:/motor_execucoes/pendencias_quantidade_20261211/baixados_ipe/{r['arquivo']}, sha256 {r['sha256']})"
def d_fre(i, rot): r = fre[i]; return f"FRE RAD {i} ({rot}), baixado do RAD em 11/12/2026 (C:/motor_execucoes/pendencias_quantidade_20261211/baixados/{i}.zip, sha256 {r['sha256']})"

CASOS = {}
# 2013-08: aumento de 356.849 units (1 ON + 2 PN) já integralizado em 12/08/2013 no 17.1, conversão de 30.552 ON em PN em 13/08 e de 10 em 27/08.
CASOS['2013-08'] = dict(on=156834312 - n391974, pn=74268100 + n391974, classe='desmente',
    documentos=[d_fre('31048', '2013 v2, entregue 2013-08-20; 17.1 com capital de 12/08/2013: 156.834.312 ON e 74.268.100 PN'),
                d_ipe('390724', 'comunicado de 13/08/2013, conversão de 30.552 ON em PN, já contida no 17.1 acima'),
                d_ipe('391974', 'comunicado de 28/08/2013, conversão de mais 10 ON em PN')],
    sha=[fre['31048']['sha256'], ipe['390724']['sha256'], ipe['391974']['sha256']],
    motivo='a linha traz a composição antiga (156.508.015 ON e 73.523.850 PN): falta o aumento de 356.849 units (356.849 ON + 713.698 PN) já integralizado em 12/08/2013 e as conversões de ON em PN de 13/08 (30.552) e 27/08 (10); no fim de agosto eram 156.834.302 ON e 74.268.110 PN')
# 2015-08..11: a RCA de 06/05/2015 (entregue 07/05) homologa o aumento por exercício de opções e dá o capital exatamente na quantidade da linha.
for am in ['2015-08', '2015-09', '2015-10', '2015-11']:
    CASOS[am] = dict(on=236883455, pn=81889474, classe='prova',
        documentos=[d_ipe('469746', 'ata da RCA de 06/05/2015, entregue 2015-05-07: aumento por exercício de opções, 39.169 units, capital dividido em 236.883.455 ON e 81.889.474 PN')],
        sha=[ipe['469746']['sha256']],
        motivo='a quantidade da linha é a da RCA de 06/05/2015, que homologa o aumento (ações totalmente subscritas pelos beneficiários) e diz o novo capital nessas quantidades; o 17.1 do FRE vigente ainda trazia o capital de 30/10/2014 (236.844.286 ON e 81.811.136 PN), atrasado; pela regra A a ação conta desde a homologação')
# 2015-12 e 2016-01..04: conversão de 9.424 ON em PN em 18/12/2015; total igual, divisão errada.
for am in ['2015-12', '2016-01', '2016-02', '2016-03', '2016-04']:
    docs = [d_ipe('469746', 'ata da RCA de 06/05/2015, entregue 2015-05-07: 236.883.455 ON e 81.889.474 PN'),
            d_ipe('495791', 'comunicado de 18/12/2015, entregue 2015-12-18: conversão de 9.424 ON em PN')]
    sha = [ipe['469746']['sha256'], ipe['495791']['sha256']]
    if am >= '2016-01':
        docs.append(d_fre('52971', '2015 v9, entregue 2016-01-20; 17.1: 236.874.031 ON e 81.898.898 PN')); sha.append(fre['52971']['sha256'])
    CASOS[am] = dict(on=236874031, pn=81898898, classe='desmente',
        documentos=docs, sha=sha,
        motivo='a linha mantém a divisão de antes da conversão de 9.424 ON em PN de 18/12/2015; o total (318.772.929 ações) está certo, só a divisão entre as classes muda; no fim do mês eram 236.874.031 ON e 81.898.898 PN')

linhas = []
for nome, p in TAB.items():
    d = pl.read_parquet(p).filter((pl.col('company_id') == 'BR_CVM_021636') & pl.col('ano_mes').is_in(list(CASOS)))
    for r in d.iter_rows(named=True):
        c = CASOS[r['ano_mes']]
        q_on = r['q_ON'] or 0; q_pn = (r.get('q_PN') or 0) + (r.get('q_PNA') or 0) + (r.get('q_PNB') or 0)
        linhas.append(dict(tabela=nome, company_id='BR_CVM_021636', ano_mes=r['ano_mes'], finalidade=r['finalidade'],
                           q_on_linha=int(q_on), q_pn_linha=int(q_pn), q_total_linha=int(q_on + q_pn),
                           q_on_documento=c['on'], q_pn_documento=c['pn'], q_total_documento=c['on'] + c['pn'],
                           me_documental=r['me_documental'], classificacao=c['classe'],
                           documento=' | '.join(c['documentos']), sha256=' | '.join(c['sha']), motivo=c['motivo']))
assert len({(l['tabela'], l['ano_mes'], l['finalidade']) for l in linhas}) == 22, len(linhas)
for l in linhas:   # a prova exige quantidade igual; o desmente exige diferente
    assert (l['classificacao'] == 'prova') == (l['q_on_linha'] == l['q_on_documento'] and l['q_pn_linha'] == l['q_pn_documento']), l
with open(S / 'renova_classificacao_q1_2.csv', 'w', encoding='utf-8', newline='') as f:
    w = csv.DictWriter(f, fieldnames=list(linhas[0])); w.writeheader(); w.writerows(sorted(linhas, key=lambda l: (l['ano_mes'], l['finalidade'], l['tabela'])))

conf = [{'company_id': 'BR_CVM_021636', 'ano_mes': am, 'documento': ' | '.join(c['documentos']) + ' | units RNEW11 (1 ON + 2 PN) já no composicao_units.json',
         'sha256': c['sha'][0],
         'motivo': 'Quantidade da linha provada por documento entregue antes do mês: ' + c['motivo'] + '. A unit é o papel líquido e a composição já está registrada; com a quantidade provada, a queda do valor de mercado acima do limite é a troca do preço da ON pouco negociada pelo preço da unit, não erro de quantidade. Ponto para o pesquisador: o documento da quantidade é a ata (IPE), não o FRE, que estava atrasado.'}
        for am, c in CASOS.items() if c['classe'] == 'prova']
json.dump({'conferidas': conf}, open(S / 'proposta_liquidez_conferida_renova_q1_2.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
pend = [dict(company_id='BR_CVM_021636', ano_mes=am, q_on=c['on'], q_pn=c['pn'], documento=' | '.join(c['documentos']), sha256=' | '.join(c['sha']), motivo=c['motivo'], camada='conferencia_q1_20261211')
        for am, c in CASOS.items() if c['classe'] == 'desmente']
json.dump(pend, open(S / 'renova_erro_provado_sem_valor_q1_2.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
from collections import Counter
print(Counter((l['classificacao'], l['finalidade']) for l in linhas), len(conf), 'conferidas,', len(pend), 'meses de erro provado (valor depois da rodada)')
