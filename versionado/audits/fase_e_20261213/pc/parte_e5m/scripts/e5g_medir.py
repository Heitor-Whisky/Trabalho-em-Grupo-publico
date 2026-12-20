"""E5g (continua a E5f, só medição): a posição superada depois de dois ajustes. (1) Fatores de evento: cada posição datada é levada para a base
de ações da linha pelos eventos entre a data da posição e a data a (eventos_composicao.parquet da cadeia FF3 2.24, razão composta por data ex).
(2) Classe copiada: posição de composição com ON = PN na tesouraria e no capital, em companhia com uma classe só negociada na tabela, é descartada.
Também mede a regra da T2: a posição mais recente entregue até a, ajustada, troca a tesouraria se difere por mais do limite.
--- texto da E5f: posição de tesouraria superada na tabela inteira.

Para cada linha mensal e cada classe (ON, PN) com tesouraria > 0 ou com documento da tesouraria: referência = tes_ref_<k> se o documento da
tesouraria é FRE, senão o dt_refer do documento; posições datadas da mesma classe = composição dos ITR/DFP (dt_refer, entrega do índice) e
movimentação da tesouraria dos FRE do RAD (os leitores da E5c, aqui para todas as companhias); tesouraria_registro.posicao_superada(posicoes,
referencia, tes_<k>, a da linha, rule). Caso inverso: tesouraria 0 ou nula na linha (documento = tes_doc_<k>, senão doc_<k>) e posição posterior
> 0 entregue até a (verdadeira = 0, a mesma chamada).
Efeito no valor: preço x (tesouraria da tabela - posição superadora), preço da classe como na T2 (me_k/q_k; sem quantidade, p_k; sem ele,
preco_mais_liquida); classe com q = 0 e me_k vazio está fora do valor (efeito 0, contada). Não propõe linhas.
Uso: python e5g_medir.py <pasta> <cache_leitores.pkl (só o índice)> [tabela_2_25.parquet eventos_composicao_2_25.parquet]"""
import csv, io, json, math, pickle, re, subprocess, sys, time, zipfile
from pathlib import Path
CODIGO = Path('C:/motor_execucoes/wt_e5f_codigo')
EVENTOS = Path('C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho Fama 3 Fatores/ff3_v2_24/variantes/contemporanea/dados/eventos_composicao.parquet')
sys.path.insert(0, str(CODIGO))
import marketdata  # noqa: E402
assert Path(marketdata.__file__).resolve().is_relative_to(CODIGO.resolve()), marketdata.__file__
HEAD = subprocess.run(['git', '-C', str(CODIGO), 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip()
assert HEAD.startswith('330aabc'), HEAD
import polars as pl  # noqa: E402
from marketdata.live import capitalizacao as cap  # noqa: E402
from marketdata.live import tesouraria_prova as tp  # noqa: E402
from marketdata.live import tesouraria_registro as tr  # noqa: E402
c = pl.col
csv.field_size_limit(10**9)
T0 = time.time()
W = Path(sys.argv[1]); S = W / 'data'; S.mkdir(parents=True, exist_ok=True)
idx, cnpj_de, _, _ = pickle.load(open(sys.argv[2], 'rb'))
REGRA = tp.settings(CODIGO)
REG = CODIGO / 'versionado/live/capitalizacao'
TP = Path('C:/motor_execucoes/trava_provas_20261210/baixados')
SAF = Path('C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/raw/safras/20261207')
RAD = Path('C:/motor_execucoes/fre_versoes_rad_20261207')
TAB = {'v15_3': Path('C:/motor_execucoes/trava_provas_20261210/privado_p4/data/research/ff3_capitalizacao_v15_3_20261027/capitalizacao_documental_contemporanea.parquet'),
       'v2_24_bruta': Path('C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho Fama 3 Fatores/ff3_v2_24/variantes/contemporanea/dados/capitalizacao_documental.parquet')}
if len(sys.argv) > 3:
    TAB['v2_25'] = Path(sys.argv[3])
ZIPS = {('ITR', y): (TP / f'itr/itr_cia_aberta_{y}.zip' if y <= 2019 else SAF / f'itr/itr_cia_aberta_{y}.zip') for y in range(2011, 2027)}
ZIPS |= {('DFP', y): (TP / f'dfp/dfp_cia_aberta_{y}.zip' if y <= 2019 else SAF / f'dfp/dfp_cia_aberta_{y}.zip') for y in range(2010, 2027)}
KS = ('ON', 'PN')
CLASSES_ME = ('ON', 'PN', 'PNA', 'PNB', 'PNC', 'PND')


def num(s):
    try:
        return float(str(s).replace(',', '.')) if s not in (None, '') else None
    except ValueError:
        return None


def f(x):
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else float(x)


# --- posições: composição dos ITR/DFP (todas as companhias) e movimentação do RAD ---------------------------------------------------------
doc_de = {(i['cnpj'], i['tipo'], i['dt_refer'], i['versao']): (d, i['dt_receb'][:10]) for d, i in idx.items() if i['tipo'] != 'FRE'}
POS = {}
COMP_DOC = {}
n_comp = 0
ZIPS_COMP = {}
for (tipo, y), zp in ZIPS.items():
    if not zp.is_file():
        ZIPS_COMP[f'{tipo} {y}'] = 'sem_zip'
        continue
    z = zipfile.ZipFile(zp)
    nomes = [x for x in z.namelist() if x.lower().endswith(f'composicao_capital_{y}.csv')]
    ZIPS_COMP[f'{tipo} {y}'] = 'composicao' if len(nomes) == 1 else 'sem_composicao'
    if len(nomes) != 1:
        continue
    with z.open(nomes[0]) as fh:
        for r in csv.DictReader(io.TextIOWrapper(fh, encoding='latin1', newline=''), delimiter=';'):
            d = doc_de.get((r['CNPJ_CIA'], tipo, r['DT_REFER'], r['VERSAO']))
            if d is None:
                continue
            copia = (r['QT_ACAO_ORDIN_TESOURO'] == r['QT_ACAO_PREF_TESOURO'] and num(r['QT_ACAO_ORDIN_TESOURO'])
                     and r['QT_ACAO_ORDIN_CAP_INTEGR'] == r['QT_ACAO_PREF_CAP_INTEGR'])
            for k, col in (('ON', 'QT_ACAO_ORDIN_TESOURO'), ('PN', 'QT_ACAO_PREF_TESOURO')):
                q = num(r[col])
                if q is not None:
                    POS.setdefault((r['CNPJ_CIA'], k), []).append({'fonte': 'composicao', 'documento': f'{tipo} {d[0]} v{r["VERSAO"]}', 'data': r['DT_REFER'],
                                                                   'entregue': d[1], 'quantidade': q, 'copia_on_pn': bool(copia),
                                                                   'doc': d[0]})
                    COMP_DOC[(d[0], k)] = q
                    n_comp += 1
cnpj_cv = {v: k for k, v in cnpj_de.items()}
TAG = re.compile(r'<(CodigoValorMobiliario|CodigoEspecieAcao|DataFimExercicioSocial|QuantidadeFisicaSaldoFinal)>([^<]*)<')
n_rad = 0
for r in csv.DictReader(open(RAD / 'trechos.csv', encoding='utf-8', newline='')):
    if r['tipo_doc'] != 'FRE' or r['conferencia'] != 'ok':
        continue
    nomes = json.loads(r['trechos_sha256'] or '{}')
    cds = {int(k[:6]) for k in nomes if re.match(r'^\d{18}\.', k)}
    if len(cds) != 1:
        continue
    (cv,) = cds
    cnpj = cnpj_de.get(cv)
    if cnpj is None:
        continue
    for nome in nomes:
        if 'MovimentacaoValoresMobiliariosMantidosTesouraria' not in nome:
            continue
        txt = (RAD / 'trechos' / r['id_rad'] / nome).read_text('utf8', errors='replace')
        for bloco in re.split(r'<MovimentacaoValoresMobiliariosMantidosTesouraria\w*>', txt)[1:]:
            v = dict(TAG.findall(bloco))
            if v.get('CodigoValorMobiliario') != '1' or v.get('CodigoEspecieAcao') not in ('1', '2') or not v.get('DataFimExercicioSocial'):
                continue
            q = num(v.get('QuantidadeFisicaSaldoFinal'))
            if q is None:
                continue
            POS.setdefault((cnpj, 'ON' if v['CodigoEspecieAcao'] == '1' else 'PN'), []).append(
                {'fonte': 'movimentacao_rad', 'documento': f"FRE RAD {r['id_rad']} v{r['versao_lista']}", 'data': v['DataFimExercicioSocial'][:10],
                 'entregue': r['data_entrega_lista'][:10], 'quantidade': q})
            n_rad += 1
print('zips com composição:', sorted(k for k, v in ZIPS_COMP.items() if v == 'composicao'))
print('posições: composição', n_comp, 'RAD', n_rad, round(time.time() - T0), 's', flush=True)

# --- registro do master ---------------------------------------------------------------------------------------------------------------------
ep = cap.ler_erro_provado(REG)
_, conferidos = cap.ler_regras(REG)
TES_MES = set(ep.filter(c('motivo').str.to_lowercase().str.contains('tesouraria')).select('company_id', 'ano_mes').iter_rows())
CONF_DOC = {(x['company_id'], str(x['documento'])) for x in conferidos.get(cap.TESOURARIA_CONFERIDA, [])}


def preco(lin, k):
    q, mek, pk, pml = f(lin.get(f'q_{k}')), f(lin.get(f'me_{k}')), f(lin.get(f'p_{k}')), f(lin.get('preco_mais_liquida'))
    if q and q > 0 and mek is not None:
        return mek / q, f'me_{k}/q_{k}'
    if q == 0 and not mek:
        return None, 'fora_do_valor'
    if pk is not None:
        return pk, f'p_{k}'
    outras_q = sum(f(lin.get(f'q_{j}')) or 0.0 for j in CLASSES_ME if j != k)
    if pml is not None and outras_q == 0:
        return pml, 'preco_mais_liquida'
    return None, 'sem_preco'



# --- fatores de evento (cadeia FF3 2.24): razão composta por companhia, classe e data ex; PN usa a PN, ou PNA/PNB se a companhia não tem evento PN -------
EVENTOS_DE = {n: (Path(sys.argv[4]) if n == 'v2_25' else EVENTOS) for n in TAB}  # a 2.25 usa os eventos da própria cadeia; v15.3 e 2.24, os da 2.24
EV_DE = {}
for n, ep_ in EVENTOS_DE.items():
    if ep_ not in EV_DE:
        EV_DE[ep_] = {}
        for r in pl.read_parquet(ep_).iter_rows(named=True):
            EV_DE[ep_].setdefault((r['company_id'], r['classe']), []).append((str(r['data_ex'])[:10], float(r['razao_composta'])))
EV = {}


def eventos(cid, k):
    if k == 'ON':
        return EV.get((cid, 'ON'), [])
    return EV.get((cid, 'PN')) or EV.get((cid, 'PNA')) or EV.get((cid, 'PNB')) or []


def fator(cid, k, d0, d1):
    out = 1.0
    for dx, r in eventos(cid, k):
        if d0 < dx <= d1:
            out *= r
    return out


tol = REGRA['limite_posicao_superada']


def difere(q, v):
    return abs(q - v) > tol * max(abs(v), 1.0)


resumo, todas, consist, DIF = {}, [], {}, []
for n, p in TAB.items():
    EV = EV_DE[EVENTOS_DE[n]]
    nomes = pl.read_parquet_schema(p).names()
    cols = ['company_id', 'ano_mes', 'finalidade', 'a', 'me_documental', 'preco_mais_liquida'] + [
        f'{x}_{k}' for k in CLASSES_ME for x in ('tes', 'tes_doc', 'doc', 'tes_ref', 'q', 'p', 'me', 'emitidas') if f'{x}_{k}' in nomes]
    t = pl.read_parquet(p, columns=cols).filter(c('finalidade') == 'mensal')
    # classes negociadas por companhia: a classe tem cotação própria (p_k) em algum mês da tabela. q_k > 0 não serve: a própria cópia da
    # composição põe quantidade na classe que não existe (IMC, PN, 2026-08 na v15.3)
    neg = {}
    for k in CLASSES_ME:
        if f'p_{k}' in t.columns:
            for (cid,) in t.filter(c(f'p_{k}').is_not_null()).select('company_id').unique().iter_rows():
                neg.setdefault(cid, set()).add('ON' if k == 'ON' else 'PN')
    cont = {'linhas_mensais': t.height, 'classes_checadas': 0, 'classes_inverso_checadas': 0, 'posicoes_copia_on_pn_descartadas': 0}
    # escala da composição por documento: a composição dos dados abertos vem em milhares em parte das companhias e a tabela converte (escala_x1000).
    # A escala de cada documento é a que a própria tabela usou para ele (tesouraria da tabela = composição x escala x fator, 1 ou 1000); documento que
    # nenhuma linha usa herda a escala do documento mais próximo no tempo da mesma companhia e classe; sem nenhum, 1.
    ESC = {}
    for lin in t.select('company_id', 'a', *[f'{x}_{k}' for k in KS for x in ('tes', 'tes_doc')]).iter_rows(named=True):
        for k in KS:
            v, d = f(lin.get(f'tes_{k}')), lin.get(f'tes_doc_{k}')
            if not v or d is None:
                continue
            d = str(int(d)) if isinstance(d, float) else str(d)
            q, i = COMP_DOC.get((d, k)), idx.get(d)
            if not q or i is None or i['tipo'] == 'FRE':
                continue
            fa = fator(lin['company_id'], k, i['dt_refer'], str(lin['a'])[:10])
            for e in (1.0, 1000.0):
                if not difere(q * e * fa, v):
                    ESC.setdefault((d, k), e)
    cont['escala_composicao_documentos'] = {'1': sum(1 for e in ESC.values() if e == 1.0), '1000': sum(1 for e in ESC.values() if e == 1000.0)}
    cont['escala_composicao_posicoes_herdadas'] = 0

    def escala(z, k, todas):
        if (z['doc'], k) in ESC:
            return ESC[(z['doc'], k)]
        viz = [w for w in todas if w['fonte'] == 'composicao' and (w['doc'], k) in ESC]
        cont['escala_composicao_posicoes_herdadas'] += 1
        if not viz:
            return 1.0
        return ESC[(min(viz, key=lambda w: abs(int(w['data'][:4]) * 12 + int(w['data'][5:7]) - int(z['data'][:4]) * 12 - int(z['data'][5:7])))['doc'], k)]
    cs = {'comparadas': 0, 'iguais_com_fator': 0, 'iguais_sem_fator': 0}
    rows = []
    for lin in t.iter_rows(named=True):
        a = str(lin['a'])[:10]
        cid = lin['company_id']
        for k in KS:
            tes = f(lin.get(f'tes_{k}'))
            d = lin.get(f'tes_doc_{k}') or lin.get(f'doc_{k}')
            if d is None:
                continue
            d = str(int(d)) if isinstance(d, float) else str(d)
            i = idx.get(d)
            if i is None:
                continue
            ref = lin.get(f'tes_ref_{k}') if i['tipo'] == 'FRE' else i['dt_refer']
            if not ref:
                continue
            ref = str(ref)[:10]
            inverso = not tes
            v = tes or 0.0
            cont['classes_inverso_checadas' if inverso else 'classes_checadas'] += 1
            # consistência da fonte dos fatores: documento ITR/DFP com composição, quantidade x fator(ref, a) contra a tesouraria da tabela
            if not inverso and (d, k) in COMP_DOC and COMP_DOC[(d, k)]:
                cs['comparadas'] += 1
                cs['iguais_com_fator'] += not difere(COMP_DOC[(d, k)] * fator(cid, k, ref, a), v)
                cs['iguais_com_fator_e_escala_1000'] = cs.get('iguais_com_fator_e_escala_1000', 0) + (not difere(COMP_DOC[(d, k)] * 1000 * fator(cid, k, ref, a), v))
                cs['iguais_sem_fator'] += not difere(COMP_DOC[(d, k)], v)
                if difere(COMP_DOC[(d, k)] * fator(cid, k, ref, a), v) and difere(COMP_DOC[(d, k)] * 1000 * fator(cid, k, ref, a), v):
                    DIF.append({'tabela': n, 'company_id': cid, 'ano_mes': lin['ano_mes'], 'classe': k, 'documento': d, 'ref': ref, 'a': a,
                                'composicao': COMP_DOC[(d, k)], 'fator': fator(cid, k, ref, a), 'tabela_tes': v})
            ps0 = POS.get((i['cnpj'], k), [])
            g0 = tr.posicao_superada(ps0, ref, v, a, REGRA)
            so_uma = len(neg.get(cid, set())) == 1
            # base de ações da posição: o documento pode trazer a posição nas ações da data dela (caso A, FRE de 2015 com 2013 antes do grupamento)
            # ou nas ações da entrega (caso D, FRE entregue depois do grupamento de 2016 com 2015 já agrupado). Medem-se as duas hipóteses; a posição
            # só supera se supera nas duas.
            ps, psb = [], []
            for z in ps0:
                if z.get('copia_on_pn') and so_uma:
                    if z['data'] > ref and z['entregue'] <= a:
                        cont['posicoes_copia_on_pn_descartadas'] += 1
                    continue
                fa = fator(cid, k, str(z['data'])[:10], a)
                es = escala(z, k, ps0) if z['fonte'] == 'composicao' else 1.0
                fb = fator(cid, k, str(z['entregue'])[:10], a)
                ps.append(z | {'quantidade': z['quantidade'] * fa * es, 'quantidade_bruta': z['quantidade'], 'fator': fa, 'escala': es})
                psb.append(z | {'quantidade': z['quantidade'] * fb * es, 'quantidade_bruta': z['quantidade'], 'fator': fb, 'escala': es})
            # versão superada da própria posição: da mesma data, vale a última entregue até a (caso A: FRE RAD 39913 v5 trazia 0 em 2013-12-31,
            # a versão 43483 v13 trouxe 2.827.206). posicao_superada sozinha pega a mais recente que difere, mesmo com versão posterior igual à tabela.
            def ultima_por_data(lst):
                m = {}
                for z in lst:
                    if z['entregue'] <= a and (z['data'] not in m or (z['entregue'], z['fonte'] == 'composicao') > (m[z['data']]['entregue'], m[z['data']]['fonte'] == 'composicao')):
                        m[z['data']] = z
                return list(m.values())
            ga_sem_dedup = tr.posicao_superada(ps, ref, v, a, REGRA)
            gb_sem_dedup = tr.posicao_superada(psb, ref, v, a, REGRA)
            ga = tr.posicao_superada(ultima_por_data(ps), ref, v, a, REGRA)
            gb = tr.posicao_superada(ultima_por_data(psb), ref, v, a, REGRA)
            g = ga if (ga is not None and gb is not None) else None
            g_sem_dedup = ga_sem_dedup is not None and gb_sem_dedup is not None
            so_uma_hipotese = (ga is None) != (gb is None)
            vis = [z for z in ps if z['data'] > ref and z['entregue'] <= a]
            ult = max(vis, key=lambda z: (z['data'], z['entregue'])) if vis else None
            ultb = next((w for w in psb if w['documento'] == ult['documento'] and w['data'] == ult['data']), None) if ult else None
            troca = ult is not None and difere(ult['quantidade'], v) and difere(ultb['quantidade'], v)
            if g0 is None and ga is None and gb is None and not troca and not g_sem_dedup:
                continue
            pr, origem = preco(lin, k)
            me = f(lin['me_documental'])

            def ef(q):
                return None if pr is None or q is None else pr * (v - q)
            rows.append({'tabela': n, 'company_id': cid, 'ano_mes': lin['ano_mes'], 'a': a, 'classe': k, 'caso': 'inverso' if inverso else 'direto',
                         'documento': d, 'tipo_doc': i['tipo'], 'referencia': ref, 'tesouraria_tabela': v, 'emitidas': f(lin.get(f'emitidas_{k}')),
                         'trava_e5f': g0 is not None, 'trava_ajustada': g is not None, 'troca_t2': troca,
                         'trava_ajustada_sem_dedup_por_data': g_sem_dedup,
                         'trava_so_numa_hipotese_de_base': so_uma_hipotese, 'trava_base_data': ga is not None, 'trava_base_entrega': gb is not None,
                         'e5f_pos_fonte': (g0 or {}).get('fonte'), 'e5f_pos_documento': (g0 or {}).get('documento'), 'e5f_pos_data': (g0 or {}).get('data'),
                         'e5f_pos_quantidade': (g0 or {}).get('quantidade'),
                         'pos_fonte': (g or {}).get('fonte'), 'pos_documento': (g or {}).get('documento'), 'pos_data': (g or {}).get('data'),
                         'pos_entregue': (g or {}).get('entregue'), 'pos_quantidade_bruta': (g or {}).get('quantidade_bruta'), 'pos_fator': (g or {}).get('fator'),
                         'pos_escala': (g or {}).get('escala'),
                         'pos_quantidade': (g or {}).get('quantidade'),
                         't2_fonte': (ult or {}).get('fonte'), 't2_documento': (ult or {}).get('documento'), 't2_data': (ult or {}).get('data'),
                         't2_quantidade': (ult or {}).get('quantidade'), 't2_fator': (ult or {}).get('fator'),
                         'preco': pr, 'preco_origem': origem, 'me_documental': me,
                         'efeito': ef((g or {}).get('quantidade')), 'efeito_t2': ef(ult['quantidade']) if troca else None,
                         'registro_mes_tesouraria': (cid, lin['ano_mes']) in TES_MES})
    consist[n] = cs
    df = pl.DataFrame(rows, infer_schema_length=None).with_columns(
        c('ano_mes').cast(pl.String).str.slice(0, 4).alias('ano'),
        (100 * c('efeito') / c('me_documental')).alias('efeito_pct'), (100 * c('efeito_t2') / c('me_documental')).alias('efeito_t2_pct'))
    todas.append(df)
    ab = c('pct').abs()
    faixa = pl.when(c('pct').is_null()).then(pl.lit('sem_efeito_calculado')).when(ab < 0.1).then(pl.lit('<0,1%')).when(ab < 1).then(pl.lit('0,1-1%')) \
        .when(ab < 5).then(pl.lit('1-5%')).otherwise(pl.lit('>5%'))
    lin_ = df.group_by('company_id', 'ano_mes').agg(
        c('trava_e5f').any().alias('e5f'), c('trava_ajustada').any().alias('ajustada'), c('troca_t2').any().alias('t2'),
        c('efeito_pct').filter(c('trava_ajustada')).sum().alias('pct'), c('efeito_t2_pct').filter(c('troca_t2')).sum().alias('pct_t2'),
        c('efeito_t2').filter(c('troca_t2')).sum().alias('efeito_t2'), c('me_documental').first().alias('me'),
        c('registro_mes_tesouraria').any().alias('reg'), c('ano').first().alias('ano'),
        c('pos_fonte').drop_nulls().unique().sort().str.join('+').alias('fontes'),
        (c('trava_ajustada') & c('efeito').is_null()).any().alias('sem_efeito'))
    aj = lin_.filter(c('ajustada')).with_columns(pl.when(c('sem_efeito') & (c('pct') == 0)).then(None).otherwise(c('pct')).alias('pct')).with_columns(faixa.alias('faixa'))
    t2 = lin_.filter(c('t2')).with_columns(c('pct_t2').alias('pct')).with_columns(faixa.alias('faixa'))
    e5f_l = lin_.filter(c('e5f'))
    cont |= {
        'e5f_linhas_travadas': e5f_l.height,
        'e5f_linhas_que_caem_com_os_ajustes': e5f_l.filter(~c('ajustada')).height,
        'ajustada_linhas_travadas': aj.height, 'ajustada_companhias': aj['company_id'].n_unique(),
        'ajustada_linhas_novas (não travavam na E5f)': aj.filter(~c('e5f')).height,
        'ajustada_faixas_efeito': dict(aj.group_by('faixa').len().iter_rows()),
        'ajustada_companhias_acima_de_5pct': aj.filter(c('faixa') == '>5%')['company_id'].n_unique(),
        'ajustada_linhas_por_ano': dict(sorted(aj.group_by('ano').len().iter_rows())),
        'ajustada_fonte_da_posicao': dict(df.filter(c('trava_ajustada')).group_by('pos_fonte').len().iter_rows()),
        'ajustada_classes_com_fator_diferente_de_1': df.filter(c('trava_ajustada') & ((c('pos_fator') - 1).abs() > 1e-12)).height,
        'classes_que_travam_so_por_versao_superada_da_posicao': df.filter(c('trava_ajustada_sem_dedup_por_data') & ~c('trava_ajustada')).height,
        'classes_que_travam_so_numa_hipotese_de_base': {'so_base_da_data': df.filter(c('trava_base_data') & ~c('trava_base_entrega')).height,
                                                        'so_base_da_entrega': df.filter(~c('trava_base_data') & c('trava_base_entrega')).height},
        'ajustada_linhas_ja_no_registro': aj.filter(c('reg')).height,
        't2_linhas_com_tesouraria_trocada': t2.height, 't2_companhias': t2['company_id'].n_unique(),
        't2_faixas_efeito': dict(t2.group_by('faixa').len().iter_rows()),
        't2_efeito_agregado_reais': t2['efeito_t2'].sum(),
        't2_me_documental_das_linhas_reais': t2['me'].sum(),
        't2_efeito_medio_pct_absoluto': t2['pct'].abs().mean(),
        't2_linhas_ja_no_registro': t2.filter(c('reg')).height,
        'consistencia_fatores_composicao': cs}
    resumo[n] = cont
    lin_.write_csv(S / f'linhas_{n}.csv')
    for nome, L in (('ajustada', aj), ('t2', t2)):
        L.filter(c('pct').is_not_null()).sort(c('pct').abs(), descending=True).head(30).write_csv(S / f'top30_{nome}_{n}.csv')
    print(n, json.dumps(cont, ensure_ascii=False), round(time.time() - T0), 's', flush=True)
pl.DataFrame(DIF, infer_schema_length=None).write_csv(S / 'consistencia_fatores_diferencas.csv')
D = pl.concat(todas, how='diagonal_relaxed')
D.write_csv(S / 'classes_e5g.csv')
if 'v2_25' in TAB:
    l24 = set(D.filter((c('tabela') == 'v2_24_bruta') & c('trava_ajustada')).select('company_id', 'ano_mes').iter_rows())
    l25 = set(D.filter((c('tabela') == 'v2_25') & c('trava_ajustada')).select('company_id', 'ano_mes').iter_rows())
    k25 = set(pl.read_parquet(TAB['v2_25'], columns=['company_id', 'ano_mes', 'finalidade']).filter(c('finalidade') == 'mensal').select('company_id', 'ano_mes').iter_rows())
    resumo['v2_25_contra_v2_24'] = {'travadas_2_24': len(l24), 'resolvidas_na_2_25 (mês presente)': len((l24 - l25) & k25), 'ausentes_da_2_25': len(l24 - k25),
                                    'novas_na_2_25': len(l25 - l24)}
resumo['codigo'] = HEAD[:8]
resumo['fatores'] = {n: str(v) for n, v in EVENTOS_DE.items()}
resumo['regra'] = {k: REGRA[k] for k in ('version', 'limite_posicao_superada')}
resumo['tempo_s'] = round(time.time() - T0, 1)
json.dump(resumo, open(S / 'resumo_e5g.json', 'w', encoding='utf8'), ensure_ascii=False, indent=1, default=str)
print(json.dumps(resumo, ensure_ascii=False, indent=1, default=str))
