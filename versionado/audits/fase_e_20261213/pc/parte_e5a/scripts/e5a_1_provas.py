"""E5a passo 1: os alvos da T1 (docs_pendentes: suspeitos e vizinhos do erro contrário) decididos por marketdata.live.tesouraria_prova.decidir
(PR 110, e23e1ad), com os leitores da T1 (t1_1_provas.py.txt): índice dos zips da CVM, BPP, composição (só para achar o balanço do documento FRE e
para a tesouraria da outra classe, como na T1), mapa_series e COTAHIST (os caches da T1, só lidos), movimentação da tesouraria dos trechos do RAD.

Fator: 1/1000 no suspeito, 1000 no vizinho. A prova do FRE recebe só a movimentação datada do RAD (a posição acionária dos dados abertos não decide
desde o passo 1b da T1). Duas variantes, só para informar (não mudam o veredito principal):
  - com_15_1: mais a linha AcoesTesouraria do item 15.1 do FRE (e5a_0_item15_1.py; não está nos trechos, só nos zips do RAD que ficaram), com a
    data de referência do FRE como data da posição;
  - tes_ref (só documento FRE): a referência é a data da tesouraria que a tabela usa, como no passo 1b da T1, em vez da entrega.
Nada vai para versionado/live; a pasta da T1 é só lida. Uso: python e5a_1_provas.py <pasta de saída>"""
import csv, hashlib, io, json, pickle, re, sys, time, unicodedata, zipfile
from datetime import date
from pathlib import Path
CODIGO = Path('C:/motor_execucoes/wt_e5a_codigo')
sys.path.insert(0, str(CODIGO))
import marketdata  # noqa: E402
assert Path(marketdata.__file__).resolve().is_relative_to(CODIGO.resolve()), marketdata.__file__
import subprocess  # noqa: E402
assert subprocess.run(['git', '-C', str(CODIGO), 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.startswith('e23e1ad')
import polars as pl  # noqa: E402
from marketdata.live import tesouraria_prova as tp  # noqa: E402
c = pl.col
csv.field_size_limit(10**9)
T0 = time.time()
S = Path(sys.argv[1]); S.mkdir(parents=True, exist_ok=True)
REGRA = tp.settings(CODIGO)
T1 = Path('C:/motor_execucoes/conferencia_t1_20261211/saida')
TP = Path('C:/motor_execucoes/trava_provas_20261210/baixados')
SAF = Path('C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho em Grupo/data/raw/safras/20261207')
RAD = Path('C:/motor_execucoes/fre_versoes_rad_20261207')
TAB = {'v15_3': Path('C:/motor_execucoes/trava_provas_20261210/privado_p4/data/research/ff3_capitalizacao_v15_3_20261027/capitalizacao_documental_contemporanea.parquet'),
       'v2_24_bruta': Path('C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho Fama 3 Fatores/ff3_v2_24/variantes/contemporanea/dados/capitalizacao_documental.parquet')}
ZIPS = {('ITR', y): (TP / f'itr/itr_cia_aberta_{y}.zip' if y <= 2019 else SAF / f'itr/itr_cia_aberta_{y}.zip') for y in range(2011, 2027)}
ZIPS |= {('DFP', y): (TP / f'dfp/dfp_cia_aberta_{y}.zip' if y <= 2019 else SAF / f'dfp/dfp_cia_aberta_{y}.zip') for y in range(2010, 2027)}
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


# --- alvos (os mesmos da T1) ------------------------------------------------------------------------------------------------------------------
docs = pl.read_csv(T1 / 'docs_pendentes.csv', infer_schema_length=0)
todos = {n: pl.read_csv(T1 / f'docs_todos_{n}.csv', infer_schema_length=0) for n in TAB}
listas = {n: pl.read_csv(T1 / f'lista_{n}.csv', infer_schema_length=0) for n in TAB}
tes_tab = {}
for n in TAB:
    for r in todos[n].iter_rows(named=True):
        tes_tab.setdefault((r['company_id'], r['documento'], r['classe']), (num(r['emitidas']), num(r['tesouraria'])))
suspeitas_doc = {}
for n in TAB:
    for r in listas[n].select('company_id', 'documento', 'classe').unique().iter_rows(named=True):
        suspeitas_doc.setdefault((r['company_id'], r['documento']), set()).add(r['classe'])
alvos = [(r['company_id'], r['documento'], r['classe'], num(r['tesouraria']), num(r['emitidas']), 1 / 1000, 'suspeito') for r in docs.iter_rows(named=True)]
viz = set()
for r in docs.iter_rows(named=True):
    if r['documento_vizinho'] and (r['company_id'], r['documento_vizinho'], r['classe']) not in viz:
        viz.add((r['company_id'], r['documento_vizinho'], r['classe']))
        e, t = tes_tab.get((r['company_id'], r['documento_vizinho'], r['classe']), (None, num(r['tesouraria_vizinho'])))
        alvos.append((r['company_id'], r['documento_vizinho'], r['classe'], t, e, 1000.0, 'vizinho'))
cvms = {int(a[0][-6:]) for a in alvos}
print('alvos', len(alvos), 'companhias', len(cvms), flush=True)

# --- leitores da T1 (índice, composição, BPP), guardados num cache próprio ------------------------------------------------------------------
cache = S / 'cache_leitores.pkl'
if cache.is_file():
    idx, cnpj_de, comp, bpp = pickle.load(open(cache, 'rb'))
else:
    idx, cnpj_de = {}, {}
    for (tipo, y), zp in ZIPS.items():
        for r in linhas(zp, f'_cia_aberta_{y}.csv'):
            if not r.get('ID_DOC') or not r.get('CD_CVM'):
                continue
            cv = int(r['CD_CVM'])
            cnpj_de.setdefault(cv, r['CNPJ_CIA'])
            idx[r['ID_DOC']] = {'tipo': tipo, 'ano': y, 'cnpj': r['CNPJ_CIA'], 'cd_cvm': cv, 'dt_refer': r['DT_REFER'], 'versao': r['VERSAO'],
                                'dt_receb': r['DT_RECEB'], 'categ': r['CATEG_DOC'], 'zip': str(zp)}
    for y in range(2010, 2027):  # o documento FRE no índice (como na T1: os zips do FRE dos dados abertos)
        zp = Path(f'C:/motor_execucoes/fre_capital_20261207/fre_cia_aberta_{y}.zip')
        for r in linhas(zp, f'_cia_aberta_{y}.csv'):
            if r.get('ID_DOC') and r.get('CD_CVM'):
                cnpj_de.setdefault(int(r['CD_CVM']), r['CNPJ_CIA'])
                idx[r['ID_DOC']] = {'tipo': 'FRE', 'ano': y, 'cnpj': r['CNPJ_CIA'], 'cd_cvm': int(r['CD_CVM']), 'dt_refer': r['DT_REFER'],
                                    'versao': r['VERSAO'], 'dt_receb': r['DT_RECEB'], 'categ': r['CATEG_DOC'], 'zip': str(zp)}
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
        print('lido', tipo, y, round(time.time() - T0), 's', flush=True)
    pickle.dump((idx, cnpj_de, comp, bpp), open(cache, 'wb'))
print('documentos no índice', len(idx), 'balanços com tesouraria', len(bpp), flush=True)

# --- preços: caches da T1 (mapa_series aceito e COTAHIST bruta), só lidos ----------------------------------------------------------------------
mapa = pl.read_parquet(T1 / 'cache_mapa.parquet')
px = pl.read_parquet(T1 / 'cache_precos.parquet')
series_de = {}
for r in mapa.filter(c('aceita')).select('company_id', 'classe', 'serie').unique().iter_rows(named=True):
    series_de.setdefault((r['company_id'], 'ON' if r['classe'] == 'ON' else 'PN'), set()).add(r['serie'])
px_de = {s: list(zip(g['data'].to_list(), g['preco_acao'].to_list())) for (s,), g in px.partition_by('serie', as_dict=True).items()}

# --- FRE: movimentação da tesouraria (trechos do RAD) e item 15.1 (zips do RAD, variante) -------------------------------------------------------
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
    cap = json.loads(r['leitura_trecho'] or 'null') or {}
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
                                               'quantidade': q, 'fracao': (q / cap[k]) if (q is not None and cap.get(k)) else None,
                                               'sha256': r['zip_sha256'] + ' | ' + h})
fre_151 = {}
for r in csv.DictReader(open(S / 'item15_1_rad.csv', encoding='utf8', newline='')):
    fre_151.setdefault(int(r['cd_cvm']), []).append({'fonte': r['fonte'], 'id': r['id'], 'versao': r['versao'], 'classe': r['classe'],
                                                     'data_posicao': r['data_posicao'], 'entregue': r['entregue'], 'quantidade': num(r['quantidade']),
                                                     'fracao': num(r['fracao']), 'sha256': r['sha256']})
print('observações do FRE: movimentação', sum(map(len, fre_mov.values())), '15.1', sum(map(len, fre_151.values())), flush=True)

# a tes_ref da tabela (para a variante dos documentos FRE), como no passo 1b da T1
tes_ref = {}
for n in TAB:
    for r in pl.read_parquet(T1 / f'linhas_{n}.parquet').iter_rows(named=True):
        for k in ('ON', 'PN'):
            if r.get(f'tes_doc_{k}') and r.get(f'tes_ref_{k}'):
                tes_ref.setdefault((r['company_id'], str(r[f'tes_doc_{k}']), k), r[f'tes_ref_{k}'])
for n, p in TAB.items():
    t = pl.read_parquet(p, columns=['company_id', 'finalidade', 'tes_doc_ON', 'tes_ref_ON', 'tes_doc_PN', 'tes_ref_PN']).filter(c('finalidade') == 'mensal')
    for k in ('ON', 'PN'):
        for a, b, d0 in t.select('company_id', c(f'tes_doc_{k}').cast(pl.String), f'tes_ref_{k}').drop_nulls().unique().iter_rows():
            tes_ref.setdefault((a, b, k), d0)


# --- os ganchos de decidir -------------------------------------------------------------------------------------------------------------------
def balanco_de(cnpj):
    def f(alvo):
        if alvo['tipo'] == 'FRE':
            ref0 = date.fromisoformat(str(alvo['dt_receb'])[:10])
            cands = sorted({(x['tipo'], x['dt_refer']) for x in comp.get(cnpj, [])}, key=lambda tx: abs((date.fromisoformat(tx[1]) - ref0).days))
            cands = [tx for tx in cands if abs((date.fromisoformat(tx[1]) - ref0).days) <= REGRA['janela_balanco_fre_dias']]
            if not cands:
                return None, None, None, []
            tipo, dtr, ver = cands[0][0], cands[0][1], None
        else:
            tipo, dtr, ver = alvo['tipo'], alvo['dt_refer'], alvo['versao']
        return tipo, dtr, ver, bpp.get((cnpj, tipo, dtr), [])
    return f


def precos_de(cid):
    def f(classes):
        out = []
        for s in set().union(*[series_de.get((cid, k), set()) for k in classes]):
            out += px_de.get(s, [])
        return out
    return f


def texto_obs(os_):
    return '; '.join(f"{o['fonte']} {o['id']} v{o['versao']} posição {o['data_posicao']} entregue {o['entregue']} quantidade {o['quantidade']} "
                     f"fração {o['fracao']:.6g}" for o in os_)


out, det = [], []
for cid, doc, k, t, e, fator, papel in alvos:
    i = idx.get(doc)
    base = {'papel': papel, 'company_id': cid, 'documento': doc, 'classe': k, 'tesouraria': t, 'emitidas': e, 'fator': fator}
    if i is None or t is None or not e:
        out.append(base | {'veredito': 'sem_prova', 'causa': 'do_script: ' + ('documento_fora_do_indice' if i is None else 'sem_tesouraria_ou_emitidas')})
        continue
    cnpj = i['cnpj']
    # tesouraria das classes do documento: a da tabela; a da outra classe, sem tabela, pela proporção da composição do próprio documento (T1)
    tipo_b, dtr_b, _, _ = balanco_de(cnpj)({'tipo': i['tipo'], 'dt_refer': i['dt_refer'], 'versao': i['versao'], 'dt_receb': i['dt_receb']})
    tes_doc, imputada = {}, None
    for kk in ('ON', 'PN'):
        tt = tes_tab.get((cid, doc, kk), (None, None))[1]
        if tt is None and kk != k:
            pr = next((x for x in comp.get(cnpj, []) if x['tipo'] == tipo_b and x['dt_refer'] == dtr_b), None)
            ta = tes_tab.get((cid, doc, k), (None, None))[1]
            if pr is not None and pr[f'{k}_tes'] and ta:
                tt = (pr[f'{kk}_tes'] or 0) * ta / pr[f'{k}_tes']
                imputada = f'{kk} {tt:.6g} pela composição de {tipo_b} {dtr_b}' if tt else None
        tes_doc[kk] = tt or 0.0
    sus = suspeitas_doc.get((cid, doc), {k}) if fator < 1 else {k}
    alvo = {'company_id': cid, 'documento': doc, 'classe': k, 'tesouraria': t, 'emitidas': e, 'fator': fator, 'tipo': i['tipo'],
            'dt_refer': i['dt_refer'], 'dt_receb': i['dt_receb'], 'versao': i['versao']}
    mov = fre_mov.get(i['cd_cvm'], [])
    r0 = tp.decidir(alvo, tes_doc, sus, balanco_de(cnpj), precos_de(cid), mov, REGRA)
    r1 = tp.decidir(alvo, tes_doc, sus, balanco_de(cnpj), precos_de(cid), mov + fre_151.get(i['cd_cvm'], []), REGRA)
    r2 = None
    if i['tipo'] == 'FRE' and tes_ref.get((cid, doc, k)):
        r2 = tp.decidir(alvo | {'dt_receb': str(tes_ref[(cid, doc, k)])}, tes_doc, sus, balanco_de(cnpj), precos_de(cid), mov, REGRA)
    bd = r0['balanco_documento']
    out.append(base | {
        'tipo': i['tipo'], 'dt_refer': i['dt_refer'], 'versao_doc': i['versao'], 'dt_receb': i['dt_receb'], 'fracao': t / e,
        'zip_doc': Path(i['zip']).name, 'sha256_zip_doc': sha(i['zip']),
        'tes_doc': json.dumps(tes_doc), 'tesouraria_outra_classe_imputada': imputada, 'classes_suspeitas': '|'.join(sorted(sus)),
        'balanco': r0['balanco'], 'balanco_valor': r0.get('balanco_valor'), 'q_como_esta': r0.get('q_como_esta'), 'q_alternativa': r0.get('q_alternativa'),
        'custo_como_esta': r0.get('custo_como_esta'), 'custo_alternativa': r0.get('custo_alternativa'),
        'faixa_lo': r0.get('faixa_lo'), 'faixa_hi': r0.get('faixa_hi'), 'preco_min': (r0['faixa'] or (None, None))[0], 'preco_max': (r0['faixa'] or (None, None))[1],
        'balanco_documento': ' '.join(str(x) for x in bd if x is not None),
        'balanco_contas': ' | '.join(f"{x['cd']} {x['ds']} {x['vl']} {x['escala']} ({x['zip']})" for x in r0['balanco_contas']),
        'fre': r0['fre'], 'fre_distancia': r0.get('fre_distancia'), 'fre_decisivas': texto_obs(r0.get('fre_decisivas', [])),
        'fre_sha256': ' | '.join(sorted({s.strip() for o in r0.get('fre_decisivas', []) for s in o['sha256'].split('|')})),
        'veredito': r0['veredito'], 'causa': r0['causa'],
        'fre_com_15_1': r1['fre'], 'fre_decisivas_com_15_1': texto_obs(r1.get('fre_decisivas', [])), 'veredito_com_15_1': r1['veredito'],
        'causa_com_15_1': r1['causa'],
        'tes_ref': None if r2 is None else str(tes_ref[(cid, doc, k)]), 'fre_tes_ref': None if r2 is None else r2['fre'],
        'fre_decisivas_tes_ref': None if r2 is None else texto_obs(r2.get('fre_decisivas', [])),
        'veredito_tes_ref': None if r2 is None else r2['veredito'], 'causa_tes_ref': None if r2 is None else r2['causa']})
    for nome, rr in (('principal', r0), ('com_15_1', r1)) + ((('tes_ref', r2),) if r2 else ()):
        for o in rr.get('fre_observacoes', []):
            det.append({'variante': nome, 'papel': papel, 'company_id': cid, 'documento': doc, 'classe': k} | {x: o.get(x) for x in
                       ('fonte', 'id', 'versao', 'data_posicao', 'entregue', 'quantidade', 'fracao', 'distancia', 'resultado', 'sha256')})
o = pl.DataFrame(out, infer_schema_length=None)
o.write_csv(S / 'provas_e5a.csv')
pl.DataFrame(det, infer_schema_length=None).write_csv(S / 'fre_observacoes_e5a.csv')
json.dump({'codigo': 'e23e1ad', 'regra': REGRA, 'zips': {str(k): {'arquivo': str(v), 'sha256': sha(v)} for k, v in ZIPS.items()},
           'cache_mapa_t1': sha(T1 / 'cache_mapa.parquet'), 'cache_precos_t1': sha(T1 / 'cache_precos.parquet'), 'trechos_csv': sha(RAD / 'trechos.csv'),
           'item15_1_rad_csv': sha(S / 'item15_1_rad.csv'), 'docs_pendentes_t1': sha(T1 / 'docs_pendentes.csv')},
          open(S / 'fontes_e5a.json', 'w', encoding='utf8'), ensure_ascii=False, indent=1)
print(o.group_by('papel', 'veredito').len().sort('papel', 'veredito'))
print('tempo', round(time.time() - T0), 's')
