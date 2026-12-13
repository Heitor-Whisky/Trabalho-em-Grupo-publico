"""Q2: regra A no sentido inverso, lendo as atas (decisão do pesquisador de 11/12/2026 23:31 UTC, "Ler as atas dos 514 aumentos").

Para cada aumento da triagem (regra_a_inverso_triagem.csv), os documentos baixados (baixados_ipe_inv_l*, textos em saida/textos_ipe_inv)
passam pelo mesmo teste do passo 5c, automático e estrito:
- é o ato: o texto diz a data da reunião ("realizada em/no dia DD de MÊS de AAAA", ou "nesta data"/"na data de hoje" com a data do fecho);
- é o mesmo aumento: o texto traz a quantidade emitida do quadro 17.2 (o número exato, com pontos);
- a quantidade: o texto traz "dividido em N" e "M" com M - N = ações emitidas (tolerância de 1 ação), e a linha tem N (±0,1%).
Linha provada: fim de mês >= data do ato (decisão: vale a data do ato) e quantidade igual ao N de antes do ato.
Proposta (camada conferencia_q2_20261212) só para linhas de uma classe (q_PN_total 0): depois = (q + emitidas) × preço da linha.
Linhas provadas de mais de uma classe ficam listadas, sem valor. O resto fica sem prova, com o motivo.
Uso: q2_ler_inverso.py <lote|todos>."""
import hashlib, json, re, sys
from datetime import date
from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
c = pl.col
B = Path('C:/motor_execucoes/pendencias_quantidade_20261211'); S = B / 'saida' / 'q2'; S.mkdir(parents=True, exist_ok=True)
T = B / 'saida' / 'textos_ipe_inv'; M = B / 'motor_q2m'; CAMADA = 'conferencia_q2_20261212'
sys.path.insert(0, str(M))
import marketdata  # noqa: E402
assert Path(marketdata.__file__).resolve().is_relative_to(M.resolve())
from marketdata.live import capitalizacao as cap  # noqa: E402
TAB = {'v15_3': 'C:/motor_execucoes/trava_provas_20261210/privado_p4/data/research/ff3_capitalizacao_v15_3_20261027/capitalizacao_documental_contemporanea.parquet',
       'v2_24_bruta': 'C:/Users/hcarr/OneDrive/Documentos/Mestrado/CIÊNCIAS E DADOS APLICADA/Trabalho Fama 3 Fatores/ff3_v2_24/variantes/contemporanea/dados/capitalizacao_documental.parquet'}
MESES = {m: i + 1 for i, m in enumerate(['janeiro', 'fevereiro', 'março', 'abril', 'maio', 'junho', 'julho', 'agosto', 'setembro', 'outubro', 'novembro', 'dezembro'])}
lote = sys.argv[1]
docs = pl.read_csv(B / 'saida/q1_5/inverso_docs_a_baixar.csv', infer_schema_length=0)
if lote != 'todos': docs = docs.filter(c('lote') == lote)
tri = pl.read_csv(B / 'saida/q1_5/regra_a_inverso_triagem.csv', infer_schema_length=0).with_columns(c('q', 'q_antes', 'quantidade_aumento').cast(float))
idx = {}
for f in sorted(B.glob('baixados_ipe_inv_l*/indice.csv')):
    for r in pl.read_csv(f, infer_schema_length=0).iter_rows(named=True): idx.setdefault(r['protocolo'], r | {'pasta': f.parent.name})

def fmt(n): return f'{int(n):,}'.replace(',', '.')
def data_pt(s):
    m = re.search(r'(\d{1,2})º? de (\w+) de (\d{4})', s, re.I)
    if not m or m.group(2).lower() not in MESES: return None
    return date(int(m.group(3)), MESES[m.group(2).lower()], int(m.group(1))).isoformat()
DATA = r'(\d{1,2})º?(?: \([^)]*\))? (?:dias? do mês )?de (\w+) de (\d{4})'
def data_do_ato(t, deliberacao, ata):
    """A data do ato. Numa ata: a primeira data do cabeçalho (primeiros 1.000 caracteres) que não é anterior à deliberação. Num aviso,
    comunicado ou fato relevante, a data do cabeçalho é a do aviso, não a do ato: vale a data da reunião que homologou ("homologou, em
    Reunião ... realizada em DATA", ou "realizada nesta data" com a data do fecho). Sem isso, sem data (sem prova)."""
    if ata:
        for m in re.finditer(DATA, t[:1000], re.I):
            d = data_pt(f'{m.group(1)} de {m.group(2)} de {m.group(3)}')
            if d and d >= deliberacao: return d, 'cabecalho_da_ata'
        return None, None
    # primeiro a reunião citada antes do verbo ("em reunião realizada em DATA, ... homologou"); depois "homologou, em reunião realizada em DATA",
    # que só vale com data posterior à deliberação (senão é a data da própria deliberação citada).
    X = r'(?:[^.]|\.\d){0,450}?'   # sem atravessar fim de frase; o ponto de milhar (1.000) não conta
    achadas = []
    for pat in (r'realizad[ao] (?:em|no dia) ' + DATA + X + r'homolog', r'homolog' + X + r'realizad[ao] (?:em|no dia) ' + DATA):
        for m in re.finditer(pat, t, re.I):
            d = data_pt(f'{m.group(1)} de {m.group(2)} de {m.group(3)}')
            if d and d >= deliberacao: achadas.append(d)
    # a reunião que homologa é posterior à deliberação; a data igual à deliberação só vale se não houver outra
    if [d for d in achadas if d > deliberacao]: return min(d for d in achadas if d > deliberacao), 'reuniao_que_homologou'
    if achadas: return achadas[0], 'reuniao_que_homologou_mesma_data'
    if re.search(r'(realizad[ao],? (nesta data|na data de hoje))', t, re.I):
        fechos = [data_pt(f) for f in re.findall(r'\w+, (\d{1,2}º? de \w+ de \d{4})', t[-1500:])]
        fechos = [f for f in fechos if f and f >= deliberacao]
        if fechos: return fechos[-1], 'nesta_data_e_fecho'
    return None, None
def numeros(t): return {int(x.replace('.', '')) for x in re.findall(r'\b\d{1,3}(?:\.\d{3})+\b', t)}
def fim_mes(am):
    y, m = int(am[:4]), int(am[5:7]); return date.fromordinal(date(y + m // 12, m % 12 + 1, 1).toordinal() - 1).isoformat()

eventos = []
for (cid, d), g in docs.group_by('company_id', 'deliberacao', maintain_order=True):
    linhas = tri.filter((c('company_id') == cid) & (c('deliberacao') == d))
    Q = int(linhas['quantidade_aumento'][0]); achou = None; motivos = []
    for r in g.iter_rows(named=True):
        p = re.search(r'numProtocolo=(\d+)', r['link']).group(1); tp = T / f'{p}.txt'
        if not tp.is_file(): motivos.append(f'{p}: sem texto'); continue
        t = re.sub(r'\s+', ' ', tp.read_text('utf-8')); ns = numeros(t)
        if Q not in ns: motivos.append(f'{p}: o texto não traz as {fmt(Q)} ações do 17.2'); continue
        # a ata que só aprova o aumento e abre o prazo de preferência anuncia a homologação para depois: não é o ato
        if re.search(r'ser[áa] homologad|para homologar|for homologad|vier a ser homologad', t, re.I) and not re.search(
                r'homologou|ora homologad|(aprova(r|ram|da|do)?|deliberou|delibera[çc][ãa]o|deliberar)[^.]{0,60}homologa(r|[çc][ãa]o)'
                r'|homologa[çc][ãa]o (parcial |total )?d[oa] (aumento|novo capital)|verifica[çc][ãa]o d[ao] (n[úu]mero|subscri)', t, re.I):
            motivos.append(f'{p}: a homologação é futura no texto'); continue
        ato, como = data_do_ato(t, d, '| Ata |' in r['descricao'] or bool(re.search(r'\bATA D[AEO]S? (REUNI|ASSEMBL)', t[:1500].upper())))
        if re.search(r'bonifica|capitaliza[çc][ãa]o d[aeo]s? (reservas?|lucros?)', t, re.I) and not re.search(r'subscri[çc][ãa]o (de|da totalidade das?) [\d.]{5,}', t, re.I):
            motivos.append(f'{p}: bonificação ou capitalização de reserva, não é emissão por subscrição (muda no ex, com o preço)'); continue
        if not ato: motivos.append(f'{p}: sem data do ato no texto'); continue
        pares = sorted((n, n + Q) for n in ns if n + Q in ns or n + Q + 1 in ns or n + Q - 1 in ns)
        if not pares: motivos.append(f'{p}: sem o par antes/depois ({fmt(Q)} de diferença)'); continue
        achou = {'protocolo': p, 'ato': ato, 'como': como, 'pares': pares, 'descricao': r['descricao']}; break
    eventos.append({'company_id': cid, 'deliberacao': d, 'emitidas': Q, 'achou': achou, 'motivos': motivos, 'linhas': linhas})

tabs = {n: pl.read_parquet(p, columns=['company_id', 'ano_mes', 'finalidade', 'q_ON', 'q_PN_total', 'me_documental']) for n, p in TAB.items()}
reg_m, reg_d = cap.ler_erro_provado(M / 'data/live/capitalizacao'), cap.ler_erro_provado_dezembro(M / 'data/live/capitalizacao')
ja = {(r['company_id'], r['ano_mes'], 'mensal') for r in reg_m.iter_rows(named=True)} | {(r['company_id'], r['ano_mes'], 'dezembro_formacao') for r in reg_d.iter_rows(named=True)}
provadas, sem_prova, props = [], [], {'mensal': [], 'dezembro_formacao': []}
for e in eventos:
    a = e['achou']
    if not a:
        sem_prova.append({'company_id': e['company_id'], 'deliberacao': e['deliberacao'], 'emitidas': e['emitidas'], 'motivo': ' || '.join(e['motivos']) or 'sem documento'}); continue
    x = idx[a['protocolo']]; sha = x['sha256']
    assert hashlib.sha256((B / x['pasta'] / x['arquivo']).read_bytes()).hexdigest() == sha
    for fin in ('mensal', 'dezembro_formacao'):
        for (am,), _ in e['linhas'].filter(c('finalidade') == fin).group_by('ano_mes', maintain_order=True):
            fm = fim_mes(am)
            rows = {n: t.filter((c('company_id') == e['company_id']) & (c('ano_mes') == am) & (c('finalidade') == fin)) for n, t in tabs.items()}
            if any(r.height != 1 for r in rows.values()): continue
            r0 = rows['v15_3'].row(0, named=True); r1 = rows['v2_24_bruta'].row(0, named=True)
            q = (r0['q_ON'] or 0) + (r0['q_PN_total'] or 0)
            par = next(((n, m) for n, m in a['pares'] if abs(q - n) <= 0.001 * n), None)
            caso = {'company_id': e['company_id'], 'ano_mes': am, 'finalidade': fin, 'deliberacao': e['deliberacao'], 'ato': a['ato'], 'protocolo': a['protocolo'],
                    'q': q, 'emitidas': e['emitidas'], 'par': str(par), 'uma_classe': not (r0['q_PN_total'] or 0), 'ja_no_registro': (e['company_id'], am, fin) in ja}
            if fm < a['ato']: caso['situacao'] = 'antes_do_ato'
            elif par is None: caso['situacao'] = 'linha_nao_tem_o_antes_da_ata'
            elif caso['ja_no_registro']: caso['situacao'] = 'ja_no_registro'
            elif not caso['uma_classe']: caso['situacao'] = 'provada_mais_de_uma_classe'
            elif r0['me_documental'] is None or abs(r0['me_documental'] / r1['me_documental'] - 1) > cap.TOL or r0['q_ON'] != r1['q_ON']: caso['situacao'] = 'tabelas_diferem'
            else:
                caso['situacao'] = 'provada'; preco = r1['me_documental'] / q; depois = (q + e['emitidas']) * preco
                mot = (f"quantidade_sem_aumento_ja_homologado (conferência Q2, regra A do pesquisador de 11/12/2026, data do ato): o documento IPE {a['protocolo']} "
                       f"({a['descricao'][:120]}) homologa em {a['ato']} o aumento aprovado em {e['deliberacao']}, com {fmt(e['emitidas'])} ações, e a quantidade passa de "
                       f"{fmt(par[0])} a {fmt(par[1])}. A linha de {fm} ainda tem {fmt(q)}. Quantidade certa: {fmt(q)} + {fmt(e['emitidas'])} = {fmt(q + e['emitidas'])}, "
                       f"ao preço da linha ({preco:.6g}). Variação {depois / r1['me_documental'] - 1:+.4%}.")
                props[fin].append({'company_id': e['company_id'], 'ano_mes': am, 'antes': repr(r1['me_documental']), 'depois': repr(depois),
                                   'documento': f"IPE {a['protocolo']} (RAD, {a['descricao'][:80]}), {x['arquivo']} em {(B / x['pasta']).as_posix()}",
                                   'sha256': sha, 'motivo': mot, 'camada': CAMADA})
            provadas.append(caso)
P = pl.DataFrame(provadas) if provadas else pl.DataFrame()
pm, pd_ = pl.DataFrame(props['mensal']), pl.DataFrame(props['dezembro_formacao'])
for z in (pm, pd_):
    if z.height: cap.validar_erro_provado(z)
tag = f'lote{lote}'
P.write_csv(S / f'linhas_{tag}.csv'); pl.DataFrame(sem_prova).write_csv(S / f'sem_prova_{tag}.csv')
pm.write_csv(S / f'erro_provado_{tag}.csv'); pd_.write_csv(S / f'erro_provado_dezembro_{tag}.csv')
res = {'lote': lote, 'eventos': len(eventos), 'com_documento_do_ato': sum(1 for e in eventos if e['achou']), 'sem_prova': len(sem_prova),
       'linhas_por_situacao': P.group_by('situacao').len().sort('situacao').rows() if P.height else [], 'propostas': [pm.height, pd_.height]}
json.dump(res, open(S / f'resumo_{tag}.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1); print(json.dumps(res, ensure_ascii=False))

# Validação com os leitores do master (motor_q2m), sozinhas e somadas ao registro, e aplicação nas duas tabelas.
import shutil
Rr = S / f'rascunho_{tag}'
if Rr.exists(): shutil.rmtree(Rr)
for x, (m, dd) in {'sozinha': (pm, pd_), 'somada': (pl.concat([reg_m, pm]) if pm.height else reg_m, pl.concat([reg_d, pd_]) if pd_.height else reg_d)}.items():
    (Rr / x).mkdir(parents=True)
    (m if m.height else reg_m.head(0)).write_csv(Rr / x / cap.ERRO_PROVADO); (dd if dd.height else reg_d.head(0)).write_csv(Rr / x / cap.ERRO_PROVADO_DEZEMBRO)
val = {'leitor_sozinha': [cap.ler_erro_provado(Rr / 'sozinha').height, cap.ler_erro_provado_dezembro(Rr / 'sozinha').height],
       'leitor_somada': [cap.ler_erro_provado(Rr / 'somada').height, cap.ler_erro_provado_dezembro(Rr / 'somada').height], 'master': [reg_m.height, reg_d.height], 'tabelas': {}}
for n in TAB:
    t = pl.read_parquet(TAB[n])
    fm, jm, dm, _ = cap.erro_provado_base_inteira(t, pm) if pm.height else (pl.DataFrame(),) * 4
    fd, jd, dd2, _ = cap.erro_provado_base_inteira(t, pd_, 'dezembro_formacao') if pd_.height else (pl.DataFrame(),) * 4
    val['tabelas'][n] = {'aplicadas': [fm.height, fd.height], 'ja_na_base': [jm.height, jd.height], 'divergentes': [dm.height, dd2.height]}
res['validacao'] = val
json.dump(res, open(S / f'resumo_{tag}.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1); print(json.dumps(val, ensure_ascii=False))
