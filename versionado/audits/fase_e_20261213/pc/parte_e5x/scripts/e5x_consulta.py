"""E5x (consulta, sem mudar código). Uso: e5x_consulta.py <pacote> <saidas>
N1: ITR/DFP cujas emitidas o alinhar_base decidiu (pre_evento/pos_evento/indeterminada, evento entre data_ref e data_pub). Refaz o comparador ant[-1]
    (mesma espécie, data_ref < x.data_ref, data_pub <= x.data_pub, emitidas > 0, ordem data_ref, data_pub) e confere contra ln_base_pre/ln_base_pos da cadeia.
    Marca se ant[-1] foi entregue depois da aprovação/divulgação do evento (min de data_aprovacao do razão e ipe_evento_data da comprovação). Refaz com o último
    documento entregue ANTES dessa data e diz quantas mudam de base (regra de 1% do alinhar_base), com as linhas e o valor estimado.
M1: documentos (qualquer tipo) entregues entre a aprovação/divulgação e a data ex cuja quantidade bate (1%) com a do último documento entregue antes da aprovação
    vezes a razão, e não bate (1%) sem a razão; base que a cadeia deu; linhas em que a quantidade é usada com preço de antes da data ex e o valor estimado."""
import sys, math; from pathlib import Path
import polars as pl
sys.stdout.reconfigure(encoding='utf-8'); c = pl.col
B = Path(sys.argv[1]) / 'dados'; O = Path(sys.argv[2])
pl.Config.set_tbl_formatting('ASCII_MARKDOWN'); pl.Config.set_tbl_cols(30); pl.Config.set_tbl_width_chars(500); pl.Config.set_tbl_rows(200); pl.Config.set_fmt_str_lengths(45)
comp = pl.read_parquet(B / 'eventos_composicao.parquet').with_columns(pl.when(c('classe') == 'ON').then(pl.lit('ON')).otherwise(pl.lit('PN')).alias('especie'))
ev = comp.group_by('company_id', 'especie', 'data_ex').agg(c('razao_composta').sort().mean().alias('razao'), c('evento_ids').str.split(',').list.explode(keep_nulls=False, empty_as_null=False).unique().alias('ids'))
led = pl.read_parquet(B / 'eventos_ledger.parquet').select('evento_id', 'data_aprovacao', 'label')
cpv = pl.read_parquet(B / 'eventos_comprovacao.parquet').select('evento_id', 'ipe_evento_data', 'ipe_evento_protocolo')
dt = led.join(cpv, on='evento_id', how='full', coalesce=True)
evx = ev.explode('ids').join(dt, left_on='ids', right_on='evento_id', how='left').group_by('company_id', 'especie', 'data_ex').agg(
    c('razao').first(), c('data_aprovacao').min(), c('ipe_evento_data').min(), c('label').unique().sort().str.join('+').alias('rotulos'), c('ipe_evento_protocolo').drop_nulls().first())
evx = evx.with_columns(pl.min_horizontal('data_aprovacao', 'ipe_evento_data').alias('aprov_div'))
EVS = {}
for r in evx.sort('data_ex').iter_rows(named=True): EVS.setdefault((r['company_id'], r['especie']), []).append(r)
def cum(ch, d):
    return sum(math.log(e['razao']) for e in EVS.get(ch, []) if e['data_ex'] <= d and e['razao'])
E = pl.read_parquet(B / 'acoes_docs_emitidas.parquet').with_columns(c('emitidas_no_documento').fill_null(c('emitidas')).alias('q'))
DOCS = {}
for (cid, esp), g in E.sort('data_ref', 'data_pub', maintain_order=True).group_by('company_id', 'especie', maintain_order=True):
    DOCS[(cid, esp)] = g.to_dicts()
D10 = ('fre_quadro_17_1_base_anterior_reconciliada', 'pos_evento_quadro_17_1_antecipado_sem_17_3')
def lns(x, y):
    # como o alinhar_base (v2.15, D10): comparador corrigido pela D10 entra na base anterior ao evento (quantidade dividida pelo fator, referência efetiva)
    ch = (x['company_id'], x['especie']); d10 = y['base_do_documento'] in D10
    cy = cum(ch, y['data_ref_efetiva'] if d10 else y['data_ref']); yq = y['emitidas'] if d10 else y['q']
    return math.log(x['q'] / (yq * math.exp(cum(ch, x['data_ref']) - cy))), math.log(x['q'] / (yq * math.exp(cum(ch, x['data_pub']) - cy)))
def base_de(lp, lq): return 'pre_evento' if abs(lp) < 0.01 else ('pos_evento' if abs(lq) < 0.01 else 'indeterminada')
# ---------- N1
n1 = []
for x in E.filter(c('tipo_doc').is_in(['ITR', 'DFP']), c('base_do_documento').is_in(['pre_evento', 'pos_evento', 'indeterminada'])).iter_rows(named=True):
    ch = (x['company_id'], x['especie']); evs = [e for e in EVS.get(ch, []) if x['data_ref'] < e['data_ex'] <= x['data_pub']]
    if not evs or not x['q']: continue
    docs = DOCS[ch]; i = next(k for k, d in enumerate(docs) if d['doc_id'] == x['doc_id'] and d['versao'] == x['versao'] and d['tipo_doc'] == x['tipo_doc'])
    ant = [y for y in docs[:i] if y['data_ref'] < x['data_ref'] and y['data_pub'] <= x['data_pub'] and y['q'] and y['q'] > 0]
    if not ant: continue
    y = ant[-1]; lp, lq = lns(x, y)
    ad = min([e['aprov_div'] for e in evs if e['aprov_div'] is not None], default=None)
    ant2 = [z for z in ant if ad is not None and z['data_pub'] < ad]
    y2 = ant2[-1] if ant2 else None
    lp2, lq2 = lns(x, y2) if y2 else (None, None)
    n1.append(dict(company_id=x['company_id'], especie=x['especie'], tipo_doc=x['tipo_doc'], doc_id=x['doc_id'], versao=x['versao'], data_ref=x['data_ref'], data_pub=x['data_pub'],
                   q=x['q'], base_cadeia=x['base_do_documento'], ln_pre_cadeia=x['ln_base_pre'], ln_pos_cadeia=x['ln_base_pos'],
                   data_ex=','.join(str(e['data_ex']) for e in evs), razao=math.prod(e['razao'] for e in evs), rotulos=','.join(e['rotulos'] or '' for e in evs), aprov_div=ad,
                   comp_tipo=y['tipo_doc'], comp_doc=y['doc_id'], comp_base=y['base_do_documento'], comp_pub=y['data_pub'], comp_ref=y['data_ref'], comp_q=y['q'], ln_pre=lp, ln_pos=lq, base_refeita=base_de(lp, lq),
                   comp_depois_da_aprov=(ad is not None and y['data_pub'] >= ad),
                   comp2_tipo=y2['tipo_doc'] if y2 else None, comp2_base=y2['base_do_documento'] if y2 else None, comp2_doc=y2['doc_id'] if y2 else None, comp2_pub=y2['data_pub'] if y2 else None, comp2_q=y2['q'] if y2 else None,
                   ln_pre2=lp2, ln_pos2=lq2, base_com_comp2=base_de(lp2, lq2) if y2 else 'indeterminada',   # sem comparador o alinhar_base dá indeterminada
                   sem_comp2=y2 is None, aprov_led=min([e['data_aprovacao'] for e in evs if e['data_aprovacao'] is not None], default=None)))
N = pl.DataFrame(n1, infer_schema_length=None)
N = N.with_columns(((c('ln_pre') - c('ln_pre_cadeia')).abs() < 1e-9).alias('refeito_bate'))
N = N.with_columns((c('aprov_led').is_not_null() & (c('comp_pub') >= c('aprov_led'))).alias('comp_depois_da_aprovacao_do_razao'))
N.write_csv(O / 'n1_posicoes.csv')
print('### N1 posições:', N.height, '| refeito bate com a cadeia:', N['refeito_bate'].sum(), '| base refeita = cadeia:', (N['base_refeita'] == N['base_cadeia']).sum())
print(N.group_by('base_cadeia', 'comp_depois_da_aprov').len().sort('base_cadeia', 'comp_depois_da_aprov'))
print('sem data de aprovação/divulgação:', N.filter(c('aprov_div').is_null()).height)
print('só pela data_aprovacao do razão: com data', N.filter(c('aprov_led').is_not_null()).height, '| comparador entregue depois dela', N['comp_depois_da_aprovacao_do_razao'].sum())
M = N.filter(c('comp_depois_da_aprov'))
print('\n### N1 comparador entregue depois da aprovação/divulgação:', M.height, '| mudam de base com o comparador anterior à aprovação:', M.filter(c('base_com_comp2') != c('base_cadeia')).height)
print(M.select('company_id', 'especie', 'tipo_doc', 'doc_id', 'data_ref', 'data_pub', 'q', 'data_ex', 'razao', 'aprov_div', 'base_cadeia', 'comp_tipo', 'comp_doc', 'comp_base', 'comp_pub', 'comp_q', 'ln_pre', 'ln_pos',
               'comp2_tipo', 'comp2_doc', 'comp2_base', 'comp2_pub', 'comp2_q', 'ln_pre2', 'ln_pos2', 'base_com_comp2').sort('company_id', 'data_ref'))
# linhas afetadas pelas que mudam: linhas que usam o documento (emitidas ou tesouraria)
CAP = pl.read_parquet(B / 'capitalizacao_documental.parquet')
def linhas_doc(cid, esp, doc):
    cols = [k for k in (f'doc_{esp}', f'tes_doc_{esp}') if k in CAP.columns]
    f = pl.lit(False)
    for k in cols: f = f | (c(k).cast(pl.String) == str(doc))
    return CAP.filter(c('company_id') == cid, f)
ch_ = M.filter(c('base_com_comp2') != c('base_cadeia'))
rows = []
for r in ch_.iter_rows(named=True):
    esp = r['especie']; L = linhas_doc(r['company_id'], esp, r['doc_id'])
    for l in L.iter_rows(named=True):
        # estimativa: a base nova muda a quantidade do documento pela razão dos eventos (pre->pos divide a quantidade usada depois do ex pela razão; pos->pre multiplica)
        usa_emit = str(l.get(f'doc_{esp}')) == str(r['doc_id']); usa_tes = str(l.get(f'tes_doc_{esp}')) == str(r['doc_id'])
        rows.append(dict(company_id=r['company_id'], especie=esp, doc_id=r['doc_id'], base_cadeia=r['base_cadeia'], base_nova=r['base_com_comp2'], finalidade=l['finalidade'], ano_mes=l['ano_mes'],
                         usa_emitidas=usa_emit, usa_tesouraria=usa_tes, me_documental=l['me_documental'], **{f'q_{esp}': l.get(f'q_{esp}'), f'me_{esp}': l.get(f'me_{esp}')}))
LN = pl.DataFrame(rows, infer_schema_length=None) if rows else pl.DataFrame()
LN.write_csv(O / 'n1_linhas.csv')
print('\n### N1 linhas que usam os documentos que mudariam de base:', LN.height); print(LN)
# ---------- M1
m1 = []
for (cid, esp), docs in DOCS.items():
    for e in EVS.get((cid, esp), []):
        ad, dx, R = e['aprov_div'], e['data_ex'], e['razao']
        if ad is None or not R or abs(math.log(R)) <= 0.01 or ad >= dx: continue
        antes = [z for z in docs if z['data_pub'] < ad and z['q'] and z['q'] > 0]
        if not antes: continue
        yA = max(antes, key=lambda z: (z['data_pub'], z['data_ref']))   # A: último entregue antes da aprovação ou divulgação
        yB = max(antes, key=lambda z: (z['data_ref'], z['data_pub']))   # B: referência mais recente entre os entregues antes
        cand = [z for z in antes if (ad - z['data_ref']).days <= 400]   # C: qualquer um entregue antes, com referência até 400 dias antes
        for x in docs:
            if not (ad <= x['data_pub'] < dx) or not x['q'] or x['q'] <= 0 or x['tipo_doc'] not in ('ITR', 'DFP', 'FRE'): continue
            ok = lambda y: abs(math.log(x['q'] / (y['q'] * R))) < 0.01 and abs(math.log(x['q'] / y['q'])) >= 0.01
            pegA, pegB = ok(yA), ok(yB); yC = next((z for z in sorted(cand, key=lambda z: (z['data_ref'], z['data_pub']), reverse=True) if ok(z)), None)
            if pegA or pegB or yC is not None:
                y = yA if pegA else (yB if pegB else yC); lnR = math.log(x['q'] / (y['q'] * R)); ln1 = math.log(x['q'] / y['q'])
                m1.append(dict(company_id=cid, especie=esp, tipo_doc=x['tipo_doc'], doc_id=x['doc_id'], versao=x['versao'], data_ref=x['data_ref'], data_pub=x['data_pub'], q=x['q'],
                               base_cadeia=x['base_do_documento'], ref_ef_cadeia=x['data_ref_efetiva'], fator_cadeia=x['fator_para_base_anterior'], emitidas_cadeia=x['emitidas'],
                               data_ex=dx, razao=R, rotulos=e['rotulos'], aprov_div=ad, ipe=e['ipe_evento_protocolo'], anterior_tipo=y['tipo_doc'], anterior_doc=y['doc_id'], anterior_pub=y['data_pub'], anterior_q=y['q'], ln_com_razao=lnR, ln_sem_razao=ln1,
                               pega_A_ultimo_entregue=pegA, pega_B_ref_mais_recente=pegB, pega_C_qualquer_400d=yC is not None,
                               evento_pos_razao=x['evento_pos_razao'], evento_pos_aprovado_em=x['evento_pos_aprovado_em'], data_autorizacao_17_1=x['data_autorizacao_17_1'], data_aprovacao_razao=e['data_aprovacao'], ipe_data=e['ipe_evento_data']))
M1 = pl.DataFrame(m1, infer_schema_length=None)
M1 = M1.with_columns(c('base_cadeia').str.contains('antecipado').alias('marcado_antecipado'), c('fator_cadeia').is_not_null().alias('cadeia_divide_pela_razao'))
M1.write_csv(O / 'm1_documentos.csv')
print('\n### M1 documentos entregues entre aprovação/divulgação e data ex já na base nova:', M1.height, 'cias', M1['company_id'].n_unique() if M1.height else 0)
print(M1.group_by('tipo_doc', 'base_cadeia', 'cadeia_divide_pela_razao').len().sort('len', descending=True))
print(M1.group_by('pega_A_ultimo_entregue', 'pega_B_ref_mais_recente', 'pega_C_qualquer_400d', 'cadeia_divide_pela_razao').len())
nm = M1.filter(~c('cadeia_divide_pela_razao'))
print('\n### M1 não corrigidos pela cadeia (sem fator para a base anterior):', nm.height)
print(nm.select('company_id', 'especie', 'tipo_doc', 'doc_id', 'versao', 'data_ref', 'data_pub', 'q', 'base_cadeia', 'data_ex', 'razao', 'aprov_div', 'anterior_tipo', 'anterior_doc', 'anterior_q', 'ln_com_razao', 'pega_A_ultimo_entregue', 'pega_B_ref_mais_recente', 'pega_C_qualquer_400d').sort('company_id', 'data_pub'))
print(nm.select('company_id', 'especie', 'doc_id', 'evento_pos_razao', 'evento_pos_aprovado_em', 'data_autorizacao_17_1', 'data_aprovacao_razao', 'ipe_data'))
N41 = N.filter(c('comp_depois_da_aprov'), ~c('comp_base').str.contains('antecip|reconciliada'))
print('N1: comparadores depois da aprovação não marcados pela cadeia:', N41.height, '| desses, comparador na lista M1 não corrigida:', N41.join(nm.select('company_id', 'especie', c('doc_id').alias('comp_doc')).unique(), on=['company_id', 'especie', 'comp_doc']).select('company_id', 'especie', 'doc_id', 'comp_doc').rows())
rows = []; pos_ex = []
for r in nm.iter_rows(named=True):
    esp = r['especie']
    L = CAP.filter(c('company_id') == r['company_id'], c(f'doc_{esp}').cast(pl.String) == str(r['doc_id']))
    for l in L.iter_rows(named=True):
        if l['d'] >= r['data_ex']:
            pos_ex.append(dict(company_id=r['company_id'], especie=esp, doc_id=r['doc_id'], data_ex=r['data_ex'], finalidade=l['finalidade'], ano_mes=l['ano_mes'], d=l['d'], q_E=l.get(f'q_{esp}'), me_documental=l['me_documental'],
                               **{k: l.get(k) for k in ('q_ON', 'q_PN', 'q_PNA', 'q_PNB', 'q_PN_total', 'p_ON', 'p_PN', 'p_PNA', 'p_PNB', 'me_ON', 'me_PN', 'me_PNA', 'me_PNB')}))
            continue
        meE = (l.get('me_ON') or 0.0) if esp == 'ON' else sum((l.get(k) or 0.0) for k in ('me_PN', 'me_PNA', 'me_PNB', 'me_PNC', 'me_PND'))
        rows.append(dict(company_id=r['company_id'], especie=esp, doc_id=r['doc_id'], tipo_doc=r['tipo_doc'], data_ex=r['data_ex'], razao=r['razao'], finalidade=l['finalidade'], ano_mes=l['ano_mes'], d=l['d'],
                         q_E=l.get(f'q_{esp}'), p_E=l.get(f'p_{esp}'), me_E=meE, me_documental=l['me_documental'], me_estimado=(l['me_documental'] or 0) - meE + meE / r['razao']))
LM = pl.DataFrame(rows, infer_schema_length=None) if rows else pl.DataFrame()
if LM.height:
    viz = CAP.filter(c('finalidade') == 'mensal').select('company_id', 'ano_mes', c('me_documental').alias('me_mes'))
    LM = LM.with_columns(c('ano_mes').str.to_date('%Y-%m').dt.offset_by('-1mo').dt.strftime('%Y-%m').alias('_ant'), c('ano_mes').str.to_date('%Y-%m').dt.offset_by('1mo').dt.strftime('%Y-%m').alias('_seg'))
    LM = LM.join(viz.rename({'ano_mes': '_ant', 'me_mes': 'me_mes_anterior'}), on=['company_id', '_ant'], how='left').join(viz.rename({'ano_mes': '_seg', 'me_mes': 'me_mes_seguinte'}), on=['company_id', '_seg'], how='left').drop('_ant', '_seg')
LM.write_csv(O / 'm1_linhas.csv')
print('\n### M1 linhas que usam essas quantidades com preço de antes da data ex:', LM.height); print(LM)
PX = pl.DataFrame(pos_ex, infer_schema_length=None) if pos_ex else pl.DataFrame(); PX.write_csv(O / 'm1_linhas_depois_do_ex.csv')
print('\n### M1 linhas depois da data ex que ainda usam esses documentos:', PX.height); print(PX)
