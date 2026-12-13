"""Q1 passo 5c: regra A (ação emitida conta desde a homologação) nos eventos em que a ata do IPE prova a homologação.

Dos 45 eventos da triagem (candidatos_materiais.csv), li o documento de homologação de cada um (baixados_ipe_q1_5, textos em
saida/textos_ipe_q1_5). Em 6 eventos o documento é o ato de homologação do mesmo aumento, e a quantidade da linha é a de depois
do ato, antes da data do ato. A classificação dos 45 está em ATAS_CLASSIFICACAO abaixo; as frases de cada ata são conferidas.

Para cada evento provado, todas as linhas das duas tabelas (mensal e dezembro_formacao) com fim de mês anterior à data do ato
(variante 'ato') ou à entrega do documento à CVM (variante 'entrega') e quantidade que já conta o aumento. Proposta de erro
provado só onde as duas variantes concordam; antes = me_documental; depois = (q - ações do aumento, da ata) × preço da linha
(me_documental / q; as 6 companhias só têm ON). Camada conferencia_q1_20261211. Sem tocar em data/live.
Uso: q1_5c_atas.py."""
import hashlib, json, re, sys
from datetime import date
from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
c = pl.col
B = Path('C:/motor_execucoes/pendencias_quantidade_20261211'); S = B / 'saida' / 'q1_5'; T = B / 'saida' / 'textos_ipe_q1_5'
D = B / 'baixados_ipe_q1_5'; M = B / 'motor_q1m'; CAMADA = 'conferencia_q1_20261211'
sys.path.insert(0, str(M))
import marketdata  # noqa: E402
assert Path(marketdata.__file__).resolve().is_relative_to(M.resolve())
from marketdata.live import capitalizacao as cap  # noqa: E402
TAB = {'v15_3': 'C:/motor_execucoes/trava_provas_20261210/privado_p4/data/research/ff3_capitalizacao_v15_3_20261027/capitalizacao_documental_contemporanea.parquet',
       'v2_24_bruta': 'C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho Fama 3 Fatores/ff3_v2_24/variantes/contemporanea/dados/capitalizacao_documental.parquet'}
idx = {str(r['protocolo']): r for r in pl.read_csv(D / 'indice.csv', infer_schema_length=0).iter_rows(named=True)}
ipe = pl.read_csv(S / 'ipe_aumento_homologacao.csv', infer_schema_length=0)
def texto(p): return re.sub(r'\s+', ' ', (T / f'{p}.txt').read_text('utf-8'))
def entrega(cid, p):
    e = ipe.filter((c('company_id') == cid) & c('link').str.contains(f'numProtocolo={p}&'))['entrega'].unique().to_list()
    assert len(e) == 1, (cid, p, e); return e[0]

# Os 6 eventos provados: protocolo IPE, data do ato (da própria ata), ações emitidas no aumento homologado, quantidade antes do ato.
PROVADOS = [
    {'company_id': 'BR_CVM_019305', 'nome': 'Biomm', 'protocolo': '568141', 'ato': '2017-06-12', 'acoes_aumento': 4481455, 'antes_do_ato': 30827321,
     'frases': ['REALIZADA EM 12 DE JUNHO DE 2017', 'dividido em 30.827.321', 'dividido em 35.308.776', '23 de março de 2017'],
     'resumo': 'ata do CA de 12/06/2017 homologa o aumento privado aprovado pelo CA em 23/03/2017: 4.481.455 ON, o capital passa de 30.827.321 a 35.308.776 ON'},
    {'company_id': 'BR_CVM_019623', 'nome': 'Diagnósticos da América', 'protocolo': '731706', 'ato': '2020-01-23', 'acoes_aumento': 165759713, 'antes_do_ato': None,
     'frases': ['Realizada no dia 23 de janeiro de 2020', 'homologação parcial do aumento de capital da Companhia aprovado em Assembleia Geral Extraordinária realizada em 22 de novembro de 2019', 'emissão de 165.759.713', 'dividido em 480.813.758'],
     'resumo': 'ata do CA de 23/01/2020 homologa parcialmente o aumento aprovado na AGE de 22/11/2019: 165.759.713 ON, o capital passa a 480.813.758 ON'},
    {'company_id': 'BR_CVM_020354', 'nome': 'Vanguarda Agro (2012)', 'protocolo': '364069', 'ato': '2013-01-21', 'acoes_aumento': 1166666667, 'antes_do_ato': None,
     'frases': ['Reunião do Conselho de Administração realizada na data de hoje, foi aprovada a homologação do aumento de capital', 'emissão de 1.166.666.667', 'dividido em 3.486.812.005', 'São Paulo, 21 de janeiro de 2013'],
     'resumo': 'comunicado de 21/01/2013: o CA homologou na mesma data o aumento privado de 1.166.666.667 ON; o capital passa a 3.486.812.005 ON'},
    {'company_id': 'BR_CVM_020354', 'nome': 'Vanguarda Agro (2014)', 'protocolo': '457804', 'ato': '2015-03-03', 'acoes_aumento': 150000000, 'antes_do_ato': 387423556,
     'frases': ['em reunião realizada em 3 de março de 2015', 'totalidade das 150.000.000 ações', 'assembleia geral extraordinária realizada em 28 de novembro de 2014', 'dividido em 387.423.556', 'dividido em 537.423.556'],
     'resumo': 'comunicado: o CA, em 03/03/2015, homologou o aumento de 150.000.000 ON aprovado na AGE de 28/11/2014; o capital passa de 387.423.556 a 537.423.556 ON'},
    {'company_id': 'BR_CVM_020478', 'nome': 'PDG Realty', 'protocolo': '476070', 'ato': '2015-06-30', 'acoes_aumento': 1136363636, 'antes_do_ato': None,
     'frases': ['foi realizada, nesta data, Reunião do Conselho de Administração da Companhia que aprovou a homologação do Aumento de Capital, com a emissão de 1.136.363.636 novas ações', 'dividido em 2.459.627.859', 'São Paulo, 30 junho de 2015'],
     'resumo': 'aviso de 30/06/2015: o CA homologou na mesma data o aumento de 1.136.363.636 ON aprovado na AGE de 15/04/2015; o capital passa a 2.459.627.859 ON'},
    {'company_id': 'BR_CVM_021342', 'nome': 'OSX Brasil', 'protocolo': '391162', 'ato': '2013-07-24', 'acoes_aumento': 6055008, 'antes_do_ato': 306508560,
     'frases': ['REALIZADA EM 24 DE JULHO DE 2013', 'aprovado em Reunião do Conselho de Administração realizada em 22 de maio de 2013', 'dividido em 306.508.560', 'representado por 312.563.568'],
     'resumo': 'ata do CA de 24/07/2013 homologa o aumento aprovado pelo CA em 22/05/2013: 6.055.008 ON, o capital passa de 306.508.560 a 312.563.568 ON'},
]
# Os outros 39 eventos: por que não há prova (o documento do índice não é o ato desse aumento, ou a linha tem a quantidade de antes).
ATAS_CLASSIFICACAO = {
    '386173': 'não é o ato: o CA de 24/06/2013 só convoca a AGE de 16/07/2013 para homologar',
    '999622': 'aviso de homologação parcial; a quantidade da linha (868.279) não é nem a de antes nem a de depois do aviso',
    '774139': 'aviso de rateio de sobras; o texto não traz a quantidade de antes nem a de depois',
    '463362': 'comunicado de esclarecimento, sem homologação no texto',
    '478043': 'ata de 16/07/2015 homologa outro aumento (75.000.000 ON de 14/05/2015); a linha tem menos que o antes desse ato',
    '605456': 'ata de 28/03/2018 homologa o aumento da AGE de 11/09/2017; a quantidade da linha não é nem a de antes nem a de depois',
    '837352': 'homologa outro aumento (CA de 18/12/2020), não o de 14/07/2020',
    '557135': 'homologação parcial de 23/12/2016; a quantidade da linha não aparece no texto',
    '361488': 'edital/convocação com outro valor de aumento (R$ 11,6 mi)',
    '682517': 'AGO/E de 26/04/2019 ratifica o aumento de 22/11/2018; a quantidade da linha não aparece no texto',
    '546504': 'ata de 30/01/2017; a quantidade da linha não aparece no texto',
    '776849': 'proposta da administração, não o ato',
    '903602': 'homologa outro aumento (27.892.638 ON de 23/09/2021)',
    '1173713': 'a quantidade da linha não aparece no texto',
    '364724': 'homologa os 150.000.000 ON de 16/11/2012; a linha (269.131.360) tem menos que o antes do ato (276.756.464)',
    '514054': 'sumário de AGO/E; o texto não traz quantidades',
    '926251': 'homologa conversões de 15/12/2021; a linha tem a quantidade de antes desse ato',
    '407423': 'aviso de homologação parcial e retratação; a quantidade da linha não aparece no texto',
    '359473': 'ata de 05/12/2012; o texto não traz quantidades',
    '430554': 'homologação parcial de 26/06/2014; a quantidade da linha não aparece no texto',
    '853767': 'a linha tem a quantidade de antes do ato (97.028.764)',
    '364638': 'edital; a homologação de que fala é a de saída de conselheiros',
    '376499': 'homologa a oferta de abril de 2013, não o aumento de 26/04/2012',
    '358931': 'homologa a oferta de 28/11/2012, não o aumento de 19/09/2012; o texto não traz quantidades',
    '657880': 'homologa o aumento da AGE de 15/10/2018; a quantidade da linha não aparece no texto',
    '436071': 'homologa o aumento da AGE de 05/06/2014, não o de 01/10/2013',
    '962358': 'homologa o aumento do CA de 22/12/2021, não o de 10/06/2021',
    '379654': 'a linha tem a quantidade de antes do ato (293.712.408)',
    '568802': 'homologação parcial de 19/06/2017; o texto não traz quantidades',
    '724508': 'homologa a oferta restrita de 05/12/2019; a linha tem a quantidade de antes desse ato (238.080.470)',
    '342073': 'o texto não fala de homologação',
    '656927': 'homologa a oferta de 13/12/2018, não o aumento de 09/03/2018',
    '1116009': 'homologa a oferta de 22/06/2023; a linha tem a quantidade de antes desse ato (277.247.309)',
    '772635': 'homologa o aumento do CA de 07/05/2020, não o de 13/11/2019',
    '871407': 'homologa a oferta de 26/05/2021; a quantidade da linha não aparece no texto',
    '1019565': 'aviso de homologação total de 04/10/2022; a quantidade da linha não aparece no texto',
    '1042213': 'homologação parcial de 16/12/2022; a quantidade da linha não aparece no texto',
}
for e in PROVADOS:
    t = texto(e['protocolo'])
    for f in e['frases']: assert f in t, (e['protocolo'], f)
    e['entrega'] = entrega(e['company_id'], e['protocolo'])
    e['sha256'] = idx[e['protocolo']]['sha256']
    assert hashlib.sha256((D / idx[e['protocolo']]['arquivo']).read_bytes()).hexdigest() == e['sha256']
cand = pl.read_csv(S / 'candidatos_materiais.csv', infer_schema_length=0)
prots = {re.search(r'numProtocolo=(\d+)', l).group(1) for l in cand['homologacao_link']}
assert prots == set(ATAS_CLASSIFICACAO) | {e['protocolo'] for e in PROVADOS}, prots ^ (set(ATAS_CLASSIFICACAO) | {e['protocolo'] for e in PROVADOS})

# Deliberação de cada aumento (da própria ata) e quantidade de antes do ato (da ata; onde a ata só dá o depois, depois - ações emitidas).
DELIB = {'568141': '2017-03-23', '731706': '2019-11-22', '364069': '2012-11-23', '457804': '2014-11-28', '476070': '2015-04-15', '391162': '2013-05-22'}
DEPOIS = {'731706': 480813758, '364069': 3486812005, '476070': 2459627859}
assert '15 de abril de 2015' in texto('476070') and '23 de novembro de 2012' in texto('364069')
for e in PROVADOS:
    e['deliberacao'] = DELIB[e['protocolo']]
    if e['antes_do_ato'] is None: e['antes_do_ato'] = DEPOIS[e['protocolo']] - e['acoes_aumento']
def fim_mes(am):
    y, m = int(am[:4]), int(am[5:7]); return date.fromordinal(date(y + m // 12, m % 12 + 1, 1).toordinal() - 1).isoformat()
mestre, mestre_dez = cap.ler_erro_provado(M / 'data/live/capitalizacao'), cap.ler_erro_provado_dezembro(M / 'data/live/capitalizacao')
ja_reg = {(r['company_id'], r['ano_mes'], 'mensal') for r in mestre.iter_rows(named=True)} | {(r['company_id'], r['ano_mes'], 'dezembro_formacao') for r in mestre_dez.iter_rows(named=True)}
linhas, antes_da_deliberacao = [], []
for n, p in TAB.items():
    t = pl.read_parquet(p, columns=['company_id', 'ano_mes', 'finalidade', 'q_ON', 'q_PN_total', 'me_documental'])
    for e in PROVADOS:
        k = (t.filter((c('company_id') == e['company_id']) & c('finalidade').is_in(['mensal', 'dezembro_formacao']))
              .with_columns(q=c('q_ON').fill_null(0) + c('q_PN_total').fill_null(0)))
        for r in k.iter_rows(named=True):
            fm = fim_mes(r['ano_mes'])
            conta = r['q'] > e['antes_do_ato'] + 0.5 * e['acoes_aumento'] and r['q'] < e['antes_do_ato'] + 1.5 * e['acoes_aumento']
            if not conta or fm >= e['entrega']: continue
            base = {'tabela': n, 'evento': e['nome'], 'protocolo': e['protocolo'], **{x: r[x] for x in ('company_id', 'ano_mes', 'finalidade', 'q_ON', 'q_PN_total', 'q', 'me_documental')},
                    'fim_mes': fm, 'deliberacao': e['deliberacao'], 'ato': e['ato'], 'entrega': e['entrega'], 'antes_do_ato': fm < e['ato'], 'antes_da_entrega': fm < e['entrega'],
                    'ja_no_registro': (r['company_id'], r['ano_mes'], r['finalidade']) in ja_reg}
            (linhas if fm >= e['deliberacao'] else antes_da_deliberacao).append(base)
L = pl.DataFrame(linhas).sort('evento', 'finalidade', 'ano_mes', 'tabela'); L.write_csv(S / 'regra_a_linhas_provadas.csv')
A = pl.DataFrame(antes_da_deliberacao).sort('evento', 'finalidade', 'ano_mes', 'tabela'); A.write_csv(S / 'regra_a_conta_antes_da_deliberacao.csv')
print(L.select('tabela', 'evento', 'ano_mes', 'finalidade', 'q', 'antes_do_ato', 'antes_da_entrega', 'ja_no_registro').to_pandas().to_string())
print('antes da deliberação (outro erro, sem proposta):'); print(A.select('tabela', 'evento', 'ano_mes', 'finalidade', 'q').to_pandas().to_string())

# Propostas: só as linhas em que as duas variantes de data concordam e que não estão no registro.
ev = {e['protocolo']: e for e in PROVADOS}
prop = {'mensal': [], 'dezembro_formacao': []}
for (cid, am, fin), g in L.filter(c('antes_do_ato') & c('antes_da_entrega') & ~c('ja_no_registro')).group_by('company_id', 'ano_mes', 'finalidade', maintain_order=True):
    assert g.height == 2 and set(g['tabela']) == set(TAB), (cid, am, fin, g)
    assert (g['q_PN_total'].fill_null(0) == 0).all(), g
    a = g.filter(c('tabela') == 'v2_24_bruta').row(0, named=True); b = g.filter(c('tabela') == 'v15_3').row(0, named=True)
    assert abs(a['me_documental'] / b['me_documental'] - 1) < cap.TOL and a['q'] == b['q'], (a, b)
    e = ev[a['protocolo']]; preco = a['me_documental'] / a['q']; q_certa = a['q'] - e['acoes_aumento']; depois = q_certa * preco
    mot = (f"quantidade_antes_da_homologacao (conferência Q1, regra A do pesquisador de 11/12/2026: toda ação emitida conta, paga ou não, desde a homologação): "
           f"a linha de {a['fim_mes']} já conta as {e['acoes_aumento']:,} ON do aumento aprovado em {e['deliberacao']}, que só foi homologado em {e['ato']} "
           f"(IPE {e['protocolo']}, entregue em {e['entrega']}: {e['resumo']}). Quantidade certa: {a['q']:,.0f} - {e['acoes_aumento']:,} = {q_certa:,.0f} ON, "
           f"ao mesmo preço da linha ({preco:.6g}). As duas datas (a do ato e a da entrega) dão o mesmo resultado. Variação {depois / a['me_documental'] - 1:+.4%}.").replace(',', '.')
    doc = f"IPE {e['protocolo']} (RAD, entregue {e['entrega']}), {idx[e['protocolo']]['arquivo']} em C:/motor_execucoes/pendencias_quantidade_20261211/baixados_ipe_q1_5"
    prop[fin].append({'company_id': cid, 'ano_mes': am, 'antes': repr(a['me_documental']), 'depois': repr(depois), 'documento': doc, 'sha256': e['sha256'], 'motivo': mot, 'camada': CAMADA})
pm, pd_ = pl.DataFrame(prop['mensal']), pl.DataFrame(prop['dezembro_formacao'])
for x in (pm, pd_): cap.validar_erro_provado(x)
pm.write_csv(S / 'erro_provado_regra_a_proposto.csv'); pd_.write_csv(S / 'erro_provado_dezembro_regra_a_proposto.csv')
so_uma = L.filter(c('antes_do_ato') != c('antes_da_entrega'))
so_uma.write_csv(S / 'regra_a_depende_da_data.csv')
json.dump({'eventos_lidos': len(ATAS_CLASSIFICACAO) + len(PROVADOS), 'eventos_provados': len(PROVADOS), 'linhas_provadas_por_tabela': L.group_by('tabela').len().sort('tabela').rows(),
           'propostas': [pm.height, pd_.height], 'depende_da_data': so_uma.height, 'ja_no_registro': L.filter(c('ja_no_registro')).height,
           'conta_antes_da_deliberacao': A.height, 'sem_prova_por_documento': ATAS_CLASSIFICACAO},
          open(S / 'regra_a_atas.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(pm.select('company_id', 'ano_mes', 'antes', 'depois').rows(), pd_.select('company_id', 'ano_mes', 'antes', 'depois').rows(), 'depende da data:', so_uma.height)
