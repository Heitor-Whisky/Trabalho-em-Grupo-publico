"""E5c (E5b + guarda da posição superada): o gerador que transforma o veredito automático da tesouraria (marketdata.live.tesouraria_prova.decidir, dc27b42) em entradas do registro.

Modos:
  registro      alvos = as linhas de capitalizacao.tesouraria_escala_suspeita(tabela) que o registro do master (versionado/live/capitalizacao do
                worktree) não resolve: erro_provado.csv com "tesouraria" no motivo, por company_id e ano_mes; conferidos.json tesouraria_conferida,
                por documento. É o uso na rodada inteira.
  sem_registro  os mesmos alvos ignorando as camadas conferencia_t1_20261211 e conferencia_t2_20261211 e toda a tesouraria_conferida: a prova de
                que o gerador refaz o que a T1 e a T2 fizeram à mão.
Tabelas: v15.3 contemporânea e 2.24 bruta (as da T1). Alvo por (company_id, documento, classe), fator 1/1000, tes_ref = tes_ref_<classe> da
tabela; tes_doc (tesouraria das classes do documento, a outra classe sem tabela pela proporção da composição) e classes suspeitas como na E5a.
Leitores da E5a: índice dos zips da CVM, BPP, composição, caches de preço da T1 (só lidos), movimentação da tesouraria dos trechos do RAD. O item
15.1 não entra. Os vizinhos do erro contrário ficam fora (não param).

Saídas (em <pasta>/data/<modo>/; nada em versionado/live):
  tesouraria_conferida_proposta.json  documento com todas as classes pendentes certa -> {company_id, documento, motivo} com o texto da prova;
  erro_provado_proposto.csv           escala_trocada -> uma linha por mês (camada prova_automatica_e5); tesouraria verdadeira = tesouraria/1000 nas
                                      classes suspeitas da linha; depois = antes + soma(preço x (tesouraria da tabela - verdadeira)), preço como na T2
                                      (me_classe/q_classe; sem quantidade, p_classe; sem ele, preco_mais_liquida); só onde a linha reconcilia
                                      (q = emitidas - tesouraria e me_documental = soma dos me_classe) e as duas tabelas concordam; mês já no registro:
                                      o antes é o último depois da cadeia;
  erro_provado_datas_proposto.csv     data_prova = a entrega mais tardia entre as provas decisivas (documento do balanço e observações decisivas do FRE);
  para_leitura.csv                    sem_prova, outra_causa e as linhas que não reconciliam ou que têm outra classe pendente sem prova, com a causa.
Nunca sobrescreve: documento já em tesouraria_conferida e mês já com linha de tesouraria no registro do modo não recebem proposta.
Valida as propostas com os leitores do pacote numa cópia do registro (data/<modo>/regras_somadas) e refaz o controle com ela.
Uso: python e5b_registro.py <pasta de trabalho> <registro|sem_registro>"""
import csv, hashlib, io, json, math, pickle, re, shutil, subprocess, sys, time, unicodedata, zipfile
from datetime import date
from pathlib import Path
CODIGO = Path('C:/motor_execucoes/wt_e5b_codigo')
sys.path.insert(0, str(CODIGO))
import marketdata  # noqa: E402
assert Path(marketdata.__file__).resolve().is_relative_to(CODIGO.resolve()), marketdata.__file__
assert subprocess.run(['git', '-C', str(CODIGO), 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.startswith('dc27b42')
import polars as pl  # noqa: E402
from marketdata.live import capitalizacao as cap  # noqa: E402
from marketdata.live import tesouraria_prova as tp  # noqa: E402
c = pl.col
csv.field_size_limit(10**9)
T0 = time.time()
W, MODO = Path(sys.argv[1]), sys.argv[2]
assert MODO in ('registro', 'sem_registro')
S = W / 'data' / MODO; S.mkdir(parents=True, exist_ok=True)
REG = CODIGO / 'versionado/live/capitalizacao'
REGRA = tp.settings(CODIGO)
CAMADA = 'prova_automatica_e5'
CAMADAS_MAO = ('conferencia_t1_20261211', 'conferencia_t2_20261211')
T1 = Path('C:/motor_execucoes/conferencia_t1_20261211/saida')
TP = Path('C:/motor_execucoes/trava_provas_20261210/baixados')
SAF = Path('C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/raw/safras/20261207')
RAD = Path('C:/motor_execucoes/fre_versoes_rad_20261207')
TAB = {'v15_3': Path('C:/motor_execucoes/trava_provas_20261210/privado_p4/data/research/ff3_capitalizacao_v15_3_20261027/capitalizacao_documental_contemporanea.parquet'),
       'v2_24_bruta': Path('C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho Fama 3 Fatores/ff3_v2_24/variantes/contemporanea/dados/capitalizacao_documental.parquet')}
ZIPS = {('ITR', y): (TP / f'itr/itr_cia_aberta_{y}.zip' if y <= 2019 else SAF / f'itr/itr_cia_aberta_{y}.zip') for y in range(2011, 2027)}
ZIPS |= {('DFP', y): (TP / f'dfp/dfp_cia_aberta_{y}.zip' if y <= 2019 else SAF / f'dfp/dfp_cia_aberta_{y}.zip') for y in range(2010, 2027)}
FREZ = {y: Path(f'C:/motor_execucoes/fre_capital_20261207/fre_cia_aberta_{y}.zip') for y in range(2010, 2027)}
KS = ('ON', 'PN')
CLASSES_ME = ('ON', 'PN', 'PNA', 'PNB', 'PNC', 'PND')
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


def norm(s):
    return ''.join(ch for ch in unicodedata.normalize('NFKD', s or '') if not unicodedata.combining(ch)).lower().strip()


def linhas(zp, sufixo, filtro=None):
    z = zipfile.ZipFile(zp)
    n = [x for x in z.namelist() if x.lower().endswith(sufixo.lower())]
    if len(n) != 1:
        return []
    out = []
    with z.open(n[0]) as f:
        r = csv.reader(io.TextIOWrapper(f, encoding='latin1', newline=''), delimiter=';')
        cab = next(r)
        ix = {k: i for i, k in enumerate(cab)}
        for x in r:
            if filtro is None or filtro(x, ix):
                out.append(dict(zip(cab, x)))
    return out


def num(s):
    try:
        return float(str(s).replace(',', '.')) if s is not None and str(s).strip() != '' else None
    except ValueError:
        return None


def f(x):
    return None if x is None or (isinstance(x, float) and math.isnan(x)) else float(x)


def br(x, casas=0):
    s = f'{x:,.{casas}f}'
    return s.replace(',', '#').replace('.', ',').replace('#', '.')


# --- registro do modo ----------------------------------------------------------------------------------------------------------------------
regras, conferidos = cap.ler_regras(REG)
ep_master = cap.ler_erro_provado(REG)
ep_dez = cap.ler_erro_provado_dezembro(REG)
datas_master = cap.ler_erro_provado_datas(REG, ep_master, ep_dez)
if MODO == 'sem_registro':
    ep = ep_master.filter(~c('camada').is_in(CAMADAS_MAO))
    conf_modo = {k: v for k, v in conferidos.items() if k != cap.TESOURARIA_CONFERIDA}
    datas_modo = datas_master.filter(~((c('arquivo') == cap.ERRO_PROVADO) & c('camada').is_in(CAMADAS_MAO)))
else:
    ep, conf_modo, datas_modo = ep_master, conferidos, datas_master
print(MODO, 'registro:', ep.height, 'linhas de erro provado,', ep.filter(c('motivo').str.to_lowercase().str.contains('tesouraria')).height,
      'de tesouraria;', len(conf_modo.get(cap.TESOURARIA_CONFERIDA, [])), 'tesouraria_conferida', flush=True)

# --- tabelas, lista da trava e alvos -------------------------------------------------------------------------------------------------------
POR_CLASSE = ['tes', 'tes_doc', 'emitidas', 'doc', 'q', 'p', 'me', 'tes_ref']
tabs, sus, pend = {}, {}, {}
for n, p in TAB.items():
    nomes = pl.read_parquet_schema(p).names()
    cols = ['company_id', 'ano_mes', 'finalidade', 'd', 'a', 'me_documental', 'preco_mais_liquida'] + [
        f'{x}_{k}' for k in CLASSES_ME for x in POR_CLASSE if f'{x}_{k}' in nomes]
    tabs[n] = pl.read_parquet(p, columns=cols).filter(c('finalidade') == 'mensal')
    sus[n] = cap.tesouraria_escala_suspeita(tabs[n])
    try:
        cap.conferir_tesouraria_escala(tabs[n], ep, conf_modo)
        pend[n] = sus[n].head(0)
    except cap.TesourariaEscalaSuspeita as e:
        pend[n] = e.lista
    print(n, 'suspeitas', sus[n].height, 'param', pend[n].height, 'documentos', pend[n].select('company_id', 'documento').unique().height, flush=True)
tes_tab, tes_ref, suspeitas_doc = {}, {}, {}
for n in TAB:
    m = tabs[n]
    for k in KS:
        doc = pl.coalesce(c(f'tes_doc_{k}').cast(pl.String), c(f'doc_{k}').cast(pl.String))
        x = m.select('company_id', doc.alias('documento'), c(f'emitidas_{k}').cast(pl.Float64).alias('e'), c(f'tes_{k}').cast(pl.Float64).alias('t'),
                     c(f'tes_ref_{k}').alias('r')).filter(c('documento').is_not_null() & c('e').is_not_null())
        for cid, d, e, t, r in x.iter_rows():
            tes_tab.setdefault((cid, d, k), (e, t))
            if r is not None:
                tes_ref.setdefault((cid, d, k), r)
    for r in sus[n].select('company_id', 'documento', 'classe').unique().iter_rows(named=True):
        suspeitas_doc.setdefault((r['company_id'], r['documento']), set()).add(r['classe'])
alvos = sorted({(r['company_id'], r['documento'], r['classe']) for n in TAB for r in pend[n].iter_rows(named=True)})
cvms = {int(a[0][-6:]) for a in alvos}
print('alvos (documento, classe)', len(alvos), 'documentos', len({a[:2] for a in alvos}), 'companhias', len(cvms), flush=True)
if not alvos:  # nada para: as saídas ficam vazias (o registro já resolve todas as suspeitas)
    pl.DataFrame(schema={k: pl.String for k in cap.ERRO_PROVADO_COLUNAS}).write_csv(S / 'erro_provado_proposto.csv')
    pl.DataFrame(schema={k: pl.String for k in cap.ERRO_PROVADO_DATAS_COLUNAS}).write_csv(S / 'erro_provado_datas_proposto.csv')
    pl.DataFrame(schema={k: pl.String for k in ('company_id', 'documento', 'classe', 'ano_mes', 'tipo', 'veredito', 'causa', 'detalhe')}).write_csv(S / 'para_leitura.csv')
    json.dump({'id': CAMADA, 'data': '2026-12-14', 'nota': f'modo {MODO}: nenhum alvo', cap.TESOURARIA_CONFERIDA: []},
              open(S / 'tesouraria_conferida_proposta.json', 'w', encoding='utf8'), ensure_ascii=False, indent=1)
    val = {'modo': MODO, 'codigo': 'dc27b42', 'alvos': 0, 'tesouraria_conferida_proposta': 0, 'erro_provado_proposto': 0, 'para_leitura': 0,
           'erro_provado_datas_proposto': 0, **{f'trava_antes_{n}': {'linhas': pend[n].height, 'suspeitas': sus[n].height} for n in TAB},
           'tempo_s': round(time.time() - T0, 1)}
    json.dump(val, open(S / 'resumo.json', 'w', encoding='utf8'), ensure_ascii=False, indent=1)
    print(json.dumps(val, ensure_ascii=False))
    sys.exit(0)

# --- leitores da E5a (cache próprio, por conjunto de companhias) ---------------------------------------------------------------------------
cache = W / 'data' / f'cache_leitores_{hashlib.sha256(",".join(map(str, sorted(cvms))).encode()).hexdigest()[:12]}.pkl'
if cache.is_file():
    idx, cnpj_de, comp, bpp = pickle.load(open(cache, 'rb'))
else:
    idx, cnpj_de = {}, {}
    for (tipo, y), zp in ZIPS.items():
        for r in linhas(zp, f'_cia_aberta_{y}.csv'):
            if r.get('ID_DOC') and r.get('CD_CVM'):
                cnpj_de.setdefault(int(r['CD_CVM']), r['CNPJ_CIA'])
                idx[r['ID_DOC']] = {'tipo': tipo, 'cnpj': r['CNPJ_CIA'], 'cd_cvm': int(r['CD_CVM']), 'dt_refer': r['DT_REFER'], 'versao': r['VERSAO'],
                                    'dt_receb': r['DT_RECEB'], 'zip': str(zp)}
    for y, zp in FREZ.items():
        for r in linhas(zp, f'_cia_aberta_{y}.csv'):
            if r.get('ID_DOC') and r.get('CD_CVM'):
                cnpj_de.setdefault(int(r['CD_CVM']), r['CNPJ_CIA'])
                idx[r['ID_DOC']] = {'tipo': 'FRE', 'cnpj': r['CNPJ_CIA'], 'cd_cvm': int(r['CD_CVM']), 'dt_refer': r['DT_REFER'], 'versao': r['VERSAO'],
                                    'dt_receb': r['DT_RECEB'], 'zip': str(zp)}
    cnpjs = {cnpj_de[cv] for cv in cvms if cv in cnpj_de}
    comp, bpp = {}, {}
    for (tipo, y), zp in ZIPS.items():
        for r in linhas(zp, f'composicao_capital_{y}.csv', lambda x, ix: x[ix['CNPJ_CIA']] in cnpjs):
            comp.setdefault(r['CNPJ_CIA'], []).append({'tipo': tipo, 'dt_refer': r['DT_REFER'], 'versao': r['VERSAO'],
                                                       'ON_tes': num(r['QT_ACAO_ORDIN_TESOURO']), 'PN_tes': num(r['QT_ACAO_PREF_TESOURO'])})
        for cons in ('ind', 'con'):
            for r in linhas(zp, f'BPP_{cons}_{y}.csv', lambda x, ix: x[ix['CNPJ_CIA']] in cnpjs and x[ix['CD_CONTA']].startswith('2.03')
                            and x[ix['ORDEM_EXERC']].upper().startswith('\u00daLT') and 'tesour' in norm(x[ix['DS_CONTA']])):
                bpp.setdefault((r['CNPJ_CIA'], tipo, r['DT_REFER']), []).append(
                    {'cons': cons, 'versao': r['VERSAO'], 'cd': r['CD_CONTA'], 'ds': r['DS_CONTA'], 'vl': num(r['VL_CONTA']), 'escala': r['ESCALA_MOEDA'],
                     'zip': zp.name})
    pickle.dump((idx, cnpj_de, comp, bpp), open(cache, 'wb'))
doc_de = {(i['cnpj'], i['tipo'], i['dt_refer'], i['versao']): (d, i['dt_receb']) for d, i in idx.items() if i['tipo'] != 'FRE'}
print('índice', len(idx), 'balanços com tesouraria', len(bpp), round(time.time() - T0), 's', flush=True)
mapa = pl.read_parquet(T1 / 'cache_mapa.parquet')
px = pl.read_parquet(T1 / 'cache_precos.parquet')
series_de = {}
for r in mapa.filter(c('aceita')).select('company_id', 'classe', 'serie').unique().iter_rows(named=True):
    series_de.setdefault((r['company_id'], 'ON' if r['classe'] == 'ON' else 'PN'), set()).add(r['serie'])
px_de = {s: list(zip(g['data'].to_list(), g['preco_acao'].to_list())) for (s,), g in px.partition_by('serie', as_dict=True).items()}
fora_dos_caches = sorted({a[0] for a in alvos} - set(mapa['company_id'].unique()))
fre_mov = {}
TAG = re.compile(r'<(CodigoValorMobiliario|CodigoEspecieAcao|DataFimExercicioSocial|QuantidadeFisicaSaldoFinal)>([^<]*)<')
for r in csv.DictReader(open(RAD / 'trechos.csv', encoding='utf-8', newline='')):
    if r['tipo_doc'] != 'FRE' or r['conferencia'] != 'ok':
        continue
    nomes = json.loads(r['trechos_sha256'] or '{}')
    cds = {int(k[:6]) for k in nomes if re.match(r'^\d{18}\.', k)}
    if len(cds) != 1 or not (cds & cvms):
        continue
    (cv,) = cds
    capt = json.loads(r['leitura_trecho'] or 'null') or {}
    for nome, h in nomes.items():
        if 'MovimentacaoValoresMobiliariosMantidosTesouraria' not in nome:
            continue
        txt = (RAD / 'trechos' / r['id_rad'] / nome).read_text('utf8', errors='replace')
        for bloco in re.split(r'<MovimentacaoValoresMobiliariosMantidosTesouraria\w*>', txt)[1:]:
            v = dict(TAG.findall(bloco))
            if v.get('CodigoValorMobiliario') != '1' or v.get('CodigoEspecieAcao') not in ('1', '2'):
                continue
            k = 'ON' if v['CodigoEspecieAcao'] == '1' else 'PN'
            q = num(v.get('QuantidadeFisicaSaldoFinal'))
            fre_mov.setdefault(cv, []).append({'fonte': 'movimentacao_tesouraria_rad', 'id': r['id_rad'], 'versao': r['versao_lista'], 'classe': k,
                                               'data_posicao': (v.get('DataFimExercicioSocial') or '')[:10], 'entregue': r['data_entrega_lista'],
                                               'quantidade': q, 'fracao': (q / capt[k]) if (q is not None and capt.get(k)) else None,
                                               'sha256': r['zip_sha256'] + ' | ' + h})


def balanco_de(cnpj):
    def g(alvo):
        if alvo['tipo'] == 'FRE':
            if not alvo.get('tes_ref'):
                return None, None, None, []
            ref0 = date.fromisoformat(str(alvo['tes_ref'])[:10])
            cands = sorted({(x['tipo'], x['dt_refer']) for x in comp.get(cnpj, [])}, key=lambda tx: abs((date.fromisoformat(tx[1]) - ref0).days))
            cands = [tx for tx in cands if abs((date.fromisoformat(tx[1]) - ref0).days) <= REGRA['janela_balanco_fre_dias']]
            if not cands:
                return None, None, None, []
            tipo, dtr, ver = cands[0][0], cands[0][1], None
        else:
            tipo, dtr, ver = alvo['tipo'], alvo['dt_refer'], alvo['versao']
        return tipo, dtr, ver, bpp.get((cnpj, tipo, dtr), [])
    return g


def precos_de(cid):
    def g(classes):
        out = []
        for s in set().union(*[series_de.get((cid, k), set()) for k in classes]):
            out += px_de.get(s, [])
        return out
    return g


# --- veredito por (documento, classe) ------------------------------------------------------------------------------------------------------
def decidir_alvo(cid, doc, k, fator):
    i = idx.get(doc)
    e, t = tes_tab.get((cid, doc, k), (None, None))
    base = {'company_id': cid, 'documento': doc, 'classe': k, 'tesouraria': t, 'emitidas': e, 'tes_ref': tes_ref.get((cid, doc, k))}
    if i is None or t is None or not e:
        return base | {'veredito': 'sem_prova', 'causa': 'do_gerador: ' + ('documento_fora_do_indice' if i is None else 'sem_tesouraria_ou_emitidas')}
    cnpj = i['cnpj']
    alvo0 = {'tipo': i['tipo'], 'dt_refer': i['dt_refer'], 'versao': i['versao'], 'dt_receb': i['dt_receb'], 'tes_ref': base['tes_ref']}
    tipo_b, dtr_b, _, _ = balanco_de(cnpj)(alvo0)
    tes_doc, imputada = {}, None
    for kk in KS:
        tt = tes_tab.get((cid, doc, kk), (None, None))[1]
        if tt is None and kk != k:
            pr = next((x for x in comp.get(cnpj, []) if x['tipo'] == tipo_b and x['dt_refer'] == dtr_b), None)
            if pr is not None and pr[f'{k}_tes'] and t:
                tt = (pr[f'{kk}_tes'] or 0) * t / pr[f'{k}_tes']
                imputada = f'{kk} {tt:.6g} pela composição de {tipo_b} {dtr_b}' if tt else None
        tes_doc[kk] = tt or 0.0
    sus_k = suspeitas_doc.get((cid, doc), {k}) if fator < 1 else {k}
    alvo = {'company_id': cid, 'documento': doc, 'classe': k, 'tesouraria': t, 'emitidas': e, 'fator': fator} | alvo0
    r = tp.decidir(alvo, tes_doc, sus_k, balanco_de(cnpj), precos_de(cid), fre_mov.get(i['cd_cvm'], []), REGRA)
    bd = r['balanco_documento']
    bver = r['balanco_contas'][0]['versao'] if r['balanco_contas'] else bd[2]  # a versão que valor_tesouraria usou (no FRE, a mais alta)
    bdoc = doc_de.get((cnpj, bd[0], bd[1], bver)) if bd[0] and bver else None
    return base | {
        'tipo': i['tipo'], 'dt_refer': i['dt_refer'], 'versao': i['versao'], 'dt_receb': i['dt_receb'], 'zip_doc': Path(i['zip']).name,
        'sha_zip_doc': sha(i['zip']), 'tes_doc': json.dumps(tes_doc), 'imputada': imputada, 'suspeitas': '|'.join(sorted(sus_k)),
        'balanco': r['balanco'], 'balanco_valor': r.get('balanco_valor'), 'custo_como_esta': r.get('custo_como_esta'),
        'custo_alternativa': r.get('custo_alternativa'), 'faixa_lo': r.get('faixa_lo'), 'faixa_hi': r.get('faixa_hi'),
        'preco_min': (r['faixa'] or (None, None))[0], 'preco_max': (r['faixa'] or (None, None))[1],
        'balanco_tipo': bd[0], 'balanco_dt_refer': bd[1], 'balanco_versao': bver, 'balanco_demonstracao': bd[3],
        'balanco_doc': bdoc[0] if bdoc else None, 'balanco_entrega': bdoc[1] if bdoc else None,
        'balanco_contas': ' | '.join(f"{x['cd']} {x['ds']} {x['vl']} {x['escala']}" for x in r['balanco_contas']),
        'balanco_zip': r['balanco_contas'][0]['zip'] if r['balanco_contas'] else None,
        'fre': r['fre'], 'fre_distancia': r.get('fre_distancia'),
        'fre_decisivas': json.dumps([{x: o[x] for x in ('id', 'versao', 'data_posicao', 'entregue', 'quantidade', 'fracao', 'sha256')}
                                     for o in r.get('fre_decisivas', [])], ensure_ascii=False),
        'veredito': r['veredito'], 'causa': r['causa']}


ver = {(cid, doc, k): decidir_alvo(cid, doc, k, 1 / 1000) for cid, doc, k in alvos}
# os vizinhos FRE da variante tes_ref da E5a (fator 1000; não param, só informação para a comparação)
VIZ = [('BR_CVM_008753', '16543', 'PN'), ('BR_CVM_016616', '74060', 'ON'), ('BR_CVM_020990', '8004', 'ON')]
if MODO == 'sem_registro':
    pl.DataFrame([decidir_alvo(*a, 1000.0) for a in VIZ], infer_schema_length=None).write_csv(S / 'vizinhos_tes_ref.csv')
V = pl.DataFrame(list(ver.values()), infer_schema_length=None)
V.write_csv(S / 'vereditos.csv')
print(V.group_by('veredito').len().sort('veredito'), flush=True)


def provas_txt(v):
    """O texto da prova de um (documento, classe): o balanço e as observações decisivas do FRE; devolve (texto, sha256s, entregas decisivas)."""
    partes, shas, entregas = [], [], []
    if v['balanco'] in ('como_esta', 'alternativa', 'ambos', 'nenhum'):
        partes.append(f"balanço ({v['balanco']}): {v['balanco_tipo']} {v['balanco_doc'] or ''} v{v['balanco_versao']} ref {v['balanco_dt_refer']} "
                      f"({v['balanco_demonstracao']}), {v['balanco_contas']}, R$ {br(v['balanco_valor'])}; custo médio R$ {v['custo_como_esta']:.4g} como está e "
                      f"R$ {v['custo_alternativa']:.4g} com a tesouraria / 1000, faixa de preço da ação R$ {v['faixa_lo']:.4g} a R$ {v['faixa_hi']:.4g} "
                      f"(mínimo / {REGRA['folga_preco']} e máximo x {REGRA['folga_preco']} em {REGRA['anos_preco']} anos, COTAHIST)")
        if v['balanco'] in ('como_esta', 'alternativa'):
            if v['balanco_zip']:
                shas.append(sha(next(z for z in ZIPS.values() if z.name == v['balanco_zip'])))
            if v['balanco_entrega']:
                entregas.append(v['balanco_entrega'])
    else:
        partes.append(f"balanço: {v['balanco']}")
    obs = json.loads(v['fre_decisivas'] or '[]')
    if obs and v['fre'] in ('como_esta', 'alternativa'):  # só a observação que decide entra no texto (a data dela é piso da data da prova)
        partes.append(f"FRE ({v['fre']}, a {v['fre_distancia']} dias da referência): " + '; '.join(
            f"movimentação da tesouraria do RAD {o['id']} v{o['versao']}, posição {o['data_posicao']}, entregue {o['entregue']}, {br(o['quantidade'])} ações "
            f"(fração {o['fracao']:.6g})" for o in obs))
        shas += [s.strip() for o in obs for s in o['sha256'].split('|')]
        entregas += [o['entregue'] for o in obs]
    else:
        partes.append(f"FRE: {v['fre']}")
    return '; '.join(partes), list(dict.fromkeys(shas)), sorted(entregas)


# --- E5c: guarda da posição superada (a regra da T2 como trava do gerador, não como correção) -------------------------------------------------------
# posições datadas da mesma classe: composição dos ITR/DFP (data = dt_refer, entrega = DT_RECEB do índice) e movimentação da tesouraria do RAD
POS_CACHE = {}


def posicoes(cnpj, cv, k):
    if (cnpj, k) not in POS_CACHE:
        out = []
        for x in comp.get(cnpj, []):
            q = x.get(f'{k}_tes')
            d = doc_de.get((cnpj, x['tipo'], x['dt_refer'], x['versao']))
            if q is None or d is None:
                continue
            out.append({'fonte': 'composicao', 'documento': f"{x['tipo']} {d[0]} v{x['versao']}", 'data': x['dt_refer'], 'entregue': d[1][:10], 'quantidade': q})
        for o in fre_mov.get(cv, []):
            if o['classe'] == k and o['quantidade'] is not None and o['data_posicao']:
                out.append({'fonte': 'movimentacao_rad', 'documento': f"FRE RAD {o['id']} v{o['versao']}", 'data': o['data_posicao'], 'entregue': str(o['entregue'])[:10],
                            'quantidade': o['quantidade']})
        POS_CACHE[(cnpj, k)] = out
    return POS_CACHE[(cnpj, k)]


def guarda(v, verdadeira, a):
    """A posição que supera a do documento até a data a da linha: data posterior à referência do documento (tes_ref no FRE, dt_refer no ITR/DFP),
    entregue até a, quantidade diferente da verdadeira por mais de igual_emitidas (relativo). Devolve a mais recente delas (data, entrega) ou None."""
    i = idx[v['documento']]
    ref = str(v['tes_ref'] if v['tipo'] == 'FRE' else v['dt_refer'])[:10]
    tol = REGRA['igual_emitidas']
    cands = [p for p in posicoes(i['cnpj'], i['cd_cvm'], v['classe']) if p['data'] > ref and p['entregue'] <= a
             and abs(p['quantidade'] - verdadeira) > tol * max(abs(verdadeira), 1.0)]
    if not cands:
        return None
    p = max(cands, key=lambda z: (z['data'], z['entregue']))
    todas = [z for z in posicoes(i['cnpj'], i['cd_cvm'], v['classe']) if z['data'] > ref and z['entregue'] <= a]
    ult = max(todas, key=lambda z: (z['data'], z['entregue']))
    un = next((f for f in (1000.0, 1 / 1000) if abs(p['quantidade'] * f - verdadeira) <= tol * max(abs(verdadeira), 1.0)), None)
    return p | {'verdadeira': verdadeira, 'ref': ref, 'a': a, 'ultima_posicao_difere': ult is p or abs(ult['quantidade'] - verdadeira) > tol * max(abs(verdadeira), 1.0),
                'unidade_mil': {1000.0: 'posicao_x1000_igual', 1 / 1000: 'posicao_div1000_igual'}.get(un)}


A_DE = {(n, r['company_id'], r['ano_mes']): str(r['a'])[:10] for n in TAB for r in tabs[n].select('company_id', 'ano_mes', 'a').iter_rows(named=True)}
LIN_DOC = {}
for n in TAB:
    for r in pend[n].iter_rows(named=True):
        LIN_DOC.setdefault((r['company_id'], r['documento']), []).append((n, r['ano_mes'], r['classe']))
travas = []

# --- documentos: certa -> tesouraria_conferida; o documento entra só se todas as suas classes pendentes forem certa ------------------------------
ja_conf = {(x['company_id'], str(x['documento'])) for x in conf_modo.get(cap.TESOURARIA_CONFERIDA, [])}
por_doc = {}
for (cid, doc, k), v in ver.items():
    por_doc.setdefault((cid, doc), {})[k] = v
confp, leitura = [], []
for (cid, doc), ks in sorted(por_doc.items()):
    vs = {v['veredito'] for v in ks.values()}
    if vs == {'certa'}:
        if (cid, doc) in ja_conf:
            continue
        lin_g = []
        for n, mes, k in sorted(set(LIN_DOC.get((cid, doc), []))):
            g = guarda(ks[k], ks[k]['tesouraria'], A_DE[(n, cid, mes)])
            lin_g.append((n, mes, k, g))
        if any(g for *_, g in lin_g):
            for n, mes, k, g in lin_g:
                det = json.dumps(g, ensure_ascii=False) if g else 'linha limpa (sai junto: tesouraria_conferida é por documento)'
                leitura.append({'company_id': cid, 'documento': doc, 'classe': k, 'ano_mes': mes, 'tipo': f'documento_certa_{n}', 'veredito': 'certa',
                                'causa': 'posicao_superada_possivel' if g else 'documento_na_trava', 'detalhe': det})
                travas.append({'proposta': 'certa', 'company_id': cid, 'documento': doc, 'classe': k, 'tabela': n, 'ano_mes': mes, 'trava': g is not None,
                               **{f'pos_{x}': (g or {}).get(x) for x in ('fonte', 'documento', 'data', 'entregue', 'quantidade', 'verdadeira', 'ref', 'a',
                                                                         'ultima_posicao_difere', 'unidade_mil')}})
            continue
        v0 = next(iter(ks.values()))
        txt = '; '.join(f"classe {k}: tesouraria {br(v['tesouraria'])} de {br(v['emitidas'])} emitidas, {provas_txt(v)[0]}" for k, v in sorted(ks.items()))
        confp.append({'company_id': cid, 'documento': doc,
                      'motivo': f"tesouraria conferida, prova automática E5 ({REGRA['version']}, marketdata/live/tesouraria_prova.py): a quantidade em tesouraria "
                                f"está certa como está; {v0['tipo']} {doc} v{v0['versao']} ref {v0['dt_refer']} ({v0['zip_doc']}, sha256 {v0['sha_zip_doc']}); "
                                + txt + '. sha256 das provas: ' + ' | '.join(dict.fromkeys(s for v in ks.values() for s in provas_txt(v)[1]))})
    for k, v in ks.items():
        if v['veredito'] in ('sem_prova', 'outra_causa'):
            leitura.append({'company_id': cid, 'documento': doc, 'classe': k, 'ano_mes': None, 'tipo': 'documento', 'veredito': v['veredito'], 'causa': v['causa'],
                            'detalhe': None})
json.dump({'id': CAMADA, 'data': '2026-12-14', 'nota': f'Proposta da prova automática E5 (modo {MODO}) para conferidos.json, tesouraria_conferida; fora de versionado/live.',
           cap.TESOURARIA_CONFERIDA: confp}, open(S / 'tesouraria_conferida_proposta.json', 'w', encoding='utf8'), ensure_ascii=False, indent=1)

# --- linhas: escala_trocada -> erro provado ------------------------------------------------------------------------------------------------
ja_mes = set(ep.filter(c('motivo').str.to_lowercase().str.contains('tesouraria')).select('company_id', 'ano_mes').unique().iter_rows())
ordem = {x: i for i, x in enumerate(cap.CAMADAS_ORDEM)}
cadeia = {}
for i, r in enumerate(ep.iter_rows(named=True)):
    cadeia.setdefault((r['company_id'], r['ano_mes']), []).append((ordem.get(r['camada'], len(ordem)), i, r))
calc = {}
for n in TAB:
    t = tabs[n]
    lin_pend = {}
    for r in pend[n].iter_rows(named=True):
        lin_pend.setdefault((r['company_id'], r['ano_mes']), []).append((r['documento'], r['classe']))
    for (cid, mes), dk in lin_pend.items():
        vs = {k: ver[(cid, d, k)] for d, k in dk}
        if not any(v['veredito'] == 'escala_trocada' for v in vs.values()):
            continue
        lin = t.filter((c('company_id') == cid) & (c('ano_mes') == mes)).row(0, named=True)
        x = {'me': f(lin['me_documental']), 'a': str(lin['a'])[:10], 'delta': 0.0, 'nota': [], 'vs': [], 'ok': True, 'fora': [], 'fora_do_valor': [], 'trava': []}
        outras = [k for k, v in vs.items() if v['veredito'] != 'escala_trocada']
        if outras:  # a linha do erro provado resolve o mês inteiro no controle: outra classe pendente sem escala_trocada não pode ser mascarada
            x['ok'] = False; x['fora'].append('outra classe pendente sem escala_trocada: ' + ', '.join(f"{k} {vs[k]['veredito']}" for k in outras))
        soma = sum(f(lin.get(f'me_{k}')) or 0.0 for k in CLASSES_ME)
        if x['me'] is None:
            x['ok'] = False; x['fora'].append('me_documental NA')
        elif abs(soma - x['me']) > 1e-6 * abs(x['me']) + 0.01:
            x['ok'] = False; x['fora'].append(f"me_documental {x['me']} != soma dos me_classe {soma}")
        for k, v in sorted(vs.items()):
            if v['veredito'] != 'escala_trocada':
                continue
            q, e, tes, mek = f(lin.get(f'q_{k}')), f(lin.get(f'emitidas_{k}')), f(lin.get(f'tes_{k}')), f(lin.get(f'me_{k}'))
            verdadeira = None if tes is None else tes / 1000
            x['vs'].append(v)
            g = guarda(v, verdadeira, x['a']) if verdadeira is not None else None
            if g:
                x['trava'].append(g | {'classe': k, 'documento_alvo': v['documento']})
            nota = f"{k}: tesouraria {br(tes or 0)} para {br(verdadeira or 0)}"
            if q == 0 and None not in (e, tes) and e - tes > 0.5 and not mek:
                x['nota'].append(f'{nota}; a classe {k} tem q = 0 na linha (fora do valor de mercado): a correção não muda o valor')
                x['fora_do_valor'].append(k)
                continue
            if None in (q, e, tes) or abs(q - (e - tes)) > 0.5:
                x['ok'] = False; x['fora'].append(f'{k}: q {q} != emitidas {e} - tesouraria {tes}'); continue
            if q > 0:
                if mek is None:
                    x['ok'] = False; x['fora'].append(f'{k}: sem me_{k}'); continue
                preco, origem = mek / q, f'me_{k}/q_{k}'
            else:
                pk, pml = f(lin.get(f'p_{k}')), f(lin.get('preco_mais_liquida'))
                outras_q = sum(f(lin.get(f'q_{j}')) or 0.0 for j in CLASSES_ME if j != k)
                if pk is not None:
                    preco, origem = pk, f'p_{k}'
                elif pml is not None and outras_q == 0:
                    preco, origem = pml, 'preco_mais_liquida'
                else:
                    x['ok'] = False; x['fora'].append(f'{k}: q = 0 e sem preço'); continue
            x['delta'] += preco * (tes - verdadeira)
            x['nota'].append(f'{nota}; preço R$ {preco:.6g} ({origem})')
        calc.setdefault((cid, mes), {})[n] = x
fim = {n: t['ano_mes'].max() for n, t in tabs.items()}
rows, datas_rows = [], []
for (cid, mes), por in sorted(calc.items()):
    a, b = por.get('v15_3'), por.get('v2_24_bruta')

    def para(causa):
        leitura.append({'company_id': cid, 'documento': None, 'classe': None, 'ano_mes': mes, 'tipo': 'linha', 'veredito': 'escala_trocada', 'causa': causa,
                        'detalhe': None})
    if (cid, mes) in ja_mes:
        para('mes_ja_tem_linha_de_tesouraria_no_registro'); continue
    tr = {n: x['trava'] for n, x in por.items() if x['trava']}
    for n, x in por.items():
        for k in sorted({v['classe'] for v in x['vs']}):
            g = next((z for z in x['trava'] if z['classe'] == k), None)
            travas.append({'proposta': 'escala_trocada', 'company_id': cid, 'documento': next(v['documento'] for v in x['vs'] if v['classe'] == k), 'classe': k,
                           'tabela': n, 'ano_mes': mes, 'trava': g is not None,
                           **{f'pos_{y}': (g or {}).get(y) for y in ('fonte', 'documento', 'data', 'entregue', 'quantidade', 'verdadeira', 'ref', 'a',
                                                                     'ultima_posicao_difere', 'unidade_mil')}})
    if tr:
        leitura.append({'company_id': cid, 'documento': None, 'classe': None, 'ano_mes': mes, 'tipo': 'linha', 'veredito': 'escala_trocada',
                        'causa': 'posicao_superada_possivel', 'detalhe': json.dumps(tr, ensure_ascii=False)})
        continue
    ruins = {n: x['fora'] for n, x in por.items() if not x['ok']}
    if ruins:
        para('nao_reconcilia: ' + json.dumps(ruins, ensure_ascii=False)); continue
    if a is None or b is None:
        falta = 'v15_3' if a is None else 'v2_24_bruta'
        if mes <= fim[falta]:
            para(f'so_numa_tabela: o mês existe na {falta} sem a mesma suspeita pendente'); continue
        x = a or b
    else:
        if not math.isclose(a['me'], b['me'], rel_tol=1e-9) or not math.isclose(a['delta'], b['delta'], rel_tol=1e-9, abs_tol=1e-6):
            para(f"tabelas_diferem: antes {a['me']} / {b['me']}, variação {a['delta']} / {b['delta']}"); continue
        x = a
    antes = x['me']
    cad = sorted(cadeia.get((cid, mes), []), key=lambda z: z[:2])
    if cad:
        ult = cad[-1][2]['depois']
        if ult is None or ult == '':
            para('mes_ja_NA_no_registro'); continue
        if not math.isclose(float(cad[0][2]['antes']), antes, rel_tol=1e-9):
            para('cadeia_do_registro_nao_parte_da_tabela'); continue
        antes = float(ult)
    depois = antes + x['delta']
    vs = list({(v['documento'], v['classe']): v for v in x['vs']}.values())
    docs_txt = list(dict.fromkeys(f"{v['tipo']} {v['documento']} v{v['versao']} ref {v['dt_refer']} ({v['zip_doc']})" for v in vs))
    provas = [provas_txt(v) for v in vs]
    shas = list(dict.fromkeys([v['sha_zip_doc'] for v in vs] + [s for p in provas for s in p[1]]))
    entregas = sorted({e for p in provas for e in p[2]})
    var = f'{100 * x["delta"] / antes:+.4f}%' if antes else 'antes zero'
    documento = ' || '.join(docs_txt)
    motivo = (f"tesouraria em escala trocada, prova automática E5 ({REGRA['version']}, marketdata/live/tesouraria_prova.py): " + ' || '.join(x['nota'])
              + '. Provas: ' + ' || '.join(f"{v['classe']} {v['documento']}: {p[0]}" for v, p in zip(vs, provas))
              + f'. depois = antes + preço x (tesouraria da tabela - verdadeira); variação {var}'
              + ('; mês já no registro: o antes é o último depois da cadeia' if cad else '')
              + ('' if a and b else f"; só a {'v15_3' if a else 'v2_24_bruta'} tem o mês"))
    rows.append({'company_id': cid, 'ano_mes': mes, 'antes': repr(antes), 'depois': repr(round(depois, 2)), 'documento': documento,
                 'sha256': ' | '.join(shas), 'motivo': motivo, 'camada': CAMADA})
    data_prova = entregas[-1] if entregas else None
    datas_rows.append({'arquivo': cap.ERRO_PROVADO, 'company_id': cid, 'ano_mes': mes, 'camada': CAMADA, 'data_prova': data_prova,
                       'documentos_datados': str(len(entregas)), 'ids_sem_data': '', 'sha_linha': cap.sha_linha_erro_provado(documento, ' | '.join(shas), motivo),
                       '_a': x['a']})
pm = pl.DataFrame(rows, schema={k: pl.String for k in cap.ERRO_PROVADO_COLUNAS})
pm.write_csv(S / 'erro_provado_proposto.csv')
dt = pl.DataFrame(datas_rows, schema={**{k: pl.String for k in cap.ERRO_PROVADO_DATAS_COLUNAS}, '_a': pl.String})
dt.select(cap.ERRO_PROVADO_DATAS_COLUNAS).write_csv(S / 'erro_provado_datas_proposto.csv')
depois_de_a = dt.filter(c('data_prova') > c('_a'))
depois_de_a.write_csv(S / 'datas_prova_depois_da_data_a.csv')
pl.DataFrame(leitura, schema={'company_id': pl.String, 'documento': pl.String, 'classe': pl.String, 'ano_mes': pl.String, 'tipo': pl.String,
                              'veredito': pl.String, 'causa': pl.String, 'detalhe': pl.String}).write_csv(S / 'para_leitura.csv')
pl.DataFrame(travas, infer_schema_length=None).write_csv(S / 'guarda_posicao_superada.csv')

# --- validação com os leitores do pacote, numa cópia do registro do modo --------------------------------------------------------------------
copia = S / 'regras_somadas'
if copia.exists():
    shutil.rmtree(copia)
shutil.copytree(REG, copia)
ep2 = pl.concat([ep.cast(pl.String), pm])
ep2.write_csv(copia / cap.ERRO_PROVADO)
cj = dict(conf_modo)
cj[cap.TESOURARIA_CONFERIDA] = list(conf_modo.get(cap.TESOURARIA_CONFERIDA, [])) + confp
(copia / 'conferidos.json').write_text(json.dumps(cj, ensure_ascii=False, indent=1), 'utf8')
pl.concat([datas_modo, dt.select(cap.ERRO_PROVADO_DATAS_COLUNAS)]).write_csv(copia / cap.ERRO_PROVADO_DATAS)
val = {'modo': MODO, 'codigo': 'dc27b42', 'regra': REGRA['version'], 'alvos': len(alvos), 'companhias_fora_dos_caches_de_preco': fora_dos_caches,
       'vereditos': dict(V.group_by('veredito').len().sort('veredito').iter_rows()),
       'tesouraria_conferida_proposta': len(confp), 'erro_provado_proposto': pm.height, 'para_leitura': len(leitura), 'guarda_posicao_superada': {'linhas_checadas': len(travas), 'linhas_na_trava': sum(t['trava'] for t in travas)},
       'datas_prova_depois_da_data_a': depois_de_a.height, 'datas_sem_prova_decisiva_datada': dt.filter(c('data_prova').is_null()).height}
try:
    e2 = cap.ler_erro_provado(copia)
    _, c2 = cap.ler_regras(copia)
    cap.ler_erro_provado_datas(copia, e2, cap.ler_erro_provado_dezembro(copia))
    val['leitores'] = 'ok'
except SystemExit as ex:
    val['leitores'] = f'parou: {str(ex.code)[:1500]}'
    e2, c2 = ep2, cj
val['trava_depois'] = {}
for n in TAB:
    try:
        res = cap.conferir_tesouraria_escala(tabs[n], e2, c2)
        val['trava_depois'][n] = {'para': False, 'resolvidas': cap._contagem_tesouraria(res)}
    except cap.TesourariaEscalaSuspeita as ex:
        ex.lista.write_csv(S / f'trava_restante_{n}.csv')
        val['trava_depois'][n] = {'para': True, 'linhas': ex.lista.height, 'documentos': ex.lista.select('company_id', 'documento').unique().height}
    val['trava_antes_' + n] = {'linhas': pend[n].height, 'documentos': pend[n].select('company_id', 'documento').unique().height}
    pend[n].write_csv(S / f'pendentes_{n}.csv')
val['tempo_s'] = round(time.time() - T0, 1)
json.dump(val, open(S / 'resumo.json', 'w', encoding='utf8'), ensure_ascii=False, indent=1)
print(json.dumps(val, ensure_ascii=False, indent=1))
