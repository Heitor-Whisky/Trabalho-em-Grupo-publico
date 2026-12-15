"""E5f (medição, sem regra nova; M4 da revisão do PR 110): posição de tesouraria superada na tabela inteira.

Para cada linha mensal e cada classe (ON, PN) com tesouraria > 0 ou com documento da tesouraria: referência = tes_ref_<k> se o documento da
tesouraria é FRE, senão o dt_refer do documento; posições datadas da mesma classe = composição dos ITR/DFP (dt_refer, entrega do índice) e
movimentação da tesouraria dos FRE do RAD (os leitores da E5c, aqui para todas as companhias); tesouraria_registro.posicao_superada(posicoes,
referencia, tes_<k>, a da linha, rule). Caso inverso: tesouraria 0 ou nula na linha (documento = tes_doc_<k>, senão doc_<k>) e posição posterior
> 0 entregue até a (verdadeira = 0, a mesma chamada).
Efeito no valor: preço x (tesouraria da tabela - posição superadora), preço da classe como na T2 (me_k/q_k; sem quantidade, p_k; sem ele,
preco_mais_liquida); classe com q = 0 e me_k vazio está fora do valor (efeito 0, contada). Não propõe linhas.
Uso: python e5f_medir.py <pasta> <cache_leitores.pkl (só o índice)> [tabela_2_25.parquet]"""
import csv, io, json, math, pickle, re, subprocess, sys, time, zipfile
from pathlib import Path
CODIGO = Path('C:/motor_execucoes/wt_e5f_codigo')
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
            for k, col in (('ON', 'QT_ACAO_ORDIN_TESOURO'), ('PN', 'QT_ACAO_PREF_TESOURO')):
                q = num(r[col])
                if q is not None:
                    POS.setdefault((r['CNPJ_CIA'], k), []).append({'fonte': 'composicao', 'documento': f'{tipo} {d[0]} v{r["VERSAO"]}', 'data': r['DT_REFER'],
                                                                   'entregue': d[1], 'quantidade': q})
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


resumo, todas = {}, []
for n, p in TAB.items():
    nomes = pl.read_parquet_schema(p).names()
    cols = ['company_id', 'ano_mes', 'finalidade', 'a', 'me_documental', 'preco_mais_liquida'] + [
        f'{x}_{k}' for k in CLASSES_ME for x in ('tes', 'tes_doc', 'doc', 'tes_ref', 'q', 'p', 'me', 'emitidas') if f'{x}_{k}' in nomes]
    t = pl.read_parquet(p, columns=cols).filter(c('finalidade') == 'mensal')
    cont = {'linhas_mensais': t.height, 'classes_checadas': 0, 'sem_documento_no_indice': 0, 'fre_sem_tes_ref': 0, 'classes_inverso_checadas': 0}
    rows = []
    for lin in t.iter_rows(named=True):
        a = str(lin['a'])[:10]
        for k in KS:
            tes = f(lin.get(f'tes_{k}'))
            d = lin.get(f'tes_doc_{k}') or lin.get(f'doc_{k}')
            if d is None:
                if tes:
                    cont['tesouraria_sem_documento'] = cont.get('tesouraria_sem_documento', 0) + 1
                continue
            d = str(int(d)) if isinstance(d, float) else str(d)
            inverso = not tes
            i = idx.get(d)
            if i is None:
                cont['sem_documento_no_indice'] += 1
                continue
            ref = lin.get(f'tes_ref_{k}') if i['tipo'] == 'FRE' else i['dt_refer']
            if not ref:
                cont['fre_sem_tes_ref_inverso' if inverso else 'fre_sem_tes_ref'] = cont.get('fre_sem_tes_ref_inverso' if inverso else 'fre_sem_tes_ref', 0) + 1
                continue
            cont['classes_inverso_checadas' if inverso else 'classes_checadas'] += 1
            ps = POS.get((i['cnpj'], k), [])
            g = tr.posicao_superada(ps, str(ref)[:10], tes or 0.0, a, REGRA)
            if g is None:
                continue
            ult = max((z for z in ps if z['data'] > str(ref)[:10] and z['entregue'] <= a), key=lambda z: (z['data'], z['entregue']))
            tol = REGRA['limite_posicao_superada']
            ult_difere = abs(ult['quantidade'] - (tes or 0.0)) > tol * max(abs(tes or 0.0), 1.0)
            pr, origem = preco(lin, k)
            efeito = None if pr is None else pr * ((tes or 0.0) - g['quantidade'])
            me = f(lin['me_documental'])
            un = next((x for x, fa in (('posicao_x1000_igual_tabela', 1000.0), ('posicao_div1000_igual_tabela', 1 / 1000))
                       if tes and abs(g['quantidade'] * fa - tes) <= REGRA['limite_posicao_superada'] * tes), None)
            rows.append({'tabela': n, 'company_id': lin['company_id'], 'ano_mes': lin['ano_mes'], 'a': a, 'classe': k, 'caso': 'inverso' if inverso else 'direto',
                         'documento': d, 'tipo_doc': i['tipo'], 'referencia': str(ref)[:10], 'tesouraria_tabela': tes, 'emitidas': f(lin.get(f'emitidas_{k}')),
                         'pos_fonte': g['fonte'], 'pos_documento': g['documento'], 'pos_data': g['data'], 'pos_entregue': g['entregue'], 'pos_quantidade': g['quantidade'],
                         'ultima_posicao_difere': ult_difere, 'ultima_data': ult['data'], 'ultima_quantidade': ult['quantidade'], 'ultima_fonte': ult['fonte'],
                         'efeito_ultima': None if pr is None or not ult_difere else pr * ((tes or 0.0) - ult['quantidade']),
                         'unidade_mil': un, 'preco': pr, 'preco_origem': origem, 'efeito': efeito, 'me_documental': me,
                         'efeito_pct': None if efeito is None or not me else 100 * efeito / me,
                         'registro_mes_tesouraria': (lin['company_id'], lin['ano_mes']) in TES_MES, 'registro_documento_conferido': (lin['company_id'], d) in CONF_DOC})
    if not rows:
        resumo[n] = cont | {'classes_travadas': 0}
        print(n, json.dumps(resumo[n], ensure_ascii=False), flush=True)
        continue
    df = pl.DataFrame(rows, infer_schema_length=None).with_columns(c('ano_mes').cast(pl.String).str.slice(0, 4).alias('ano'))
    todas.append(df)
    lin_ = df.group_by('company_id', 'ano_mes').agg(c('efeito_pct').sum().alias('pct'),
                                                     (c('efeito_ultima') / c('me_documental') * 100).sum().alias('pct_ultima'), c('ultima_posicao_difere').any().alias('ult_difere'),
                                                     c('ano').first().alias('ano'), c('registro_mes_tesouraria').any().alias('reg'),
                                                     c('caso').unique().sort().str.join('+').alias('casos'), c('pos_fonte').unique().sort().str.join('+').alias('fontes'),
                                                     c('unidade_mil').is_not_null().all().alias('so_unidade_mil'), c('efeito').is_null().any().alias('sem_efeito'))
    ab = c('pct').abs()
    faixa = pl.when(c('pct').is_null()).then(pl.lit('sem_efeito_calculado')).when(ab < 0.1).then(pl.lit('<0,1%')).when(ab < 1).then(pl.lit('0,1-1%')) \
        .when(ab < 5).then(pl.lit('1-5%')).otherwise(pl.lit('>5%'))
    ab2 = c('pct_ultima').abs()
    faixa2 = pl.when(~c('ult_difere')).then(pl.lit('ultima_posicao_igual')).when(c('pct').is_null()).then(pl.lit('sem_efeito_calculado')) \
        .when(ab2 < 0.1).then(pl.lit('<0,1%')).when(ab2 < 1).then(pl.lit('0,1-1%')).when(ab2 < 5).then(pl.lit('1-5%')).otherwise(pl.lit('>5%'))
    lin_ = lin_.with_columns(faixa.alias('faixa'), faixa2.alias('faixa_ultima'))
    cont |= {'classes_travadas': df.height, 'por_caso': dict(df.group_by('caso').len().iter_rows()),
             'linhas_travadas': lin_.height, 'companhias_travadas': lin_['company_id'].n_unique(),
             'linhas_por_caso': dict(lin_.group_by('casos').len().iter_rows()),
             'faixas_efeito_linhas': dict(lin_.group_by('faixa').len().iter_rows()),
             'linhas_ultima_posicao_ainda_difere': lin_.filter(c('ult_difere')).height,
             'faixas_efeito_linhas_pela_ultima_posicao': dict(lin_.group_by('faixa_ultima').len().iter_rows()),
             'linhas_por_ano': dict(sorted(lin_.group_by('ano').len().iter_rows())),
             'classes_por_ano_e_fonte': {f'{a} {b}': n_ for a, b, n_ in df.group_by('ano', 'pos_fonte').len().sort('ano', 'pos_fonte').iter_rows()},
             'linhas_com_tesouraria_no_registro': lin_.filter(c('reg')).height,
             'classes_documento_conferido': df.filter(c('registro_documento_conferido')).height,
             'fonte_da_posicao_classes': dict(df.group_by('pos_fonte').len().iter_rows()),
             'linhas_so_unidade_mil': lin_.filter(c('so_unidade_mil')).height,
             'classes_fora_do_valor_ou_sem_preco': dict(df.filter(c('efeito').is_null()).group_by('preco_origem').len().iter_rows())}
    resumo[n] = cont
    lin_.write_csv(S / f'linhas_travadas_{n}.csv')
    print(n, json.dumps(cont, ensure_ascii=False), round(time.time() - T0), 's', flush=True)
D = pl.concat(todas, how='diagonal_relaxed')
# resposta conhecida: as linhas que a guarda da E5c travou nos documentos certa têm de travar aqui (mesma tabela, companhia, mês, classe)
G5c = pl.read_csv(Path('C:/motor_execucoes/wt_fase_e2/versionado/audits/fase_e_20261213/pc/parte_e5c/sem_registro/guarda_posicao_superada.csv'), infer_schema_length=0)
g5 = G5c.filter((c('trava') == 'true') & (c('proposta') == 'certa'))
k5 = set(g5.select('tabela', 'company_id', 'ano_mes', 'classe').iter_rows())
kd = set(D.select('tabela', 'company_id', c('ano_mes').cast(pl.String), 'classe').iter_rows())
falta = sorted(k5 - kd)
resumo['resposta_conhecida_e5c'] = {'travadas_na_e5c_certa': len(k5), 'tambem_aqui': len(k5 & kd), 'faltam': falta[:20]}
print('resposta conhecida', resumo['resposta_conhecida_e5c'], flush=True)
D.write_csv(S / 'classes_travadas.csv')
# 2.25 contra 2.24: das linhas travadas na 2.24, quantas a 2.25 não trava
if 'v2_25' in TAB:
    l24 = set(D.filter(c('tabela') == 'v2_24_bruta').select('company_id', 'ano_mes').iter_rows())
    l25 = set(D.filter(c('tabela') == 'v2_25').select('company_id', 'ano_mes').iter_rows())
    k25 = set(pl.read_parquet(TAB['v2_25'], columns=['company_id', 'ano_mes', 'finalidade']).filter(c('finalidade') == 'mensal').select('company_id', 'ano_mes').iter_rows())
    resumo['v2_25_contra_v2_24'] = {'travadas_2_24': len(l24), 'resolvidas_na_2_25 (mês presente na 2.25)': len((l24 - l25) & k25),
                                    'ausentes_da_2_25': len(l24 - k25), 'novas_na_2_25': len(l25 - l24)}
# as 30 maiores por tabela (pelo efeito da linha)
for n in TAB:
    L = pl.read_csv(S / f'linhas_travadas_{n}.csv', infer_schema_length=None)
    top = L.filter(c('pct').is_not_null()).sort(c('pct').abs(), descending=True).head(30)
    top.join(D.filter(c('tabela') == n).select('company_id', 'ano_mes', 'classe', 'caso', 'documento', 'tipo_doc', 'referencia', 'tesouraria_tabela', 'pos_fonte',
                                               'pos_documento', 'pos_data', 'pos_entregue', 'pos_quantidade', 'unidade_mil', 'preco', 'efeito', 'efeito_pct'),
             on=['company_id', 'ano_mes']).sort(c('pct').abs(), descending=True).write_csv(S / f'top30_{n}.csv')
resumo['codigo'] = HEAD[:8]
resumo['regra'] = {k: REGRA[k] for k in ('version', 'limite_posicao_superada')}
resumo['tempo_s'] = round(time.time() - T0, 1)
json.dump(resumo, open(S / 'resumo_e5f.json', 'w', encoding='utf8'), ensure_ascii=False, indent=1)
print(json.dumps(resumo, ensure_ascii=False, indent=1))
