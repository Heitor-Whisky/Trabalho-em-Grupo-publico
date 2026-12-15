"""E5d: linhas do registro (erro_provado.csv, camada conferencia_e5d_20261214) para dois casos lidos, com a fórmula da T2 (t2_2_propostas.py):
depois = antes + soma(preço x (tesouraria da tabela - verdadeira)), preço me_classe/q_classe (sem quantidade, p_classe; sem ele, preco_mais_liquida),
só onde a linha reconcilia (q = emitidas - tesouraria e me_documental = soma dos me_classe) e as duas tabelas da T1 (v15.3 e 2.24 bruta) concordam;
mês já no registro: o antes é o último depois da cadeia (a linha nova encadeia; o leitor aceita uma linha por companhia, mês e camada).

1. Wetzel 011991 PN, documentos de 2020-2021: a PN em tesouraria também está mil vezes maior (217 PN no item 15.1 dos FRE RAD 95205 e 105335);
   verdadeira = tesouraria/1000. A ON já está no registro (conferencia_t2_20261211): a linha nova encadeia sobre ela.
2. Os 6 documentos certos com posição superada (E5c): a tesouraria verdadeira da linha é a posição de data mais recente entre os documentos
   entregues até a data a da linha, no número que o documento declara (regra da T2). Posições: composição dos ITR/DFP (data = dt_refer), movimentação
   da tesouraria dos FRE nos dados abertos (data = fim do exercício) e nos pacotes do RAD (data_posicao). Lista mês a mês a posição usada.
Saídas em <pasta>/data. Roda com python -I (lê zips baixados). Uso: python -I e5d_linhas.py <pasta> <cache_leitores.pkl>"""
import csv, hashlib, io, json, math, pickle, re, shutil, subprocess, sys, zipfile
from pathlib import Path
CODIGO = Path('C:/motor_execucoes/wt_e5d_codigo')
sys.path.insert(0, str(CODIGO))
import marketdata  # noqa: E402
assert Path(marketdata.__file__).resolve().is_relative_to(CODIGO.resolve()), marketdata.__file__
HEAD = subprocess.run(['git', '-C', str(CODIGO), 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()
assert HEAD.startswith('145c3c9'), HEAD
import polars as pl  # noqa: E402
from marketdata.live import capitalizacao as cap  # noqa: E402
c = pl.col
csv.field_size_limit(10**9)
W = Path(sys.argv[1]); S = W / 'data'; S.mkdir(parents=True, exist_ok=True)
idx, cnpj_de, comp, bpp = pickle.load(open(sys.argv[2], 'rb'))
REG = CODIGO / 'versionado/live/capitalizacao'
CAMADA = 'conferencia_e5d_20261214'
TOL = 0.005  # igual_emitidas da regra tesouraria_prova_20261214: diferença relativa abaixo disso é a mesma quantidade
RAD = Path('C:/motor_execucoes/fre_versoes_rad_20261207')
FREZ = {y: Path(f'C:/motor_execucoes/fre_capital_20261207/fre_cia_aberta_{y}.zip') for y in range(2010, 2027)}
TAB = {'v15_3': Path('C:/motor_execucoes/trava_provas_20261210/privado_p4/data/research/ff3_capitalizacao_v15_3_20261027/capitalizacao_documental_contemporanea.parquet'),
       'v2_24_bruta': Path('C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho Fama 3 Fatores/ff3_v2_24/variantes/contemporanea/dados/capitalizacao_documental.parquet')}
CLASSES_ME = ('ON', 'PN', 'PNA', 'PNB', 'PNC', 'PND')
WETZEL = ('BR_CVM_011991', 'PN', ['94067', '96545', '98614', '101036', '104051', '107588', '109735'])
SEIS = [('BR_CVM_014460', '46459', 'ON'), ('BR_CVM_019100', '7683', 'ON'), ('BR_CVM_020044', '16266', 'ON'), ('BR_CVM_020044', '37266', 'ON'),
        ('BR_CVM_020044', '46279', 'ON'), ('BR_CVM_022454', '42113', 'ON')]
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


def f(x):
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else float(x)


def br(x):
    s = f'{x:,.0f}' if abs(x - round(x)) < 1e-9 else f'{x:,.3f}'
    return s.replace(',', '#').replace('.', ',').replace('#', '.')


def num(s):
    try:
        return float(str(s).replace(',', '.')) if s not in (None, '') else None
    except ValueError:
        return None


# --- registro do master e tabelas ------------------------------------------------------------------------------------------------------------
ep = cap.ler_erro_provado(REG)
ep_dez = cap.ler_erro_provado_dezembro(REG)
datas_master = cap.ler_erro_provado_datas(REG, ep, ep_dez)
_, conferidos = cap.ler_regras(REG)
tabs = {}
for n, p in TAB.items():
    nomes = pl.read_parquet_schema(p).names()
    cols = ['company_id', 'ano_mes', 'finalidade', 'a', 'me_documental', 'preco_mais_liquida'] + [
        f'{x}_{k}' for k in CLASSES_ME for x in ('q', 'p', 'me', 'emitidas', 'tes', 'tes_doc', 'doc', 'tes_ref') if f'{x}_{k}' in nomes]
    tabs[n] = pl.read_parquet(p, columns=cols).filter(c('finalidade') == 'mensal')
fim = {n: t['ano_mes'].max() for n, t in tabs.items()}

# --- posições datadas ------------------------------------------------------------------------------------------------------------------------
doc_de = {(i['cnpj'], i['tipo'], i['dt_refer'], i['versao']): (d, i['dt_receb'][:10]) for d, i in idx.items() if i['tipo'] != 'FRE'}
ZIP_DE = {d: i['zip'] for d, i in idx.items()}
cias = {WETZEL[0]} | {x[0] for x in SEIS}
cnpjs = {cnpj_de[int(x[-6:])]: x for x in cias}
fre_da = []  # movimentação da tesouraria nos FRE dos dados abertos
for y, zp in FREZ.items():
    z = zipfile.ZipFile(zp)
    nome = f'fre_cia_aberta_valor_mobiliario_tesouraria_movimentacao_{y}.csv'
    if nome not in z.namelist():
        continue
    with z.open(nome) as fh:
        for r in csv.DictReader(io.TextIOWrapper(fh, encoding='latin1'), delimiter=';'):
            if r['CNPJ_Companhia'] in cnpjs and r['Valor_Mobiliario'].startswith('A') and r['ID_Documento'] in idx:
                k = 'ON' if r['Especie_Acao'].lower().startswith('ord') else 'PN' if r['Especie_Acao'].lower().startswith('pref') else None
                if k:
                    fre_da.append({'cnpj': r['CNPJ_Companhia'], 'classe': k, 'fonte': 'fre_dados_abertos', 'documento': r['ID_Documento'],
                                   'versao': r['Versao'], 'data': r['Data_Fim_Exercicio_Social'][:10], 'entregue': idx[r['ID_Documento']]['dt_receb'][:10],
                                   'quantidade': num(r['Quantidade_Final']), 'sha256': sha(zp), 'arquivo': zp.name})
TAG = re.compile(r'<(CodigoValorMobiliario|CodigoEspecieAcao|DataFimExercicioSocial|QuantidadeFisicaSaldoFinal)>([^<]*)<')
rad_mov, rad_ent = [], {}
cvs = {int(x[-6:]) for x in cias}
for r in csv.DictReader(open(RAD / 'trechos.csv', encoding='utf-8', newline='')):
    rad_ent[r['id_rad']] = (r['data_entrega_lista'][:10], r['zip_sha256'], r['versao_lista'])
    if r['tipo_doc'] != 'FRE' or r['conferencia'] != 'ok':
        continue
    nomes = json.loads(r['trechos_sha256'] or '{}')
    cds = {int(k[:6]) for k in nomes if re.match(r'^\d{18}\.', k)}
    if len(cds) != 1 or not (cds & cvs):
        continue
    (cv,) = cds
    for nome in nomes:
        if 'MovimentacaoValoresMobiliariosMantidosTesouraria' not in nome:
            continue
        txt = (RAD / 'trechos' / r['id_rad'] / nome).read_text('utf8', errors='replace')
        for bloco in re.split(r'<MovimentacaoValoresMobiliariosMantidosTesouraria\w*>', txt)[1:]:
            v = dict(TAG.findall(bloco))
            if v.get('CodigoValorMobiliario') != '1' or v.get('CodigoEspecieAcao') not in ('1', '2'):
                continue
            rad_mov.append({'cv': cv, 'classe': 'ON' if v['CodigoEspecieAcao'] == '1' else 'PN', 'fonte': 'fre_rad', 'documento': f"RAD {r['id_rad']}",
                            'versao': r['versao_lista'], 'data': (v.get('DataFimExercicioSocial') or '')[:10], 'entregue': r['data_entrega_lista'][:10],
                            'quantidade': num(v.get('QuantidadeFisicaSaldoFinal')), 'sha256': r['zip_sha256'], 'arquivo': f"{r['id_rad']}.zip"})


def posicoes(cid, k):
    cnpj = cnpj_de[int(cid[-6:])]
    out = []
    for x in comp.get(cnpj, []):
        d = doc_de.get((cnpj, x['tipo'], x['dt_refer'], x['versao']))
        if d and x.get(f'{k}_tes') is not None:
            out.append({'fonte': 'composicao', 'documento': f"{x['tipo']} {d[0]}", 'versao': x['versao'], 'data': x['dt_refer'], 'entregue': d[1],
                        'quantidade': x[f'{k}_tes'], 'sha256': sha(ZIP_DE[d[0]]), 'arquivo': Path(ZIP_DE[d[0]]).name})
    out += [{kk: v for kk, v in o.items() if kk != 'cnpj' and kk != 'classe'} | {'documento': f"FRE {o['documento']}"} for o in fre_da
            if o['cnpj'] == cnpj and o['classe'] == k and o['quantidade'] is not None]
    out += [{kk: v for kk, v in o.items() if kk not in ('cv', 'classe')} for o in rad_mov if o['cv'] == int(cid[-6:]) and o['classe'] == k
            and o['quantidade'] is not None and o['data']]
    return out


# a posição que a própria tabela lê de cada documento (ITR/DFP antes de 2020 não têm composição nos dados abertos): (documento, tesouraria, tes_ref),
# só de documento sem linha de tesouraria no erro provado do master (o número lido não foi corrigido) e com uma só leitura nas duas tabelas
TES_EP = set(ep.filter(c('motivo').str.to_lowercase().str.contains('tesouraria')).select('company_id', 'ano_mes').iter_rows())
LIDAS = {}
for n, t in tabs.items():
    for k in ('ON', 'PN'):
        x = t.select('company_id', 'ano_mes', pl.coalesce(c(f'tes_doc_{k}').cast(pl.String), c(f'doc_{k}').cast(pl.String)).alias('d'),
                     c(f'tes_{k}').cast(pl.Float64).alias('q'), c(f'tes_ref_{k}').cast(pl.String).alias('r')).filter(c('company_id').is_in(list(cias)) & c('d').is_not_null() & c('q').is_not_null())
        for cid, mes, d, q, r in x.iter_rows():
            LIDAS.setdefault((cid, k, d), {'q': set(), 'r': set(), 'corrigido': False})
            LIDAS[(cid, k, d)]['q'].add(q)
            if r:
                LIDAS[(cid, k, d)]['r'].add(r[:10])
            if (cid, mes) in TES_EP:
                LIDAS[(cid, k, d)]['corrigido'] = True


def posicoes_tabela(cid, k):
    out = []
    for (c0, k0, d), v in LIDAS.items():
        if c0 != cid or k0 != k or d not in idx or v['corrigido'] or len(v['q']) != 1:
            continue
        i = idx[d]
        data = (sorted(v['r'])[-1] if i['tipo'] == 'FRE' and v['r'] else i['dt_refer'])[:10]
        if i['tipo'] == 'FRE' and not v['r']:
            continue
        out.append({'fonte': 'tabela_le_o_documento', 'documento': f"{i['tipo']} {d}", 'versao': i['versao'], 'data': data, 'entregue': i['dt_receb'][:10],
                    'quantidade': next(iter(v['q'])), 'sha256': sha(i['zip']), 'arquivo': Path(i['zip']).name})
    return out


def vigente(cid, k, a):
    """A posição de data mais recente entre as entregues até a (desempate: a entrega mais recente); com as outras da mesma data e entrega."""
    ps = [p for p in posicoes(cid, k) + posicoes_tabela(cid, k) if p['entregue'] <= a]
    if not ps:
        return None, []
    top = max((p['data'], p['entregue']) for p in ps)
    iguais = [p for p in ps if (p['data'], p['entregue']) == top]
    return iguais[0], iguais


# --- linhas a corrigir: (cid, mes) -> por tabela {classe: (verdadeira, nota, citados)} -----------------------------------------------------------
alvo = {n: {} for n in TAB}
mes_a_mes = []
for n, t in tabs.items():
    for cid, k, docs in [WETZEL]:
        lin = t.filter((c('company_id') == cid) & pl.coalesce(c(f'tes_doc_{k}').cast(pl.String), c(f'doc_{k}').cast(pl.String)).is_in(docs))
        for r in lin.iter_rows(named=True):
            tes = f(r[f'tes_{k}'])
            d = str(r[f'tes_doc_{k}'] or r[f'doc_{k}'])
            cit = [('doc', d), ('rad', '95205'), ('rad', '105335')]
            nota = (f'{k}: tesouraria {br(tes)} para {br(tes / 1000)} (escala trocada, a mesma prova da ON: FRE 2020 v1 (RAD 95205, entregue em '
                    f'{rad_ent["95205"][0]}) e FRE 2021 v1 (RAD 105335, entregue em {rad_ent["105335"][0]}), item 15.1, linha AcoesTesouraria: 107 ON e 217 PN, '
                    f'e a posição acionária fecha 686.001 ON e 1.372.002 PN só com essas quantidades; o formulário do documento {d} declara {br(tes / 1000)} '
                    f'numa composição em mil)')
            alvo[n].setdefault((cid, r['ano_mes']), {})[k] = (tes / 1000, nota, cit, 'wetzel_pn')
    for cid, d, k in SEIS:
        lin = t.filter((c('company_id') == cid) & (pl.coalesce(c(f'tes_doc_{k}').cast(pl.String), c(f'doc_{k}').cast(pl.String)) == d))
        for r in lin.iter_rows(named=True):
            tes, a = f(r[f'tes_{k}']), str(r['a'])[:10]
            p, iguais = vigente(cid, k, a)
            qs = sorted({x['quantidade'] for x in iguais})
            reg = {'tabela': n, 'company_id': cid, 'documento_tabela': d, 'classe': k, 'ano_mes': r['ano_mes'], 'a': a, 'tesouraria_tabela': tes,
                   'posicao_fonte': p and p['fonte'], 'posicao_documento': p and p['documento'], 'posicao_versao': p and p['versao'],
                   'posicao_data': p and p['data'], 'posicao_entregue': p and p['entregue'], 'posicao_quantidade': p and p['quantidade'],
                   'outras_na_mesma_data': len(iguais) - 1, 'quantidades_na_mesma_data': json.dumps(qs)}
            if p is None:
                reg['situacao'] = 'sem_posicao_ate_a'
            elif len(qs) > 1 and (max(qs) - min(qs)) > TOL * max(abs(max(qs)), 1.0):
                reg['situacao'] = 'posicoes_divergentes_na_mesma_data'
            elif abs(p['quantidade'] - tes) <= TOL * max(abs(tes), 1.0):
                reg['situacao'] = 'tabela_igual_a_posicao_vigente'
            else:
                reg['situacao'] = 'corrigir'
                nota = (f"{k}: tesouraria {br(tes)} para {br(p['quantidade'])}, a posição de {p['data']} do {p['documento']} v{p['versao']} "
                        f"(entregue em {p['entregue']}), a de data mais recente entre os documentos entregues até a data {a} da linha (regra da T2; "
                        f"o documento {d} da tabela traz a posição anterior)")
                alvo[n].setdefault((cid, r['ano_mes']), {})[k] = (p['quantidade'], nota, [('doc', d), ('pos', p)], 'posicao_superada')
            mes_a_mes.append(reg)
pl.DataFrame(mes_a_mes, infer_schema_length=None).sort('company_id', 'documento_tabela', 'ano_mes', 'tabela').write_csv(S / 'posicoes_mes_a_mes.csv')


def citado(x):
    """(texto, sha256, entrega) de um documento citado."""
    tipo, v = x
    if tipo == 'doc':
        i = idx[v]
        return (f"{i['tipo']} {v} v{i['versao']} ref {i['dt_refer']} (entregue em {i['dt_receb'][:10]}; {Path(i['zip']).name})", sha(i['zip']), i['dt_receb'][:10])
    if tipo == 'rad':
        e, s, ver = rad_ent[v]
        return (f'FRE RAD {v} v{ver} (entregue em {e}; pacote {v}.zip)', s, e)
    return (f"{v['documento']} v{v['versao']} posição {v['data']} (entregue em {v['entregue']}; {v['arquivo']})", v['sha256'], v['entregue'])


# --- cálculo por linha (como na T2) -------------------------------------------------------------------------------------------------------------
calc = {}
for n, t in tabs.items():
    for (cid, mes), ks in alvo[n].items():
        lin = t.filter((c('company_id') == cid) & (c('ano_mes') == mes)).row(0, named=True)
        me = f(lin['me_documental'])
        soma = sum(f(lin.get(f'me_{k}')) or 0.0 for k in CLASSES_ME)
        x = {'me': me, 'delta': 0.0, 'nota': [], 'cit': [], 'ok': True, 'fora': [], 'casos': set(), 'a': str(lin['a'])[:10], 'fora_do_valor': []}
        if me is None:
            x['ok'] = False; x['fora'].append('me_documental NA')
        elif abs(soma - me) > 1e-6 * abs(me) + 0.01:
            x['ok'] = False; x['fora'].append(f'me_documental {me} != soma dos me_classe {soma}')
        for k, (v, nota, cit, caso) in sorted(ks.items()):
            x['casos'].add(caso)
            q, e, tes, mek = f(lin.get(f'q_{k}')), f(lin.get(f'emitidas_{k}')), f(lin.get(f'tes_{k}')), f(lin.get(f'me_{k}'))
            if q == 0 and None not in (e, tes) and e - tes > 0.5 and not mek:
                x['fora_do_valor'].append(f'{k}: q = 0 na linha (classe fora do valor de mercado; emitidas {e}, tesouraria {tes}, me_{k} {mek}): a correção não muda o valor')
                continue
            if None in (q, e, tes) or abs(q - (e - tes)) > 0.5:
                x['ok'] = False; x['fora'].append(f'{k}: q {q} != emitidas {e} - tesouraria {tes}'); continue
            if q > 0:
                if mek is None:
                    x['ok'] = False; x['fora'].append(f'{k}: sem me_{k}'); continue
                preco, origem = mek / q, f'me_{k}/q_{k}'
            else:
                pk, pml = f(lin.get(f'p_{k}')), f(lin.get('preco_mais_liquida'))
                outras = sum(f(lin.get(f'q_{j}')) or 0.0 for j in CLASSES_ME if j != k)
                if pk is not None:
                    preco, origem = pk, f'p_{k}'
                elif pml is not None and outras == 0:
                    preco, origem = pml, 'preco_mais_liquida'
                else:
                    x['ok'] = False; x['fora'].append(f'{k}: q = 0 e sem preço'); continue
            x['delta'] += preco * (tes - v)
            x['nota'].append(f'{nota}; preço R$ {preco:.6g} ({origem})')
            x['cit'] += cit
        calc.setdefault((cid, mes), {})[n] = x

ordem = {k: i for i, k in enumerate(cap.CAMADAS_ORDEM)}
cadeia = {}
for i, r in enumerate(ep.iter_rows(named=True)):
    cadeia.setdefault((r['company_id'], r['ano_mes']), []).append((ordem.get(r['camada'], len(ordem)), i, r))
rows, datas_rows, fora = [], [], []
for (cid, mes), por in sorted(calc.items()):
    a, b = por.get('v15_3'), por.get('v2_24_bruta')
    casos = '+'.join(sorted(set().union(*[x['casos'] for x in por.values()])))
    ruins = {n: x['fora'] for n, x in por.items() if not x['ok']}
    if not ruins and not any(x['nota'] for x in por.values()):
        fora.append({'company_id': cid, 'ano_mes': mes, 'caso': casos, 'motivo': 'sem_efeito_no_valor: ' + json.dumps({n: x['fora_do_valor'] for n, x in por.items()},
                                                                                                                         ensure_ascii=False)}); continue
    if ruins:
        fora.append({'company_id': cid, 'ano_mes': mes, 'caso': casos, 'motivo': 'nao_reconcilia: ' + json.dumps(ruins, ensure_ascii=False)}); continue
    if a is None or b is None:
        falta = 'v15_3' if a is None else 'v2_24_bruta'
        if mes <= fim[falta]:
            fora.append({'company_id': cid, 'ano_mes': mes, 'caso': casos, 'motivo': f'so_numa_tabela: o mês existe na {falta} sem a mesma correção'}); continue
        x = a or b
    else:
        if not math.isclose(a['me'], b['me'], rel_tol=1e-9) or not math.isclose(a['delta'], b['delta'], rel_tol=1e-9, abs_tol=1e-6):
            fora.append({'company_id': cid, 'ano_mes': mes, 'caso': casos, 'motivo': f'tabelas_diferem: antes {a["me"]} / {b["me"]}, variação {a["delta"]} / {b["delta"]}'})
            continue
        x = a
    antes = x['me']
    cad = sorted(cadeia.get((cid, mes), []), key=lambda z: z[:2])
    if cad:
        if any(z[2]['camada'] == CAMADA for z in cad):
            fora.append({'company_id': cid, 'ano_mes': mes, 'caso': casos, 'motivo': 'mes_ja_tem_a_camada_e5d'}); continue
        ult = cad[-1][2]['depois']
        if ult is None or ult == '':
            fora.append({'company_id': cid, 'ano_mes': mes, 'caso': casos, 'motivo': 'mes_ja_NA_no_registro'}); continue
        if not math.isclose(float(cad[0][2]['antes']), antes, rel_tol=1e-9):
            fora.append({'company_id': cid, 'ano_mes': mes, 'caso': casos, 'motivo': 'cadeia_do_master_nao_parte_da_tabela'}); continue
        antes = float(ult)
    depois = antes + x['delta']
    cits = [citado((t, json.loads(v) if t == 'pos' else v)) for t, v in dict.fromkeys((t, v if t != 'pos' else json.dumps(v, sort_keys=True)) for t, v in x['cit'])]
    documento = ' || '.join(dict.fromkeys(z[0] for z in cits))
    shas = ' | '.join(dict.fromkeys(z[1] for z in cits))
    var = f'{100 * x["delta"] / antes:+.4f}%' if antes else 'antes zero'
    motivo = ('tesouraria (conferência E5d, 14/12/2026): ' + ' || '.join(x['nota'])
              + f'. depois = antes + preço x (tesouraria da tabela - verdadeira); variação {var}'
              + ('; mês já no registro: o antes é o último depois da cadeia (' + '+'.join(z[2]['camada'] for z in cad) + ')' if cad else '')
              + ('' if a and b else f"; só a {'v15_3' if a else 'v2_24_bruta'} tem o mês"))
    rows.append({'company_id': cid, 'ano_mes': mes, 'antes': repr(antes), 'depois': repr(round(depois, 2)), 'documento': documento, 'sha256': shas,
                 'motivo': motivo, 'camada': CAMADA, '_caso': casos, '_a': x['a'], '_encadeia': '+'.join(z[2]['camada'] for z in cad)})
    ent = sorted(z[2] for z in cits)
    datas_rows.append({'arquivo': cap.ERRO_PROVADO, 'company_id': cid, 'ano_mes': mes, 'camada': CAMADA, 'data_prova': ent[-1], 'documentos_datados': str(len(ent)),
                       'ids_sem_data': '', 'sha_linha': cap.sha_linha_erro_provado(documento, shas, motivo)})
pm_t = pl.DataFrame(rows, schema={**{k: pl.String for k in cap.ERRO_PROVADO_COLUNAS}, '_caso': pl.String, '_a': pl.String, '_encadeia': pl.String})
pm = pm_t.select(cap.ERRO_PROVADO_COLUNAS)
pm.write_csv(S / 'erro_provado_proposto_e5d.csv')
pm_t.select('company_id', 'ano_mes', '_caso', '_a', '_encadeia', 'antes', 'depois').write_csv(S / 'erro_provado_proposto_e5d_resumo.csv')
dt = pl.DataFrame(datas_rows, schema={k: pl.String for k in cap.ERRO_PROVADO_DATAS_COLUNAS})
dt.write_csv(S / 'erro_provado_datas_proposto_e5d.csv')
pl.DataFrame(fora, schema={'company_id': pl.String, 'ano_mes': pl.String, 'caso': pl.String, 'motivo': pl.String}).write_csv(S / 'linhas_sem_proposta_e5d.csv')

# --- validação com os leitores do pacote, numa cópia do registro somado --------------------------------------------------------------------------
copia = S / 'regras_somadas'
if copia.exists():
    shutil.rmtree(copia)
shutil.copytree(REG, copia)
pl.concat([ep.cast(pl.String), pm]).write_csv(copia / cap.ERRO_PROVADO)
pl.concat([datas_master, dt]).write_csv(copia / cap.ERRO_PROVADO_DATAS)
val = {'codigo': HEAD[:8], 'linhas_propostas': pm.height, 'por_caso': dict(pm_t.group_by('_caso').len().iter_rows()),
       'encadeadas': pm_t.filter(c('_encadeia') != '').height, 'sem_proposta': len(fora),
       'data_prova_depois_do_mes': dt.join(pm_t.select('company_id', 'ano_mes', '_a'), on=['company_id', 'ano_mes']).filter(c('data_prova') > c('_a')).height}
e2 = cap.ler_erro_provado(copia)
d2 = cap.ler_erro_provado_datas(copia, e2, cap.ler_erro_provado_dezembro(copia))
_, c2 = cap.ler_regras(copia)
val['leitores'] = {'erro_provado': e2.height, 'master': ep.height, 'datas': d2.height}
for n, p in TAB.items():
    t = pl.read_parquet(p)
    fx0, ja0, dv0, fu0 = cap.erro_provado_base_inteira(t, ep)
    fx1, ja1, dv1, fu1 = cap.erro_provado_base_inteira(t, e2)
    nossas = fx1.join(pm.select('company_id', 'ano_mes'), on=['company_id', 'ano_mes'], how='semi')
    val[f'base_inteira_{n}'] = {'fix_master': fx0.height, 'fix_somado': fx1.height, 'fix_das_propostas': nossas.height,
                                'divergentes_master': dv0.height, 'divergentes_somado': dv1.height}
    try:
        cap.conferir_tesouraria_escala(t, e2, c2)
        val[f'trava_tesouraria_{n}'] = 'nao_para'
    except cap.TesourariaEscalaSuspeita as ex:
        val[f'trava_tesouraria_{n}'] = f'para: {ex.lista.height} linhas'
    del t
json.dump(val, open(S / 'validacao_e5d.json', 'w', encoding='utf8'), ensure_ascii=False, indent=1)
print(json.dumps(val, ensure_ascii=False, indent=1))
