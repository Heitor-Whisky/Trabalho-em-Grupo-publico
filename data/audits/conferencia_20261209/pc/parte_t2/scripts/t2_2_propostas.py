"""T2 passo 2: vereditos da leitura no RAD, propostas (fora de data/live), validação e efeito, com o master público atual (2d18583, que contém o PR 62).

Vereditos (leitura dos pacotes do RAD em rad/, texto em rad_txt/, trechos em saida/leitura/; ver LEIA_ME):
- certa: a quantidade em tesouraria da tabela é a do documento (Eletrobras PN, Petrobras 1T24 PN, Contax DFP 2014 PN, OranjeBTC PN A).
  Vão para tesouraria_conferida_proposta_t2.json.
- escala_trocada: a tabela traz a tesouraria 1000 vezes maior (CEG 016616, Wetzel 011991): a verdadeira é tesouraria/1000.
- posicao: a tesouraria da tabela é uma posição que outro documento já entregue tinha superado ou que nunca existiu (008753, 011312, 021393).
  Regra única: a tesouraria verdadeira da linha é a posição de data mais recente entre os documentos entregues até a data a da linha (inclusive),
  no número e na unidade que o próprio documento declara.
- erro contrário (escala_trocada_contraria e 025070): a tabela traz a tesouraria menor que a do documento; a verdadeira é a que a nota do próprio
  documento declara.
Proposta de erro_provado (camada conferencia_t2_20261211): depois = antes + soma nas classes corrigidas de preço x (tesouraria da tabela - verdadeira),
com o preço que o FF3 usou na classe (me_classe / q_classe; sem quantidade, p_classe e, sem ele, preco_mais_liquida, como o FF3 faz na 021393).
Só onde a linha reconcilia (q = emitidas - tesouraria, me_documental = soma dos me_classe). Classe com q = 0 e emitidas > tesouraria está fora do valor
de mercado da linha: não muda nada (contada à parte). Mês já no registro do master: o antes é o último depois da cadeia."""
import csv, hashlib, io, json, math, os, shutil, sys, zipfile
from datetime import date
from pathlib import Path
B = Path('C:/motor_execucoes/conferencia_t2_20261211'); M = B / 'codigo'; S = B / 'saida'
sys.path.insert(0, str(M))
import marketdata  # noqa: E402
assert Path(marketdata.__file__).resolve().is_relative_to(M.resolve()), marketdata.__file__
import polars as pl  # noqa: E402
from marketdata.live import capitalizacao as cap  # noqa: E402
c = pl.col
REG = M / 'data/live/capitalizacao'
CAMADA = 'conferencia_t2_20261211'
TAB = {'v15_3': Path('C:/motor_execucoes/trava_provas_20261210/privado_p4/data/research/ff3_capitalizacao_v15_3_20261027/capitalizacao_documental_contemporanea.parquet'),
       'v2_24_bruta': Path('C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho Fama 3 Fatores/ff3_v2_24/variantes/contemporanea/dados/capitalizacao_documental.parquet')}
REL = Path('C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/live/rodada4_base')
TP = Path('C:/motor_execucoes/trava_provas_20261210/baixados')
SAF = Path('C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/raw/safras/20261207')
FC = Path('C:/motor_execucoes/fre_capital_20261207')
CLASSES_ME = ('ON', 'PN', 'PNA', 'PNB', 'PNC', 'PND')

# --- índice da CVM: data de entrega e de referência de cada documento -----------------------------------------------------------------------
ZIPS = {}
for y in range(2010, 2027):
    for t in ('itr', 'dfp'):
        ZIPS[(t, y)] = TP / f'{t}/{t}_cia_aberta_{y}.zip' if y <= 2019 else SAF / f'{t}/{t}_cia_aberta_{y}.zip'
    ZIPS[('fre', y)] = FC / f'fre_cia_aberta_{y}.zip'
_SHA = {}


def sha(p):
    p = Path(p)
    if p not in _SHA:
        h = hashlib.sha256()
        with open(p, 'rb') as f:
            for b in iter(lambda: f.read(1 << 20), b''):
                h.update(b)
        _SHA[p] = h.hexdigest()
    return _SHA[p]


IDX = {}
for (t, y), zp in ZIPS.items():
    if not zp.is_file():
        continue
    z = zipfile.ZipFile(zp)
    with z.open(f'{t}_cia_aberta_{y}.csv') as f:
        for r in csv.DictReader(io.TextIOWrapper(f, encoding='latin1'), delimiter=';'):
            IDX[r['ID_DOC']] = {'tipo': t.upper(), 'dt_refer': r['DT_REFER'], 'versao': r['VERSAO'], 'dt_receb': r['DT_RECEB'], 'cd_cvm': r['CD_CVM'],
                                'indice': f'{zp.name} sha256 {sha(zp)}'}
RAD = {r['id_rad']: r for r in csv.DictReader(open(B / 'rad/indice.csv', encoding='utf-8'))}


def doc_txt(i):
    x = IDX.get(i, {}); r = RAD.get(i)
    base = f"{x.get('tipo', '?')} {i} v{x.get('versao', '?')} ref {x.get('dt_refer', '?')} entregue {x.get('dt_receb', '?')}"
    return base + (f" (pacote RAD {i}.zip, sha256 {r['sha256']})" if r else '')


def shas_de(ids):
    return [RAD[i]['sha256'] for i in ids if i in RAD]


# --- vereditos -------------------------------------------------------------------------------------------------------------------------------
ELETRO = ['129797', '131880', '134729', '136783', '140307', '141372', '142618', '145424', '147690', '150691', '152697', '160191', '161996']
CEG = ['98527', '102427', '104414', '107979', '110090', '111920', '115093', '119710', '121849', '123872', '126621', '130232', '132492', '134556', '137494',
       '140864', '142800', '145237', '147639', '151218', '153264', '155814', '157500', '160771', '162677']
WETZEL = ['94067', '96545', '98614', '101036', '104051', '107588', '109735']
ORANJE = ['155642', '157669', '160730', '162510']
CERTA = {('BR_CVM_002437', d): ('PN', 'Eletrobras/AXIA: a composição do próprio documento (em mil) traz a PN em tesouraria de 4 mil (1T23) a 15.799 mil (2T26); '
                                'a nota de ações em tesouraria soma PNA 4.361 + PNB da recompra (7.032.800 em 30/06/2023; 7.237.000 em 30/06/2025; '
                                'PN 15.798.876 em 30/06/2026; 8.343.244 em 30/09/2026), na mesma grandeza; na linha a PN tem q = 0 (fora do valor de mercado)',
                                ['129797', '145424', '150691', '160191', '161996']) for d in ELETRO}
CERTA[('BR_CVM_009512', '137205')] = ('PN', 'Petrobras ITR 1T24, nota 26.1: 135.209.269 ações em tesouraria, 222.760 ON e 134.986.509 PN (recompra de até 157,8 '
                                      'milhões de PN aprovada em 03/08/2023; 30.849.600 PN recompradas no 1T24); na linha a PN tem q = 0', ['137205'])
CERTA[('BR_CVM_019100', '44808')] = ('PN', 'Contax DFP 2014: nota 25.2, 1.358.300 ações em tesouraria a custo médio de R$ 17,15 (R$ 23,3 milhões, o saldo '
                                     '"Ações em Tesouraria (23,3)" do balanço); cada unit CTAX11 é 1 ON + 4 PN (nota 25), logo 1.358.300 ON e 4 x 1.358.300 = '
                                     '5.433.200 PN, a composição do próprio documento em unidades', ['44808'])
for d in ORANJE:
    CERTA[('BR_CVM_027910', d)] = ('PN', 'OranjeBTC: nota de ações em tesouraria do próprio documento, cerca de 13,7 milhões de PN A em 31/12/2025 e 13.705.000 '
                                   'em 31/03/2026; após o cancelamento de 04/09/2026, 10.701.500 PN A em tesouraria (ITR 3T26, nota 15.3)', ['155642', '157669', '162510'])
ESCALA = {}
for d in CEG:
    ESCALA[('BR_CVM_016616', d, 'ON')] = ('CEG: o relatório da administração das DFP 2021 a 2025 dá as ações em tesouraria como 0,0047% do capital de '
                                          '259.637.732 ON (= 12.206 ações), sem alteração no quadro acionário em 2021, 2023 e 2024; na DFP 2020 "Outros (e ações em '
                                          'tesouraria)" somam 0,18% (no máximo 467 mil ações); o denominador do lucro por ação é o capital inteiro (259.638 mil); '
                                          'o formulário do documento declara 12.206 numa composição em mil', ['102427', '111920', '123872', '134556', '145237', '155814'])
for d in WETZEL:
    for k in ('ON', 'PN'):
        ESCALA[('BR_CVM_011991', d, k)] = ('Wetzel: FRE 2020 v1 (RAD 95205) e FRE 2021 v1 (RAD 105335), item 15.1, linha AcoesTesouraria: 107 ON e 217 PN '
                                           '(0,016%), e a soma da posição acionária fecha 686.001 ON e 1.372.002 PN só com essas quantidades (CWS Participações '
                                           'sozinha tem 666.955 ON, então 107 mil ON em tesouraria é impossível); o balanço não tem conta de ações em tesouraria; '
                                           'o formulário do documento declara 107 e 217 numa composição em mil', ['95205', '105335'])
# posições datadas (entregue, data da posição, quantidade, documento), no número e unidade que o documento declara
# posições datadas: (documento, quantidade na data de referência do documento, no número e unidade que o documento declara); entrega e data vêm do índice
POS_Q = {('BR_CVM_008753', 'PN'): [('8318', 500), ('7855', 1100), ('10840', 1800), ('12241', 3400), ('14837', 4120), ('17461', 4120)],
         ('BR_CVM_011312', 'ON'): [('82968', 148282004), ('81560', 32030000), ('83346', 32030000), ('84733', 32030599), ('86745', 31000)]}
POS_REF = {'8318': '2010-12-31', '82968': '2017-12-31', '84733': '2018-12-31'}  # FRE: a data da posição de tesouraria (não a do formulário)
POS = {k: [(IDX[i]['dt_receb'], POS_REF.get(i, IDX[i]['dt_refer']), q, i) for i, q in v] for k, v in POS_Q.items()}
CELG = ['11539', '11929', '15041', '18774', '19277', '21557', '23969', '26849', '29406', '31631', '31634', '32850', '35769', '37860', '40526', '42391', '45516',
        '47423', '50102', '51937', '56414', '58088', '59019', '60970', '63680', '65630', '66980', '66989', '68030', '70020', '72744', '73334', '74658', '75970',
        '77369', '77371', '79187', '81764', '82337', '83609', '83934', '86559', '89498', '91957', '92423']
POS[('BR_CVM_021393', 'ON')] = [(IDX[i]['dt_receb'], IDX[i]['dt_refer'], 0, i) for i in CELG if i in IDX and i in RAD]
POS_DOCS = {('BR_CVM_008753', '7355'), ('BR_CVM_011312', '82968'), ('BR_CVM_021393', '16548'), ('BR_CVM_021393', '21435'), ('BR_CVM_021393', '31876')}
POS_TXT = {'BR_CVM_008753': 'Metisa: o FRE 7355 (2010 v2) traz a posição de 31/12/2009 (235.517 PN); o FRE 8318 (2011 v1, entregue em 19/05/2011) dá 500 PN em '
                            '31/12/2010 depois do cancelamento de 2010, e o ITR 1T11 7855 (entregue em 13/05/2011), 1.100 PN em 31/03/2011',
           'BR_CVM_011312': 'Oi: o FRE 82968 (2018 v28) traz a posição de 31/12/2017 (148.282.004 ON); em 2018 foram alienadas 116.251.405 ON (FRE 84733, '
                            'item 19), e a DFP 2018 (81560, entregue em 26/03/2019) e o ITR 1T19 (83346) dão 32.030 mil ON em tesouraria',
           'BR_CVM_021393': 'Celgpar: os FRE 16548, 21435 e 31876 trazem em tesouraria (31/12/2010) a quantidade total de ações (32.774.246, final de 32.780.366 '
                            'menos 6.120), não uma posição de tesouraria; todos os ITR/DFP de 2011 a 2019 (RAD) e de 2020 (dados abertos) dão tesouraria zero'}
CONTRARIO = {('BR_CVM_019909', '86211', 'ON'): (29604000, 'BR Malls ITR 2T19, nota de patrimônio: 29.604.000 ações ordinárias em tesouraria (R$ 303.256 mil); '
                                                'a composição do formulário declara 29.604 numa composição em mil'),
             ('BR_CVM_020044', '136781', 'ON'): (543535, 'CSU ITR 1T24, nota 21: 543.535 ações em tesouraria em 31/03/2024 e 31/12/2023; o formulário em mil traz 544'),
             ('BR_CVM_025070', '109790', 'ON'): (400000, 'Plano & Plano ITR 3T21, nota de ações em tesouraria: saldo de 400 (mil ações) a custo médio de R$ 3,79, '
                                                 'valor R$ 1.527 mil; o formulário em unidades traz 1.527, que é o valor em R$ mil e não a quantidade (não é escala: '
                                                 'quantidade = 400 mil, arredondada pelo próprio documento)'),
             ('BR_CVM_019100', '16456', 'ON'): (352000, 'Contax ITR 1T12, nota 23 (quadro em milhares de ações): 352 mil ON em tesouraria; o formulário em unidades '
                                                'traz 352 (o FRE 2012 dá 351.796 em 31/12/2011)'),
             ('BR_CVM_019100', '34778', 'ON'): (352011, 'Contax DFP 2013, composição acionária: tesouraria 352.011 ON e 1.408.044 PN; o formulário em unidades traz 352 e 1.408'),
             ('BR_CVM_019100', '34778', 'PN'): (1408044, 'Contax DFP 2013, composição acionária: tesouraria 352.011 ON e 1.408.044 PN; o formulário em unidades traz 352 e 1.408')}
NAO_CONTRARIO = {('BR_CVM_002437', '125782', 'PN'): 'Eletrobras ITR 1T23: a nota de ações em tesouraria dá 4.361 PNA (e nenhuma PNB); a tabela traz 4.000, '
                                                     'a composição em mil (4); está certa: o veredito escala_trocada_contraria da T1 cai'}


def dia(s):
    return date.fromisoformat(str(s)[:10])


def verdadeira_pos(cid, k, a):
    ent = [p for p in POS[(cid, k)] if dia(p[0]) <= a]
    if not ent:
        return None
    return max(ent, key=lambda p: (p[1], p[0]))


def f(x):
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else float(x)


# --- entrada --------------------------------------------------------------------------------------------------------------------------------
listas = {n: pl.read_csv(S / f'lista_{n}.csv', infer_schema_length=0) for n in TAB}
cols = None
tabs = {}
for n, p in TAB.items():
    nomes = pl.read_parquet_schema(p).names()
    keep = ['company_id', 'ano_mes', 'finalidade', 'a', 'me_documental', 'preco_mais_liquida', 'q_PN_total'] + [
        f'{x}_{k}' for k in CLASSES_ME for x in ('q', 'p', 'me', 'emitidas', 'tes', 'tes_doc', 'doc', 'estimada') if f'{x}_{k}' in nomes]
    tabs[n] = pl.read_parquet(p, columns=keep).filter(c('finalidade') == 'mensal')
fim = {n: t['ano_mes'].max() for n, t in tabs.items()}

# --- (5) linhas da trava cuja classe suspeita tem q = 0 na linha ------------------------------------------------------------------------------
q0 = {}
for n in TAB:
    pend = listas[n].filter(c('pendente') == 'true')
    t = tabs[n]
    rows = []
    for r in pend.iter_rows(named=True):
        k = r['classe']
        lin = t.filter((c('company_id') == r['company_id']) & (c('ano_mes') == r['ano_mes']))
        q = lin[f'q_{k}'][0] if lin.height and f'q_{k}' in lin.columns else None
        e = lin[f'emitidas_{k}'][0] if lin.height else None
        tt = lin[f'tes_{k}'][0] if lin.height else None
        rows.append({'company_id': r['company_id'], 'ano_mes': r['ano_mes'], 'classe': k, 'documento': r['documento'], 'q': q, 'emitidas': e, 'tesouraria': tt})
    d = pl.DataFrame(rows, schema={'company_id': pl.String, 'ano_mes': pl.String, 'classe': pl.String, 'documento': pl.String, 'q': pl.Float64,
                                   'emitidas': pl.Float64, 'tesouraria': pl.Float64})
    d = d.with_columns(((c('q') == 0) & ((c('emitidas') - c('tesouraria')).abs() > 0.5)).alias('classe_fora_do_valor'),
                       ((c('q') == 0) & ((c('emitidas') - c('tesouraria')).abs() <= 0.5)).alias('q_zero_porque_tesouraria_igual_emitidas'))
    d.write_csv(S / f'trava_q_zero_{n}.csv')
    q0[n] = {'linhas_trava': d.height, 'q_zero': d.filter(c('q') == 0).height, 'classe_fora_do_valor': d['classe_fora_do_valor'].sum(),
             'q_zero_tesouraria_igual_emitidas': d['q_zero_porque_tesouraria_igual_emitidas'].sum(),
             'por_companhia_fora_do_valor': dict(d.filter(c('classe_fora_do_valor')).group_by('company_id').len().sort('company_id').iter_rows())}
print('q=0:', json.dumps(q0, ensure_ascii=False))

# --- tesouraria_conferida -------------------------------------------------------------------------------------------------------------------
docs_lista = {}
for n in TAB:
    for r in listas[n].filter(c('pendente') == 'true').select('company_id', 'documento', 'classe').unique().iter_rows(named=True):
        docs_lista.setdefault((r['company_id'], r['documento']), set()).add(r['classe'])
conf = []
for (cid, d), ks in sorted(docs_lista.items()):
    v = CERTA.get((cid, d))
    if v is None:
        continue
    assert ks == {v[0]}, (cid, d, ks)
    conf.append({'company_id': cid, 'documento': d,
                 'motivo': f'tesouraria conferida (conferência T2, 12/12/2026, leitura no RAD): classe {v[0]} certa como está. {v[1]}. Documentos lidos: '
                           + '; '.join(doc_txt(i) for i in dict.fromkeys([d] + v[2])) + '. sha256: ' + ' | '.join(dict.fromkeys(shas_de([d] + v[2])))})
json.dump({'id': CAMADA, 'data': '2026-12-12', 'nota': 'Proposta da conferência T2 para conferidos.json, lista tesouraria_conferida; fora de data/live.',
           cap.TESOURARIA_CONFERIDA: conf}, open(S / 'tesouraria_conferida_proposta_t2.json', 'w', encoding='utf8'), ensure_ascii=False, indent=1)

# --- linhas a corrigir: (cid, mes) -> {classe: (tes_verdadeira, motivo, ids)} por tabela ------------------------------------------------------
alvo = {n: {} for n in TAB}
for n in TAB:
    t = tabs[n]
    pend = listas[n].filter(c('pendente') == 'true')
    for r in pend.iter_rows(named=True):
        cid, d, k, mes = r['company_id'], r['documento'], r['classe'], r['ano_mes']
        lin = t.filter((c('company_id') == cid) & (c('ano_mes') == mes)).row(0, named=True)
        tes = f(lin[f'tes_{k}'])
        if (cid, d, k) in ESCALA:
            txt, ids = ESCALA[(cid, d, k)]
            alvo[n].setdefault((cid, mes), {})[k] = (tes / 1000, 'escala_trocada', f'{k}: tesouraria {tes:,.0f} para {tes / 1000:,.0f} ({txt})', [d] + ids)
        elif (cid, d) in POS_DOCS:
            p = verdadeira_pos(cid, k, lin['a'])
            if p is None:
                alvo[n].setdefault((cid, mes), {})[k] = (None, 'sem_documento_ate_a', '', [d])
                continue
            alvo[n].setdefault((cid, mes), {})[k] = (float(p[2]), 'posicao', f'{k}: tesouraria {tes:,.0f} para {p[2]:,.0f}, a posição de {p[1]} do '
                                                     f'{IDX.get(p[3], {}).get("tipo", "?")} {p[3]} (entregue em {p[0]}, até a data {lin["a"]} da linha) '
                                                     f'({POS_TXT[cid]})', [d, p[3]])
    for (cid, d, k), (v, txt) in CONTRARIO.items():
        for lin in t.filter((c('company_id') == cid) & (c(f'tes_doc_{k}').cast(pl.String) == d)).iter_rows(named=True):
            tes = f(lin[f'tes_{k}'])
            alvo[n].setdefault((cid, lin['ano_mes']), {})[k] = (float(v), 'erro_contrario', f'{k}: tesouraria {tes:,.0f} para {v:,.0f} ({txt})', [d])

# --- cálculo por linha ------------------------------------------------------------------------------------------------------------------------
calc = {}
for n in TAB:
    t = tabs[n]
    for (cid, mes), ks in alvo[n].items():
        lin = t.filter((c('company_id') == cid) & (c('ano_mes') == mes)).row(0, named=True)
        me = f(lin['me_documental'])
        soma = sum(f(lin.get(f'me_{k}')) or 0.0 for k in CLASSES_ME)
        x = {'me': me, 'delta': 0.0, 'nota': [], 'ids': [], 'tipos': set(), 'ok': True, 'motivo_fora': [], 'fora_do_valor': []}
        if me is None:
            x['ok'] = False; x['motivo_fora'].append('me_documental NA')
        elif abs(soma - me) > 1e-6 * abs(me) + 0.01:
            x['ok'] = False; x['motivo_fora'].append(f'me_documental {me} != soma dos me_classe {soma}')
        for k, (v, tipo, nota, ids) in sorted(ks.items()):
            x['tipos'].add(tipo)
            if v is None:
                x['ok'] = False; x['motivo_fora'].append(f'{k}: {tipo}'); continue
            q, e, tes, mek = f(lin.get(f'q_{k}')), f(lin.get(f'emitidas_{k}')), f(lin.get(f'tes_{k}')), f(lin.get(f'me_{k}'))
            if q == 0 and None not in (e, tes) and e - tes > 0.5 and not mek:
                x['nota'].append(f'{nota}; a classe {k} tem q = 0 na linha (fora do valor de mercado): a correção não muda o valor')
                x['ids'] += ids
                x['fora_do_valor'].append(k)
                continue
            if None in (q, e, tes) or abs(q - (e - tes)) > 0.5:
                x['ok'] = False; x['motivo_fora'].append(f'{k}: q {q} != emitidas {e} - tesouraria {tes}'); continue
            if q > 0:
                if mek is None:
                    x['ok'] = False; x['motivo_fora'].append(f'{k}: sem me_{k}'); continue
                preco, origem = mek / q, f'me_{k}/q_{k}'
            else:
                pk, pml = f(lin.get(f'p_{k}')), f(lin.get('preco_mais_liquida'))
                outras = sum(f(lin.get(f'q_{j}')) or 0.0 for j in CLASSES_ME if j != k)
                if pk is not None:
                    preco, origem = pk, f'p_{k}'
                elif pml is not None and outras == 0:
                    preco, origem = pml, 'preco_mais_liquida (única classe com quantidade; regra do FF3 conferida nas linhas da própria companhia)'
                else:
                    x['ok'] = False; x['motivo_fora'].append(f'{k}: q = 0 e sem preço'); continue
            x['delta'] += preco * (tes - v)
            x['nota'].append(f'{nota}; preço R$ {preco:.6g} ({origem})')
            x['ids'] += ids
        calc.setdefault((cid, mes), {})[n] = x

# --- propostas nas duas tabelas ------------------------------------------------------------------------------------------------------------
mestre = cap.ler_erro_provado(REG)
ordem = {x: i for i, x in enumerate(cap.CAMADAS_ORDEM)}
cadeia = {}
for i, r in enumerate(mestre.iter_rows(named=True)):
    cadeia.setdefault((r['company_id'], r['ano_mes']), []).append((ordem.get(r['camada'], len(ordem)), i, r))
rows, fora = [], []
for (cid, mes), por in sorted(calc.items()):
    a, b = por.get('v15_3'), por.get('v2_24_bruta')
    ruins = {n: x['motivo_fora'] for n, x in por.items() if not x['ok']}
    if ruins:
        fora.append({'company_id': cid, 'ano_mes': mes, 'motivo': json.dumps(ruins, ensure_ascii=False)}); continue
    if a is None or b is None:
        falta = 'v15_3' if a is None else 'v2_24_bruta'
        if mes <= fim[falta]:
            fora.append({'company_id': cid, 'ano_mes': mes, 'motivo': f'so_numa_tabela: o mês existe na {falta} sem a mesma correção'}); continue
        x = a or b
    else:
        if not math.isclose(a['me'], b['me'], rel_tol=1e-9) or not math.isclose(a['delta'], b['delta'], rel_tol=1e-9, abs_tol=1e-6):
            fora.append({'company_id': cid, 'ano_mes': mes, 'motivo': f'tabelas_diferem: antes {a["me"]} / {b["me"]}, variação {a["delta"]} / {b["delta"]}'})
            continue
        x = a
    antes = x['me']
    cad = sorted(cadeia.get((cid, mes), []), key=lambda z: z[:2])
    if cad:
        ult = cad[-1][2]['depois']
        if ult is None or ult == '':
            fora.append({'company_id': cid, 'ano_mes': mes, 'motivo': 'mes_ja_NA_no_registro'}); continue
        if not math.isclose(float(cad[0][2]['antes']), antes, rel_tol=1e-9):
            fora.append({'company_id': cid, 'ano_mes': mes, 'motivo': 'cadeia_do_master_nao_parte_da_tabela'}); continue
        antes = float(ult)
    depois = antes + x['delta']
    ids = list(dict.fromkeys(x['ids']))
    var = f'{100 * x["delta"] / antes:+.4f}%' if antes else 'antes zero'
    rows.append({'company_id': cid, 'ano_mes': mes, 'antes': repr(antes), 'depois': repr(round(depois, 2)),
                 'documento': ' || '.join(doc_txt(i) for i in ids), 'sha256': ' | '.join(dict.fromkeys(shas_de(ids))),
                 'motivo': 'tesouraria (conferência T2, leitura no RAD): ' + ' || '.join(x['nota'])
                           + f'. depois = antes + preço x (tesouraria da tabela - verdadeira); variação {var}'
                           + ('; mês já no registro do master: o antes é o último depois da cadeia' if cad else '')
                           + ('' if a and b else f'; só a {"v15_3" if a else "v2_24_bruta"} tem o mês (na outra é futuro)'),
                 'camada': CAMADA, '_tipos': '+'.join(sorted(x['tipos']))})
pm_t = pl.DataFrame(rows, schema={**{k: pl.String for k in cap.ERRO_PROVADO_COLUNAS}, '_tipos': pl.String})
pm = pm_t.select(cap.ERRO_PROVADO_COLUNAS)
pm.write_csv(S / 'erro_provado_proposto_t2.csv')
pm_t.select('company_id', 'ano_mes', 'antes', 'depois', '_tipos').write_csv(S / 'erro_provado_proposto_t2_tipos.csv')
pl.DataFrame(fora, schema={'company_id': pl.String, 'ano_mes': pl.String, 'motivo': pl.String}).write_csv(S / 'linhas_sem_proposta_t2.csv')
resumo = pm_t.group_by(c('company_id'), c('_tipos')).agg(pl.len().alias('linhas'), c('ano_mes').min().alias('de'), c('ano_mes').max().alias('ate')).sort('company_id')
resumo.write_csv(S / 'resumo_propostas_t2.csv')
print('conferidas', len(conf), 'linhas propostas', pm.height, 'fora', len(fora))
print(resumo)

# --- vereditos por documento (para o LEIA_ME) ------------------------------------------------------------------------------------------------
ver = []
for (cid, d), (k, txt, ids) in CERTA.items():
    ver.append((cid, d, k, 'certa', txt))
for (cid, d, k), (txt, ids) in ESCALA.items():
    ver.append((cid, d, k, 'escala_trocada', txt))
for cid, d in POS_DOCS:
    ver.append((cid, d, 'ON' if cid != 'BR_CVM_008753' else 'PN', 'outra_causa_posicao', POS_TXT[cid]))
for (cid, d, k), (v, txt) in CONTRARIO.items():
    ver.append((cid, d, k, 'erro_contrario', f'verdadeira {v}: {txt}'))
for (cid, d, k), txt in NAO_CONTRARIO.items():
    ver.append((cid, d, k, 'certa (T1 dizia erro contrário)', txt))
pl.DataFrame(ver, schema=['company_id', 'documento', 'classe', 'veredito', 'provas'], orient='row').sort('company_id', 'documento').write_csv(S / 'vereditos_t2.csv')

# --- validação e efeito -----------------------------------------------------------------------------------------------------------------------
val = {'codigo': 'master público 2d18583d', 'conferidas_propostas': len(conf), 'erro_provado_proposto': pm.height, 'q_zero': q0}
cap.validar_erro_provado(pm)
copia = S / 'regras_t2'
if copia.exists():
    shutil.rmtree(copia)
shutil.copytree(REG, copia)
pl.concat([mestre.cast(pl.String), pm]).write_csv(copia / cap.ERRO_PROVADO)
cj = json.loads((REG / 'conferidos.json').read_text('utf8'))
cj[cap.TESOURARIA_CONFERIDA] = cj.get(cap.TESOURARIA_CONFERIDA, []) + conf
(copia / 'conferidos.json').write_text(json.dumps(cj, ensure_ascii=False, indent=1), 'utf8')
ep2 = cap.ler_erro_provado(copia)
_, conf2 = cap.ler_regras(copia)
val['leitor_somado'] = {'linhas': ep2.height, 'master': mestre.height}
os.environ['MARKETDATA_ROOT'] = str(REL.parent.parent.parent)
efeito = {}
for n, p in TAB.items():
    t = pl.read_parquet(p)
    fx0, ja0, dv0, fu0 = cap.erro_provado_base_inteira(t, mestre)
    fx1, ja1, dv1, fu1 = cap.erro_provado_base_inteira(t, ep2)
    nossas = fx1.join(pm.select('company_id', 'ano_mes'), on=['company_id', 'ano_mes'], how='semi')
    e = {'registro': {'fix_master': fx0.height, 'fix_somado': fx1.height, 'fix_das_propostas': nossas.height, 'divergentes_master': dv0.height,
                      'divergentes_somado': dv1.height, 'divergentes_novas': dv1.join(dv0.select('company_id', 'ano_mes'), on=['company_id', 'ano_mes'], how='anti').height,
                      'futuro_das_propostas': fu1.join(pm.select('company_id', 'ano_mes'), on=['company_id', 'ano_mes'], how='semi').height}}
    dv1.write_csv(S / f'divergentes_registro_somado_{n}.csv')
    try:
        res = cap.conferir_tesouraria_escala(t, ep2, conf2)
        e['trava'] = {'para': False, 'resolvidas': cap._contagem_tesouraria(res)}
    except cap.TesourariaEscalaSuspeita as ex:
        ex.lista.write_csv(S / f'trava_restante_{n}.csv')
        e['trava'] = {'para': True, 'linhas': ex.lista.height, 'documentos': ex.lista.select('company_id', 'documento').unique().height,
                      'companhias': ex.lista['company_id'].n_unique()}
    del t
    saida = S / f'bi_{n}'
    if saida.exists():
        shutil.rmtree(saida)
    try:
        cap.executar_base_inteira(f't2_{n}', str(p), str(copia), str(saida), meses_cobertura=['2026-06'], fre_capital='C:/motor_execucoes/fre_capital_20261207',
                                  patrimonio=str(REL), raiz=M, cotahist=['C:/motor_execucoes/cotahist_20261208/cotahist_vista_2010_2026.parquet',
                                                                          str(M / 'data/research/cotahist_b3_2009_20261210/cotacoes.parquet')])
        e['base_inteira'] = {'completa': True}
    except SystemExit as ex:
        e['base_inteira'] = {'completa': False, 'parada': str(ex.code)[:2000]}
    efeito[n] = e
    print(n, json.dumps(e, ensure_ascii=False)[:1500])
val['efeito'] = efeito
json.dump(val, open(S / 'validacao_t2.json', 'w', encoding='utf8'), ensure_ascii=False, indent=1, default=str)
